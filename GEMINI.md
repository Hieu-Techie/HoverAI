# HoverAI — Coding Rules & Conventions

Đây là các quy tắc **bắt buộc** áp dụng cho toàn bộ dự án HoverAI.
Agent và lập trình viên đều phải tuân thủ khi viết hoặc sửa code.

---

## BACKEND PYTHON

### R-BE-01 · Không hardcode hằng số trong file logic

**❌ SAI:**
```python
text = text[:30_000]
timeout = aiohttp.ClientTimeout(total=10)
model = "gemini-3.5-flash-lite"
```

**✅ ĐÚNG:**
```python
text = text[:settings.extraction.summary_max_chars]
timeout = aiohttp.ClientTimeout(total=settings.extraction.fetch_timeout_seconds)
model = settings.gemini.model  # hoặc GEMINI_MODEL từ gateway
```

**Quy tắc:** Mọi giá trị số, timeout, limit, model name phải đọc từ `app.config.settings.*`.
Chỉ file `app/config.py` được phép khai báo `default=<số>`.

---

### R-BE-02 · Mọi lời gọi API ngoài phải qua API Gateway

Thư mục `app/gateway/` là điểm duy nhất được phép gọi ra ngoài hệ thống:

| Gateway | Dùng cho |
|---------|----------|
| `gemini_gateway.py` | Mọi lời gọi Gemini (text + audio) |
| `safebrowsing_gateway.py` | Google Safe Browsing API |
| `reader_gateway.py` | Jina Reader |
| `transcript_gateway.py` | YouTube Transcript API |

**❌ SAI — khởi tạo client trực tiếp trong service:**
```python
# audio_analyzer.py, url_safety.py, ...
client = genai.Client(api_key=api_key)
```

**✅ ĐÚNG — gọi qua gateway:**
```python
from app.gateway.gemini_gateway import upload_audio_and_generate_sync
raw = upload_audio_and_generate_sync(audio_path, prompt, api_key)
```

**Lý do:** Khi cần nâng cấp API (đổi version, thêm retry, đổi timeout), chỉ sửa gateway — không phải tìm khắp codebase.

---

### R-BE-03 · Prompt template phải nằm trong `app/prompts/`

**❌ SAI — f-string dài nằm trong service:**
```python
# article_summarizer.py
def build_prompt(title, text):
    return f"""Bạn là trợ lý... {title}... {text}..."""
```

**✅ ĐÚNG — import từ prompts module:**
```python
# article_summarizer.py
from app.prompts.article_prompts import build_article_summary_prompt
prompt = build_article_summary_prompt(title, text)
```

**Quy tắc:** File trong `app/prompts/` được phép chứa chuỗi dài. File service thì không.

---

### R-BE-04 · Parse response Gemini phải dùng `gemini_parser.py`

**❌ SAI — logic splitlines() lặp lại trong từng summarizer:**
```python
lines = raw.splitlines()
for line in lines:
    if line.upper().startswith("TIEU DE:"):
        title = line.split(":", 1)[-1]
```

**✅ ĐÚNG — dùng parser tập trung:**
```python
from app.services.parsers.gemini_parser import parse_title_and_bullets
result = parse_title_and_bullets(raw, title_marker="TIÊU ĐỀ:")
```

---

### R-BE-05 · Routes không được chứa business logic

Route chỉ được làm: validate input → gọi service → map error → trả response.

**❌ SAI:**
```python
@router.post("/api/extract-content")
async def extract(req):
    html = await aiohttp.get(req.url)           # business logic
    text = trafilatura.extract(html)             # business logic
    return {"text": text}
```

**✅ ĐÚNG:**
```python
@router.post("/api/extract-content")
async def extract(req: ContentExtractionRequest):
    try:
        return await dispatch_url_content(str(req.url), req.gemini_api_key)
    except ContentExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
```

---

### R-BE-06 · BYOK pattern — API key không được bắt buộc ở tầng service

Mọi function nhận `api_key` đều phải có fallback:

