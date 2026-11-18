async function streamRagAnswer(question, url, onToken) {
    const llmConfig = await storageGetLlmConfig();
    return new Promise((resolve, reject) => {
        const port = chrome.runtime.connect({ name: 'hoverai-rag-chat' });
        let answer = '';
        let settled = false;
        const timeoutId = setTimeout(() => {
            if (settled) return;
            settled = true;
            port.disconnect();
            reject(new Error('RAG_STREAM_TIMEOUT'));
        }, RAG_CHAT_TIMEOUT_MS);

        port.onMessage.addListener((message) => {
            if (settled || message?.type !== 'rag-event') return;
            const event = message.event;
            const data = message.data || {};

            if (event === 'ready') {
                port.postMessage(
                    Object.assign(
                        {
                            type: 'start-rag-chat',
                            question,
                            url: url || undefined,
                        },
                        llmConfig,
                    ),
                );
                return;
            }

            if (event === 'token') {
                const text = data.text || '';
                answer += text;
                onToken(text);
                return;
            }
            settled = true;
            clearTimeout(timeoutId);
            port.disconnect();
            if (event === 'done') {
                resolve(answer);
            } else {
                reject(new Error(data.code || 'RAG_STREAM_ERROR'));
            }
        });

        port.onDisconnect.addListener(() => {
            if (settled) return;
            settled = true;
            clearTimeout(timeoutId);
            reject(new Error('RAG_CONNECTION_CLOSED'));
        });
    });
}
