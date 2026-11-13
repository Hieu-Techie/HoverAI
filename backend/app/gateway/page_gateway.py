"""Gateway for fetching public HTML pages."""

import asyncio
from dataclasses import dataclass
from typing import Optional

import aiohttp

from app.config import settings


@dataclass
class PageFetchResult:
    """Normalized result of one external HTML request."""

    status_code: int = 0
    content_type: str = ""
    body: bytes = b""
    charset: Optional[str] = None
    final_url: str = ""
    error: Optional[str] = None


async def fetch_html(url: str, max_bytes: int, timeout_seconds: int) -> PageFetchResult:
    """Fetch HTML bytes; transport errors are returned as stable error codes."""
    headers = {
        "User-Agent": settings.extraction.page_user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": settings.extraction.page_accept_language,
    }
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(
                url,
                allow_redirects=True,
                max_redirects=settings.extraction.page_max_redirects,
            ) as response:
                body = await response.content.read(max_bytes + 1)
                return PageFetchResult(
                    status_code=response.status,
                    content_type=response.headers.get("Content-Type", ""),
                    body=body,
                    charset=response.charset,
                    final_url=str(response.url),
                )
    except asyncio.TimeoutError:
        return PageFetchResult(error="SOURCE_TIMEOUT")
    except aiohttp.ClientError:
        return PageFetchResult(error="SOURCE_UNAVAILABLE")
    except Exception:
        return PageFetchResult(error="SOURCE_UNAVAILABLE")
