function startDeepScan(url) {
    return new Promise((resolve, reject) => {
        const port = chrome.runtime.connect({ name: 'hoverai-deepscan' });
        let settled = false;
        const timeoutId = setTimeout(() => {
            if (settled) return;
            settled = true;
            port.disconnect();
            reject(new Error('DEEPSCAN_TIMEOUT'));
        }, DEEPSCAN_TIMEOUT_MS);

        port.onMessage.addListener((response) => {
            if (settled) return;
            settled = true;
            clearTimeout(timeoutId);
            port.disconnect();
            if (response?.ok) {
                resolve(response.data);
            } else {
                reject(new Error(response?.error || 'DEEPSCAN_ERROR'));
            }
        });

        port.onDisconnect.addListener(() => {
            if (settled) return;
            settled = true;
            clearTimeout(timeoutId);
            reject(new Error('FETCH_FAILED'));
        });

        port.postMessage({ type: 'start-deepscan', url });
    });
}
