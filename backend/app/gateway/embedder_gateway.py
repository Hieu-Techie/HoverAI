"""Gateway for local sentence-transformers embeddings."""

from threading import Lock
from typing import Any, List, Optional

from app.config import settings

_model: Optional[Any] = None
_model_lock = Lock()


def _get_model() -> Any:
    """Load the embedding model once, only when FR4.1 is first used."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(settings.rag.embedding_model)
    return _model


def embed_documents(documents: List[str]) -> List[List[float]]:
    """Create normalized embeddings for document chunks."""
    if not documents:
        return []
    embeddings = _get_model().encode(
        documents,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    return embeddings.tolist()


def embed_query(question: str) -> List[float]:
    """Create one normalized embedding for a semantic search question."""
    embeddings = embed_documents([question])
    return embeddings[0]
