"""Module 3, FR3.2: tóm tắt trang sản phẩm bằng Gemini, kèm tên sản phẩm chuẩn hóa tiếng Việt."""

from typing import Any, Dict, Optional

from app.gateway.gemini_gateway import call_gemini_async, resolve_llm_key
from app.prompts.product_prompts import build_product_summary_prompt
from app.services.parsers.gemini_parser import parse_title_and_bullets

# Marker tách tên sản phẩm và tóm tắt trong response LLM
_NAME_MARKER = "TÊN SẢN PHẨM:"


def _parse_product_result(raw: str) -> Dict[str, Optional[str]]:
    """Tách tên sản phẩm đã chuẩn hóa và phần tóm tắt từ response Gemini."""
    result = parse_title_and_bullets(raw, title_marker=_NAME_MARKER)
    return {"name_vi": result["title"], "summary": result["bullets"]}


async def summarize_product(
    product: Dict[str, Any],
    api_key: Optional[str] = None,
) -> Optional[Dict[str, Optional[str]]]:
    """FR3.2: gọi LLM qua gateway (thread-safe BYOK); trả dict {name_vi, summary}."""
    key = resolve_llm_key(api_key)
    if not key or (not product.get("name") and not product.get("description")):
        return None

    prompt = build_product_summary_prompt(product)
    raw = await call_gemini_async(key, prompt)
    return _parse_product_result(raw) if raw else None
