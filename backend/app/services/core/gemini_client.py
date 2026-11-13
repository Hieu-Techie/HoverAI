"""Compatibility facade for the Gemini gateway."""

from app.gateway.gemini_gateway import (
    GEMINI_MODEL,
    call_gemini_async,
    call_gemini_sync,
    generate_content_sync,
    upload_audio_and_generate_sync,
)

__all__ = [
    "GEMINI_MODEL",
    "call_gemini_async",
    "call_gemini_sync",
    "generate_content_sync",
    "upload_audio_and_generate_sync",
]
