async function extractTargetLinkContent(linkData) {
    return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => reject(new Error('REQUEST_TIMEOUT')), CONTENT_API_TIMEOUT_MS);
        chrome.runtime.sendMessage({ type: 'fetch-page-html', url: linkData.href }, (htmlResponse) => {
            if (chrome.runtime.lastError || !htmlResponse?.ok || !htmlResponse?.html) {
                chrome.runtime.sendMessage(
                    {
                        type: 'hoverai-api-request',
                        path: '/api/extract-content',
                        body: { url: linkData.href },
                    },
                    (apiResponse) => {
                        clearTimeout(timeoutId);
                        if (chrome.runtime.lastError || !apiResponse?.ok) {
                            reject(new Error(apiResponse?.error || 'API_REQUEST_FAILED'));
                        } else {
                            resolve(apiResponse.data);
                        }
                    }
                );
                return;
            }

            const finalUrl = htmlResponse.finalUrl || linkData.href;
            chrome.runtime.sendMessage(
                {
                    type: 'hoverai-api-request',
                    path: '/api/extract-content-from-html',
                    body: { url: finalUrl, html: htmlResponse.html, page_title: '' },
                },
                (apiResponse) => {
                    clearTimeout(timeoutId);
                    if (chrome.runtime.lastError || !apiResponse?.ok) {
                        reject(new Error(apiResponse?.error || 'API_REQUEST_FAILED'));
                    } else {
                        resolve(apiResponse.data);
                    }
                },
            );
        });
    });
}

async function extractCurrentPageContent() {
    return fetchJson('/api/extract-content-from-html', {
        url: window.location.href,
        html: document.documentElement.outerHTML,
        page_title: document.title,
    }, CONTENT_API_TIMEOUT_MS);
}

// FR4.1: Fire-and-forget — index extracted content into ChromaDB for RAG Q&A.
// Called after every successful content extraction so the user can immediately ask questions.
const indexedContentUrls = new Set();
function indexDocumentForRag(content) {
    if (!content?.text || !content?.url) return;
    if (indexedContentUrls.has(content.url)) return;
    indexedContentUrls.add(content.url);
    chrome.runtime.sendMessage({
        type: 'hoverai-api-request',
        path: '/api/rag/add-documents',
        body: {
            url: content.url,
            text: content.text.slice(0, RAG_INDEX_MAX_CHARS),
            title: content.title || '',
            content_type: content.content_type || 'article',
        },
    }, (response) => {
        if (chrome.runtime.lastError || !response?.ok) {
            indexedContentUrls.delete(content.url);
            console.warn('HoverAI RAG indexing failed:', response?.error || chrome.runtime.lastError?.message);
        }
    });
}