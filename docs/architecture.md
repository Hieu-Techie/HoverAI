# HoverAI — Tài liệu Kiến trúc Hệ thống

> **Phiên bản báo cáo:** 2.1.0  
> **Cập nhật:** 2026-11-18  
> **Phạm vi triển khai:** Module 1 (UI & Sự kiện) ✅ | Module 2 (Bảo mật Liên kết) ✅ | Module 3 (Trích xuất, Kiểm chứng Giật tít & Tóm tắt Nội dung — không bao gồm Deep Scan Audio) ✅ | Module 4 (Hỏi đáp Ngữ cảnh RAG) ✅ | Module 5 (Quản lý Tri thức & Dashboard Multi-Model BYOK) ✅

---

## 1. Tầm nhìn & Phân loại Kiến trúc Hệ thống

### 1.1 Định hướng hệ thống

**HoverAI** là một **trợ lý phân tích, kiểm chứng thông tin, tóm tắt và hỏi đáp liên kết web thông minh**, hoạt động theo mô hình **Privacy-First / Local-First** và **Multi-Provider BYOK (Bring Your Own Key)**:

- **Vận hành cục bộ (Local Execution):** Toàn bộ backend xử lý, mô hình embedding và cơ sở dữ liệu vector đều chạy trực tiếp trên máy người dùng (`127.0.0.1:8000`).
- **Không lưu trữ tập trung trên đám mây:** Không có máy chủ trung tâm, không tài khoản người dùng, không thu thập dữ liệu duyệt web.
- **Tri thức phi tập trung & Cô lập khóa API:** Lịch sử phân tích và cấu hình AI (hỗ trợ Gemini, OpenAI, Anthropic Claude, DeepSeek, Groq, OpenRouter, Ollama local hoặc Custom OpenAI-compatible) được lưu cục bộ trong `chrome.storage.local`. Chuỗi API key chỉ được đọc và gắn vào request bởi Background Service Worker, không lộ vào bộ nhớ tab web (Content Script).
- **Phân tích theo ngữ cảnh tức thời:** Người dùng giữ `Alt + Hover` vào bất kỳ liên kết nào để xem đánh giá an toàn, cảnh báo giật tít/đánh tráo khái niệm, bản tóm tắt tiếng Việt và hỏi đáp trực tiếp trên nội dung vừa trích xuất.

### 1.2 Kiến trúc của dự án thuộc loại kiến trúc nào?

Ở các góc độ thiết kế khác nhau, HoverAI kết hợp 3 mô hình kiến trúc chính:

| Góc độ | Mô hình Kiến trúc | Thể hiện thực tế trong HoverAI |
|---|---|---|
| **Kiến trúc triển khai (System Architecture)** | **Local Client–Server kết hợp Extension Proxy (Privacy-First)** | **Client** là Chrome Extension (Manifest V3) đóng vai trò giao diện hiển thị, lưu trữ tri thức cục bộ và **Service Worker Proxy** để vượt rào cản CORS/CSP đồng thời cô lập API key khỏi tab web; **Server** là FastAPI Backend chạy cục bộ trên máy người dùng, tích hợp Vector DB nội bộ và giao tiếp hai chiều với các nhà cung cấp AI / bảo mật bên ngoài hoặc Ollama cục bộ khi cần. |
| **Kiến trúc Backend (Application Architecture)** | **Kiến trúc Phân tầng (Layered Architecture) kết hợp API Gateway Pattern & Processing Pipeline** | Chia thành 4 tầng tách biệt: **HTTP Adapter Layer ↔ Schema Validation Layer ↔ Business Service Layer ↔ API Gateway Layer**, cùng **Configuration Layer** cắt ngang. Dữ liệu đi xuống để xử lý và đi ngược lên để trả JSON/SSE về Client. Mọi SDK/API ngoài (bao gồm cổng LLM đa nhà cung cấp) được cô lập hoàn toàn trong tầng Gateway; các bộ trích xuất vận hành theo chuỗi dự phòng (**Pipeline / Chain of Responsibility**). |
| **Kiến trúc Frontend (Extension Architecture)** | **Kiến trúc 3 lớp (Controller – View – Service) + Service Worker Proxy + Event-Driven** | Tách rạch ròi giữa **Base Layer** (hằng số, trạng thái & hàm thuần), **Service Layer** (giao tiếp Proxy & Storage), **View Layer** (cập nhật DOM hiển thị kết quả, giữ popup trong viewport) và **Controller Layer** (điều phối sự kiện hai chiều: nhận tương tác → gọi Service nhận kết quả → cập nhật View & lưu lịch sử). |

---

## 2. Kiến trúc Tổng thể Hệ thống

Sơ đồ dưới đây thể hiện đầy đủ **luồng yêu cầu đi vào (Request)** và **luồng dữ liệu/kết quả trả về (Response / SSE Stream / Local Storage)** giúp người dùng nhìn thấy đánh giá an toàn, bản tóm tắt, câu trả lời chat và lịch sử tri thức:

