const BACKEND_API_BASE = 'http://127.0.0.1:8000';

// Module 2/3/4: service worker gọi backend thay cho content script trong origin website.
// Cách này tránh Chrome chặn yêu cầu từ trang public tới địa chỉ loopback.
const ALLOWED_API_PATHS = new Set([
    '/api/check-url-safety',
    '/api/check-phishing',
    '/api/extract-content',
    '/api/extract-content-from-html',
    '/api/extract-product',
    '/api/summarize-from-metadata',
    '/api/rag/add-documents', // FR4.1: auto-index content after extraction
]);

const API_PATHS_WITH_BYOK = new Set([
    '/api/extract-content',
    '/api/extract-content-from-html',
    '/api/extract-product',
    '/api/summarize-from-metadata',
]);

// Hằng số cấu hình cho Service Worker (kèm đơn vị theo R-GEN-01)
const BROWSER_FETCH_TIMEOUT_MS = 8000;            // Timeout cho browser-side HTML/Shopee fetch (ms)
const MAX_HTML_BYTES = 2 * 1024 * 1024;           // Giới hạn kích thước HTML tải từ browser (bytes)
const SW_KEEPALIVE_INTERVAL_MS = 20000;           // Chu kỳ giữ Service Worker thức khi stream RAG (ms)
const API_KEY_STORAGE_KEY = 'hoverai_gemini_key'; // Khóa lưu API key tương thích ngược trong chrome.storage.local
const LLM_SETTINGS_STORAGE_KEY = 'hoverai_llm_settings'; // Khóa lưu cấu hình đa mô hình trong chrome.storage.local

function getStoredLlmConfig() {
    return new Promise((resolve) => {
        chrome.storage.local.get([LLM_SETTINGS_STORAGE_KEY, API_KEY_STORAGE_KEY], (result) => {
            if (chrome.runtime.lastError) {
                resolve({});
                return;
            }
            const legacyKey = typeof result?.[API_KEY_STORAGE_KEY] === 'string'
                ? result[API_KEY_STORAGE_KEY].trim()
                : '';
            const saved = result?.[LLM_SETTINGS_STORAGE_KEY];
            if (saved && typeof saved === 'object') {
                resolve({
                    gemini_api_key: (saved.api_key || legacyKey || '').trim() || undefined,
                    llm_provider: (saved.provider || '').trim() || undefined,
                    llm_model: (saved.model || '').trim() || undefined,
                    llm_base_url: (saved.base_url || '').trim() || undefined,
                });
                return;
            }
            resolve({
                gemini_api_key: legacyKey || undefined,
            });
        });
    });
}

