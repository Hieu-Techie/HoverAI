# HoverAI — Hệ thống Phân tích Liên kết Web & Trợ lý AI Ngữ cảnh Thời gian thực

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688?logo=fastapi&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.4+-FF6B6B?logo=database&logoColor=white)
![Chrome Extension](https://img.shields.io/badge/Chrome%20Extension-Manifest%20V3-4285F4?logo=google-chrome&logoColor=white)
![LLM](https://img.shields.io/badge/LLM-Multi--Provider%20BYOK%20%7C%20Ollama-FF6F00?logo=google&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-52%2F52%20PASS-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green?logo=opensourceinitiative&logoColor=white)

🌐 [Tiếng Anh](README.md) | **Tiếng Việt**

Tiện ích mở rộng Chrome (Manifest V3) kết hợp máy chủ FastAPI chạy cục bộ giúp kiểm tra an ninh liên kết, phát hiện giật tít, trích xuất nội dung đa tầng, tóm tắt AI và hỏi đáp Local RAG ngay khi giữ `Alt + Hover`.

## 📋 Mục lục

- [✨ Tính năng](#-tính-năng)
- [💻 Yêu cầu hệ thống](#-yêu-cầu-hệ-thống)
- [🚀 Cài đặt](#-cài-đặt)
- [📖 Cách sử dụng](#-cách-sử-dụng)
- [🧠 Kiến trúc và mô hình AI](#-kiến-trúc-và-mô-hình-ai)
- [🔌 Danh sách API](#-danh-sách-api)
- [🧪 Kiểm thử chất lượng](#-kiểm-thử-chất-lượng)
- [📊 Kết quả hiện tại](#-kết-quả-hiện-tại)
- [📁 Cấu trúc thư mục](#-cấu-trúc-thư-mục)
- [🛠️ Xử lý sự cố](#️-xử-lý-sự-cố)
- [📚 Tài liệu chi tiết](#-tài-liệu-chi-tiết)
- [🤝 Đóng góp](#-đóng-góp)
- [📝 Giấy phép](#-giấy-phép)
- [📧 Liên hệ](#-liên-hệ)
- [🌟 Nguồn tham khảo](#-nguồn-tham-khảo)

## ✨ Tính năng

- 🖱️ **Kích hoạt tức thì:** Giữ `Alt + Hover` (tùy biến 7 chế độ phím, chống dội `300 ms`, tự động lật/ghim vị trí popup) hoặc bấm biểu tượng Extension để phân tích ngay tab đang mở.
- 🛡️ **Kiểm tra an ninh & Chống giả mạo tên miền:** Kiểm tra **Google Safe Browsing API v4** theo cơ chế fail-closed (kèm `TTLCache` 1 giờ) và phát hiện ngụy trang tên miền chuẩn hóa **eTLD+1** (hỗ trợ 5 hậu tố kép như `.co.uk`, `.com.au` và 9 cặp bí danh như `youtu.be` ↔ `youtube.com`).
- 🌐 **Ưu tiên tải HTML qua trình duyệt:** Tải HTML ngay trong Chrome Service Worker bằng cookie/IP phiên người dùng (timeout `8 s`, giới hạn `2 MB`) trước khi chuyển về backend; tự động làm giàu dữ liệu sản phẩm Shopee SPA qua API nội bộ.
- 📰 **Trích xuất bài báo & Kiểm chứng giật tít:** Chuỗi trích xuất 4 tầng (`Trafilatura` → `Newspaper3k` → `Jina Reader` → `Visible DOM Fallback`) kết hợp bộ kiểm chứng giật tít/cắt họ tên tiếng Việt (42 họ, 17 vai trò) và phát hiện tin đồn tự bác bỏ.
- 🛍️ **Phân tích sản phẩm & Video:** Bóc tách thông tin sản phẩm thương mại điện tử qua 5 lớp (`JSON-LD` → `OpenGraph` → `Microdata` → `H1/Title/Slug` → `Jina Markdown`) và tóm tắt video từ phụ đề YouTube (`vi`/`en`) hoặc metadata `oEmbed` / OpenGraph.
- 🧠 **Local RAG & Hỏi đáp theo luồng SSE:** Phân mảnh văn bản (`512` từ, chồng lấp `51` từ, ID SHA-256), nhúng cục bộ trên CPU bằng `all-MiniLM-L6-v2` (384 chiều), lưu trữ trên **ChromaDB**, truy xuất top-3 đoạn lọc theo URL (`where={"url": u}`) và phát câu trả lời SSE theo thời gian thực qua port `hoverai-rag-chat`.
- 🤖 **Đa nhà cung cấp BYOK & Ollama:** Hỗ trợ 8 chế độ LLM (`gemini`, `openai`, `anthropic`, `openrouter`, `groq`, `deepseek`, `ollama` offline, `custom`), cô lập hoàn toàn khóa API tại Service Worker khỏi mã kịch bản trên trang web.
- 💾 **Quản lý tri thức cục bộ:** Lưu tối đa `100` phiên phân tích trong `chrome.storage.local` kèm tìm kiếm, lọc theo loại/ngày, xuất JSON và tùy chỉnh phím tắt.

## 💻 Yêu cầu hệ thống

- Python `3.11+` (`pip`)
- Google Chrome / Chromium (hỗ trợ Manifest V3)
- RAM tối thiểu `4 GB` (khuyến nghị để chạy mô hình `all-MiniLM-L6-v2` cục bộ)
- PowerShell / Bash
- Khóa API (tùy chọn / người dùng tự quản lý):
  - **Google Safe Browsing API Key** (`SAFETY_API_KEY` trong `.env`) để kiểm tra URL độc hại trực tiếp (mặc định fail-closed nếu thiếu khóa)
  - **Khóa LLM cá nhân (BYOK)** cấu hình trong trang Options của Extension (hoặc dùng **Ollama** cục bộ không cần khóa đám mây)

## 🚀 Cài đặt

1. Clone repository

```powershell
git clone https://github.com/Hieu-Techie/HoverAI.git
cd HoverAI
```

2. Tạo môi trường ảo cho backend

```powershell
python -m venv backend/venv
```

3. Kích hoạt môi trường ảo

```powershell
# Windows (PowerShell)
.\backend\venv\Scripts\Activate.ps1

# Linux/Mac
source backend/venv/bin/activate
```

4. Cài đặt thư viện và cấu hình biến môi trường

```powershell
pip install -r backend/requirements.txt
```

Tạo tệp `.env` ở thư mục gốc từ `.env.example` và điền khóa nếu có:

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

5. Cài đặt Chrome Extension (Manifest V3)

- Mở Chrome và truy cập `chrome://extensions/`.
- Bật **Developer mode** (góc trên bên phải).
- Chọn **Load unpacked** và trỏ tới thư mục `HoverAI/extension/`.

## 📖 Cách sử dụng

1. Khởi động máy chủ FastAPI cục bộ từ bên trong thư mục `backend/`:

```powershell
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

2. Kiểm tra máy chủ đã sẵn sàng tại:

- Health check: `http://127.0.0.1:8000/api/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

3. Mở trang **Options** (`options.html` bằng cách chuột phải biểu tượng HoverAI → **Options**) để chọn nhà cung cấp LLM (`gemini`, `openai`, `anthropic`, `openrouter`, `groq`, `deepseek`, `ollama` hoặc `custom`), nhập khóa API và tùy chỉnh tổ hợp phím kích hoạt.
4. Giữ `Alt + Hover` trên bất kỳ liên kết nào trong `300 ms` (hoặc bấm biểu tượng Extension để phân tích trang hiện tại), xem cảnh báo bảo mật / giật tít / tóm tắt và đặt câu hỏi tiếp theo ngay trong hộp chat RAG.
5. Truy cập trang **Options** để tra cứu lịch sử (`100` phiên gần nhất), lọc theo bài báo / sản phẩm / video hoặc xuất dữ liệu JSON.

## 🧠 Kiến trúc và mô hình AI

### Kiến trúc Client–Server & Cô lập khóa API

- **Chrome Extension (4 lớp Content Scripts + Service Worker Proxy):** Toàn bộ Content Script trên tab web (`config` → `utils` → `services` → `views` → `controllers`) không bao giờ đọc được khóa API thô và không gọi trực tiếp tới localhost. `background.js` kiểm soát danh sách trắng `ALLOWED_API_PATHS` (7 tuyến POST) và kênh kết nối dài hạn `hoverai-rag-chat` (SSE), tự động đính kèm khóa BYOK từ `chrome.storage.local` trước khi gửi về `http://127.0.0.1:8000`.
- **FastAPI Backend (4 tầng & 8 Gateways):** Tách biệt `routes/` (3 router HTTP mỏng), `models/` (6 module Pydantic v2), `services/` (7 gói nghiệp vụ), `prompts/` (4 module mẫu prompt) và `gateway/` (cô lập 100% SDK/tài nguyên ngoài qua 8 adapter: `chroma`, `embedder`, `llm`, `page`, `reader`, `safebrowsing`, `transcript`, `video`).

### Mô hình nhúng & Kho vector cục bộ

- **Phân mảnh & Nhúng vector:** Văn bản trích xuất được chia theo cửa sổ trượt (`512` từ, chồng lấp `51` từ, ID SHA-256) và nhúng hoàn toàn trên CPU bằng `sentence-transformers/all-MiniLM-L6-v2` (vector `384` chiều).
- **Lưu trữ bền vững ChromaDB HNSW:** Dữ liệu vector lưu tại `backend/chromadb_data` (`RAG_PERSIST_DIR=./chromadb_data`), truy xuất top-3 đoạn liên quan nhất được khóa chặt theo URL mục tiêu (`where={"url": u}`) để ngăn nhiễu chéo giữa các trang.

## 🔌 Danh sách API

Toàn bộ `11` endpoints HTTP và SSE tại `http://127.0.0.1:8000`:

| Router | Method & Endpoint | Mô tả |
|---|---|---|
| Core | `GET /` | Kiểm tra trạng thái dịch vụ và thông tin API |
| Core | `GET /api/health` | Kiểm tra sức khỏe hệ thống (`status="healthy"`, `version="1.0.0"`) |
| Security | `POST /api/check-url-safety` | Kiểm tra mã độc qua Safe Browsing v4 (`TTLCache` 1 giờ, fail-closed) |
| Security | `POST /api/check-phishing` | So khớp tên miền hiển thị với liên kết đích qua eTLD+1 & 9 bí danh |
| Content | `POST /api/extract-content` | Tự tải URL từ server, phân loại nội dung, trích xuất đa tầng & tóm tắt |
| Content | `POST /api/extract-content-from-html` | Phân tích HTML tải sẵn từ cookie phiên trình duyệt (luồng ưu tiên) |
| Content | `POST /api/extract-product` | Trích xuất sản phẩm 5 lớp & làm giàu dữ liệu từ HTML / Shopee API |
| Content | `POST /api/summarize-from-metadata` | Tóm tắt dự đoán video & cảnh báo giật tít từ tiêu đề/mô tả |
| RAG | `POST /api/rag/add-documents` | Phân mảnh, tạo vector `all-MiniLM-L6-v2` và upsert vào ChromaDB |
| RAG | `POST /api/rag/query` | Truy vấn ngữ nghĩa top-k lọc theo URL hoặc toàn cục |
| RAG | `POST /api/rag/ask` | Trả lời RAG theo luồng SSE (`ready` → `token` → `done` / `error`) |

## 🧪 Kiểm thử chất lượng

Chạy toàn bộ bộ kiểm thử tự động 7 Suites (`52` Test Cases) và 10 Benchmarks hiệu năng trên mô hình CPU thật:

```powershell
.\backend\venv\Scripts\python.exe benchmarks/run_test_and_benchmark.py
```

Kết quả được ghi vào:
- [benchmarks/TEST_AND_BENCHMARK.md](benchmarks/TEST_AND_BENCHMARK.md)

Chạy bộ thực nghiệm đánh giá (`E1–E4` offline, thêm `--llm` để chạy `E5–E6` với Gemini API):

```powershell
.\backend\venv\Scripts\python.exe benchmarks/research/run_research_benchmark.py --llm --offline-models
```

Kết quả thống kê được ghi vào:
- [benchmarks/research/RESEARCH_REPORT.md](benchmarks/research/RESEARCH_REPORT.md)

## 📊 Kết quả hiện tại

- **Kiểm toán & Kiểm thử hệ thống (`benchmarks/run_test_and_benchmark.py`):** `52/52 PASS (0 FAIL)` (kiểm tra kiến trúc & phân tầng, `76/76` biến `.env.example` đồng bộ với `config.py`, `0` vi phạm).
- **Chống giả mạo tên miền (in-scope `n = 83`):** `F1 = 0.81`, `FPR = 0.24` (giảm `57.9%` báo động giả so với exact-host, McNemar `p = 0.0192`).
- **Phát hiện giật tít & đánh tráo khái niệm (`n = 36`):** `F1 = 1.00`, `Recall = 1.00`, `FPR = 0.00` (`p < 0.0001`).
- **Trích xuất bài báo (`72` trang HTML):** `Token-F1 = 0.967`, `Contamination = 0.000` (trung vị `17.72 ms/trang`).
- **Local RAG & Hỏi đáp:** URL-scoped `MRR@10 = 1.000`, `100%` (`30/30`) khớp HNSW trong `1.86 ms`; tóm tắt Gemini đạt `ROUGE-L = 0.585` (`Faithfulness = 5.00/5.00`); độ chính xác RAG QA đạt `91.7%` (so với `8.3%` closed-book, `p < 0.0001`).
- **Độ trễ vận hành ấm trên CPU (`all-MiniLM-L6-v2`):** Truy vấn HTTP E2E `POST /api/rag/query` đạt trung vị `81.38 ms` (`P95 = 90.34 ms`); tìm kiếm Chroma lọc URL đạt `8.69 ms` (nhanh hơn `3.18x` so với không lọc).

## 📁 Cấu trúc thư mục

```text
HoverAI/
|- .env.example                     # Mẫu cấu hình biến môi trường (76 trường Pydantic Settings)
|- .gitignore                       # Loại trừ .env, venv/, __pycache__, chromadb_data/, logs
|- LICENSE                          # Giấy phép MIT (Copyright © 2026 Hieu-Techie)
|- README.md                        # Tài liệu tiếng Anh
|- README.vi.md                     # Tài liệu tiếng Việt (tệp này)
|- backend/
|  |- requirements.txt
|  |- app/
|     |- config.py                  # Cấu hình tập trung Pydantic BaseSettings
|     |- main.py                    # Khởi tạo FastAPI, CORS regex & gắn router
|     |- routes/                    # 3 router HTTP mỏng (security, content, rag)
|     |- models/                    # 6 module Pydantic v2 schema
|     |- prompts/                   # 4 bộ mẫu prompt LLM (article, product, video, rag)
|     |- gateway/                   # 8 adapter cô lập SDK/tài nguyên ngoài
|     |- services/                  # 7 gói logic nghiệp vụ (dispatch, extractors, security, rag...)
|- extension/                       # Chrome Extension Manifest V3
|  |- manifest.json
|  |- background.js                 # Service Worker Proxy, whitelist & kênh SSE
|  |- options.html / options.js / options.css
|  |- style.css
|  |- src/
|     |- config.js / utils.js
|     |- services/                  # backend, page, shop, storage, rag services
|     |- views/                     # popup_view, result_view
|     |- controllers/               # analysis_controller, interaction_controller
|- benchmarks/
|  |- run_test_and_benchmark.py     # Bộ kiểm thử tự động (52 TCs) & benchmark hiệu năng
|  |- TEST_AND_BENCHMARK.md         # Báo cáo kết quả kiểm thử & benchmark chi tiết
|  |- research/
|     |- run_research_benchmark.py  # Bộ thực nghiệm đánh giá khoa học
|     |- RESEARCH_REPORT.md         # Báo cáo thống kê (95% Bootstrap CI, McNemar)
|     |- datasets/                  # Tập dữ liệu kiểm chuẩn có mã băm SHA-256
|- test_pages/                      # 7 trang HTML kiểm thử cục bộ (/test-pages)
|- docs/
   |- architecture.md               # Tài liệu kiến trúc hệ thống chi tiết
   |- flow_explanation.md           # Giải thích chi tiết các luồng xử lý đầu-cuối
```

## 🛠️ Xử lý sự cố

- **Extension báo không kết nối được backend:** Đảm bảo đã chạy `uvicorn app.main:app --host 127.0.0.1 --port 8000` từ bên trong `backend/` và `GET http://127.0.0.1:8000/api/health` trả về `200 OK`.
- **Safe Browsing trả về `API_KEY_MISSING`:** Điền `SAFETY_API_KEY=...` hợp lệ vào `.env` ở thư mục gốc và khởi động lại `uvicorn`.
- **Không có tóm tắt AI:** Mở **Options** của Extension, chọn nhà cung cấp và lưu khóa API hợp lệ (hoặc cấu hình **Ollama** chạy cục bộ tại `http://127.0.0.1:11434/v1`). Tính năng chống giả mạo tên miền và nhận diện giật tít theo luật vẫn hoạt động bình thường khi chưa có khóa LLM.
- **Truy vấn RAG lần đầu mất ~20 giây:** Đây là độ trễ khởi tạo lạnh một lần để nạp mô hình `all-MiniLM-L6-v2` trên CPU (~`22.27 s`); các truy vấn tiếp theo chỉ mất khoảng `81 ms`.
- **Không hiện popup khi hover:** Kiểm tra lại tổ hợp phím đã lưu trong **Options** (mặc định `Alt + Hover`) và nhấn **Reload** Extension tại `chrome://extensions/` sau khi chỉnh sửa mã nguồn JS.

## 📚 Tài liệu chi tiết

- [docs/architecture.md](docs/architecture.md) — Kiến trúc phân tầng chi tiết & sơ đồ hệ thống
- [docs/flow_explanation.md](docs/flow_explanation.md) — Luồng thực thi đầu-cuối, timeout & mã lỗi
- [benchmarks/TEST_AND_BENCHMARK.md](benchmarks/TEST_AND_BENCHMARK.md) — Báo cáo kiểm thử tự động & hiệu năng CPU
- [benchmarks/research/RESEARCH_REPORT.md](benchmarks/research/RESEARCH_REPORT.md) — Đánh giá thực nghiệm định lượng

## 🤝 Đóng góp

Đóng góp qua Pull Request và Issue luôn được hoan nghênh:
- Đọc trước [docs/architecture.md](docs/architecture.md) và [docs/flow_explanation.md](docs/flow_explanation.md) để tuân thủ ranh giới kiến trúc 4 tầng và `gateway/`.
- Chạy `.\backend\venv\Scripts\python.exe benchmarks/run_test_and_benchmark.py` và đảm bảo `52/52 PASS` với `0` vi phạm quy tắc.
- Không bao giờ đưa tệp `.env` hoặc khóa API thật vào commit.

## 📝 Giấy phép

Dự án sử dụng giấy phép MIT.

Xem chi tiết tại tệp [LICENSE](LICENSE).

## 📧 Liên hệ

Nếu bạn có câu hỏi hoặc góp ý, vui lòng mở Issue tại:
- https://github.com/Hieu-Techie/HoverAI/issues

## 🌟 Nguồn tham khảo

- Tài liệu FastAPI: https://fastapi.tiangolo.com/
- Tài liệu ChromaDB: https://docs.trychroma.com/
- Tài liệu Sentence-Transformers: https://www.sbert.net/
- Tài liệu Trafilatura: https://trafilatura.readthedocs.io/
- Tài liệu Chrome Extensions Manifest V3: https://developer.chrome.com/docs/extensions/mv3/
