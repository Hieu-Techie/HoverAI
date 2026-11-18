# HoverAI — Tài liệu Thiết kế Kiến trúc Hệ thống

> **Phiên bản mục tiêu:** 2.0.0 (full 5 modules)
> **Cập nhật:** 2026-10-20
> **Trạng thái triển khai:** Module 1–3 ✅ | Module 4 ✅ | Module 5 FR5.1 ✅ | Module 5 FR5.2 ❌

---

## 1. Tầm nhìn hệ thống

HoverAI là một **trợ lý duyệt web thông minh** hoạt động hoàn toàn trên máy cục bộ, theo mô hình **Privacy-First / BYOK (Bring Your Own Key)**:

- **Không có server trung tâm** — backend chạy tại `localhost:8000`, dữ liệu không đi ra ngoài
- **Không lưu API key phía backend** — key đi kèm mỗi request từ extension
- **100% local knowledge base** — lịch sử hội thoại lưu trong `chrome.storage.local`
- **Kích hoạt tự nhiên** — Alt + Hover trên bất kỳ link nào

---

## 2. Kiến trúc tổng thể (Target Architecture)

Sơ đồ dưới đây thể hiện **hệ thống đầy đủ theo thiết kế** bao gồm cả các phần chưa implement:

```mermaid
flowchart TD
    subgraph Browser["🌐 Chrome Browser"]
        subgraph Extension["Chrome Extension (Manifest V3)"]
            direction TB
            subgraph FE_View["View Layer"]
                PopupView["popup_view.js\nHTML injection\nDOM refs\nsetLoadingState()"]
                ResultView["result_view.js\nshowSecurityResult()\nshowContentResult()\nshowDeepScanResult()"]
            end
            subgraph FE_Ctrl["Controller Layer"]
                AnalysisCtrl["analysis_controller.js\nanalyzeHoveredLink()\nanalyzeCurrentPage()\nenrichShopeeResult()"]
                InteractionCtrl["interaction_controller.js\nEvent listeners\nhandleChat()\nhandleDeepScan()"]
            end
            subgraph FE_Svc["Service Layer"]
                BackendSvc["backend_service.js\nfetchJson()\ncheckSecurity()"]
                PageSvc["page_service.js\nextractTargetLinkContent()\nextractCurrentPageContent()"]
                ShopSvc["shop_service.js\nfetchShopeeProduct()"]
                DeepScanSvc["deepscan_service.js\nstartDeepScan()\nlong-lived port"]
                StorageSvc["storage_service.js\nSession metadata schema\nSession quota"]
                RagChatSvc["rag_service.js\nSSE chat stream\nToken callbacks"]
            end
            subgraph FE_Base["Base Layer"]
                Config["config.js\nConstants & timeouts\nState variables\nDOM refs"]
                Utils["utils.js\nextractAndNormalizeURL()\ncalculateSmartPosition()\ngetSiteName()"]
            end
            ServiceWorker["background.js ★\nAPI proxy (whitelist)\nDeep Scan long-lived port\nIcon click handler"]
            Dashboard["Dashboard ❌\nHistory list & search\nFilter & export\nAPI Key configuration"]
            LocalStorage["Local Storage ✅\nSessions: URL, title, summary\nTimestamps, content type"]
        end
    end

    subgraph Backend["⚙️ FastAPI Backend (127.0.0.1:8000)"]
        direction TB
        subgraph Models["Models — Pydantic Validation"]
            CoreModels["Core Models\nBase request/response"]
            SecurityModels["Security Models\nURL Safety, Phishing"]
            ContentModels["Content Models\nArticle, Product, Video"]
            RAGModels["RAG Models ✅\nRagDocumentRequest/Response"]
        end

        subgraph Routes["Routes — HTTP Adapters"]
            SecurityAPI["Security API\n/api/check-url-safety\n/api/check-phishing"]
            ContentAPI["Content API\n/api/extract-content\n/api/extract-content-from-html\n/api/extract-product\n/api/summarize-from-metadata"]
            DeepScanAPI["Deep Scan API\n/api/deepscan-audio"]
            RAGAPI["RAG API ✅\n/api/rag/add-documents\n/api/rag/query\n/api/rag/ask (SSE)"]
        end

        subgraph Services["Services — Business Logic"]
            subgraph Sec["Security Services"]
                URLSafety["URL Safety Service\nTTL Cache 1h"]
                PhishingDetector["Phishing Detector\nDomain mismatch check"]
            end
            subgraph Disp["Dispatch Services"]
                ContentClassifier["Content Classifier\nURL → ContentType\n(VIDEO/PRODUCT/ARTICLE)"]
                ContentDispatcher["Content Dispatcher\nOrchestrate: classify → extract → summarize"]
            end
            subgraph Ext["Extraction Services"]
                ArticleExtractor["Article Extractor\naiohttp → Trafilatura\n→ Newspaper3k → Jina"]
                ProductExtractor["Product Extractor\nJSON-LD → OG → Microdata\n→ H1 → Jina (5 layers)"]
                VideoExtractor["Video Extractor\nyoutube-transcript-api\n→ oEmbed → OG fallback"]
                AudioExtractor["Audio Extractor\nyt-dlp audio download\nTemp file management"]
            end
            subgraph Sum["Summarization Services"]
                ArticleSummarizer["Article Summarizer\nGemini: Vietnamese title\n+ 3 key bullet points"]
                ProductSummarizer["Product Summarizer\nGemini: Vietnamese name\n+ feature highlights"]
                VideoSummarizer["Video Summarizer\nPrompt: transcript\n> description > title-only"]
                AudioAnalyzer["Audio Analyzer\nGemini Files API\nUpload + timestamp analysis"]
            end
            subgraph Parsers["Parsers"]
                GeminiParser["gemini_parser.py\nparse_title_and_bullets()\nparse_audio_response()"]
            end
            subgraph Prompts["Prompts"]
                ArticlePrompt["article_prompts.py"]
                ProductPrompt["product_prompts.py"]
                VideoPrompt["video_prompts.py\n3 build functions"]
                AudioPrompt["audio_prompts.py"]
            end
            subgraph RAGSvc["RAG Services 🟡"]
                TextChunker["Text Chunker ✅\nSplit 512 tokens\n10% overlap"]
                Embedder["Embedder ✅\nsentence-transformers\nall-MiniLM-L6-v2"]
                VectorStore["Vector Store ✅\nChromaDB CRUD\nPersist to disk"]
                RAGPipeline["RAG Pipeline ✅\nRetrieve top-3 chunks\nReturn relevance scores"]
                StreamingService["Streaming Service ✅\nServer-Sent Events\nGemini streaming mode"]
            end
        end

        subgraph Config["Config Layer"]
            AppConfig["config.py\nGeminiConfig\nExtractionConfig\nDeepScanConfig\nSafetyConfig\nRagConfig\n(pydantic-settings)"]
        end

        subgraph Gateway["API Gateway Layer"]
            GeminiGW["gemini_gateway.py\nText + streaming generation\nAudio upload + analysis\nFallback model chain"]
            SafeBrowsingGW["safebrowsing_gateway.py\ncheck_url()"]
            ReaderGW["reader_gateway.py\nfetch_jina_markdown()\nparse_title_from_markdown()"]
            TranscriptGW["transcript_gateway.py\nfetch_transcript()\nFull fallback chain"]
            PageGW["page_gateway.py\nfetch_html()\nHTTP page transport"]
            VideoGW["video_gateway.py\nfetch_oembed()\nfetch_og_metadata()"]
            YtDlpGW["ytdlp_gateway.py\nAudio/video download\nMetadata + cleanup"]
            EmbedderGW["embedder_gateway.py\nSentenceTransformer\nLazy model loading"]
            ChromaGW["chroma_gateway.py\nPersistentClient\nUpsert + query"]
        end

        subgraph DataLayer["Data Layer"]
            ChromaDB_Local["ChromaDB ✅\nLocal vector store"]
        end
    end

    subgraph External["☁️ External Services"]
        SafeBrowsingAPI["Google Safe Browsing API v4"]
        GeminiAPI["Google Gemini API\n(gemini-3.5-flash-lite/flash)\nText + Audio analysis"]
        JinaReader["Jina Reader\nr.jina.ai\nJS rendering as service"]
        YouTubeTranscript["YouTube Transcript API\n(no API key needed)"]
        YtDlp["yt-dlp\n(local library)\nAudio/video download"]
        PublicWeb["Public web pages\nHTML + oEmbed metadata"]
        SentenceTransformers["sentence-transformers ✅\n(local model)\nall-MiniLM-L6-v2"]
    end

    %% Frontend internal flow
    InteractionCtrl -->|"event"| AnalysisCtrl
    AnalysisCtrl -->|"call"| BackendSvc
    AnalysisCtrl -->|"call"| PageSvc
    AnalysisCtrl -->|"call"| ShopSvc
    InteractionCtrl -->|"call"| DeepScanSvc
    InteractionCtrl -->|"ask question"| RagChatSvc
    AnalysisCtrl -->|"render"| ResultView
    InteractionCtrl -->|"render"| ResultView
    ResultView -->|"update"| PopupView
    BackendSvc & PageSvc & DeepScanSvc & RagChatSvc -->|"sendMessage / connect"| ServiceWorker

    %% SW → Backend
    ServiceWorker -->|"POST http://127.0.0.1:8000/*"| Routes
    ServiceWorker -->|"result"| DeepScanSvc
    ServiceWorker -->|"SSE token events"| RagChatSvc

    %% Config applies to all layers
    AppConfig -.->|"settings.*"| Routes
    AppConfig -.->|"settings.*"| Services
    AppConfig -.->|"settings.*"| Gateway

    %% Models ↔ Routes
    Models -->|"validate request"| Routes
    Routes -->|"serialize response"| Models

    %% Routes → Services
    SecurityAPI --> URLSafety
    SecurityAPI --> PhishingDetector
    ContentAPI --> ContentDispatcher
    DeepScanAPI --> AudioExtractor
    DeepScanAPI --> AudioAnalyzer

    %% Services → Parsers & Prompts
    ArticleSummarizer --> GeminiParser
    ProductSummarizer --> GeminiParser
    VideoSummarizer --> GeminiParser
    AudioAnalyzer --> GeminiParser
    ArticleSummarizer --> ArticlePrompt
    ProductSummarizer --> ProductPrompt
    VideoSummarizer --> VideoPrompt
    AudioAnalyzer --> AudioPrompt

    %% Services → Gateway
    URLSafety --> SafeBrowsingGW
    ArticleExtractor --> ReaderGW
    ProductExtractor --> ReaderGW
    VideoExtractor --> TranscriptGW
    ArticleExtractor --> PageGW
    ProductExtractor --> PageGW
    VideoExtractor --> VideoGW
    ArticleSummarizer --> GeminiGW
    ProductSummarizer --> GeminiGW
    VideoSummarizer --> GeminiGW
    AudioAnalyzer --> GeminiGW
    RAGSvc --> EmbedderGW
    RAGSvc --> ChromaGW

    %% Gateway → External
    SafeBrowsingGW --> SafeBrowsingAPI
    GeminiGW --> GeminiAPI
    ReaderGW --> JinaReader
    TranscriptGW --> YouTubeTranscript
    PageGW --> PublicWeb
    VideoGW --> PublicWeb
    EmbedderGW --> SentenceTransformers
    AudioExtractor --> YtDlpGW
    YtDlpGW --> YtDlp

    %% Data Layer
    VectorStore -->|"persist"| ChromaDB_Local
    Embedder -->|"local model"| SentenceTransformers

    AnalysisCtrl -->|"persist analysis"| StorageSvc
    StorageSvc <-->|"chrome.storage.local"| LocalStorage
    Dashboard <-->|"read/write"| LocalStorage
```