```python
key = api_key or settings.gemini.api_key
if not key:
    return None  # hoặc raise HTTPException 400
```

Không bao giờ raise lỗi khi key là `None` ở tầng service — để route xử lý.

---

### R-BE-07 · Thêm biến môi trường mới phải cập nhật cả `.env.example`

Khi thêm field mới vào `config.py`:
1. Thêm `Field(default=..., description=...)` vào đúng config class
2. Thêm biến tương ứng vào `.env.example` (với giá trị mẫu, không phải key thật)
3. **Không** thêm vào `.env` trực tiếp trừ khi cần giá trị khác default

**Tên biến phải khớp prefix của pydantic-settings:**
- `GeminiConfig` (prefix `GEMINI_`) → `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`
- `ExtractionConfig` (prefix `EXTRACTION_`) → `EXTRACTION_MAX_HTML_BYTES`
- `DeepScanConfig` (prefix `DEEPSCAN_`) → `DEEPSCAN_MAX_AUDIO_SECONDS`
- `SafetyConfig` (prefix `SAFETY_`) → `SAFETY_API_KEY`, `SAFETY_CHECK_TIMEOUT_SECONDS`

**❌ SAI:** `SAFE_BROWSING_API_KEY`, `SAFETY_CHECK_TIMEOUT`, `DEEPSCAN_TIMEOUT`
**✅ ĐÚNG:** `SAFETY_API_KEY`, `SAFETY_CHECK_TIMEOUT_SECONDS`, `DEEPSCAN_TOTAL_TIMEOUT_SECONDS`

---

### R-BE-08 · `List[str]` trong `.env` phải dùng JSON format

pydantic-settings parse `List[str]` qua JSON:

```bash
# ✅ ĐÚNG
GEMINI_FALLBACK_MODELS=["gemini-3.5-flash-lite","gemini-3.5-flash"]

# ❌ SAI
GEMINI_FALLBACK_MODELS=gemini-3.5-flash-lite,gemini-3.5-flash
```

---

### R-BE-09 · Không import trực tiếp từ compatibility facades

`gemini_client.py` và `jina_reader.py` là compatibility facades — chỉ tồn tại để backward-compat.
Code mới phải import trực tiếp từ gateway:

**❌ SAI (code mới):**
```python
from app.services.core.gemini_client import call_gemini_async
from app.services.extractors.jina_reader import fetch_jina_markdown
```

**✅ ĐÚNG (code mới):**
```python
from app.gateway.gemini_gateway import call_gemini_async
from app.gateway.reader_gateway import fetch_jina_markdown
```

---

## FRONTEND JAVASCRIPT

### R-FE-01 · Hằng số phải nằm trong `config.js`

**❌ SAI — số magic nằm trong controller/service:**
```javascript
// analysis_controller.js
setTimeout(() => ..., 300);
const timeout = 35000;
```

**✅ ĐÚNG — đọc từ constant trong config.js:**
```javascript
// config.js
const HOVER_DEBOUNCE_DELAY = 300;
const CONTENT_API_TIMEOUT_MS = 35000;

// analysis_controller.js
setTimeout(() => ..., HOVER_DEBOUNCE_DELAY);
```

---

### R-FE-02 · URL backend không được nằm trong `src/`

`http://127.0.0.1:8000` chỉ được phép khai báo ở `background.js` dòng 1 (`BACKEND_API_BASE`).
Mọi request từ `src/*.js` phải đi qua Service Worker bằng `chrome.runtime.sendMessage`.

**❌ SAI:**
```javascript
// services/backend_service.js
const response = await fetch('http://127.0.0.1:8000/api/check-url-safety', ...);
```

**✅ ĐÚNG:**
```javascript
// services/backend_service.js
chrome.runtime.sendMessage({ type: 'hoverai-api-request', path: '/api/check-url-safety', body });
```

---

### R-FE-03 · Load order trong `manifest.json` phải đúng thứ tự dependency

```
config.js → utils.js → services/* → views/* → controllers/*
```

Controller phụ thuộc view và service → phải load sau cùng.

---

