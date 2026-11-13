async function fetchJson(path, body, timeoutMs = API_TIMEOUT_MS) {
    return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => reject(new Error('REQUEST_TIMEOUT')), timeoutMs);
        chrome.runtime.sendMessage({ type: 'hoverai-api-request', path, body }, (response) => {
            clearTimeout(timeoutId);
            if (chrome.runtime.lastError) {
                reject(new Error(chrome.runtime.lastError.message));
                return;
            }
            if (!response || !response.ok) {
                reject(new Error(response?.error || 'API_REQUEST_FAILED'));
                return;
            }
            resolve(response.data);
        });
    });
}

async function checkSecurity(linkData) {
    const [safety, phishing] = await Promise.all([
        fetchJson('/api/check-url-safety', { url: linkData.href }),
        fetchJson('/api/check-phishing', {
            href_url: linkData.href,
            anchor_text: linkData.text,
        }),
    ]);
    return { safety, phishing };
}