> **Ký hiệu:** ❌ = chưa implement, ★ = thành phần quan trọng nhất

---

## 3. Phân tầng kiến trúc Backend

```mermaid
flowchart LR
    subgraph T1["Tầng 1: HTTP Layer (Routes)"]
        direction TB
        RA["Security API"]
        RB["Content API"]
        RC["Deep Scan API"]
        RD["RAG API ✅\nFR4.1–FR4.3"]
    end

    subgraph T2["Tầng 2: Validation Layer (Models)"]
        direction TB
        MA["Core Models\nBase, Health"]
        MB["Security Models\nURL Safety, Phishing"]
        MC["Content Models\nArticle, Product, Video"]
        MD["RAG Models ✅\nDocument + Query"]
    end

    subgraph T3["Tầng 3: Business Logic (Services)"]
        direction TB
        GA["Security Services\nURL Safety · Phishing Detector"]
        GB["Dispatch Services\nContent Classifier · Dispatcher"]
        GC["Extraction Services\nArticle · Product · Video · Audio"]
        GD["Summarization Services\nArticle · Product · Video · Audio Analyzer"]
        GE["Parsers\ngemini_parser.py"]
        GF["Prompts\narticle · product · video · audio"]
        GG["RAG Services ✅\nChunker · Embedder · Vector Store · Query · Streaming"]
    end

    subgraph T4["Tầng 4: API Gateway Layer"]
        direction TB
        HA["gemini_gateway.py\nBYOK · Fallback model chain"]
        HB["safebrowsing_gateway.py"]
        HC["reader_gateway.py\nJina Reader"]
        HD["transcript_gateway.py\nYouTube Transcript"]
    end

    subgraph TC["Config Layer (ngang)"]
        CF["config.py\npydantic-settings\nGemini · Extraction · DeepScan · Safety"]
    end

    T1 -->|"validate request"| T2
    T2 -->|"delegate to services"| T3
    T3 -->|"call external via"| T4
    T3 -->|"return Python dict"| T2
    T2 -->|"serialize JSON response"| T1
    CF -.->|"settings.*"| T1
    CF -.->|"settings.*"| T3
    CF -.->|"settings.*"| T4
```