```mermaid
flowchart TD
    User(["Người dùng\n(Alt+Hover / Click Icon / Chat / Xem Lịch sử)"])

    subgraph Browser["Trình duyệt Chrome (Client)"]
        subgraph Extension["Chrome Extension (Manifest V3)"]
            direction TB
            subgraph FE_View["Lớp Giao diện (View Layer)"]
                PopupView["Khung Popup Nổi\n(Cuộn nội bộ, Tự giữ trong Viewport, Chat Streaming)"]
                ResultView["Bộ Hiển thị Kết quả\n(An toàn, Cảnh báo Giật tít, Tóm tắt, Lỗi)"]
            end

            subgraph FE_Ctrl["Lớp Điều phối (Controller Layer)"]
                InteractionCtrl["Bộ điều phối Tương tác\n(Phím kích hoạt Hover tùy chỉnh, Chờ Index RAG & Gửi Chat, Mở Lịch sử)"]
                AnalysisCtrl["Bộ điều phối Phân tích\n(Hover Link, Trang hiện tại, Làm giàu TMĐT & RAG)"]
            end

            subgraph FE_Svc["Lớp Dịch vụ (Service Layer)"]
                SecSvc["Dịch vụ Kiểm tra Bảo mật\n(Safe Browsing + Phishing)"]
                ContentSvc["Dịch vụ Trích xuất & Nạp RAG\n(Lấy nội dung + Auto-index Tiêu đề/Tóm tắt/Văn bản)"]
                EcomSvc["Dịch vụ Làm giàu Dữ liệu TMĐT\n(Truy vấn sản phẩm qua Cookie + Gọi tóm tắt bổ sung)"]
                StorageSvc["Dịch vụ Phiên & Trạng thái AI\n(Đọc/Ghi 100 phiên & Hỏi cờ Configured từ SW)"]
                RagChatSvc["Dịch vụ Hội thoại RAG Streaming\n(Long-lived Port + Ready Handshake)"]
            end

            subgraph FE_Base["Lớp Nền tảng (Base Layer)"]
                FEConfig["Cấu hình & Trạng thái Toàn cục\n(Hằng số, Timeout, Biến phiên, Phím kích hoạt Hover, Promise RAG)"]
                FEUtils["Tiện ích Xử lý URL & Định vị\n(Rút gọn URL, Clamp Viewport, Đối chiếu Phím kích hoạt, Nhận diện Site)"]
            end

            SWProxy["Service Worker Proxy\n(Whitelist 7 API, Gắn BYOK Key cô lập, Fetch với Cookie,\nLong-lived Port SSE, Mở Dashboard)"]
            Dashboard["Bảng điều khiển Tri thức (Options Dashboard)\n(Lịch sử, Tìm kiếm, Lọc, Xóa, Xuất JSON, Multi-Model BYOK, Phím Hover)"]
            LocalStore["Bộ nhớ Cục bộ Trình duyệt\n(chrome.storage.local)"]
        end
    end

    subgraph Backend["FastAPI Backend Cục bộ (127.0.0.1:8000)"]
        direction TB
        subgraph Routers["Tầng Tiếp nhận & Phản hồi HTTP (Routers)"]
            SecRouter["Cổng HTTP Bảo mật"]
            ContentRouter["Cổng HTTP Trích xuất Nội dung"]
            RagRouter["Cổng HTTP & SSE RAG"]
        end

        subgraph Schemas["Tầng Kiểm định Dữ liệu Vào/Ra (Schemas)"]
            CoreSchema["Lược đồ Chung\n(Health, Base Response)"]
            SecSchema["Lược đồ Bảo mật\n(URL Safety, Phishing)"]
            ContentSchema["Lược đồ Nội dung\n(Article, Product, Video)"]
            RagSchema["Lược đồ RAG\n(Add Document, Query, Ask)"]
        end

        subgraph Services["Tầng Nghiệp vụ (Business Services)"]
            subgraph SecDomain["Nghiệp vụ An ninh"]
                UrlSafetySvc["Dịch vụ Kiểm tra URL An toàn\n(TTL Cache 1 giờ, Fail-closed)"]
                PhishingSvc["Bộ Phát hiện Giả mạo Tên miền\n(So khớp Domain & Alias)"]
            end

            subgraph DispatchDomain["Nghiệp vụ Phân loại & Điều phối"]
                ClassifierSvc["Bộ Phân loại Nội dung\n(Video / Sản phẩm / Bài viết)"]
                DispatcherSvc["Bộ Điều phối Xử lý Trung tâm\n(Classify -> Extract -> Summarize)"]
            end

            subgraph ExtractDomain["Nghiệp vụ Trích xuất Nội dung"]
                ArticleExt["Bộ Trích xuất Bài viết\n(Trafilatura -> Newspaper3k -> Jina -> DOM Fallback)"]
                ProductExt["Bộ Trích xuất Sản phẩm\n(5 lớp HTML/Jina + Lọc tiêu đề sàn & URL Slug Shopee)"]
                VideoExt["Bộ Trích xuất Video\n(YouTube Transcript -> oEmbed -> OG)"]
            end

            subgraph AIProcessing["Nghiệp vụ Tóm tắt & Kiểm chứng AI"]
                ArticleSum["Bộ Tóm tắt & Kiểm chứng Bài viết\n(Tóm tắt + Phát hiện Giật tít / Đánh tráo khái niệm)"]
                ProductSum["Bộ Tóm tắt Sản phẩm"]
                VideoSum["Bộ Tóm tắt Video\n(Từ Phụ đề / Dự đoán Metadata)"]
                PromptMgr["Kho Mẫu Prompt & Heuristic Giật tít"]
                RespParser["Bộ Phân tích Phản hồi AI Tập trung\n(Tách Marker, Cảnh báo & Bullet -, *, •)"]
            end

            subgraph RagDomain["Nghiệp vụ Hỏi đáp Ngữ cảnh (RAG)"]
                ChunkerSvc["Bộ Phân mảnh Văn bản\n(512 token, Overlap 10 phần trăm)"]
                RagPipeline["Bộ Điều phối RAG\n(Index, Semantic Retrieval, Stream Answer)"]
            end
        end

        subgraph ConfigLayer["Tầng Cấu hình Tập trung"]
            SettingsMgr["Trình Quản lý Cấu hình\n(Pydantic Settings đọc từ Biến môi trường)"]
        end

        subgraph Gateways["Tầng Cổng Kết nối Ngoài (API Gateways)"]
            GeminiGW["Cổng LLM Đa nhà cung cấp\n(Gemini, OpenAI, Claude, DeepSeek, Groq, OpenRouter, Ollama)"]
            SafeGW["Cổng Google Safe Browsing"]
            ReaderGW["Cổng Jina Reader\n(Render SPA thành Markdown)"]
            TranscriptGW["Cổng YouTube Transcript"]
            PageGW["Cổng Tải Trang HTML"]
            VideoMetaGW["Cổng Metadata Video\n(oEmbed & OpenGraph)"]
            EmbedGW["Cổng Mô hình Embedding Cục bộ\n(Lazy Load Thread-safe)"]
            ChromaGW["Cổng Kho Vector Cục bộ\n(ChromaDB Persistent Client)"]
        end

        VectorDB["Kho Dữ liệu Vector Cục bộ\n(ChromaDB trên ổ đĩa)"]
    end

    subgraph External["Dịch vụ Bên ngoài & AI"]
        SafeBrowsingAPI["Google Safe Browsing API v4"]
        GeminiAPI["Nhà cung cấp LLM\n(Gemini, OpenAI, Claude, DeepSeek, Groq, OpenRouter, Ollama)"]
        JinaAPI["Jina Reader Service"]
        YouTubeAPI["YouTube Transcript Service"]
        PublicWeb["Trang Web Công khai & API oEmbed"]
        LocalEmbedModel["Mô hình Embedding Cục bộ\n(all-MiniLM-L6-v2)"]
    end

    %% User <-> Extension UI & Controllers (2 chiều: thao tác & hiển thị kết quả)
    User -->|"1. Alt+Hover / Nhấn Icon / Gửi câu hỏi"| InteractionCtrl
    InteractionCtrl -->|"2. Điều phối phân tích"| AnalysisCtrl
    AnalysisCtrl -->|"3. Trả kết quả An toàn & Tóm tắt"| ResultView
    InteractionCtrl -->|"4. Đẩy từng token trả lời Chat"| ResultView
    ResultView -->|"5. Cập nhật DOM"| PopupView
    PopupView -->|"6. Hiển thị An toàn, Tóm tắt & Chat"| User
    InteractionCtrl -->|"Nhấn Lịch sử -> Mở tab"| SWProxy
    SWProxy -->|"Mở trang quản trị"| Dashboard
    User <-->|"Xem, Tìm kiếm, Lọc, Xóa, Xuất JSON, API Key"| Dashboard

    %% Controller <-> Service (2 chiều: gọi & nhận dữ liệu trả về)
    AnalysisCtrl <-->|"Kiểm tra bảo mật"| SecSvc
    AnalysisCtrl <-->|"Trích xuất & Nạp RAG"| ContentSvc
    AnalysisCtrl <-->|"Làm giàu TMĐT"| EcomSvc
    AnalysisCtrl <-->|"Lưu & đọc metadata phiên"| StorageSvc
    InteractionCtrl <-->|"Gửi câu hỏi / Nhận token SSE"| RagChatSvc

    %% Storage <-> LocalStore & SWProxy (2 chiều — Key cô lập tại SW & Dashboard)
    StorageSvc <-->|"Upsert / Đọc phiên"| LocalStore
    StorageSvc <-->|"Hỏi cờ đã cấu hình AI (không nhận Key)"| SWProxy
    SWProxy <-->|"Đọc cấu hình & API Key khi gửi Request"| LocalStore
    Dashboard <-->|"Đọc / Tìm / Xóa phiên & Lưu Cấu hình Multi-Model"| LocalStore

    %% Base Layer cung cấp config & utils
    FEConfig -.-> FE_Svc & FE_View & FE_Ctrl
    FEUtils -.-> FE_Ctrl

    %% Services <-> Service Worker Proxy <-> Backend (2 chiều: Request đi & Response/SSE về)
    SecSvc & ContentSvc & EcomSvc <-->|"Short Message: Request / JSON Response"| SWProxy
    RagChatSvc <-->|"Long-lived Port: Câu hỏi / SSE Tokens"| SWProxy
    SWProxy <-->|"Fetch với Cookie trình duyệt"| PublicWeb
    SWProxy <-->|"HTTP POST Request / JSON & SSE Response"| Routers

    %% Backend: Routers <-> Schemas <-> Services (2 chiều)
    Routers <-->|"Validate Input / Serialize Output"| Schemas
    SecRouter <-->|"Kiểm tra URL & Phishing"| SecDomain
    ContentRouter <-->|"Điều phối & Trả nội dung tóm tắt"| DispatcherSvc
    RagRouter <-->|"Nạp / Truy vấn / Stream câu trả lời"| RagPipeline

    %% Services nội bộ (2 chiều)
    DispatcherSvc <--> ClassifierSvc
    DispatcherSvc <--> ExtractDomain
    DispatcherSvc <--> AIProcessing
    AIProcessing <--> PromptMgr
    AIProcessing <--> RespParser
    RagPipeline <--> ChunkerSvc

    %% Services <-> Gateways (2 chiều: gửi yêu cầu & nhận dữ liệu/stream)
    UrlSafetySvc <--> SafeGW
    ArticleExt <--> PageGW & ReaderGW
    ProductExt <--> PageGW & ReaderGW
    VideoExt <--> TranscriptGW & VideoMetaGW
    ArticleSum & ProductSum & VideoSum & RagPipeline <-->|"Prompt / Văn bản & Token Stream"| GeminiGW
    RagPipeline <-->|"Văn bản / Vectors"| EmbedGW
    RagPipeline <-->|"Upsert & Query / Top-3 Chunks"| ChromaGW

    %% Gateways <-> External / VectorDB (2 chiều)
    SafeGW <-->|"Check URL / Kết quả đe dọa"| SafeBrowsingAPI
    GeminiGW <-->|"Request / Response & Stream"| GeminiAPI
    ReaderGW <-->|"URL / Markdown"| JinaAPI
    TranscriptGW <-->|"Video ID / Phụ đề"| YouTubeAPI
    PageGW & VideoMetaGW <-->|"HTTP GET / HTML & oEmbed"| PublicWeb
    EmbedGW <-->|"Encode / Vector 384 chiều"| LocalEmbedModel
    ChromaGW <-->|"Lưu & Truy xuất Vector"| VectorDB

    %% Config across backend
    SettingsMgr -.-> Routers & Services & Gateways
```

