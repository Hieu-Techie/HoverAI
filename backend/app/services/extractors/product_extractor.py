"""Module 3, FR3.2: trích xuất thông tin sản phẩm từ JSON-LD, OpenGraph và Microdata."""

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

# ---------------------------------------------------------------------------
# Kiểu dữ liệu chuẩn hóa đầu ra
# ---------------------------------------------------------------------------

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
    """Trả True nếu tiêu đề chỉ là tên sàn TMĐT, trang chủ hoặc màn hình đăng nhập."""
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
    """Ghi đè chỉ những trường chưa có trong base."""
    for key, value in update.items():
        if base.get(key) is None and value is not None:
            base[key] = value
    return base


# ---------------------------------------------------------------------------
# Lớp 1: JSON-LD Schema.org Product / Offer
# ---------------------------------------------------------------------------

def _extract_price_from_offer(offer: Any) -> tuple[Optional[str], Optional[str]]:
    """Trả về (price_str, currency) từ một Offer object hoặc list Offer."""
    if isinstance(offer, list):
        offer = offer[0] if offer else {}
    if not isinstance(offer, dict):
        return None, None
    price = offer.get("price") or offer.get("lowPrice")
    currency = offer.get("priceCurrency")
    return (str(price) if price is not None else None, currency)


def _extract_rating(aggregate: Any) -> tuple[Optional[str], Optional[str]]:
    """Trả về (rating_str, review_count) từ AggregateRating object."""
    if not isinstance(aggregate, dict):
        return None, None
    value = aggregate.get("ratingValue")
    best = aggregate.get("bestRating", settings.extraction.product_default_best_rating)
    count = aggregate.get("reviewCount") or aggregate.get("ratingCount")
    rating_str = f"{value}/{best}" if value is not None else None
    return rating_str, (str(count) if count is not None else None)


def _parse_jsonld(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    """FR3.2 lớp 1: đọc toàn bộ JSON-LD và trả về dict sản phẩm chuẩn hóa."""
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
            # Tên sản phẩm
            result["name"] = result["name"] or item.get("name")
            # Mô tả
            result["description"] = result["description"] or item.get("description")
            # Thương hiệu
            brand = item.get("brand")
            if isinstance(brand, dict):
                brand = brand.get("name")
            result["brand"] = result["brand"] or brand
            # Hình ảnh
            image = item.get("image")
            if isinstance(image, list):
                image = image[0] if image else None
            if isinstance(image, dict):
                image = image.get("url")
            result["image_url"] = result["image_url"] or image
            # SKU/GTIN
            result["sku"] = result["sku"] or item.get("sku") or item.get("gtin")
            # Giá từ offers
            price, currency = _extract_price_from_offer(item.get("offers"))
            result["price"] = result["price"] or price
            result["currency"] = result["currency"] or currency
            # Đánh giá
            rating, count = _extract_rating(item.get("aggregateRating"))
            result["rating"] = result["rating"] or rating
            result["review_count"] = result["review_count"] or count
            # Nếu đã đủ thông tin cơ bản thì dừng sớm
            if result["name"] and result["price"]:
                return result
    return result


# ---------------------------------------------------------------------------
# Lớp 2: OpenGraph + meta tags
# ---------------------------------------------------------------------------

def _meta(soup: BeautifulSoup, prop: str = "", name: str = "") -> Optional[str]:
    """Trả về content của thẻ <meta> theo property hoặc name."""
    tag = None
    if prop:
        tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"property": prop})
    if not tag and name:
        tag = soup.find("meta", attrs={"name": name})
    return (tag.get("content") or "").strip() or None if tag else None


