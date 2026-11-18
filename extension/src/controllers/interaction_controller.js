chrome.storage.local.get([HOVER_TRIGGER_STORAGE_KEY], (result) => {
    if (chrome.runtime.lastError) return;
    const saved = result?.[HOVER_TRIGGER_STORAGE_KEY];
    if (saved && typeof saved === 'object' && saved.mode) {
        hoverTriggerConfig = saved;
    }
});

chrome.storage.onChanged.addListener((changes, areaName) => {
    if (areaName !== 'local' || !changes[HOVER_TRIGGER_STORAGE_KEY]) return;
    const next = changes[HOVER_TRIGGER_STORAGE_KEY].newValue;
    hoverTriggerConfig = (next && typeof next === 'object' && next.mode)
        ? next
        : { mode: DEFAULT_HOVER_TRIGGER_MODE, customKey: '', customCode: '', customLabel: '' };
    isAltPressed = false;
    isCustomTriggerKeyPressed = false;
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'Alt') isAltPressed = true;
    if (hoverTriggerConfig?.mode === 'custom' && matchesCustomTriggerKey(event, hoverTriggerConfig)) {
        const activeTag = document.activeElement?.tagName;
        const isTyping = activeTag === 'INPUT' || activeTag === 'TEXTAREA' || activeTag === 'SELECT' || document.activeElement?.isContentEditable;
        if (!isTyping) isCustomTriggerKeyPressed = true;
    }
});

document.addEventListener('keyup', (event) => {
    if (event.key === 'Alt') isAltPressed = false;
    if (matchesCustomTriggerKey(event, hoverTriggerConfig)) {
        isCustomTriggerKeyPressed = false;
    }
});

document.addEventListener('mouseover', (event) => {
    const target = event.target.closest('a');
    if (!target || !target.href || !isHoverTriggerActive(event, hoverTriggerConfig, isAltPressed, isCustomTriggerKeyPressed)) return;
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
    isCustomTriggerKeyPressed = false;
});

chrome.runtime.onMessage.addListener((message) => {
    if (message?.type === 'hoverai-analyze-current-page') analyzeCurrentPage();
});

sendBtn.addEventListener('click', handleChat);
chatInput.addEventListener('keypress', (event) => {
    if (event.key === 'Enter') handleChat();
});
historyBtn.addEventListener('click', () => {
    // FR5.2: Mở Options Page (Dashboard) của extension.
    chrome.runtime.sendMessage({ type: 'hoverai-open-options' });
});

async function handleChat() {
    const userText = chatInput.value.trim();
    if (!userText) return;

    showChatMessage('msg-user', userText);
    chatInput.value = '';

    startChatResponse();
    try {
        await activeRagIndexPromise;
        const safeUrl = sanitizeExtractUrl(currentLinkData.href || window.location.href || '');
        await streamRagAnswer(
            userText,
            safeUrl,
            appendChatResponseToken,
        );
        finishChatResponse();
    } catch (error) {
        showChatResponseError(error);
    }
}