---

## 3. Kiến trúc Phân tầng Backend

Backend áp dụng **Kiến trúc Phân tầng 4 lớp (Layered Architecture)** kết hợp **API Gateway Pattern** và **Cross-cutting Configuration**, trong đó **luồng dữ liệu đi xuống để xử lý và đi ngược lên để trả kết quả**:

```mermaid
flowchart LR
    Client(["Service Worker Proxy\n(Chrome Extension)"])

    subgraph L1["Tầng 1: Tiếp nhận & Phản hồi HTTP (Routers)"]
        RSec["Bảo mật URL & Phishing"]
        RCon["Trích xuất & Tóm tắt Nội dung"]
        RRag["Nạp tài liệu, Truy vấn & Streaming RAG"]
    end

    subgraph L2["Tầng 2: Kiểm định Dữ liệu (Schemas)"]
        SBase["Lược đồ Cơ sở"]
        SSec["Lược đồ Bảo mật"]
        SCon["Lược đồ Nội dung / Sản phẩm / Video"]
        SRag["Lược đồ RAG"]
    end

    subgraph L3["Tầng 3: Logic Nghiệp vụ (Services)"]
        B1["An ninh Mạng\n(Safe Browsing Cache & Anti-phishing)"]
        B2["Phân loại & Điều phối Nội dung"]
        B3["Trích xuất Đa nguồn\n(Bài viết 4 tầng / Sản phẩm + Slug / Video)"]
        B4["Tóm tắt AI, Kiểm chứng Giật tít, Kho Prompt & Parser"]
        B5["Hỏi đáp RAG\n(Phân mảnh, Truy xuất, Điều phối Stream)"]
    end

    subgraph L4["Tầng 4: Giao tiếp Ngoài (API Gateways)"]
        G1["Cổng LLM Đa nhà cung cấp (Text + Stream + Fallback Gemini)"]
        G2["Cổng Safe Browsing API"]
        G3["Cổng Tải HTML & Jina Reader"]
        G4["Cổng Transcript & Metadata Video"]
        G5["Cổng Embedding & Vector Store"]
    end

    subgraph Ext["Bên ngoài & Lưu trữ Cục bộ"]
        ExtCloud["External APIs & Web\n(LLM Providers, Safe Browsing, Jina, YouTube, Web)"]
        ExtLocal["Local AI & Vector DB\n(all-MiniLM-L6-v2, ChromaDB, Ollama nếu bật)"]
    end

    subgraph LC["Tầng Xuyên suốt (Configuration)"]
        CFG["Trình Quản lý Cấu hình Tập trung\n(Multi-LLM, Extraction, Safety, RAG, Server)"]
    end

    %% Luồng đi vào -> xử lý -> đi ra
    Client -->|"HTTP Request"| L1
    L1 -->|"1. Validate đầu vào"| L2
    L2 -->|"2. Ủy quyền xử lý"| L3
    L3 -->|"3. Gọi API / SDK ngoài"| L4
    L4 <-->|"4. Truy vấn & Nhận dữ liệu thô"| Ext

    L4 -->|"5. Trả dữ liệu / Token stream"| L3
    L3 -->|"6. Trả kết quả đã xử lý"| L2
    L2 -->|"7. Serialize JSON / SSE"| L1
    L1 -->|"8. HTTP JSON / SSE Response"| Client

    CFG -.->|"Cung cấp tham số"| L1 & L3 & L4
```

