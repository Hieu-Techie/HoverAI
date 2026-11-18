function storageGetLlmConfig() {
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
                const provider = (saved.provider || '').trim() || undefined;
                const model = (saved.model || '').trim() || undefined;
                const baseUrl = (saved.base_url || '').trim() || undefined;
                const apiKey = (saved.api_key || legacyKey || '').trim() || undefined;
                resolve({
                    gemini_api_key: apiKey,
                    llm_provider: provider,
                    llm_model: model,
                    llm_base_url: baseUrl,
                });
                return;
            }
            resolve({
                gemini_api_key: legacyKey || undefined,
                llm_provider: undefined,
                llm_model: undefined,
                llm_base_url: undefined,
            });
        });
    });
}

function storageGetApiKey() {
    return storageGetLlmConfig().then((cfg) => cfg.gemini_api_key);
}

function storageGetSessions() {
    return new Promise((resolve, reject) => {
        chrome.storage.local.get([SESSION_STORAGE_KEY], (result) => {
            if (chrome.runtime.lastError) {
                reject(new Error(chrome.runtime.lastError.message));
                return;
            }
            const sessions = Array.isArray(result[SESSION_STORAGE_KEY]) ? result[SESSION_STORAGE_KEY] : [];
            let migrated = false;
            for (const session of sessions) {
                if (Object.prototype.hasOwnProperty.call(session, 'conversation')) {
                    delete session.conversation;
                    migrated = true;
                }
                if (Object.prototype.hasOwnProperty.call(session, 'messages')) {
                    delete session.messages;
                    migrated = true;
                }
            }
            if (!migrated) {
                resolve(sessions);
                return;
            }
            chrome.storage.local.set({ [SESSION_STORAGE_KEY]: sessions }, () => {
                if (chrome.runtime.lastError) {
                    reject(new Error(chrome.runtime.lastError.message));
                    return;
                }
                resolve(sessions);
            });
        });
    });
}

function storageSetSessions(sessions) {
    return new Promise((resolve, reject) => {
        chrome.storage.local.set({ [SESSION_STORAGE_KEY]: sessions }, () => {
            if (chrome.runtime.lastError) {
                reject(new Error(chrome.runtime.lastError.message));
                return;
            }
            resolve();
        });
    });
}

function enqueueStorageWrite(operation) {
    const result = storageWriteQueue.then(operation);
    storageWriteQueue = result.catch(() => undefined);
    return result;
}

function createSessionId() {
    if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
    return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function sessionTimestamp() {
    return new Date().toISOString();
}

function trimSessions(sessions) {
    return sessions
        .sort((left, right) => right.updated_at.localeCompare(left.updated_at))
        .slice(0, MAX_STORED_SESSIONS);
}

function saveAnalysisSession(linkData, content, securityResult = null) {
    return enqueueStorageWrite(async () => {
        const sessions = await storageGetSessions();
        const url = content.url || linkData.href;
        const now = sessionTimestamp();
        const existing = sessions.find((session) => session.url === url);
        const session = existing || {
            id: createSessionId(),
            url,
            created_at: now,
        };

        session.title = content.title || linkData.text || url;
        session.summary = content.summary || session.summary || '';
        session.content_type = content.content_type || 'unknown';
        session.metadata = content.metadata || session.metadata || {};
        session.security = securityResult || session.security || null;
        session.updated_at = now;

        const updated = sessions.filter((item) => item.id !== session.id);
        updated.push(session);
        await storageSetSessions(trimSessions(updated));
        return session.id;
    });
}
