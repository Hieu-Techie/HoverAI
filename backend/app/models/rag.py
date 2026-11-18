"""Pydantic models for the RAG pipeline."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import settings


class RagDocumentRequest(BaseModel):
    """A piece of extracted content to index for contextual Q&A."""

    url: str = Field(..., min_length=1, max_length=settings.extraction.page_title_max_chars)
    text: str = Field(..., min_length=1)
    title: str = Field(default="", max_length=settings.extraction.page_title_max_chars)
    content_type: str = Field(default="article", max_length=settings.extraction.platform_max_chars)


class RagDocumentResponse(BaseModel):
    """Indexing result for a RAG document."""

    url: str
    chunks_added: int
    collection_size: int
    embedding_model: Optional[str] = None


class RagQueryRequest(BaseModel):
    """A semantic search query over indexed document chunks."""

    question: str = Field(..., min_length=1, max_length=settings.rag.question_max_chars)
    url: Optional[str] = Field(default=None, max_length=settings.extraction.page_title_max_chars)


class RagChunkResult(BaseModel):
    """One retrieved chunk with a normalized relevance score."""

    text: str
    score: float = Field(ge=0, le=1)
    metadata: Dict


class RagQueryResponse(BaseModel):
    """Semantic search results ordered by relevance."""

    question: str
    chunks: List[RagChunkResult]


class RagAskRequest(BaseModel):
    """A grounded question whose answer is returned as an SSE stream."""

    question: str = Field(..., min_length=1, max_length=settings.rag.question_max_chars)
    url: Optional[str] = Field(default=None, max_length=settings.extraction.page_title_max_chars)
    gemini_api_key: Optional[str] = Field(
        default=None,
        max_length=settings.extraction.api_key_max_chars,
    )
    llm_provider: Optional[str] = Field(
        default=None,
        max_length=settings.gemini.provider_max_chars,
    )
    llm_model: Optional[str] = Field(
        default=None,
        max_length=settings.gemini.model_name_max_chars,
    )
    llm_base_url: Optional[str] = Field(
        default=None,
        max_length=settings.gemini.base_url_max_chars,
    )
