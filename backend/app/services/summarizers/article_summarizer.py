"""Module 3, FR3.1: tóm tắt bài viết bằng Gemini, kèm tiêu đề chuẩn hóa tiếng Việt."""

from typing import Dict, Optional

from app.gateway.gemini_gateway import call_gemini_async, resolve_llm_key
from app.prompts.article_prompts import (
    build_article_summary_prompt,
    detect_headline_manipulation,
)
from app.services.parsers.gemini_parser import parse_title_and_bullets

# Marker dùng để tách tiêu đề và tóm tắt trong response của LLM
_TITLE_MARKER = "TIÊU ĐỀ:"


def _parse_article_result(
    raw: str,
    original_title: str = "",
    text: str = "",
) -> Dict[str, Optional[str]]:
    """Tách tiêu đề đã chuẩn hóa, cảnh báo giật tít và phần tóm tắt từ response Gemini."""
    result = parse_title_and_bullets(raw, title_marker=_TITLE_MARKER)
    warning = result.get("warning") or detect_headline_manipulation(original_title, text)
    return {
        "title_vi": result["title"],
        "summary": result["bullets"],
        "clickbait_warning": warning,
    }


async def summarize_article(
    title: str,
    text: str,
    api_key: Optional[str] = None,
) -> Optional[Dict[str, Optional[str]]]:
    """FR3.1: gọi LLM qua gateway (thread-safe BYOK); trả dict {title_vi, summary, clickbait_warning}."""
    key = resolve_llm_key(api_key)
    if not key or not text.strip():
        return None

    prompt = build_article_summary_prompt(title, text)
    raw = await call_gemini_async(key, prompt)
    return _parse_article_result(raw, title, text) if raw else None
