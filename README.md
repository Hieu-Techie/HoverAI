# HoverAI — Web Link Analysis & Real-Time Contextual AI Assistant

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688?logo=fastapi&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.4+-FF6B6B?logo=database&logoColor=white)
![Chrome Extension](https://img.shields.io/badge/Chrome%20Extension-Manifest%20V3-4285F4?logo=google-chrome&logoColor=white)
![LLM](https://img.shields.io/badge/LLM-Multi--Provider%20BYOK%20%7C%20Ollama-FF6F00?logo=google&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-52%2F52%20PASS-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green?logo=opensourceinitiative&logoColor=white)

🌐 **English** | [Vietnamese](README.vi.md)

A Privacy-First / Local-First Chrome Extension (Manifest V3) paired with a local FastAPI backend for pre-click link security checks, clickbait verification, multi-tier content extraction, AI summarization, and real-time Local RAG Q&A via `Alt + Hover`.

## 📋 Table of Contents

- [✨ Features](#-features)
- [💻 Requirements](#-requirements)
- [🚀 Installation](#-installation)
- [📖 Usage](#-usage)
- [🧠 Architecture & AI Pipeline](#-architecture--ai-pipeline)
- [🔌 API Endpoints](#-api-endpoints)
- [🧪 Quality Assurance](#-quality-assurance)
- [📊 Current Metrics](#-current-metrics)
- [📁 Project Structure](#-project-structure)
- [🛠️ Troubleshooting](#️-troubleshooting)
- [📚 Documentation](#-documentation)
- [🤝 Contributing](#-contributing)
- [📝 License](#-license)
- [📧 Contact](#-contact)
- [🌟 Acknowledgments](#-acknowledgments)

## ✨ Features

- 🖱️ **Pre-Click Trigger & Active-Tab Inspection:** Hold `Alt + Hover` (customizable across 7 modifier modes, `300 ms` debounce, auto-flipping smart positioning) or click the extension icon to analyze the open tab immediately.
- 🛡️ **Malware & Anti-Phishing Verification:** Fail-closed **Google Safe Browsing API v4** checks (`1h` `TTLCache`) paired with **eTLD+1** domain-mismatch detection aware of 5 multi-part suffixes (`.co.uk`, `.com.au`, `.co.jp`, `.com.br`, `.co.in`) and 9 official alias pairs (`youtu.be` ↔ `youtube.com`, `fb.com` ↔ `facebook.com`, etc.).
- 🌐 **Browser-First Cookie HTML Fetch:** Prioritizes fetching HTML inside the Chrome Service Worker using the user's browser session and cookies (`8 s` timeout, `2 MB` cap) before backend fallback, and enriches partial Shopee SPA product pages via Shopee's internal JSON API.
- 📰 **4-Tier Article Extraction & Clickbait Verification:** Cascades through `Trafilatura` → `Newspaper3k` → `Jina Reader` → `Visible DOM Fallback`, combined with a deterministic Vietnamese clickbait and surname-truncation concept-swap verifier (42 surnames, 17 role/action prefixes) and rumor-vs-debunking checks.
- 🛍️ **Product & Video Pipelines:** Extracts e-commerce product metadata across 5 layers (`JSON-LD` → `OpenGraph` → `Microdata` → `H1/Title/Slug` → `Jina Markdown`) and summarizes videos via YouTube transcripts (`vi`/`en`) or `oEmbed` / OpenGraph metadata predictions.
- 🧠 **Local RAG & Streaming Q&A:** Chunks extracted content (`512`-word sliding window, `51`-word overlap, SHA-256 IDs), embeds locally on CPU via `all-MiniLM-L6-v2` (384-dim), persists vectors in **ChromaDB**, retrieves top-3 chunks scoped by `where={"url": u}`, and streams tokens over SSE through the `hoverai-rag-chat` port.
- 🤖 **Multi-Provider BYOK & Local Ollama:** Supports 8 LLM modes (`gemini`, `openai`, `anthropic`, `openrouter`, `groq`, `deepseek`, `ollama` offline, `custom`), keeping API keys strictly isolated inside the Service Worker.
- 💾 **Local Knowledge Dashboard:** Stores up to `100` URL-upserted sessions in `chrome.storage.local` with keyword search, type/date filtering, JSON export, and shortcut settings.

## 💻 Requirements

- Python `3.11+` (`pip`)
- Google Chrome / Chromium (Manifest V3)
- `4 GB` RAM minimum (recommended for local `all-MiniLM-L6-v2` inference)
- PowerShell / Bash
- Optional / User-Controlled API Keys:
  - **Google Safe Browsing API Key** (`SAFETY_API_KEY` in `.env`) for live malware lookups (fails closed if unconfigured)
  - **BYOK LLM Key** configured in the Extension **Options** page (or local **Ollama** offline without cloud API keys)

## 🚀 Installation

1. Clone the repository

```powershell
git clone https://github.com/Hieu-Techie/HoverAI.git
cd HoverAI
```

2. Create a virtual environment for the backend

```powershell
python -m venv backend/venv
```

3. Activate the virtual environment

```powershell
# Windows (PowerShell)
.\backend\venv\Scripts\Activate.ps1

# Linux/Mac
source backend/venv/bin/activate
```

4. Install dependencies and configure `.env`

```powershell
pip install -r backend/requirements.txt
```

Create `.env` in the repository root from `.env.example` and add your keys if applicable:

```powershell
# Windows (PowerShell)
Copy-Item .env.example .env

# Linux/Mac
cp .env.example .env
```

```env
HOST=127.0.0.1
PORT=8000
SAFETY_API_KEY=your_safe_browsing_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
```

5. Load the Chrome Extension (Manifest V3)

- Open Chrome and go to `chrome://extensions/`.
- Enable **Developer mode** (top-right toggle).
- Click **Load unpacked** and select the `HoverAI/extension/` directory.

## 📖 Usage

1. Start the local FastAPI backend from inside `backend/`:

```powershell
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

2. Verify the server is running:

- Health check: `http://127.0.0.1:8000/api/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

3. Open Extension **Options** (`options.html` via right-clicking the HoverAI icon → **Options**) to pick your LLM provider (`gemini`, `openai`, `anthropic`, `openrouter`, `groq`, `deepseek`, `ollama`, or `custom`), set your API key, and customize your hover trigger key.
4. Hold `Alt + Hover` over any hyperlink for `300 ms` (or click the extension toolbar icon for the active tab) to inspect security status, clickbait warnings, AI summary, and ask follow-up questions via streaming RAG chat.
5. Visit **Options** to browse up to `100` saved sessions, filter by article/product/video, or export JSON.

## 🧠 Architecture & AI Pipeline

### Client–Server Isolation & BYOK Security

- **Chrome Extension (4-Layer Content Scripts + Service Worker Proxy):** Content scripts injected into webpages (`config` → `utils` → `services` → `views` → `controllers`) never read raw API keys and never call localhost directly. `background.js` enforces an `ALLOWED_API_PATHS` whitelist (7 POST routes) plus a long-lived SSE port (`hoverai-rag-chat`), injecting stored BYOK keys from `chrome.storage.local` right before forwarding requests to `http://127.0.0.1:8000`.
- **FastAPI Backend (4 Layers & 8 Gateways):** Separates thin routers (`routes/`, 3 routers), Pydantic v2 schemas (`models/`, 6 modules), domain services (`services/`, 7 subpackages), prompt builders (`prompts/`, 4 modules), and external/local adapters (`gateway/`, isolating 100% of external SDKs across 8 gateways: `chroma`, `embedder`, `llm`, `page`, `reader`, `safebrowsing`, `transcript`, `video`).

### Local Embedding & Vector Store

- **Chunking & Embedding:** Extracted text is split into sliding-window chunks (`512` whitespace tokens, `51`-token overlap, deterministic SHA-256 IDs) and embedded locally on CPU using `sentence-transformers/all-MiniLM-L6-v2` (384-dim).
- **ChromaDB HNSW Persistence:** Persisted to `backend/chromadb_data` (`RAG_PERSIST_DIR=./chromadb_data`), retrieving top-3 chunks strictly scoped to the target URL (`where={"url": u}`) to prevent cross-page context leakage.

## 🔌 API Endpoints

All `11` HTTP and SSE routes exposed on `http://127.0.0.1:8000`:

| Router | Method & Endpoint | Description |
|---|---|---|
| Core | `GET /` | Service status & API metadata |
| Core | `GET /api/health` | Detailed health probe (`status="healthy"`, `version="1.0.0"`) |
| Security | `POST /api/check-url-safety` | Safe Browsing API v4 lookup with `1h` `TTLCache` & fail-closed behavior |
| Security | `POST /api/check-phishing` | Anchor-vs-href eTLD+1 & 9-alias domain mismatch detector |
| Content | `POST /api/extract-content` | Server fetch + 4-tier article / 5-layer product / video pipeline + summary |
| Content | `POST /api/extract-content-from-html` | Analyzes browser pre-fetched HTML preserving user session cookies |
| Content | `POST /api/extract-product` | Direct 5-layer product extraction & Shopee API payload enrichment |
| Content | `POST /api/summarize-from-metadata` | Predictive video summary & clickbait warning from title/description |
| RAG | `POST /api/rag/add-documents` | Chunks text, embeds via `all-MiniLM-L6-v2`, and upserts into ChromaDB |
| RAG | `POST /api/rag/query` | URL-scoped (`where={"url": u}`) or global Top-k semantic retrieval |
| RAG | `POST /api/rag/ask` | Streaming SSE RAG answer (`ready` → `token` → `done` / `error`) |

## 🧪 Quality Assurance

Run the full automated architecture audit, unit/E2E suite (7 suites, `52` test cases), and real-CPU performance benchmarks:

```powershell
.\backend\venv\Scripts\python.exe benchmarks/run_test_and_benchmark.py
```

The report is written to:
- [benchmarks/TEST_AND_BENCHMARK.md](benchmarks/TEST_AND_BENCHMARK.md)

Run the reproducible experimental benchmark (`E1–E4` offline, add `--llm` for live Gemini evaluation `E5–E6`):

```powershell
.\backend\venv\Scripts\python.exe benchmarks/research/run_research_benchmark.py --llm --offline-models
```

Statistical results are written to:
- [benchmarks/research/RESEARCH_REPORT.md](benchmarks/research/RESEARCH_REPORT.md)

## 📊 Current Metrics

- **System & Architecture Audit (`benchmarks/run_test_and_benchmark.py`):** `52/52 PASS (0 FAIL)` (architecture & boundary checks, `76/76` `.env.example` settings synchronized with `config.py`, `0` violations).
- **Anti-Phishing (in-scope `n = 83`):** `F1 = 0.81`, `FPR = 0.24` (`57.9%` lower false positive rate vs. exact-host baseline, McNemar `p = 0.0192`).
- **Clickbait & Concept-Swap (`n = 36`):** `F1 = 1.00`, `Recall = 1.00`, `FPR = 0.00` (`p < 0.0001`).
- **Article Extraction (`72` HTML pages):** `Token-F1 = 0.967`, `Contamination = 0.000` (median `17.72 ms/page`).
- **Local RAG & End-to-End QA:** URL-scoped `MRR@10 = 1.000`, `100%` (`30/30`) HNSW parity at `1.86 ms`; Gemini summarization `ROUGE-L = 0.585` (`Faithfulness = 5.00/5.00`); RAG QA accuracy `91.7%` (vs. `8.3%` closed-book control, `p < 0.0001`).
- **Warm CPU Latency (`all-MiniLM-L6-v2`):** End-to-end HTTP `POST /api/rag/query` achieves `81.38 ms` median (`P95 = 90.34 ms`); URL-filtered Chroma search runs in `8.69 ms` (`3.18x` faster than unfiltered search).

## 📁 Project Structure

```text
HoverAI/
|- .env.example                     # Environment template (76 Pydantic settings fields)
|- .gitignore                       # Excludes .env, venv/, __pycache__, chromadb_data/, logs
|- LICENSE                          # MIT License (Copyright © 2026 Hieu-Techie)
|- README.md                        # English documentation (this file)
|- README.vi.md                     # Vietnamese documentation
|- backend/
|  |- requirements.txt
|  |- app/
|     |- config.py                  # Centralized Pydantic BaseSettings
|     |- main.py                    # FastAPI app, strict CORS regex & router mounting
|     |- routes/                    # 3 thin HTTP routers (security, content, rag)
|     |- models/                    # 6 Pydantic v2 schema modules
|     |- prompts/                   # 4 LLM prompt templates (article, product, video, rag)
|     |- gateway/                   # 8 isolated adapters for external/local resources
|     |- services/                  # 7 business logic subpackages (dispatch, extractors, security, rag...)
|- extension/                       # Chrome Extension Manifest V3
|  |- manifest.json
|  |- background.js                 # Service Worker Proxy, route whitelist & SSE port
|  |- options.html / options.js / options.css
|  |- style.css
|  |- src/
|     |- config.js / utils.js
|     |- services/                  # backend, page, shop, storage, rag services
|     |- views/                     # popup_view, result_view
|     |- controllers/               # analysis_controller, interaction_controller
|- benchmarks/
|  |- run_test_and_benchmark.py     # Automated test suite (52 TCs) & performance benchmark
|  |- TEST_AND_BENCHMARK.md         # Generated test & benchmark report
|  |- research/
|     |- run_research_benchmark.py  # Reproducible scientific benchmark runner
|     |- RESEARCH_REPORT.md         # Statistical tables (95% Bootstrap CI, McNemar)
|     |- datasets/                  # SHA-256 verified datasets
|- test_pages/                      # 7 local HTML evaluation fixtures (/test-pages)
|- docs/
   |- architecture.md               # Detailed layered architecture (Vietnamese)
   |- flow_explanation.md           # Detailed end-to-end execution flows (Vietnamese)
```

## 🛠️ Troubleshooting

- **Extension cannot reach backend:** Ensure `uvicorn app.main:app --host 127.0.0.1 --port 8000` is running from inside `backend/` and `GET http://127.0.0.1:8000/api/health` returns `200 OK`.
- **Safe Browsing returns `API_KEY_MISSING`:** Add a valid `SAFETY_API_KEY=...` in `.env` at the project root and restart `uvicorn`.
- **AI summary unavailable:** Open Extension **Options**, select an LLM provider, and save a valid BYOK API key (or configure local **Ollama** at `http://127.0.0.1:11434/v1`). Anti-phishing and rule-based clickbait checks still work offline without an API key.
- **First RAG query takes ~20 s:** Expected one-time cold start while loading `all-MiniLM-L6-v2` on CPU (~`22.27 s`); subsequent queries run in ~`81 ms`.
- **Hover popup does not appear:** Check the trigger key saved in Extension **Options** (default `Alt + Hover`) and click **Reload** on the extension at `chrome://extensions/` after modifying JS files.

## 📚 Documentation

- [docs/architecture.md](docs/architecture.md) — Detailed layered architecture & system diagrams (Vietnamese)
- [docs/flow_explanation.md](docs/flow_explanation.md) — End-to-end execution flows, timeouts & error codes (Vietnamese)
- [benchmarks/TEST_AND_BENCHMARK.md](benchmarks/TEST_AND_BENCHMARK.md) — Automated test & CPU benchmark report (`52/52 PASS`)
- [benchmarks/research/RESEARCH_REPORT.md](benchmarks/research/RESEARCH_REPORT.md) — Statistical experimental evaluation report

## 🤝 Contributing

Contributions via Pull Requests and Issues are welcome:
- Review [docs/architecture.md](docs/architecture.md) and [docs/flow_explanation.md](docs/flow_explanation.md) before modifying backend/frontend modules to preserve layer and `gateway/` boundaries.
- Run `.\backend\venv\Scripts\python.exe benchmarks/run_test_and_benchmark.py` and confirm `52/52 PASS` with `0` rule violations.
- Never commit `.env` or real API keys.

## 📝 License

Licensed under the **MIT License**.

See [LICENSE](LICENSE) for full details.

## 📧 Contact

For questions, bug reports, or suggestions, please open an Issue at:
- https://github.com/Hieu-Techie/HoverAI/issues

## 🌟 Acknowledgments

- FastAPI Documentation: https://fastapi.tiangolo.com/
- ChromaDB Documentation: https://docs.trychroma.com/
- Sentence-Transformers Documentation: https://www.sbert.net/
- Trafilatura Documentation: https://trafilatura.readthedocs.io/
- Chrome Extensions Manifest V3 Documentation: https://developer.chrome.com/docs/extensions/mv3/