### Nguyên tắc phân tách trách nhiệm Backend

1. **Tầng Tiếp nhận & Phản hồi HTTP (Routers):** Chỉ làm 3 việc: nhận và kiểm tra hợp lệ đầu vào thông qua Schemas → gọi Service tương ứng → nhận kết quả (hoặc bắt lỗi để ánh xạ mã HTTP `400`, `422`, `500`, `502` / SSE event `error`) trả về cho Extension.
2. **Tầng Kiểm định Dữ liệu (Schemas):** Bảo đảm type safety hai chiều (Request validation vào và Response serialization ra) dựa trên Pydantic.
3. **Tầng Nghiệp vụ (Services):** Độc lập với giao thức HTTP, nhận dữ liệu đầu vào → gọi các cổng Gateway → nhận dữ liệu thô → parse/tóm tắt/truy xuất ngữ cảnh → trả cấu trúc dữ liệu chuẩn lên tầng trên.
4. **Tầng Cổng Kết nối Ngoài (API Gateways):** Điểm duy nhất trong toàn backend giao tiếp với dịch vụ ngoài và ChromaDB, đảm bảo dữ liệu đi ra và kết quả trả về đều được chuẩn hóa trước khi đưa lên Service.
5. **Tầng Cấu hình Tập trung:** Mọi hằng số (timeout, giới hạn ký tự, kích thước chunk, tên model) đều được đọc từ biến môi trường thông qua Pydantic Settings.

---

## 4. Kiến trúc Frontend (Chrome Extension Manifest V3)

### 4.1 Phân tầng 3 lớp phía Client & Luồng hiển thị tới Người dùng

```mermaid
flowchart TD
    User(["Người dùng\n(Xem Popup & Trang Lịch sử)"])

    subgraph Base["Lớp Nền tảng (Base Layer)"]
        Cfg["Cấu hình & Trạng thái Toàn cục\n(Timeouts, Giới hạn, Trạng thái Phím Hover/Chat/RAG)"]
        Utl["Tiện ích Thuần túy\n(Rút gọn URL, Clamp Viewport, Đối chiếu Phím kích hoạt, Nhận diện Site)"]
    end

    subgraph Ctrl["Lớp Điều phối (Controller Layer)"]
        ICtrl["Bộ điều phối Tương tác\n(Phím kích hoạt Hover đa nền tảng, Chờ RAG Index, Gửi Chat)"]
        ACtrl["Bộ điều phối Phân tích\n(Hover Link, Trang hiện tại, Enrich Shopee)"]
    end

    subgraph View["Lớp Giao diện (View Layer)"]
        RView["Bộ Hiển thị Kết quả Chi tiết\n(An toàn, Giật tít, Bài viết, Sản phẩm, Video, Lỗi)"]
        PView["Khung Popup & Trạng thái Chung\n(Cuộn nội bộ, Giữ trong Viewport, Bóng chat Streaming)"]
    end

    subgraph Svc["Lớp Dịch vụ (Service Layer)"]
        BSvc["Dịch vụ Gọi API Bảo mật"]
        PSvc["Dịch vụ Lấy Nội dung & Nạp RAG"]
        SSvc["Dịch vụ TMĐT Shopee & Tóm tắt Bổ sung"]
        StSvc["Dịch vụ Phiên & Trạng thái AI\n(Chỉ lấy cờ Configured, không giữ Key)"]
        RSvc["Dịch vụ Hội thoại RAG Streaming"]
    end

    SW["Background Service Worker\n(API Proxy, Gắn BYOK Key cô lập, Cookie Bridge, SSE Port)"]
    BE["FastAPI Backend Cục bộ"]
    LS["Bộ nhớ Cục bộ Trình duyệt\n(chrome.storage.local)"]
    Dash["Trang Bảng điều khiển Độc lập\n(Options Dashboard — Lịch sử & Multi-Model BYOK)"]

    %% Tương tác 2 chiều với Người dùng
    User -->|"Phím kích hoạt (mặc định Alt) + Hover / Nhấn Icon / Chat"| ICtrl
    ICtrl --> ACtrl
    PView -->|"Hiển thị An toàn, Tóm tắt, Chat Stream"| User
    User <-->|"Xem, Tìm kiếm, Lọc, Xóa, Xuất JSON, Cấu hình AI & Phím Hover"| Dash

    %% Controller <-> Services (2 chiều)
    ACtrl <-->|"Gửi URL/HTML & Nhận kết quả phân tích"| BSvc & PSvc & SSvc
    ACtrl <-->|"Lưu & cập nhật phiên"| StSvc
    ICtrl <-->|"Gửi câu hỏi & Nhận token trả lời"| RSvc

    %% Controller -> View (đổ kết quả lên UI)
    ACtrl -->|"Đổ dữ liệu Bảo mật & Tóm tắt"| RView
    ICtrl -->|"Đổ bóng chat & token Streaming"| PView
    RView -->|"Cập nhật DOM & Căn chỉnh Viewport"| PView

    %% Services <-> Service Worker <-> Backend (2 chiều)
    BSvc & PSvc & SSvc <-->|"Message: Request đi & JSON trả về"| SW
    StSvc <-->|"Kiểm tra trạng thái đã cấu hình AI"| SW
    RSvc <-->|"Long-lived Port: Câu hỏi đi & Token SSE về"| SW
    SW <-->|"Đọc cấu hình & API Key BYOK"| LS
    SW <-->|"HTTP POST / SSE Stream"| BE

    %% Lưu trữ & Dashboard
    StSvc <-->|"Đọc / Ghi danh sách phiên"| LS
    Dash <-->|"Đọc / Tìm / Xóa phiên, Lưu Multi-Model BYOK & Phím Hover"| LS
    LS -.->|"Đồng bộ phím kích hoạt tức thời (storage onChanged)"| ICtrl
    ICtrl -->|"Bấm Lịch sử -> Yêu cầu mở tab"| SW -->|"Mở Options Page"| Dash

    Cfg -.-> Svc & View & Ctrl
    Utl -.-> Ctrl
```

