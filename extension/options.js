/**
 * options.js — HoverAI Dashboard (FR5.2 + Multi-Provider BYOK Settings)
 *
 * Phân tầng: đây là standalone options page script.
 * Truy cập chrome.storage.local trực tiếp (không qua content script).
 * Không có business logic — chỉ: đọc storage → render → xử lý user action.
 */

// =====================================================================
// Constants (kèm comment đơn vị theo R-GEN-01 / R-FE-01)
// =====================================================================
const OPT_SESSION_KEY = 'hoverai_sessions';           // phải khớp với SESSION_STORAGE_KEY trong config.js
const OPT_API_KEY_KEY = 'hoverai_gemini_key';         // khóa lưu API key tương thích ngược
const OPT_LLM_SETTINGS_KEY = 'hoverai_llm_settings';  // khóa lưu cấu hình đa mô hình (provider, model, base_url, keys)
const OPT_HOVER_TRIGGER_KEY = 'hoverai_hover_trigger'; // khóa lưu cấu hình phím kích hoạt Hover (khớp HOVER_TRIGGER_STORAGE_KEY)
const DEFAULT_HOVER_TRIGGER_MODE = 'alt';             // phím kích hoạt mặc định: Alt / Option
const HOVER_TRIGGER_LABELS = {
    alt: 'Alt / Option + Hover',
    ctrl: 'Ctrl + Hover',
    shift: 'Shift + Hover',
    meta: 'Cmd (⌘) / Windows + Hover',
    alt_shift: 'Alt + Shift + Hover',
    ctrl_shift: 'Ctrl + Shift + Hover',
    custom: 'Phím tự chọn + Hover',
};
const OPT_MAX_SESSIONS = 100;                         // số phiên tối đa lưu trữ (phiên)
const OPT_SUMMARY_MAX = 200;                          // max ký tự preview summary trên card (chars)
const OPT_TITLE_MAX = 80;                             // max ký tự title trên card (chars)
const OPT_MODAL_TITLE_MAX = 60;                       // max ký tự title trong hộp thoại xác nhận xóa (chars)
const OPT_DEBOUNCE_MS = 250;                          // debounce tìm kiếm (ms)
const OPT_STATUS_TIMEOUT_MS = 3000;                   // thời gian tự ẩn thông báo trạng thái (ms)
const OPT_MS_PER_DAY = 86_400_000;                    // số mili-giây trong 1 ngày (ms)
const OPT_DAYS_IN_WEEK = 7;                           // số ngày trong bộ lọc tuần (ngày)
const OPT_DAYS_IN_MONTH = 30;                         // số ngày trong bộ lọc tháng (ngày)

const DEFAULT_PROVIDER = 'gemini';
const CUSTOM_MODEL_OPTION = '__custom__';             // giá trị đại diện tùy chọn tự nhập tên model khác
const DEFAULT_MODEL_BY_PROVIDER = {
    gemini: 'gemini-3.5-flash-lite',
    openai: 'gpt-4o-mini',
    anthropic: 'claude-3-5-haiku-latest',
    openrouter: 'deepseek/deepseek-chat',
    groq: 'llama-3.3-70b-versatile',
    deepseek: 'deepseek-chat',
    ollama: 'llama3.2',
    custom: 'gpt-4o-mini',
};

