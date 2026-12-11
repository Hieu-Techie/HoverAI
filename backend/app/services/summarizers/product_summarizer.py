from typing import Any, Dict, Optional

from app.gateway.llm_gateway import call_llm_async, resolve_llm_key
from app.prompts.product_prompts import build_product_summary_prompt
from app.services.parsers.llm_parser import parse_title_and_bullets

_NAME_MARKER = "TÊN SẢN PHẨM:"

def _parse_product_result(raw: str) -> Dict[str, Optional[str]]:
    result = parse_title_and_bullets(raw, title_marker=_NAME_MARKER)
    return {"name_vi": result["title"], "summary": result["bullets"]}


async def summarize_product(
    product: Dict[str, Any],
    api_key: Optional[str] = None,
) -> Optional[Dict[str, Optional[str]]]:
    key = resolve_llm_key(api_key)
    if not key or (not product.get("name") and not product.get("description")):
        return None

    prompt = build_product_summary_prompt(product)
    raw = await call_llm_async(key, prompt)
    return _parse_product_result(raw) if raw else None
