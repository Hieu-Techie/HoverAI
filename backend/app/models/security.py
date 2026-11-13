from pydantic import BaseModel, Field, HttpUrl
from app.config import settings

class URLCheckRequest(BaseModel):
    url: HttpUrl

class URLSafetyResponse(BaseModel):
    safe: bool
    threat_type: str

class PhishingRequest(BaseModel):
    href_url: HttpUrl
    anchor_text: str = Field(min_length=1, max_length=settings.safety.anchor_text_max_chars)

class PhishingResponse(BaseModel):
    is_phishing: bool
    mismatch_warning: str
