function showContentResult(result) {
    contentStatus.className = 'content-status content-success';
    if (result.content_type === 'product') {
        showProductResult(result);
    } else if (result.content_type === 'video') {
        showVideoResult(result);
    } else {
        showArticleResult(result);
    }
    setChatEnabled(true);
}

function showArticleResult(result) {
    const meta = result.metadata || {};
    const siteName = getSiteName(result.url || currentLinkData?.href || '', meta.site_name || null);
    const title = result.title || `Nội dung từ ${siteName}`;
    const originalTitle = meta.title_original || null;
    const clickbaitWarning = meta.clickbait_warning || null;

    const lines = [title];
    if (clickbaitWarning && originalTitle && originalTitle.trim() !== title.trim()) {
        lines.push(`Tiêu đề gốc: "${originalTitle}"`);
    }
    if (clickbaitWarning) {
        lines.push(`\n⚠️ Cảnh báo Giật tít / Đánh tráo khái niệm:\n${clickbaitWarning}`);
    }
    if (result.summary) {
        lines.push(`\nTóm tắt:\n${result.summary}`);
    } else {
        lines.push('\nChưa có bản tóm tắt. Hãy cấu hình Gemini API Key trong phần Cài đặt để bật tính năng này.');
    }
    contentStatus.textContent = lines.join('\n');
}

function showProductResult(result) {
    const meta = result.metadata || {};
    const name = result.title || 'Sản phẩm';
    const price = meta.price_display || meta.price || null;
    const rating = meta.rating_display || meta.rating || null;
    const brand = meta.brand || null;
    const note = meta.extraction_note || result.extraction_note || null;
    const siteName = getSiteName(result.url || currentLinkData?.href || '', meta.site_name);
    const lines = [`🛒 ${name}`];
    if (brand) lines.push(`Thương hiệu: ${brand}`);
    if (price) lines.push(`Giá: ${price}`);
    if (rating) lines.push(`Đánh giá: ${rating}`);

    if (note === 'SPA_PARTIAL') {
        lines.push(`\n🔐 ${siteName} yêu cầu đăng nhập để xem nội dung.\nHãy mở trang và đăng nhập, sau đó nhấn icon HoverAI để phân tích đầy đủ.`);
    } else if (note === 'JINA_PARTIAL') {
        lines.push(`\nℹ️ Giá và đánh giá chưa lấy được từ ${siteName}.\nMở trang và nhấn icon HoverAI để xem đầy đủ.`);
    } else if (note === 'PRICE_NOT_AVAILABLE') {
        lines.push(`\nℹ️ Giá sản phẩm trên ${siteName} cần mở trang để xem chính xác.`);
    }

    if (result.summary) {
        lines.push(`\nPhân tích AI:\n${result.summary}`);
    } else if (note !== 'SPA_PARTIAL') {
        lines.push('\nChưa có phân tích AI. Hãy cấu hình Gemini API Key trong phần Cài đặt để bật tính năng này.');
    }
    contentStatus.textContent = lines.join('\n');
}

