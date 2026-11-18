"""Multi-provider LLM Gateway (Gemini, OpenAI, Anthropic Claude, OpenRouter, Groq, DeepSeek, Ollama, Custom)."""

import asyncio
import contextvars
import json
import logging
from typing import Any, Dict, Iterator, List, Optional

import httpx
from google import genai

from app.config import settings

logger = logging.getLogger(__name__)
GEMINI_MODEL = settings.gemini.model

_llm_request_ctx: contextvars.ContextVar[Dict[str, str]] = contextvars.ContextVar(
    "hoverai_llm_request_ctx",
    default={},
)


def set_llm_request_config(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
) -> None:
    """Bind per-request LLM provider/model/base_url in the current async context."""
    _llm_request_ctx.set(
        {
            "provider": (provider or "").strip().lower(),
            "model": (model or "").strip(),
            "base_url": (base_url or "").strip(),
        }
    )


def get_llm_request_config() -> Dict[str, str]:
    """Return the active per-request LLM configuration dictionary."""
    return dict(_llm_request_ctx.get() or {})


def _detect_provider(api_key: Optional[str], explicit_provider: Optional[str] = None) -> str:
    ctx = get_llm_request_config()
    provider = (explicit_provider or ctx.get("provider") or settings.gemini.provider or "gemini").strip().lower()
    if provider and provider != "gemini":
        return provider

    key = (api_key or "").strip()
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("sk-or-"):
        return "openrouter"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-") and not key.startswith("AIza"):
        return "openai"
    return provider or "gemini"


def resolve_llm_key(api_key: Optional[str] = None, explicit_provider: Optional[str] = None) -> Optional[str]:
    """Resolve BYOK API key with fallback to settings, or local placeholder for Ollama."""
    provider = _detect_provider(api_key, explicit_provider)
    key = (api_key or "").strip() or settings.gemini.api_key
    if not key and provider == "ollama":
        return settings.gemini.ollama_default_key
    return key or None


def _resolve_base_url(provider: str, explicit_base_url: Optional[str] = None) -> str:
    ctx = get_llm_request_config()
    custom_url = (explicit_base_url or ctx.get("base_url") or settings.gemini.base_url or "").strip()
    if custom_url:
        return custom_url.rstrip("/")

    provider_urls = {
        "openai": settings.gemini.openai_base_url,
        "anthropic": settings.gemini.anthropic_base_url,
        "openrouter": settings.gemini.openrouter_base_url,
        "groq": settings.gemini.groq_base_url,
        "deepseek": settings.gemini.deepseek_base_url,
        "ollama": settings.gemini.ollama_base_url,
        "custom": settings.gemini.openai_base_url,
    }
    return provider_urls.get(provider, "").rstrip("/")


def _resolve_model(provider: str, explicit_model: Optional[str] = None) -> str:
    ctx = get_llm_request_config()
    chosen = (explicit_model or ctx.get("model") or "").strip()
    if chosen:
        return chosen
    return settings.gemini.model


def _is_retryable_model_error(error: Exception) -> bool:
    message = str(error)
    return any(marker in message for marker in ("429", "404", "503", "RESOURCE_EXHAUSTED"))


def _model_chain(model: Optional[str] = None) -> List[str]:
    start_model = (model or "").strip() or settings.gemini.model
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
    """Generate content on Gemini using the configured model fallback chain."""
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


def _call_openai_compatible_sync(
    api_key: str,
    prompt: str,
    model: str,
    base_url: str,
) -> str:
    endpoint = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key and api_key != settings.gemini.ollama_default_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    with httpx.Client(timeout=settings.gemini.timeout_seconds) as client:
        response = client.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            return ""
        message = choices[0].get("message") or {}
        return (message.get("content") or "").strip()


