"""Gateway for yt-dlp video/audio downloads."""

import logging
import os
import shutil
import tempfile
from typing import Any, Dict, Tuple

from app.config import settings

logger = logging.getLogger(__name__)


def cleanup_audio_tmpdir(tmpdir: str) -> None:
    """Remove a temporary audio directory without masking the original error."""
    try:
        for filename in os.listdir(tmpdir):
            try:
                os.unlink(os.path.join(tmpdir, filename))
            except OSError:
                pass
        os.rmdir(tmpdir)
    except OSError:
        pass


def download_audio_sync(url: str, cookie_header: str = "") -> Tuple[str, Dict[str, Any]]:
    """Download audio and metadata through yt-dlp."""
    import yt_dlp

    tmpdir = tempfile.mkdtemp(prefix="hoverai_audio_")
    common_headers: Dict[str, str] = {}
    if cookie_header:
        common_headers["Cookie"] = cookie_header

    http_headers = {
        "User-Agent": settings.extraction.page_user_agent,
        "Accept-Language": settings.extraction.page_accept_language,
    }
    http_headers.update(common_headers)
    info_opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "http_headers": http_headers,
    }

    try:
        with yt_dlp.YoutubeDL(info_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as error:
        cleanup_audio_tmpdir(tmpdir)
        raise RuntimeError(f"AUDIO_INFO_FAILED: {error}") from error

    duration = info.get("duration") or 0
    title = info.get("title", "")
    channel = info.get("uploader", "") or info.get("channel", "")
    platform = info.get("extractor_key", "YouTube")
    output_template = os.path.join(tmpdir, "audio.%(ext)s")
    ydl_opts: Dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "http_headers": http_headers,
    }

    max_secs = settings.deepscan.max_audio_seconds
    if duration > max_secs and shutil.which("ffmpeg"):
        try:
            ydl_opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(0, max_secs)])
            logger.info("FR3.5: video %ds > %ds, cắt về %ds đầu", duration, max_secs, max_secs)
        except AttributeError:
            logger.warning("FR3.5: download_range_func không khả dụng, tải đủ audio.")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as error:
        cleanup_audio_tmpdir(tmpdir)
        raise RuntimeError(f"AUDIO_DOWNLOAD_FAILED: {error}") from error

    files = [filename for filename in os.listdir(tmpdir) if not filename.endswith(".part")]
    if not files:
        cleanup_audio_tmpdir(tmpdir)
        raise RuntimeError("AUDIO_DOWNLOAD_FAILED: file không tìm thấy sau khi tải")

    audio_path = os.path.join(tmpdir, files[0])
    file_size = os.path.getsize(audio_path)
    max_size = settings.deepscan.max_file_size_bytes
    if file_size > max_size:
        cleanup_audio_tmpdir(tmpdir)
        raise RuntimeError(
            f"AUDIO_FILE_TOO_LARGE: {file_size // 1024 // 1024}MB > {max_size // 1024 // 1024}MB"
        )

    return audio_path, {
        "title": title,
        "duration": int(duration),
        "channel": channel,
        "platform": platform,
        "file_size": file_size,
    }