const PROVIDER_META = {
    gemini: {
        label: 'Google Gemini',
        defaultBaseUrl: '',
        baseUrlPlaceholder: 'Mặc định: Google Generative Language API',
        keyPlaceholder: 'AIzaSy...',
        helpHtml: 'Lấy key tại <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener">Google AI Studio</a>',
        requiresKey: true,
        models: [
            'gemini-3.5-flash-lite',
            'gemini-3.5-flash',
            'gemini-2.5-flash',
            'gemini-2.5-pro',
            'gemini-2.0-flash',
        ],
    },
    openai: {
        label: 'OpenAI',
        defaultBaseUrl: 'https://api.openai.com/v1',
        baseUrlPlaceholder: 'https://api.openai.com/v1',
        keyPlaceholder: 'sk-proj-...',
        helpHtml: 'Lấy key tại <a href="https://platform.openai.com/api-keys" target="_blank" rel="noopener">OpenAI Platform</a>',
        requiresKey: true,
        models: [
            'gpt-4o-mini',
            'gpt-4o',
            'gpt-4.1-mini',
            'gpt-4.1',
            'o3-mini',
        ],
    },
    anthropic: {
        label: 'Anthropic Claude',
        defaultBaseUrl: 'https://api.anthropic.com/v1',
        baseUrlPlaceholder: 'https://api.anthropic.com/v1',
        keyPlaceholder: 'sk-ant-api03-...',
        helpHtml: 'Lấy key tại <a href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener">Anthropic Console</a>',
        requiresKey: true,
        models: [
            'claude-3-5-haiku-latest',
            'claude-3-7-sonnet-latest',
            'claude-sonnet-4-20250514',
        ],
    },
    openrouter: {
        label: 'OpenRouter',
        defaultBaseUrl: 'https://openrouter.ai/api/v1',
        baseUrlPlaceholder: 'https://openrouter.ai/api/v1',
        keyPlaceholder: 'sk-or-v1-...',
        helpHtml: 'Lấy key tại <a href="https://openrouter.ai/keys" target="_blank" rel="noopener">OpenRouter Keys</a>',
        requiresKey: true,
        models: [
            'deepseek/deepseek-chat',
            'deepseek/deepseek-r1',
            'anthropic/claude-3.5-sonnet',
            'openai/gpt-4o-mini',
            'google/gemini-2.5-flash',
            'meta-llama/llama-3.3-70b-instruct',
        ],
    },
    groq: {
        label: 'Groq Cloud',
        defaultBaseUrl: 'https://api.groq.com/openai/v1',
        baseUrlPlaceholder: 'https://api.groq.com/openai/v1',
        keyPlaceholder: 'gsk_...',
        helpHtml: 'Lấy key tại <a href="https://console.groq.com/keys" target="_blank" rel="noopener">Groq Console</a>',
        requiresKey: true,
        models: [
            'llama-3.3-70b-versatile',
            'llama-3.1-8b-instant',
            'deepseek-r1-distill-llama-70b',
            'mixtral-8x7b-32768',
        ],
    },
    deepseek: {
        label: 'DeepSeek',
        defaultBaseUrl: 'https://api.deepseek.com/v1',
        baseUrlPlaceholder: 'https://api.deepseek.com/v1',
        keyPlaceholder: 'sk-...',
        helpHtml: 'Lấy key tại <a href="https://platform.deepseek.com/api_keys" target="_blank" rel="noopener">DeepSeek Platform</a>',
        requiresKey: true,
        models: [
            'deepseek-chat',
            'deepseek-reasoner',
        ],
    },
    ollama: {
        label: 'Ollama Local',
        defaultBaseUrl: 'http://127.0.0.1:11434/v1',
        baseUrlPlaceholder: 'http://127.0.0.1:11434/v1',
        keyPlaceholder: 'Không bắt buộc (để trống cho Ollama local)',
        helpHtml: 'Chạy cục bộ qua <code>ollama serve</code> (không cần API Key)',
        requiresKey: false,
        models: [
            'llama3.2',
            'qwen2.5:7b',
            'deepseek-r1:8b',
            'gemma2:9b',
            'mistral',
        ],
    },
    custom: {
        label: 'Custom OpenAI-Compatible',
        defaultBaseUrl: '',
        baseUrlPlaceholder: 'Nhập Base URL (VD: https://your-proxy.com/v1 hoặc http://localhost:1234/v1)',
        keyPlaceholder: 'Nhập API Key (nếu endpoint yêu cầu)',
        helpHtml: 'Hỗ trợ mọi server chuẩn OpenAI Chat Completions (LM Studio, vLLM, LiteLLM...)',
        requiresKey: false,
        models: [
            'gpt-4o-mini',
            'local-model',
        ],
    },
};

