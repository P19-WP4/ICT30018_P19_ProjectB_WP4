// Saved Experiments: open three existing WP3 download URLs in a compact modal.
// The backend determines which exported files exist; no scores or log data are changed.
(() => {
    'use strict';
    const dialog = document.getElementById('experimentDownloadsDialog');
    if (!dialog) return;

    const experimentLabel = document.getElementById('selectedExperimentId');
    const notice = document.getElementById('experimentDownloadNotice');
    const files = [
        ['runs-json', 'data-wp3-runs-json'],
        ['runs-jsonl', 'data-wp3-runs-jsonl'],
        ['export-manifest', 'data-wp3-export-manifest'],
    ];
    document.querySelectorAll('[data-experiment-downloads]').forEach(trigger => {
        trigger.addEventListener('click', event => {
            // Older browsers without <dialog> support keep the existing detail-page link.
            if (typeof dialog.showModal !== 'function') return;
            event.preventDefault();
            experimentLabel.textContent = trigger.getAttribute('data-experiment-id') || '';
            let available = 0;
            for (const [file, attribute] of files) {
                const link = dialog.querySelector('[data-wp3-download="' + file + '"]');
                const url = trigger.getAttribute(attribute);
                if (url) {
                    link.href = url;
                    link.removeAttribute('aria-disabled');
                    link.removeAttribute('tabindex');
                    available += 1;
                } else {
                    link.removeAttribute('href');
                    link.setAttribute('aria-disabled', 'true');
                    link.setAttribute('tabindex', '-1');
                }
            }
            notice.hidden = available === files.length;
            notice.textContent = available
                ? 'Some WP3 exports are not available for this experiment yet.'
                : 'WP3 exports are not available for this experiment yet.';
            dialog.showModal();
        });
    });
    // Native dialog handles Escape, focus and backdrop. Click outside to close too.
    dialog.addEventListener('click', event => {
        if (event.target === dialog) dialog.close();
    });
})();
