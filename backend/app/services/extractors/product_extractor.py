import asyncio
import json
from typing import Any, Dict, Optional

from bs4 import BeautifulSoup

from app.config import settings
from app.gateway.page_gateway import fetch_html
from app.gateway.reader_gateway import (
    JINA_TIMEOUT_PRODUCT,
    fetch_jina_markdown,
    parse_first_paragraph,
    parse_title_from_markdown,
)

_GENERIC_SITE_TITLES = {
    "shopee",
    "shopee việt nam",
    "shopee viet nam",
    "shopee.vn",
    "lazada",
    "lazada việt nam",
    "lazada viet nam",
    "lazada.vn",
    "tiki",
    "tiki.vn",
    "sendo",
    "sendo.vn",
}

_GENERIC_TITLE_PREFIXES = (
    "shopee việt nam |",
    "shopee việt nam -",
    "shopee viet nam |",
    "shopee viet nam -",
    "shopee |",
    "shopee -",
    "lazada việt nam |",
    "lazada việt nam -",
    "đăng nhập",
    "dang nhap",
    "login",
    "sign in",
    "truy cập trang web",
    "just a moment",
)


def _is_generic_site_title(candidate: Optional[str], site_name: Optional[str] = None) -> bool:
    if not candidate:
        return True
    normalized = " ".join(candidate.strip().lower().split())
    if not normalized:
        return True
    if site_name and normalized == site_name.strip().lower():
        return True
    if normalized in _GENERIC_SITE_TITLES:
        return True
    return normalized.startswith(_GENERIC_TITLE_PREFIXES)


def _empty_product() -> Dict[str, Optional[str]]:
    return {
        "name": None,
        "price": None,
        "currency": None,
        "rating": None,
        "review_count": None,
        "description": None,
        "brand": None,
        "image_url": None,
        "site_name": None,
        "sku": None,
    }


def _merge(base: Dict, update: Dict) -> Dict:
    for key, value in update.items():
        if base.get(key) is None and value is not None:
            base[key] = value
    return base


def _extract_price_from_offer(offer: Any) -> tuple[Optional[str], Optional[str]]:
    if isinstance(offer, list):
        offer = offer[0] if offer else {}
    if not isinstance(offer, dict):
        return None, None
    price = offer.get("price") or offer.get("lowPrice")
    currency = offer.get("priceCurrency")
    return (str(price) if price is not None else None, currency)


def _extract_rating(aggregate: Any) -> tuple[Optional[str], Optional[str]]:
    if not isinstance(aggregate, dict):
        return None, None
    value = aggregate.get("ratingValue")
    best = aggregate.get("bestRating", settings.extraction.product_default_best_rating)
    count = aggregate.get("reviewCount") or aggregate.get("ratingCount")
    rating_str = f"{value}/{best}" if value is not None else None
    return rating_str, (str(count) if count is not None else None)


def _parse_jsonld(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    result = _empty_product()
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            raw = json.loads(script.string or script.get_text())
        except (TypeError, json.JSONDecodeError):
            continue
        items = raw if isinstance(raw, list) else [raw]
        for item in items:
            if not isinstance(item, dict):
                continue
            types = item.get("@type", [])
            types = [types] if isinstance(types, str) else types
            if not any(str(t).lower() in {"product", "offer"} for t in types):
                continue
            result["name"] = result["name"] or item.get("name")
            result["description"] = result["description"] or item.get("description")
            brand = item.get("brand")
            if isinstance(brand, dict):
                brand = brand.get("name")
            result["brand"] = result["brand"] or brand
            image = item.get("image")
            if isinstance(image, list):
                image = image[0] if image else None
            if isinstance(image, dict):
                image = image.get("url")
            result["image_url"] = result["image_url"] or image
            result["sku"] = result["sku"] or item.get("sku") or item.get("gtin")
            price, currency = _extract_price_from_offer(item.get("offers"))
            result["price"] = result["price"] or price
            result["currency"] = result["currency"] or currency
            rating, count = _extract_rating(item.get("aggregateRating"))
            result["rating"] = result["rating"] or rating
            result["review_count"] = result["review_count"] or count
            if result["name"] and result["price"]:
                return result
    return result


def _meta(soup: BeautifulSoup, prop: str = "", name: str = "") -> Optional[str]:
    tag = None
    if prop:
        tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"property": prop})
    if not tag and name:
        tag = soup.find("meta", attrs={"name": name})
    return (tag.get("content") or "").strip() or None if tag else None