// =====================================================================
// State
// =====================================================================
let allSessions = [];
let filteredSessions = [];
let searchDebounceTimer = null;
let llmSettingsState = {
    provider: DEFAULT_PROVIDER,
    model: DEFAULT_MODEL_BY_PROVIDER[DEFAULT_PROVIDER],
    base_url: '',
    api_key: '',
    keys_by_provider: {},
    models_by_provider: {},
    base_urls_by_provider: {},
};
let hoverTriggerState = {
    mode: DEFAULT_HOVER_TRIGGER_MODE,
    customKey: '',
    customCode: '',
    customLabel: '',
};

// =====================================================================
// DOM refs
// =====================================================================
const $ = (id) => document.getElementById(id);
const sessionList      = $('session-list');
const emptyState       = $('empty-state');
const searchInput      = $('search-input');
const searchClear      = $('search-clear');
const filterType       = $('filter-type');
const filterDate       = $('filter-date');
const deleteAllBtn     = $('delete-all-btn');
const statTotal        = $('stat-total');
const statArticles     = $('stat-articles');
const statVideos       = $('stat-videos');
const statProducts     = $('stat-products');
const sessionCount     = $('session-count-label');
const maxDisplay       = $('max-sessions-display');

const llmProviderSelect = $('llm-provider');
const llmModelSelect    = $('llm-model-select');
const llmModelInput     = $('llm-model');
const llmBaseUrlInput   = $('llm-base-url');
const providerKeyHelp   = $('provider-key-help');
const apiKeyInput       = $('api-key-input');
const apiKeyToggle      = $('api-key-toggle');
const apiKeySave        = $('api-key-save');
const llmResetBtn       = $('llm-reset-btn');
const apiKeyStatus      = $('api-key-status');
const infoAiEngine      = $('info-ai-engine');
const hoverTriggerMode  = $('hover-trigger-mode');
const hoverCustomField  = $('hover-custom-key-field');
const hoverCustomInput  = $('hover-custom-key');
const hoverTriggerSave  = $('hover-trigger-save');
const hoverTriggerReset = $('hover-trigger-reset');
const hoverTriggerStatus = $('hover-trigger-status');
const infoHoverTrigger  = $('info-hover-trigger');

const exportBtn        = $('export-btn');
const clearBtn         = $('clear-storage-btn');
const storageStatus    = $('storage-status');

const confirmModal     = $('confirm-modal');
const modalTitle       = $('modal-title');
const modalBody        = $('modal-body');
const modalCancel      = $('modal-cancel');
const modalConfirm     = $('modal-confirm');

// =====================================================================
// Utils
// =====================================================================
function formatDate(isoString) {
    if (!isoString) return '';
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return '';
    return d.toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' });
}

function truncate(str, max) {
    if (!str) return '';
    return str.length > max ? str.slice(0, max) + '…' : str;
}

function typeBadge(type) {
    const map = {
        article: { emoji: '📰', label: 'Bài viết', cls: 'type-article' },
        video:   { emoji: '🎬', label: 'Video',    cls: 'type-video' },
        product: { emoji: '🛒', label: 'Sản phẩm', cls: 'type-product' },
    };
    return map[type] || { emoji: '🔗', label: 'Khác', cls: 'type-unknown' };
}

function matchesDateFilter(session, filterValue) {
    if (!filterValue) return true;
    const date = new Date(session.updated_at || session.created_at);
    if (isNaN(date.getTime())) return true;
    const now = new Date();
    const diffMs = now - date;
    if (filterValue === 'today') return diffMs < OPT_MS_PER_DAY;
    if (filterValue === 'week')  return diffMs < OPT_DAYS_IN_WEEK * OPT_MS_PER_DAY;
    if (filterValue === 'month') return diffMs < OPT_DAYS_IN_MONTH * OPT_MS_PER_DAY;
    return true;
}

function showStatus(el, msg, isOk) {
    el.textContent = msg;
    el.className = 'status-msg ' + (isOk ? 'status-ok' : 'status-err');
    el.style.display = 'block';
    setTimeout(() => { el.style.display = 'none'; }, OPT_STATUS_TIMEOUT_MS);
}

