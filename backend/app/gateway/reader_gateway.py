"""Gateway for fetching and reading rendered Markdown through Jina Reader."""

import asyncio
import re
from typing import Optional

import httpx

from app.config import settings

JINA_BASE_URL = settings.extraction.jina_base_url
JINA_TIMEOUT_ARTICLE = settings.extraction.jina_timeout_article
JINA_TIMEOUT_PRODUCT = settings.extraction.jina_timeout_product
JINA_MIN_TEXT_LENGTH = settings.extraction.jina_min_text_length

_JINA_HEADERS = {
    "Accept": "text/markdown, text/plain;q=0.9, */*;q=0.8",
    "X-Return-Format": "markdown",
}
_SITE_SUFFIX_RE = re.compile(r"\s*[|\u2013\-]\s*[^|\u2013\-]{2,40}$")


async def fetch_jina_markdown(url: str, timeout: Optional[int] = None) -> Optional[str]:
    """Fetch rendered Markdown from Jina Reader, or return None on failure."""
    jina_url = f"{JINA_BASE_URL}/{url}"

    def _fetch_sync() -> Optional[str]:
        try:
            response = httpx.get(
                jina_url,
                headers=_JINA_HEADERS,
                timeout=timeout or JINA_TIMEOUT_PRODUCT,
                follow_redirects=True,
            )
            if response.status_code >= 400:
                return None
            text = response.text.strip()
            return text if len(text) >= JINA_MIN_TEXT_LENGTH else None
        except Exception:
            return None

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _fetch_sync)


def parse_title_from_markdown(markdown: str, strip_site_suffix: bool = False) -> Optional[str]:
    """Extract a title from Jina metadata or the first Markdown heading."""
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        candidate: Optional[str] = None
        if stripped.lower().startswith("title:"):
            candidate = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("#"):
            candidate = stripped.lstrip("#").strip()
        if candidate:
            if strip_site_suffix:
                candidate = _SITE_SUFFIX_RE.sub("", candidate).strip()
            if len(candidate) > settings.extraction.jina_title_min_chars:
                return candidate[:settings.extraction.jina_title_max_chars]
    return None


def parse_first_paragraph(
    markdown: str,
    min_len: Optional[int] = None,
    max_len: Optional[int] = None,
) -> Optional[str]:
    """Extract the first meaningful paragraph from Jina Markdown."""
    effective_min_len = min_len or settings.extraction.jina_paragraph_min_chars
    effective_max_len = max_len or settings.extraction.jina_paragraph_max_chars
    for line in markdown.splitlines():
        stripped = line.strip()
        if (
            len(stripped) >= effective_min_len
            and not stripped.startswith("#")
            and not stripped.startswith("!")
            and not stripped.startswith("[")
            and not stripped.startswith("|")
            and "http" not in stripped[:settings.extraction.jina_url_prefix_check_chars]
        ):
            return stripped[:effective_max_len]
    return None
