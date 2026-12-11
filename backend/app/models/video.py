from pydantic import BaseModel, Field, HttpUrl
from typing import Optional

from app.config import settings

class VideoMetadataRequest(BaseModel):
    url: HttpUrl
    title: str = Field(default="", max_length=settings.extraction.page_title_max_chars)
    description: str = Field(default="", max_length=settings.extraction.video_description_input_max_chars)
    channel: str = Field(default="", max_length=settings.extraction.channel_max_chars)
    platform: str = Field(default="video", max_length=settings.extraction.platform_max_chars)
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)
    llm_provider: Optional[str] = Field(default=None, max_length=settings.llm.provider_max_chars)
    llm_model: Optional[str] = Field(default=None, max_length=settings.llm.model_name_max_chars)
    llm_base_url: Optional[str] = Field(default=None, max_length=settings.llm.base_url_max_chars)

class VideoMetadataResponse(BaseModel):
    title_vi: Optional[str] = None
    summary: Optional[str] = None
    is_prediction: bool = True
    warning: str = ""