// =====================================================================
// Storage helpers
// =====================================================================
function storageSessions() {
    return new Promise((resolve) => {
        chrome.storage.local.get([OPT_SESSION_KEY], (result) => {
            const raw = result[OPT_SESSION_KEY];
            resolve(Array.isArray(raw) ? raw : []);
        });
    });
}

function saveSessionsToStorage(sessions) {
    return new Promise((resolve, reject) => {
        chrome.storage.local.set({ [OPT_SESSION_KEY]: sessions }, () => {
            if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
            else resolve();
        });
    });
}

function loadLlmSettingsFromStorage() {
    return new Promise((resolve) => {
        chrome.storage.local.get([OPT_LLM_SETTINGS_KEY, OPT_API_KEY_KEY], (result) => {
            const legacyKey = (result?.[OPT_API_KEY_KEY] || '').trim();
            const saved = result?.[OPT_LLM_SETTINGS_KEY];
            if (saved && typeof saved === 'object') {
                const provider = PROVIDER_META[saved.provider] ? saved.provider : DEFAULT_PROVIDER;
                const keysByProvider = Object.assign({}, saved.keys_by_provider || {});
                if (legacyKey && !keysByProvider.gemini) {
                    keysByProvider.gemini = legacyKey;
                }
                const modelsByProvider = Object.assign({}, saved.models_by_provider || {});
                const baseUrlsByProvider = Object.assign({}, saved.base_urls_by_provider || {});
                resolve({
                    provider,
                    model: saved.model || modelsByProvider[provider] || DEFAULT_MODEL_BY_PROVIDER[provider],
                    base_url: saved.base_url ?? baseUrlsByProvider[provider] ?? PROVIDER_META[provider].defaultBaseUrl,
                    api_key: saved.api_key ?? keysByProvider[provider] ?? '',
                    keys_by_provider: keysByProvider,
                    models_by_provider: modelsByProvider,
                    base_urls_by_provider: baseUrlsByProvider,
                });
                return;
            }
            resolve({
                provider: DEFAULT_PROVIDER,
                model: DEFAULT_MODEL_BY_PROVIDER[DEFAULT_PROVIDER],
                base_url: '',
                api_key: legacyKey,
                keys_by_provider: legacyKey ? { gemini: legacyKey } : {},
                models_by_provider: { gemini: DEFAULT_MODEL_BY_PROVIDER[DEFAULT_PROVIDER] },
                base_urls_by_provider: {},
            });
        });
    });
}

function saveLlmSettingsToStorage(settingsObj) {
    return new Promise((resolve, reject) => {
        chrome.storage.local.set(
            {
                [OPT_LLM_SETTINGS_KEY]: settingsObj,
                [OPT_API_KEY_KEY]: settingsObj.api_key || '',
            },
            () => {
                if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
                else resolve();
            },
        );
    });
}

function loadHoverTriggerFromStorage() {
    return new Promise((resolve) => {
        chrome.storage.local.get([OPT_HOVER_TRIGGER_KEY], (result) => {
            const saved = result?.[OPT_HOVER_TRIGGER_KEY];
            if (saved && typeof saved === 'object' && HOVER_TRIGGER_LABELS[saved.mode]) {
                resolve({
                    mode: saved.mode,
                    customKey: saved.customKey || '',
                    customCode: saved.customCode || '',
                    customLabel: saved.customLabel || '',
                });
                return;
            }
            resolve({
                mode: DEFAULT_HOVER_TRIGGER_MODE,
                customKey: '',
                customCode: '',
                customLabel: '',
            });
        });
    });
}

function saveHoverTriggerToStorage(triggerObj) {
    return new Promise((resolve, reject) => {
        chrome.storage.local.set({ [OPT_HOVER_TRIGGER_KEY]: triggerObj }, () => {
            if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
            else resolve();
        });
    });
}

function formatCustomKeyLabel(event) {
    if (event.key === ' ') return 'Space';
    if (event.key && event.key.length === 1) return event.key.toUpperCase();
    return event.key || event.code || '';
}

