"""Gemini prompts for audio analysis."""


def build_audio_analysis_prompt(title: str, duration: int, platform: str) -> str:
    """Build the prompt for audio analysis with timestamps."""
    mins = duration // 60
    secs = duration % 60
    duration_str = f"{mins}:{secs:02d}" if mins else f"{secs}s"

    return f"""Bạn là trợ lý phân tích nội dung video/audio, phục vụ người Việt Nam.

Video: "{title}" ({platform}, ~{duration_str})

NHIỆM VỤ: Nghe audio và trả về đúng định dạng sau. TUYỆT ĐỐI KHÔNG thêm bất kỳ nội dung nào khác.

TÊN VIDEO: <tiêu đề đã chuẩn hóa tiếng Việt — giữ tên riêng/thương hiệu, dịch phần Anh nếu có>
TÓM TẮT: <tóm tắt nội dung chính 2-3 câu tiếng Việt>
ĐIỂM CHÍNH:
- [m:ss] <nội dung điểm chính 1 với mốc thời gian>
- [m:ss] <nội dung điểm chính 2>
- [m:ss] <nội dung điểm chính 3>
- [m:ss] <nội dung điểm chính 4 nếu có>
- [m:ss] <nội dung điểm chính 5 nếu có>

QUY TẮC:
- Mốc thời gian [m:ss] là bắt buộc nếu audio có thể xác định vị trí.
- Mỗi điểm chính là 1 câu ngắn gọn, khách quan.
- Nếu nội dung bằng tiếng nước ngoài → dịch sang tiếng Việt.
- Tuyệt đối KHÔNG dùng dấu "*" hay markdown khác.
"""
