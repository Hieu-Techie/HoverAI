#!/usr/bin/env python3
"""HoverAI — Research-oriented benchmark.

Khác với ``benchmarks/run_test_and_benchmark.py`` (đo độ trễ/thông lượng), script này đo
CHẤT LƯỢNG theo phương pháp thực nghiệm:

* Dataset có nhãn, lưu trong repo (``benchmarks/research/datasets``) -> tái lập được.
* Có baseline + ablation cho từng thành phần.
* Mọi chỉ số đều có khoảng tin cậy bootstrap 95% (seed cố định) và kiểm định
  cặp (paired bootstrap / McNemar exact).
* Ghi lại môi trường (phiên bản thư viện, git commit, hash dataset, seed).

Thực nghiệm
    E1  Anti-phishing (FR2.2)          Precision/Recall/F1, ablation alias, baseline
    E2  Content extraction (FR3.1)     Token-F1 theo 3 template HTML, so sánh 5 hệ thống
    E3  Semantic retrieval (FR4.1/4.2) Hit@k/MRR/nDCG: BM25 vs dense vs hybrid, chunk size,
                                       global vs scoped, tiếng Việt / chéo ngôn ngữ
    E4  Production parity              ChromaDB (HNSW) so với cosine chính xác
    E5  Summarization (--llm)          ROUGE, numeric recall, unsupported-number rate, LLM-judge
    E6  RAG end-to-end (--llm)         closed-book vs RAG vs oracle-context

Chạy:
    .\\backend\\venv\\Scripts\\python.exe benchmarks\\research\\run_research_benchmark.py
    .\\backend\\venv\\Scripts\\python.exe benchmarks\\research\\run_research_benchmark.py --llm
"""

import argparse
import hashlib
import html as html_lib
import importlib.metadata as importlib_metadata
import json
import math
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest.mock import patch
from urllib.parse import urlparse

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
RESEARCH_DIR = Path(__file__).resolve().parent
DATASET_DIR = RESEARCH_DIR / "datasets"
RESULTS_DIR = RESEARCH_DIR / "results"
REPORT_PATH = RESEARCH_DIR / "RESEARCH_REPORT.md"
sys.path.insert(0, str(BACKEND_DIR))

# ---------------------------------------------------------------------------
# Tham số thực nghiệm (hằng số của benchmark, không thuộc backend)
# ---------------------------------------------------------------------------
DEFAULT_SEED = 42                  # seed cho mọi bước ngẫu nhiên
DEFAULT_BOOTSTRAP = 2000           # số lần resample bootstrap
DEFAULT_CHUNK_SIZES = "24,48,96,192,512"  # token/chunk dùng cho ablation (512 = mặc định hệ thống)
DEFAULT_FOCUS_CHUNK = 96           # chunk size dùng cho phân tích chi tiết/kiểm định
OVERLAP_RATIO = 0.10               # tỷ lệ overlap giống cấu hình hệ thống (~10%)
RRF_K = 60                         # hằng số Reciprocal Rank Fusion
BM25_K1 = 1.5
BM25_B = 0.75
EXTRACT_VARIANTS = 3               # số biến thể ngẫu nhiên của boilerplate cho mỗi (bài, template)
TOP_K_RAG = 3                      # top-k đưa vào prompt (giống hệ thống)

TOKEN_RE = re.compile(r"\w+", re.UNICODE)
NUMBER_RE = re.compile(r"\d[\d.,]*")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="HoverAI research benchmark")
    p.add_argument("--only", default="phishing,clickbait,extraction,retrieval",
                   help="Danh sách thực nghiệm offline: phishing,clickbait,extraction,retrieval")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--bootstrap", type=int, default=DEFAULT_BOOTSTRAP)
    p.add_argument("--chunk-sizes", default=DEFAULT_CHUNK_SIZES)
    p.add_argument("--focus-chunk", type=int, default=DEFAULT_FOCUS_CHUNK)
    p.add_argument("--embedders", default="paraphrase-multilingual-MiniLM-L12-v2",
                   help="Embedding model bổ sung ngoài model mặc định của hệ thống (phân tách bằng dấu phẩy)")
    p.add_argument("--offline-models", action="store_true",
                   help="Chỉ dùng model đã có trong cache HuggingFace (không tải mạng)")
    p.add_argument("--extract-variants", type=int, default=EXTRACT_VARIANTS)
    p.add_argument("--llm", action="store_true", help="Bật E5/E6: gọi Gemini API thật (tốn quota)")
    p.add_argument("--llm-tasks", default="summarization,rag_answer")
    p.add_argument("--summ-repeats", type=int, default=2, help="Số lần sinh tóm tắt cho mỗi bài")
    p.add_argument("--max-llm-calls", type=int, default=150, help="Trần số lời gọi Gemini")
    p.add_argument("--llm-sleep", type=float, default=1.5, help="Nghỉ giữa các lời gọi (giây)")
    p.add_argument("--judge-model", default=None, help="Model dùng làm LLM-judge (mặc định: model của hệ thống)")
    p.add_argument("--no-report", action="store_true")
    return p.parse_args()


ARGS = parse_args()
if ARGS.offline_models:
    os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["ANONYMIZED_TELEMETRY"] = "False"
TEMP_CHROMA_DIR = tempfile.mkdtemp(prefix="hoverai_research_chroma_")
os.environ["RAG_PERSIST_DIR"] = TEMP_CHROMA_DIR

random.seed(ARGS.seed)
np.random.seed(ARGS.seed)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT_DIR / ".env")

from app.config import settings  # noqa: E402
from app.gateway import chroma_gateway  # noqa: E402
from app.gateway.llm_gateway import call_llm_sync  # noqa: E402
from app.prompts.article_prompts import (  # noqa: E402
    _SENSATIONAL_HEADLINE_TERMS,
    _detect_name_truncation_concept_swap,
    build_article_summary_prompt,
    detect_headline_manipulation,
)
from app.prompts.rag_prompts import build_rag_ask_prompt  # noqa: E402
from app.services.extractors.content_extractor import (  # noqa: E402
    _extract_with_newspaper,
    _extract_with_trafilatura,
)
from app.services.parsers.llm_parser import parse_title_and_bullets  # noqa: E402
from app.services.rag.rag_service import chunk_text  # noqa: E402
from app.services.security.phishing_detector import check_phishing, get_base_domain  # noqa: E402

settings.rag.persist_dir = TEMP_CHROMA_DIR

REPORT_LINES: List[str] = []
RESULTS: Dict[str, Any] = {}
RNG = np.random.default_rng(ARGS.seed)


def out(line: str = "") -> None:
    print(line)
    REPORT_LINES.append(line)


def md_table(headers: List[str], rows: List[List[Any]]) -> None:
    out("| " + " | ".join(headers) + " |")
    out("|" + "|".join(["---"] * len(headers)) + "|")
    for r in rows:
        out("| " + " | ".join(str(c) for c in r) + " |")
    out()


# ---------------------------------------------------------------------------
# Thống kê
# ---------------------------------------------------------------------------
def boot_means(arr: np.ndarray, B: int) -> np.ndarray:
    n = len(arr)
    idx = RNG.integers(0, n, size=(B, n))
    return arr[idx].mean(axis=1)


