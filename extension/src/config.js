const API_TIMEOUT_MS = 4000;        // API security request timeout (ms)
const CONTENT_API_TIMEOUT_MS = 35000; // Content extraction timeout (ms)
const DEEPSCAN_TIMEOUT_MS = 200000; // FR3.5: Deep Scan timeout (ms)
const SHOP_API_TIMEOUT_MS = 6000;   // Shopee enrichment timeout (ms)
const RAG_CHAT_TIMEOUT_MS = 180000; // FR4.3: RAG streaming answer timeout (ms)

let isAltPressed = false;
let lastHoveredLink = null;
let hoverDebounceTimer = null;
let analysisSequence = 0; // Monotonic counter to cancel stale async analyses
const HOVER_DEBOUNCE_DELAY = 300; // Hover debounce interval (ms)

let currentLinkData = {
    href: null,
    text: null,
    domain: null
};

let currentVideoUrl = null; // FR3.5: URL video Ä‘ang xem, dÃ¹ng cho Deep Scan

// Module 1, FR1.3: kÃ­ch thÆ°á»›c vÃ  khoáº£ng Ä‘á»‡m giá»¯ popup trong viewport.
const POPUP_WIDTH = 480;  // Popup width (px)
const POPUP_HEIGHT = 400; // Popup height (px)
const PADDING = 12;       // Safe viewport padding (px)
const POPUP_OFFSET = 15;  // Distance from cursor to popup (px)

// Module 3/4: giá»›i háº¡n kÃ½ tá»± vÃ  kÃ­ch thÆ°á»›c.
const ANCHOR_TEXT_MAX_CHARS = 100;     // Max anchor text length sent to phishing check (chars)
const SHOP_DESCRIPTION_MAX_CHARS = 300; // Max Shopee description length in enrichment (chars)

// FR4.1: giới hạn text gửi lên backend để index vào ChromaDB.
const RAG_INDEX_MAX_CHARS = 50000; // Max extracted text length sent to /api/rag/add-documents (chars)

// FR5.1: Knowledge Management session storage constants.
const SESSION_STORAGE_KEY = 'hoverai_sessions'; // chrome.storage.local key for sessions array
const MAX_STORED_SESSIONS = 100;                // Max number of sessions kept (oldest pruned)

// FR5.1: Chat UI state â€” active streaming response bubble element.
let activeAssistantMessage = null; // Current in-progress assistant message DOM element