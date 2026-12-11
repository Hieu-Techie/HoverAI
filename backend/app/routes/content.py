from fastapi import APIRouter, HTTPException

from app.gateway.llm_gateway import set_llm_request_config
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

router = APIRouter()


@router.post("/api/extract-content", response_model=ContentExtractionResponse)
async def extract_content(request: ContentExtractionRequest):
    set_llm_request_config(request.llm_provider, request.llm_model, request.llm_base_url)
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
    set_llm_request_config(request.llm_provider, request.llm_model, request.llm_base_url)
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


@router.post("/api/extract-product", response_model=ProductExtractionResponse)
async def extract_product(request: ProductExtractionRequest):
    set_llm_request_config(request.llm_provider, request.llm_model, request.llm_base_url)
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


@router.post("/api/summarize-from-metadata", response_model=VideoMetadataResponse)
async def summarize_from_metadata(request: VideoMetadataRequest):
    set_llm_request_config(request.llm_provider, request.llm_model, request.llm_base_url)
    result = await summarize_video_metadata(
        title=request.title,
        description=request.description,
        channel=request.channel or "",
        platform=request.platform or "video",
        api_key=request.gemini_api_key,
    )
    return result