**Nguyên tắc:**
- Routes **không có business logic** — chỉ validate + delegate + HTTP error mapping
- Models đảm bảo **type safety** ở biên (input/output) và kết nối với Routes
- Services **không biết về HTTP** — chỉ nhận/trả Python dict
- **API Gateway** tập trung mọi lời gọi external — thay đổi phiên bản API chỉ cần sửa 1 nơi
- **Config layer** xuyên suốt — không còn hằng số cứng trong file logic

---

## 4. Sơ đồ 5 Module

```mermaid
flowchart LR
    M1["Module 1 ✅\nUI & Event Handling\nAlt+Hover popup\nSmart positioning"]
    M2["Module 2 ✅\nNetwork Security\nSafe Browsing\nAnti-phishing"]
    M3["Module 3 ✅\nContent Extraction\n& Summarization\nArticle/Product/Video\nDeep Scan Audio"]
    M4["Module 4 ✅\nContextual Q&A\n(RAG Pipeline)\nChromaDB + Embeddings\nStreaming response"]
    M5["Module 5 🟡\nFR5.1 Local History ✅\nDashboard UI ❌"]

    M1 --> M2 --> M3 --> M4 --> M5

    style M1 fill:#22c55e,color:#fff
    style M2 fill:#22c55e,color:#fff
    style M3 fill:#22c55e,color:#fff
    style M4 fill:#f97316,color:#fff
    style M5 fill:#f97316,color:#fff
```

---

## 5. Frontend Architecture

### 5.1 Phân tầng 3 lớp (View / Controller / Service)

