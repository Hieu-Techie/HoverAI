from pydantic import BaseModel, Field, HttpUrl
from typing import Optional

from app.config import settings

class ContentExtractionRequest(BaseModel):
    url: HttpUrl
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)

class ContentExtractionResponse(BaseModel):
    url: HttpUrl
    method: str
    title: str
    text: str
    metadata: dict
    content_type: str
    summary: Optional[str] = None

class HtmlContentExtractionRequest(BaseModel):
    url: HttpUrl
    html: str = Field(min_length=1, max_length=settings.extraction.max_html_bytes)
    page_title: str = Field(default="", max_length=settings.extraction.page_title_max_chars)
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)
