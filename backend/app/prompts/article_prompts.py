"""Gemini prompts and headline manipulation heuristics for article summarization."""

import re
from typing import Optional

from app.config import settings

_VIETNAMESE_SURNAMES_PATTERN = (
    r"(?:Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|"
    r"Dương|Lý|Đinh|Đoàn|Lương|Trương|Mai|Cao|Đào|Tạ|Tô|Lưu|Châu|Quách|"
    r"Lâm|Hà|Trịnh|Đàm|Thái|La|Khúc|Phùng|Vương|Tống|Nghiêm|Bạch|Doãn|Kiều)"
)

_CAPITAL_WORD = (
    r"[A-ZÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
    r"[a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]+"
)

_FULL_NAME_RE = re.compile(
    rf"\b({_VIETNAMESE_SURNAMES_PATTERN})\s+({_CAPITAL_WORD}\s+{_CAPITAL_WORD})\b"
)

_PERSON_ROLE_PREFIXES = (
    "cầu thủ",
    "hậu vệ",
    "tiền vệ",
    "tiền đạo",
    "thủ môn",
    "tuyển thủ",
    "tân binh",
    "ngoại binh",
    "chân sút",
    "cô gái",
    "chàng trai",
    "nam sinh",
    "nữ sinh",
    "đại gia",
    "mỹ nhân",
    "gọi",
    "triệu tập",
)

_RUMOR_OR_SCARE_HEADLINE_TERMS = (
    "thực hư",
    "tin đồn",
    "sự thật chuyện",
    "sự thật đằng sau",
    "xôn xao chuyện",
    "qua đời",
    "gây chết người",
    "tử vong",
    "thuốc độc",
    "cực độc",
    "chìm trong bóng tối",
    "tận thế",
    "hủy hoại",
)

_DEBUNKING_BODY_TERMS = (
    "bác bỏ",
    "thất thiệt",
    "sai sự thật",
    "tin giả",
    "fake news",
    "bịa đặt",
    "vô căn cứ",
    "không có cơ sở",
    "không có căn cứ",
    "hoàn toàn khỏe mạnh",
    "thông tin sai lệch",
    "đồn thổi",
    "câu view",
    "câu like",
)

_SENSATIONAL_HEADLINE_TERMS = (
    "chấn động",
    "rúng động",
    "bàng hoàng",
    "ngã ngửa",
    "choáng váng",
    "khóc thét",
    "sốc nặng",
    "kinh hoàng",
    "nghẹt thở",
    "động trời",
    "chẳng khác nào",
    "thứ nước này",
    "thứ quả này",
    "loại rau này",
    "danh tính nhân vật",
)


def _detect_name_truncation_concept_swap(title: str, text: str) -> Optional[str]:
    """Phát hiện thủ thuật cắt họ của tên riêng để đánh tráo khái niệm trên tiêu đề."""
    if not title or not text:
        return None

    title_lower = title.lower()
    seen_names = set()

    for match in _FULL_NAME_RE.finditer(text):
        surname = match.group(1)
        given_phrase = match.group(2)
        full_name = f"{surname} {given_phrase}"
        if full_name in seen_names:
            continue
        seen_names.add(full_name)

        given_lower = given_phrase.lower()
        if full_name.lower() in title_lower or given_lower not in title_lower:
            continue

        title_match = re.search(re.escape(given_phrase), title, flags=re.IGNORECASE)
        if not title_match:
            continue

        matched_in_title = title_match.group(0)
        prefix_in_title = title[:title_match.start()].strip().lower()
        first_char_is_lower = matched_in_title[0].islower()
        preceded_by_role = prefix_in_title.endswith(_PERSON_ROLE_PREFIXES)

        if first_char_is_lower or preceded_by_role:
            return (
                f'Tiêu đề đánh tráo khái niệm / chơi chữ: Cụm từ "{matched_in_title}" '
                f'trên tiêu đề thực chất là tên của "{full_name}" trong bài viết '
                f'(cố tình lược bỏ họ "{surname}" để gây hiểu lầm).'
            )

    return None