function renderHoverTriggerControls(state) {
    const mode = HOVER_TRIGGER_LABELS[state?.mode] ? state.mode : DEFAULT_HOVER_TRIGGER_MODE;
    hoverTriggerMode.value = mode;
    hoverCustomField.style.display = mode === 'custom' ? 'flex' : 'none';
    hoverCustomInput.value = state?.customLabel || '';
    if (infoHoverTrigger) {
        infoHoverTrigger.textContent = mode === 'custom' && state?.customLabel
            ? `${state.customLabel} + Hover`
            : (HOVER_TRIGGER_LABELS[mode] || HOVER_TRIGGER_LABELS[DEFAULT_HOVER_TRIGGER_MODE]);
    }
}

// =====================================================================
// LLM Settings UI Rendering
// =====================================================================
function updateInfoAiEngineDisplay(provider, model) {
    const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;
    const displayModel = model || DEFAULT_MODEL_BY_PROVIDER[provider] || 'default';
    if (infoAiEngine) {
        infoAiEngine.textContent = `${meta.label} (${displayModel})`;
    }
}

function syncModelControls(provider, targetModel) {
    const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;
    const effectiveModel = (targetModel || '').trim() || DEFAULT_MODEL_BY_PROVIDER[provider] || '';
    llmModelInput.value = effectiveModel;

    if (meta.models.includes(effectiveModel)) {
        llmModelSelect.value = effectiveModel;
        llmModelInput.style.display = 'none';
    } else {
        llmModelSelect.value = CUSTOM_MODEL_OPTION;
        llmModelInput.style.display = 'block';
    }
    updateInfoAiEngineDisplay(provider, effectiveModel);
}

function renderProviderFields(provider) {
    const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;

    // Đổ toàn bộ danh sách model của provider vào dropdown + tùy chọn tự nhập
    llmModelSelect.replaceChildren();
    for (const modelName of meta.models) {
        const option = document.createElement('option');
        option.value = modelName;
        option.textContent = modelName;
        llmModelSelect.appendChild(option);
    }
    const customOption = document.createElement('option');
    customOption.value = CUSTOM_MODEL_OPTION;
    customOption.textContent = '✏️ Tự nhập tên model khác...';
    llmModelSelect.appendChild(customOption);

    // Set saved or default model for this provider
    const savedModel = llmSettingsState.models_by_provider?.[provider];
    syncModelControls(provider, savedModel || DEFAULT_MODEL_BY_PROVIDER[provider] || '');

    // Set saved or default base URL for this provider
    const savedBaseUrl = llmSettingsState.base_urls_by_provider?.[provider];
    llmBaseUrlInput.value = savedBaseUrl !== undefined ? savedBaseUrl : meta.defaultBaseUrl;
    llmBaseUrlInput.placeholder = meta.baseUrlPlaceholder;

    // Set saved API key for this provider
    const savedKey = llmSettingsState.keys_by_provider?.[provider] || '';
    apiKeyInput.value = savedKey;
    apiKeyInput.placeholder = meta.keyPlaceholder;
    providerKeyHelp.innerHTML = meta.helpHtml;
}

// =====================================================================
// History Render
// =====================================================================
function applyFilters() {
    const query = searchInput.value.trim().toLowerCase();
    const typeVal = filterType.value;
    const dateVal = filterDate.value;

    filteredSessions = allSessions.filter((s) => {
        if (typeVal && s.content_type !== typeVal) return false;
        if (!matchesDateFilter(s, dateVal)) return false;
        if (query) {
            const haystack = ((s.title || '') + ' ' + (s.url || '') + ' ' + (s.summary || '')).toLowerCase();
            if (!haystack.includes(query)) return false;
        }
        return true;
    });

    renderList();
}

function renderList() {
    Array.from(sessionList.children).forEach((el) => {
        if (el !== emptyState) el.remove();
    });

    if (filteredSessions.length === 0) {
        emptyState.style.display = 'flex';
        return;
    }
    emptyState.style.display = 'none';

    const sorted = [...filteredSessions].sort((a, b) =>
        (b.updated_at || b.created_at || '').localeCompare(a.updated_at || a.created_at || '')
    );

    for (const session of sorted) {
        sessionList.appendChild(buildCard(session));
    }
}