```mermaid
flowchart TD
    subgraph Base["Base Layer (load trước)"]
        Config["config.js\nConstants & timeouts\nState variables & DOM refs"]
        Utils["utils.js\nURL parsing & validation\nSmart popup positioning\nSite name lookup"]
    end

    subgraph Svc["Service Layer"]
        BackendSvc["backend_service.js\nfetchJson() via SW\ncheckSecurity()"]
        PageSvc["page_service.js\nextractTargetLinkContent()\nextractCurrentPageContent()"]
        ShopSvc["shop_service.js\nfetchShopeeProduct()\nShopee API via SW"]
        DeepScanSvc["deepscan_service.js\nstartDeepScan()\nLong-lived port channel"]
        StorageSvc["storage_service.js ✅\nFR5.1: saveAnalysisSession()\ntrimSessions() / quota"]
        RagSvc["rag_service.js ✅\nFR4.3: streamRagAnswer()\nLong-lived port SSE stream"]
    end

    subgraph View["View Layer"]
        PopupView["popup_view.js\nInject overlay HTML\nBind DOM references\nsetLoadingState()\nshowChatMessage()"]
        ResultView["result_view.js\nshowSecurityResult()\nshowArticleResult()\nshowProductResult()\nshowVideoResult()\nshowDeepScanResult()"]
    end

    subgraph Ctrl["Controller Layer (load sau cùng)"]
        AnalysisCtrl["analysis_controller.js\nanalyzeHoveredLink()\nanalyzeCurrentPage()\nenrichShopeeResultIfNeeded()"]
        InteractionCtrl["interaction_controller.js\nmouseover/out/click/keydown\nhandleChat()\nhandleDeepScan()"]
    end

    SW["background.js ★\nService Worker\nAPI Proxy + Deep Scan port\nIcon click handler"]

    Config --> Svc
    Config --> View
    Config --> Ctrl
    Utils --> Ctrl

    InteractionCtrl -->|"event triggers"| AnalysisCtrl
    AnalysisCtrl -->|"orchestrate"| BackendSvc
    AnalysisCtrl -->|"orchestrate"| PageSvc
    AnalysisCtrl -->|"orchestrate"| ShopSvc
    InteractionCtrl -->|"trigger"| DeepScanSvc
    AnalysisCtrl -->|"render"| ResultView
    InteractionCtrl -->|"render"| ResultView
    ResultView -->|"update DOM"| PopupView

    BackendSvc -->|"sendMessage"| SW
    PageSvc -->|"sendMessage"| SW
    ShopSvc -->|"sendMessage"| SW
    DeepScanSvc -->|"connect port"| SW
    SW -->|"result message"| DeepScanSvc
```

### 5.2 Load order trong manifest.json

```
1. `config.js`                     → constants, timeouts, global state
2. `utils.js`                      → pure helper functions
3. `services/backend_service.js`
4. `services/page_service.js`      → đọc BYOK key từ storage_service & gửi kèm `gemini_api_key`
5. `services/shop_service.js`
6. `services/storage_service.js`   → FR5.1: `chrome.storage.local` session & BYOK API key management
7. `services/rag_service.js`       → FR4.3: SSE streaming RAG chat via long-lived port (kèm BYOK key)
8. `views/popup_view.js`           → inject HTML, bind DOM refs
9. `views/result_view.js`
10. `controllers/analysis_controller.js`
11. `controllers/interaction_controller.js`  ← đăng ký event listeners
```

**Lý do thứ tự này:** Service phụ thuộc constants → `storage_service.js` và `rag_service.js` load sau services khác vì chúng dùng `SESSION_STORAGE_KEY`, `RAG_CHAT_TIMEOUT_MS` từ config và gọi `chrome.storage`/`chrome.runtime.connect` → View phụ thuộc DOM (cần body trước) → Controller phụ thuộc tất cả service và view.

### 5.3 State management

Không có framework state — dùng **module-level globals** được khai báo tập trung trong `config.js`:

| Biến | Kiểu | Mục đích |
|---|---|---|
| `isAltPressed` | `boolean` | Track phím Alt đang giữ |
| `lastHoveredLink` | `Element` | Tránh trigger lại cùng link |
| `hoverDebounceTimer` | `number` | ID của setTimeout 300ms |
| `analysisSequence` | `number` | Counter ngăn race condition |
| `currentLinkData` | `{href, text, domain}` | Dữ liệu link đang phân tích |
| `currentVideoUrl` | `string\|null` | URL video cho Deep Scan |
| `popup, statusIcon, ...` | `Element` | DOM refs (bind bởi popup_view.js) |

### 5.4 Service Worker — Proxy Architecture

```mermaid
flowchart TD
    CLICK["Extension Icon Click"] -->|"forward message"| TAB["Content script\nin active tab"]

    MSG["Incoming Message\nfrom content script"] --> WL{"Path in whitelist?\n/api/check-url-safety\n/api/check-phishing\n/api/extract-content\n/api/extract-content-from-html\n/api/extract-product\n/api/deepscan-audio"}
    WL -->|"✅ allowed"| FETCH["fetch POST localhost:8000\nKeep port open for async response"]
    WL -->|"❌ not allowed"| REJECT["Reject immediately\n(port closes)"]
    FETCH -->|"response"| RETURN["Return result to caller\n(sendMessage response / port message)"]

    CONN["Long-lived Port Connection\n(Deep Scan channel)"] --> PORT["Receive start-deepscan event\nFetch POST /api/deepscan-audio\nRespond with result when done"]
    PORT --> RETURN
```

