"""FR4.1: chunk extracted documents, embed them, and persist them in ChromaDB."""

import asyncio
import hashlib
import threading
from typing import Any, AsyncIterator, Dict, List, Optional

from app.config import settings
from app.gateway.chroma_gateway import query_documents as query_chroma_documents
from app.gateway.chroma_gateway import upsert_documents
from app.gateway.embedder_gateway import embed_documents, embed_query
from app.gateway.gemini_gateway import (
    get_llm_request_config,
    resolve_llm_key,
    stream_gemini_sync,
)
from app.prompts.rag_prompts import build_rag_ask_prompt


class RagIndexingError(RuntimeError):
    """Raised when a document cannot be indexed for RAG."""


class RagQueryError(RuntimeError):
    """Raised when a semantic query cannot be processed."""


def chunk_text(text: str) -> List[str]:
    """Split text into overlapping token-sized chunks.

    Whitespace-separated tokens are used deliberately so chunking remains
    deterministic and does not load the embedding model twice.
    """
    tokens = text.split()
    if not tokens:
        return []

    chunk_size = settings.rag.chunk_size
    overlap = settings.rag.chunk_overlap
    step = chunk_size - overlap
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise RagIndexingError("RAG_INVALID_CHUNK_CONFIG")

    chunks = []
    for start in range(0, len(tokens), step):
        chunk = " ".join(tokens[start:start + chunk_size])
        if chunk:
            chunks.append(chunk)
        if start + chunk_size >= len(tokens):
            break
    return chunks


def _chunk_id(url: str, index: int, chunk: str) -> str:
    digest = hashlib.sha256(f"{url}:{index}:{chunk}".encode("utf-8")).hexdigest()
    return f"{url}::{index}::{digest[:settings.rag.chunk_id_hash_chars]}"


async def _run_blocking(function: Any, *args: Any) -> Any:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, function, *args)


async def add_document(
    url: str,
    text: str,
    title: str,
    content_type: str,
) -> Dict[str, Any]:
    """Index one extracted document and return counts for the caller."""
    chunks = chunk_text(text)
    if not chunks:
        raise RagIndexingError("RAG_DOCUMENT_EMPTY")

    metadata: List[Dict[str, Any]] = [
        {
            "url": url,
            "title": title,
            "source": url,
            "content_type": content_type,
            "chunk_index": index,
        }
        for index in range(len(chunks))
    ]
    ids = [_chunk_id(url, index, chunk) for index, chunk in enumerate(chunks)]
    embeddings = await _run_blocking(embed_documents, chunks)
    collection_size = await _run_blocking(
        upsert_documents,
        ids,
        chunks,
        embeddings,
        metadata,
    )
    return {
        "url": url,
        "chunks_added": len(chunks),
        "collection_size": collection_size,
        "embedding_model": settings.rag.embedding_model,
    }


def _distance_to_score(distance: float) -> float:
    """Convert Chroma distance to a stable relevance score in [0, 1]."""
    return max(0.0, min(1.0, 1.0 / (1.0 + max(0.0, distance))))


async def query_documents(question: str, url: str = "") -> Dict[str, Any]:
    """Embed a question and retrieve its nearest indexed chunks."""
    normalized_question = question.strip()
    if not normalized_question:
        raise RagQueryError("RAG_QUESTION_EMPTY")

    embedding = await _run_blocking(embed_query, normalized_question)
    result = await _run_blocking(
        query_chroma_documents,
        embedding,
        settings.rag.top_k_results,
        url,
    )
    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    chunks = [
        {
            "text": document,
            "score": _distance_to_score(float(distance)),
            "metadata": metadata or {},
        }
        for document, metadata, distance in zip(documents, metadatas, distances)
    ]
    return {"question": normalized_question, "chunks": chunks}


async def stream_answer(
    question: str,
    url: str = "",
    api_key: Optional[str] = None,
) -> AsyncIterator[str]:
    """Retrieve context and stream a grounded LLM answer."""
    key = resolve_llm_key(api_key)
    if not key:
        raise RagQueryError("GEMINI_API_KEY_REQUIRED")

    llm_ctx = get_llm_request_config()
    retrieval = await query_documents(question, url)
    prompt = build_rag_ask_prompt(question=retrieval["question"], chunks=retrieval["chunks"])
    queue: asyncio.Queue = asyncio.Queue()
    stop_event = threading.Event()
    loop = asyncio.get_running_loop()

    def _publish(item: Any) -> None:
        asyncio.run_coroutine_threadsafe(queue.put(item), loop).result()

    def _worker() -> None:
        try:
            for chunk in stream_gemini_sync(
                key,
                prompt,
                model=llm_ctx.get("model") or None,
                provider=llm_ctx.get("provider") or None,
                base_url=llm_ctx.get("base_url") or None,
            ):
                if stop_event.is_set():
                    break
                _publish(("chunk", chunk))
            _publish(("done", None))
        except Exception as error:
            _publish(("error", error))

    worker_future = loop.run_in_executor(None, _worker)
    output_length = 0
    deadline = loop.time() + settings.rag.stream_timeout_seconds
    try:
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise RagQueryError("RAG_STREAM_TIMEOUT")
            kind, payload = await asyncio.wait_for(queue.get(), timeout=remaining)
            if kind == "done":
                break
            if kind == "error":
                raise payload

            remaining_chars = settings.rag.max_output_chars - output_length
            if remaining_chars <= 0:
                break
            text = str(payload).replace("*", "")[:remaining_chars]
            output_length += len(text)
            if text:
                yield text
            if output_length >= settings.rag.max_output_chars:
                break
    finally:
        stop_event.set()
        if not worker_future.done():
            worker_future.cancel()
