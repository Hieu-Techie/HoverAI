# HoverAI — Giải thích Chi tiết Luồng Hoạt động, Đầu vào & Đầu ra

> **Cập nhật:** 2026-11-18  
> **Phạm vi tài liệu:** Mô tả đầy đủ 5 Module trong phạm vi báo cáo (UI & Sự kiện, Bảo mật Liên kết, Trích xuất, Kiểm chứng Giật tít & Tóm tắt Bài viết/Sản phẩm/Video có phụ đề, Hỏi đáp RAG Streaming đa mô hình, Lưu trữ Lịch sử & Dashboard Multi-Model BYOK). Chức năng **Deep Scan Audio** cho video không phụ đề tạm tách ra ngoài phạm vi bản báo cáo để phát triển ở giai đoạn sau.

---

## Mục lục

1. [Khởi động & Khởi tạo Hệ thống](#1-khởi-động--khởi-tạo-hệ-thống)
2. [Luồng Chính: Giữ Phím Kích hoạt + Hover Phân tích Liên kết](#2-luồng-chính-giữ-phím-kích-hoạt--hover-phân-tích-liên-kết)
3. [Luồng Bảo mật Liên kết (Module 2)](#3-luồng-bảo-mật-liên-kết-module-2)
4. [Luồng Phân loại, Trích xuất & Tóm tắt Nội dung (Module 3)](#4-luồng-phân-loại-trích-xuất--tóm-tắt-nội-dung-module-3)
5. [Luồng Phân tích Trang Hiện tại (Click Icon Extension)](#5-luồng-phân-tích-trang-hiện-tại-click-icon-extension)
6. [Luồng Hỏi đáp Ngữ cảnh RAG & Streaming (Module 4)](#6-luồng-hỏi-đáp-ngữ-cảnh-rag--streaming-module-4)
7. [Luồng Lưu trữ Lịch sử & Dashboard Quản lý Tri thức (Module 5)](#7-luồng-lưu-trữ-lịch-sử--dashboard-quản-lý-tri-thức-module-5)
8. [Tổng hợp Cơ chế Giao tiếp, Timeout & Ma trận Đầu vào / Đầu ra / Mã lỗi](#8-tổng-hợp-cơ-chế-giao-tiếp-timeout--ma-trận-đầu-vào--đầu-ra--mã-lỗi)

---

## 1. Khởi động & Khởi tạo Hệ thống

### 1.1 Khởi động Backend (FastAPI tại `127.0.0.1:8000`)

| Giai đoạn | Diễn biến xử lý |
|---|---|
| **1. Nạp biến môi trường** | Gọi `load_dotenv()` ngay ở điểm khởi chạy trước khi import các module nghiệp vụ để nạp cấu hình từ môi trường vào hệ thống. |
| **2. Nạp cấu hình tập trung** | Trình Quản lý Cấu hình (`Pydantic Settings`) khởi tạo singleton `settings` chứa các nhóm: `gemini`, `extraction`, `safety`, `rag`, `host`/`port`/`debug`. |
| **3. Đăng ký Middleware & Routers** | Khởi tạo ứng dụng FastAPI, bật CORS cho Chrome Extension (`chrome-extension://...`) và loopback (`localhost` / `127.0.0.1`), gắn middleware ghi log thời gian xử lý request, gắn handler chuẩn hóa lỗi `422`/`500`, mount `/test-pages` (nếu có) và đăng ký các router (`Security`, `Content`, `RAG`). |
| **4. Khởi tạo lười (Lazy Initialization)** | Mô hình Embedding (`all-MiniLM-L6-v2`) và kết nối ChromaDB **không nạp lúc khởi động server** để tiết kiệm RAM/thời gian bật server; chúng chỉ được nạp một lần (có khóa luồng thread-safe) khi có request RAG đầu tiên. |

- **Đầu vào khởi động:** Các biến cấu hình môi trường (`GEMINI_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_BASE_URL`, `SAFETY_API_KEY`, `RAG_*`, `EXTRACTION_*`, `HOST`, `PORT`).
- **Đầu ra khởi động:** Server lắng nghe tại `http://127.0.0.1:8000`; endpoint `GET /api/health` trả về trạng thái `healthy`.

### 1.2 Khởi tạo Chrome Extension (Manifest V3)

Khi trình duyệt mở một trang web (`<all_urls>`), Chrome nạp lần lượt các lớp script theo thứ tự phụ thuộc nghiêm ngặt:

```text
1. Lớp Nền tảng (Base):      Cấu hình & Trạng thái toàn cục -> Tiện ích rút gọn URL, định vị & nhận diện site
2. Lớp Dịch vụ (Services):   Bảo mật API -> Lấy trang & Nạp RAG -> TMĐT Shopee -> Trạng thái AI & Lưu trữ -> RAG Chat Stream
3. Lớp Giao diện (Views):    Khung Popup (inject HTML, giữ viewport) -> Bộ hiển thị kết quả
4. Lớp Điều phối (Ctrl):     Bộ điều phối Phân tích -> Bộ điều phối Tương tác (đăng ký Event Listeners)
```

Đồng thời, **Background Service Worker** chạy nền để làm cầu nối bảo mật và mạng (Whitelist API Proxy, **đọc & gắn API Key BYOK cô lập khỏi Content Script**, trả cờ trạng thái `hoverai-get-llm-status`, Fetch HTML với Cookie trình duyệt, Long-lived Port cho RAG SSE, và mở trang Options Dashboard).

---

## 2. Luồng Chính: Giữ Phím Kích hoạt + Hover Phân tích Liên kết

Đây là luồng cốt lõi của HoverAI khi người dùng giữ phím kích hoạt đã cấu hình (mặc định là `Alt / Option`, hoặc có thể đổi sang `Ctrl`, `Shift`, `Cmd / Windows`, `Alt+Shift`, `Ctrl+Shift` hay một phím tự chọn khác trong phần Cài đặt) và rê chuột lên một thẻ liên kết `<a>`.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant ICtrl as Interaction Controller
    participant ACtrl as Analysis Controller
    participant Popup as Popup & Result View
    participant SW as Service Worker Proxy
    participant API as FastAPI Backend

    User->>ICtrl: Giữ phím kích hoạt (mặc định Alt) + Hover vào thẻ <a>
    ICtrl->>ICtrl: Kiểm tra isHoverTriggerActive() & Debounce 300ms
    ICtrl->>ACtrl: Gọi phân tích liên kết mục tiêu
    ACtrl->>ACtrl: Chuẩn hóa URL + Lấy Anchor Text + Tăng analysisSequence
    ACtrl->>Popup: Đặt trạng thái Loading + Định vị Popup thông minh

    par Bước 1: Kiểm tra Bảo mật (song song 2 API)
        ACtrl->>SW: hoverai-api-request (/api/check-url-safety, /api/check-phishing)
        SW->>API: POST song song
        API-->>SW: {safe, threat_type} & {is_phishing, mismatch_warning}
        SW-->>ACtrl: Trả kết quả Bảo mật
    end

    ACtrl->>ACtrl: Đối chiếu analysisId === analysisSequence
    ACtrl->>Popup: Hiển thị trạng thái An toàn / Cảnh báo trên Header

    Note over ACtrl,SW: Bước 2: Trích xuất & Tóm tắt Nội dung (tuần tự sau Bảo mật)
    ACtrl->>SW: Hỏi hoverai-get-llm-status -> Nhận cờ configured (không nhận Key)
    ACtrl->>SW: Yêu cầu fetch-page-html (dùng Cookie trình duyệt)
    alt Fetch trình duyệt thành công (HTML <= 2MB)
        SW-->>ACtrl: {ok: true, html, finalUrl}
        ACtrl->>SW: POST /api/extract-content-from-html (URL rút gọn <= 480 ký tự)
    else Fetch trình duyệt thất bại / bị chặn
        SW-->>ACtrl: {ok: false}
        ACtrl->>SW: POST /api/extract-content (Backend tự tải)
    end
    SW->>SW: Tự gắn API Key, Provider, Model, Base URL từ chrome.storage.local
    SW->>API: Xử lý trích xuất + Kiểm chứng giật tít + Tóm tắt LLM
    API-->>SW: ContentExtractionResponse
    SW-->>ACtrl: Trả kết quả Nội dung

    ACtrl->>Popup: Hiển thị Tóm tắt (cuộn nội bộ, clamp Viewport) + Bật khung Chat RAG
    ACtrl->>ACtrl: Lưu/cập nhật Session vào chrome.storage.local
    ACtrl->>SW: Auto-Index Tiêu đề + Tóm tắt + Nội dung -> /api/rag/add-documents (giữ activeRagIndexPromise)
```

### Chi tiết từng bước trong Luồng Alt + Hover

| Bước | Đầu vào | Xử lý chính | Đầu ra |
|---|---|---|---|
| **1. Bắt sự kiện & Debounce** | Sự kiện `mouseover` trên `<a>` kèm cờ phím (`altKey`/`ctrlKey`/`shiftKey`/`metaKey` hoặc `keydown` phím tự chọn) | Đối chiếu cấu hình `hoverTriggerConfig` (`hoverai_hover_trigger` trong `chrome.storage.local`, tự cập nhật tức thời qua `chrome.storage.onChanged` — hỗ trợ `Alt / Option`, `Ctrl`, `Shift`, `Cmd/Meta`, `Alt+Shift`, `Ctrl+Shift` hoặc phím tự chọn khác, bỏ qua phím tự chọn khi đang gõ trong ô nhập liệu) và kiểm tra link khác `lastHoveredLink`; chờ `300ms` tránh gửi request rác. Nếu chuột rời link (`mouseout`), hủy timer. | Kích hoạt `analyzeHoveredLink(target, event)` |
| **2. Chuẩn hóa URL & Anchor Text** | Phần tử DOM `<a>` | Lọc bỏ link rỗng, `#anchor`, `javascript:`, `mailto:`; kiểm tra giao thức `http:`/`https:`; lấy `href`, `domain` (bỏ `www.`), và tối đa **100 ký tự** text hiển thị (`ANCHOR_TEXT_MAX_CHARS`). Khi gửi backend, `sanitizeExtractUrl` rút gọn query tracking nếu URL > `480` ký tự (vẫn giữ `-i.<shopId>.<itemId>` của Shopee). | `{ href, text, domain }` hợp lệ |
| **3. Định vị Popup & Chống Race Condition** | Tọa độ chuột `(clientX, clientY)` | Tính toán vị trí `(left, top)` kích thước tối đa `480x400px` ban đầu, khoảng đệm lề `12px`, tự động lật trái/phải/trên/dưới nếu chạm mép màn hình. Tăng biến đếm `analysisSequence` lên 1 (`analysisId`). Mỗi lần cập nhật nội dung/chat, `ensurePopupInViewport()` gọi `clampPopupPosition()` để popup không tràn khỏi màn hình. | Popup hiển thị ở trạng thái `⏳ Đang kiểm tra bảo mật...` |
| **4. Kiểm tra Bảo mật** | `{ href, text }` | Gọi song song `/api/check-url-safety` và `/api/check-phishing` (timeout `4000ms`). Kiểm tra `analysisId === analysisSequence` trước khi vẽ UI để loại bỏ kết quả của link cũ đã hover trước đó. | Header popup cập nhật trạng thái An toàn / Cảnh báo / Không thể xác minh |
| **5. Trích xuất & Tóm tắt** | `href` (và HTML trình duyệt nếu tải được) | Content Script hỏi cờ `hoverai-get-llm-status` (không chạm key thật); ưu tiên Service Worker fetch HTML bằng cookie người dùng (`timeout 8s`, giới hạn `2MB`) gửi lên `/api/extract-content-from-html`, nếu lỗi thì gọi `/api/extract-content`. Service Worker tự gắn `gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` trước khi gọi backend (`timeout 35000ms`). | `{ url, content_type, title, text, summary, metadata }` |
| **6. Hiển thị, Lưu & Nạp RAG** | Kết quả nội dung + Bảo mật | Đồng bộ `currentLinkData.href` với `content.url` nếu redirect; vẽ kết quả vào vùng tóm tắt cuộn độc lập (`max-height: 42vh`), giữ cố định khung chat ở đáy; lưu Session vào `chrome.storage.local`; gọi `/api/rag/add-documents` gộp `Tiêu đề + Tóm tắt + Nội dung` (tối đa `50.000` ký tự) và lưu `activeRagIndexPromise`. Với Shopee thiếu giá/SPA, chạy thêm làm giàu qua API Shopee và gọi tóm tắt bổ sung nếu cần. | Người dùng đọc được tóm tắt và đặt câu hỏi mà không bị mất khung chat hoặc hỏi hụt |

---

## 3. Luồng Bảo mật Liên kết (Module 2)

Hai dịch vụ bảo mật được gọi song song ngay khi người dùng hover vào liên kết.

### 3.1 Kiểm tra Mã độc (`POST /api/check-url-safety`)

- **Đầu vào (JSON):**
  ```json
  {
    "url": "https://example.com/bai-viet"
  }
  ```
- **Luồng xử lý:**
  1. Kiểm tra bộ nhớ đệm `TTLCache` (tối đa **1.000 URL**, thời hạn **3.600 giây / 1 giờ**). Nếu đã có kết quả đã xác minh trước đó → trả ngay lập tức.
  2. Nếu chưa có trong cache (Cache Miss) → đọc `SAFETY_API_KEY`. Nếu thiếu key → trả ngay kết quả **fail-closed** (`safe: false`, `threat_type: "API_KEY_MISSING"`).
  3. Gọi Google Safe Browsing Lookup API v4 (`threatMatches:find`) kiểm tra các nhóm đe dọa `MALWARE`, `SOCIAL_ENGINEERING`, `UNWANTED_SOFTWARE` với timeout **1.4 giây**.
  4. **Chỉ ghi vào cache** các kết quả xác minh thành công (`NONE` hoặc loại mã độc tìm thấy); **không cache** các trạng thái lỗi (`API_KEY_MISSING`, `TIMEOUT`, `UNKNOWN_ERROR`, `API_ERROR_*`).
- **Đầu ra (JSON):**
  - An toàn: `{"safe": true, "threat_type": "NONE"}` → UI hiển thị `✅ Liên kết an toàn`
  - Nguy hiểm: `{"safe": false, "threat_type": "MALWARE" | "SOCIAL_ENGINEERING" | "UNWANTED_SOFTWARE"}` → UI hiển thị `⚠️ CẢNH BÁO: URL nguy hiểm`
  - Lỗi / Timeout / Thiếu key: `{"safe": false, "threat_type": "API_KEY_MISSING" | "TIMEOUT" | "UNKNOWN_ERROR" | "API_ERROR_xxx"}` → UI hiển thị `⚠️ Không thể xác minh an toàn`

### 3.2 Phát hiện Liên kết Ngụy trang (`POST /api/check-phishing`)

- **Đầu vào (JSON):**
  ```json
  {
    "href_url": "https://evil-site.com/login",
    "anchor_text": "https://youtube.com/watch?v=123"
  }
  ```
- **Luồng xử lý:**
  1. Kiểm tra `anchor_text` có dáng dấp của một tên miền/URL hay không (có dấu `.` và không chứa khoảng trắng). Nếu là văn bản bình thường (ví dụ `"Xem chi tiết bài viết"`) → kết thúc ngay với `is_phishing: false`.
  2. Bóc tách hostname từ `href_url` và `anchor_text` (loại bỏ `www.`), chuẩn hóa domain gốc: xử lý các domain alias quen thuộc (`youtu.be` / `m.youtube.com` → `youtube.com`, `fb.com` → `facebook.com`, `t.co` / `x.com` → `twitter.com`, `instagr.am` → `instagram.com`, `amzn.to` → `amazon.com`) và hậu tố hai phần (`co.uk`, `com.au`, `co.jp`, `com.br`, `co.in`).
  3. So sánh domain chuẩn hóa của `anchor_text` với `href_url` (cho phép trùng domain gốc hoặc là subdomain hợp lệ như `m.youtube.com` thuộc `youtube.com`, chặn domain giả mạo kiểu `evil-youtube.com`).
- **Đầu ra (JSON):**
  - Hợp lệ: `{"is_phishing": false, "mismatch_warning": "NONE"}`
  - Ngụy trang: `{"is_phishing": true, "mismatch_warning": "Cảnh báo: Liên kết hiển thị là [...] nhưng lại chuyển hướng ngầm đến [...]"}` → UI hiển thị cảnh báo đỏ `⚠️ CẢNH BÁO: Phát hiện liên kết lừa đảo`.

---

## 4. Luồng Phân loại, Trích xuất & Tóm tắt Nội dung (Module 3)

Backend cung cấp 2 điểm tiếp nhận chính là `POST /api/extract-content` (nhận URL) và `POST /api/extract-content-from-html` (nhận DOM/HTML đã render), cùng điều phối qua **Bộ Phân loại & Điều phối Trung tâm**.

### 4.1 Bộ Phân loại Nội dung (`detect_content_type`)

- **Đầu vào:** `url` (bắt buộc) và `html` (tùy chọn).
- **Thứ tự ưu tiên phân loại:**
  1. **VIDEO:** Hostname nằm trong danh sách nền tảng video (`youtube.com`, `youtu.be`, `tiktok.com`, `vimeo.com`, `dailymotion.com`, `twitch.tv`, `facebook.com`, `fb.watch`, `instagram.com`, `twitter.com`, `x.com`, `rumble.com`, `bilibili.com`) hoặc đường dẫn kết thúc bằng `.mp4`, `.webm`, `.m3u8`, `.mov`, `.avi`.
  2. **PRODUCT (theo path):** Đường dẫn URL chứa các marker `/product/`, `/products/`, `/item/`, `/dp/`, `/p/`, `/pd/`.
  3. **PRODUCT (theo domain TMĐT):** Hostname thuộc danh sách các sàn TMĐT (`shopee.vn`, `tiki.vn`, `lazada.vn`, `sendo.vn`, `thegioididong.com`, `cellphones.com.vn`, `fptshop.com.vn`, `amazon.*`, `ebay.*`, `walmart.com`...) **và** path không phải trang danh mục/tìm kiếm/giỏ hàng/đăng nhập (ưu tiên pattern Shopee `-i.<shop>.<item>` hoặc chuỗi ID số dài $\ge 6$ chữ số).
  4. **PRODUCT (theo dữ liệu cấu trúc HTML):** Nếu có HTML, kiểm tra thẻ `<script type="application/ld+json">` có `@type` là `Product`/`Offer` hoặc `<meta property="og:type" content="product">`.
  5. **ARTICLE (mặc định):** Toàn bộ các trang web còn lại.
- **Đầu ra:** `ContentType` (`video` | `product` | `article`).

---

### 4.2 Luồng Xử lý Bài viết (FR3.1)

- **Đầu vào:** `url` (hoặc `{ url, html, page_title }`) + thông số BYOK (`gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` — tùy chọn, do Service Worker gắn hoặc fallback `.env`).
- **Các bước xử lý:**
  1. **Thu thập HTML** *(chỉ chạy khi gọi `/api/extract-content`)*: Tải trang với timeout **10 giây**, giới hạn tối đa **5 MB**, retry tối đa **3 lần** (nghỉ `0.5s`) nếu gặp HTML rỗng hoặc trang challenge bảo vệ bot (Cloudflare `"just a moment"` / `cf-chl`). Nếu thất bại hoặc gặp bot challenge, chuyển sang bước 5 (Jina Reader).
  2. **Trích xuất lớp 1 (Trafilatura):** Chạy `trafilatura.extract(..., favor_precision=True, include_comments=False)` để bóc tách văn bản chính, loại bỏ menu/quảng cáo/footer và trích xuất metadata (`author`, `date`, `sitename`, `categories`, `tags`). Yêu cầu độ dài kết quả tối thiểu **80 ký tự**.
  3. **Kiểm tra chất lượng nội dung:** Nếu kết quả quá ngắn (`< 300` ký tự kèm nhiều thẻ điều hướng) hoặc tỷ lệ chữ trong `<nav>/<header>/<footer>/<aside>` vượt quá **50%**, coi như trích xuất lỗi để chuyển fallback.
  4. **Trích xuất lớp 2 (Newspaper3k / Semantic HTML):** Nếu Trafilatura thất bại/chất lượng kém, chạy `Newspaper3k`; nếu vẫn rỗng thì gom nội dung các thẻ `<p>` nằm trong `<article>` hoặc `<main>`.
  5. **Trích xuất lớp 3 (Jina Reader) & Lớp 4 (DOM Visible Text Fallback):** Nếu mọi bộ trích xuất cục bộ không đạt trên trang public (`http(s)` ngoài `localhost`/`127.0.0.1`), gọi đồng bộ `httpx` tới `https://r.jina.ai/{url}` (timeout **30 giây** cho bài viết) trong executor để lấy Markdown. Nếu Jina thất bại hoặc là trang local/dashboard không chuẩn `<article>`, chạy `_extract_visible_dom_fallback` bóc chữ hiển thị trong `article`/`main`/`.container`/`body` (>= 80 ký tự). Nếu vẫn không có dữ liệu → trả lỗi `CONTENT_NOT_FOUND`.
  6. **Kiểm chứng Giật tít & Tóm tắt AI (Multi-Provider LLM):**
     - Chạy heuristic `detect_headline_manipulation(title, text)` kiểm tra 3 nhóm thủ thuật: **cắt họ tên riêng đánh tráo khái niệm** (VD: *"Hà Châu Phi"* → *"cầu thủ châu Phi"*), **tin đồn thất thiệt bị bác bỏ trong bài**, và **ngôn từ giật gân câu view**.
     - Cắt văn bản tối đa **30.000 ký tự**, ghép gợi ý hệ thống vào prompt bài viết, gọi `gemini_gateway` (timeout **20 giây**, hỗ trợ 8 provider; riêng Gemini có fallback `gemini-3.5-flash-lite` → `gemini-3.5-flash`).
     - Kết quả đi qua **Bộ phân tích phản hồi AI (`gemini_parser`)** để tách `TIÊU ĐỀ:` (chuẩn hóa trung thực tiếng Việt), `CẢNH BÁO:` và 3 gạch đầu dòng (nhận cả `-`, `*`, `•` + fallback giữ dòng nội dung). Nếu AI tắt/lỗi, vẫn giữ cảnh báo heuristic `detect_headline_manipulation` (nếu phát hiện).
- **Đầu ra (`ContentExtractionResponse`):**
  ```json
  {
    "url": "https://vnexpress.net/...",
    "method": "trafilatura | newspaper3k | jina_reader | dom_visible_text",
    "title": "Tiêu đề đã chuẩn hóa tiếng Việt",
    "title_vi": "Tiêu đề đã chuẩn hóa tiếng Việt (nếu AI trả về)",
    "text": "Toàn văn nội dung bài viết đã trích xuất...",
    "metadata": {
      "author": "...",
      "date": "...",
      "description": "...",
      "sitename": "...",
      "categories": [],
      "tags": [],
      "title_original": "Tiêu đề gốc trước khi chuẩn hóa",
      "is_clickbait": false,
      "clickbait_warning": null
    },
    "content_type": "article",
    "summary": "- Ý chính 1\n- Ý chính 2\n- Ý chính 3"
  }
  ```

---

### 4.3 Luồng Xử lý Trang Sản phẩm (FR3.2)

- **Đầu vào:** `url` (hoặc `{ url, html }`) + thông số BYOK (`gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` — tùy chọn).
- **Các bước xử lý (5 lớp Backend + 1 bước Làm giàu phía Extension):**
  1. **Lớp 1 — JSON-LD (`application/ld+json`):** Đọc schema `Product` / `Offer` lấy `name`, `description`, `brand`, `image`, `sku/gtin`, `price`, `priceCurrency`, `ratingValue`, `reviewCount`.
  2. **Lớp 2 — OpenGraph & Meta Tags:** Bổ sung các trường còn thiếu từ `og:title`, `og:description`, `og:image`, `og:site_name`, `product:price:amount`, `og:price:amount`, `product:price:currency` (lọc bỏ tiêu đề chung của sàn/trang đăng nhập qua `_is_generic_site_title`, VD `"Shopee Việt Nam"`).
  3. **Lớp 3 — HTML Microdata:** Bổ sung trường thiếu từ thuộc tính `itemprop` (`name`, `description`, `price`, `priceCurrency`, `ratingValue`, `reviewCount`, `brand`, `image`, `sku`).
  4. **Lớp 4 — `<h1>`, `<title>` & URL Slug Fallback:** Nếu vẫn chưa có tên sản phẩm, lấy từ `<h1>`, `<title>` (lọc hậu tố thương hiệu và tiêu đề sàn chung qua `_is_generic_site_title`), hoặc giải mã đường dẫn slug Shopee `-i.<shopId>.<itemId>` (`_extract_name_from_url_slug`). Khi backend tự tải HTML (`fetch_and_extract_product`), hệ thống sử dụng `final_url` sau chuyển hướng của các link rút gọn (`s.shopee.vn`, `shp.ee`).
  5. **Lớp 5 — Jina Reader (khi là SPA thiếu tên):** Nếu trang dùng JavaScript render (ví dụ Shopee khi chưa có DOM đầy đủ) khiến `name` vẫn trống → gọi Jina Reader (timeout **15 giây**) lấy tên hợp lệ (lọc bỏ tiêu đề sàn chung) và đoạn mô tả đầu tiên.
  6. **Đánh dấu nhãn chất lượng (`extraction_note`):**
     - `OK`: Lấy được cả tên và giá.
     - `PRICE_NOT_AVAILABLE`: Có tên sản phẩm nhưng giá chỉ render động qua JS.
     - `JINA_PARTIAL`: Jina lấy được tên/mô tả nhưng thiếu giá.
     - `SPA_PARTIAL`: Trang chặn bot hoặc SPA hoàn toàn chưa có tên/giá trong HTML tĩnh. (Trên UI Extension hiển thị thông báo thân thiện: *"Shopee hạn chế xem trước thông tin trực tiếp từ liên kết ngoài..."*).
  7. **Tóm tắt AI (Multi-Provider LLM):** Chuẩn hóa `TÊN SẢN PHẨM:` tiếng Việt và 3 điểm nổi bật về tính năng, giá/đánh giá, lưu ý cho người mua.
  8. **Làm giàu dữ liệu Shopee phía Client (Extension):** Khi kết quả Shopee có `extraction_note` là `SPA_PARTIAL`, `JINA_PARTIAL` hoặc `PRICE_NOT_AVAILABLE` và URL bóc được mã sản phẩm (`parseShopeeIds` hỗ trợ cả `-i.<shopId>.<itemId>` lẫn `/product|opaanlp|item/<shopId>/<itemId>` sau redirect), Extension nhờ Service Worker gọi Shopee API nội bộ (`v4/item/get` → fallback `v2/item/get`) kèm `credentials: 'include'` (timeout **6 giây**) để lấy tên, giá, đánh giá, thương hiệu, ảnh. Nếu trước đó chưa có bản tóm tắt AI, Extension gọi tiếp `POST /api/extract-product` với JSON-LD tổng hợp từ dữ liệu vừa lấy rồi cập nhật UI, Session và re-index lại RAG (`forceReindex = true`).
- **Đầu ra (`/api/extract-content` hoặc `/api/extract-content-from-html`):**
  ```json
  {
    "url": "https://shopee.vn/...",
    "method": "structured_data",
    "title": "Tên sản phẩm chuẩn hóa",
    "text": "Mô tả sản phẩm...",
    "metadata": {
      "price": "299000",
      "price_display": "299.000₫",
      "currency": "VND",
      "rating": "4.9/5",
      "rating_display": "4.9/5 (120 đánh giá)",
      "review_count": "120",
      "brand": "Sony",
      "image_url": "https://...",
      "site_name": "Shopee",
      "sku": "...",
      "extraction_note": "OK | PRICE_NOT_AVAILABLE | JINA_PARTIAL | SPA_PARTIAL | SHOPEE_API",
      "name_original": "..."
    },
    "content_type": "product",
    "summary": "- Điểm nổi bật 1\n- Giá và đánh giá\n- Lưu ý khi mua"
  }
  ```
  *(Nếu gọi endpoint chuyên biệt `POST /api/extract-product`, các trường sản phẩm trả ở cấp gốc theo `ProductExtractionResponse`.)*

---

### 4.4 Luồng Xử lý Video (FR3.3 & FR3.4 — Không sử dụng Deep Scan Audio)

```mermaid
flowchart TD
    URL["URL Video đầu vào"] --> ISYT{"Nền tảng YouTube?"}
    ISYT -->|"Có"| YT["YouTube Transcript API\n(vi -> en -> ngôn ngữ có sẵn)\n+ YouTube oEmbed"]
    ISYT -->|"Không (TikTok, Vimeo, FB...)"| GEN["oEmbed API -> OpenGraph HTML\n-> Tên tệp URL"]

    YT -->|"Có Transcript"| OK["Tóm tắt từ Transcript thực\nis_prediction = false\nGửi nội dung cho RAG Index"]
    YT -->|"Tắt / Không có / Lỗi"| NOSUB["Không đọc được nội dung video\n(Không có Deep Scan Audio)"]
    GEN --> NOSUB

    NOSUB --> CHECK{"Có mô tả > 30 ký tự\nhoặc tiêu đề?"}
    CHECK -->|"Có"| FALLBACK["Tóm tắt dự đoán từ Metadata\nis_prediction = true\nKèm cảnh báo tham khảo"]
    CHECK -->|"Không"| NOINFO["Hiển thị thông báo không lấy được nội dung"]
```

- **Đầu vào:** `url` video + thông số BYOK (`gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` — tùy chọn).
- **Hai trường hợp xử lý cụ thể:**
  1. **Trường hợp 1 — Video YouTube có phụ đề (FR3.3):**
     - Bóc `video_id` qua 5 pattern (`watch?v=`, `youtu.be/`, `/shorts/`, `/embed/`, `/live/`).
     - Chạy song song: lấy metadata từ YouTube `oEmbed` (`title`, `channel`, `thumbnail_url`) và lấy phụ đề từ `YouTubeTranscriptApi` (ưu tiên `["vi", "en"]`, nếu không có thì lấy phụ đề thủ công hoặc tự động ở ngôn ngữ bất kỳ có sẵn trên video).
     - Cắt phụ đề tối đa **10.000 ký tự**, gửi LLM qua gateway tóm tắt 3 ý chính kèm kiểm tra `CẢNH BÁO:` giật tít tiêu đề.
     - Kết quả có `is_prediction = false`, `extraction_note = null`, `text` chứa phụ đề đầy đủ → **tự động nạp vào ChromaDB để người dùng có thể hỏi đáp RAG ngay**.
  2. **Trường hợp 2 — Video không có phụ đề (tắt phụ đề, video lỗi phụ đề, hoặc TikTok/Vimeo/Facebook/Instagram/link `.mp4`):**
     - **Giới hạn hiện tại (không dùng Deep Scan Audio):** Hệ thống **không tải luồng âm thanh và không phân tích nội dung nói trong video**. Với các link này, phần nội dung thực của video không thể đọc được.
     - Hệ thống chỉ cố gắng thu thập metadata bề mặt:
       - YouTube: `oEmbed` kèm mã `extraction_note` = `"TRANSCRIPT_DISABLED"` | `"TRANSCRIPT_NOT_FOUND"` | `"TRANSCRIPT_ERROR"`.
       - Nền tảng khác: thử `oEmbed` → fallback tải HTML parse OpenGraph (`og:title`, `og:description`, giới hạn `512 KB`, timeout `8s`) → fallback lấy tên tệp từ đường dẫn URL, kèm mã `extraction_note` = `"TRANSCRIPT_NOT_AVAILABLE"`.
     - Nếu có mô tả (`> 30` ký tự) hoặc có tiêu đề, hệ thống gọi prompt dự đoán (FR3.4) với `is_prediction = true` và hiển thị **cảnh báo rõ trên UI** (`⚠️ Phân tích AI (dự đoán từ tiêu đề)` hoặc `📋 Phân tích AI (từ mô tả video — có thể không đầy đủ)`). Khi `summary` tồn tại (kể cả khi `text` gốc rỗng), Extension vẫn nạp `Tiêu đề + Tóm tắt` vào RAG; nếu cả mô tả và tóm tắt đều rỗng thì không thể hỏi đáp sâu về nội dung video.
- **Đầu ra (`ContentExtractionResponse` cho Video):**
  ```json
  {
    "url": "https://www.youtube.com/watch?v=...",
    "method": "youtube_transcript | video_metadata",
    "content_type": "video",
    "title": "Tiêu đề video (chuẩn hóa tiếng Việt)",
    "text": "Nội dung phụ đề hoặc mô tả (rỗng nếu không có)",
    "summary": "- Điểm chính 1\n- Điểm chính 2\n- Điểm chính 3",
    "metadata": {
      "platform": "YouTube | TikTok | Facebook | ...",
      "video_id": "...",
      "channel": "Tên kênh",
      "thumbnail_url": "https://...",
      "transcript_language": "vi | en | null",
      "transcript_length": 4500,
      "is_auto_generated": false,
      "extraction_note": null,
      "is_prediction": false,
      "title_original": "Tiêu đề gốc của video",
      "is_clickbait": false,
      "clickbait_warning": null
    }
  }
  ```

---

## 5. Luồng Phân tích Trang Hiện tại (Click Icon Extension)

Luồng này dùng khi người dùng đang mở sẵn một trang web (ví dụ bài báo yêu cầu đăng nhập, trang sản phẩm SPA phức tạp như Shopee đã tải xong DOM trên trình duyệt) và muốn phân tích toàn bộ trang đó.

| Bước | Thành phần | Chi tiết xử lý |
|---|---|---|
| **1. Kích hoạt & Khởi tạo Ngữ cảnh** | Người dùng → SW → Analysis Controller | Người dùng nhấn biểu tượng HoverAI trên thanh công cụ Chrome (`chrome.action.onClicked`). Service Worker gửi `hoverai-analyze-current-page`. Controller gán trước `currentLinkData` theo `sanitizeExtractUrl(window.location.href)` để báo đúng tên site ngay cả khi gặp lỗi. |
| **2. Thu thập DOM đã render** | Analysis Controller → Page Service | Hiển thị popup giữa màn hình (`Đang phân tích trang hiện tại...`), kiểm tra cờ `hoverai-get-llm-status`, lấy `document.documentElement.outerHTML` (cắt tối đa `2.000.000` ký tự), `url` (chuẩn hóa `<= 480` ký tự) và `document.title` (`<= 100` ký tự) để tránh lỗi `422` với các URL dài như Shopee. |
| **3. Gửi về Backend** | Page Service → SW → Content Router | Service Worker tự gắn `gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` rồi gửi `POST /api/extract-content-from-html` (timeout `35000ms`). **Ưu điểm:** bỏ qua bước crawl HTML bằng `aiohttp`, giúp đọc được trang sau đăng nhập và trang JS/SPA đã dựng DOM. *(Riêng với URL Video, backend vẫn điều hướng sang lấy transcript/metadata do phụ đề không nằm trong DOM.)* |
| **4. Hiển thị, Lưu, RAG & Enrich Shopee** | Result View + Storage + RAG + Shop Service | Cập nhật kết quả lên popup (tự giữ trong viewport), bật khung chat, lưu Session vào `chrome.storage.local`, nạp `Tiêu đề + Tóm tắt + Nội dung` vào `/api/rag/add-documents`, và chạy bổ sung `enrichShopeeResultIfNeeded` nếu trang Shopee vẫn thiếu giá. |

- **Đầu vào (`HtmlContentExtractionRequest`):** `{ "url": "...", "html": "<html>...</html>", "page_title": "...", "gemini_api_key": null, "llm_provider": null, "llm_model": null, "llm_base_url": null }`
- **Đầu ra:** `ContentExtractionResponse` giống mục 4.2 / 4.3 / 4.4.

---

## 6. Luồng Hỏi đáp Ngữ cảnh RAG & Streaming (Module 4)

Module 4 kết hợp **lưu trữ vector cục bộ (ChromaDB + all-MiniLM-L6-v2)** và **truyền tải câu trả lời từng từ theo thời gian thực (SSE qua Long-lived Port)**.

### 6.1 Luồng Nạp Tài liệu (Ingestion — `POST /api/rag/add-documents`)

Được kích hoạt tự động ngay sau khi trích xuất thành công một trang web/video có nội dung chữ hoặc bản tóm tắt AI:

- **Đầu vào:**
  ```json
  {
    "url": "https://vnexpress.net/...",
    "text": "Tiêu đề + Tóm tắt + Nội dung gốc (Extension cắt tối đa 50.000 ký tự)...",
    "title": "Tiêu đề trang",
    "content_type": "article"
  }
  ```
- **Các bước xử lý:**
  1. **Hợp nhất nội dung & Theo dõi đồng bộ:** Extension gộp `Tiêu đề` + `Tóm tắt` + `Nội dung` (tổng tối đa `50.000` ký tự), chuẩn hóa URL bằng `sanitizeExtractUrl(content.url)`, lưu danh sách `indexedContentUrls` (hỗ trợ `forceReindex = true` khi Shopee vừa làm giàu xong dữ liệu mới) và gán Promise vào `activeRagIndexPromise` để luồng chat có thể chờ nếu đang index dở. (Nếu lỗi mạng sẽ xóa URL khỏi `indexedContentUrls` để lần sau thử lại).
  2. **Phân mảnh văn bản (Chunking):** Chia `text` theo từ trắng thành từng đoạn tối đa **512 token** (`RAG_CHUNK_SIZE`), độ gối đầu **51 token** (~10%, `RAG_CHUNK_OVERLAP`). Nếu rỗng → báo lỗi `RAG_DOCUMENT_EMPTY` (`422`).
  3. **Tạo ID định danh ổn định (Deterministic ID):** Mỗi chunk nhận ID dạng `{url}::{index}::{sha256[:16]}` nhằm tránh nhân bản trùng lặp khi `upsert` lại cùng tài liệu.
  4. **Mã hóa Vector (Embedding):** Chạy trên executor với mô hình `all-MiniLM-L6-v2` (`normalize_embeddings=True`) sinh vector **384 chiều**.
  5. **Lưu trữ (Upsert):** Ghi vào collection `hoverai_documents` trong ChromaDB cục bộ (`./chromadb_data`).
- **Đầu ra (`RagDocumentResponse`):**
  ```json
  {
    "url": "https://vnexpress.net/...",
    "chunks_added": 6,
    "collection_size": 42,
    "embedding_model": "all-MiniLM-L6-v2"
  }
  ```

### 6.2 Luồng Truy vấn Ngữ nghĩa (`POST /api/rag/query`)

- **Đầu vào:** `{ "question": "Câu hỏi (tối đa 2.000 ký tự)", "url": "URL cần lọc ngữ cảnh (tùy chọn)" }`
- **Xử lý:** Chuẩn hóa câu hỏi → embedding thành vector 384 chiều → truy vấn ChromaDB với `n_results = min(top_k_results=3, collection_size)`, lọc `where={"url": url}` nếu có URL → quy đổi khoảng cách Chroma sang điểm tương đồng `[0, 1]` theo công thức $\text{score} = \frac{1}{1 + \max(0, \text{distance})}$.
- **Đầu ra:**
  ```json
  {
    "question": "...",
    "chunks": [
      { "text": "...", "score": 0.78, "metadata": { "url": "...", "title": "...", "chunk_index": 0 } }
    ]
  }
  ```

### 6.3 Luồng Hỏi đáp Streaming End-to-End (`POST /api/rag/ask` + Port `hoverai-rag-chat`)

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant ChatUI as Khung Chat Popup
    participant RSvc as RAG Chat Service
    participant SW as Service Worker Proxy
    participant API as Backend /api/rag/ask
    participant Chroma as ChromaDB + Embedder
    participant LLM as Multi-Provider LLM Stream

    User->>ChatUI: Nhập câu hỏi và nhấn Gửi / Enter
    ChatUI->>ChatUI: Hiện bóng chat user + "Đang tìm câu trả lời..." + Clamp Viewport
    ChatUI->>ChatUI: Chờ await activeRagIndexPromise & chuẩn hóa safeUrl
    ChatUI->>RSvc: streamRagAnswer(question, safeUrl, onToken)
    RSvc->>SW: chrome.runtime.connect({ name: "hoverai-rag-chat" })
    SW->>SW: Bật keepAlive (setInterval 20s) chống ngủ đông SW
    SW-->>RSvc: Gửi { type: "rag-event", event: "ready" }
    Note over RSvc,SW: Ready Handshake ngăn gửi câu hỏi trước khi SW kịp gắn listener
    RSvc->>SW: Gửi { type: "start-rag-chat", question, url }
    SW->>SW: Đính kèm BYOK Key, Provider, Model, Base URL từ chrome.storage.local
    SW->>API: POST /api/rag/ask (Accept: text/event-stream)
    API->>Chroma: Embed câu hỏi + Truy xuất Top-3 chunks theo URL
    Chroma-->>API: Chunks ngữ cảnh (tối đa 12.000 ký tự)
    API->>LLM: stream_gemini_sync(prompt) (Gemini / OpenAI-compatible / Anthropic)
    loop Streaming từng đoạn văn bản
        LLM-->>API: Chunk text
        API-->>SW: SSE event token (data: {text})
        SW-->>RSvc: port.postMessage(token)
        RSvc-->>ChatUI: Nối text vào bóng chat + giữ Popup trong Viewport
    end
    API-->>SW: SSE event done (data: {chars})
    SW-->>RSvc: event: done
    RSvc-->>ChatUI: Hoàn tất, mở lại ô nhập chat
```

- **Đầu vào (`RagAskRequest`):** `{ "question": "...", "url": "https://...", "gemini_api_key": null, "llm_provider": null, "llm_model": null, "llm_base_url": null }`
- **Quy tắc Prompt RAG:** Trả lời trực tiếp bằng tiếng Việt dựa trên `CONTEXT`, không tự bịa thông tin, không gắn trích dẫn kiểu `[Nguồn 1]`, trả thông điệp chuẩn `"Không tìm thấy thông tin phù hợp trong tài liệu đã lưu."` nếu context thiếu. Giới hạn độ dài câu trả lời tối đa **4.000 ký tự** (`RAG_MAX_OUTPUT_CHARS`), timeout luồng backend **120 giây**, timeout phía client **180 giây**.
- **Đầu ra SSE Stream:**
  - Sự kiện `token`: `{"text": "đoạn chữ"}`
  - Sự kiện `done`: `{"chars": 245}`
  - Sự kiện `error`: `{"code": "GEMINI_API_KEY_REQUIRED" | "RAG_QUESTION_EMPTY" | "RAG_STREAM_TIMEOUT" | "RAG_STREAM_ERROR"}`

---

## 7. Luồng Lưu trữ Lịch sử & Dashboard Quản lý Tri thức (Module 5)

### 7.1 Tự động Ghi nhận Phiên cục bộ (FR5.1)

- **Thời điểm kích hoạt:** Ngay sau khi hoàn tất phân tích link hover (`analyzeHoveredLink`), phân tích trang hiện tại (`analyzeCurrentPage`), hoặc làm giàu dữ liệu Shopee thành công (`enrichShopeeResultIfNeeded`).
- **Cơ chế xử lý:**
  1. Đưa thao tác vào **hàng đợi ghi tuần tự (`storageWriteQueue`)** để tránh race condition khi nhiều sự kiện ghi `chrome.storage.local` xảy ra sát nhau.
  2. Đọc mảng phiên từ key `hoverai_sessions`; tự động dọn dẹp các trường lịch sử chat cũ nếu tồn tại từ phiên bản trước.
  3. **Upsert theo URL:** Nếu URL đã từng phân tích → cập nhật `title`, `summary`, `content_type`, `metadata`, `security`, `updated_at` và giữ nguyên `id`, `created_at`; nếu URL mới → sinh `UUID` và tạo mới.
  4. **Quản lý hạn mức (Quota Pruning):** Sắp xếp giảm dần theo `updated_at` và giữ lại tối đa **100 phiên gần nhất** (`MAX_STORED_SESSIONS`).
- **Cấu trúc bản ghi Session đầu ra trong `chrome.storage.local`:**
  ```json
  {
    "id": "uuid-v4",
    "url": "https://...",
    "title": "Tiêu đề đã tóm tắt",
    "summary": "- Ý chính 1...",
    "content_type": "article | product | video | unknown",
    "metadata": { "...": "..." },
    "security": {
      "safety": { "safe": true, "threat_type": "NONE" },
      "phishing": { "is_phishing": false, "mismatch_warning": "NONE" }
    },
    "created_at": "2026-11-17T10:00:00.000Z",
    "updated_at": "2026-11-17T10:05:00.000Z"
  }
  ```

### 7.2 Luồng Dashboard Quản lý Tri thức (FR5.2 — Options Page)

- **Cách mở:** Người dùng nhấn nút **`Lịch sử ↗`** trên header của Popup → Interaction Controller gửi thông điệp `hoverai-open-options` → Background Service Worker gọi `chrome.runtime.openOptionsPage()` mở tab Dashboard độc lập (hoặc mở qua phần Options của Extension trong Chrome).
- **Tab Lịch sử:**
  - **Đầu vào:** Mảng `hoverai_sessions` từ `chrome.storage.local`.
  - **Xử lý:** Tính toán thanh thống kê (Tổng phiên / Bài viết / Video / Sản phẩm); tìm kiếm realtime theo từ khóa trên `title + url + summary` (debounce **250ms**); lọc kết hợp theo loại nội dung và mốc thời gian (`today`, `week`, `month`); sắp xếp mới nhất lên đầu.
  - **Hành động:** Xóa từng phiên hoặc xóa toàn bộ (có modal xác nhận trước khi ghi lại mảng mới vào `chrome.storage.local`).
- **Tab Cài đặt (Multi-Provider BYOK):**
  - Chọn **Nhà cung cấp AI** (8 lựa chọn: Google Gemini, OpenAI, Anthropic Claude, OpenRouter, Groq Cloud, DeepSeek, Ollama Local, Custom OpenAI-Compatible).
  - Chọn **Tên Model** trực tiếp qua dropdown danh sách gợi ý theo từng nhà cung cấp hoặc chọn *"✏️ Tự nhập tên model khác..."* để gõ model tùy chỉnh; có thể nhập **Base URL** tùy chỉnh và nút **"Đặt lại mặc định"**.
  - Nhập / hiện-ẩn / lưu **API Key** cá nhân riêng theo từng nhà cung cấp vào `chrome.storage.local` (lưu tại `hoverai_llm_settings` kèm khóa tương thích ngược `hoverai_gemini_key`). Nhờ cơ chế tách key, các trang web và Content Script không đọc được chuỗi key này.
  - **Phím tắt Kích hoạt (Hover Trigger):** Cho phép đổi phím giữ kèm khi hover sang `Alt / Option + Hover` (mặc định), `Ctrl + Hover`, `Shift + Hover`, `Cmd (⌘) / Windows + Hover`, `Alt + Shift`, `Ctrl + Shift` hoặc `✏️ Phím tự chọn khác...` (ghi nhận `code`/`key` vật lý, hữu ích cho macOS tránh xung đột thao tác tải file của phím `Option`). Lưu tại `hoverai_hover_trigger` trong `chrome.storage.local` và đồng bộ ngay sang mọi tab đang mở qua `chrome.storage.onChanged`.
  - **Xuất JSON:** Tạo Blob từ toàn bộ danh sách phiên đã lưu và tải về tệp `hoverai-sessions-YYYY-MM-DD.json`.
  - **Xóa toàn bộ dữ liệu:** Làm rỗng mảng phiên trong storage.

---

## 8. Tổng hợp Cơ chế Giao tiếp, Timeout & Ma trận Đầu vào / Đầu ra / Mã lỗi

### 8.1 Tại sao mọi kết nối Extension ↔ Backend đều đi qua Service Worker?

1. **Vượt CORS & Content Security Policy (CSP):** Content Script chạy bên trong trang web của bên thứ ba (như TikTok, YouTube, trang báo); nhiều trang chặn kết nối tới `http://127.0.0.1:8000` bằng CSP. Background Service Worker chạy tách biệt nên gọi localhost tự do.
2. **Kiểm soát bảo mật qua Whitelist (`ALLOWED_API_PATHS`) & Cô lập API Key:** Proxy chỉ chuyển tiếp đúng **7 đường dẫn POST** hợp lệ (`/api/check-url-safety`, `/api/check-phishing`, `/api/extract-content`, `/api/extract-content-from-html`, `/api/extract-product`, `/api/summarize-from-metadata`, `/api/rag/add-documents`) và từ chối đường dẫn lạ. Riêng nhóm endpoint cần AI (`API_PATHS_WITH_BYOK` và `/api/rag/ask`), Service Worker trực tiếp đọc cấu hình từ `chrome.storage.local` để gắn `gemini_api_key`, `llm_provider`, `llm_model`, `llm_base_url` — Content Script chỉ hỏi trạng thái `configured` (`hoverai-get-llm-status`) mà không bao giờ nhận chuỗi key thật.
3. **Duy trì kết nối dài cho Streaming & Bypass Cookie:** Long-lived Port (`hoverai-rag-chat`) dùng chung `keepAlive` (20 giây) + giao thức `ready` handshake cho SSE; còn `fetch-page-html` và `fetch-shopee-product` tận dụng cookie đăng nhập sẵn trên Chrome của người dùng.

### 8.2 Bảng Tham số Timeout Toàn Hệ thống

| Thành phần | Timeout | Ghi chú |
|---|---|---|
| Kiểm tra bảo mật (Client) | `4.000 ms` | Gọi song song Safe Browsing + Phishing |
| Google Safe Browsing API (Backend) | `1.4 giây` | Fail-closed nếu quá thời gian |
| Trích xuất nội dung tổng (Client) | `35.000 ms` | Bao gồm lấy trang + tách chữ + tóm tắt LLM |
| Fetch HTML qua trình duyệt (SW) | `8.000 ms` | Giới hạn kích thước HTML tải về tối đa `2 MB` |
| Fetch HTML phía Backend | `10 giây` | Giới hạn tối đa `5 MB`, retry tối đa 3 lần |
| Làm giàu Shopee API (Client) | `6.000 ms` | Chạy sau khi phát hiện `SPA_PARTIAL`, `JINA_PARTIAL` hoặc `PRICE_NOT_AVAILABLE` |
| Gọi LLM sinh văn bản (Backend) | `20 giây` | Hỗ trợ 8 provider; riêng Gemini có fallback chain giữa các model |
| Jina Reader Fallback (Backend) | `30 giây` (Bài viết) / `15 giây` (Sản phẩm) | Chạy khi trích xuất HTML tĩnh thất bại |
| RAG Streaming (Backend / Client) | `120 giây` (Backend) / `180.000 ms` (Client) | Giữ Service Worker thức mỗi `20 giây` |

### 8.3 Bảng Mã lỗi Chuẩn & Hành vi Xử lý

| Mã lỗi | Tầng phát sinh | Ý nghĩa & Hành vi trả về |
|---|---|---|
| `REQUEST_TIMEOUT` | Extension Services | Quá thời gian chờ phản hồi từ backend; hiển thị gợi ý mở trang hoặc thử lại. |
| `SOURCE_BOT_CHALLENGE` | Backend Extractor | Trang đích bật Cloudflare / CAPTCHA; chuyển gợi ý người dùng mở trang trực tiếp rồi bấm icon Extension. |
| `SOURCE_CONTENT_EMPTY` | Backend Extractor | Trang trả HTML rỗng / yêu cầu đăng nhập / cần JavaScript. |
| `SOURCE_TIMEOUT` / `SOURCE_UNAVAILABLE` | Backend Page Gateway | Trang đích phản hồi chậm (>10s) hoặc không kết nối được. |
| `CONTENT_NOT_FOUND` | Backend Extractor | Cả Trafilatura, Newspaper3k và Jina Reader đều không bóc được nội dung có nghĩa. |
| `TRANSCRIPT_DISABLED` / `NOT_FOUND` / `ERROR` / `NOT_AVAILABLE` | Backend Video Extractor | Video không có phụ đề; không đọc được nội dung nói (vì không dùng Deep Scan Audio), chuyển sang dự đoán metadata kèm cảnh báo hoặc báo thiếu dữ liệu. |
| `GEMINI_API_KEY_REQUIRED` | Backend / RAG / Routes | Thiếu API key trong request và trong cấu hình môi trường. |
| `RAG_DOCUMENT_EMPTY` / `RAG_QUESTION_EMPTY` | Backend RAG Service | Văn bản đầu vào hoặc câu hỏi rỗng sau khi chuẩn hóa. |
| `RAG_CONNECTION_CLOSED` / `RAG_STREAM_TIMEOUT` | Extension RAG Service | Ngắt port Service Worker trước khi xong hoặc quá hạn stream; kết thúc bóng chat với thông báo lỗi. |
