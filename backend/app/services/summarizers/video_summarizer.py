"""FR3.3: Gemini summarization cho video từ mọi nền tảng.

Prompt ưu tiên:
1. Có transcript (YouTube)   → tóm tắt từ nội dung thực
2. Có description (Vimeo...) → tóm tắt từ mô tả video
3. Chỉ có title              → dự đoán từ tiêu đề

Output chuẩn:
    TÊN VIDEO: <tiêu đề tiếng Việt>
    - <điểm chính 1>
    - <điểm chính 2>
    - <điểm chính 3>
"""

from typing import Any, Dict, Optional

from app.config import settings
from app.gateway.gemini_gateway import call_gemini_async, resolve_llm_key
from app.prompts.video_prompts import (
    build_video_description_prompt,
    build_video_metadata_only_prompt,
    build_video_summary_prompt,
)
from app.services.parsers.gemini_parser import parse_title_and_bullets


def _parse_video_result(raw: str) -> Dict[str, Optional[str]]:
    """Phân tích response Gemini → {title_vi, summary, clickbait_warning}."""
    if not raw:
        return {"title_vi": None, "summary": None, "clickbait_warning": None}
    result = parse_title_and_bullets(raw, title_marker="TÊN VIDEO:", fallback_to_raw=False)
    return {
        "title_vi": result["title"],
        "summary": result["bullets"],
        "clickbait_warning": result.get("warning"),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def summarize_video(
    title: str,
    transcript: Optional[str] = None,
    description: Optional[str] = None,
    channel: str = "",
    is_auto_generated: bool = False,
    platform: str = "video",
    api_key: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """FR3.3: gọi Gemini tóm tắt nội dung video — mọi nền tảng.

    Ưu tiên: transcript > description > title-only.
    Trả None nếu không có API key hoặc không có dữ liệu gì.
    """
    # Fallback sang env var hoặc local Ollama nếu extension không gửi key
    key = resolve_llm_key(api_key)
    if not key:
        return None

    if transcript:
        prompt = build_video_summary_prompt(
            title, transcript, channel, is_auto_generated, platform
        )
    elif (
        description
        and len(description.strip()) > settings.extraction.metadata_prediction_min_description_chars
    ):
        prompt = build_video_description_prompt(title, description, channel, platform)
    elif title:
        prompt = build_video_metadata_only_prompt(title, channel, platform)
    else:
        return None

    raw = await call_gemini_async(key, prompt)
    if not raw:
        return None

    return _parse_video_result(raw)


async def summarize_video_metadata(
    title: str,
    description: Optional[str],
    channel: str = "",
    platform: str = "video",
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Summarize metadata and build the FR3.4 prediction warning."""
    result = await summarize_video(
        title=title,
        transcript=None,
        description=description,
        channel=channel,
        platform=platform,
        api_key=api_key,
    )
    has_description = bool(
        description
        and len(description.strip()) > settings.extraction.metadata_prediction_min_description_chars
    )
    warning = (
        "Tóm tắt dựa trên mô tả video, không phải nội dung thực. Có thể không phản ánh đầy đủ nội dung."
        if has_description
        else "Tóm tắt dự đoán chỉ dựa trên tiêu đề. Có thể chứa yếu tố giật gân — chỉ mang tính tham khảo."
    )
    return {
        "title_vi": result.get("title_vi") if result else None,
        "summary": result.get("summary") if result else None,
        "is_prediction": True,
        "warning": warning,
    }

