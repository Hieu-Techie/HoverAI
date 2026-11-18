async function extractTargetLinkContent(linkData) {
    const llmConfig = await storageGetLlmConfig();
    return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => reject(new Error('REQUEST_TIMEOUT')), CONTENT_API_TIMEOUT_MS);

        const fallbackToUrlExtract = () => {
            chrome.runtime.sendMessage(
                {
                    type: 'hoverai-api-request',
                    path: '/api/extract-content',
                    body: Object.assign({ url: linkData.href }, llmConfig),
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
        };

        chrome.runtime.sendMessage({ type: 'fetch-page-html', url: linkData.href }, (htmlResponse) => {
            if (chrome.runtime.lastError || !htmlResponse?.ok || !htmlResponse?.html) {
                fallbackToUrlExtract();
                return;
            }

            const finalUrl = htmlResponse.finalUrl || linkData.href;
            chrome.runtime.sendMessage(
                {
                    type: 'hoverai-api-request',
                    path: '/api/extract-content-from-html',
                    body: Object.assign(
                        {
                            url: finalUrl,
                            html: htmlResponse.html,
                            page_title: '',
                        },
                        llmConfig,
                    ),
                },
                (apiResponse) => {
                    if (chrome.runtime.lastError || !apiResponse?.ok) {
                        // Nếu HTML tĩnh từ fetch-page-html chưa render xong (422), fallback sang /api/extract-content (có Jina Reader)
                        fallbackToUrlExtract();
                    } else {
                        clearTimeout(timeoutId);
                        resolve(apiResponse.data);
                    }
                },
            );
        });
    });
}

async function extractCurrentPageContent() {
    const llmConfig = await storageGetLlmConfig();
    const rawUrl = window.location.href || '';
    const safeUrl = /^https?:\/\//i.test(rawUrl) ? rawUrl : 'http://localhost/local-page';
    return fetchJson(
        '/api/extract-content-from-html',
        Object.assign(
            {
                url: safeUrl,
                html: document.documentElement.outerHTML,
                page_title: document.title,
            },
            llmConfig,
        ),
        CONTENT_API_TIMEOUT_MS,
    );
}

// FR4.1: Fire-and-forget — index extracted content into ChromaDB for RAG Q&A.
// Called after every successful content extraction so the user can immediately ask questions.
function indexDocumentForRag(content) {
    if (!content?.text || !content?.url) return;
    const rawUrl = content.url;
    const safeUrl = /^https?:\/\//i.test(rawUrl) ? rawUrl : 'http://localhost/local-page';
    if (indexedContentUrls.has(safeUrl)) return;
    indexedContentUrls.add(safeUrl);
    chrome.runtime.sendMessage({
        type: 'hoverai-api-request',
        path: '/api/rag/add-documents',
        body: {
            url: safeUrl,
            text: content.text.slice(0, RAG_INDEX_MAX_CHARS),
            title: content.title || '',
            content_type: content.content_type || 'article',
        },
    }, (response) => {
        if (chrome.runtime.lastError || !response?.ok) {
            indexedContentUrls.delete(safeUrl);
            console.warn('HoverAI RAG indexing failed:', response?.error || chrome.runtime.lastError?.message);
        }
    });
}
