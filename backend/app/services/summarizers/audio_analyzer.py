"""FR3.5: phân tích audio bằng Gemini Files API.

Pipeline:
  1. Upload file audio lên Gemini Files API
  2. Chờ file ở trạng thái ACTIVE
  3. Gửi prompt phân tích (tiêu đề chuẩn hóa + tóm tắt + key points có timestamp)
  4. Parse kết quả
  5. Xóa file khỏi Gemini (cleanup)

Gemini Files API hỗ trợ audio: mp3, mp4, aac, ogg, flac, wav, webm, m4a, v.v.
Giới hạn: 2 GB / file, tối đa 50 file tồn tại cùng lúc.
"""

import asyncio
import logging
from typing import Any, Dict

from app.config import settings
from app.gateway.gemini_gateway import GEMINI_MODEL, upload_audio_and_generate_sync
from app.prompts.audio_prompts import build_audio_analysis_prompt
from app.services.parsers.gemini_parser import parse_audio_response

logger = logging.getLogger(__name__)

def _parse_audio_analysis(raw: str) -> Dict[str, Any]:
    """Tách TÊN VIDEO, TÓM TẮT và ĐIỂM CHÍNH từ response Gemini."""
    return parse_audio_response(raw)


def _analyze_audio_sync(
    audio_path: str, title: str, duration: int, platform: str, api_key: str
) -> Dict[str, Any]:
    """Đồng bộ: build prompt, gọi gateway audio và parse response."""
    prompt = build_audio_analysis_prompt(title, duration, platform)
    raw = upload_audio_and_generate_sync(
        audio_path=audio_path,
        prompt=prompt,
        api_key=api_key,
        model=GEMINI_MODEL,
    )
    return _parse_audio_analysis(raw)



async def analyze_audio(
    audio_path: str,
    title: str,
    duration: int,
    platform: str,
    api_key: str,
) -> Dict[str, Any]:
    """Async wrapper: phân tích audio bằng Gemini.

    Raises:
        asyncio.TimeoutError nếu vượt ANALYSIS_TIMEOUT_S
        RuntimeError với mã: AUDIO_FILE_PROCESSING_FAILED
    """
    loop = asyncio.get_running_loop()
    return await asyncio.wait_for(
        loop.run_in_executor(
            None, _analyze_audio_sync, audio_path, title, duration, platform, api_key
        ),
        timeout=settings.deepscan.analysis_timeout_seconds,
    )

