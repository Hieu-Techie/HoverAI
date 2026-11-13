"""FR3.5: async orchestration for video audio downloads."""

import asyncio
from typing import Any, Dict, Tuple

from app.gateway.ytdlp_gateway import cleanup_audio_tmpdir, download_audio_sync


async def download_video_audio(
    url: str,
    cookie_header: str = "",
) -> Tuple[str, Dict[str, Any]]:
    """Download video audio through the yt-dlp gateway."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, download_audio_sync, url, cookie_header)


__all__ = ["cleanup_audio_tmpdir", "download_video_audio"]
