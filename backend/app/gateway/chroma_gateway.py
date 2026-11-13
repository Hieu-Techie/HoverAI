"""Gateway for the local persistent ChromaDB vector store."""

from threading import Lock
from typing import Any, Dict, List

import chromadb

from app.config import settings

_client = None
_collection = None
_collection_lock = Lock()


def _get_collection() -> Any:
    """Create the persistent Chroma collection lazily (thread-safe)."""
    global _client, _collection
    if _collection is None:
        with _collection_lock:
            if _collection is None:  # double-checked locking
                _client = chromadb.PersistentClient(path=settings.rag.persist_dir)
                _collection = _client.get_or_create_collection(
                    name=settings.rag.collection_name,
                )
    return _collection


def upsert_documents(
    ids: List[str],
    documents: List[str],
    embeddings: List[List[float]],
    metadatas: List[Dict[str, Any]],
) -> int:
    """Upsert embedded chunks and return the collection size."""
    if not ids:
        return _get_collection().count()
    collection = _get_collection()
    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return collection.count()


def query_documents(
    embedding: List[float],
    top_k: int,
    url: str = "",
) -> Dict[str, List]:
    """Query nearest chunks, optionally restricted to one source URL."""
    if top_k <= 0:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}

    collection = _get_collection()
    collection_size = collection.count()
    if collection_size == 0:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}

    where = {"url": url} if url else None
    query = collection.query(
        query_embeddings=[embedding],
        n_results=min(top_k, collection_size),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    return {
        "documents": query.get("documents", [[]]),
        "metadatas": query.get("metadatas", [[]]),
        "distances": query.get("distances", [[]]),
    }
