from typing import Any, Dict, Optional

from app.prompts.article_prompts import detect_headline_manipulation
from app.services.dispatch.content_classifier import ContentType, detect_content_type
from app.services.extractors.content_extractor import (
    ContentExtractionError,
    extract_article_content,
    extract_article_content_from_html,
)
from app.services.summarizers.article_summarizer import summarize_article
from app.services.extractors.product_extractor import (
    extract_product_from_html,
    fetch_and_extract_product,
)
from app.services.summarizers.product_summarizer import summarize_product
from app.services.summarizers.video_summarizer import summarize_video


class UnsupportedContentTypeError(Exception):
    def __init__(self, content_type: ContentType):
        self.content_type = content_type
        super().__init__(f"CONTENT_TYPE_{content_type.value.upper()}_UNSUPPORTED")


async def _dispatch_article(
    result: Dict[str, Any],
    content_type: ContentType,
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    result["content_type"] = content_type.value
    original_title = result.get("title", "")
    article_text = result.get("text", "")
    metadata = dict(result.get("metadata") or {})
    if original_title:
        metadata.setdefault("title_original", original_title)

    llm_result = await summarize_article(
        original_title,
        article_text,
        gemini_api_key,
    )
    clickbait_warning: Optional[str] = None
    if isinstance(llm_result, dict):
        result["summary"] = llm_result.get("summary")
        clickbait_warning = llm_result.get("clickbait_warning")
        title_vi = llm_result.get("title_vi")
        if title_vi:
            result["title_vi"] = title_vi
            result["title"] = title_vi
    else:
        result["summary"] = llm_result
        clickbait_warning = detect_headline_manipulation(original_title, article_text)

    if clickbait_warning:
        metadata["is_clickbait"] = True
        metadata["clickbait_warning"] = clickbait_warning
    else:
        metadata["is_clickbait"] = False

    result["metadata"] = metadata
    return result


def _product_to_unified_response(
    product: Dict[str, Any],
    summary: Optional[str],
    url: str,
    name_vi: Optional[str] = None,
) -> Dict[str, Any]:
    display_name = name_vi or product.get("name") or "Sản phẩm"
    return {
        "url": url,
        "method": "structured_data",
        "title": display_name,
        "text": product.get("description") or "",
        "metadata": {
            "price": product.get("price"),
            "price_display": product.get("price_display"),
            "currency": product.get("currency"),
            "rating": product.get("rating"),
            "rating_display": product.get("rating_display"),
            "review_count": product.get("review_count"),
            "brand": product.get("brand"),
            "image_url": product.get("image_url"),
            "site_name": product.get("site_name"),
            "sku": product.get("sku"),
            "extraction_note": product.get("extraction_note"),
            "name_original": product.get("name"),
        },
        "content_type": ContentType.PRODUCT.value,
        "summary": summary,
    }


async def _dispatch_product_from_html(
    url: str,
    html: str,
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    product = extract_product_from_html(url, html)
    llm_result = await summarize_product(product, gemini_api_key)
    summary = llm_result.get("summary") if isinstance(llm_result, dict) else llm_result
    name_vi = llm_result.get("name_vi") if isinstance(llm_result, dict) else None
    return _product_to_unified_response(product, summary, url, name_vi)


async def _dispatch_product_from_url(
    url: str,
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    product = await fetch_and_extract_product(url)
    llm_result = await summarize_product(product, gemini_api_key)
    summary = llm_result.get("summary") if isinstance(llm_result, dict) else llm_result
    name_vi = llm_result.get("name_vi") if isinstance(llm_result, dict) else None
    return _product_to_unified_response(product, summary, url, name_vi)


async def dispatch_product_endpoint(
    url: str,
    html: Optional[str],
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    product = (
        extract_product_from_html(url, html)
        if html
        else await fetch_and_extract_product(url)
    )
    summary = await summarize_product(product, gemini_api_key)
    return {
        "url": url,
        "content_type": "product",
        "name": product.get("name"),
        "brand": product.get("brand"),
        "price": product.get("price"),
        "price_display": product.get("price_display"),
        "currency": product.get("currency"),
        "rating": product.get("rating"),
        "rating_display": product.get("rating_display"),
        "review_count": product.get("review_count"),
        "description": product.get("description"),
        "image_url": product.get("image_url"),
        "site_name": product.get("site_name"),
        "sku": product.get("sku"),
        "summary": summary.get("summary") if isinstance(summary, dict) else summary,
    }


async def _dispatch_video(
    url: str,
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    from app.services.extractors.video_extractor import extract_video_info  

    video = await extract_video_info(url)
    platform = video.get("platform", "video")

    llm_result = await summarize_video(
        title=video.get("title", ""),
        transcript=video.get("transcript"),
        description=video.get("description"),
        channel=video.get("channel", ""),
        is_auto_generated=bool(video.get("is_auto_generated")),
        platform=platform,
        api_key=gemini_api_key,
    )
    title_display = (
        (llm_result.get("title_vi") if isinstance(llm_result, dict) else None)
        or video.get("title")
        or f"Video {platform}"
    )
    summary = (
        llm_result.get("summary") if isinstance(llm_result, dict) else None
    )
    clickbait_warning = (
        llm_result.get("clickbait_warning") if isinstance(llm_result, dict) else None
    )

    note = video.get("note")  # None = transcript đầy đủ, còn lại là thiếu/lỗi
    method = "youtube_transcript" if video.get("video_id") else "video_metadata"

    is_prediction = note is not None

    return {
        "url": url,
        "method": method,
        "content_type": ContentType.VIDEO.value,
        "title": title_display,
        "text": video.get("transcript") or video.get("description") or "",
        "summary": summary,
        "metadata": {
            "platform": platform,
            "video_id": video.get("video_id"),
            "channel": video.get("channel"),
            "thumbnail_url": video.get("thumbnail_url"),
            "transcript_language": video.get("transcript_language"),
            "transcript_length": video.get("transcript_length", 0),
            "is_auto_generated": video.get("is_auto_generated"),
            "extraction_note": note,
            "is_prediction": is_prediction,
            "title_original": video.get("title"),
            "is_clickbait": bool(clickbait_warning),
            "clickbait_warning": clickbait_warning,
        },
    }


async def dispatch_url_content(
    url: str, gemini_api_key: Optional[str] = None
) -> Dict[str, Any]:
    content_type = detect_content_type(url)
    if content_type == ContentType.VIDEO:
        return await _dispatch_video(url, gemini_api_key)
    if content_type == ContentType.PRODUCT:
        return await _dispatch_product_from_url(url, gemini_api_key)
    result = await extract_article_content(url)
    return await _dispatch_article(result, content_type, gemini_api_key)


async def dispatch_html_content(
    url: str,
    html: str,
    page_title: str = "",
    gemini_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    content_type = detect_content_type(url, html)
    if content_type == ContentType.VIDEO:
        return await _dispatch_video(url, gemini_api_key)
    if content_type == ContentType.PRODUCT:
        return await _dispatch_product_from_html(url, html, gemini_api_key)
    result = await extract_article_content_from_html(url, html, page_title)
    return await _dispatch_article(result, content_type, gemini_api_key)
