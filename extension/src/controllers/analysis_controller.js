function isUnsafeSecurityResult(securityResult) {
    if (!securityResult) return false;
    const { safety, phishing } = securityResult;
    if (phishing?.is_phishing) return true;
    if (!safety) return false;
    const threatType = String(safety.threat_type || '');
    const cannotVerify = ['API_KEY_MISSING', 'TIMEOUT', 'UNKNOWN_ERROR'].includes(threatType)
        || threatType.startsWith('API_ERROR_');
    return safety.safe === false && !cannotVerify;
}

function analyzeHoveredLink(target, mouseEvent) {
    const urlData = extractAndNormalizeURL(target);
    const anchorText = extractAnchorText(target);
    currentLinkData = {
        href: urlData.href,
        text: anchorText,
        domain: urlData.domain,
    };
    if (!urlData.isValid) return;

    setLoadingState();
    const position = calculateSmartPosition(mouseEvent.clientX, mouseEvent.clientY);
    showPopupAt(position);

    const analysisId = ++analysisSequence;
    checkSecurity(currentLinkData)
        .then((securityResult) => {
            if (analysisId !== analysisSequence) return;
            showSecurityResult(securityResult);

            // Nếu URL bị phát hiện có mã độc (MALWARE/SOCIAL_ENGINEERING) hoặc giả mạo (Phishing),
            // dừng ngay không tải nội dung trang đích để bảo vệ người dùng và tránh lỗi 502.
            if (isUnsafeSecurityResult(securityResult)) {
                showBlockedUnsafeContent(securityResult);
                persistAnalysisSession(
                    {
                        url: currentLinkData.href,
                        title: currentLinkData.text || currentLinkData.domain || currentLinkData.href,
                        summary: securityResult.phishing?.is_phishing
                            ? securityResult.phishing.mismatch_warning
                            : `Cảnh báo: Phát hiện mối đe dọa ${securityResult.safety?.threat_type}`,
                        content_type: 'unknown',
                        metadata: {},
                    },
                    securityResult,
                );
                return;
            }

            extractTargetLinkContent(currentLinkData)
                .then((content) => {
                    if (analysisId !== analysisSequence) return;
                    showContentResult(content);
                    persistAnalysisSession(content, securityResult);
                    indexDocumentForRag(content); // FR4.1: auto-index for RAG Q&A
                    enrichShopeeResultIfNeeded(content, securityResult, analysisId);
                })
                .catch((contentError) => {
                    if (analysisId !== analysisSequence) return;
                    showContentError(contentError, securityResult);
                });
        })
        .catch((error) => {
            if (analysisId !== analysisSequence) return;
            showAnalysisConnectionError(error);
        });
}

function persistAnalysisSession(content, securityResult = null, linkData = currentLinkData) {
    saveAnalysisSession(linkData, content, securityResult)
        .catch(() => undefined);
}

function enrichShopeeResultIfNeeded(content, securityResult, analysisId) {
    const isShopeeSpa = content?.metadata?.extraction_note === 'SPA_PARTIAL'
        && /shopee\.(vn|com|co\.id|com\.my|com\.sg|ph|com\.br)/.test(currentLinkData.href);
    if (!isShopeeSpa) return;

    showShopEnrichmentLoading();
    const timeoutId = setTimeout(() => {
        if (analysisId === analysisSequence) showContentResult(content);
    }, SHOP_API_TIMEOUT_MS);

    fetchShopeeProduct(currentLinkData.href)
        .then((shopData) => {
            clearTimeout(timeoutId);
            if (analysisId !== analysisSequence) return;
            if (!shopData || !shopData.name) {
                showContentResult(content);
                return;
            }
            const enriched = Object.assign({}, content, {
                title: shopData.name,
                metadata: Object.assign({}, content.metadata, {
                    price_display: shopData.price_display,
                    rating_display: shopData.rating_display,
                    brand: shopData.brand,
                    image_url: shopData.image_url,
                    extraction_note: 'SHOPEE_API',
                }),
                text: shopData.description || content.text || '',
            });
            showContentResult(enriched);
            persistAnalysisSession(enriched, securityResult);
        })
        .catch(() => {
            clearTimeout(timeoutId);
            if (analysisId === analysisSequence) showContentResult(content);
        });
}

function analyzeCurrentPage() {
    showCurrentPageLoading();

    const analysisId = ++analysisSequence;
    extractCurrentPageContent()
        .then((result) => {
            if (analysisId === analysisSequence) {
                showCurrentPageResult(result);
                persistAnalysisSession(
                    result,
                    null,
                    { href: result.url || window.location.href, text: document.title },
                );
                indexDocumentForRag(result); // FR4.1: auto-index for RAG Q&A
            }
        })
        .catch((error) => {
            if (analysisId === analysisSequence) showContentError(error);
        });
}