> **Tại sao Deep Scan dùng long-lived port thay vì message?**  
> Short message → port tự đóng sau ~5 phút chờ. Deep Scan mất 30–90s → cần long-lived port.  
> Fetch trực tiếp từ content script → TikTok/YouTube CSP chặn kết nối đến localhost.  
> → Service Worker không bị CSP của trang web → có thể fetch localhost tự do.

---

## 6. Content Processing Pipeline (Module 3)

### 6.1 Content Type Detection

```mermaid
flowchart TD
    URL["URL input"] --> P["URL Parser"]
    P --> V{"Video platform?\nyoutube.com, youtu.be\ntiktok.com, vimeo.com\nfacebook.com, twitter.com\nbilibili.com ..."}
    V -->|"✅"| VID["ContentType: VIDEO"]
    V -->|"❌"| PM{"Known product path?\n/product/, /dp/\n/item/, /p/, /pd/"}
    PM -->|"✅"| PROD["ContentType: PRODUCT"]
    PM -->|"❌"| EC{"E-commerce domain?\nshopee.vn, tiki.vn\namazon.com, lazada.vn\n+ path heuristic"}
    EC -->|"✅ + product-like path"| PROD
    EC -->|"❌"| SD{"HTML has structured data?\nJSON-LD @type=Product\nog:type=product"}
    SD -->|"✅"| PROD
    SD -->|"❌"| ART["ContentType: ARTICLE (default)"]
```

### 6.2 Article Extraction Pipeline

```mermaid
flowchart TD
    URL["URL"] --> FE["HTML Fetcher\naiohttp, Chrome User-Agent\nTimeout 10s, Max 5MB"]
    FE -->|"Bot challenge / Error"| JINA
    FE -->|"HTML OK"| BC{"Bot challenge detected?\nCloudflare / CAPTCHA"}
    BC -->|"Yes"| JINA
    BC -->|"No"| TR["Trafilatura\nPrecision mode\nBoilerplate removal"]
    TR -->|"< 80 chars / None"| NP["Newspaper3k\nFallback extractor"]
    TR -->|"OK"| LQ{"Low quality check\ntext < 300 chars AND\nnav ratio > 50%"}
    NP -->|"OK"| LQ
    NP -->|"Fail"| JINA
    LQ -->|"Low quality"| JINA
    LQ -->|"OK"| AS["Article Summarizer\nGemini via Gateway:\nVietnamese title\n+ 3 objective bullet points"]
    JINA["reader_gateway.py\nfetch_jina_markdown()\nr.jina.ai/{url}"] -->|"OK"| AS
    JINA -->|"Fail"| ERR["Extraction Error\nCONTENT_NOT_FOUND"]
    AS --> OUT["Response\ncontent_type: article\ntitle, summary, metadata"]
```

### 6.3 Product Extraction Pipeline (5 Layers)

```mermaid
flowchart TD
    URL["URL"] --> FETCH["HTML Fetcher"]
    FETCH --> L1["Layer 1: JSON-LD\nschema.org Product/Offer\nMost reliable standard"]
    L1 -->|"Missing data"| L2["Layer 2: Open Graph\nog:title, og:price\nFacebook protocol"]
    L2 -->|"Missing data"| L3["Layer 3: Microdata\nitemtype=schema.org/Product\nHTML5 microdata"]
    L3 -->|"Missing data"| L4["Layer 4: H1 + Meta tags\nHeading as product name\nmeta price/description"]
    L4 -->|"Missing data"| L5["Layer 5: reader_gateway.py\nJS-rendered page\nParse title/desc from markdown"]

    L1 --> PS
    L2 --> PS
    L3 --> PS
    L4 --> PS
    L5 --> PS

    PS["Product Summarizer\nGemini via Gateway:\nVietnamese name\n+ feature highlights\nextraction_note in metadata"]
    PS --> OUT["Response\ncontent_type: product\ntitle, price, rating, brand\nextraction_note, summary"]
```

### 6.4 Video Processing Pipeline

```mermaid
flowchart TD
    URL["URL"] --> CLS["Content Classifier"]
    CLS -->|"YouTube"| YT["Video Extractor — YouTube"]
    CLS -->|"TikTok / Vimeo / Other"| OT["Video Extractor — Other Platforms"]

    YT --> TG["transcript_gateway.py\nfetch_transcript()\nPriority: vi → en → auto-generated"]
    TG -->|"Transcript found"| VS1["Video Summarizer\nSummarize from transcript\nis_prediction=False"]
    TG -->|"Disabled / Not found"| META["oEmbed API\nor OG HTML fallback\ntitle, description, channel"]
    META -->|"Has description"| VS2["Video Summarizer\nSummarize from description\nis_prediction=True"]
    META -->|"Title only"| VS3["Video Summarizer\nPredict from title only\nis_prediction=True"]

    OT --> ODLP["oEmbed API\nor OG HTML fallback\ntitle, description\nchannel, thumbnail"]
    ODLP --> VS4["Video Summarizer\nSummarize from description\nis_prediction=True\nnote=TRANSCRIPT_NOT_AVAILABLE"]

    VS1 --> OUT["Response\ncontent_type: video\ntitle, summary\nmetadata: {platform, channel\ntranscript_language\nis_prediction, extraction_note}"]
    VS2 --> OUT
    VS3 --> OUT
    VS4 --> OUT
```