**Phân tách trách nhiệm Frontend:**
- **Base Layer:** Chứa hằng số cấu hình và các hàm thuần túy không chạm DOM hay gọi mạng.
- **Service Layer:** Gửi yêu cầu tới Service Worker hoặc bộ nhớ cục bộ, **nhận và chuẩn hóa kết quả trả về** qua Promise/Callback cho Controller.
- **View Layer:** Nhận dữ liệu đã xử lý từ Controller để vẽ kết quả an toàn, tóm tắt bài viết/sản phẩm/video, và từng token chat lên DOM cho người dùng xem.
- **Controller Layer:** Điều phối hai chiều — nhận hành động người dùng, gọi Service lấy kết quả (kiểm tra `analysisSequence` chống lỗi lệch phiên), truyền kết quả sang View để render, đồng thời gọi Service lưu lịch sử và nạp RAG.

### 4.2 Cơ chế Service Worker Proxy (Giao tiếp Hai chiều vượt CORS & CSP)

Trong trình duyệt, Content Script chạy trong origin của trang web nên bị **CORS** và **CSP** chặn gọi `127.0.0.1:8000` hoặc gửi cookie đăng nhập. Service Worker đứng giữa xử lý hai chiều cho cả Request đi và Response/SSE quay về:

```mermaid
flowchart TD
    CS["Content Script\n(Trên trang web bất kỳ — không giữ API Key)"]
    SWSTORE["Bộ nhớ Cục bộ Trình duyệt\n(chrome.storage.local)"]
    BE["FastAPI Backend Cục bộ\n(127.0.0.1:8000)"]
    WEB["Website Công khai & API TMĐT"]

    %% Kênh 0: Kiểm tra trạng thái cấu hình AI
    CS <-->|"0. Hỏi cờ trạng thái (hoverai-get-llm-status)\nTrả boolean configured (không trả Key)"| SWSTORE

    %% Kênh 1: API Request qua Whitelist (7 endpoints)
    CS -->|"1a. Short Message (hoverai-api-request)"| WL{"Kiểm tra Whitelist 7 API?\n- check-url-safety, check-phishing\n- extract-content, extract-content-from-html\n- extract-product, summarize-from-metadata\n- rag/add-documents"}
    WL -->|"Hợp lệ"| INJECT["Tự đính kèm API Key, Provider, Model,\nBase URL nếu thuộc nhóm cần BYOK"]
    INJECT -->|"Chuyển tiếp HTTP POST"| BE
    SWSTORE -.->|"Đọc Key & Model"| INJECT
    WL -->|"Không hợp lệ"| DENY["Trả lỗi từ chối về Content Script"]
    BE -->|"Trả JSON Response"| INJECT
    INJECT -->|"1b. sendResponse({ok, data/error})"| CS

    %% Kênh 2: Browser Fetch với Cookie
    CS -->|"2a. Short Message (fetch-page-html / fetch-shopee-product)"| COOKIE["Fetch bằng Cookie trình duyệt\n(Giới hạn 2 MB, Timeout 8s)"]
    COOKIE -->|"Gửi Request kèm Cookie"| WEB
    WEB -->|"Trả HTML / JSON sản phẩm"| COOKIE
    COOKIE -->|"2b. sendResponse({ok, html/data})"| CS

    %% Kênh 3: Long-lived Port SSE RAG Chat
    CS <-->|"3a. Mở Port hoverai-rag-chat\n& Ready Handshake"| HANDSHAKE["Keepalive 20s + Tự đính kèm BYOK Key/Model\nGửi 'ready' rồi nhận câu hỏi"]
    SWSTORE -.->|"Đọc Key & Model"| HANDSHAKE
    HANDSHAKE -->|"3b. POST /api/rag/ask"| BE
    BE -->|"3c. SSE Stream (token / done / error)"| HANDSHAKE
    HANDSHAKE -->|"3d. port.postMessage(rag-event)"| CS
```

---

## 5. Các Pipeline Xử lý Nội dung (Module 3)

### 5.1 Phân loại Loại nội dung