### R-FE-04 · State variable phải khai báo trong `config.js`

Không được tạo global variable mới trong controller hoặc view:

**❌ SAI:**
```javascript
// analysis_controller.js
let newFeatureState = null;  // global mới nằm ngoài config.js
```

**✅ ĐÚNG:**
```javascript
// config.js — thêm vào đây
let newFeatureState = null;
```

---

### R-FE-05 · Phân tầng trách nhiệm Frontend

| Tầng | File | Được làm | Không được làm |
|------|------|----------|----------------|
| **Base** | `config.js`, `utils.js` | Khai báo constants, pure functions | DOM manipulation, API calls |
| **Service** | `services/*.js` | Giao tiếp với SW/backend, parse data | Render UI, touch DOM |
| **View** | `views/*.js` | Render, update DOM, bind DOM refs | Business logic, API calls |
| **Controller** | `controllers/*.js` | Orchestrate: nhận event → gọi service → gọi view | Render trực tiếp, raw fetch |

---

## CHUNG

### R-GEN-01 · Mọi constant phải có comment giải thích đơn vị

```python
# ✅
summary_max_chars: int = Field(default=30_000, description="Số ký tự tối đa gửi cho Gemini")
analysis_timeout_seconds: int = Field(default=120, description="Timeout phân tích audio (giây)")
```

```javascript
// ✅
const CONTENT_API_TIMEOUT_MS = 35000;  // FR3.1: timeout lấy nội dung trang đích (ms)
const DEEPSCAN_TIMEOUT_MS = 200000;    // FR3.5: Deep Scan tối đa 3 phút 20s (ms)
```

---

### R-GEN-02 · Không commit API key thật lên git

- `.env` phải có trong `.gitignore`
- `.env.example` dùng placeholder: `your_gemini_api_key_here`
- Kiểm tra trước mỗi commit: `git diff --staged | Select-String "api_key|secret|password"`

---

### R-GEN-03 · Khi thêm module mới, đọc architecture.md trước

File `docs/architecture.md` mô tả đúng vị trí của từng loại code:

| Loại code | Thư mục |
|-----------|---------|
| Logic extraction | `app/services/extractors/` |
| Logic summarization | `app/services/summarizers/` |
| Prompt template | `app/prompts/` |
| Parse Gemini response | `app/services/parsers/` |
| External API call | `app/gateway/` |
| Config & constants | `app/config.py` |
| Pydantic models | `app/models/` |
| HTTP endpoints | `app/routes/` |

Không tạo file ngoài cấu trúc đã định nghĩa mà không cập nhật `docs/architecture.md`.

---

### R-GEN-04 · Error code phải nhất quán

Backend trả error code theo pattern `SNAKE_CASE_CAPS`:
```
AUDIO_INFO_FAILED, AUDIO_DOWNLOAD_FAILED, AUDIO_FILE_TOO_LARGE
CONTENT_NOT_FOUND, SOURCE_BOT_CHALLENGE, TRANSCRIPT_DISABLED
API_KEY_MISSING, GEMINI_QUOTA_EXCEEDED
```

Frontend map error code trong dict — không dùng if-else chain:
```javascript
// ✅
const friendly = {
    AUDIO_DOWNLOAD_FAILED: 'Không thể tải audio...',
    GEMINI_QUOTA_EXCEEDED: 'Đã vượt giới hạn Gemini API...',
};
contentStatus.textContent = friendly[errorCode] || rawMessage;
```

---

### R-GEN-05 · Thêm gateway mới cho mỗi external service mới (Module 4+)

Khi Module 4 (RAG) cần gọi service ngoài (VD: embedding model, vector DB):
1. Tạo file mới trong `app/gateway/` (VD: `chroma_gateway.py`, `embedder_gateway.py`)
2. Service layer chỉ import từ gateway, không gọi trực tiếp
3. Đăng ký cấu hình gateway trong `app/config.py` với prefix phù hợp

---

*File này được Antigravity tự động load khi làm việc trong project HoverAI.*
*Cập nhật lần cuối: 2026-10-22*
