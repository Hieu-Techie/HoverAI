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

            return extractTargetLinkContent(currentLinkData).then((content) => {

                if (analysisId !== analysisSequence) return;

                // R-FE-05: state management belongs in controller, not view

                currentVideoUrl = content.content_type === 'video' ? (content.url || null) : null;

                showContentResult(content);

                persistAnalysisSession(content, securityResult);

                indexDocumentForRag(content); // FR4.1: auto-index for RAG Q&A

                enrichShopeeResultIfNeeded(content, securityResult, analysisId);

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

                // R-FE-05: state management belongs in controller, not view

                currentVideoUrl = result.content_type === 'video' ? (result.url || window.location.href) : null;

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