function buildCard(session) {
    const badge = typeBadge(session.content_type);
    const card = document.createElement('div');
    card.className = 'session-card';
    card.dataset.id = session.id;

    const security = session.security;
    const secIcon = security?.is_safe === false ? '🔴' : (security?.is_safe === true ? '🟢' : '');

    card.innerHTML = `
        <div class="session-type-badge">${badge.emoji}</div>
        <div class="session-body">
            <div class="session-title">${escHtml(truncate(session.title || session.url, OPT_TITLE_MAX))}</div>
            <a class="session-url" href="${escHtml(session.url)}" target="_blank" rel="noopener" title="${escHtml(session.url)}">${escHtml(session.url)}</a>
            <div class="session-summary">${escHtml(truncate(session.summary || '', OPT_SUMMARY_MAX))}</div>
            <div class="session-meta">
                <span class="type-pill ${badge.cls}">${badge.label}</span>
                ${secIcon ? `<span title="Trạng thái bảo mật">${secIcon}</span>` : ''}
                <span class="session-date">${formatDate(session.updated_at || session.created_at)}</span>
            </div>
        </div>
        <div class="session-actions">
            <button class="icon-btn delete-btn" data-id="${escHtml(session.id)}" title="Xóa phiên này">🗑</button>
        </div>
    `;
    return card;
}

function escHtml(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function updateStats() {
    const total    = allSessions.length;
    const articles = allSessions.filter((s) => s.content_type === 'article').length;
    const videos   = allSessions.filter((s) => s.content_type === 'video').length;
    const products = allSessions.filter((s) => s.content_type === 'product').length;

    statTotal.textContent    = total;
    statArticles.textContent = articles;
    statVideos.textContent   = videos;
    statProducts.textContent = products;
    sessionCount.textContent = `${total} phiên đã lưu`;
}

// =====================================================================
// Load
// =====================================================================
async function loadSessions() {
    allSessions = await storageSessions();
    updateStats();
    applyFilters();
}

// =====================================================================
// Delete handlers
// =====================================================================
function openConfirmModal(title, body, onConfirm) {
    modalTitle.textContent = title;
    modalBody.textContent  = body;
    confirmModal.style.display = 'flex';
    modalConfirm.onclick = () => {
        confirmModal.style.display = 'none';
        onConfirm();
    };
}

async function deleteSession(id) {
    allSessions = allSessions.filter((s) => s.id !== id);
    await saveSessionsToStorage(allSessions);
    updateStats();
    applyFilters();
}

async function deleteAllSessions() {
    allSessions = [];
    await saveSessionsToStorage([]);
    updateStats();
    applyFilters();
}

// =====================================================================
// Tab switching
// =====================================================================
function activateTab(tabName) {
    document.querySelectorAll('.nav-item').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.tab === tabName);
    });
    document.querySelectorAll('.tab-section').forEach((sec) => {
        sec.classList.toggle('active', sec.id === `tab-${tabName}`);
    });
}

// =====================================================================
// Event listeners
// =====================================================================
document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.addEventListener('click', () => activateTab(btn.dataset.tab));
});

searchInput.addEventListener('input', () => {
    searchClear.style.display = searchInput.value ? 'inline-block' : 'none';
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = setTimeout(applyFilters, OPT_DEBOUNCE_MS);
});

searchClear.addEventListener('click', () => {
    searchInput.value = '';
    searchClear.style.display = 'none';
    applyFilters();
});

filterType.addEventListener('change', applyFilters);
filterDate.addEventListener('change', applyFilters);

deleteAllBtn.addEventListener('click', () => {
    if (allSessions.length === 0) return;
    openConfirmModal(
        'Xóa toàn bộ lịch sử',
        `Bạn có chắc muốn xóa tất cả ${allSessions.length} phiên? Hành động này không thể hoàn tác.`,
        deleteAllSessions,
    );
});

