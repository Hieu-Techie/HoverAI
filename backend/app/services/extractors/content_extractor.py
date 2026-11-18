import asyncio
from typing import Any, Dict, Optional
import trafilatura
from bs4 import BeautifulSoup
from trafilatura import extract_metadata

try:
    from newspaper import Article
except ImportError:
    Article = None

from app.config import settings
from app.gateway.page_gateway import fetch_html
from app.gateway.reader_gateway import (
    JINA_TIMEOUT_ARTICLE,
    fetch_jina_markdown,
    parse_title_from_markdown,
)

class ContentExtractionError(Exception):
    """FR3.1: lỗi có mã để route trả nguyên nhân phù hợp cho client."""

    pass


def _is_bot_challenge(html: str) -> bool:
    """FR3.1: nhận diện một số trang challenge thay vì coi chúng là bài viết."""
    lowered_html = html.lower()
    visible_text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    return (
        "just a moment" in lowered_html
        or "cf-chl" in lowered_html
        or ("cloudflare" in lowered_html and len(visible_text) < settings.extraction.min_visible_text_chars)
    )


def _is_empty_document(html: str) -> bool:
    """FR3.1: nhận diện response chỉ có menu hoặc document chưa có nội dung."""
    soup = BeautifulSoup(html, "html.parser")
    visible_text = soup.get_text(" ", strip=True)
    return len(soup.select("p")) == 0 and len(visible_text) < settings.extraction.min_visible_text_chars


def _is_low_quality_content(text: str, html: str) -> bool:
    """FR3.1: nhận diện output thiên về menu thay vì nội dung chính."""
    soup = BeautifulSoup(html, "html.parser")
    text_length = len(text.strip())
    navigation_elements = len(soup.select("nav, header, footer, aside"))
    link_elements = len(soup.select("a"))
    navigation_text = " ".join(
        element.get_text(" ", strip=True)
        for element in soup.select("nav, header, footer, aside")
    )

    # Một bài ngắn vẫn hợp lệ; chỉ loại khi nó đi kèm nhiều cấu trúc điều hướng.
    if text_length < settings.extraction.low_quality_short_text_chars and (
        navigation_elements >= settings.extraction.low_quality_min_nav_elements
        or link_elements >= settings.extraction.low_quality_min_link_elements
    ):
        return True
    return bool(
        navigation_text
        and text_length < settings.extraction.min_visible_text_chars
        and len(navigation_text) / text_length > settings.extraction.low_quality_nav_ratio_threshold
    )

async def _fetch_html(url: str) -> str:
    """FR3.1: tải HTML, giới hạn kích thước và retry response rỗng/challenge."""
    max_html = settings.extraction.max_html_bytes
    max_retries = settings.extraction.fetch_max_retries
    for attempt in range(max_retries):
        result = await fetch_html(
            url,
            max_bytes=max_html,
            timeout_seconds=settings.extraction.fetch_timeout_seconds,
        )
        if result.error:
            raise ContentExtractionError(result.error)
        if result.status_code >= 400:
            raise ContentExtractionError(f"SOURCE_HTTP_{result.status_code}")
        if result.content_type and "html" not in result.content_type.lower():
            raise ContentExtractionError("SOURCE_NOT_HTML")
        if len(result.body) > max_html:
            raise ContentExtractionError("SOURCE_TOO_LARGE")
        html = result.body.decode(result.charset or "utf-8", errors="replace")
        if _is_bot_challenge(html) or _is_empty_document(html):
            if attempt < max_retries - 1:
                await asyncio.sleep(settings.extraction.fetch_retry_delay_seconds)
                continue
            if _is_bot_challenge(html):
                raise ContentExtractionError("SOURCE_BOT_CHALLENGE")
            raise ContentExtractionError("SOURCE_CONTENT_EMPTY")
        return html

    raise ContentExtractionError("SOURCE_BOT_CHALLENGE")


async def _extract_with_jina(url: str) -> Optional[Dict[str, Any]]:
    """FR3.1: fallback cuối dùng jina_reader khi nguồn/parser local thất bại."""
    markdown = await fetch_jina_markdown(url, timeout=JINA_TIMEOUT_ARTICLE)
    if not markdown:
        return None

    title = parse_title_from_markdown(markdown, strip_site_suffix=False) or ""
    return {
        "method": "jina_reader",
        "title": title,
        "text": markdown,
        "metadata": {},
        "url": url,
    }