def detect_headline_manipulation(title: str, text: str) -> Optional[str]:
    """Nhận diện dấu hiệu tiêu đề giật tít, đánh tráo khái niệm hoặc mâu thuẫn với nội dung."""
    clean_title = (title or "").strip()
    clean_text = (text or "").strip()
    if not clean_title or not clean_text:
        return None

    concept_swap = _detect_name_truncation_concept_swap(clean_title, clean_text)
    if concept_swap:
        return concept_swap

    title_lower = clean_title.lower()
    text_lower = clean_text.lower()

    has_rumor_or_scare = any(term in title_lower for term in _RUMOR_OR_SCARE_HEADLINE_TERMS)
    has_debunking = any(term in text_lower for term in _DEBUNKING_BODY_TERMS)
    if has_rumor_or_scare and has_debunking:
        return (
            "Tiêu đề khai thác tin đồn thất thiệt hoặc hù dọa câu view: "
            "Nội dung thực tế trong bài đã bác bỏ hoặc phủ nhận thông tin trên tiêu đề."
        )

    if any(term in title_lower for term in _SENSATIONAL_HEADLINE_TERMS):
        return (
            "Tiêu đề sử dụng ngôn từ giật gân, phóng đại cảm xúc hoặc úp mở để câu view."
        )

    return None


def build_article_summary_prompt(title: str, text: str) -> str:
    """Build the prompt for a Vietnamese article title, clickbait check, and summary."""
    article_text = text[:settings.extraction.summary_max_chars]
    manipulation_hint = detect_headline_manipulation(title, article_text)
    hint_section = (
        f"\nPHÁT HIỆN TỰ ĐỘNG TỪ HỆ THỐNG: {manipulation_hint}\n"
        if manipulation_hint
        else ""
    )

    return f"""Bạn là trợ lý biên tập, kiểm chứng thông tin và tóm tắt nội dung tiếng Việt.

NHIỆM VỤ: Hãy đọc kỹ tiêu đề gốc và nội dung bài viết dưới đây, đối chiếu xem tiêu đề có giật tít, đánh tráo khái niệm hay sai lệch với nội dung thực tế không, sau đó trả về đúng 5 dòng theo định dạng sau. TUYỆT ĐỐI KHÔNG thêm bất kỳ text nào khác, không có lời chào, không có câu giải thích.

TIÊU ĐỀ: <tiêu đề tiếng Việt chuẩn xác, khách quan — nếu tiêu đề gốc cố tình giật tít, cắt chữ chơi chữ (VD: cắt họ tên "Hà Châu Phi" thành "cầu thủ châu Phi") hoặc tung tin đồn sai sự thật thì BẮT BUỘC viết lại tiêu đề phản ánh đúng bản chất thật trong bài; nếu tiêu đề gốc trung thực thì giữ nguyên hoặc dịch sang tiếng Việt tự nhiên>
CẢNH BÁO: <ghi đúng chữ KHÔNG nếu tiêu đề trung thực | hoặc ghi 1 câu ngắn gọn vạch rõ chiêu trò giật tít, đánh tráo khái niệm, chơi chữ gây hiểu lầm hoặc mâu thuẫn giữa tiêu đề gốc và nội dung thật>
- <ý chính thứ nhất dựa trên nội dung bài (nếu tiêu đề gốc gây hiểu lầm, đánh tráo khái niệm hoặc nêu tin đồn, ý đầu tiên BẮT BUỘC giải thích trực diện sự thật để đính chính)>
- <ý chính thứ hai dựa trên nội dung bài>
- <ý chính thứ ba dựa trên nội dung bài>

QUY TẮC KIỂM CHỨNG GIẬT TÍT & ĐÁNH TRÁO KHÁI NIỆM:
- Kiểm tra kỹ thủ thuật cắt ghép tên riêng / địa danh (VD: cầu thủ người Việt tên "Hà Châu Phi" nhưng tiêu đề viết "cầu thủ châu Phi" để bẫy người đọc tưởng là ngoại binh châu Phi) hoặc chơi chữ đồng âm/đa nghĩa ("đá bank", "mang bầu"...).
- Kiểm tra tiêu đề mâu thuẫn nội dung: tiêu đề dọa dẫm ("qua đời", "gây chết người", "cực độc", "tận thế") nhưng bài viết thực chất là bác bỏ tin đồn thất thiệt.
- Mỗi ý chính là một câu ngắn gọn, khách quan, bắt đầu bằng ký tự "-" rồi khoảng trắng. Tuyệt đối KHÔNG dùng dấu "*".
{hint_section}
Tiêu đề gốc: {title}

Nội dung bài viết:
{article_text}
"""