sessionList.addEventListener('click', (event) => {
    const btn = event.target.closest('.delete-btn');
    if (!btn) return;
    const id = btn.dataset.id;
    const session = allSessions.find((s) => s.id === id);
    openConfirmModal(
        'Xóa phiên này',
        `Bạn có chắc muốn xóa phiên "${truncate(session?.title || session?.url || id, OPT_MODAL_TITLE_MAX)}"?`,
        () => deleteSession(id),
    );
});

modalCancel.addEventListener('click', () => {
    confirmModal.style.display = 'none';
});
confirmModal.addEventListener('click', (e) => {
    if (e.target === confirmModal) confirmModal.style.display = 'none';
});

// ===== Multi-Model AI Settings tab =====
llmProviderSelect.addEventListener('change', () => {
    // Lưu tạm giá trị đang nhập của provider trước đó vào state bộ nhớ
    const prevProvider = llmSettingsState.provider;
    llmSettingsState.models_by_provider[prevProvider] = llmModelInput.value.trim();
    llmSettingsState.base_urls_by_provider[prevProvider] = llmBaseUrlInput.value.trim();
    llmSettingsState.keys_by_provider[prevProvider] = apiKeyInput.value.trim();

    const nextProvider = llmProviderSelect.value;
    llmSettingsState.provider = nextProvider;
    renderProviderFields(nextProvider);
});

llmModelSelect.addEventListener('change', () => {
    const provider = llmProviderSelect.value;
    if (llmModelSelect.value === CUSTOM_MODEL_OPTION) {
        llmModelInput.style.display = 'block';
        const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;
        if (meta.models.includes(llmModelInput.value.trim())) {
            llmModelInput.value = '';
        }
        llmModelInput.focus();
    } else {
        llmModelInput.style.display = 'none';
        llmModelInput.value = llmModelSelect.value;
    }
    updateInfoAiEngineDisplay(provider, llmModelInput.value.trim());
});

llmModelInput.addEventListener('input', () => {
    updateInfoAiEngineDisplay(llmProviderSelect.value, llmModelInput.value.trim());
});

apiKeyToggle.addEventListener('click', () => {
    if (apiKeyInput.type === 'password') {
        apiKeyInput.type = 'text';
        apiKeyToggle.textContent = '🙈';
    } else {
        apiKeyInput.type = 'password';
        apiKeyToggle.textContent = '👁';
    }
});

apiKeySave.addEventListener('click', async () => {
    const provider = llmProviderSelect.value;
    const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;
    const model = llmModelInput.value.trim() || DEFAULT_MODEL_BY_PROVIDER[provider];
    const baseUrl = llmBaseUrlInput.value.trim();
    const key = apiKeyInput.value.trim();

    if (meta.requiresKey && !key) {
        showStatus(apiKeyStatus, `Vui lòng nhập API Key cho ${meta.label} trước khi lưu.`, false);
        return;
    }
    if (provider === 'custom' && !baseUrl) {
        showStatus(apiKeyStatus, 'Vui lòng nhập Base URL cho Endpoint tùy chỉnh.', false);
        return;
    }

    llmSettingsState.provider = provider;
    llmSettingsState.model = model;
    llmSettingsState.base_url = baseUrl;
    llmSettingsState.api_key = key;
    llmSettingsState.models_by_provider[provider] = model;
    llmSettingsState.base_urls_by_provider[provider] = baseUrl;
    llmSettingsState.keys_by_provider[provider] = key;

    try {
        await saveLlmSettingsToStorage(llmSettingsState);
        updateInfoAiEngineDisplay(provider, model);
        showStatus(
            apiKeyStatus,
            `✅ Đã lưu cấu hình: ${meta.label} — Model "${model}"`,
            true,
        );
    } catch (err) {
        showStatus(apiKeyStatus, `❌ Lỗi: ${err.message}`, false);
    }
});

llmResetBtn.addEventListener('click', async () => {
    const provider = llmProviderSelect.value;
    const meta = PROVIDER_META[provider] || PROVIDER_META.gemini;
    syncModelControls(provider, DEFAULT_MODEL_BY_PROVIDER[provider]);
    llmBaseUrlInput.value = meta.defaultBaseUrl;
    showStatus(apiKeyStatus, `Đã đặt lại Model và Base URL mặc định cho ${meta.label}. Nhấn Lưu để áp dụng.`, true);
});

