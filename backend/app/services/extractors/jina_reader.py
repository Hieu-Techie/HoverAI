"""Compatibility facade for the Jina Reader gateway."""

from app.gateway.reader_gateway import (
    JINA_BASE_URL,
    JINA_MIN_TEXT_LENGTH,
    JINA_TIMEOUT_ARTICLE,
    JINA_TIMEOUT_PRODUCT,
    fetch_jina_markdown,
    parse_first_paragraph,
    parse_title_from_markdown,
)

__all__ = [
    "JINA_BASE_URL",
    "JINA_MIN_TEXT_LENGTH",
    "JINA_TIMEOUT_ARTICLE",
    "JINA_TIMEOUT_PRODUCT",
    "fetch_jina_markdown",
    "parse_first_paragraph",
    "parse_title_from_markdown",
]