def _metadata_to_dict(html: str) -> Dict[str, Optional[str]]:
    """FR3.1: lấy author, date, description, site, category và tags."""
    metadata = extract_metadata(html)
    if metadata is None:
        return {}
    return {
        "author": metadata.author,
        "date": metadata.date,
        "description": metadata.description,
        "sitename": metadata.sitename,
        "categories": metadata.categories,
        "tags": metadata.tags,
    }

def _extract_with_trafilatura(html: str) -> Optional[Dict[str, Any]]:
    """FR3.1: ưu tiên Trafilatura để loại menu, footer, quảng cáo và lấy bài chính."""
    text = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
        output_format="txt",
    )
    if not text or len(text.strip()) < settings.extraction.trafilatura_min_text_chars:
        return None
    metadata = _metadata_to_dict(html)
    document_metadata = extract_metadata(html)
    title = document_metadata.title if document_metadata else None
    return {
        "method": "trafilatura",
        "title": title or "",
        "text": text.strip(),
        "metadata": metadata,
    }

def _extract_with_newspaper(url: str, html: str) -> Optional[Dict[str, Any]]:
    """FR3.1: fallback Newspaper3k khi Trafilatura không lấy được nội dung."""
    if Article is None:
        return None
    article = Article(url)
    article.set_html(html)
    article.parse()
    text = (article.text or "").strip()
    if not text:
        soup = BeautifulSoup(html, "html.parser")
        content_root = soup.select_one("article, main") or soup
        text = "\n\n".join(
            paragraph.get_text(" ", strip=True)
            for paragraph in content_root.select("p")
            if paragraph.get_text(" ", strip=True)
        )
    if not text:
        return None
    return {
        "method": "newspaper3k",
        "title": (article.title or "").strip(),
        "text": text,
        "metadata": {
            "author": ", ".join(article.authors) if article.authors else None,
            "date": article.publish_date.isoformat() if article.publish_date else None,
            "description": None,
            "sitename": None,
            "categories": None,
            "tags": None,
        },
    }

def _extract_visible_dom_fallback(html: str) -> Optional[Dict[str, Any]]:
    """FR3.1: fallback bóc văn bản hiển thị từ DOM khi trang là dashboard/landing page không chuẩn thẻ <article>."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if (soup.title and soup.title.string) else ""
    for tag in soup.select("script, style, noscript, nav, footer"):
        tag.decompose()
    root = soup.select_one("article, main, .container") or soup.body or soup
    text = root.get_text("\n", strip=True)
    if len(text) < settings.extraction.trafilatura_min_text_chars:
        return None
    return {
        "method": "dom_visible_text",
        "title": title,
        "text": text,
        "metadata": _metadata_to_dict(html),
    }


async def extract_article_content(url: str) -> Dict[str, Any]:
    """FR3.1: luồng backend tự tải URL rồi trích xuất bài viết."""
    try:
        html = await _fetch_html(url)
        return await extract_article_content_from_html(url, html)
    except ContentExtractionError:
        result = await _extract_with_jina(url)
        if result is not None:
            return result
        raise


async def extract_article_content_from_html(
    url: str, html: str, page_title: str = ""
) -> Dict[str, Any]:
    """FR3.1: luồng ưu tiên cho extension với HTML đã được trình duyệt render."""
    if not html.strip():
        raise ContentExtractionError("HTML_EMPTY")
    if len(html.encode("utf-8")) > settings.extraction.max_html_bytes:
        raise ContentExtractionError("HTML_TOO_LARGE")
    if _is_bot_challenge(html):
        raise ContentExtractionError("SOURCE_BOT_CHALLENGE")

    result = _extract_with_trafilatura(html)
    if result is not None and (
        _is_low_quality_content(result["text"], html)
    ):
        result = None
    if result is None:
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(None, _extract_with_newspaper, url, html)
    if result is not None and _is_low_quality_content(result["text"], html):
        result = None
    if result is None and url.startswith(("http://", "https://")) and "localhost" not in url and "127.0.0.1" not in url:
        result = await _extract_with_jina(url)
    if result is None:
        result = _extract_visible_dom_fallback(html)
    if result is None:
        raise ContentExtractionError("CONTENT_NOT_FOUND")
    if not result["title"]:
        result["title"] = page_title.strip()
    result["url"] = url
    return result
