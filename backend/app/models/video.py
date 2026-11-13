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

class VideoMetadataResponse(BaseModel):
    """FR3.4: kết quả tóm tắt dự đoán với cảnh báo clickbait."""
    title_vi: Optional[str] = None
    summary: Optional[str] = None
    is_prediction: bool = True
    warning: str = ""

class DeepScanRequest(BaseModel):
    url: HttpUrl
    gemini_api_key: Optional[str] = Field(default=None, max_length=settings.extraction.api_key_max_chars)
    yt_cookie_header: Optional[str] = Field(default=None, max_length=settings.deepscan.cookie_header_max_chars)

class DeepScanResponse(BaseModel):
    url: str
    title: str
    title_vi: Optional[str] = None
    summary: Optional[str] = None
    key_points: Optional[str] = None
    duration: Optional[int] = None
    channel: Optional[str] = None
    platform: Optional[str] = None
    is_deep_scan: bool = True