// ===== Hover Trigger Key Settings =====
hoverTriggerMode.addEventListener('change', () => {
    hoverTriggerState.mode = hoverTriggerMode.value;
    renderHoverTriggerControls(hoverTriggerState);
    if (hoverTriggerState.mode === 'custom' && !hoverTriggerState.customLabel) {
        hoverCustomInput.focus();
    }
});

hoverCustomInput.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
        hoverCustomInput.blur();
        return;
    }
    if (event.key === 'Tab') return;
    event.preventDefault();
    hoverTriggerState.customKey = event.key || '';
    hoverTriggerState.customCode = event.code || '';
    hoverTriggerState.customLabel = formatCustomKeyLabel(event);
    renderHoverTriggerControls(hoverTriggerState);
});

hoverTriggerSave.addEventListener('click', async () => {
    const mode = hoverTriggerMode.value;
    if (mode === 'custom' && !hoverTriggerState.customCode && !hoverTriggerState.customKey) {
        showStatus(hoverTriggerStatus, 'Vui lòng nhấn vào ô phím tự chọn rồi bấm một phím trên bàn phím.', false);
        hoverCustomInput.focus();
        return;
    }
    const toSave = {
        mode,
        customKey: hoverTriggerState.customKey || '',
        customCode: hoverTriggerState.customCode || '',
        customLabel: hoverTriggerState.customLabel || '',
    };
    try {
        await saveHoverTriggerToStorage(toSave);
        hoverTriggerState = toSave;
        renderHoverTriggerControls(hoverTriggerState);
        showStatus(hoverTriggerStatus, `✅ Đã lưu phím kích hoạt: ${infoHoverTrigger.textContent}`, true);
    } catch (err) {
        showStatus(hoverTriggerStatus, `❌ Lỗi: ${err.message}`, false);
    }
});

hoverTriggerReset.addEventListener('click', async () => {
    const defaultState = {
        mode: DEFAULT_HOVER_TRIGGER_MODE,
        customKey: '',
        customCode: '',
        customLabel: '',
    };
    try {
        await saveHoverTriggerToStorage(defaultState);
        hoverTriggerState = defaultState;
        renderHoverTriggerControls(hoverTriggerState);
        showStatus(hoverTriggerStatus, `Đã đặt lại phím mặc định (${HOVER_TRIGGER_LABELS[DEFAULT_HOVER_TRIGGER_MODE]}).`, true);
    } catch (err) {
        showStatus(hoverTriggerStatus, `❌ Lỗi: ${err.message}`, false);
    }
});

exportBtn.addEventListener('click', () => {
    const json = JSON.stringify(allSessions, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = `hoverai-sessions-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
});

clearBtn.addEventListener('click', () => {
    openConfirmModal(
        'Xóa toàn bộ dữ liệu',
        'Hành động này sẽ xóa toàn bộ lịch sử phiên và không thể hoàn tác.',
        async () => {
            await deleteAllSessions();
            showStatus(storageStatus, '✅ Đã xóa toàn bộ dữ liệu.', true);
        },
    );
});

// =====================================================================
// Init
// =====================================================================
async function init() {
    maxDisplay.textContent = OPT_MAX_SESSIONS;

    llmSettingsState = await loadLlmSettingsFromStorage();
    llmProviderSelect.value = llmSettingsState.provider;
    renderProviderFields(llmSettingsState.provider);
    if (llmSettingsState.model) {
        syncModelControls(llmSettingsState.provider, llmSettingsState.model);
    }
    if (llmSettingsState.base_url !== undefined) {
        llmBaseUrlInput.value = llmSettingsState.base_url;
    }
    if (llmSettingsState.api_key !== undefined) {
        apiKeyInput.value = llmSettingsState.api_key;
    }
    updateInfoAiEngineDisplay(llmSettingsState.provider, llmModelInput.value.trim());

    hoverTriggerState = await loadHoverTriggerFromStorage();
    renderHoverTriggerControls(hoverTriggerState);

    await loadSessions();
}

init();
