(() => {
    'use strict';
    const bootstrap = JSON.parse(document.getElementById('modelBootstrap').textContent);
    const { providers, apiModes, publicProfile } = window.modelProfiles;
    const credentials = new Map();
    const list = document.getElementById('modelList');
    const dialog = document.getElementById('modelDialog');
    const editor = document.getElementById('modelForm');
    const status = document.getElementById('modelFormStatus');
    const fields = {
        name: document.getElementById('modelName'), provider: document.getElementById('modelProvider'),
        model: document.getElementById('modelId'), base_url: document.getElementById('modelBaseUrl'),
        api_mode: document.getElementById('modelApiMode'), key_source: document.getElementById('modelKeySource'),
        api_key: document.getElementById('modelApiKey'), timeout: document.getElementById('modelTimeout'),
    };
    let models = bootstrap.models.map(item => ({ ...item }));
    let editingId = null;
    let isBusy = false;
    let isChecking = false;
    let keyForgotten = false;

    function escape(value) {
        return String(value ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#039;');
    }
    function storageNotice() {
        const notice = document.getElementById('modelStorageNotice');
        notice.textContent = 'Browser storage is unavailable or could not be read. Changes may last for this page only.';
        notice.hidden = false;
    }
    try {
        models = window.modelProfiles.read(bootstrap.models, bootstrap.max_models);
    } catch (_) { storageNotice(); }

    function saveSettings() {
        try { window.modelProfiles.save(models); }
        catch (_) { storageNotice(); }
    }
    function credentialScope(profile) {
        return JSON.stringify([profile.provider, profile.base_url, profile.key_source]);
    }
    function pageKey(profile) {
        const entry = credentials.get(profile.id);
        return entry && entry.scope === credentialScope(profile) ? entry.key : '';
    }
    function keyAvailable(profile) {
        if (profile.key_source === 'none') return profile.provider === 'compatible';
        if (profile.key_source === 'environment') return Boolean(bootstrap.providers[profile.provider]);
        return Boolean(pageKey(profile));
    }
    function renderModels() {
        const selected = models.filter(item => item.selected).length;
        document.getElementById('selectionCount').textContent = selected + ' of ' + models.length + ' selected';
        document.getElementById('modelStatus').textContent = selected + (selected === 1 ? ' model selected' : ' models selected');
        if (!models.length) {
            list.innerHTML = '<p class="empty-cell">No models added. Choose “Add model” to connect your first AI model.</p>';
        } else {
            list.innerHTML = models.map(item => {
                const hasKey = keyAvailable(item);
                const keyStatus = !hasKey ? 'API key needed' : item.key_source === 'none'
                    ? 'No authentication' : item.key_source === 'environment' ? 'Server key set' : 'Key set for this page';
                return [
                    '<article class="model-row ' + (item.selected ? 'is-selected' : '') + '">',
                    '<label class="model-choice"><input type="checkbox" data-model-select="' + escape(item.id) + '" ' + (item.selected ? 'checked' : '') + '>',
                    '<span><strong>' + escape(item.name) + '</strong><code>' + escape(item.model) + '</code>',
                    '<small>' + escape(providers[item.provider]) + ' · ' + escape(item.api_mode.replaceAll('_', ' ')) + '</small>',
                    item.base_url ? '<small>' + escape(item.base_url) + '</small>' : '',
                    '</span></label><div class="model-row-actions">',
                    '<span class="credential-state ' + (hasKey ? '' : 'needs-key') + '">' + keyStatus + '</span>',
                    '<div class="model-actions">',
                    '<button type="button" class="text-button" data-model-edit="' + escape(item.id) + '">Edit<span class="sr-only"> ' + escape(item.name) + '</span></button>',
                    '<button type="button" class="text-button danger-text" data-model-remove="' + escape(item.id) + '">Remove<span class="sr-only"> ' + escape(item.name) + '</span></button>',
                    '</div></div></article>',
                ].join('');
            }).join('');
        }
        document.getElementById('addModel').disabled = isBusy || models.length >= bootstrap.max_models;
        document.getElementById('selectAllModels').disabled = isBusy || !models.length;
        document.getElementById('clearModelSelection').disabled = isBusy || !selected;
        list.querySelectorAll('input, button').forEach(element => { element.disabled = isBusy; });
        window.dispatchEvent(new Event('modelschange'));
    }
    function showStatus(message, error = false) {
        status.textContent = message;
        status.classList.toggle('upload-error', error);
        status.hidden = !message;
    }
    function syncAuthentication() {
        const source = fields.key_source.value;
        document.getElementById('apiKeyField').hidden = source !== 'user';
        fields.api_key.disabled = source !== 'user';
        const existing = models.find(item => item.id === editingId);
        fields.api_key.placeholder = !keyForgotten && existing && pageKey(existing)
            ? 'Leave blank to keep the key for this page' : 'Paste your API key';
        document.getElementById('keySourceHint').textContent = source === 'environment'
            ? (bootstrap.providers[fields.provider.value] ? 'The matching server environment key is set.' : 'The matching server environment key is not set. Enter your own key instead.')
            : source === 'none' ? 'For a local server that does not require authentication.'
                : 'This key is used only for this model connection.';
    }
    function syncProvider(preferredMode, preferredSource) {
        const provider = fields.provider.value;
        const compatible = provider === 'compatible';
        document.getElementById('baseUrlField').hidden = !compatible;
        fields.base_url.required = compatible;
        fields.base_url.disabled = !compatible;
        fields.api_mode.replaceChildren(...apiModes[provider].map(([value, label]) => new Option(label, value)));
        if (apiModes[provider].some(([value]) => value === preferredMode)) fields.api_mode.value = preferredMode;
        const options = compatible
            ? [['none', 'No key (local server)'], ['user', 'Use my API key / token']]
            : [['user', 'Use my API key / token'], ['environment', 'Use the server environment key']];
        fields.key_source.replaceChildren(...options.map(([value, label]) => new Option(label, value)));
        if (options.some(([value]) => value === preferredSource)) fields.key_source.value = preferredSource;
        syncAuthentication();
    }
    function openEditor(id = null) {
        if (isBusy) return;
        editingId = id;
        keyForgotten = false;
        editor.reset();
        showStatus('');
        const profile = models.find(item => item.id === id);
        fields.provider.value = profile?.provider || 'openai';
        syncProvider(profile?.api_mode, profile?.key_source);
        fields.name.value = profile?.name || '';
        fields.model.value = profile?.model || '';
        fields.base_url.value = profile?.base_url || '';
        fields.timeout.value = profile?.timeout || 180;
        fields.api_key.value = '';
        document.getElementById('modelDialogTitle').textContent = profile ? 'Edit model' : 'Add model';
        dialog.showModal();
        fields.name.focus();
    }
    function newId() {
        return globalThis.crypto?.randomUUID?.() || 'model-' + Date.now() + '-' + Math.random().toString(16).slice(2);
    }
    function readEditor(requireKey) {
        if (!editor.reportValidity()) return null;
        const previous = models.find(item => item.id === editingId);
        const profile = {
            id: editingId || newId(), name: fields.name.value.trim(), provider: fields.provider.value,
            model: fields.model.value.trim(), base_url: '', api_mode: fields.api_mode.value,
            key_source: fields.key_source.value, timeout: Number(fields.timeout.value),
            selected: previous?.selected ?? true,
        };
        if (!profile.name || !profile.model) throw new Error('Enter a display name and a model ID.');
        if (profile.provider === 'compatible') {
            let url;
            try { url = new URL(fields.base_url.value.trim()); } catch (_) { throw new Error('Enter a valid API base URL.'); }
            if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username || url.password || url.search || url.hash) {
                throw new Error('Use an HTTP or HTTPS base URL without credentials, a query or a fragment.');
            }
            profile.base_url = url.href.replace(/\/+$/, '');
            if (/\/(chat\/completions|responses|api\/chat|api\/generate)$/.test(profile.base_url)) {
                throw new Error('Enter the base URL ending in /v1, without the request endpoint.');
            }
        }
        let key = '';
        if (profile.key_source === 'user') {
            key = fields.api_key.value.trim() || (!keyForgotten ? pageKey(profile) : '');
            if (requireKey && !key) throw new Error('Enter an API key for this model.');
        } else if (requireKey && profile.key_source === 'environment' && !bootstrap.providers[profile.provider]) {
            throw new Error('The server key is not set. Choose “Use my API key / token”.');
        }
        return { profile, key };
    }
    editor.addEventListener('submit', event => {
        event.preventDefault();
        if (isChecking || isBusy) return;
        try {
            const entry = readEditor(false);
            if (!entry) return;
            if (!editingId && models.length >= bootstrap.max_models) throw new Error('Add at most ' + bootstrap.max_models + ' model profiles.');
            const { profile, key } = entry;
            if (key) credentials.set(profile.id, { scope: credentialScope(profile), key });
            else credentials.delete(profile.id);
            if (editingId) models = models.map(item => item.id === editingId ? profile : item);
            else models.push(profile);
            saveSettings();
            dialog.close();
            renderModels();
        } catch (error) { showStatus(error.message, true); }
    });
    fields.provider.addEventListener('change', () => {
        fields.api_key.value = '';
        keyForgotten = true;
        syncProvider();
        showStatus('');
    });
    fields.base_url.addEventListener('input', () => {
        fields.api_key.value = '';
        keyForgotten = true;
        syncAuthentication();
    });
    fields.key_source.addEventListener('change', syncAuthentication);
    document.getElementById('forgetModelKey').addEventListener('click', () => {
        if (editingId) credentials.delete(editingId);
        keyForgotten = true;
        fields.api_key.value = '';
        syncAuthentication();
        renderModels();
        showStatus('Key cleared from this page.');
    });
    for (const [buttonId, url] of [['ollamaPreset', 'http://localhost:11434/v1'], ['lmStudioPreset', 'http://localhost:1234/v1']]) {
        document.getElementById(buttonId).addEventListener('click', () => {
            fields.base_url.value = url;
            fields.api_mode.value = 'chat';
            fields.key_source.value = 'none';
            fields.api_key.value = '';
            keyForgotten = true;
            syncAuthentication();
        });
    }
    document.getElementById('addModel').addEventListener('click', () => openEditor());
    document.getElementById('closeModelDialog').addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => { fields.api_key.value = ''; });
    dialog.addEventListener('cancel', event => { if (isChecking) event.preventDefault(); });
    document.getElementById('selectAllModels').addEventListener('click', () => {
        models.forEach(item => { item.selected = true; });
        saveSettings();
        renderModels();
    });
    document.getElementById('clearModelSelection').addEventListener('click', () => {
        models.forEach(item => { item.selected = false; });
        saveSettings();
        renderModels();
    });
    list.addEventListener('change', event => {
        const model = models.find(item => item.id === event.target.dataset.modelSelect);
        if (model) {
            model.selected = event.target.checked;
            saveSettings();
            renderModels();
            list.querySelector('[data-model-select="' + model.id + '"]').focus();
        }
    });
    list.addEventListener('click', event => {
        const edit = event.target.closest('[data-model-edit]');
        if (edit) openEditor(edit.dataset.modelEdit);
        const remove = event.target.closest('[data-model-remove]');
        if (remove && !isBusy) {
            const id = remove.dataset.modelRemove;
            credentials.delete(id);
            models = models.filter(item => item.id !== id);
            saveSettings();
            renderModels();
        }
    });
    document.getElementById('testModelConnection').addEventListener('click', async () => {
        if (isChecking) return;
        try {
            const entry = readEditor(true);
            if (!entry) return;
            isChecking = true;
            editor.querySelectorAll('input, select, button').forEach(item => { item.disabled = true; });
            showStatus('Contacting the model…');
            const response = await fetch(bootstrap.urls.check, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ...entry.profile, api_key: entry.key }),
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.error || 'Connection test failed.');
            showStatus(data.message);
        } catch (error) { showStatus(error.message, true); }
        finally {
            isChecking = false;
            editor.querySelectorAll('input, select, button').forEach(item => { item.disabled = false; });
            fields.base_url.disabled = fields.provider.value !== 'compatible';
            syncAuthentication();
        }
    });
    window.modelManager = {
        urls: bootstrap.urls,
        selectedModels: () => models.filter(item => item.selected).map(item => ({ ...publicProfile(item), api_key: pageKey(item) })),
        selectionError: () => {
            const selected = models.filter(item => item.selected);
            if (!selected.length) return 'Select at least one model.';
            const missing = selected.find(item => !keyAvailable(item));
            return missing ? 'Add an API key for “' + missing.name + '” using Edit, or deselect that model.' : '';
        },
        setBusy: value => { isBusy = value; renderModels(); },
    };
    renderModels();
})();

