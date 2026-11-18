function parseShopeeIds(url) {
    if (!url) return null;
    const decoded = (() => {
        try { return decodeURIComponent(url); } catch { return url; }
    })();
    const slugMatch = decoded.match(/-i\.(\d+)\.(\d+)/);
    if (slugMatch) return { shopId: slugMatch[1], itemId: slugMatch[2] };

    const pathMatch = decoded.match(/\/(?:product|opaanlp|item)\/(\d+)\/(\d+)/i);
    if (pathMatch) return { shopId: pathMatch[1], itemId: pathMatch[2] };

    return null;
}

function fetchShopeeProduct(url) {
    return new Promise((resolve) => {
        const ids = parseShopeeIds(url);
        if (!ids) {
            resolve(null);
            return;
        }

        chrome.runtime.sendMessage(
            { type: 'fetch-shopee-product', shopId: ids.shopId, itemId: ids.itemId },
            (response) => {
                if (chrome.runtime.lastError || !response?.ok || !response?.data?.data?.item) {
                    resolve(null);
                    return;
                }
                const item = response.data.data.item;
                const rawPrice = item.price ?? item.price_min ?? null;
                const numericPrice = rawPrice !== null ? Math.round(rawPrice / SHOPEE_PRICE_DIVISOR) : null;
                const price = numericPrice !== null
                    ? numericPrice.toLocaleString('vi-VN') + '₫'
                    : null;
                const ratingValue = item.item_rating?.rating_star
                    ? Number(item.item_rating.rating_star.toFixed(1))
                    : null;
                const rating = ratingValue !== null ? ratingValue.toFixed(1) + '/5' : null;
                resolve({
                    name: item.name || null,
                    price_value: numericPrice,
                    price_display: price,
                    rating_value: ratingValue,
                    rating_display: rating,
                    image_url: item.image
                        ? `${SHOPEE_IMAGE_BASE_URL}${item.image}`
                        : null,
                    brand: item.brand || null,
                    description: (item.description || '').slice(0, SHOP_DESCRIPTION_MAX_CHARS) || null,
                });
            },
        );
    });
}

async function summarizeShopeeProduct(url, shopData) {
    if (!shopData?.name) return null;
    try {
        const llmConfig = await storageGetLlmConfig();
        const ldProduct = {
            '@type': 'Product',
            name: shopData.name,
            description: shopData.description || shopData.name,
        };
        if (shopData.brand) {
            ldProduct.brand = { name: shopData.brand };
        }
        if (shopData.price_value !== null && shopData.price_value !== undefined) {
            ldProduct.offers = { price: shopData.price_value, priceCurrency: 'VND' };
        }
        if (shopData.rating_value !== null && shopData.rating_value !== undefined) {
            ldProduct.aggregateRating = { ratingValue: shopData.rating_value, bestRating: 5 };
        }
        const safeJson = JSON.stringify(ldProduct).replace(/</g, '\\u003c');
        const syntheticHtml = `<html><head><script type="application/ld+json">${safeJson}</script></head><body></body></html>`;
        return await fetchJson(
            '/api/extract-product',
            Object.assign({ url: sanitizeExtractUrl(url), html: syntheticHtml }, llmConfig),
            CONTENT_API_TIMEOUT_MS,
        );
    } catch {
        return null;
    }
}
