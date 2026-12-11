from pydantic import BaseModel, HttpUrl
from typing import Optional, Any

class BaseResponse(BaseModel):
    success: bool = True
    data: Optional[Any] = None
    error: Optional[str] = None

class URLRequest(BaseModel):
    url: HttpUrl

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