def _parse_opengraph(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    """FR3.2 lớp 2: đọc OpenGraph và meta tags thông dụng.

    Không dùng <title> tag ở đây — sẽ được xử lý với logic strip suffix ở lớp 4.
    """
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

    # Giá: OpenGraph Commerce / Facebook / Shopee format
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


# ---------------------------------------------------------------------------
# Lớp 3: Microdata (itemprop)
# ---------------------------------------------------------------------------

def _parse_microdata(soup: BeautifulSoup) -> Dict[str, Optional[str]]:
    """FR3.2 lớp 3: đọc schema Microdata (itemprop attributes)."""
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


# ---------------------------------------------------------------------------
# Hàm tiện ích: format giá và đánh giá
# ---------------------------------------------------------------------------

def _format_price(price: Optional[str], currency: Optional[str]) -> Optional[str]:
    if not price:
        return None
    currency_symbols = {
        "VND": "₫", "USD": "$", "EUR": "€", "GBP": "£",
        "JPY": "¥", "KRW": "₩", "CNY": "¥", "SGD": "S$",
    }
    symbol = currency_symbols.get((currency or "").upper(), currency or "")
    # Nếu currency là ký hiệu đơn ký tự thì đặt trước, ngược lại đặt sau.
    if symbol and len(symbol) <= 1:
        return f"{symbol}{price}"
    return f"{price} {symbol}".strip()


def _format_rating(rating: Optional[str], review_count: Optional[str]) -> Optional[str]:
    if not rating:
        return None
    if review_count:
        return f"{rating} ({review_count} đánh giá)"
    return rating


# ---------------------------------------------------------------------------
# Entry-point công khai
# ---------------------------------------------------------------------------

def _extract_name_fallback(soup: BeautifulSoup, site_name: Optional[str]) -> Optional[str]:
    """Lớp 4: lấy tên sản phẩm từ thẻ h1 hoặc title nếu các lớp trước thất bại.

    Lọc bỏ các tiêu đề chung chung của website (VD: "Shopee | Mua sắm online").
    """
    import re as _re

    # Thử h1 trước — thường là tên sản phẩm trên trang chi tiết
    h1 = soup.find("h1")
    if h1:
        name = h1.get_text(strip=True)
        if (
            name
            and len(name) > settings.extraction.product_h1_min_chars
            and not _is_generic_site_title(name, site_name)
        ):
            return name

    # Thử thẻ <title> — lọc bỏ hậu tố thương hiệu site (VD: " | Shopee", " - Tiki")
    if soup.title and soup.title.string:
        raw_title = soup.title.string.strip()
        # Bỏ hậu tố "| SiteName" hoặc "- SiteName" ở cuối
        cleaned = _re.sub(r'\s*[\|–\-]\s*.{2,30}$', '', raw_title).strip()
        if not cleaned:
            cleaned = raw_title

        # Nếu kết quả chỉ là tên site/đăng nhập (ngắn hoặc trùng site_name) → bỏ qua
        if _is_generic_site_title(cleaned, site_name):
            return None
        if len(cleaned) > settings.extraction.product_title_min_chars:
            return cleaned

    return None


def _extract_name_from_url_slug(url: str) -> Optional[str]:
    """Lấy tên sản phẩm từ URL slug Shopee (dạng /ten-san-pham-i.shopId.itemId) khi HTML tĩnh bị trống."""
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
    """FR3.2: trích xuất thông tin sản phẩm từ HTML đã render.

    Thứ tự ưu tiên: JSON-LD → OpenGraph → Microdata → H1/Title fallback.
    Trả về dict chuẩn hóa với các trường đã format sẵn.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Chạy cả 3 lớp rồi merge theo thứ tự ưu tiên.
    jsonld = _parse_jsonld(soup)
    og = _parse_opengraph(soup)
    micro = _parse_microdata(soup)

    product = _empty_product()
    _merge(product, jsonld)
    _merge(product, og)
    _merge(product, micro)

    # Lớp 4: fallback h1/title hoặc URL slug nếu chưa có tên.
    if not product.get("name"):
        fallback_name = (
            _extract_name_fallback(soup, product.get("site_name"))
            or _extract_name_from_url_slug(url)
        )
        if fallback_name:
            product["name"] = fallback_name

    # Format lại các trường hiển thị.
    product["price_display"] = _format_price(product["price"], product["currency"])
    product["rating_display"] = _format_rating(product["rating"], product["review_count"])

    # Thông tin nguồn
    product["url"] = url

    # Đánh giá chất lượng dữ liệu trích xuất — giống logic trong fetch_and_extract_product.
    has_name = bool(product.get("name"))
    has_price = bool(product.get("price"))
    if not has_name:
        # Trang SPA chưa chạy JS → không có tên, không có giá.
        product["extraction_note"] = "SPA_PARTIAL"
    elif not has_price:
        # Có tên nhưng giá nằm trong JS → HTML tĩnh không đủ.
        product.setdefault("extraction_note", "PRICE_NOT_AVAILABLE")

    return product


async def _jina_enrich_product(url: str, product: Dict[str, Any]) -> None:
    """FR3.2 lớp 5: dùng jina_reader để render JS và lấy tên/mô tả sản phẩm cho SPA.

    Cập nhật product dict in-place. Không raise — nếu thất bại giữ nguyên product cũ.
    """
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
    """FR3.2: tải HTML từ URL rồi trích xuất sản phẩm (dùng khi extension không gửi HTML).

    Pipeline 5 lớp:
    1-3. JSON-LD / OpenGraph / Microdata từ HTML tĩnh
    4.   H1 / <title> tag fallback
    5.   Jina Reader (render JS) — chỉ khi các lớp trên thất bại (SPA_PARTIAL)

    Chỉ raise RuntimeError khi không thể kết nối mạng hoàn toàn.
    """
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
        # Lớp 5: Jina Reader — render JavaScript để lấy tên từ SPA.
        product["extraction_note"] = "SPA_PARTIAL"
        await _jina_enrich_product(effective_url, product)
        has_name = bool(product.get("name"))

    if not has_name:
        product["extraction_note"] = "SPA_PARTIAL"
    elif not has_price:
        # Giữ JINA_PARTIAL nếu đã được set bởi Jina
        if product.get("extraction_note") != "JINA_PARTIAL":
            product["extraction_note"] = "PRICE_NOT_AVAILABLE"
    else:
        product["extraction_note"] = "OK"

    return product

