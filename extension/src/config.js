const API_TIMEOUT_MS = 4000;
const CONTENT_API_TIMEOUT_MS = 35000;
const SHOP_API_TIMEOUT_MS = 6000;
const RAG_CHAT_TIMEOUT_MS = 180000;
const HOVER_DEBOUNCE_DELAY = 300;

const POPUP_WIDTH = 480;              
const POPUP_HEIGHT = 400;           
const PADDING = 12;                  
const POPUP_OFFSET = 15;           

const ANCHOR_TEXT_MAX_CHARS = 100;
const SHOP_DESCRIPTION_MAX_CHARS = 300;
const SHOPEE_PRICE_DIVISOR = 100000;
const SHOPEE_IMAGE_BASE_URL = 'https://down-vn.img.susercontent.com/file/';
const RAG_INDEX_MAX_CHARS = 50000;
const EXTRACT_URL_MAX_CHARS = 480;
const PAGE_HTML_MAX_CHARS = 2000000;

const SESSION_STORAGE_KEY = 'hoverai_sessions';      
const API_KEY_STORAGE_KEY = 'hoverai_gemini_key';
const LLM_SETTINGS_STORAGE_KEY = 'hoverai_llm_settings'; 
const HOVER_TRIGGER_STORAGE_KEY = 'hoverai_hover_trigger'; 
const DEFAULT_HOVER_TRIGGER_MODE = 'alt';                 
const MAX_STORED_SESSIONS = 100;                   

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
let analysisSequence = 0;            
let currentLinkData = {
    href: null,
    text: null,
    domain: null
};
let activeAssistantMessage = null;    
let storageWriteQueue = Promise.resolve(); 
let activeRagIndexPromise = Promise.resolve(); 
let hasConfiguredApiKey = false;      
const indexedContentUrls = new Set(); 

let popup = null;
let statusIcon = null;
let statusText = null;
let summaryBox = null;
let contentStatus = null;
let historyBtn = null;
let chatHistory = null;
let chatInput = null;
let sendBtn = null;