### 6.5 Deep Scan Audio Pipeline (FR3.5)

```mermaid
sequenceDiagram
    participant C as interaction_controller.js
    participant D as deepscan_service.js
    participant B as background.js (SW)
    participant API as Deep Scan API
    participant AE as Audio Extractor
    participant GW as gemini_gateway.py
    participant GM as Gemini Files API

    C->>D: handleDeepScan()
    D->>B: Open long-lived port (hoverai-deepscan)
    D->>B: Send {start-deepscan, url}
    Note over B: No page CSP — can fetch localhost freely
    B->>API: POST /api/deepscan-audio {url, api_key}
    API->>AE: download_video_audio() [timeout 120s]
    AE->>AE: yt-dlp extract & download
    AE->>AE: Validate size < 50MB
    AE-->>API: (audio_path, video_info)
    API->>GW: upload_audio_and_generate_sync()
    GW->>GM: Upload audio file (MIME type auto-detected)
    GM-->>GW: file_ref (PROCESSING state)
    GW->>GW: Poll until ACTIVE (max 60s)
    GW->>GM: generate_content_sync() with fallback chain
    GM-->>GW: Raw analysis text
    GW->>GM: Delete uploaded file (cleanup)
    GW-->>API: raw text
    API->>API: parse_audio_response() via gemini_parser
    API-->>B: HTTP 200 JSON {title_vi, summary, key_points}
    B->>D: Port message {ok:true, data}
    D-->>C: resolve(result)
    C->>C: showDeepScanResult() via result_view.js
```

---

## 7. RAG Pipeline Architecture (Module 4 — Implemented)

```mermaid
flowchart TD
    subgraph Ingest["Ingestion Flow — khi phân tích link mới"]
        TXT["Extracted Text\n(Article / Product / Video)"] --> CHK["Text Chunker\nSplit into 512-token chunks\n10% overlap between chunks"]
        CHK --> EMB["Embedder\nsentence-transformers\nall-MiniLM-L6-v2 (384-dim)"]
        EMB --> VS["Vector Store\nChromaDB\nStore vectors + metadata\n(url, title, chunk_index)"]
    end

    subgraph Query["Query Flow — khi user gửi câu hỏi"]
        Q["User Question"] --> QEMB["Embedder\nConvert question to vector"]
        QEMB --> SRC["Vector Store\nCosine similarity search\nRetrieve top-3 relevant chunks"]
        SRC --> CTX["RAG Pipeline\nBuild prompt:\nSystem context + chunks + question"]
        CTX --> GEM["gemini_gateway.py\nStreaming generation mode"]
        GEM --> SSE["Streaming Service\nServer-Sent Events\n/api/rag/ask endpoint"]
        SSE -->|"word-by-word stream"| UI["Popup Chat UI"]
    end
```

---

## 8. Knowledge Management Architecture (Module 5 — FR5.1 implemented)

```mermaid
flowchart TD
    subgraph LocalStorage["chrome.storage.local (Browser-side)"]
        SESS["Sessions ✅\n{id, url, title, content_type\nsummary, metadata, created_at, updated_at}"]
    end

    subgraph ExtensionLayer["Extension"]
        ORCH["analysis_controller.js\nAuto-save after each analysis"]
        STORE["storage_service.js\nUpsert by URL\nQuota pruning"]
        DASH["Dashboard\nOptions page UI"]
    end

    subgraph DashFeatures["Dashboard Features"]
        LIST["Session List\nWith content type icons"]
        SRCH["Local Keyword Search"]
        FILT["Filter by date / type"]
        VIEW["Session Details\nMetadata viewer"]
        EXP["Export JSON / PDF"]
        DEL["Delete session"]
        APIKEY["Gemini API Key Setup\n(BYOK configuration)"]
    end

    ORCH -->|"call"| STORE
    STORE -->|"write"| LocalStorage
    DASH -->|"read"| LocalStorage
    DASH --> LIST
    DASH --> SRCH
    DASH --> FILT
    DASH --> VIEW
    DASH --> EXP
    DASH --> DEL
    DASH --> APIKEY
```

---

## 9. Security Architecture

### 9.1 URL Safety Check

```mermaid
flowchart TD
    REQ["POST /api/check-url-safety\n{url}"] --> CACHE{"TTL Cache hit?\n(1000 URLs, TTL 1h)"}
    CACHE -->|"Hit"| RET["Return cached result"]
    CACHE -->|"Miss"| KEY{"API Key configured?\nsettings.safety.api_key"}
    KEY -->|"No"| MISS["{safe:False\nthreat_type:API_KEY_MISSING}"]
    KEY -->|"Yes"| GW["safebrowsing_gateway.py\ncheck_url()"]
    GW --> SB["Google Safe Browsing API\nv4/threatMatches:find\nCheck: MALWARE, SOCIAL_ENGINEERING\nUNWANTED_SOFTWARE"]
    SB -->|"Match found"| DANGER["{safe:False, threat_type: MALWARE/...}"]
    SB -->|"No match"| SAFE["{safe:True, threat_type: SAFE}"]
    SB -->|"Timeout / Error"| ERR["{safe:False, threat_type: TIMEOUT}"]
    SAFE --> STORE["Store in TTL Cache"]
    DANGER --> STORE
```