```mermaid
flowchart TD
    URL["URL đầu vào"] --> CHECK_V{"Thuộc danh sách Video Host\nhoặc đuôi tệp Video?"}
    CHECK_V -->|"Đúng"| VIDEO["Loại: VIDEO"]
    CHECK_V -->|"Sai"| CHECK_P1{"Path chứa dấu hiệu\nSản phẩm phổ biến?"}
    CHECK_P1 -->|"Đúng"| PROD["Loại: PRODUCT"]
    CHECK_P1 -->|"Sai"| CHECK_EC{"Domain TMĐT đã biết\nvà Path dạng sản phẩm?"}
    CHECK_EC -->|"Đúng"| PROD
    CHECK_EC -->|"Sai"| CHECK_SD{"HTML có dữ liệu cấu trúc\nSchema Product / og:type=product?"}
    CHECK_SD -->|"Đúng"| PROD
    CHECK_SD -->|"Sai"| ART["Mặc định: ARTICLE (Bài viết)"]
```

### 5.2 Pipeline Xử lý Bài viết

```mermaid
flowchart TD
    IN["URL hoặc HTML đã render"] --> SRC{"Nguồn đầu vào?"}
    SRC -->|"Chỉ có URL"| FETCH["Tải HTML qua HTTP Gateway\n(Tối đa 5 MB, Timeout 10 giây, Retry tối đa 3 lần)"]
    SRC -->|"HTML từ Extension"| BOT{"Phát hiện Bot Challenge\nhoặc trang rỗng?"}
    FETCH -->|"Lỗi tải / Challenge"| JINA
    FETCH -->|"HTML hợp lệ"| BOT
    BOT -->|"Có"| JINA
    BOT -->|"Không"| TRAF["Bộ trích xuất chính: Trafilatura\n(Loại menu, footer, quảng cáo)"]
    TRAF -->|"< 80 ký tự hoặc rỗng"| NEWS["Dự phòng 1: Newspaper3k\n(Hoặc bóc thẻ article / main)"]
    TRAF -->|"Đạt"| QUAL{"Kiểm tra chất lượng\n(Tỷ lệ text / navigation)"}
    NEWS -->|"Đạt"| QUAL
    NEWS -->|"Thất bại"| JINA
    QUAL -->|"Chất lượng thấp"| JINA["Dự phòng 2: Jina Reader Gateway\n(Render JS thành Markdown)"]
    QUAL -->|"Đạt"| SUM["Bộ Tóm tắt & Kiểm chứng Bài viết (Multi-Provider LLM)\nChuẩn hóa tiêu đề + Cảnh báo Giật tít/Đánh tráo khái niệm + 3 ý chính"]
    JINA -->|"Thành công"| SUM
    JINA -->|"Thất bại"| DOMFB["Dự phòng 3: Bóc văn bản DOM hiển thị\n(Hỗ trợ dashboard/trang không chuẩn thẻ article)"]
    DOMFB -->|"Đạt >= 80 ký tự"| SUM
    DOMFB -->|"Thất bại"| ERR["Trả lỗi CONTENT_NOT_FOUND về Frontend"]
    SUM --> OUT["Trả kết quả Bài viết về Popup & Lưu phiên\n(title, text, summary, metadata với cờ clickbait)"]
```

### 5.3 Pipeline Xử lý Sản phẩm (5 Lớp + Làm giàu qua Trình duyệt)

```mermaid
flowchart TD
    HTML["HTML trang sản phẩm"] --> L1["Lớp 1: JSON-LD (Schema.org Product/Offer)"]
    L1 -->|"Bổ sung trường thiếu"| L2["Lớp 2: Open Graph & Meta Commerce\n(Lọc bỏ tiêu đề trang chủ/đăng nhập sàn)"]
    L2 -->|"Bổ sung trường thiếu"| L3["Lớp 3: HTML Microdata (itemprop)"]
    L3 -->|"Bổ sung trường thiếu"| L4["Lớp 4: H1 / Title Fallback + Giải mã URL Slug Shopee\n(Dùng URL đích sau redirect với link rút gọn)"]
    L4 -->|"Vẫn thiếu tên sản phẩm (SPA)"| L5["Lớp 5: Jina Reader Gateway\n(Render JavaScript lấy tên & mô tả)"]

    L4 -->|"Đủ tên cơ bản"| SUM["Bộ Tóm tắt Sản phẩm (Multi-Provider LLM)\nChuẩn hóa tên + 3 điểm nổi bật"]
    L5 --> SUM
    SUM --> NOTE["Gắn nhãn chất lượng trích xuất\n(OK / PRICE_NOT_AVAILABLE / JINA_PARTIAL / SPA_PARTIAL)"]
    NOTE --> SPA{"Shopee thiếu giá hoặc SPA\n& bóc được ID sản phẩm?"}
    SPA -->|"Đúng"| ECOM["Extension gọi API nội bộ Shopee bằng Cookie\n(Bắt cả dạng -i.shop.item và /product/shop/item)"]
    SPA -->|"Sai"| DONE["Trả về Popup hiển thị Card Sản phẩm, Lưu phiên & Nạp RAG"]
    ECOM -->|"Cập nhật giá, đánh giá, ảnh\n(+ Gọi tóm tắt bổ sung nếu thiếu Summary)"| DONE
```

### 5.4 Pipeline Xử lý Video (Không sử dụng Deep Scan Audio)

```mermaid
flowchart TD
    URL["URL Video"] --> YT{"Thuộc nền tảng YouTube?"}
    YT -->|"Đúng"| TRANS["Truy vấn YouTube Transcript API\n(Ưu tiên tiếng Việt -> Tiếng Anh -> Ngôn ngữ sẵn có)\n+ Song song gọi YouTube oEmbed"]
    YT -->|"Sai (TikTok, Vimeo, Facebook...)"| META["Lấy Metadata Video\n(oEmbed API -> OpenGraph HTML -> Tên tệp URL)"]

    TRANS -->|"Có phụ đề"| REAL["Có nội dung thực (is_prediction = false)\nTóm tắt chính xác từ Transcript\n-> Trả về Popup + Cho phép nạp RAG Hỏi đáp"]
    TRANS -->|"Tắt / Không có / Lỗi phụ đề"| NO_SUB["Không đọc được nội dung thực của video\n(Deep Scan Audio tạm dừng để phát triển sau)"]
    META --> NO_SUB

    NO_SUB --> HAS_META{"Lấy được Mô tả (>30 ký tự)\nhoặc Tiêu đề video?"}
    HAS_META -->|"Có mô tả / tiêu đề"| PRED["Tóm tắt dự đoán từ Metadata (is_prediction = true)\n-> Trả về Popup kèm cảnh báo chỉ mang tính tham khảo"]
    HAS_META -->|"Không có dữ liệu"| EMPTY["Trả thông báo không thể lấy nội dung video về Popup"]
```

