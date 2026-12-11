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

        if title is None and stripped_upper.startswith(marker_upper):
            candidate = stripped[len(title_marker):].strip()
            if candidate:
                title = candidate
            continue

        if warning is None and stripped_upper.startswith(_WARNING_MARKERS):
            for w_marker in _WARNING_MARKERS:
                if stripped_upper.startswith(w_marker):
                    candidate_warning = stripped[len(w_marker):].strip()
                    warning = _normalize_warning_value(candidate_warning)
                    break
            continue

        if stripped.startswith(("-", "•")) or (stripped.startswith("*") and not stripped.startswith("**")):
            bullet_body = stripped[1:].lstrip()
            if bullet_body:
                bullet_lines.append(f"- {bullet_body}")
            continue

        other_lines.append(stripped)

    bullets = "\n".join(bullet_lines) if bullet_lines else None

    if bullets is None and fallback_to_raw and other_lines:
        bullets = "\n".join(other_lines)

    return {"title": title, "bullets": bullets, "warning": warning}
