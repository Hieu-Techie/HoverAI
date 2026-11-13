from fastapi import APIRouter, HTTPException

from app.models.content import ContentExtractionRequest, ContentExtractionResponse, HtmlContentExtractionRequest
from app.models.product import ProductExtractionRequest, ProductExtractionResponse
from app.models.video import VideoMetadataRequest, VideoMetadataResponse
from app.services.dispatch.content_dispatcher import (
    UnsupportedContentTypeError,
    dispatch_html_content,
    dispatch_product_endpoint,
    dispatch_url_content,
)
from app.services.extractors.content_extractor import ContentExtractionError
from app.services.summarizers.video_summarizer import summarize_video_metadata

# Module 3, FR3.1/FR3.2/FR3.3/FR3.4: API nhận URL hoặc HTML đã được Chrome render.
router = APIRouter()


# ---------------------------------------------------------------------------
# FR3.1 — bài viết
# ---------------------------------------------------------------------------


@router.post("/api/extract-content", response_model=ContentExtractionResponse)
async def extract_content(request: ContentExtractionRequest):
    """FR3.1/FR3.2: nhận URL và chuyển việc xử lý cho content dispatcher."""
    try:
        return await dispatch_url_content(str(request.url), request.gemini_api_key)
    except UnsupportedContentTypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ContentExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/extract-content-from-html", response_model=ContentExtractionResponse)
async def extract_content_from_html(request: HtmlContentExtractionRequest):
    """FR3.1/FR3.2: nhận DOM đã render và chuyển việc xử lý cho content dispatcher."""
    try:
        return await dispatch_html_content(
            str(request.url),
            request.html,
            request.page_title,
            request.gemini_api_key,
        )
    except UnsupportedContentTypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ContentExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# FR3.2 — endpoint riêng cho sản phẩm (gọi trực tiếp, bypass classifier)
# ---------------------------------------------------------------------------




@router.post("/api/extract-product", response_model=ProductExtractionResponse)
async def extract_product(request: ProductExtractionRequest):
    """FR3.2: trích xuất thông tin sản phẩm trực tiếp — không qua classifier.

    Dùng HTML đã render (nếu extension gửi) hoặc tự tải HTML từ URL.
    Endpoint này luôn xử lý như sản phẩm bất kể classifier phân loại gì.
    """
    try:
        return await dispatch_product_endpoint(
            url=str(request.url),
            html=request.html,
            gemini_api_key=request.gemini_api_key,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PRODUCT_EXTRACTION_ERROR: {exc}") from exc


# ---------------------------------------------------------------------------
# FR3.4 — tóm tắt dự đoán từ tiêu đề/mô tả (không có transcript)
# ---------------------------------------------------------------------------


@router.post("/api/summarize-from-metadata", response_model=VideoMetadataResponse)
async def summarize_from_metadata(request: VideoMetadataRequest):
    """FR3.4: tóm tắt video từ tiêu đề/mô tả khi không có transcript thực.

    Luôn đánh dấu is_prediction=True và kèm cảnh báo clickbait.
    Dùng khi FR3.3 không lấy được transcript (video tắt phụ đề, nền tảng không hỗ trợ...).
    """
    result = await summarize_video_metadata(
        title=request.title,
        description=request.description,
        channel=request.channel or "",
        platform=request.platform or "video",
        api_key=request.gemini_api_key,
    )
    return result
