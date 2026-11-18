"""Parser chung cho tất cả response Gemini theo format marker + bullet.

Tất cả summarizer (article, product, video) đều nhận response từ Gemini
theo cùng một pattern:

    MARKER: <giá trị>
    - bullet 1
    - bullet 2
    - bullet 3

Module này tập trung logic tách chuỗi vào một nơi duy nhất — thay vì lặp lại
trong các file summarizer khác nhau (DRY principle).

Cách dùng:
    from app.services.parsers.gemini_parser import parse_title_and_bullets

    result = parse_title_and_bullets(raw, title_marker="TIÊU ĐỀ:")
    title_vi = result["title"]
    summary  = result["bullets"]
"""

from typing import Dict, List, Optional

_WARNING_MARKERS = (
    "CẢNH BÁO GIẬT TÍT:",
    "CANH BAO GIAT TIT:",
    "CẢNH BÁO:",
    "CANH BAO:",
)

_NO_WARNING_TOKENS = {
    "KHÔNG",
    "KHONG",
    "NONE",
    "NO",
    "KHÔNG CÓ",
    "KHONG CO",
    "BÌNH THƯỜNG",
    "BINH THUONG",
    "TRUNG THỰC",
    "TRUNG THUC",
    "-",
}

_NO_WARNING_PREFIXES = (
    "KHÔNG ",
    "KHONG ",
    "KHÔNG.",
    "KHONG.",
    "KHÔNG,",
    "KHONG,",
    "KHÔNG (",
    "KHONG (",
    "KHÔNG -",
    "KHONG -",
    "KHÔNG —",
    "KHONG —",
)


def _normalize_warning_value(candidate: str) -> Optional[str]:
    """Chuẩn hóa nội dung dòng CẢNH BÁO; trả None nếu là trạng thái bình thường (KHÔNG)."""
    cleaned = candidate.strip().strip("\"'[]()")
    if not cleaned:
        return None
    upper_val = cleaned.upper().rstrip(".!")
    if upper_val in _NO_WARNING_TOKENS or upper_val.startswith(_NO_WARNING_PREFIXES):
        return None
    return cleaned


def parse_title_and_bullets(
    raw: str,
    title_marker: str,
    fallback_to_raw: bool = True,
) -> Dict[str, Optional[str]]:
    """Parse response Gemini theo pattern: MARKER: value + CẢNH BÁO (tùy chọn) + danh sách bullets.

    Pattern chuẩn mà mọi prompt summarizer đều yêu cầu Gemini trả về:

        TIÊU ĐỀ: <tiêu đề>
        CẢNH BÁO: <KHÔNG | hoặc mô tả chiêu trò giật tít / đánh tráo khái niệm>
        - <ý chính 1>
        - <ý chính 2>
        - <ý chính 3>

    Args:
        raw:             Raw text từ Gemini (có thể None hoặc rỗng).
        title_marker:    Marker nhận diện dòng tiêu đề,
                         ví dụ: "TIÊU ĐỀ:", "TÊN VIDEO:", "TÊN SẢN PHẨM:"
        fallback_to_raw: Nếu True và không tìm được bullets, trả raw text
                         làm summary (dùng cho article/product để không mất
                         nội dung khi Gemini format sai).

    Returns:
        {
            "title":   str | None  — giá trị sau marker (đã strip),
            "bullets": str | None  — các dòng bullet ghép bằng newline,
            "warning": str | None  — cảnh báo giật tít / đánh tráo khái niệm nếu có,
        }
    """
    text = (raw or "").strip()
    if not text:
        return {"title": None, "bullets": None, "warning": None}

    title: Optional[str] = None
    warning: Optional[str] = None
    bullet_lines: List[str] = []
    other_lines: List[str] = []
    marker_upper = title_marker.upper()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        stripped_upper = stripped.upper()

        # Nhận diện dòng tiêu đề — so sánh case-insensitive
        if title is None and stripped_upper.startswith(marker_upper):
            candidate = stripped[len(title_marker):].strip()
            if candidate:
                title = candidate
            continue

        # Nhận diện dòng cảnh báo giật tít / đánh tráo khái niệm
        if warning is None and stripped_upper.startswith(_WARNING_MARKERS):
            for w_marker in _WARNING_MARKERS:
                if stripped_upper.startswith(w_marker):
                    candidate_warning = stripped[len(w_marker):].strip()
                    warning = _normalize_warning_value(candidate_warning)
                    break
            continue

        # Thu thập bullet (-, *, •), chuẩn hóa về "- "
        if stripped.startswith(("-", "•")) or (stripped.startswith("*") and not stripped.startswith("**")):
            bullet_body = stripped[1:].lstrip()
            if bullet_body:
                bullet_lines.append(f"- {bullet_body}")
            continue

        other_lines.append(stripped)

    bullets = "\n".join(bullet_lines) if bullet_lines else None

    # Fallback: nếu không có bullets chuẩn, giữ lại các dòng nội dung thay vì bỏ trống
    if bullets is None and fallback_to_raw and other_lines:
        bullets = "\n".join(other_lines)

    return {"title": title, "bullets": bullets, "warning": warning}