def _stream_openai_compatible_sync(
    api_key: str,
    prompt: str,
    model: str,
    base_url: str,
) -> Iterator[str]:
    endpoint = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if api_key and api_key != settings.gemini.ollama_default_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
    }
    with httpx.Client(timeout=settings.gemini.timeout_seconds) as client:
        with client.stream("POST", endpoint, headers=headers, json=payload) as response:
            response.raise_for_status()
            for raw_line in response.iter_lines():
                line = raw_line.strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk_json = json.loads(data_str)
                    choices = chunk_json.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        text = delta.get("content") or ""
                        if text:
                            yield text
                except json.JSONDecodeError:
                    continue


def _call_anthropic_sync(
    api_key: str,
    prompt: str,
    model: str,
    base_url: str,
) -> str:
    endpoint = f"{base_url.rstrip('/')}/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": settings.gemini.anthropic_version,
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": settings.gemini.anthropic_max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    with httpx.Client(timeout=settings.gemini.timeout_seconds) as client:
        response = client.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        blocks = data.get("content") or []
        parts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
        return "".join(parts).strip()


def _stream_anthropic_sync(
    api_key: str,
    prompt: str,
    model: str,
    base_url: str,
) -> Iterator[str]:
    endpoint = f"{base_url.rstrip('/')}/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": settings.gemini.anthropic_version,
        "content-type": "application/json",
        "accept": "text/event-stream",
    }
    payload = {
        "model": model,
        "max_tokens": settings.gemini.anthropic_max_tokens,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
    }
    with httpx.Client(timeout=settings.gemini.timeout_seconds) as client:
        with client.stream("POST", endpoint, headers=headers, json=payload) as response:
            response.raise_for_status()
            for raw_line in response.iter_lines():
                line = raw_line.strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                try:
                    event_json = json.loads(data_str)
                    if event_json.get("type") == "content_block_delta":
                        delta = event_json.get("delta") or {}
                        text = delta.get("text") or ""
                        if text:
                            yield text
                except json.JSONDecodeError:
                    continue


def call_gemini_sync(
    api_key: str,
    prompt: str,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
) -> str:
    """Blocking text generation supporting Gemini, OpenAI-compatible, Anthropic, and Ollama."""
    eff_provider = _detect_provider(api_key, provider)
    eff_model = _resolve_model(eff_provider, model)
    eff_base_url = _resolve_base_url(eff_provider, base_url)

    if eff_provider == "anthropic":
        return _call_anthropic_sync(api_key, prompt, eff_model, eff_base_url)
    if eff_provider != "gemini":
        return _call_openai_compatible_sync(api_key, prompt, eff_model, eff_base_url)

    return generate_content_sync(genai.Client(api_key=api_key), prompt, eff_model)


def stream_gemini_sync(
    api_key: str,
    prompt: str,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
) -> Iterator[str]:
    """Yield streaming text chunks from the configured LLM provider."""
    eff_provider = _detect_provider(api_key, provider)
    eff_model = _resolve_model(eff_provider, model)
    eff_base_url = _resolve_base_url(eff_provider, base_url)

    if eff_provider == "anthropic":
        yield from _stream_anthropic_sync(api_key, prompt, eff_model, eff_base_url)
        return
    if eff_provider != "gemini":
        yield from _stream_openai_compatible_sync(api_key, prompt, eff_model, eff_base_url)
        return

    client = genai.Client(api_key=api_key)
    last_error: Optional[Exception] = None
    for attempt_model in _model_chain(eff_model):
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
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
) -> Optional[str]:
    """Async wrapper for text generation that does not block the event loop."""
    effective_timeout = timeout if timeout is not None else settings.gemini.timeout_seconds
    ctx = get_llm_request_config()
    eff_provider = provider or ctx.get("provider") or None
    eff_model = model or ctx.get("model") or None
    eff_base_url = base_url or ctx.get("base_url") or None
    try:
        loop = asyncio.get_running_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(
                None,
                call_gemini_sync,
                api_key,
                prompt,
                eff_model,
                eff_provider,
                eff_base_url,
            ),
            timeout=effective_timeout,
        )
    except asyncio.TimeoutError:
        logger.warning("LLM request timed out after %ss", effective_timeout)
        return None
    except Exception as error:
        logger.warning("LLM request failed: %s", error)
        return None
