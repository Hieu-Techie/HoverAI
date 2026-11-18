"""Gemini prompts for video summarization."""

from app.config import settings


def build_video_summary_prompt(
    title: str,
    transcript: str,
    channel: str = "",
    is_auto_generated: bool = False,
    platform: str = "YouTube",
) -> str:
    """Build the prompt used when a transcript is available."""
    channel_line = f"Kênh: {channel}\n" if channel else ""
    auto_note = " (phụ đề tự động — có thể có lỗi)" if is_auto_generated else ""
    trimmed = transcript[:settings.extraction.transcript_max_chars]

    return (
        f"Bạn là trợ lý phân tích video {platform} chuyên nghiệp phục vụ người Việt Nam.\n\n"
        f"Tiêu đề video: {title}\n"
        f"{channel_line}"
        f"Transcript{auto_note}:\n{trimmed}\n\n"
        "Nhiệm vụ:\n"
        "1. Chuẩn hóa tên video sang tiếng Việt khách quan (nếu tiêu đề gốc giật tít, chơi chữ "
        "hoặc đánh tráo khái niệm thì viết lại cho đúng bản chất thật trong transcript).\n"
        "2. Kiểm tra xem tiêu đề gốc có giật tít, đánh tráo khái niệm hay sai lệch với nội dung transcript không.\n"
        "3. Tóm tắt nội dung video thành ĐÚNG 3 điểm chính, khách quan, bằng tiếng Việt.\n\n"
        "Định dạng trả lời CHÍNH XÁC (không thêm bất cứ nội dung nào khác):\n"
        "TÊN VIDEO: <tiêu đề tiếng Việt chuẩn xác>\n"
        "CẢNH BÁO: <ghi KHÔNG nếu tiêu đề trung thực | hoặc 1 câu ngắn gọn chỉ rõ chiêu trò giật tít/đánh tráo khái niệm>\n"
        "- <điểm chính 1>\n"
        "- <điểm chính 2>\n"
        "- <điểm chính 3>"
    )


def build_video_description_prompt(
    title: str,
    description: str,
    channel: str = "",
    platform: str = "video",
) -> str:
    """Build the prompt used when only a video description is available."""
    channel_line = f"Kênh: {channel}\n" if channel else ""
    trimmed = description[:settings.extraction.description_max_chars]

    return (
        f"Bạn là trợ lý phân tích video phục vụ người Việt Nam.\n\n"
        f"Nền tảng: {platform}\n"
        f"Tiêu đề: {title}\n"
        f"{channel_line}"
        f"Mô tả video:\n{trimmed}\n\n"
        "Video này không có transcript trực tiếp. Hãy dựa vào tiêu đề và mô tả để:\n"
        "1. Chuẩn hóa tên video sang tiếng Việt khách quan (viết lại nếu tiêu đề gốc giật tít/đánh tráo khái niệm).\n"
        "2. Kiểm tra xem tiêu đề có giật tít, phóng đại hay đánh tráo khái niệm so với mô tả thực không.\n"
        "3. Tóm tắt nội dung chính thành 3 điểm (dựa trên mô tả thực, không phải dự đoán).\n\n"
        "Định dạng CHÍNH XÁC:\n"
        "TÊN VIDEO: <tiêu đề tiếng Việt chuẩn xác>\n"
        "CẢNH BÁO: <ghi KHÔNG nếu tiêu đề trung thực | hoặc 1 câu ngắn gọn chỉ rõ chiêu trò giật tít/đánh tráo khái niệm>\n"
        "- <điểm chính 1>\n"
        "- <điểm chính 2>\n"
        "- <điểm chính 3>"
    )


def build_video_metadata_only_prompt(
    title: str,
    channel: str = "",
    platform: str = "video",
) -> str:
    """Build the fallback prompt when only video metadata is available."""
    channel_line = f"Kênh: {channel}\n" if channel else ""
    return (
        f"Bạn là trợ lý phân tích video phục vụ người Việt Nam.\n\n"
        f"Nền tảng: {platform}\n"
        f"Tiêu đề: {title}\n"
        f"{channel_line}"
        "Video này không có phụ đề hay mô tả. Hãy dựa vào tiêu đề để:\n"
        "1. Chuẩn hóa tên video sang tiếng Việt nếu cần.\n"
        "2. DỰ ĐOÁN nội dung thành 3 điểm (ghi rõ đây là dự đoán).\n\n"
        "Định dạng CHÍNH XÁC:\n"
        "TÊN VIDEO: <tiêu đề tiếng Việt>\n"
        "- <dự đoán 1>\n"
        "- <dự đoán 2>\n"
        "- <dự đoán 3>"
    )