### 9.2 BYOK Security Flow

```mermaid
flowchart LR
    USER["User\nEnter Gemini API Key\nin Dashboard ✅"] -->|"write"| LS["Local Storage\nhoverai_gemini_key"]
    LS -->|"storageGetApiKey()"| SVC["page_service.js / rag_service.js\nKey included in request body"]
    SVC -->|"HTTP body (not header)"| SW["background.js\nAuto-attach fallback + Forward to backend"]
    SW -->|"POST body (gemini_api_key)"| GW["gemini_gateway.py\nBYOK: api_key = request.key or settings.gemini.api_key"]
    GW -->|"genai.Client(api_key=key)"| GM["Gemini API"]

    ENV[".env file\nGEMINI_API_KEY"] -.->|"fallback if\nno user key"| GW
```

**Không có API key nào được:**
- Hardcode trong source code
- Lưu trong database phía server
- Ghi vào log file

---

## 10. API Endpoints — Full Reference

### Hiện có (Module 1–3)

| Method | Path | Request Body | Response | Module |
|--------|------|-------------|---------|--------|
| `GET` | `/api/health` | — | `{status, service, version}` | Core |
| `POST` | `/api/check-url-safety` | `{url}` | `{safe, threat_type}` | FR2.1 |
| `POST` | `/api/check-phishing` | `{href_url, anchor_text}` | `{is_phishing, mismatch_warning}` | FR2.2 |
| `POST` | `/api/extract-content` | `{url, gemini_api_key?}` | `ContentExtractionResponse` | FR3.1/3.2/3.3 |
| `POST` | `/api/extract-content-from-html` | `{url, html, page_title, gemini_api_key?}` | `ContentExtractionResponse` | FR3.1/3.2/3.3 |
| `POST` | `/api/extract-product` | `{url, html?, gemini_api_key?}` | `ProductExtractionResponse` | FR3.2 |
| `POST` | `/api/summarize-from-metadata` | `{title, description?, channel?, platform?, gemini_api_key?}` | `VideoMetadataResponse` | FR3.4 |
| `POST` | `/api/deepscan-audio` | `{url, gemini_api_key?}` | `DeepScanResponse` | FR3.5 |

### Kế hoạch (Module 4 — RAG)

| Method | Path | Request Body | Response | Module |
|--------|------|-------------|---------|--------|
| `POST` | `/api/rag/add-documents` | `{url, text, title, content_type, gemini_api_key?}` | `{chunks_added, collection_size}` | FR4.1 |
| `POST` | `/api/rag/query` | `{question, url?}` | `{chunks: [{text, score, metadata}]}` | FR4.2 |
| `POST` | `/api/rag/ask` | `{question, context_url?, gemini_api_key?}` | `SSE stream: text/event-stream` | FR4.3 |

### ContentExtractionResponse schema

```json
{
  "url": "string",
  "content_type": "article | product | video",
  "title": "string (Vietnamese if AI-normalized)",
  "text": "string (raw extracted text)",
  "summary": "string | null",
  "metadata": {
    "author": "string | null",
    "date": "string | null",
    "site_name": "string | null",
    "price": "number | null",
    "price_display": "string | null",
    "currency": "string | null",
    "rating": "number | null",
    "brand": "string | null",
    "review_count": "string | null",
    "extraction_note": "SPA_PARTIAL | JINA_PARTIAL | PRICE_NOT_AVAILABLE | TRANSCRIPT_DISABLED | TRANSCRIPT_NOT_FOUND | TRANSCRIPT_ERROR | TRANSCRIPT_NOT_AVAILABLE | null",
    "platform": "YouTube | TikTok | Vimeo | ...",
    "channel": "string | null",
    "transcript_language": "vi | en | null",
    "is_auto_generated": "boolean",
    "is_prediction": "boolean"
  }
}
```

---

## 11. Dependency & Tech Stack

### Backend

| Thư viện | Phiên bản | Mục đích | Module |
|---|---|---|---|
| `fastapi` | 0.104+ | Async web framework | Core |
| `uvicorn` | 0.24+ | ASGI server | Core |
| `pydantic` | 2.5+ | Validation & serialization | Core |
| `pydantic-settings` | 2.0+ | Config từ env vars | Core |
| `python-dotenv` | 1.0+ | Load `.env` file | Core |
| `aiohttp` | 3.9+ | Async HTTP client (HTML fetching) | M3 |
| `httpx` | 0.27+ | Sync HTTP client (Jina Reader) | M3 |
| `trafilatura` | 1.6+ | Article text extraction | FR3.1 |
| `newspaper3k` | 0.9+ | Article extraction fallback | FR3.1 |
| `beautifulsoup4` | 4.12+ | HTML parsing (product extraction) | FR3.2 |
| `youtube-transcript-api` | 0.6+ | YouTube subtitle fetching | FR3.3 |
| `yt-dlp` | latest | Audio/video download | FR3.5 |
| `google-genai` | latest | Gemini API client | M3, M4 |
| `cachetools` | 5.3+ | TTL cache (Safe Browsing results) | FR2.1 |
| `sentence-transformers` | 2.2+ | Local text embeddings | FR4.1 ✅ |
| `chromadb` | 0.4+ | Local vector database | FR4.1 ✅ |

