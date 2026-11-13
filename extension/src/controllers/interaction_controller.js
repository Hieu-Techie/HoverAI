document.addEventListener('keydown', (event) => {
    if (event.key === 'Alt') isAltPressed = true;
});

document.addEventListener('keyup', (event) => {
    if (event.key === 'Alt') isAltPressed = false;
});

document.addEventListener('mouseover', (event) => {
    const target = event.target.closest('a');
    if (!target || !target.href || !isAltPressed) return;
    if (lastHoveredLink === target) return;
    lastHoveredLink = target;
    clearTimeout(hoverDebounceTimer);
    hoverDebounceTimer = setTimeout(() => analyzeHoveredLink(target, event), HOVER_DEBOUNCE_DELAY);
});

document.addEventListener('mouseout', (event) => {
    const target = event.target.closest('a');
    if (target && lastHoveredLink === target) {
        lastHoveredLink = null;
        clearTimeout(hoverDebounceTimer);
    }
});

document.addEventListener('click', (event) => {
    if (!isInsidePopup(event.target)) hidePopup();
});

window.addEventListener('blur', () => {
    isAltPressed = false;
});

chrome.runtime.onMessage.addListener((message) => {
    if (message?.type === 'hoverai-analyze-current-page') analyzeCurrentPage();
});

sendBtn.addEventListener('click', handleChat);
chatInput.addEventListener('keypress', (event) => {
    if (event.key === 'Enter') handleChat();
});
historyBtn.addEventListener('click', () => {
    // FR5.2: Mo Options Page (Dashboard) cua extension.
    chrome.runtime.sendMessage({ type: 'hoverai-open-options' });
});
deepScanBtn.addEventListener('click', handleDeepScan);

async function handleChat() {
    const userText = chatInput.value.trim();
    if (!userText) return;

    showChatMessage('msg-user', userText);
    chatInput.value = '';

    startChatResponse();
    try {
        const answer = await streamRagAnswer(
            userText,
            currentLinkData.href || window.location.href,
            appendChatResponseToken,
        );
        finishChatResponse();
    } catch (error) {
        showChatResponseError(error);
    }
}

async function handleDeepScan() {
    if (!currentVideoUrl) {
        showDeepScanMissingUrl();
        return;
    }

    showDeepScanLoading();

    try {
        const result = await startDeepScan(currentVideoUrl);
        showDeepScanResult(result);
        showChatMessage('msg-ai', 'Tôi đã nghe xong video. Bây giờ bạn có thể hỏi tôi bất kỳ chi tiết nào nhé!');
    } catch (error) {
        showDeepScanError(error);
    }
}
