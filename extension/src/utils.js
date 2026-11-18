function extractAndNormalizeURL(linkElement) {
    // FR1.2: lấy href, xử lý URL tương đối và chỉ nhận HTTP(S).
    let href = linkElement.href || linkElement.getAttribute('href') || '';

    // Bỏ qua anchor, javascript:, mailto:, và chuỗi rỗng.
    if (!href || href.startsWith('#') || href.startsWith('javascript:') || href.startsWith('mailto:')) {
        return { href: '', normalized: '', domain: '', isValid: false };
    }

    try {
        // linkElement.href đã là absolute URL nếu là thẻ <a> thật —
        // dùng trực tiếp thay vì dùng new URL(attr, origin) để tránh lỗi file:// protocol.
        const url = new URL(href);
        if (!['http:', 'https:'].includes(url.protocol) || !url.hostname) {
            return { href: '', normalized: '', domain: '', isValid: false };
        }
        const domain = url.hostname.replace('www.', '');
        return {
            href: url.href,
            normalized: url.href.split('?')[0], // Loại bỏ query params
            domain: domain,
            isValid: true
        };
    } catch (e) {
        return { href: '', normalized: '', domain: '', isValid: false };
    }
}


function extractAnchorText(linkElement) {
    // FR1.2/FR2.2: lấy text hiển thị để detector so sánh với domain đích.
    return linkElement.textContent.trim().substring(0, ANCHOR_TEXT_MAX_CHARS);
}

function calculateSmartPosition(mouseClientX, mouseClientY) {
    // FR1.3: tính vị trí theo tọa độ chuột và lật popup khi gần cạnh màn hình.
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const offset = POPUP_OFFSET;
    const popupWidth = Math.min(POPUP_WIDTH, viewportWidth - (PADDING * 2));
    const popupHeight = Math.min(POPUP_HEIGHT, viewportHeight - (PADDING * 2));
    
    let left, top;
    
    // ========== Logic lật trái/phải ==========
    // Nếu popup sẽ tràn sang phải, đẩy sang trái
    if (mouseClientX + offset + popupWidth > viewportWidth) {
        left = Math.max(PADDING, mouseClientX - offset - popupWidth);
    } else {
        left = mouseClientX + offset;
    }
    
    // ========== Logic lật trên/dưới ==========
    // Nếu popup sẽ tràn xuống dưới, đẩy lên trên
    if (mouseClientY + offset + popupHeight > viewportHeight) {
        top = Math.max(PADDING, mouseClientY - offset - popupHeight);
    } else {
        top = mouseClientY + offset;
    }
    
    // Đảm bảo popup không tràn sang trái hoặc trên
    left = Math.max(PADDING, Math.min(left, viewportWidth - popupWidth - PADDING));
    top = Math.max(PADDING, Math.min(top, viewportHeight - popupHeight - PADDING));
    
    return { left, top };
}

function clampPopupPosition(left, top, actualWidth, actualHeight) {
    const maxLeft = Math.max(PADDING, window.innerWidth - actualWidth - PADDING);
    const maxTop = Math.max(PADDING, window.innerHeight - actualHeight - PADDING);
    return {
        left: Math.max(PADDING, Math.min(left, maxLeft)),
        top: Math.max(PADDING, Math.min(top, maxTop)),
    };
}

function sanitizeExtractUrl(rawUrl) {
    if (!rawUrl || typeof rawUrl !== 'string' || !/^https?:\/\//i.test(rawUrl)) {
        return 'http://localhost/local-page';
    }
    if (rawUrl.length <= EXTRACT_URL_MAX_CHARS) return rawUrl;
    try {
        const parsed = new URL(rawUrl);
        const baseUrl = `${parsed.origin}${parsed.pathname}`;
        if (baseUrl.length <= EXTRACT_URL_MAX_CHARS) return baseUrl;
        const shopeeMatch = parsed.pathname.match(/-i\.(\d+)\.(\d+)/);
        if (shopeeMatch) {
            const suffix = shopeeMatch[0];
            const headLen = Math.max(0, EXTRACT_URL_MAX_CHARS - suffix.length);
            return baseUrl.slice(0, headLen) + suffix;
        }
        return baseUrl.slice(0, EXTRACT_URL_MAX_CHARS);
    } catch {
        return rawUrl.slice(0, EXTRACT_URL_MAX_CHARS);
    }
}