function showContentError(error, securityResult = null) {
    const reason = error.message || 'CONTENT_EXTRACTION_FAILED';
    contentStatus.className = 'content-status content-error';
    const siteName = getSiteName(currentLinkData?.href || '', null);

    if (reason === 'REQUEST_TIMEOUT') {
        const timeoutSeconds = Math.round(CONTENT_API_TIMEOUT_MS / 1000);
        contentStatus.textContent = `${siteName} phản hồi quá chậm (>${timeoutSeconds}s).\nBạn có thể mở trang rồi nhấn icon HoverAI để phân tích trực tiếp.`;
        return;
    }
    const messages = {
        PRODUCT_FETCH_FAILED: `${siteName} cần mở trang mới có thể xem thông tin sản phẩm.\nHãy nhấn vào link, sau đó nhấn icon HoverAI trên thanh công cụ.`,
        SOURCE_BOT_CHALLENGE: `${siteName} đang chặn truy cập tự động (Cloudflare/CAPTCHA).\nHãy mở trang trực tiếp rồi dùng icon HoverAI.`,
        SOURCE_CONTENT_EMPTY: `${siteName} yêu cầu đăng nhập hoặc cần JavaScript để tải nội dung.\nHãy mở trang, đăng nhập (nếu cần), rồi nhấn icon HoverAI.`,
        CONTENT_NOT_FOUND: `Không tìm thấy nội dung phù hợp trên ${siteName}.`,
        CONTENT_TYPE_VIDEO_UNSUPPORTED: `Đây là link video trên ${siteName}. Tính năng xử lý video sẽ ra mắt ở phiên bản tiếp theo.`,
        SOURCE_TIMEOUT: `${siteName} phản hồi quá chậm. Thử lại hoặc mở trang trực tiếp.`,
        SOURCE_UNAVAILABLE: `Không thể kết nối tới ${siteName}. Kiểm tra kết nối mạng hoặc thử lại sau.`,
        CONTENT_TIMEOUT: `Xử lý nội dung từ ${siteName} mất quá nhiều thời gian. Thử lại sau.`,
    };
    contentStatus.textContent = messages[reason] || `Không thể lấy nội dung từ ${siteName}: ${reason}`;

    const linkIsSafe = securityResult?.safety?.safe === true
        && securityResult?.phishing?.is_phishing === false;
    if (linkIsSafe && reason !== 'SOURCE_BOT_CHALLENGE') {
        contentStatus.textContent += `\n✅ Link đã xác minh an toàn. Mở trang ${siteName} rồi nhấn icon HoverAI để phân tích đầy đủ.`;
    }
}

function showSecurityResult(result) {
    const { safety, phishing } = result;
    const cannotVerify = ['API_KEY_MISSING', 'TIMEOUT', 'UNKNOWN_ERROR'].some(
        (errorType) => safety.threat_type === errorType,
    ) || safety.threat_type.startsWith('API_ERROR_');

    if (phishing.is_phishing) {
        statusIcon.textContent = '⚠️';
        statusText.textContent = 'CẢNH BÁO: Phát hiện liên kết lừa đảo';
        statusText.className = 'status-danger';
        summaryBox.textContent = phishing.mismatch_warning;
        return;
    }
    if (cannotVerify) {
        statusIcon.textContent = '⚠️';
        statusText.textContent = 'Không thể xác minh an toàn';
        statusText.className = 'status-loading';
        summaryBox.textContent = `Không thể hoàn tất kiểm tra: ${safety.threat_type}. Hãy kiểm tra backend và API key.`;
        return;
    }

    statusIcon.textContent = safety.safe ? '✅' : '⚠️';
    statusText.textContent = safety.safe ? 'Liên kết an toàn' : 'CẢNH BÁO: URL nguy hiểm';
    statusText.className = safety.safe ? 'status-safe' : 'status-danger';
    summaryBox.textContent = safety.safe
        ? 'Safe Browsing không phát hiện mối đe dọa đã biết trên URL này.'
        : `Safe Browsing phát hiện mối đe dọa: ${safety.threat_type}.`;
}

function showBlockedUnsafeContent(securityResult) {
    contentStatus.className = 'content-status content-error';
    if (securityResult?.phishing?.is_phishing) {
        contentStatus.textContent = '🛑 Đã chặn tải nội dung trang đích vì phát hiện dấu hiệu giả mạo tên miền (Phishing). Tuyệt đối không nhập mật khẩu hoặc thông tin cá nhân trên trang này.';
        return;
    }
    const threat = securityResult?.safety?.threat_type || 'DANGEROUS';
    contentStatus.textContent = `🛑 Đã chặn tải nội dung trang đích để bảo vệ thiết bị của bạn (Mối đe dọa: ${threat}).`;
}

