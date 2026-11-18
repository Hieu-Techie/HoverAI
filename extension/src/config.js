const API_TIMEOUT_MS = 4000;          // FR2.1/FR2.2: timeout kiểm tra bảo mật URL (ms)
const CONTENT_API_TIMEOUT_MS = 35000; // FR3.1-FR3.4: timeout lấy và tóm tắt nội dung trang đích (ms)
const SHOP_API_TIMEOUT_MS = 6000;     // FR3.2: timeout truy vấn Shopee enrichment API (ms)
const RAG_CHAT_TIMEOUT_MS = 180000;   // FR4.3: timeout luồng trả lời trực tiếp RAG SSE (ms)
const HOVER_DEBOUNCE_DELAY = 300;     // FR1.1: độ trễ debounce khi giữ Alt + di chuột qua link (ms)

// Module 1, FR1.3: kích thước và khoảng đệm giữ popup trong viewport.
const POPUP_WIDTH = 480;              // Chiều rộng tối đa của popup (px)
const POPUP_HEIGHT = 400;             // Chiều cao tối đa của popup (px)
const PADDING = 12;                   // Khoảng cách an toàn tới mép viewport (px)
const POPUP_OFFSET = 15;              // Khoảng cách từ con trỏ chuột tới popup (px)

// Module 2/3/4: giới hạn ký tự và hằng số quy đổi dữ liệu.
const ANCHOR_TEXT_MAX_CHARS = 100;    // FR1.2/FR2.2: số ký tự tối đa của anchor text gửi kiểm tra phishing (chars)
const SHOP_DESCRIPTION_MAX_CHARS = 300; // FR3.2: số ký tự tối đa của mô tả sản phẩm Shopee (chars)
const SHOPEE_PRICE_DIVISOR = 100000;  // FR3.2: hệ số chia giá nội bộ của Shopee API về mệnh giá VND (đơn vị)
const SHOPEE_IMAGE_BASE_URL = 'https://down-vn.img.susercontent.com/file/'; // FR3.2: tiền tố URL CDN ảnh sản phẩm Shopee
const RAG_INDEX_MAX_CHARS = 50000;    // FR4.1: số ký tự tối đa gửi lên /api/rag/add-documents (chars)
const EXTRACT_URL_MAX_CHARS = 480;    // FR3.1: giới hạn độ dài URL gửi backend dưới ngưỡng schema 500 (chars)
const PAGE_HTML_MAX_CHARS = 2000000;  // FR3.1: giới hạn độ dài HTML trang hiện tại gửi backend (chars)

// Module 5, FR5.1/FR5.2: khóa lưu trữ chrome.storage.local và giới hạn phiên.
const SESSION_STORAGE_KEY = 'hoverai_sessions';      // Key lưu danh sách phiên phân tích trong chrome.storage.local
const API_KEY_STORAGE_KEY = 'hoverai_gemini_key';    // Key lưu API key tương thích ngược trong chrome.storage.local
const LLM_SETTINGS_STORAGE_KEY = 'hoverai_llm_settings'; // Key lưu cấu hình đa mô hình (provider, model, base_url, api_key)
const HOVER_TRIGGER_STORAGE_KEY = 'hoverai_hover_trigger'; // Key lưu cấu hình phím kích hoạt Hover trong chrome.storage.local
const DEFAULT_HOVER_TRIGGER_MODE = 'alt';                  // Chế độ phím kích hoạt mặc định: Alt / Option
const MAX_STORED_SESSIONS = 100;                     // Số phiên tối đa lưu cục bộ trước khi cắt phiên cũ nhất (phiên)

// State variables tập trung (R-FE-04: mọi biến trạng thái khai báo tại config.js)
let isAltPressed = false;
let hoverTriggerConfig = {
    mode: DEFAULT_HOVER_TRIGGER_MODE,
    customKey: '',
    customCode: '',
    customLabel: '',
};
let isCustomTriggerKeyPressed = false;
let lastHoveredLink = null;
let hoverDebounceTimer = null;
let analysisSequence = 0;             // Bộ đếm đơn điệu để hủy kết quả của các lượt phân tích cũ
let currentLinkData = {
    href: null,
    text: null,
    domain: null
};
let activeAssistantMessage = null;    // Phần tử DOM tin nhắn AI đang nhận stream trong khung chat
let storageWriteQueue = Promise.resolve(); // Hàng đợi tuần tự hóa thao tác ghi chrome.storage.local
let activeRagIndexPromise = Promise.resolve(); // Promise theo dõi tiến trình nạp tài liệu RAG hiện tại
let hasConfiguredApiKey = false;      // Đánh dấu người dùng đã cấu hình API key hoặc Ollama trong Settings
const indexedContentUrls = new Set(); // Tập hợp các URL đã được index vào ChromaDB trong phiên mở trang

// DOM references (được gán bởi popup_view.js khi khởi tạo)
let popup = null;
let statusIcon = null;
let statusText = null;
let summaryBox = null;
let contentStatus = null;
let historyBtn = null;
let chatHistory = null;
let chatInput = null;
let sendBtn = null;