> **Ghi chú phạm vi báo cáo:** Với các video không có phụ đề (tắt phụ đề hoặc nền tảng như TikTok/Facebook/Vimeo không cung cấp transcript công khai), hệ thống hiện **không tải và phân tích luồng âm thanh** (chức năng Deep Scan Audio được tách ra khỏi bản báo cáo để hoàn thiện ở giai đoạn sau). Trong trường hợp này, hệ thống chỉ trích xuất metadata bề mặt nếu có và trả thông báo/cảnh báo dự đoán rõ ràng lên giao diện Popup.

---

## 6. Kiến trúc RAG & Hội thoại Thời gian thực (Module 4)

Sơ đồ dưới đây thể hiện cả **chiều nạp tri thức vào Vector DB** và **chiều truy xuất ngược ngữ cảnh + stream câu trả lời về cho người dùng**:

```mermaid
flowchart TD
    subgraph Ingest["1. Luồng Nạp Tri thức (Auto-Index sau mỗi lần trích xuất)"]
        TEXT["Văn bản hợp nhất\n(Tiêu đề + Bản tóm tắt AI + Nội dung gốc)"] --> CHK["Bộ Phân mảnh Văn bản\n(Tối đa 512 token/chunk, Overlap 51 token)"]
        CHK --> EMB["Mô hình Embedding Cục bộ\n(all-MiniLM-L6-v2, Vector 384 chiều)"]
        EMB -->|"Ghi / Upsert"| VDB["ChromaDB Vector Store Cục bộ"]
    end

    subgraph Query["2. Luồng Hỏi đáp & Streaming Thời gian thực (2 chiều)"]
        USER(["Người dùng xem câu trả lời trực tiếp"])
        CHAT["Khung Chat trên Popup\n(Chờ xong tiến trình Index đang chạy nếu có)"]
        PORT["Service Worker Long-lived Port\n(Keepalive 20s + Ready Handshake + Gắn BYOK Key)"]
        API["Bộ Điều phối RAG Backend"]
        QEMB["Embedding Câu hỏi\n(all-MiniLM-L6-v2)"]
        GM["Cổng LLM Đa nhà cung cấp\n(Gemini, OpenAI, Claude, DeepSeek, Groq, Ollama...)"]

        USER -->|"Nhập câu hỏi"| CHAT
        CHAT -->|"Chờ Index xong -> Mở Port + Nhận 'ready' -> Gửi câu hỏi"| PORT
        PORT -->|"POST /api/rag/ask"| API
        API -->|"Chuyển câu hỏi thành vector"| QEMB
        QEMB -->|"Truy vấn Top-3 chunks theo URL"| VDB
        VDB -->|"Trả về các đoạn ngữ cảnh liên quan"| API
        API -->|"Gửi Prompt có căn cứ + Context"| GM
        GM -->|"Stream từng token câu trả lời"| API
        API -->|"Đẩy SSE Events (token / done / error)"| PORT
        PORT -->|"Chuyển tiếp từng token về UI"| CHAT
        CHAT -->|"Hiển thị câu trả lời theo thời gian thực"| USER
    end
```

---

## 7. Kiến trúc Quản lý Tri thức & Bảo mật (Module 5 & Module 2)

### 7.1 Lưu trữ Phi tập trung & Dashboard (Module 5)

```mermaid
flowchart LR
    USER(["Người dùng"])
    POPUP["Popup Nổi\n(Hiển thị kết quả + Nút Lịch sử)"]
    CTRL["Bộ điều phối Phân tích"]
    STORE["Dịch vụ Lưu trữ Phiên\n(Hàng đợi ghi tuần tự, Giới hạn 100 phiên)"]
    LS["Bộ nhớ Cục bộ Trình duyệt\n(chrome.storage.local)"]
    DASH["Bảng điều khiển Dashboard\n(Trang Options Độc lập)"]
    JSON["Tệp sao lưu JSON"]

    CTRL -->|"1. Hiển thị trên Popup"| POPUP -->|"Xem kết quả tức thời"| USER
    CTRL <-->|"2. Tự động lưu / Upsert theo URL"| STORE <-->|"Đọc & Ghi mảng phiên"| LS
    USER -->|"3. Nhấn nút Lịch sử -> Mở Dashboard"| DASH
    DASH <-->|"4. Đọc, Tìm kiếm, Lọc, Xóa & Lưu Multi-Model BYOK"| LS
    DASH -->|"5. Hiển thị danh sách phiên cho người dùng"| USER
    DASH -->|"6. Xuất dữ liệu"| JSON -->|"Tải về máy"| USER
```

### 7.2 Kiểm tra Bảo mật & Chống Lừa đảo (Module 2)

```mermaid
flowchart TD
    REQ["URL + Anchor Text từ Extension"] --> PAR["Chạy song song 2 dịch vụ"]
    PAR --> SB["Kiểm tra Mã độc (Safe Browsing)"]
    PAR --> PH["Phát hiện Ngụy trang Tên miền (Anti-Phishing)"]

    SB --> CACHE{"Có trong TTL Cache\n(1000 URL, TTL 1 giờ)?"}
    CACHE -->|"Hit"| SB_OUT["Trả kết quả đã lưu"]
    CACHE -->|"Miss"| SB_API["Gọi Google Safe Browsing API v4\n(Timeout 1.4 giây)"]
    SB_API -->|"Kết quả an toàn / nguy hiểm"| STORE_C["Lưu vào Cache"] --> SB_OUT
    SB_API -->|"Lỗi / Timeout / Thiếu key"| SB_FAIL["Fail-closed: Không thể xác minh"]

    PH --> PH_CHK["Chuẩn hóa tên miền & Alias\nSo khớp Domain hiển thị vs Domain đích"] --> PH_OUT["Kết quả kiểm tra giả mạo"]

    SB_OUT & SB_FAIL & PH_OUT --> RET["Trả JSON Security Result về Extension -> Cập nhật Header Popup"]
```

