from typing import Dict, Optional

from app.gateway.llm_gateway import call_llm_async, resolve_llm_key
from app.prompts.article_prompts import (
    build_article_summary_prompt,
    detect_headline_manipulation,
)
from app.services.parsers.llm_parser import parse_title_and_bullets

_TITLE_MARKER = "TIÊU ĐỀ:"

def _parse_article_result(
    raw: str,
    original_title: str = "",
    text: str = "",
) -> Dict[str, Optional[str]]:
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
    key = resolve_llm_key(api_key)
    if not key or not text.strip():
        return None

    prompt = build_article_summary_prompt(title, text)
    raw = await call_llm_async(key, prompt)
    return _parse_article_result(raw, title, text) if raw else None