// Module 3, FR3.1: click icon để phân tích trang hiện tại đang mở.
chrome.action.onClicked.addListener((tab) => {
    if (tab.id === undefined) return;
    chrome.tabs.sendMessage(tab.id, {
        type: 'hoverai-analyze-current-page'
    }).catch(() => undefined);
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    // FR5.2: Open Options Page Dashboard when user clicks 'Lich su' button.
    if (message?.type === 'hoverai-open-options') {
        chrome.runtime.openOptionsPage();
        return false;
    }

    // Kiểm tra trạng thái đã cấu hình AI hay chưa (không trả API key về Content Script)
    if (message?.type === 'hoverai-get-llm-status') {
        getStoredLlmConfig().then((cfg) => {
            sendResponse({
                ok: true,
                configured: Boolean(cfg.gemini_api_key || cfg.llm_provider === 'ollama'),
            });
        });
        return true;
    }

    // -----------------------------------------------------------------------
    // Phương án 2: Shopee internal JSON API
    // -----------------------------------------------------------------------
    if (message?.type === 'fetch-shopee-product') {
        const { shopId, itemId } = message;

        const endpoints = [
            `https://shopee.vn/api/v4/item/get?itemid=${itemId}&shopid=${shopId}`,
            `https://shopee.vn/api/v2/item/get?itemid=${itemId}&shopid=${shopId}`,
        ];
        const SHOPEE_HEADERS = {
            'Accept': 'application/json',
            'Referer': 'https://shopee.vn/',
            'User-Agent': navigator.userAgent,
            'X-Requested-With': 'XMLHttpRequest',
        };

        const tryEndpoint = (url) => new Promise((resolve, reject) => {
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), BROWSER_FETCH_TIMEOUT_MS);
            fetch(url, { credentials: 'include', headers: SHOPEE_HEADERS, signal: controller.signal })
                .then(async (res) => {
                    clearTimeout(timer);
                    if (!res.ok) { reject(new Error(`HTTP_${res.status}`)); return; }
                    const json = await res.json();
                    const errCode = json?.error || json?.data?.error;
                    if (errCode && errCode !== 0) { reject(new Error(`SHOPEE_ERR_${errCode}`)); return; }
                    if (!json?.data?.item) { reject(new Error('SHOPEE_DATA_EMPTY')); return; }
                    resolve(json);
                })
                .catch((err) => { clearTimeout(timer); reject(err); });
        });

        (async () => {
            for (const ep of endpoints) {
                try {
                    const json = await tryEndpoint(ep);
                    sendResponse({ ok: true, data: json });
                    return;
                } catch (_) { /* tiếp tục thử endpoint tiếp theo */ }
            }
            sendResponse({ ok: false, error: 'SHOPEE_ALL_ENDPOINTS_FAILED' });
        })();

        return true; // async response
    }

    // -----------------------------------------------------------------------
    // Phương án 1: Browser-side HTML fetch (dùng cookie + IP người dùng)
    // -----------------------------------------------------------------------
    if (message?.type === 'fetch-page-html') {
        const { url } = message;
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), BROWSER_FETCH_TIMEOUT_MS);

        fetch(url, {
            credentials: 'include',
            headers: {
                'Accept': 'text/html,application/xhtml+xml,*/*;q=0.9',
                'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.8',
                'User-Agent': navigator.userAgent,
            },
            signal: controller.signal
        })
            .then(async (res) => {
                clearTimeout(timer);
                if (!res.ok) { sendResponse({ ok: false, error: `HTTP_${res.status}` }); return; }
                const contentType = res.headers.get('Content-Type') || '';
                if (!contentType.includes('html')) {
                    sendResponse({ ok: false, error: 'NOT_HTML' });
                    return;
                }
                const buffer = await res.arrayBuffer();
                if (buffer.byteLength > MAX_HTML_BYTES) {
                    sendResponse({ ok: false, error: 'HTML_TOO_LARGE' });
                    return;
                }
                const html = new TextDecoder('utf-8', { fatal: false }).decode(buffer);
                sendResponse({ ok: true, html, finalUrl: res.url });
            })
            .catch((err) => {
                clearTimeout(timer);
                sendResponse({ ok: false, error: err.name === 'AbortError' ? 'BROWSER_FETCH_TIMEOUT' : 'BROWSER_FETCH_FAILED' });
            });
        return true; // async response
    }

    // -----------------------------------------------------------------------
    // Proxy backend API (gọi localhost:8000 từ service worker, tự động đính kèm BYOK key)
    // -----------------------------------------------------------------------
    if (message?.type !== 'hoverai-api-request' || !ALLOWED_API_PATHS.has(message.path)) {
        return false;
    }

    (async () => {
        try {
            const payload = Object.assign({}, message.body || {});
            if (API_PATHS_WITH_BYOK.has(message.path)) {
                const storedCfg = await getStoredLlmConfig();
                if (storedCfg.gemini_api_key) {
                    payload.gemini_api_key = storedCfg.gemini_api_key;
                }
                if (!payload.llm_provider && storedCfg.llm_provider) {
                    payload.llm_provider = storedCfg.llm_provider;
                }
                if (!payload.llm_model && storedCfg.llm_model) {
                    payload.llm_model = storedCfg.llm_model;
                }
                if (!payload.llm_base_url && storedCfg.llm_base_url) {
                    payload.llm_base_url = storedCfg.llm_base_url;
                }
            }

            const response = await fetch(`${BACKEND_API_BASE}${message.path}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            const data = await response.json().catch(() => null);
            if (!response.ok) {
                sendResponse({
                    ok: false,
                    error: data?.detail || `HTTP_${response.status}`,
                    data,
                });
                return;
            }
            sendResponse({ ok: true, data });
        } catch (error) {
            sendResponse({ ok: false, error: error.message || 'API_REQUEST_FAILED' });
        }
    })();

    return true;
});

async function streamRagChat(port, message) {
    const controller = new AbortController();
    let disconnected = false;
    port.onDisconnect.addListener(() => {
        disconnected = true;
        controller.abort();
    });

    const sendEvent = (event, data) => {
        if (!disconnected) port.postMessage({ type: 'rag-event', event, data });
    };

    const handleSseBlock = (block) => {
        let event = 'message';
        const dataLines = [];
        for (const line of block.split(/\r?\n/)) {
            if (line.startsWith('event:')) event = line.slice(6).trim();
            if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
        }
        if (!dataLines.length) return;
        try {
            sendEvent(event, JSON.parse(dataLines.join('\n')));
        } catch (_) {
            sendEvent('error', { code: 'RAG_INVALID_SSE_DATA' });
        }
    };

    try {
        const storedCfg = await getStoredLlmConfig();
        const response = await fetch(`${BACKEND_API_BASE}/api/rag/ask`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
            body: JSON.stringify({
                question: message.question,
                url: message.url || undefined,
                gemini_api_key: storedCfg.gemini_api_key || undefined,
                llm_provider: message.llm_provider || storedCfg.llm_provider || undefined,
                llm_model: message.llm_model || storedCfg.llm_model || undefined,
                llm_base_url: message.llm_base_url || storedCfg.llm_base_url || undefined,
            }),
            signal: controller.signal,
        });
        if (!response.ok) {
            const body = await response.json().catch(() => null);
            sendEvent('error', { code: body?.detail || `HTTP_${response.status}` });
            return;
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        while (!disconnected) {
            const { value, done } = await reader.read();
            buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
            const blocks = buffer.split(/\r?\n\r?\n/);
            buffer = blocks.pop() || '';
            blocks.forEach(handleSseBlock);
            if (done) break;
        }
        if (buffer.trim() && !disconnected) handleSseBlock(buffer);
    } catch (error) {
        if (!disconnected && error.name !== 'AbortError') {
            sendEvent('error', { code: 'RAG_CONNECTION_FAILED' });
        }
    }
}

// ---------------------------------------------------------------------------
// FR4.3 RAG Chat — long-lived port để chuyển SSE token từ backend.
// ---------------------------------------------------------------------------
chrome.runtime.onConnect.addListener((port) => {
    if (port.name !== 'hoverai-rag-chat') return;

    const keepAlive = setInterval(() => chrome.storage.local.get(null), SW_KEEPALIVE_INTERVAL_MS);
    port.onDisconnect.addListener(() => clearInterval(keepAlive));

    port.postMessage({ type: 'rag-event', event: 'ready', data: {} });

    port.onMessage.addListener((message) => {
        if (message?.type !== 'start-rag-chat' || !message.question?.trim()) {
            port.postMessage({ type: 'rag-event', event: 'error', data: { code: 'RAG_QUESTION_EMPTY' } });
            return;
        }
        streamRagChat(port, message);
    });
});