### Frontend

| Công nghệ | Mục đích |
|---|---|
| Chrome Extension Manifest V3 | Extension platform |
| JavaScript (Vanilla ES6+) | No bundler/framework needed |
| CSS3 | Popup styling |
| `chrome.storage.local` | Decentralized local history (FR5.1 ✅) |
| `chrome.runtime.connect()` | Long-lived port for Deep Scan |
| `chrome.runtime.sendMessage()` | Standard short API calls |

---

## 12. Deployment Architecture

```mermaid
flowchart LR
    subgraph Local["Máy người dùng (Local Only)"]
        PY["FastAPI Backend\nlocalhost:8000"]
        CR["Chrome Browser\nExtension installed"]
        DB["Vector Database ❌\n(ChromaDB local files)"]
        ENV["API Keys\n(.env file)"]
    end

    subgraph Cloud["Cloud (External APIs Only)"]
        SB["Google Safe Browsing API"]
        GM["Google Gemini API"]
        JN["Jina Reader (r.jina.ai)"]
        YT["YouTube Transcript API"]
    end

    CR <-->|"localhost:8000 / HTTP+CORS"| PY
    PY --> ENV
    PY <-->|"HTTPS"| SB
    PY <-->|"HTTPS"| GM
    PY <-->|"HTTPS"| JN
    PY <-->|"HTTPS"| YT
    PY <-->|"Local disk I/O"| DB
```

**Không có:**
- Cloud database
- User authentication / accounts
- Server-side session storage
- Analytics / telemetry

---

## 13. Design Decisions & Tradeoffs

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Extension vs Web app | Chrome Extension | Cần truy cập DOM, chạy trên mọi trang |
| Backend framework | FastAPI | Async native, auto OpenAPI docs, Pydantic validation |
| AI model | Gemini 3.5 Flash Lite / 3.5 Flash | Nhanh, hỗ trợ audio file, quota cao hơn, có fallback |
| Config management | pydantic-settings | Type-safe, tự đọc env vars, không hardcode |
| Prompt management | Tách ra `app/prompts/` | Thay đổi prompt không cần sửa business logic |
| Parser centralization | `gemini_parser.py` | Tránh lặp logic splitlines() ở 4 summarizer |
| API Gateway pattern | `app/gateway/` | Thay đổi phiên bản API chỉ sửa 1 chỗ |
| Article extractor chính | Trafilatura | Tốt nhất cho news articles, loại boilerplate giỏi |
| HTTP client cho Jina | httpx sync in executor | aiohttp và httpx async bị Cloudflare block; sync qua được |
| Vector DB | ChromaDB | Chạy local, không cần server riêng, persistent |
| Embedding model | all-MiniLM-L6-v2 | ~80MB, fast inference, đủ tốt cho tiếng Việt |
| Deep Scan transport | Long-lived port (connect) | Short message timeout 5 phút; page CSP block fetch to localhost |
| API key management | BYOK per-request | Không lưu key phía server, privacy-first |
| Knowledge base | chrome.storage.local | Fully decentralized, no tracking, no backend dependency |
| Frontend architecture | 3-layer (View/Controller/Service) | SRP, dễ test, tái sử dụng được service layer |

---

## 14. Testing & Benchmarking Infrastructure

| File / Thư mục | Mục đích |
|---|---|
| `TEST_AND_BENCHMARK.md` | Kế hoạch kiểm thử chi tiết (7 Suites, 52 test cases) và báo cáo kết quả Benchmark hiệu năng (`BM-01` → `BM-10`). |
| `run_test_and_benchmark.py` | Script kiểm thử tự động & đo kiểm hiệu năng toàn hệ thống, in kết quả trực tiếp ra CMD và tự động cập nhật `TEST_AND_BENCHMARK.md`. |
| `benchmarks/research/RESEARCH_REPORT.md` | Báo cáo đánh giá chất lượng theo hướng nghiên cứu thực nghiệm (`E1`, `E1b`, `E2`, `E3`, `E4`, `E5`, `E6`) kèm khoảng tin cậy Bootstrap 95% và kiểm định McNemar. |
| `benchmarks/research/run_research_benchmark.py` | Script thực nghiệm nghiên cứu đối chiếu các baseline, ablation và datasets có nhãn (`phishing.json`, `clickbait.json`, `corpus.json`). |
| `test.html` & `test_pages/` | Bảng điều khiển kiểm thử trực quan và các trang HTML mẫu cục bộ (phục vụ qua `/test-pages/*`) để kiểm thử Alt+Hover thực tế. |

---

*Tài liệu này mô tả thiết kế đích của hệ thống HoverAI (5 modules). Các phần đánh dấu ❌ là kế hoạch thiết kế chưa được triển khai.*