def ci_mean(values: List[float]) -> Tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0, 0.0
    m = boot_means(arr, ARGS.bootstrap)
    return float(arr.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def fmt_ci(t: Tuple[float, float, float], digits: int = 3) -> str:
    return f"{t[0]:.{digits}f} [{t[1]:.{digits}f}, {t[2]:.{digits}f}]"


def paired_diff(a: List[float], b: List[float]) -> Tuple[float, float, float, float]:
    """Paired bootstrap trên hiệu a-b. Trả về (mean, lo, hi, p hai phía)."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    if len(d) == 0:
        return 0.0, 0.0, 0.0, 1.0
    m = boot_means(d, ARGS.bootstrap)
    p = min(1.0, 2 * min(float((m <= 0).mean()), float((m >= 0).mean())))
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), p


def fmt_p(p: float) -> str:
    floor = 1.0 / ARGS.bootstrap
    return f"<{floor:.4f}" if p < floor else f"{p:.4f}"


def mcnemar_exact(correct_a: List[bool], correct_b: List[bool]) -> Tuple[int, int, float]:
    b = sum(1 for x, y in zip(correct_a, correct_b) if x and not y)
    c = sum(1 for x, y in zip(correct_a, correct_b) if (not x) and y)
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))
    return b, c, p


def prf_with_ci(y_true: List[int], y_pred: List[int]) -> Dict[str, Any]:
    yt = np.asarray(y_true, dtype=bool)
    yp = np.asarray(y_pred, dtype=bool)

    def prf(t: np.ndarray, p: np.ndarray):
        tp = (t & p).sum(axis=-1)
        fp = ((~t) & p).sum(axis=-1)
        fn = (t & (~p)).sum(axis=-1)
        tn = ((~t) & (~p)).sum(axis=-1)
        prec = np.where(tp + fp > 0, tp / np.maximum(tp + fp, 1), 0.0)
        rec = np.where(tp + fn > 0, tp / np.maximum(tp + fn, 1), 0.0)
        f1 = np.where(prec + rec > 0, 2 * prec * rec / np.maximum(prec + rec, 1e-12), 0.0)
        fpr = np.where(fp + tn > 0, fp / np.maximum(fp + tn, 1), 0.0)
        acc = (tp + tn) / np.maximum(tp + tn + fp + fn, 1)
        return prec, rec, f1, fpr, acc

    point = [float(x) for x in prf(yt, yp)]
    n = len(yt)
    idx = RNG.integers(0, n, size=(ARGS.bootstrap, n))
    boot = prf(yt[idx], yp[idx])
    names = ["precision", "recall", "f1", "fpr", "accuracy"]
    result: Dict[str, Any] = {
        "tp": int((yt & yp).sum()), "fp": int(((~yt) & yp).sum()),
        "fn": int((yt & (~yp)).sum()), "tn": int(((~yt) & (~yp)).sum()), "n": int(n),
    }
    for name, pt, bs in zip(names, point, boot):
        result[name] = (pt, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))
    return result


def tokens_of(text: str) -> List[str]:
    return TOKEN_RE.findall((text or "").lower())


def norm_str(text: str) -> str:
    return re.sub(r"\W+", "", (text or "").lower())


def numbers_of(text: str) -> List[str]:
    nums = [re.sub(r"\D", "", m) for m in NUMBER_RE.findall(text or "")]
    return [n for n in nums if n]


def median_ms(samples: List[float]) -> float:
    return statistics.median(samples) if samples else 0.0


# ---------------------------------------------------------------------------
# Môi trường
# ---------------------------------------------------------------------------
def sha12(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def pkg_version(name: str) -> str:
    try:
        return importlib_metadata.version(name)
    except Exception:
        return "n/a"


def git_info() -> str:
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT_DIR,
                                capture_output=True, text=True, timeout=5).stdout.strip()
        branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT_DIR,
                                capture_output=True, text=True, timeout=5).stdout.strip()
        return f"{branch}@{commit}"
    except Exception:
        return "n/a"


def environment_block() -> Dict[str, Any]:
    env = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "cpu_count": os.cpu_count(),
        "git": git_info(),
        "seed": ARGS.seed,
        "bootstrap_B": ARGS.bootstrap,
        "packages": {n: pkg_version(n) for n in
                     ["numpy", "trafilatura", "newspaper3k", "beautifulsoup4", "chromadb",
                      "sentence-transformers", "torch", "google-genai", "fastapi"]},
        "datasets": {p.name: sha12(p) for p in sorted(DATASET_DIR.glob("*.json"))},
        "system_defaults": {
            "embedding_model": settings.rag.embedding_model,
            "chunk_size": settings.rag.chunk_size,
            "chunk_overlap": settings.rag.chunk_overlap,
            "top_k": settings.rag.top_k_results,
            "gemini_model": settings.llm.model,
        },
    }
    return env


# ===========================================================================
# E1 — ANTI-PHISHING
# ===========================================================================
def looks_like_domain(anchor: str) -> bool:
    return bool(anchor) and "." in anchor and not any(ch.isspace() for ch in anchor)


def base_exact_host(href: str, anchor: str) -> bool:
    if not looks_like_domain(anchor):
        return False
    a, h = get_base_domain(anchor), get_base_domain(href)
    if not a or not h:
        return False
    return a != h


def base_contains(href: str, anchor: str) -> bool:
    if not looks_like_domain(anchor):
        return False
    a = get_base_domain(anchor)
    if not a:
        return False
    return a not in href.lower()


def base_naive_etld1(href: str, anchor: str) -> bool:
    if not looks_like_domain(anchor):
        return False
    a, h = get_base_domain(anchor), get_base_domain(href)
    if not a or not h:
        return False
    return ".".join(a.split(".")[-2:]) != ".".join(h.split(".")[-2:])


def hoverai_phishing(href: str, anchor: str) -> bool:
    return bool(check_phishing(href, anchor)["is_phishing"])


def hoverai_no_alias(href: str, anchor: str) -> bool:
    with patch.dict("app.services.security.phishing_detector.KNOWN_ALIASES", {}, clear=True):
        return bool(check_phishing(href, anchor)["is_phishing"])


def run_phishing() -> None:
    out("## E1 — Anti-phishing (FR2.2) trên dataset có nhãn")
    out()
    data = json.loads((DATASET_DIR / "phishing.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    oos = set(data["_meta"]["categories_out_of_scope_by_design"])
    systems: Dict[str, Callable[[str, str], bool]] = {
        "B1 exact-host": base_exact_host,
        "B2 substring": base_contains,
        "B3 naive eTLD+1": base_naive_etld1,
        "HoverAI (no alias map)": hoverai_no_alias,
        "HoverAI (production)": hoverai_phishing,
    }
    y_true = [r["label"] for r in rows]
    preds = {name: [int(fn(r["href"], r["anchor"])) for r in rows] for name, fn in systems.items()}
    n_phish = sum(y_true)
    out(f"Dataset: **{len(rows)}** cặp (href, anchor): {n_phish} lừa đảo / {len(rows) - n_phish} hợp lệ, "
        f"{len({r['category'] for r in rows})} danh mục. "
        f"Tất cả baseline dùng chung cổng lọc 'anchor có dạng tên miền' của hệ thống để so sánh công bằng.")
    out()

    in_scope_idx = [i for i, r in enumerate(rows) if r["category"] not in oos]
    summary: Dict[str, Any] = {}
    for scope_name, idx in (("toàn bộ", list(range(len(rows)))), ("in-scope (bỏ nhóm ngoài phạm vi thiết kế)", in_scope_idx)):
        out(f"**Phạm vi đánh giá: {scope_name}** (n = {len(idx)})")
        out()
        table = []
        for name in systems:
            m = prf_with_ci([y_true[i] for i in idx], [preds[name][i] for i in idx])
            summary.setdefault(scope_name, {})[name] = m
            table.append([name, m["tp"], m["fp"], m["fn"], m["tn"],
                          fmt_ci(m["precision"], 2), fmt_ci(m["recall"], 2),
                          fmt_ci(m["f1"], 2), fmt_ci(m["fpr"], 2)])
        md_table(["Hệ thống", "TP", "FP", "FN", "TN", "Precision (95% CI)", "Recall (95% CI)", "F1 (95% CI)", "FPR (95% CI)"], table)

    out("**Chính xác theo danh mục** (đúng / tổng)")
    out()
    cats = sorted({r["category"] for r in rows})
    table = []
    for cat in cats:
        idx = [i for i, r in enumerate(rows) if r["category"] == cat]
        label = "phishing" if rows[idx[0]]["label"] else "hợp lệ"
        cells = [cat, label, len(idx)]
        for name in systems:
            ok = sum(1 for i in idx if preds[name][i] == y_true[i])
            cells.append(f"{ok}/{len(idx)}")
        table.append(cells)
    md_table(["Danh mục", "Loại", "n"] + list(systems), table)

    out("**Kiểm định McNemar exact (HoverAI production vs baseline, trên đúng/sai từng mẫu)**")
    out()
    correct = {name: [preds[name][i] == y_true[i] for i in range(len(rows))] for name in systems}
    table = []
    for name in systems:
        if name == "HoverAI (production)":
            continue
        b, c, p = mcnemar_exact(correct["HoverAI (production)"], correct[name])
        table.append([name, b, c, f"{p:.4f}", "có ý nghĩa" if p < 0.05 else "không có ý nghĩa"])
    md_table(["So sánh với", "HoverAI đúng/baseline sai", "HoverAI sai/baseline đúng", "p (2 phía)", "α = 0.05"], table)

    out("**Phân tích lỗi của HoverAI (production)**")
    out()
    fps = [r for i, r in enumerate(rows) if preds["HoverAI (production)"][i] and not y_true[i]]
    fns = [r for i, r in enumerate(rows) if (not preds["HoverAI (production)"][i]) and y_true[i]]
    out(f"- False Positive ({len(fps)}): " + "; ".join(f"`{r['anchor']}` → `{r['href']}` ({r['category']})" for r in fps))
    out(f"- False Negative ({len(fns)}): " + "; ".join(f"`{r['anchor']}` → `{r['href']}` ({r['category']})" for r in fns))
    out()
    RESULTS["E1_phishing"] = {"summary": json.loads(json.dumps(summary, default=float)),
                              "false_positives": fps, "false_negatives": fns}


# ===========================================================================
# E1B — CLICKBAIT & CONCEPT-SWAPPING DETECTION (FR3.1)
# ===========================================================================
def cb_title_buzzword_only(title: str, _text: str) -> bool:
    tl = (title or "").lower()
    return any(term in tl for term in _SENSATIONAL_HEADLINE_TERMS)


def cb_no_concept_swap(title: str, text: str) -> bool:
    with patch("app.prompts.article_prompts._detect_name_truncation_concept_swap", return_value=None):
        return detect_headline_manipulation(title, text) is not None


def cb_no_rumor_debunk(title: str, text: str) -> bool:
    if _detect_name_truncation_concept_swap(title, text):
        return True
    return cb_title_buzzword_only(title, text)


def cb_hoverai_full(title: str, text: str) -> bool:
    return detect_headline_manipulation(title, text) is not None


def run_clickbait() -> None:
    out("## E1b — Nhận diện Giật tít, Tin đồn thất thiệt & Đánh tráo khái niệm (FR3.1)")
    out()
    cb_path = DATASET_DIR / "clickbait.json"
    if not cb_path.exists():
        out("Không tìm thấy `clickbait.json`.")
        out()
        return
    data = json.loads(cb_path.read_text(encoding="utf-8"))
    rows = data["rows"]
    systems: Dict[str, Callable[[str, str], bool]] = {
        "B1 title-buzzword only": cb_title_buzzword_only,
        "Ablation: no concept-swap": cb_no_concept_swap,
        "Ablation: no rumor-debunk": cb_no_rumor_debunk,
        "HoverAI (production)": cb_hoverai_full,
    }
    y_true = [int(r["label"]) for r in rows]
    preds = {name: [int(fn(r["title"], r["text"])) for r in rows] for name, fn in systems.items()}
    n_pos = sum(y_true)
    out(f"Dataset: **{len(rows)}** bài viết tiếng Việt ({n_pos} giật tít/đánh tráo khái niệm, {len(rows) - n_pos} bài trung thực/đối chứng) "
        f"chia thành 5 nhóm: `concept_swap_name` (cắt họ tên riêng, VD *'Cầu thủ châu Phi'* vs *Hà Châu Phi*), "
        f"`debunked_rumor` (tin đồn thất thiệt bị bác bỏ trong bài), `sensational_clickbait` (ngôn từ cảm xúc mạnh), "
        f"`authentic_news` (báo chính thống) và `hard_negative_geographic` (bài thật về châu Phi/Thái Lan/châu Âu).")
    out()

    summary: Dict[str, Any] = {}
    table = []
    for name in systems:
        m = prf_with_ci(y_true, preds[name])
        summary[name] = m
        table.append([
            name, m["tp"], m["fp"], m["fn"], m["tn"],
            fmt_ci(m["precision"], 2), fmt_ci(m["recall"], 2),
            fmt_ci(m["f1"], 2), fmt_ci(m["fpr"], 2),
        ])
    md_table(["Hệ thống", "TP", "FP", "FN", "TN", "Precision (95% CI)", "Recall (95% CI)", "F1 (95% CI)", "FPR (95% CI)"], table)

    out("**Độ chính xác theo danh mục** (đúng / tổng)")
    out()
    cats = sorted({r["category"] for r in rows})
    cat_table = []
    for cat in cats:
        idx = [i for i, r in enumerate(rows) if r["category"] == cat]
        lbl = "clickbait" if rows[idx[0]]["label"] else "trung thực"
        cells = [cat, lbl, len(idx)]
        for name in systems:
            ok = sum(1 for i in idx if preds[name][i] == y_true[i])
            cells.append(f"{ok}/{len(idx)}")
        cat_table.append(cells)
    md_table(["Danh mục", "Nhãn", "n"] + list(systems), cat_table)

    out("**Kiểm định McNemar exact (HoverAI production vs baseline/ablation)**")
    out()
    correct = {name: [preds[name][i] == y_true[i] for i in range(len(rows))] for name in systems}
    mc_table = []
    for name in systems:
        if name == "HoverAI (production)":
            continue
        b, c, p = mcnemar_exact(correct["HoverAI (production)"], correct[name])
        mc_table.append([name, b, c, f"{p:.4f}", "có ý nghĩa" if p < 0.05 else "không có ý nghĩa"])
    md_table(["So sánh với", "HoverAI đúng/baseline sai", "HoverAI sai/baseline đúng", "p (2 phía)", "α = 0.05"], mc_table)
    out()
    RESULTS["E1b_clickbait"] = {"summary": json.loads(json.dumps(summary, default=float))}


# ===========================================================================
# E2 — CONTENT EXTRACTION
# ===========================================================================
COOKIE_TEXT = "Chúng tôi sử dụng cookie để cải thiện trải nghiệm. Nhấn Chấp nhận để tiếp tục sử dụng trang web."
FOOTER_TEXT = "Bản quyền thuộc về tòa soạn. Mọi quyền được bảo lưu. Điều khoản sử dụng. Chính sách bảo mật."
NAV_ITEMS = ["Trang chủ", "Tin tức", "Công nghệ", "Kinh doanh", "Liên hệ", "Home", "News", "About"]


def stable_seed(key: str) -> int:
    return int(hashlib.sha256(f"{ARGS.seed}-{key}".encode()).hexdigest()[:8], 16)


def esc(text: str) -> str:
    return html_lib.escape(text, quote=True)


def build_page(article: Dict[str, Any], template: str, variant: int,
               distractors: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    rng = random.Random(stable_seed(f"{article['id']}-{template}-{variant}"))
    pool = [d["text"] for d in distractors]
    rng.shuffle(pool)
    snippets = pool[:4]
    nav = rng.sample(NAV_ITEMS, 5)
    title, paras = article["title"], article["paragraphs"]
    boiler: List[str] = list(snippets) + [FOOTER_TEXT]
    nav_links = "".join(f'<a href="#">{esc(n)}</a> ' for n in nav)
    nav_spans = " | ".join(f"<span>{esc(n)}</span>" for n in nav)
    paras_p = "".join(f"<p>{esc(p)}</p>" for p in paras)
    snippets_p = "".join(f"<p>{esc(s)}</p>" for s in snippets)
    paras_div = "".join(f'<div class="para">{esc(p)}</div>' for p in paras)
    cards_div = "".join(f'<div class="card">{esc(s)}</div>' for s in snippets)

    if template == "T1_semantic":
        body = (
            f"<header><nav>{nav_links}</nav></header>"
            f"<main><article><h1>{esc(title)}</h1>{paras_p}</article>"
            f"<aside><h3>Đọc thêm</h3>{snippets_p}</aside></main>"
            f"<footer><p>{esc(FOOTER_TEXT)}</p></footer>"
        )
    elif template == "T2_div_soup":
        body = (
            f'<div id="wrap"><div class="menu">{nav_spans}</div>'
            f'<div class="main"><div class="ttl">{esc(title)}</div>'
            f'<div class="body">{paras_div}</div></div>'
            f'<div class="side">{cards_div}</div>'
            f'<div class="foot">{esc(FOOTER_TEXT)}</div></div>'
        )
    else:  # T3_heavy_boilerplate
        boiler += [COOKIE_TEXT] + pool[4:7]
        comments = pool[4:7]
        comments_p = "".join(f"<p>{esc(c)}</p>" for c in comments)
        body = (
            f'<div class="cookie"><p>{esc(COOKIE_TEXT)}</p></div>'
            f'<div class="ad"><p>{esc(pool[7 % len(pool)])}</p></div>'
            f"<header><nav>{nav_links}</nav></header>"
            f'<div class="post"><h1>{esc(title)}</h1>{paras_p}</div>'
            f'<section class="related"><h3>Bài liên quan</h3>{snippets_p}</section>'
            f'<section class="comments"><h3>Bình luận</h3>{comments_p}</section>'
            f"<footer><p>{esc(FOOTER_TEXT)}</p></footer>"
        )
        boiler.append(pool[7 % len(pool)])
    page = (f"<!DOCTYPE html><html lang=\"{article['lang']}\"><head><meta charset=\"utf-8\">"
            f"<title>{esc(title)} - Site</title></head><body>{body}</body></html>")
    return page, boiler


def token_f1(pred: str, gold: str) -> Tuple[float, float, float]:
    cp, cg = Counter(tokens_of(pred)), Counter(tokens_of(gold))
    common = sum((cp & cg).values())
    if common == 0:
        return 0.0, 0.0, 0.0
    p, r = common / sum(cp.values()), common / sum(cg.values())
    return p, r, 2 * p * r / (p + r)


def contamination(pred: str, boilerplate: List[str]) -> float:
    joined = " ".join(tokens_of(pred))
    hits = sum(1 for b in boilerplate if " ".join(tokens_of(b)) in joined)
    return hits / max(len(boilerplate), 1)


def ex_project_trafilatura(html: str, url: str) -> str:
    r = _extract_with_trafilatura(html)
    return r["text"] if r else ""


def ex_trafilatura_recall(html: str, url: str) -> str:
    import trafilatura
    return trafilatura.extract(html, favor_recall=True, include_comments=False, include_tables=False,
                               output_format="txt") or ""


def ex_project_newspaper(html: str, url: str) -> str:
    try:
        r = _extract_with_newspaper(url, html)
        return r["text"] if r else ""
    except Exception:
        return ""


def ex_all_p(html: str, url: str) -> str:
    from bs4 import BeautifulSoup
    return "\n".join(p.get_text(" ", strip=True) for p in BeautifulSoup(html, "html.parser").find_all("p"))


def ex_body_text(html: str, url: str) -> str:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    return (soup.body or soup).get_text(" ", strip=True)


def run_extraction() -> None:
    out("## E2 — Content extraction (FR3.1) trên trang HTML tổng hợp có boilerplate")
    out()
    corpus = json.loads((DATASET_DIR / "corpus.json").read_text(encoding="utf-8"))
    articles, distractors = corpus["articles"], corpus["distractors"]
    templates = ["T1_semantic", "T2_div_soup", "T3_heavy_boilerplate"]
    systems: Dict[str, Callable[[str, str], str]] = {
        "B1 body text": ex_body_text,
        "B2 all <p>": ex_all_p,
        "Trafilatura (production, precision)": ex_project_trafilatura,
        "Trafilatura (favor_recall) [ablation]": ex_trafilatura_recall,
        "Newspaper3k (production fallback)": ex_project_newspaper,
    }
    pages = []
    for art in articles:
        for tpl in templates:
            for v in range(ARGS.extract_variants):
                html, boiler = build_page(art, tpl, v, distractors)
                pages.append({"article": art["id"], "template": tpl, "variant": v, "html": html,
                              "boiler": boiler, "gold": "\n\n".join(art["paragraphs"]),
                              "url": f"https://bench.local/{art['id']}"})
    out(f"Dataset: **{len(pages)}** trang = {len(articles)} bài × {len(templates)} template × {ARGS.extract_variants} biến thể "
        f"boilerplate (menu, sidebar, cookie banner, quảng cáo, bình luận, footer). Gold = các đoạn văn của bài. "
        f"Độ đo: Token-F1 (multiset, kiểu SQuAD); contamination = tỷ lệ câu boilerplate lọt vào output.")
    out()

    per_sys: Dict[str, Dict[str, List[float]]] = {s: {"f1": [], "p": [], "r": [], "cont": [], "empty": [], "ms": []} for s in systems}
    per_tpl: Dict[str, Dict[str, List[float]]] = {s: {t: [] for t in templates} for s in systems}
    for pg in pages:
        for name, fn in systems.items():
            t0 = time.perf_counter()
            text = fn(pg["html"], pg["url"])
            ms = (time.perf_counter() - t0) * 1000
            p, r, f = token_f1(text, pg["gold"])
            d = per_sys[name]
            d["f1"].append(f); d["p"].append(p); d["r"].append(r)
            d["cont"].append(contamination(text, pg["boiler"]))
            d["empty"].append(float(len(text.strip()) == 0)); d["ms"].append(ms)
            per_tpl[name][pg["template"]].append(f)

    table = []
    for name in systems:
        d = per_sys[name]
        table.append([name, fmt_ci(ci_mean(d["f1"])), f"{mean_of(d['p']):.3f}", f"{mean_of(d['r']):.3f}",
                      f"{mean_of(d['cont']):.3f}", f"{mean_of(d['empty']):.3f}", f"{median_ms(d['ms']):.2f}"])
    out("**Kết quả tổng hợp** (trung bình trên mọi trang; F1 kèm 95% CI)")
    out()
    md_table(["Hệ thống", "Token-F1 (95% CI)", "Precision", "Recall", "Contamination", "Empty rate", "Median ms/trang"], table)

    out("**Token-F1 theo template** (độ bền khi cấu trúc HTML thay đổi)")
    out()
    table = [[name] + [f"{mean_of(per_tpl[name][t]):.3f}" for t in templates] for name in systems]
    md_table(["Hệ thống"] + templates, table)

    ref = "Trafilatura (production, precision)"
    out(f"**Kiểm định cặp trên F1 từng trang (so với `{ref}`)**")
    out()
    table = []
    for name in systems:
        if name == ref:
            continue
        m, lo, hi, p = paired_diff(per_sys[ref]["f1"], per_sys[name]["f1"])
        table.append([name, f"{m:+.3f}", f"[{lo:+.3f}, {hi:+.3f}]", fmt_p(p), "có ý nghĩa" if p < 0.05 else "không có ý nghĩa"])
    md_table(["So với", "ΔF1 (production − khác)", "95% CI", "p", "α = 0.05"], table)
    RESULTS["E2_extraction"] = {"n_pages": len(pages), "per_system": per_sys,
                                "per_template": {s: {t: mean_of(v) for t, v in tpl.items()} for s, tpl in per_tpl.items()}}


def mean_of(values: List[float]) -> float:
    return float(np.mean(values)) if len(values) else 0.0


# ===========================================================================
# E3/E4 — RETRIEVAL
# ===========================================================================
class DenseEmbedder:
    def __init__(self, name: str):
        self.name = name
        self.model = None
        self.error: Optional[str] = None
        self.load_ms = 0.0

    def load(self) -> bool:
        t0 = time.perf_counter()
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.name)
            self.load_ms = (time.perf_counter() - t0) * 1000
            return True
        except Exception as exc:  # noqa: BLE001
            self.error = f"{type(exc).__name__}: {str(exc)[:140]}"
            return False

    def encode(self, texts: List[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True), dtype=np.float32)


class BM25:
    def __init__(self, docs_tokens: List[List[str]]):
        self.docs = docs_tokens
        self.N = len(docs_tokens)
        self.avgdl = max(sum(len(d) for d in docs_tokens) / max(self.N, 1), 1e-9)
        df: Counter = Counter()
        for d in docs_tokens:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in docs_tokens]

    def scores(self, query_tokens: List[str]) -> np.ndarray:
        s = np.zeros(self.N, dtype=np.float64)
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            for t in query_tokens:
                if t in tf:
                    f = tf[t]
                    s[i] += self.idf.get(t, 0.0) * f * (BM25_K1 + 1) / (f + BM25_K1 * (1 - BM25_B + BM25_B * dl / self.avgdl))
        return s


def rank_order(scores: np.ndarray, mask: Optional[np.ndarray] = None) -> np.ndarray:
    s = scores.astype(float).copy()
    if mask is not None:
        s[~mask] = -1e18
    return np.argsort(-s, kind="stable")


def rrf_scores(order_a: np.ndarray, order_b: np.ndarray, n: int) -> np.ndarray:
    ra, rb = np.empty(n), np.empty(n)
    ra[order_a] = np.arange(1, n + 1)
    rb[order_b] = np.arange(1, n + 1)
    return 1.0 / (RRF_K + ra) + 1.0 / (RRF_K + rb)


def query_metrics(order: np.ndarray, rel: np.ndarray) -> Dict[str, float]:
    R = int(rel.sum())
    if R == 0:
        return {"hit1": 0.0, "hit3": 0.0, "hit5": 0.0, "rr": 0.0, "ndcg": 0.0}
    top = order[:10]
    gains = rel[top].astype(float)
    first = np.nonzero(gains)[0]
    dcg = float(sum(g / math.log2(i + 2) for i, g in enumerate(gains)))
    idcg = float(sum(1.0 / math.log2(i + 2) for i in range(min(R, 10))))
    return {
        "hit1": float(rel[order[:1]].any()), "hit3": float(rel[order[:3]].any()),
        "hit5": float(rel[order[:5]].any()),
        "rr": float(1.0 / (first[0] + 1)) if len(first) else 0.0,
        "ndcg": dcg / idcg if idcg > 0 else 0.0,
    }


def build_chunks(docs: List[Dict[str, Any]], chunk_size: int) -> List[Dict[str, Any]]:
    overlap = max(1, round(chunk_size * OVERLAP_RATIO))
    chunks: List[Dict[str, Any]] = []
    with patch.object(settings.rag, "chunk_size", chunk_size), patch.object(settings.rag, "chunk_overlap", overlap):
        for d in docs:
            for i, c in enumerate(chunk_text(d["text"])):
                chunks.append({"doc": d["id"], "idx": i, "text": c})
    return chunks


def load_corpus_for_retrieval() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    corpus = json.loads((DATASET_DIR / "corpus.json").read_text(encoding="utf-8"))
    docs = [{"id": a["id"], "lang": a["lang"], "kind": "article", "text": "\n\n".join(a["paragraphs"])} for a in corpus["articles"]]
    docs += [{"id": d["id"], "lang": d["lang"], "kind": "distractor", "text": d["text"]} for d in corpus["distractors"]]
    lang_of = {a["id"]: a["lang"] for a in corpus["articles"]}
    queries: List[Dict[str, Any]] = []
    for a in corpus["articles"]:
        for q in a["queries"]:
            queries.append({"q": q["q"], "span": q["span"], "type": q["type"], "doc": a["id"], "lang": a["lang"]})
    for q in corpus["cross_lingual_queries"]:
        queries.append({"q": q["q"], "span": q["span"], "type": "cross-lingual", "doc": q["doc"], "lang": lang_of[q["doc"]]})
    return docs, queries, corpus


def run_retrieval() -> None:
    out("## E3 — Semantic retrieval (FR4.1/FR4.2): lexical vs dense vs hybrid")
    out()
    docs, queries, _ = load_corpus_for_retrieval()
    chunk_sizes = [int(x) for x in ARGS.chunk_sizes.split(",") if x.strip()]
    n_art = sum(1 for d in docs if d["kind"] == "article")
    out(f"Corpus: **{n_art}** bài (4 vi + 4 en, thực thể hư cấu để tránh rò rỉ kiến thức tiền huấn luyện) + "
        f"**{len(docs) - n_art}** đoạn nhiễu song ngữ. **{len(queries)}** truy vấn "
        f"({sum(1 for q in queries if q['type'] == 'lexical')} lexical, "
        f"{sum(1 for q in queries if q['type'] == 'paraphrase')} paraphrase, "
        f"{sum(1 for q in queries if q['type'] == 'cross-lingual')} cross-lingual). "
        f"Một chunk là *liên quan* nếu chứa đáp án (so khớp chuẩn hóa). Cửa sổ chunk dùng overlap 10% như hệ thống.")
    out()

    sys_model = settings.rag.embedding_model
    names = [sys_model] + [n.strip() for n in ARGS.embedders.split(",") if n.strip() and n.strip() != sys_model]
    embedders: Dict[str, DenseEmbedder] = {}
    for n in names:
        e = DenseEmbedder(n)
        if e.load():
            embedders[n] = e
            out(f"- Dense model `{n}`: nạp thành công ({e.load_ms:.0f} ms)" + (" — **model mặc định của hệ thống**" if n == sys_model else ""))
        else:
            out(f"- Dense model `{n}`: **không khả dụng** ({e.error})")
    if not embedders:
        out("- Không có dense model nào khả dụng -> chỉ đánh giá BM25. Chạy lại có mạng (bỏ `--offline-models`) để tải model.")
    out()

    q_enc: Dict[str, np.ndarray] = {}
    q_encode_ms: Dict[str, float] = {}
    for n, e in embedders.items():
        t0 = time.perf_counter()
        q_enc[n] = e.encode([q["q"] for q in queries])
        q_encode_ms[n] = (time.perf_counter() - t0) * 1000 / len(queries)

    system_names = ["BM25"] + [f"Dense[{n}]" for n in embedders] + [f"Hybrid[{n}]" for n in embedders]
    results: Dict[int, Dict[str, Dict[str, Dict[str, List[float]]]]] = {}
    coverage: Dict[int, float] = {}
    chunk_counts: Dict[int, int] = {}
    embed_throughput: Dict[str, float] = {}
    keep_for_parity: Dict[str, Any] = {}

    for cs in chunk_sizes:
        chunks = build_chunks(docs, cs)
        chunk_counts[cs] = len(chunks)
        norm_chunks = [norm_str(c["text"]) for c in chunks]
        rel = np.array([[norm_str(q["span"]) in nc for nc in norm_chunks] for q in queries], dtype=bool)
        coverage[cs] = float((rel.sum(axis=1) > 0).mean())
        bm25 = BM25([tokens_of(c["text"]) for c in chunks])
        bm_scores = [bm25.scores(tokens_of(q["q"])) for q in queries]
        dense_scores: Dict[str, np.ndarray] = {}
        for n, e in embedders.items():
            t0 = time.perf_counter()
            emb = e.encode([c["text"] for c in chunks])
            if cs == ARGS.focus_chunk:
                embed_throughput[n] = len(chunks) / max(time.perf_counter() - t0, 1e-9)
            dense_scores[n] = q_enc[n] @ emb.T
            if n == sys_model and cs == settings.rag.chunk_size:
                keep_for_parity = {"chunks": chunks, "emb": emb, "q_emb": q_enc[n], "queries": queries,
                                   "dense": dense_scores[n], "rel": rel}
        results[cs] = {"global": {}, "scoped": {}}
        for setting in ("global", "scoped"):
            for sname in system_names:
                results[cs][setting][sname] = {k: [] for k in ["hit1", "hit3", "hit5", "rr", "ndcg"]}
            for qi, q in enumerate(queries):
                mask = None if setting == "global" else np.array([c["doc"] == q["doc"] for c in chunks], dtype=bool)
                orders = {"BM25": rank_order(bm_scores[qi], mask)}
                for n in embedders:
                    orders[f"Dense[{n}]"] = rank_order(dense_scores[n][qi], mask)
                    orders[f"Hybrid[{n}]"] = rank_order(rrf_scores(orders["BM25"], orders[f"Dense[{n}]"], len(chunks)), mask)
                for sname, order in orders.items():
                    m = query_metrics(order, rel[qi])
                    for k, v in m.items():
                        results[cs][setting][sname][k].append(v)

    RESULTS["E3_retrieval"] = {"chunk_counts": chunk_counts, "coverage": coverage, "per_chunk": results,
                               "q_encode_ms": q_encode_ms, "embed_chunks_per_s": embed_throughput,
                               "embedders_available": list(embedders), "queries": queries}

    out("**Độ phủ đáp án theo chunk size** (tỷ lệ truy vấn có ít nhất 1 chunk chứa trọn đáp án; còn lại bị cắt ngang ranh giới chunk -> tính là hụt)")
    out()
    md_table(["Chunk size (token)", "Số chunk", "Answer coverage"],
             [[cs, chunk_counts[cs], f"{coverage[cs]:.3f}"] for cs in chunk_sizes])

    for setting, title in (("global", "Toàn corpus (không giới hạn URL) — kịch bản khó"),
                           ("scoped", "Giới hạn trong tài liệu hiện tại (như extension gọi với `url`) — kịch bản sản phẩm")):
        out(f"### {title}")
        out()
        table = []
        for cs in chunk_sizes:
            for sname in system_names:
                m = results[cs][setting][sname]
                table.append([cs, sname + (" (production)" if sname == f"Dense[{sys_model}]" and cs == settings.rag.chunk_size else ""),
                              f"{mean_of(m['hit1']):.3f}", f"{mean_of(m['hit3']):.3f}", f"{mean_of(m['hit5']):.3f}",
                              fmt_ci(ci_mean(m["rr"])), f"{mean_of(m['ndcg']):.3f}"])
        md_table(["Chunk", "Hệ thống", "Hit@1", "Hit@3", "Hit@5", "MRR@10 (95% CI)", "nDCG@10"], table)

    focus = ARGS.focus_chunk if ARGS.focus_chunk in results else chunk_sizes[0]
    out(f"### Phân tích theo loại truy vấn và ngôn ngữ (global, chunk = {focus}) — MRR@10")
    out()
    groups = [("lexical", lambda q: q["type"] == "lexical"), ("paraphrase", lambda q: q["type"] == "paraphrase"),
              ("cross-lingual", lambda q: q["type"] == "cross-lingual"), ("tài liệu vi", lambda q: q["lang"] == "vi"),
              ("tài liệu en", lambda q: q["lang"] == "en")]
    table = []
    for gname, pred in groups:
        idx = [i for i, q in enumerate(queries) if pred(q)]
        row = [f"{gname} (n={len(idx)})"]
        for sname in system_names:
            row.append(f"{mean_of([results[focus]['global'][sname]['rr'][i] for i in idx]):.3f}")
        table.append(row)
    md_table(["Nhóm"] + system_names, table)

    out(f"### Kiểm định cặp (global, chunk = {focus}) — ΔRR so với BM25")
    out()
    table = []
    base = results[focus]["global"]["BM25"]["rr"]
    for sname in system_names[1:]:
        m, lo, hi, p = paired_diff(results[focus]["global"][sname]["rr"], base)
        table.append([sname, f"{m:+.3f}", f"[{lo:+.3f}, {hi:+.3f}]", fmt_p(p), "có ý nghĩa" if p < 0.05 else "không có ý nghĩa"])
    if table:
        md_table(["Hệ thống − BM25", "ΔMRR", "95% CI", "p", "α = 0.05"], table)
    else:
        out("(Không có dense model khả dụng để so sánh.)")
        out()

    if embedders:
        out("**Chi phí tính toán (máy hiện tại)**")
        out()
        md_table(["Model", "Encode truy vấn (ms/câu)", f"Encode chunk (chunk/s, size={focus})"],
                 [[n, f"{q_encode_ms[n]:.1f}", f"{embed_throughput.get(n, 0):.1f}"] for n in embedders])

    run_parity(keep_for_parity)


def run_parity(ctx: Dict[str, Any]) -> None:
    out("## E4 — Production parity: ChromaDB (HNSW) so với cosine chính xác")
    out()
    if not ctx:
        out("Bỏ qua: cần dense model mặc định của hệ thống và chunk size mặc định nằm trong `--chunk-sizes`.")
        out()
        return
    chunks, emb, q_emb, queries, dense = ctx["chunks"], ctx["emb"], ctx["q_emb"], ctx["queries"], ctx["dense"]
    chroma_gateway._collection = None
    chroma_gateway._client = None
    ids = [f"{c['doc']}::{c['idx']}" for c in chunks]
    chroma_gateway.upsert_documents(
        ids=ids, documents=[c["text"] for c in chunks], embeddings=emb.tolist(),
        metadatas=[{"url": c["doc"], "title": c["doc"], "source": c["doc"], "content_type": "article", "chunk_index": c["idx"]} for c in chunks])
    agree1 = agree3 = 0
    lat = []
    for qi in range(len(queries)):
        t0 = time.perf_counter()
        res = chroma_gateway.query_documents(q_emb[qi].tolist(), top_k=TOP_K_RAG, url="")
        lat.append((time.perf_counter() - t0) * 1000)
        got = res["documents"][0]
        exact = [chunks[i]["text"] for i in np.argsort(-dense[qi], kind="stable")[:TOP_K_RAG]]
        agree1 += int(bool(got) and got[0] == exact[0])
        agree3 += int(set(got) == set(exact))
    n = len(queries)
    md_table(["Chỉ số", "Giá trị"], [
        ["Số chunk trong ChromaDB", len(chunks)],
        ["Top-1 trùng khớp với cosine chính xác", f"{agree1}/{n} ({agree1 / n:.1%})"],
        ["Tập top-3 trùng khớp", f"{agree3}/{n} ({agree3 / n:.1%})"],
        ["Median độ trễ query ChromaDB (ms)", f"{median_ms(lat):.2f}"],
    ])
    out("Kết luận: nếu tỷ lệ trùng khớp = 100% thì số liệu truy xuất của E3 chuyển giao nguyên vẹn sang đường chạy production (ChromaDB).")
    out()
    RESULTS["E4_parity"] = {"top1_agree": agree1 / n, "top3_set_agree": agree3 / n, "median_ms": median_ms(lat)}
    return


# ===========================================================================
# E5/E6 — LLM EXPERIMENTS
# ===========================================================================
class Budget:
    def __init__(self, limit: int):
        self.limit, self.calls = limit, 0

    def left(self) -> int:
        return self.limit - self.calls


BUDGET = Budget(ARGS.max_llm_calls)


def llm_call(api_key: str, prompt: str, model: Optional[str] = None) -> Tuple[Optional[str], float]:
    if BUDGET.left() <= 0:
        return None, 0.0
    for attempt in range(4):
        try:
            t0 = time.perf_counter()
            text = call_llm_sync(api_key, prompt, model)
            BUDGET.calls += 1
            time.sleep(ARGS.llm_sleep)
            return text, (time.perf_counter() - t0) * 1000
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                time.sleep(10 * (attempt + 1))
                continue
            BUDGET.calls += 1
            return None, 0.0
    return None, 0.0


def rouge_n(cand: List[str], ref: List[str], n: int) -> float:
    def grams(t): return Counter(tuple(t[i:i + n]) for i in range(len(t) - n + 1))
    c, r = grams(cand), grams(ref)
    common = sum((c & r).values())
    if common == 0:
        return 0.0
    p, rc = common / sum(c.values()), common / sum(r.values())
    return 2 * p * rc / (p + rc)


def rouge_l(cand: List[str], ref: List[str]) -> float:
    if not cand or not ref:
        return 0.0
    prev = [0] * (len(ref) + 1)
    for a in cand:
        cur = [0]
        for j, b in enumerate(ref, 1):
            cur.append(prev[j - 1] + 1 if a == b else max(prev[j], cur[-1]))
        prev = cur
    lcs = prev[-1]
    if lcs == 0:
        return 0.0
    p, r = lcs / len(cand), lcs / len(ref)
    return 2 * p * r / (p + r)


def summary_metrics(cand: str, ref: str, source: str) -> Dict[str, float]:
    ct, rt = tokens_of(cand), tokens_of(ref)
    ref_nums, src_nums, cand_nums = set(numbers_of(ref)), set(numbers_of(source)), set(numbers_of(cand))
    return {
        "rouge1": rouge_n(ct, rt, 1), "rouge2": rouge_n(ct, rt, 2), "rougeL": rouge_l(ct, rt),
        "num_recall": (len(ref_nums & cand_nums) / len(ref_nums)) if ref_nums else 1.0,
        "unsupported_num": (len(cand_nums - src_nums) / len(cand_nums)) if cand_nums else 0.0,
        "compression": len(ct) / max(len(tokens_of(source)), 1),
    }


JUDGE_TEMPLATE = (
    "Bạn là giám khảo đánh giá bản tóm tắt. Chỉ dựa vào BÀI GỐC, chấm bản TÓM TẮT theo thang 1-5:\n"
    "- faithfulness: mọi thông tin trong tóm tắt đều có trong bài gốc (5 = không bịa, không sai số liệu)\n"
    "- coverage: bao phủ các ý/số liệu quan trọng của bài gốc (5 = đầy đủ)\n"
    "- fluency: tiếng Việt mạch lạc, tự nhiên (5 = rất tốt)\n"
    "Chỉ trả về đúng một dòng JSON: {{\"faithfulness\": n, \"coverage\": n, \"fluency\": n}}\n\n"
    "BÀI GỐC:\n{source}\n\nTÓM TẮT:\n{summary}\n"
)


def parse_judge(raw: Optional[str]) -> Optional[Dict[str, float]]:
    if not raw:
        return None
    m = re.search(r"\{[^{}]*\}", raw, re.DOTALL)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return {k: float(d[k]) for k in ("faithfulness", "coverage", "fluency")}
    except Exception:
        return None


def run_summarization(api_key: str, articles: List[Dict[str, Any]]) -> None:
    out("## E5 — Summarization quality & faithfulness (Gemini thật)")
    out()
    out(f"Hệ thống: prompt `build_article_summary_prompt` + `call_llm_sync` + `parse_title_and_bullets` (đúng chuỗi của "
        f"`summarize_article`, chạy đồng bộ). Baseline: **Lead-N** (N từ đầu bài, N = độ dài tóm tắt tham chiếu). "
        f"Mỗi bài sinh {ARGS.summ_repeats} lần. Tham chiếu: tóm tắt tiếng Việt viết tay. "
        f"Judge: Gemini chấm không cần tham chiếu (1–5) theo faithfulness/coverage/fluency.")
    out()
    llm: Dict[str, List[float]] = {k: [] for k in ["rouge1", "rouge2", "rougeL", "num_recall", "unsupported_num", "compression", "latency_ms", "fail"]}
    lead: Dict[str, List[float]] = {k: [] for k in ["rouge1", "rouge2", "rougeL", "num_recall", "unsupported_num", "compression"]}
    judge: Dict[str, Dict[str, List[float]]] = {"llm": {k: [] for k in ("faithfulness", "coverage", "fluency")},
                                                 "lead": {k: [] for k in ("faithfulness", "coverage", "fluency")}}
    per_article_llm: Dict[str, List[float]] = {}
    per_article_lead: Dict[str, float] = {}
    consistency: List[float] = []
    judge_fail = 0
    for art in articles:
        if BUDGET.left() <= 0:
            out(f"> Dừng sớm: hết ngân sách {ARGS.max_llm_calls} lời gọi.")
            break
        source = "\n\n".join(art["paragraphs"])
        ref = art["reference_summary_vi"]
        n_ref = len(ref.split())
        lead_text = " ".join(source.split()[:n_ref])
        lm = summary_metrics(lead_text, ref, source)
        for k in lead:
            lead[k].append(lm[k])
        per_article_lead[art["id"]] = lm["rougeL"]
        jr, _ = llm_call(api_key, JUDGE_TEMPLATE.format(source=source, summary=lead_text), ARGS.judge_model)
        jp = parse_judge(jr)
        if jp:
            for k, v in jp.items():
                judge["lead"][k].append(v)
        else:
            judge_fail += 1
        gens: List[str] = []
        for r in range(ARGS.summ_repeats):
            raw, ms = llm_call(api_key, build_article_summary_prompt(art["title"], source))
            parsed = parse_title_and_bullets(raw or "", title_marker="TIÊU ĐỀ:")
            summary = parsed["bullets"] or ""
            if not summary:
                llm["fail"].append(1.0)
                continue
            llm["fail"].append(0.0)
            gens.append(summary)
            m = summary_metrics(summary, ref, source)
            for k in ["rouge1", "rouge2", "rougeL", "num_recall", "unsupported_num", "compression"]:
                llm[k].append(m[k])
            llm["latency_ms"].append(ms)
            per_article_llm.setdefault(art["id"], []).append(m["rougeL"])
            jr, _ = llm_call(api_key, JUDGE_TEMPLATE.format(source=source, summary=summary), ARGS.judge_model)
            jp = parse_judge(jr)
            if jp:
                for k, v in jp.items():
                    judge["llm"][k].append(v)
            else:
                judge_fail += 1
        if len(gens) >= 2:
            consistency.append(rouge_n(tokens_of(gens[0]), tokens_of(gens[1]), 1))

    if not llm["rouge1"]:
        out("Không thu được tóm tắt hợp lệ (kiểm tra API key/quota).")
        out()
        return
    rows = []
    for name, d in (("Gemini (production prompt)", llm), ("Lead-N baseline", lead)):
        rows.append([name, fmt_ci(ci_mean(d["rouge1"])), fmt_ci(ci_mean(d["rouge2"])), fmt_ci(ci_mean(d["rougeL"])),
                     fmt_ci(ci_mean(d["num_recall"])), fmt_ci(ci_mean(d["unsupported_num"])), f"{mean_of(d['compression']):.2f}"])
    md_table(["Hệ thống", "ROUGE-1 F1", "ROUGE-2 F1", "ROUGE-L F1", "Numeric recall", "Unsupported-number rate", "Compression"], rows)
    ids = [a for a in per_article_llm if a in per_article_lead]
    if ids:
        m, lo, hi, p = paired_diff([mean_of(per_article_llm[a]) for a in ids], [per_article_lead[a] for a in ids])
        out(f"Paired bootstrap (theo bài, n={len(ids)}): ΔROUGE-L (Gemini − Lead-N) = {m:+.3f}, 95% CI [{lo:+.3f}, {hi:+.3f}], p = {fmt_p(p)}")
        out()
    rows = [[name] + [fmt_ci(ci_mean(judge[name][k]), 2) for k in ("faithfulness", "coverage", "fluency")] + [len(judge[name]["faithfulness"])]
            for name in ("llm", "lead")]
    md_table(["LLM-judge (1–5)", "Faithfulness", "Coverage", "Fluency", "n chấm"], rows)
    out(f"- Tỷ lệ lỗi định dạng/không parse được của hệ thống: {mean_of(llm['fail']):.1%}; judge không parse được: {judge_fail}")
    if consistency:
        out(f"- Độ nhất quán giữa 2 lần sinh (ROUGE-1): {mean_of(consistency):.3f}")
    out(f"- Median độ trễ Gemini: {median_ms(llm['latency_ms']):.0f} ms")
    out()
    RESULTS["E5_summarization"] = {"llm": llm, "lead": lead, "judge": judge}


def answer_correct(answer: str, span: str) -> bool:
    keys = numbers_of(span)
    if keys:
        got = set(numbers_of(answer))
        return all(k in got for k in keys)
    return norm_str(span) in norm_str(answer)


def run_rag_answer(api_key: str, docs: List[Dict[str, Any]], queries: List[Dict[str, Any]],
                   retriever: Optional[DenseEmbedder]) -> None:
    out("## E6 — RAG end-to-end: closed-book vs RAG vs oracle-context (Gemini thật)")
    out()
    qs = [q for q in queries if q["type"] != "cross-lingual"]
    doc_text = {d["id"]: d["text"] for d in docs}
    out(f"{len(qs)} truy vấn có đáp án số/cụm từ rõ ràng (bỏ nhóm cross-lingual vì đáp án bằng ngôn ngữ khác). "
        f"Đúng nếu mọi số trong đáp án chuẩn xuất hiện trong câu trả lời (hoặc cụm từ chuẩn hóa nếu không có số). "
        f"Prompt RAG = `build_rag_ask_prompt` của hệ thống. Thực thể là hư cấu nên closed-book phải thất bại — đây là nhóm đối chứng.")
    out()
    chunks = build_chunks(docs, settings.rag.chunk_size)
    emb = retriever.encode([c["text"] for c in chunks]) if retriever else None
    bm25 = BM25([tokens_of(c["text"]) for c in chunks])
    conds = ["closed_book", "rag_top3 (production)", "oracle_context"]
    correct: Dict[str, List[bool]] = {c: [] for c in conds}
    abstain: Dict[str, int] = {c: 0 for c in conds}
    ctx_hit: List[bool] = []
    used = 0
    for q in qs:
        if BUDGET.left() < 3:
            out(f"> Dừng sớm sau {used} truy vấn: hết ngân sách {ARGS.max_llm_calls} lời gọi.")
            break
        mask = np.array([c["doc"] == q["doc"] for c in chunks], dtype=bool)
        if emb is not None:
            scores = emb @ retriever.encode([q["q"]])[0]
        else:
            scores = bm25.scores(tokens_of(q["q"]))
        top = rank_order(scores, mask)[:TOP_K_RAG]
        ctx = [{"text": chunks[i]["text"]} for i in top]
        ctx_hit.append(any(norm_str(q["span"]) in norm_str(c["text"]) for c in ctx))
        prompts = {
            "closed_book": f"Trả lời ngắn gọn bằng tiếng Việt: {q['q']}",
            "rag_top3 (production)": build_rag_ask_prompt(q["q"], ctx),
            "oracle_context": build_rag_ask_prompt(q["q"], [{"text": doc_text[q["doc"]]}]),
        }
        for cond, prompt in prompts.items():
            ans, _ = llm_call(api_key, prompt)
            ans = ans or ""
            correct[cond].append(answer_correct(ans, q["span"]))
            abstain[cond] += int("không tìm thấy thông tin" in ans.lower())
        used += 1
    n = len(ctx_hit)
    if n == 0:
        out("Không thu được câu trả lời nào.")
        out()
        return
    rows = []
    for c in conds:
        rows.append([c, fmt_ci(ci_mean([float(x) for x in correct[c]])), f"{abstain[c]}/{n}"])
    md_table(["Điều kiện", "Accuracy (95% CI)", "Từ chối trả lời"], rows)
    for a, b in (("rag_top3 (production)", "closed_book"), ("oracle_context", "rag_top3 (production)")):
        bb, cc, p = mcnemar_exact(correct[a], correct[b])
        out(f"- McNemar {a} vs {b}: {bb} đúng-hơn / {cc} kém-hơn, p = {p:.4f}")
    with_ctx = [c for c, h in zip(correct["rag_top3 (production)"], ctx_hit) if h]
    without = [c for c, h in zip(correct["rag_top3 (production)"], ctx_hit) if not h]
    out(f"- Accuracy RAG khi context đã chứa đáp án: {mean_of([float(x) for x in with_ctx]):.3f} (n={len(with_ctx)}); "
        f"khi context KHÔNG chứa đáp án: {mean_of([float(x) for x in without]):.3f} (n={len(without)}) "
        f"-> độ phủ truy xuất là cận trên của chất lượng sinh.")
    out()
    RESULTS["E6_rag_answer"] = {"correct": correct, "abstain": abstain, "ctx_hit": ctx_hit}


# ===========================================================================
# REPORT
# ===========================================================================
PLAN_MD = """# HoverAI — Research Benchmark Report

> Tài liệu này gồm **kế hoạch thực nghiệm** (mục 1–3) và **kết quả** do `benchmarks/research/run_research_benchmark.py`
> sinh tự động ở mục 4. Mỗi lần chạy sẽ ghi đè phần kết quả; dữ liệu thô nằm trong `benchmarks/research/results/`.

## 1. Câu hỏi nghiên cứu & giả thuyết

| RQ | Câu hỏi | Giả thuyết (H) | Thực nghiệm |
|----|---------|----------------|-------------|
| RQ1 | Bộ phát hiện giả mạo tên miền (FR2.2) có tổng quát hóa ngoài unit test không? | H1: tốt với typosquat/affix/subdomain-spoof; **yếu** với TLD vùng (`google.com.vn`), hậu tố `.com.vn`, tên công nghệ (`Node.js`) và link IP | E1 |
| RQ1b | Cơ chế đối chiếu Tiêu đề–Nội dung (`detect_headline_manipulation`) có phát hiện được thủ thuật cắt họ tên đánh tráo khái niệm (VD: *Hà Châu Phi* → *"cầu thủ châu Phi"*) và tin đồn thất thiệt mà không báo động giả trên bài thật về địa danh? | H1b: Baseline chỉ xét từ khóa tiêu đề bỏ sót 100% nhóm đánh tráo khái niệm và tin đồn; kết hợp phát hiện cắt họ tên + đối chiếu bác bỏ trong bài giúp nâng Recall lên 100% với FPR = 0% trên nhóm đối chứng địa danh | E1b |
| RQ2 | Chuỗi trích xuất Trafilatura→Newspaper3k có bền khi cấu trúc HTML thay đổi? | H2: Trafilatura vượt baseline trên template ngữ nghĩa nhưng giảm trên `div soup`; chế độ precision đánh đổi recall | E2 |
| RQ3 | Chunk size, loại retriever (BM25/dense/hybrid) và model embedding ảnh hưởng thế nào tới truy xuất, đặc biệt tiếng Việt và truy vấn chéo ngôn ngữ? | H3: `all-MiniLM-L6-v2` (tiếng Anh) kém trên tiếng Việt/cross-lingual; model đa ngữ và hybrid cải thiện; chunk nhỏ tăng độ chính xác nhưng giảm answer coverage | E3 |
| RQ4 | Kết quả truy xuất chính xác có giữ nguyên trên đường chạy production (ChromaDB HNSW)? | H4: top-1/top-3 trùng 100% ở quy mô nhỏ | E4 |
| RQ5 | Tóm tắt của Gemini có trung thực (không bịa số liệu) và tốt hơn baseline trích xuất? | H5: vượt Lead-N về ROUGE/judge; tỷ lệ số liệu không có trong nguồn thấp | E5 (`--llm`) |
| RQ6 | RAG cải thiện bao nhiêu so với closed-book, còn cách oracle bao xa, và truy xuất giới hạn sinh ra sao? | H6: closed-book ≈ 0 (thực thể hư cấu); RAG < oracle; accuracy phụ thuộc mạnh vào việc context chứa đáp án | E6 (`--llm`) |

## 2. Phương pháp

- **Dataset tái lập** (`benchmarks/research/datasets/`): `corpus.json` (8 bài vi/en hư cấu, 24 truy vấn + 6 truy vấn chéo ngôn ngữ, 12 đoạn nhiễu, tóm tắt tham chiếu) và `phishing.json` (~90 cặp có nhãn, 14 danh mục + 1 nhóm ngoài phạm vi) và `clickbait.json` (36 bài tiếng Việt). Hash SHA-256 của dataset được ghi vào kết quả.
- **Thực thể hư cấu** để loại trừ việc LLM/embedding "biết sẵn" đáp án.
- **Baseline & ablation**: phishing (exact-host, substring, naive eTLD+1, bỏ alias map); extraction (body text, all-`<p>`, Trafilatura recall mode); retrieval (BM25, dense, hybrid RRF); RAG (closed-book, oracle context); tóm tắt (Lead-N).
- **Thống kê**: bootstrap percentile 95% (B mặc định 2000, seed cố định), paired bootstrap cho hiệu hai hệ thống, McNemar exact cho dữ liệu nhị phân. Không dùng giả định phân phối chuẩn.
- **Độ đo**: Precision/Recall/F1/FPR; Token-F1 + contamination; Hit@k, MRR@10, nDCG@10 (relevance nhị phân theo đáp án); ROUGE-1/2/L, numeric recall, unsupported-number rate, LLM-judge (faithfulness/coverage/fluency); accuracy theo khớp số.

## 3. Mối đe dọa tới tính hợp lệ (Threats to validity)

- **Quy mô nhỏ**: ~30 truy vấn retrieval, 8 bài, ~90 URL → khoảng tin cậy rộng; kết luận mang tính chỉ báo, không phải tuyên bố tổng quát.
- **Dữ liệu tổng hợp**: HTML do template sinh ra chưa bao quát web thật; bài hư cấu ngắn (~100 từ) nên với chunk 512 mỗi bài chỉ có 1 chunk → ablation chunk nhỏ mới phản ánh truy xuất mức đoạn.
- **LLM-as-judge**: dùng cùng họ model với hệ thống nên có thể thiên vị (self-preference); nên đối chiếu thêm bằng `--judge-model` khác và chấm tay một mẫu.
- **Số lần lặp LLM thấp** (mặc định 2) do giới hạn quota; phương sai sinh chưa được ước lượng đầy đủ.
- **Đo độ trễ** phụ thuộc máy; chỉ so sánh tương đối trong cùng một lần chạy.
- **Rò rỉ nhãn**: ranh giới câu hỏi/đáp án do tác giả viết cùng lúc với bài; nên bổ sung truy vấn do người khác viết.

## 4. Kết quả thực nghiệm (tự động sinh)

"""


def write_report(env: Dict[str, Any]) -> None:
    header = [f"**Lần chạy:** `{env['timestamp']}` · `{env['git']}` · Python `{env['python']}` · {env['os']} · seed `{env['seed']}` · bootstrap B=`{env['bootstrap_B']}`", ""]
    header.append("**Phiên bản thư viện:** " + ", ".join(f"{k} {v}" for k, v in env["packages"].items()))
    header.append("")
    header.append("**Hash dataset:** " + ", ".join(f"`{k}`={v}" for k, v in env["datasets"].items()))
    header.append("")
    header.append("**Mặc định hệ thống:** " + ", ".join(f"{k}=`{v}`" for k, v in env["system_defaults"].items()))
    header.append("")
    REPORT_PATH.write_text(PLAN_MD + "\n".join(header) + "\n" + "\n".join(REPORT_LINES) + "\n", encoding="utf-8")


def main() -> int:
    env = environment_block()
    RESULTS["environment"] = env
    only = {x.strip() for x in ARGS.only.split(",") if x.strip()}
    out("# Kết quả")
    out()
    out(f"Lần chạy `{env['timestamp']}` · `{env['git']}` · seed {ARGS.seed} · bootstrap B={ARGS.bootstrap}")
    out()
    t_start = time.perf_counter()
    if "phishing" in only:
        run_phishing()
    if "clickbait" in only:
        run_clickbait()
    if "extraction" in only:
        run_extraction()
    retriever: Optional[DenseEmbedder] = None
    if "retrieval" in only:
        run_retrieval()
    if ARGS.llm:
        key = settings.llm.api_key
        tasks = {t.strip() for t in ARGS.llm_tasks.split(",")}
        if not key:
            out("## E5/E6 — bỏ qua: chưa cấu hình `GEMINI_API_KEY` trong `.env`")
            out()
        else:
            corpus = json.loads((DATASET_DIR / "corpus.json").read_text(encoding="utf-8"))
            docs, queries, _ = load_corpus_for_retrieval()
            if "summarization" in tasks:
                run_summarization(key, corpus["articles"])
            if "rag_answer" in tasks:
                e = DenseEmbedder(settings.rag.embedding_model)
                retriever = e if e.load() else None
                run_rag_answer(key, docs, queries, retriever)
            out(f"_Đã dùng {BUDGET.calls}/{ARGS.max_llm_calls} lời gọi Gemini._")
            out()
    else:
        out("_E5/E6 (tóm tắt, RAG end-to-end) chưa chạy — thêm `--llm` để bật (cần `GEMINI_API_KEY`)._")
        out()
    elapsed = time.perf_counter() - t_start
    out(f"_Tổng thời gian thực nghiệm: {elapsed:.1f}s_")
    RESULTS["elapsed_s"] = elapsed
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_path = RESULTS_DIR / f"research_{stamp}.json"
    raw_path.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o)), encoding="utf-8")
    if not ARGS.no_report:
        write_report(env)
        print(f"\n[+] Báo cáo: {REPORT_PATH}")
    print(f"[+] Dữ liệu thô: {raw_path}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        import shutil
        shutil.rmtree(TEMP_CHROMA_DIR, ignore_errors=True)