def _parse_opengraph(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    result = _empty_product()
    result["site_name"] = _meta(soup, prop="og:site_name")
    raw_name = (
        _meta(soup, prop="og:title")
        or _meta(soup, name="twitter:title")
    )
    result["name"] = None if _is_generic_site_title(raw_name, result["site_name"]) else raw_name
    result["description"] = (
        _meta(soup, prop="og:description")
        or _meta(soup, name="description")
        or _meta(soup, name="twitter:description")
    )
    result["image_url"] = (
        _meta(soup, prop="og:image")
        or _meta(soup, name="twitter:image")
    )
    price = (
        _meta(soup, prop="product:price:amount")
        or _meta(soup, prop="og:price:amount")
        or _meta(soup, prop="product:sale_price:amount")
    )
    currency = (
        _meta(soup, prop="product:price:currency")
        or _meta(soup, prop="og:price:currency")
    )
    result["price"] = price
    result["currency"] = currency
    return result


def _parse_microdata(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    result = _empty_product()

    def _itemprop(name: str) -> Optional[str]:
        tag = soup.find(attrs={"itemprop": name})
        if not tag:
            return None
        return (
            tag.get("content")
            or tag.get("value")
            or tag.get_text(strip=True)
            or None
        )

    result["name"] = _itemprop("name")
    result["description"] = _itemprop("description")
    result["price"] = _itemprop("price")
    result["currency"] = _itemprop("priceCurrency")
    result["rating"] = _itemprop("ratingValue")
    result["review_count"] = _itemprop("reviewCount")
    result["brand"] = _itemprop("brand") or _itemprop("manufacturer")
    result["image_url"] = _itemprop("image")
    result["sku"] = _itemprop("sku") or _itemprop("mpn")
    return result


def _format_price(price: Optional[str], currency: Optional[str]) -> Optional[str]:
    if not price:
        return None
    currency_symbols = {
        "VND": "₫", "USD": "$", "EUR": "€", "GBP": "£",
        "JPY": "¥", "KRW": "₩", "CNY": "¥", "SGD": "S$",
    }
    symbol = currency_symbols.get((currency or "").upper(), currency or "")
    if symbol and len(symbol) <= 1:
        return f"{symbol}{price}"
    return f"{price} {symbol}".strip()


def _format_rating(rating: Optional[str], review_count: Optional[str]) -> Optional[str]:
    if not rating:
        return None
    if review_count:
        return f"{rating} ({review_count} đánh giá)"
    return rating


def _extract_name_fallback(soup: BeautifulSoup, site_name: Optional[str]) -> Optional[str]:
    import re as _re

    h1 = soup.find("h1")
    if h1:
        name = h1.get_text(strip=True)
        if (
            name
            and len(name) > settings.extraction.product_h1_min_chars
            and not _is_generic_site_title(name, site_name)
        ):
            return name

    if soup.title and soup.title.string:
        raw_title = soup.title.string.strip()
        cleaned = _re.sub(r'\s*[\|–\-]\s*.{2,30}$', '', raw_title).strip()
        if not cleaned:
            cleaned = raw_title

        if _is_generic_site_title(cleaned, site_name):
            return None
        if len(cleaned) > settings.extraction.product_title_min_chars:
            return cleaned

    return None


def _extract_name_from_url_slug(url: str) -> Optional[str]:
    import re as _re
    from urllib.parse import unquote, urlparse

    path = unquote(urlparse(url).path or "")
    match = _re.search(r"/([^/]+?)-i\.\d+\.\d+$", path, _re.IGNORECASE)
    if not match:
        return None

    slug = match.group(1).replace("-", " ").replace("_", " ")
    cleaned = " ".join(slug.split()).strip()
    if (
        len(cleaned) > settings.extraction.product_title_min_chars
        and not _is_generic_site_title(cleaned)
    ):
        return cleaned
    return None


def extract_product_from_html(url: str, html: str) -> Dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")

    jsonld = _parse_jsonld(soup)
    og = _parse_opengraph(soup)
    micro = _parse_microdata(soup)

    product = _empty_product()
    _merge(product, jsonld)
    _merge(product, og)
    _merge(product, micro)

    if not product.get("name"):
        fallback_name = (
            _extract_name_fallback(soup, product.get("site_name"))
            or _extract_name_from_url_slug(url)
        )
        if fallback_name:
            product["name"] = fallback_name

    product["price_display"] = _format_price(product["price"], product["currency"])
    product["rating_display"] = _format_rating(product["rating"], product["review_count"])
    product["url"] = url

    has_name = bool(product.get("name"))
    has_price = bool(product.get("price"))
    if not has_name:
        product["extraction_note"] = "SPA_PARTIAL"
    elif not has_price:
        product.setdefault("extraction_note", "PRICE_NOT_AVAILABLE")

    return product


async def _jina_enrich_product(url: str, product: Dict[str, Any]) -> None:
    markdown = await fetch_jina_markdown(url, timeout=JINA_TIMEOUT_PRODUCT)
    if not markdown:
        return

    name_found = parse_title_from_markdown(markdown, strip_site_suffix=True)
    desc_found = parse_first_paragraph(markdown)

    if name_found and not _is_generic_site_title(name_found, product.get("site_name")) and not product.get("name"):
        product["name"] = name_found
        product["extraction_note"] = "JINA_PARTIAL"
    if desc_found and not product.get("description"):
        product["description"] = desc_found


async def fetch_and_extract_product(url: str) -> Dict[str, Any]:
    result = await fetch_html(
        url,
        max_bytes=settings.extraction.max_html_bytes,
        timeout_seconds=settings.extraction.fetch_timeout_seconds,
    )
    if result.error:
        raise RuntimeError(f"PRODUCT_FETCH_FAILED: {result.error}")
    if result.status_code >= 400:
        raise RuntimeError(f"PRODUCT_FETCH_FAILED: HTTP {result.status_code}")
    effective_url = result.final_url or url
    html = result.body.decode(result.charset or "utf-8", errors="replace")

    product = extract_product_from_html(effective_url, html)

    has_name = bool(product.get("name"))
    has_price = bool(product.get("price"))

    if not has_name:
        product["extraction_note"] = "SPA_PARTIAL"
        await _jina_enrich_product(effective_url, product)
        has_name = bool(product.get("name"))

    if not has_name:
        product["extraction_note"] = "SPA_PARTIAL"
    elif not has_price:
        if product.get("extraction_note") != "JINA_PARTIAL":
            product["extraction_note"] = "PRICE_NOT_AVAILABLE"
    else:
        product["extraction_note"] = "OK"

    return product

