"""Gemini prompts for product summarization."""

from typing import Any, Dict

from app.config import settings


def build_product_summary_prompt(product: Dict[str, Any]) -> str:
    """Build the prompt for a Vietnamese product name and summary."""
    name = product.get("name") or "Sản phẩm"
    price = product.get("price_display") or product.get("price") or "Không rõ"
    rating = product.get("rating_display") or product.get("rating") or "Không rõ"
    brand = product.get("brand") or "Không rõ"
    description = (product.get("description") or "")[:settings.extraction.summary_max_chars]

    return f"""Bạn là trợ lý tóm tắt thông tin sản phẩm khách quan, viết bằng tiếng Việt.

NHIỆM VỤ: Hãy đọc thông tin sản phẩm dưới đây và trả về đúng 4 dòng theo định dạng sau. TUYỆT ĐỐI KHÔNG thêm bất kỳ text nào khác.

TÊN SẢN PHẨM: <tên sản phẩm bằng tiếng Việt — giữ nguyên tên thương hiệu & mã model (Sony, iPhone, WH-1000XM5...), dịch phần mô tả tiếng Anh nếu có, giữ nguyên nếu tên đã là tiếng Việt tự nhiên>
- <điểm nổi bật chính: tính năng hoặc công dụng chính>
- <thông tin giá và đánh giá từ người dùng (nếu có dữ liệu)>
- <điều người mua nên biết hoặc lưu ý trước khi mua>

QUY TẮC:
- Mỗi ý là một câu ngắn gọn, khách quan, chỉ dựa trên dữ liệu được cung cấp.
- BẮT BUỘC bắt đầu mỗi ý bằng ký tự "-" (dấu gạch ngang) rồi khoảng trắng.
- Tuyệt đối KHÔNG dùng dấu "*", KHÔNG có câu mở đầu hay kết luận.
- Nếu không có thông tin giá/đánh giá thì ghi: "Chưa có thông tin giá/đánh giá."

Tên sản phẩm gốc: {name}
Thương hiệu: {brand}
Giá: {price}
Đánh giá: {rating}

Mô tả:
{description}
"""
