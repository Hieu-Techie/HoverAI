"""Gemini prompts for article summarization."""

from app.config import settings


def build_article_summary_prompt(title: str, text: str) -> str:
    """Build the prompt for a Vietnamese article title and summary."""
    article_text = text[:settings.extraction.summary_max_chars]
    return f"""Bạn là trợ lý tóm tắt và biên tập nội dung tiếng Việt.

NHIỆM VỤ: Hãy đọc bài viết dưới đây và trả về đúng 4 dòng theo định dạng sau. TUYỆT ĐỐI KHÔNG thêm bất kỳ text nào khác, không có lời chào, không có câu giải thích.

TIÊU ĐỀ: <tiêu đề bài viết bằng tiếng Việt — nếu tiêu đề gốc đã là tiếng Việt tự nhiên thì giữ nguyên, nếu bằng tiếng Anh hoặc không tự nhiên thì dịch/viết lại súc tích bằng tiếng Việt>
- <ý chính thứ nhất dựa trên nội dung bài>
- <ý chính thứ hai dựa trên nội dung bài>
- <ý chính thứ ba dựa trên nội dung bài>

QUY TẮC:
- Mỗi ý chính là một câu ngắn gọn, khách quan, không suy đoán ngoài bài.
- BẮT BUỘC bắt đầu mỗi ý bằng ký tự "-" (dấu gạch ngang) rồi khoảng trắng.
- Tuyệt đối KHÔNG dùng dấu "*", KHÔNG có câu mở đầu như "Dưới đây là...".
- Tiêu đề giữ tên thương hiệu/riêng trong ngoặc nếu cần (VD: "Apple ra mắt iPhone 17").

Tiêu đề gốc: {title}

Nội dung bài viết:
{article_text}
"""
