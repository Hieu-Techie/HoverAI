"""FR4.1-FR4.3 RAG endpoints."""

import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.gateway.gemini_gateway import resolve_llm_key, set_llm_request_config
from app.models.rag import (
    RagAskRequest,
    RagDocumentRequest,
    RagDocumentResponse,
    RagQueryRequest,
    RagQueryResponse,
)
from app.services.rag.rag_service import (
    RagIndexingError,
    RagQueryError,
    add_document,
    query_documents,
    stream_answer,
)

router = APIRouter()


@router.post("/api/rag/add-documents", response_model=RagDocumentResponse)
async def add_rag_document(request: RagDocumentRequest):
    """Validate and index one extracted document for later contextual Q&A."""
    try:
        return await add_document(
            url=str(request.url),
            text=request.text,
            title=request.title,
            content_type=request.content_type,
        )
    except RagIndexingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG_INDEXING_ERROR: {exc}") from exc


@router.post("/api/rag/query", response_model=RagQueryResponse)
async def query_rag_documents(request: RagQueryRequest):
    """Validate a question and return its nearest indexed document chunks."""
    try:
        return await query_documents(
            question=request.question,
            url=str(request.url) if request.url else "",
        )
    except RagQueryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG_QUERY_ERROR: {exc}") from exc


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/api/rag/ask")
async def ask_rag(request: Request, body: RagAskRequest):
    """Stream a grounded answer as Server-Sent Events."""
    set_llm_request_config(body.llm_provider, body.llm_model, body.llm_base_url)
    if not resolve_llm_key(body.gemini_api_key, body.llm_provider):
        raise HTTPException(status_code=400, detail="GEMINI_API_KEY_REQUIRED")

    async def event_stream():
        output_length = 0
        try:
            async for text in stream_answer(
                question=body.question,
                url=str(body.url) if body.url else "",
                api_key=body.gemini_api_key,
            ):
                if await request.is_disconnected():
                    return
                output_length += len(text)
                yield _sse_event("token", {"text": text})
            if not await request.is_disconnected():
                yield _sse_event("done", {"chars": output_length})
        except RagQueryError as exc:
            yield _sse_event("error", {"code": str(exc)})
        except Exception:
            yield _sse_event("error", {"code": "RAG_STREAM_ERROR"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
