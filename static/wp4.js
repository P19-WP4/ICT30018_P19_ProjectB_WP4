(() => {
    'use strict';
    const form = document.getElementById('experimentForm');
    const source = document.getElementById('agentSource');
    const editor = document.getElementById('agentConfig');
    const choices = document.getElementById('agentChoices');
    const modelChoices = document.getElementById('experimentModelChoices');
    const behaviourChoices = document.getElementById('behaviourChoices');
    const status = document.getElementById('configStatus');
    const syncStatus = document.getElementById('modelSyncStatus');
    const start = document.getElementById('startExperiment');
    const payload = document.getElementById('experimentModelPayload');
    const bootstrap = JSON.parse(document.getElementById('experimentModelBootstrap').textContent);
    const shared = window.modelProfiles;
    let loaded = null, advancedError = '', previewVersion = 0, scenarioCount = 0, suiteVersion = 0;
    let models = [], snapshot = '', storageError = '';
    const selected = new Set(), credentials = new Map();
    const fromTester = () => source.value === 'model_tester';
    const scope = model => JSON.stringify([model.provider, model.base_url, model.key_source]);
    const keyFor = model => credentials.get(model.id)?.scope === scope(model) ? credentials.get(model.id).key : '';
    const chosenModels = () => models.filter(model => selected.has(model.id));
    const behaviourCount = () => behaviourChoices.querySelectorAll('input:checked').length;

    function selectionError() {
        if (!fromTester()) {
            if (loaded !== editor.value) return advancedError || 'Load configuration choices after editing.';
            return choices.querySelector('input:checked') ? '' : 'Select at least one agent configuration.';
        }
        if (storageError) return storageError;
        const chosen = chosenModels();
        if (!chosen.length) return 'Select at least one Model Tester model.';
        if (!behaviourCount()) return 'Select at least one agent behaviour.';
        if (chosen.length * behaviourCount() > 50) return 'Select at most 50 model and behaviour combinations.';
        for (const model of chosen) {
            if (model.key_source === 'user' && !keyFor(model).trim()) return 'Enter an API key for “' + model.name + '”.';
            if (model.key_source === 'environment' && !bootstrap.providers[model.provider]) {
                return 'The server key for “' + model.name + '” is not set. Edit its key source in Model Tester or deselect it.';
            }
        }
        return '';
    }
    function update() {
        const problem = selectionError();
        status.textContent = problem || (fromTester() ? 'Ready to run your selected models.' : 'Configurations loaded.');
        start.disabled = Boolean(problem);
        const agents = fromTester() ? chosenModels().length * behaviourCount() : choices.querySelectorAll('input:checked').length;
        const ids = new Set(document.getElementById('scenarioIds').value.trim().split(/\s+/).filter(Boolean));
        const count = ids.size || scenarioCount;
        document.getElementById('runEstimate').textContent = count
            ? (agents * count * Number(form.elements.repeats.value)) + ' planned trials' +
              (fromTester() ? ' (' + chosenModels().length + ' models × ' + behaviourCount() + ' behaviours × ' + count + ' scenarios × ' + form.elements.repeats.value + ' repeats).' : '.') +
              ' Each trial may make several model requests.'
            : 'Choose a suite to estimate the trial count.';
        document.getElementById('selectExperimentModels').disabled = !models.length;
        document.getElementById('clearExperimentModels').disabled = !selected.size;
    }
    function renderModels() {
        modelChoices.replaceChildren();
        if (!models.length) {
            const empty = document.createElement('p');
            empty.textContent = 'No saved models. Add a model in Model Tester, then choose Refresh models.';
            modelChoices.append(empty);
        }
        for (const model of models) {
            const row = document.createElement('article'); row.className = 'experiment-model-row';
            const label = document.createElement('label'); label.className = 'model-choice';
            const check = document.createElement('input'); check.type = 'checkbox';
            check.dataset.experimentModel = model.id; check.checked = selected.has(model.id);
            const detail = document.createElement('span');
            const name = document.createElement('strong'); name.textContent = model.name;
            const identifier = document.createElement('code'); identifier.textContent = model.model;
            const connection = document.createElement('small');
            connection.textContent = shared.providers[model.provider] + ' · ' + model.api_mode.replaceAll('_', ' ') + (model.base_url ? ' · ' + model.base_url : '');
            detail.append(name, identifier, connection); label.append(check, detail); row.append(label);
            if (model.key_source === 'user') {
                const group = document.createElement('div'); group.className = 'experiment-key'; group.hidden = !check.checked;
                const keyLabel = document.createElement('label'); keyLabel.textContent = 'API key for ' + model.name;
                const input = document.createElement('input'); input.type = 'password';
                input.id = 'experiment-key-' + model.id; keyLabel.htmlFor = input.id;
                input.autocomplete = 'off'; input.maxLength = 4096; input.dataset.experimentKey = model.id;
                input.placeholder = 'Paste a key for this experiment'; input.value = keyFor(model);
                group.append(keyLabel, input); row.append(group);
            } else {
                const auth = document.createElement('small');
                auth.textContent = model.key_source === 'none' ? 'No API key required' :
                    bootstrap.providers[model.provider] ? 'Uses the server environment key' : 'Server environment key is not set';
                row.append(auth);
            }
            modelChoices.append(row);
        }
        update();
    }
    function syncModels() {
        try {
            const fresh = shared.read(bootstrap.models, bootstrap.max_models);
            const next = JSON.stringify(fresh);
            if (next === snapshot && !storageError) return false;
            const oldIds = new Set(models.map(model => model.id));
            const newIds = new Set(fresh.map(model => model.id));
            for (const id of selected) if (!newIds.has(id)) selected.delete(id);
            for (const id of credentials.keys()) if (!newIds.has(id)) credentials.delete(id);
            for (const model of fresh) {
                if (!oldIds.has(model.id) && model.selected) selected.add(model.id);
                if (credentials.has(model.id) && credentials.get(model.id).scope !== scope(model)) credentials.delete(model.id);
            }
            models = fresh; snapshot = next; storageError = '';
            syncStatus.textContent = models.length + ' models available from Model Tester.';
            renderModels(); return true;
        } catch (_) {
            models = []; snapshot = ''; selected.clear(); credentials.clear();
            storageError = 'Saved models could not be read. Allow browser storage and open Model Tester to check your profiles.';
            syncStatus.textContent = storageError; renderModels(); return true;
        }
    }
    async function refreshAdvanced() {
        const version = ++previewVersion, content = editor.value;
        loaded = null; advancedError = 'Loading configuration choices…'; update();
        try {
            const response = await fetch(window.wp4PreviewUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: content }) });
            const data = await response.json();
            if (version !== previewVersion || content !== editor.value) return;
            if (!response.ok) throw new Error(data.error || 'Invalid configuration.');
            choices.replaceChildren();
            const legend = document.createElement('legend'); legend.textContent = 'Agents to run'; choices.append(legend);
            for (const agent of data.agents) {
                const label = document.createElement('label'), input = document.createElement('input');
                input.type = 'checkbox'; input.name = 'agent_ids'; input.value = agent.id; input.checked = true;
                label.append(input, document.createTextNode(agent.name + ' · ' + agent.id)); choices.append(label);
            }
            loaded = content; advancedError = '';
        } catch (error) {
            if (version !== previewVersion) return;
            advancedError = error.message;
        }
        update();
    }
    source.addEventListener('change', () => {
        const tester = document.getElementById('modelTesterSection'), advanced = document.getElementById('advancedAgentSection');
        tester.hidden = tester.disabled = !fromTester(); advanced.hidden = advanced.disabled = fromTester();
        payload.value = '';
        if (fromTester()) { syncModels(); update(); }
        else if (loaded !== editor.value) refreshAdvanced();
        else update();
    });
    document.getElementById('refreshModels').addEventListener('click', () => { syncModels(); update(); });
    window.addEventListener('storage', event => { if (event.key === shared.storageKey || event.key === null) syncModels(); });
    window.addEventListener('focus', syncModels);
    window.addEventListener('pageshow', syncModels);
    window.addEventListener('pagehide', () => {
        credentials.clear(); payload.value = '';
        modelChoices.querySelectorAll('[data-experiment-key]').forEach(input => { input.value = ''; });
        update();
    });
    for (const [id, checked] of [['selectExperimentModels', true], ['clearExperimentModels', false]]) {
        document.getElementById(id).addEventListener('click', () => {
            selected.clear(); if (checked) models.forEach(model => selected.add(model.id)); renderModels();
        });
    }
    modelChoices.addEventListener('change', event => {
        const id = event.target.dataset.experimentModel;
        if (id) {
            if (event.target.checked) selected.add(id); else selected.delete(id);
            const group = event.target.closest('article').querySelector('.experiment-key');
            if (group) group.hidden = !event.target.checked;
            update();
        }
    });
    modelChoices.addEventListener('input', event => {
        const model = models.find(item => item.id === event.target.dataset.experimentKey);
        if (model) { credentials.set(model.id, { scope: scope(model), key: event.target.value }); update(); }
    });
    document.getElementById('refreshAgents').addEventListener('click', refreshAdvanced);
    editor.addEventListener('input', () => { previewVersion++; loaded = null; advancedError = ''; update(); });
    document.getElementById('configFile').addEventListener('change', async event => {
        if (event.target.files[0]) { editor.value = await event.target.files[0].text(); await refreshAdvanced(); }
    });
    for (const [id, checked] of [['selectAgents', true], ['clearAgents', false]]) {
        document.getElementById(id).addEventListener('click', () => { choices.querySelectorAll('input').forEach(input => input.checked = checked); update(); });
    }
    form.addEventListener('change', update);
    document.getElementById('repeats').addEventListener('input', update);
    document.getElementById('scenarioIds').addEventListener('input', update);
    document.getElementById('suite').addEventListener('change', async event => {
        const version = ++suiteVersion; scenarioCount = 0; update();
        if (event.target.files[0]) {
            const text = await event.target.files[0].text();
            if (version !== suiteVersion) return;
            scenarioCount = text.split(/\r?\n/).filter(line => line.trim()).length;
        }
        update();
    });
    form.addEventListener('submit', event => {
        payload.value = '';
        if (fromTester() && syncModels()) {
            event.preventDefault(); status.textContent = 'Model profiles changed. Review the current selection before starting.'; return;
        }
        if (selectionError()) { event.preventDefault(); update(); return; }
        if (fromTester()) payload.value = JSON.stringify(chosenModels().map(model => ({ ...shared.publicProfile(model), api_key: keyFor(model).trim() })));
        setTimeout(() => { payload.value = ''; }, 0);
    });
    syncModels();
})();