function getSiteName(url, backendSiteName) {
    if (backendSiteName) return backendSiteName;
    try {
        const hostname = new URL(url).hostname.replace(/^www\./, '').toLowerCase();
        const knownSites = {
            'shopee.vn': 'Shopee', 'shopee.com': 'Shopee', 'shp.ee': 'Shopee',
            'lazada.vn': 'Lazada', 'lazada.com': 'Lazada',
            'tiki.vn': 'Tiki', 'sendo.vn': 'Sendo',
            'facebook.com': 'Facebook', 'fb.com': 'Facebook',
            'instagram.com': 'Instagram',
            'twitter.com': 'X (Twitter)', 'x.com': 'X (Twitter)',
            'linkedin.com': 'LinkedIn',
            'youtube.com': 'YouTube', 'youtu.be': 'YouTube',
            'tiktok.com': 'TikTok',
            'wikipedia.org': 'Wikipedia',
            'vnexpress.net': 'VnExpress', 'dantri.com.vn': 'Dân Trí',
            'tuoitre.vn': 'Tuổi Trẻ', 'thanhnien.vn': 'Thanh Niên',
            'nhandan.vn': 'Nhân Dân', 'baomoi.com': 'Báo Mới',
            'amazon.com': 'Amazon', 'ebay.com': 'eBay',
            'google.com': 'Google', 'github.com': 'GitHub',
            'express.com.vn': 'Express', 'thegioididong.com': 'Thế Giới Di Động',
            'cellphones.com.vn': 'CellphoneS', 'fptshop.com.vn': 'FPT Shop',
        };
        if (knownSites[hostname]) return knownSites[hostname];
        for (const [domain, label] of Object.entries(knownSites)) {
            if (hostname.endsWith(`.${domain}`)) return label;
        }
        const name = hostname.split('.')[0];
        return name.charAt(0).toUpperCase() + name.slice(1);
    } catch {
        return 'trang này';
    }
}

const HOVER_TRIGGER_MODIFIERS = {
    alt: (event, altFallback) => Boolean(event?.altKey || altFallback),
    ctrl: (event) => Boolean(event?.ctrlKey),
    shift: (event) => Boolean(event?.shiftKey),
    meta: (event) => Boolean(event?.metaKey),
    alt_shift: (event) => Boolean(event?.altKey && event?.shiftKey),
    ctrl_shift: (event) => Boolean(event?.ctrlKey && event?.shiftKey),
};

function matchesCustomTriggerKey(keyboardEvent, triggerConfig) {
    if (!keyboardEvent || !triggerConfig) return false;
    if (triggerConfig.customCode && keyboardEvent.code === triggerConfig.customCode) {
        return true;
    }
    if (triggerConfig.customKey && keyboardEvent.key) {
        return keyboardEvent.key.toLowerCase() === triggerConfig.customKey.toLowerCase();
    }
    return false;
}

function isHoverTriggerActive(mouseEvent, triggerConfig, altFallbackPressed, customKeyPressed) {
    const mode = triggerConfig?.mode || DEFAULT_HOVER_TRIGGER_MODE;
    if (mode === 'custom') {
        return Boolean((triggerConfig?.customCode || triggerConfig?.customKey) && customKeyPressed);
    }
    const matcher = HOVER_TRIGGER_MODIFIERS[mode] || HOVER_TRIGGER_MODIFIERS[DEFAULT_HOVER_TRIGGER_MODE];
    return matcher(mouseEvent, altFallbackPressed);
}

