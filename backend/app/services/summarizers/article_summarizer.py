"""Module 3, FR3.1: tóm tắt bài viết bằng Gemini, kèm tiêu đề chuẩn hóa tiếng Việt."""

from typing import Dict, Optional

from app.config import settings
from app.gateway.gemini_gateway import call_gemini_async
from app.prompts.article_prompts import build_article_summary_prompt
from app.services.parsers.gemini_parser import parse_title_and_bullets

# Marker dùng để tách tiêu đề và tóm tắt trong response của Gemini
_TITLE_MARKER = "TIÊU ĐỀ:"


def _parse_article_result(raw: str) -> Dict[str, Optional[str]]:
    """Tách tiêu đề đã chuẩn hóa và phần tóm tắt từ response Gemini."""
    result = parse_title_and_bullets(raw, title_marker=_TITLE_MARKER)
    return {"title_vi": result["title"], "summary": result["bullets"]}


async def summarize_article(
    title: str,
    text: str,
    api_key: Optional[str] = None,
) -> Optional[Dict[str, Optional[str]]]:
    """FR3.1: gọi Gemini qua gemini_client (thread-safe BYOK); trả dict {title_vi, summary}.

    title_vi: tiêu đề đã chuẩn hóa sang tiếng Việt (hoặc None nếu không parse được)
    summary:  tóm tắt 3 gạch đầu dòng tiếng Việt
    """
    key = api_key or settings.gemini.api_key
    if not key or not text.strip():
        return None

    prompt = build_article_summary_prompt(title, text)
    raw = await call_gemini_async(key, prompt)
    return _parse_article_result(raw) if raw else None
