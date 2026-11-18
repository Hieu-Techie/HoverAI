"""FR3.3: trích xuất transcript/metadata video từ mọi nền tảng phổ biến.

Pipeline:
- YouTube            → transcript qua youtube-transcript-api + oEmbed metadata
- Vimeo/Dailymotion/
  TikTok/Twitch      → metadata qua oEmbed API (không cần API key)
- Facebook/Instagram/
  Tất cả còn lại     → fetch HTML, parse OG tags + meta description
- File .mp4 v.v.     → lấy tên file từ URL
"""

import asyncio
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from app.config import settings
from app.gateway.transcript_gateway import fetch_transcript
from app.gateway.video_gateway import fetch_og_metadata, fetch_oembed

# ---------------------------------------------------------------------------
# Hằng số (không thay đổi theo config)
# ---------------------------------------------------------------------------

# Ngôn ngữ ưu tiên khi lấy transcript YouTube (đọc từ settings)
PREFERRED_LANGS = settings.extraction.preferred_transcript_langs

# Tên hiển thị thân thiện cho từng nền tảng
_PLATFORM_NAMES: Dict[str, str] = {
    "youtube.com":    "YouTube",
    "youtu.be":       "YouTube",
    "vimeo.com":      "Vimeo",
    "dailymotion.com":"Dailymotion",
    "tiktok.com":     "TikTok",
    "twitch.tv":      "Twitch",
    "facebook.com":   "Facebook",
    "fb.watch":       "Facebook",
    "instagram.com":  "Instagram",
    "twitter.com":    "Twitter/X",
    "x.com":          "Twitter/X",
    "rumble.com":     "Rumble",
    "bilibili.com":   "Bilibili",
}

# ---------------------------------------------------------------------------
# Helpers: YouTube video ID
# ---------------------------------------------------------------------------

_VIDEO_ID_PATTERNS = [
    r"youtube\.com/watch\?.*?v=([a-zA-Z0-9_-]{11})",
    r"youtu\.be/([a-zA-Z0-9_-]{11})",
    r"youtube\.com/shorts/([a-zA-Z0-9_-]{11})",
    r"youtube\.com/embed/([a-zA-Z0-9_-]{11})",
    r"youtube\.com/live/([a-zA-Z0-9_-]{11})",
]


def extract_video_id(url: str) -> Optional[str]:
    """Bóc tách video ID từ YouTube URL. Trả về None nếu không phải YouTube."""
    for pattern in _VIDEO_ID_PATTERNS:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


# ---------------------------------------------------------------------------
# Helpers: phát hiện nền tảng
# ---------------------------------------------------------------------------

def _detect_platform(hostname: str) -> str:
    """Tên nền tảng thân thiện từ hostname (ví dụ: 'www.youtube.com' → 'YouTube')."""
    host = hostname.lower().removeprefix("www.")
    for domain, name in _PLATFORM_NAMES.items():
        if host == domain or host.endswith(f".{domain}"):
            return name
    return host or "Video"


def _is_youtube(hostname: str) -> bool:
    h = hostname.lower().removeprefix("www.")
    return h in ("youtube.com", "youtu.be") or h.endswith(".youtube.com")


# ---------------------------------------------------------------------------
# Lấy transcript (sync, chạy trong executor) — youtube-transcript-api v1.x
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

async def extract_youtube_video(url: str) -> Dict[str, Any]:
    """FR3.3: YouTube — transcript + oEmbed metadata, chạy song song.

    Raises RuntimeError("INVALID_YOUTUBE_URL") nếu không bóc được video ID.
    """
    video_id = extract_video_id(url)
    if not video_id:
        raise RuntimeError("INVALID_YOUTUBE_URL")

    loop = asyncio.get_running_loop()
    metadata_task = asyncio.create_task(fetch_oembed(url, "youtube.com"))
    transcript_result = await loop.run_in_executor(
        None, fetch_transcript, video_id, PREFERRED_LANGS
    )
    metadata = await metadata_task or {}

    return {
        "url": url,
        "platform": "YouTube",
        "video_id": video_id,
        "title": metadata.get("title", ""),
        "channel": metadata.get("channel", ""),
        "thumbnail_url": metadata.get("thumbnail_url", ""),
        "description": "",
        "transcript": transcript_result.get("transcript"),
        "transcript_length": transcript_result.get("transcript_length", 0),
        "transcript_language": transcript_result.get("language"),
        "is_auto_generated": transcript_result.get("is_auto_generated"),
        "note": transcript_result.get("note"),
    }


async def extract_generic_video(url: str) -> Dict[str, Any]:
    """FR3.3: mọi nền tảng video KHÔNG phải YouTube.

    Thứ tự: oEmbed → OG HTML fallback.
    Không có transcript — trả note=TRANSCRIPT_NOT_AVAILABLE.
    """
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    platform = _detect_platform(hostname)

    # Thử oEmbed trước (nhanh, không cần parse HTML)
    metadata = await fetch_oembed(url, hostname)

    # Fallback: fetch HTML + OG tags
    if not metadata or not metadata.get("title"):
        metadata = await fetch_og_metadata(url)

    # Nếu vẫn không có title (file .mp4, link hỏng...) → lấy từ tên file
    title = metadata.get("title", "")
    if not title:
        path_parts = [p for p in parsed.path.split("/") if p]
        if path_parts:
            title = path_parts[-1].rsplit(".", 1)[0].replace("-", " ").replace("_", " ")

    return {
        "url": url,
        "platform": platform,
        "video_id": None,
        "title": title,
        "channel": metadata.get("channel", ""),
        "thumbnail_url": metadata.get("thumbnail_url", ""),
        "description": (metadata.get("description", "") or "")[:settings.extraction.description_max_chars],
        "transcript": None,
        "transcript_length": 0,
        "transcript_language": None,
        "is_auto_generated": False,
        "note": "TRANSCRIPT_NOT_AVAILABLE",
    }


async def extract_video_info(url: str) -> Dict[str, Any]:
    """FR3.3: smart router — YouTube → transcript, còn lại → metadata.

    Entry point duy nhất mà dispatcher gọi.
    """
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()

    if _is_youtube(hostname):
        return await extract_youtube_video(url)
    return await extract_generic_video(url)
