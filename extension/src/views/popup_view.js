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
      <button id="hai-deepscan-btn" style="display: none;">🔍 Deep Scan (Quét âm thanh nâng cao)</button>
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
deepScanBtn = document.getElementById('hai-deepscan-btn');
historyBtn = document.getElementById('hai-history-btn');
chatHistory = document.getElementById('hai-chat-history');
chatInput = document.getElementById('hai-chat-input');
sendBtn = document.getElementById('hai-send-btn');

function setLoadingState() {
    statusIcon.textContent = '⏳';
    statusText.textContent = 'Đang kiểm tra bảo mật...';
    statusText.className = 'status-loading';
    summaryBox.textContent = 'Đang kiểm tra URL và đối chiếu tên miền hiển thị...';
    contentStatus.textContent = 'Đang lấy nội dung trang đích...';
    contentStatus.className = 'content-status content-loading';
    deepScanBtn.style.display = 'none';
    chatHistory.replaceChildren();
    chatInput.value = '';
    chatInput.disabled = true;
    sendBtn.disabled = true;
}

  function setChatEnabled(enabled) {
    chatInput.disabled = !enabled;
    sendBtn.disabled = !enabled;
  }

  function showPopupAt(position) {
    popup.style.left = position.left + 'px';
    popup.style.top = position.top + 'px';
    popup.style.display = 'flex';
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
}

  function startChatResponse() {
    setChatEnabled(false);
    activeAssistantMessage = document.createElement('div');
    activeAssistantMessage.className = 'chat-msg msg-ai';
    activeAssistantMessage.textContent = 'Đang tìm câu trả lời...';
    chatHistory.appendChild(activeAssistantMessage);
    chatHistory.scrollTop = chatHistory.scrollHeight;
  }

  function appendChatResponseToken(text) {
    if (!activeAssistantMessage) return;
    if (activeAssistantMessage.textContent === 'Đang tìm câu trả lời...') {
      activeAssistantMessage.textContent = '';
    }
    activeAssistantMessage.textContent += text;
    chatHistory.scrollTop = chatHistory.scrollHeight;
  }

  function finishChatResponse() {
    activeAssistantMessage = null;
    setChatEnabled(true);
  }

  function showChatResponseError(error) {
    if (activeAssistantMessage) {
      activeAssistantMessage.textContent = `Không thể nhận câu trả lời: ${error.message || 'RAG_STREAM_ERROR'}`;
      activeAssistantMessage.className = 'chat-msg msg-ai chat-error';
    } else {
      showChatMessage('msg-ai chat-error', `Không thể nhận câu trả lời: ${error.message || 'RAG_STREAM_ERROR'}`);
    }
    activeAssistantMessage = null;
    setChatEnabled(true);
  }

function isInsidePopup(target) {
  return popup.contains(target);
}

function hidePopup() {
  popup.style.display = 'none';
}
