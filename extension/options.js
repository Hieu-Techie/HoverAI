/**
 * options.js — HoverAI Dashboard (FR5.2)
 *
 * Phân tầng: đây là standalone options page script.
 * Truy cập chrome.storage.local trực tiếp (không qua content script).
 * Không có business logic — chỉ: đọc storage → render → xử lý user action.
 *
 * Layering rules (R-FE-05): state chỉ được khai báo ở đây trong options context.
 */

// =====================================================================
// Constants (không dùng config.js vì đây là options page riêng biệt)
// =====================================================================
const OPT_SESSION_KEY = 'hoverai_sessions';     // phải khớp với SESSION_STORAGE_KEY trong config.js
const OPT_API_KEY_KEY = 'hoverai_gemini_key';   // key lưu Gemini API key của user
const OPT_MAX_SESSIONS = 100;                   // phải khớp với MAX_STORED_SESSIONS
const OPT_SUMMARY_MAX = 200;                    // max ký tự preview summary trên card (chars)
const OPT_TITLE_MAX = 80;                       // max ký tự title trên card (chars)
const OPT_DEBOUNCE_MS = 250;                    // debounce tìm kiếm (ms)

// =====================================================================
// State
// =====================================================================
let allSessions = [];        // toàn bộ sessions từ storage
let filteredSessions = [];   // sessions sau khi filter/search
let searchDebounceTimer = null;
let pendingDeleteId = null;  // id session cần xóa, hoặc 'ALL'

// =====================================================================
// DOM refs
// =====================================================================
const $ = (id) => document.getElementById(id);
const sessionList   = $('session-list');
const emptyState    = $('empty-state');
const searchInput   = $('search-input');
const searchClear   = $('search-clear');
const filterType    = $('filter-type');
const filterDate    = $('filter-date');
const deleteAllBtn  = $('delete-all-btn');
const statTotal     = $('stat-total');
const statArticles  = $('stat-articles');
const statVideos    = $('stat-videos');
const statProducts  = $('stat-products');
const sessionCount  = $('session-count-label');
const maxDisplay    = $('max-sessions-display');

const apiKeyInput   = $('api-key-input');
const apiKeyToggle  = $('api-key-toggle');
const apiKeySave    = $('api-key-save');
const apiKeyStatus  = $('api-key-status');

const exportBtn     = $('export-btn');
const clearBtn      = $('clear-storage-btn');
const storageStatus = $('storage-status');

const confirmModal  = $('confirm-modal');
const modalTitle    = $('modal-title');
const modalBody     = $('modal-body');
const modalCancel   = $('modal-cancel');
const modalConfirm  = $('modal-confirm');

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
    if (filterValue === 'today') return diffMs < 86_400_000;
    if (filterValue === 'week')  return diffMs < 7 * 86_400_000;
    if (filterValue === 'month') return diffMs < 30 * 86_400_000;
    return true;
}

function showStatus(el, msg, isOk) {
    el.textContent = msg;
    el.className = 'status-msg ' + (isOk ? 'status-ok' : 'status-err');
    el.style.display = 'block';
    setTimeout(() => { el.style.display = 'none'; }, 3000);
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

function storageApiKey() {
    return new Promise((resolve) => {
        chrome.storage.local.get([OPT_API_KEY_KEY], (result) => {
            resolve(result[OPT_API_KEY_KEY] || '');
        });
    });
}

function saveApiKeyToStorage(key) {
    return new Promise((resolve, reject) => {
        chrome.storage.local.set({ [OPT_API_KEY_KEY]: key }, () => {
            if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
            else resolve();
        });
    });
}

// =====================================================================
// Render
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
    // Remove old cards (keep emptyState node)
    Array.from(sessionList.children).forEach((el) => {
        if (el !== emptyState) el.remove();
    });

    if (filteredSessions.length === 0) {
        emptyState.style.display = 'flex';
        return;
    }
    emptyState.style.display = 'none';

    // Sort newest first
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
        `Bạn có chắc muốn xóa phiên "${truncate(session?.title || session?.url || id, 60)}"?`,
        () => deleteSession(id),
    );
});

modalCancel.addEventListener('click', () => {
    confirmModal.style.display = 'none';
});
confirmModal.addEventListener('click', (e) => {
    if (e.target === confirmModal) confirmModal.style.display = 'none';
});

// ===== Settings tab =====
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
    const key = apiKeyInput.value.trim();
    if (!key) {
        showStatus(apiKeyStatus, 'Vui lòng nhập API Key trước khi lưu.', false);
        return;
    }
    try {
        await saveApiKeyToStorage(key);
        showStatus(apiKeyStatus, '✅ API Key đã được lưu thành công!', true);
    } catch (err) {
        showStatus(apiKeyStatus, `❌ Lỗi: ${err.message}`, false);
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

    // Load API key into settings field
    const savedKey = await storageApiKey();
    if (savedKey) {
        apiKeyInput.value = savedKey;
    }

    await loadSessions();
}

init();