function showVideoResult(result) {
    const meta = result.metadata || {};
    const platform = meta.platform || 'Video';
    const title = result.title || `Video ${platform}`;
    const channel = meta.channel || null;
    const note = meta.extraction_note || null;
    const lang = meta.transcript_language || null;
    const isPrediction = meta.is_prediction === true;

    const lines = [`🎬 ${title}`];
    if (meta.clickbait_warning && meta.title_original && meta.title_original.trim() !== title.trim()) {
        lines.push(`Tiêu đề gốc: "${meta.title_original}"`);
    }
    if (channel) lines.push(`Kênh: ${channel}`);
    if (platform && platform !== 'Video') lines.push(`Nền tảng: ${platform}`);
    if (meta.clickbait_warning) {
        lines.push(`\n⚠️ Cảnh báo Giật tít / Đánh tráo khái niệm:\n${meta.clickbait_warning}`);
    }
    if (note === 'TRANSCRIPT_DISABLED') lines.push('\n⚠️ Video đã tắt phụ đề. Không thể lấy transcript.');
    else if (note === 'TRANSCRIPT_NOT_FOUND') lines.push('\n⚠️ Video không có phụ đề/transcript.');
    else if (note === 'TRANSCRIPT_ERROR') lines.push('\n⚠️ Lỗi khi lấy transcript. Hãy thử lại sau.');
    else if (note === 'TRANSCRIPT_NOT_AVAILABLE') lines.push('\nℹ️ Nền tảng này không hỗ trợ lấy transcript trực tiếp.');
    else if (lang) {
        const langDisplay = lang.startsWith('vi') ? 'Tiếng Việt' : lang.startsWith('en') ? 'Tiếng Anh' : lang;
        lines.push(`Phụ đề: ${langDisplay}${meta.is_auto_generated ? ' (tự động)' : ''}`);
    }

    if (result.summary) {
        if (isPrediction) {
            lines.push(note === 'TRANSCRIPT_NOT_AVAILABLE' && result.text
                ? '\n📋 Phân tích AI (từ mô tả video):\n(Dựa trên mô tả, không phải nội dung thực — có thể không đầy đủ)'
                : '\n⚠️ Phân tích AI (dự đoán từ tiêu đề):\n(Có thể chứa yếu tố giật gân — chỉ mang tính tham khảo)');
        } else {
            lines.push('\nPhân tích AI:');
        }
        lines.push(result.summary);
    } else {
        const noTranscriptNoData = note === 'TRANSCRIPT_DISABLED' || note === 'TRANSCRIPT_NOT_FOUND';
        lines.push(noTranscriptNoData
            ? '\nKhông thể tóm tắt chi tiết vì video không có phụ đề.'
            : '\nChưa có phân tích AI. Hãy cấu hình Gemini API Key trong phần Cài đặt để bật tính năng này.');
    }

    contentStatus.textContent = lines.join('\n');
}

function showCurrentPageResult(result) {
    const isProduct = result.content_type === 'product';
    const isVideo = result.content_type === 'video';
    statusIcon.textContent = isProduct ? '🛒' : isVideo ? '🎬' : '✅';
    statusText.textContent = isProduct
        ? 'Đã phân tích trang sản phẩm'
        : isVideo ? 'Đã phân tích video' : 'Đã phân tích trang hiện tại';
    statusText.className = 'status-safe';
    summaryBox.textContent = isProduct
        ? 'Đã lấy thông tin sản phẩm từ trang đang mở.'
        : isVideo ? 'Đã lấy thông tin video từ trang đang mở.' : 'Đã lấy nội dung trang đang mở.';
    showContentResult(result);
}

function showAnalysisConnectionError(error) {
    const isTimeout = error?.message === 'REQUEST_TIMEOUT';
    statusIcon.textContent = '⚠️';
    statusText.textContent = isTimeout ? 'Kiểm tra bảo mật quá chậm' : 'Không thể kết nối backend';
    statusText.className = 'status-loading';
    summaryBox.textContent = isTimeout
        ? 'Kiểm tra bảo mật mất quá nhiều thời gian. Mạng hoặc backend đang tải nặng. Thử lại sau vài giây.'
        : 'Không thể kết nối tới backend. Hãy đảm bảo backend đang chạy.';
}

function showShopEnrichmentLoading() {
    contentStatus.textContent = '🛒 Đang truy vấn API Shopee...';
}
