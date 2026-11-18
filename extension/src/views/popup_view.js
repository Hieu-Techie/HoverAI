const popupHTML = `
  <div id="hoverai-popup">
    <div class="hoverai-header">
      <div class="header-left">
        <span id="hai-status-icon">⏳</span>
        <span id="hai-status-text" class="status-loading">Đang phân tích liên kết...</span>
      </div>
      <button id="hai-history-btn" title="Mở trang quản lý tri thức">Lịch sử ↗</button>
    </div>
    <div class="hoverai-summary">
      <div id="hai-summary"><i style="color: #94a3b8;">Hệ thống AI đang bóc tách nội dung...</i></div>
      <div id="hai-content-status" class="content-status" aria-live="polite"></div>
    </div>
    <div class="hoverai-chat-area">
      <div class="chat-history" id="hai-chat-history"></div>
      <div class="chat-input-box">
        <input type="text" id="hai-chat-input" placeholder="Hỏi thêm về link này..." disabled />
        <button id="hai-send-btn" disabled>Gửi</button>
      </div>
    </div>
  </div>
`;

document.body.insertAdjacentHTML('beforeend', popupHTML);

popup = document.getElementById('hoverai-popup');
statusIcon = document.getElementById('hai-status-icon');
statusText = document.getElementById('hai-status-text');
summaryBox = document.getElementById('hai-summary');
contentStatus = document.getElementById('hai-content-status');
historyBtn = document.getElementById('hai-history-btn');
chatHistory = document.getElementById('hai-chat-history');
chatInput = document.getElementById('hai-chat-input');
sendBtn = document.getElementById('hai-send-btn');

function setLoadingState() {
    statusIcon.textContent = '⏳';
    statusText.textContent = 'Đang kiểm tra bảo mật...';
    statusText.className = 'status-loading';
    summaryBox.textContent = 'Đang kiểm tra độ an toàn của liên kết...';
    contentStatus.textContent = 'Đang lấy nội dung trang đích...';
    contentStatus.className = 'content-status content-loading';
    chatHistory.replaceChildren();
    chatInput.value = '';
    chatInput.disabled = true;
    sendBtn.disabled = true;
}

function setChatEnabled(enabled) {
    chatInput.disabled = !enabled;
    sendBtn.disabled = !enabled;
}

function ensurePopupInViewport() {
    if (!popup || popup.style.display === 'none' || !popup.style.display) return;
    const rect = popup.getBoundingClientRect();
    const currentLeft = Number.isFinite(parseFloat(popup.style.left)) ? parseFloat(popup.style.left) : rect.left;
    const currentTop = Number.isFinite(parseFloat(popup.style.top)) ? parseFloat(popup.style.top) : rect.top;
    const clamped = clampPopupPosition(currentLeft, currentTop, rect.width, rect.height);
    popup.style.left = clamped.left + 'px';
    popup.style.top = clamped.top + 'px';
}

function showPopupAt(position) {
    popup.style.left = position.left + 'px';
    popup.style.top = position.top + 'px';
    popup.style.display = 'flex';
    ensurePopupInViewport();
}

function showCurrentPageLoading() {
    setLoadingState();
    statusIcon.textContent = '📄';
    statusText.textContent = 'Đang phân tích trang hiện tại...';
    summaryBox.textContent = 'Đang lấy nội dung trang đang mở...';
    showPopupAt({
        left: Math.max(PADDING, (window.innerWidth - POPUP_WIDTH) / 2),
        top: Math.max(PADDING, (window.innerHeight - POPUP_HEIGHT) / 2),
    });
}

function showChatMessage(className, text) {
    const message = document.createElement('div');
    message.className = `chat-msg ${className}`;
    message.textContent = text;
    chatHistory.appendChild(message);
    chatHistory.scrollTop = chatHistory.scrollHeight;
    ensurePopupInViewport();
}

function startChatResponse() {
    setChatEnabled(false);
    activeAssistantMessage = document.createElement('div');
    activeAssistantMessage.className = 'chat-msg msg-ai';
    activeAssistantMessage.textContent = 'Đang tìm câu trả lời...';
    chatHistory.appendChild(activeAssistantMessage);
    chatHistory.scrollTop = chatHistory.scrollHeight;
    ensurePopupInViewport();
}

function appendChatResponseToken(text) {
    if (!activeAssistantMessage) return;
    if (activeAssistantMessage.textContent === 'Đang tìm câu trả lời...') {
        activeAssistantMessage.textContent = '';
    }
    activeAssistantMessage.textContent += text;
    chatHistory.scrollTop = chatHistory.scrollHeight;
    ensurePopupInViewport();
}

function finishChatResponse() {
    activeAssistantMessage = null;
    setChatEnabled(true);
}

function showChatResponseError(error) {
    const errorCode = error?.message || 'RAG_STREAM_ERROR';
    const friendlyMessages = {
        GEMINI_API_KEY_REQUIRED: 'Bạn chưa thiết lập khóa AI. Hãy mở phần Cài đặt để nhập khóa trước khi hỏi đáp nhé.',
        RAG_STREAM_TIMEOUT: 'Thời gian phản hồi quá lâu. Bạn hãy thử gửi lại câu hỏi nhé.',
        RAG_CONNECTION_CLOSED: 'Kết nối bị gián đoạn khi đang trả lời. Bạn hãy thử hỏi lại nhé.',
        RAG_CONNECTION_FAILED: 'Chưa kết nối được với dịch vụ HoverAI trên máy. Hãy kiểm tra xem ứng dụng đã bật chưa.',
        RAG_QUESTION_EMPTY: 'Bạn hãy nhập nội dung câu hỏi trước khi gửi nhé.',
    };
    const displayText = friendlyMessages[errorCode] || 'Chưa thể trả lời câu hỏi lúc này. Vui lòng thử lại sau ít giây.';

    if (activeAssistantMessage) {
        activeAssistantMessage.textContent = displayText;
        activeAssistantMessage.className = 'chat-msg msg-ai chat-error';
    } else {
        showChatMessage('msg-ai chat-error', displayText);
    }
    activeAssistantMessage = null;
    setChatEnabled(true);
    ensurePopupInViewport();
}

function isInsidePopup(target) {
    return popup.contains(target);
}

function hidePopup() {
    popup.style.display = 'none';
}
