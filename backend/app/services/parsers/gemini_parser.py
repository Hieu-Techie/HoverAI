"""Parser chung cho tất cả response Gemini theo format marker + bullet.

Tất cả summarizer (article, product, video, audio) đều nhận response từ Gemini
theo cùng một pattern:

    MARKER: <giá trị>
    - bullet 1
    - bullet 2
    - bullet 3

Module này tập trung logic tách chuỗi vào một nơi duy nhất — thay vì lặp lại
trong 4 file summarizer khác nhau (DRY principle).

Cách dùng:
    from app.services.parsers.gemini_parser import parse_title_and_bullets

    # Article / Product / Video (1 marker, 1 nhóm bullets)
    result = parse_title_and_bullets(raw, title_marker="TIÊU ĐỀ:")
    title_vi = result["title"]
    summary  = result["bullets"]

    # Audio (nhiều marker: TÊN VIDEO, TÓM TẮT, ĐIỂM CHÍNH)
    result = parse_audio_response(raw)
    title_vi  = result["title_vi"]
    summary   = result["summary"]
    key_points= result["key_points"]
"""

from typing import Dict, List, Optional


def parse_title_and_bullets(
    raw: str,
    title_marker: str,
    fallback_to_raw: bool = True,
) -> Dict[str, Optional[str]]:
    """Parse response Gemini theo pattern: MARKER: value + danh sách bullets.

    Pattern chuẩn mà mọi prompt summarizer đều yêu cầu Gemini trả về:

        TIÊU ĐỀ: <tiêu đề>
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
        }
    """
    text = (raw or "").strip()
    if not text:
        return {"title": None, "bullets": None}

    title: Optional[str] = None
    bullet_lines: List[str] = []
    marker_upper = title_marker.upper()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        # Nhận diện dòng tiêu đề — so sánh case-insensitive
        if title is None and stripped.upper().startswith(marker_upper):
            candidate = stripped[len(title_marker):].strip()
            if candidate:
                title = candidate
            continue

        # Thu thập bullet
        if stripped.startswith("-"):
            bullet_lines.append(stripped)

    bullets = "\n".join(bullet_lines) if bullet_lines else None

    # Fallback: nếu không có bullets và không muốn trả None
    if bullets is None and fallback_to_raw and title:
        # Chỉ fallback khi có title — nếu không có cả hai thì raw text là lỗi format
        bullets = None

    return {"title": title, "bullets": bullets}


def parse_audio_response(raw: str) -> Dict[str, Optional[str]]:
    """Parse response phân tích audio — có 3 marker: TÊN VIDEO, TÓM TẮT, ĐIỂM CHÍNH.

    Pattern Gemini trả về:
        TÊN VIDEO: <tiêu đề>
        TÓM TẮT: <tóm tắt 2-3 câu>
        ĐIỂM CHÍNH:
        - [m:ss] <điểm chính 1>
        - [m:ss] <điểm chính 2>

    Tương thích với cả biến thể không dấu (TEN VIDEO, TOM TAT, DIEM CHINH)
    phòng khi Gemini trả về text không dấu.

    Returns:
        {
            "title_vi":  str | None,
            "summary":   str | None,
            "key_points": str | None  — các dòng bullet ghép bằng newline,
        }
    """
    lines = [l.strip() for l in (raw or "").strip().splitlines() if l.strip()]

    title_vi: Optional[str] = None
    summary: Optional[str] = None
    key_points: List[str] = []
    in_points = False

    for line in lines:
        upper = line.upper()

        if upper.startswith("TÊN VIDEO:") or upper.startswith("TEN VIDEO:"):
            title_vi = line.split(":", 1)[-1].strip() or None
            in_points = False

        elif upper.startswith("TÓM TẮT:") or upper.startswith("TOM TAT:"):
            summary = line.split(":", 1)[-1].strip() or None
            in_points = False

        elif upper.startswith("ĐIỂM CHÍNH") or upper.startswith("DIEM CHINH"):
            in_points = True

        elif in_points and line.startswith("-"):
            key_points.append(line)

    return {
        "title_vi": title_vi,
        "summary": summary,
        "key_points": "\n".join(key_points) if key_points else None,
    }
