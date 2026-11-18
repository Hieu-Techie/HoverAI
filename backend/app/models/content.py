from pydantic import BaseModel, Field, HttpUrl
from typing import Optional

from app.config import settings

class ContentExtractionRequest(BaseModel):
    url: HttpUrl
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)
    llm_provider: Optional[str] = Field(default=None, max_length=settings.gemini.provider_max_chars)
    llm_model: Optional[str] = Field(default=None, max_length=settings.gemini.model_name_max_chars)
    llm_base_url: Optional[str] = Field(default=None, max_length=settings.gemini.base_url_max_chars)

class ContentExtractionResponse(BaseModel):
    url: str
    method: str
    title: str
    text: str
    metadata: dict
    content_type: str
    summary: Optional[str] = None

class HtmlContentExtractionRequest(BaseModel):
    url: str = Field(min_length=1, max_length=settings.extraction.page_title_max_chars)
    html: str = Field(min_length=1, max_length=settings.extraction.max_html_bytes)
    page_title: str = Field(default="", max_length=settings.extraction.page_title_max_chars)
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)
    llm_provider: Optional[str] = Field(default=None, max_length=settings.gemini.provider_max_chars)
    llm_model: Optional[str] = Field(default=None, max_length=settings.gemini.model_name_max_chars)
    llm_base_url: Optional[str] = Field(default=None, max_length=settings.gemini.base_url_max_chars)