---

## 8. Tham chiếu API Endpoints (Phạm vi Báo cáo)

| Phương thức | Endpoint | Nhiệm vụ | Module |
|---|---|---|---|
| `GET` | `/` | Kiểm tra trạng thái sống cơ bản của máy chủ | Core |
| `GET` | `/api/health` | Trả thông tin dịch vụ, phiên bản và môi trường vận hành | Core |
| `POST` | `/api/check-url-safety` | Kiểm tra URL độc hại qua Google Safe Browsing API v4 | FR2.1 |
| `POST` | `/api/check-phishing` | Phát hiện liên kết ngụy trang qua đối chiếu domain hiển thị và domain đích | FR2.2 |
| `POST` | `/api/extract-content` | Phân loại URL tự động, backend tải dữ liệu, trích xuất và tóm tắt AI | FR3.1–FR3.3 |
| `POST` | `/api/extract-content-from-html` | Phân loại và trích xuất từ HTML đã được trình duyệt render sẵn | FR3.1–FR3.3 |
| `POST` | `/api/extract-product` | Endpoint trích xuất chuyên biệt dành riêng cho trang sản phẩm | FR3.2 |
| `POST` | `/api/summarize-from-metadata` | Tóm tắt dự đoán từ tiêu đề/mô tả video kèm cảnh báo clickbait | FR3.4 |
| `POST` | `/api/rag/add-documents` | Phân mảnh, tạo embedding và lưu tài liệu vào ChromaDB | FR4.1 |
| `POST` | `/api/rag/query` | Tìm kiếm ngữ nghĩa trả về top-3 đoạn văn bản kèm điểm tương đồng | FR4.2 |
| `POST` | `/api/rag/ask` | Truy xuất ngữ cảnh và trả lời câu hỏi dạng SSE streaming thời gian thực | FR4.3 |

---

## 9. Công nghệ & Kiến trúc Triển khai

### 9.1 Kiến trúc Triển khai

```mermaid
flowchart LR
    subgraph LocalMachine["Máy Người Dùng (100 phần trăm Local)"]
        USER(["Người dùng"])
        CHROME["Trình duyệt Chrome\n(Extension MV3 + Popup + Dashboard + Storage Cục bộ)"]
        BACKEND["Máy chủ FastAPI Cục bộ\n(127.0.0.1:8000)"]
        EMBED["Mô hình Embedding Cục bộ\n(all-MiniLM-L6-v2)"]
        VDB["Kho Vector ChromaDB\n(Lưu trên ổ đĩa cục bộ)"]
    end

    subgraph CloudServices["Dịch vụ Bên ngoài (HTTPS)"]
        SB["Google Safe Browsing API v4"]
        GM["Các Nhà cung cấp LLM Ngoài\n(Gemini, OpenAI, Anthropic, DeepSeek, Groq, OpenRouter)"]
        JN["Jina Reader API"]
        YT["YouTube Transcript & oEmbed"]
        WEB["Các Website Công khai"]
    end

    USER <-->|"Thao tác & Xem kết quả trực tiếp"| CHROME
    CHROME <-->|"HTTP POST / JSON & SSE Stream"| BACKEND
    CHROME <-->|"Fetch HTML/API với Cookie trình duyệt"| WEB
    BACKEND <-->|"Encode / Vectors"| EMBED
    BACKEND <-->|"Upsert / Query Chunks"| VDB
    BACKEND <-->|"HTTPS Request & Response"| SB
    BACKEND <-->|"HTTPS Request & Stream (hoặc Ollama Local)"| GM
    BACKEND <-->|"HTTPS Request & Markdown"| JN
    BACKEND <-->|"HTTPS Request & Transcript/oEmbed"| YT
    BACKEND <-->|"HTTPS Request & HTML"| WEB
```

### 9.2 Quyết định Thiết kế & Phạm vi Mở rộng Tương lai

| Quyết định | Lựa chọn hiện tại | Lý do |
|---|---|---|
| Kiến trúc tích hợp ngoài & Đa mô hình | Cô lập hoàn toàn ở tầng API Gateway (`contextvars` theo từng request) | Hỗ trợ 8 nhà cung cấp AI (Gemini, OpenAI, Claude, DeepSeek, Groq, OpenRouter, Ollama, Custom) mà không làm xáo trộn tầng Service |
| Bảo mật API Key phía Extension | Chỉ Background Service Worker & Dashboard đọc/gắn Key | Ngăn API key đi vào bộ nhớ Content Script trên các tab web mở sẵn, tuân thủ nguyên tắc tối thiểu đặc quyền |
| Phím kích hoạt Hover đa nền tảng | Mặc định `Alt / Option`, tùy chỉnh sang `Ctrl`, `Shift`, `Cmd/Meta`, tổ hợp hoặc phím tự chọn | Tránh xung đột thao tác tải file của phím `Option` trên macOS hoặc thói quen bàn phím khác nhau; đồng bộ tức thời qua `chrome.storage.onChanged` |
| Kiểm tra an toàn URL | Fail-closed + TTL Cache 1 giờ | Không kết luận "an toàn" khi quá hạn hoặc thiếu key; cache giảm độ trễ khi người dùng hover lại |
| Lấy HTML trang web | Ưu tiên Extension fetch bằng Cookie, dự phòng Backend + Jina Reader + DOM Fallback | Vượt qua các trang SPA hoặc trang yêu cầu phiên đăng nhập cá nhân trên trình duyệt |
| Vector Search & Embedding | ChromaDB + `all-MiniLM-L6-v2` chạy cục bộ | Tiết kiệm chi phí API embedding, không đẩy dữ liệu thô ra cloud ngoài bước tóm tắt/hỏi đáp |
| Truyền tải Chat RAG | Service Worker Long-lived Port + `ready` Handshake + Keepalive 20s + Chờ Index | Tránh timeout request ngắn, tránh lỗi SW MV3 ngủ đông và ngăn truy vấn trước khi tài liệu index xong |
| Phân tích âm thanh Video (Deep Scan) | Tạm gác sang giai đoạn phát triển sau | Tập trung đảm bảo độ ổn định cho các luồng lõi phục vụ báo cáo; video không phụ đề chỉ xử lý ở mức metadata |
