async function extractTargetLinkContent(linkData) {
    const llmConfig = await storageGetLlmConfig();
    return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => reject(new Error('REQUEST_TIMEOUT')), CONTENT_API_TIMEOUT_MS);

        const fallbackToUrlExtract = () => {
            chrome.runtime.sendMessage(
                {
                    type: 'hoverai-api-request',
                    path: '/api/extract-content',
                    body: Object.assign({ url: sanitizeExtractUrl(linkData.href) }, llmConfig),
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

            const finalUrl = sanitizeExtractUrl(htmlResponse.finalUrl || linkData.href);
            chrome.runtime.sendMessage(
                {
                    type: 'hoverai-api-request',
                    path: '/api/extract-content-from-html',
                    body: Object.assign(
                        {
                            url: finalUrl,
                            html: htmlResponse.html.slice(0, PAGE_HTML_MAX_CHARS),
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
    const safeUrl = sanitizeExtractUrl(window.location.href || '');
    return fetchJson(
        '/api/extract-content-from-html',
        Object.assign(
            {
                url: safeUrl,
                html: document.documentElement.outerHTML.slice(0, PAGE_HTML_MAX_CHARS),
                page_title: (document.title || '').slice(0, ANCHOR_TEXT_MAX_CHARS),
            },
            llmConfig,
        ),
        CONTENT_API_TIMEOUT_MS,
    );
}

// FR4.1: Index extracted content (title + summary + text) into ChromaDB for RAG Q&A.
// Returns and tracks activeRagIndexPromise so chat waits if indexing is still in flight.
function indexDocumentForRag(content, forceReindex = false) {
    const hasText = Boolean(content?.text && content.text.trim());
    const hasSummary = Boolean(content?.summary && content.summary.trim());
    if (!content?.url || (!hasText && !hasSummary)) return Promise.resolve();

    const safeUrl = sanitizeExtractUrl(content.url);
    if (forceReindex) indexedContentUrls.delete(safeUrl);
    if (indexedContentUrls.has(safeUrl)) return activeRagIndexPromise;

    const parts = [];
    if (content.title) parts.push(`Tiêu đề: ${content.title}`);
    if (hasSummary) parts.push(`Tóm tắt:\n${content.summary.trim()}`);
    if (hasText) parts.push(`Nội dung:\n${content.text.trim()}`);
    const combinedText = parts.join('\n\n').slice(0, RAG_INDEX_MAX_CHARS);

    indexedContentUrls.add(safeUrl);
    activeRagIndexPromise = new Promise((resolve) => {
        chrome.runtime.sendMessage({
            type: 'hoverai-api-request',
            path: '/api/rag/add-documents',
            body: {
                url: safeUrl,
                text: combinedText,
                title: content.title || '',
                content_type: content.content_type || 'article',
            },
        }, (response) => {
            if (chrome.runtime.lastError || !response?.ok) {
                indexedContentUrls.delete(safeUrl);
                console.warn('HoverAI RAG indexing failed:', response?.error || chrome.runtime.lastError?.message);
            }
            resolve();
        });
    });
    return activeRagIndexPromise;
}
