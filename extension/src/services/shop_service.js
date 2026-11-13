function parseShopeeIds(url) {
    const match = url.match(/-i\.(\d+)\.(\d+)/);
    return match ? { shopId: match[1], itemId: match[2] } : null;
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
                const price = rawPrice !== null
                    ? (rawPrice / 100000).toLocaleString('vi-VN') + '₫'
                    : null;
                const rating = item.item_rating?.rating_star
                    ? item.item_rating.rating_star.toFixed(1) + '/5'
                    : null;
                resolve({
                    name: item.name || null,
                    price_display: price,
                    rating_display: rating,
                    image_url: item.image
                        ? `https://down-vn.img.susercontent.com/file/${item.image}`
                        : null,
                    brand: item.brand || null,
                    description: (item.description || '').slice(0, SHOP_DESCRIPTION_MAX_CHARS) || null,
                });
            },
        );
    });
}
