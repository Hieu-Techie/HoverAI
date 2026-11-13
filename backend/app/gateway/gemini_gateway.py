"""Gateway for Gemini text generation and Files API audio analysis."""

import asyncio
import logging
import os
import time
from typing import Any, Iterator, List, Optional

from google import genai

from app.config import settings

logger = logging.getLogger(__name__)
GEMINI_MODEL = settings.gemini.model

_MIME_MAP = {
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".webm": "audio/webm",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
}


def _is_retryable_model_error(error: Exception) -> bool:
    message = str(error)
    return any(marker in message for marker in ("429", "404", "503", "RESOURCE_EXHAUSTED"))


def _model_chain(model: Optional[str] = None) -> List[str]:
    start_model = model or GEMINI_MODEL
    return [start_model] + [
        candidate
        for candidate in settings.gemini.fallback_models
        if candidate != start_model
    ]


def generate_content_sync(
    client: Any,
    contents: Any,
    model: Optional[str] = None,
) -> str:
    """Generate content using the configured model fallback chain."""
    last_error: Optional[Exception] = None
    for attempt_model in _model_chain(model):
        try:
            response = client.models.generate_content(
                model=attempt_model,
                contents=contents,
            )
            return (response.text or "").strip()
        except Exception as error:
            if not _is_retryable_model_error(error):
                raise
            last_error = error
    raise RuntimeError(f"Tất cả Gemini models đều thất bại. Lỗi cuối: {last_error}") from last_error


def call_gemini_sync(api_key: str, prompt: str, model: Optional[str] = None) -> str:
    """Blocking text generation using an isolated per-request client."""
    return generate_content_sync(genai.Client(api_key=api_key), prompt, model)


def stream_gemini_sync(
    api_key: str,
    prompt: str,
    model: Optional[str] = None,
) -> Iterator[str]:
    """Yield Gemini streaming text chunks using an isolated BYOK client."""
    client = genai.Client(api_key=api_key)
    last_error: Optional[Exception] = None
    for attempt_model in _model_chain(model):
        emitted = False
        try:
            response_stream = client.models.generate_content_stream(
                model=attempt_model,
                contents=prompt,
            )
            for response in response_stream:
                text = getattr(response, "text", "") or ""
                if text:
                    emitted = True
                    yield text
            return
        except Exception as error:
            if emitted or not _is_retryable_model_error(error):
                raise
            last_error = error
    raise RuntimeError(f"Tất cả Gemini models streaming đều thất bại. Lỗi cuối: {last_error}") from last_error


async def call_gemini_async(
    api_key: str,
    prompt: str,
    timeout: Optional[int] = None,
    model: Optional[str] = None,
) -> Optional[str]:
    """Async wrapper for text generation that does not block the event loop."""
    effective_timeout = timeout if timeout is not None else settings.gemini.timeout_seconds
    try:
        loop = asyncio.get_running_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(None, call_gemini_sync, api_key, prompt, model),
            timeout=effective_timeout,
        )
    except asyncio.TimeoutError:
        logger.warning("Gemini request timed out after %ss", effective_timeout)
        return None
    except Exception as error:
        logger.warning("Gemini request failed: %s", error)
        return None


def upload_audio_and_generate_sync(
    audio_path: str,
    prompt: str,
    api_key: str,
    model: Optional[str] = None,
) -> str:
    """Upload audio, wait for processing, generate analysis, and clean up."""
    client = genai.Client(api_key=api_key)
    ext = os.path.splitext(audio_path)[1].lower()
    mime_type = _MIME_MAP.get(ext, "audio/mpeg")
    file_ref = None

    try:
        logger.info("FR3.5: upload audio lên Gemini Files API (%s, %s)", ext, mime_type)
        file_ref = client.files.upload(
            file=audio_path,
            config={"mime_type": mime_type, "display_name": "hoverai_audio"},
        )

        waited = 0
        while waited < settings.deepscan.upload_wait_timeout_seconds:
            state_name = getattr(getattr(file_ref, "state", None), "name", None) or ""
            if state_name != "PROCESSING":
                break
            time.sleep(2)
            waited += 2
            try:
                file_ref = client.files.get(name=file_ref.name)
            except Exception:
                break

        state_final = getattr(getattr(file_ref, "state", None), "name", "UNKNOWN")
        if state_final == "FAILED":
            raise RuntimeError("AUDIO_FILE_PROCESSING_FAILED")

        return generate_content_sync(client, [file_ref, prompt], model)
    finally:
        if file_ref is not None:
            try:
                client.files.delete(name=file_ref.name)
            except Exception as error:
                logger.warning("FR3.5: không xóa được file Gemini: %s", error)
