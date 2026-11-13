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

    const siteName = getSiteName(result.url || currentLinkData?.href || '', result.metadata?.site_name || null);

    const title = result.title || `Nội dung từ ${siteName}`;

    contentStatus.textContent = result.summary

        ? `${title}\n\nTóm tắt:\n${result.summary}`

        : `${title}\n\nChưa có bản tóm tắt. Hãy cấu hình GEMINI_API_KEY để bật tính năng này.`;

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

        lines.push('\nChưa có phân tích AI. Hãy cấu hình GEMINI_API_KEY để bật tính năng này.');

    }

    contentStatus.textContent = lines.join('\n');

}



function showContentError(error, securityResult = null) {

    const reason = error.message || 'CONTENT_EXTRACTION_FAILED';

    contentStatus.className = 'content-status content-error';

    const siteName = getSiteName(currentLinkData?.href || '', null);



    if (reason === 'REQUEST_TIMEOUT') {

        contentStatus.textContent = `${siteName} phản hồi quá chậm (>35s).\nBạn có thể mở trang rồi nhấn icon HoverAI để phân tích trực tiếp.`;

        return;

    }

    const messages = {

        PRODUCT_FETCH_FAILED: `${siteName} cần mở trang mới có thể xem thông tin sản phẩm.\nHãy nhấn vào link, sau đó nhấn icon HoverAI trên thanh công cụ.`,

        SOURCE_BOT_CHALLENGE: `${siteName} đang chặn truy cập tự động (Cloudflare/CAPTCHA).\nHãy mở trang trực tiếp rồi dùng icon HoverAI.`,

        SOURCE_CONTENT_EMPTY: `${siteName} yêu cầu đăng nhập hoặc cần JavaScript để tải nội dung.\nHãy mở trang, đăng nhập (nếu cần), rồi nhấn icon HoverAI.`,

        CONTENT_NOT_FOUND: `Không tìm thấy nội dung phù hợp trên ${siteName}.`,

        CONTENT_TYPE_VIDEO_UNSUPPORTED: `Đây là link video trên ${siteName}. Tính năng xử lý video sẽ ra mắt ở phiên bản tiếp theo.`,

        SOURCE_TIMEOUT: `${siteName} phản hồi quá chậm (>10s). Thử lại hoặc mở trang trực tiếp.`,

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



function showVideoResult(result) {

    const meta = result.metadata || {};

    const platform = meta.platform || 'Video';

    const title = result.title || `Video ${platform}`;

    const channel = meta.channel || null;

    const note = meta.extraction_note || null;

    const lang = meta.transcript_language || null;

    const isPrediction = meta.is_prediction === true;



    const lines = [`🎬 ${title}`];

    if (channel) lines.push(`Kênh: ${channel}`);

    if (platform && platform !== 'Video') lines.push(`Nền tảng: ${platform}`);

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

        if (isPrediction) lines.push('\n🔍 Để phân tích chính xác hơn: hãy mở video, chờ tải xong rồi nhấn icon HoverAI.');

    } else {

        const noTranscriptNoData = note === 'TRANSCRIPT_DISABLED' || note === 'TRANSCRIPT_NOT_FOUND';

        lines.push(noTranscriptNoData

            ? '\nKhông thể tóm tắt AI vì video không có phụ đề.\n🔍 Gợi ý: Mở video và nhấn icon HoverAI để thử phân tích bằng âm thanh (Deep Scan).'

            : '\nChưa có phân tích AI. Hãy cấu hình GEMINI_API_KEY để bật tính năng này.');

    }



    contentStatus.textContent = lines.join('\n');

    const noRealTranscript = isPrediction

        || note === 'TRANSCRIPT_DISABLED'

        || note === 'TRANSCRIPT_NOT_FOUND'

        || note === 'TRANSCRIPT_ERROR'

        || note === 'TRANSCRIPT_NOT_AVAILABLE';

    deepScanBtn.style.display = currentVideoUrl && noRealTranscript ? 'block' : 'none';

    deepScanBtn.disabled = false;

    deepScanBtn.textContent = '🔍 Deep Scan (Quét âm thanh nâng cao)';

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



function showDeepScanResult(result) {

    const title = result.title_vi || result.title || 'Video';

    const lines = [`🎙️ Deep Scan: ${title}`];

    if (result.channel) lines.push(`Kênh: ${result.channel}`);

    if (result.duration) {

        const minutes = Math.floor(result.duration / 60);

        const seconds = result.duration % 60;

        lines.push(`Thời lượng: ${minutes}:${String(seconds).padStart(2, '0')}`);

    }

    if (result.summary) lines.push(`\nTóm tắt:\n${result.summary}`);

    if (result.key_points) lines.push(`\nCác điểm chính (có mốc thời gian):\n${result.key_points}`);

    if (!result.summary && !result.key_points) lines.push('\nKhông có dữ liệu từ Gemini. Hãy thử lại.');

    contentStatus.className = 'content-status content-success';

    contentStatus.textContent = lines.join('\n');

    deepScanBtn.style.display = 'none';

    deepScanBtn.disabled = false;

    deepScanBtn.textContent = '🔍 Deep Scan (Quét âm thanh nâng cao)';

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



function showDeepScanMissingUrl() {

    contentStatus.textContent = 'Lỗi: không tìm thấy URL video.';

}



function showDeepScanLoading() {

    deepScanBtn.textContent = '⏳ Đang quét âm thanh... (~30-90s)';

    deepScanBtn.disabled = true;

    showChatMessage('msg-user', '*Đã kích hoạt Deep Scan*');

    contentStatus.className = 'content-status content-loading';

    contentStatus.textContent = 'Đang tải audio và phân tích bằng Gemini...\nQuá trình này mất khoảng 30–90 giây tùy độ dài video.';

}



function showDeepScanError(error) {

    contentStatus.className = 'content-status content-error';

    const rawMessage = error.message || 'DEEPSCAN_ERROR';

    const errorCode = rawMessage.split(':')[0].trim();

    const friendly = {

        REQUEST_TIMEOUT: 'Quá thời gian chờ. Video có thể quá dài hoặc kết nối chậm.',

        AUDIO_DOWNLOAD_FAILED: 'Không thể tải audio từ video này.',

        AUDIO_FILE_TOO_LARGE: 'File audio quá lớn. Thử với video ngắn hơn (< 15 phút).',

        GEMINI_API_KEY_REQUIRED: 'Cần cấu hình GEMINI_API_KEY để dùng Deep Scan.',

        GEMINI_QUOTA_EXCEEDED: 'Đã vượt giới hạn Gemini API miễn phí. Thử lại sau.',

        DEEPSCAN_TIMEOUT: 'Quá thời gian xử lý (max 3 phút).',

        FETCH_FAILED: 'Không thể kết nối đến backend. Hãy đảm bảo server đang chạy.',

    };

    contentStatus.textContent = `Deep Scan lỗi: ${friendly[errorCode] || rawMessage}`;

    deepScanBtn.textContent = '🔍 Deep Scan (Quét âm thanh nâng cao)';

    deepScanBtn.disabled = false;

}
