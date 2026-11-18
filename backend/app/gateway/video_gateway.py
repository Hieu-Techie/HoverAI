"""Gateway for video platform metadata HTTP requests."""

from typing import Dict, Optional
from urllib.parse import urlparse

import aiohttp
from bs4 import BeautifulSoup

from app.config import settings

_OEMBED_PROVIDERS: Dict[str, str] = {
    "youtube.com": "https://www.youtube.com/oembed",
    "youtu.be": "https://www.youtube.com/oembed",
    "vimeo.com": "https://vimeo.com/api/oembed.json",
    "dailymotion.com": "https://www.dailymotion.com/services/oembed",
    "tiktok.com": "https://www.tiktok.com/oembed",
    "twitch.tv": "https://www.twitch.tv/oembed",
}


def _provider_endpoint(hostname: str) -> Optional[str]:
    host = hostname.lower().removeprefix("www.")
    for domain, endpoint in _OEMBED_PROVIDERS.items():
        if host == domain or host.endswith(f".{domain}"):
            return endpoint
    return None


async def fetch_oembed(url: str, hostname: str) -> Optional[Dict[str, str]]:
    """Fetch normalized metadata from a platform oEmbed endpoint."""
    endpoint = _provider_endpoint(hostname)
    if not endpoint:
        return None

    timeout = aiohttp.ClientTimeout(total=settings.extraction.oembed_timeout_seconds)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(endpoint, params={"url": url, "format": "json"}) as response:
                if response.status != 200:
                    return None
                data = await response.json(content_type=None)
                return {
                    "title": data.get("title", ""),
                    "channel": data.get("author_name", ""),
                    "thumbnail_url": data.get("thumbnail_url", ""),
                    "description": data.get("description", ""),
                }
    except Exception:
        return None


async def fetch_og_metadata(url: str) -> Dict[str, str]:
    """Fetch and parse OpenGraph metadata from a video page."""
    timeout = aiohttp.ClientTimeout(total=settings.extraction.page_fetch_timeout_seconds)
    headers = {
        "User-Agent": settings.extraction.page_user_agent,
        "Accept-Language": settings.extraction.page_accept_language,
    }
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(
                url,
                allow_redirects=True,
                max_redirects=settings.extraction.page_max_redirects,
            ) as response:
                if response.status >= 400:
                    return {}
                raw = await response.content.read(settings.extraction.video_max_html_bytes)
                html = raw.decode(response.charset or "utf-8", errors="replace")
    except Exception:
        return {}

    soup = BeautifulSoup(html, "html.parser")

    def _og(prop: str) -> str:
        tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
        return (tag.get("content") or "") if tag else ""

    title = _og("og:title") or _og("twitter:title") or (soup.title.string.strip() if soup.title else "")
    description = _og("og:description") or _og("twitter:description") or _og("description")
    return {
        "title": title[:settings.extraction.page_title_max_chars],
        "channel": _og("og:site_name"),
        "thumbnail_url": _og("og:image") or _og("twitter:image"),
        "description": description[:settings.extraction.description_max_chars],
    }
