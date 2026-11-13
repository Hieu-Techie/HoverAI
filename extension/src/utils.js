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

function getSiteName(url, backendSiteName) {
    if (backendSiteName) return backendSiteName;
    try {
        const hostname = new URL(url).hostname.replace(/^www\./, '');
        const knownSites = {
            'shopee.vn': 'Shopee', 'shopee.com': 'Shopee',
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
        const name = hostname.split('.')[0];
        return name.charAt(0).toUpperCase() + name.slice(1);
    } catch {
        return 'trang này';
    }
}

