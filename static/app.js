const form = document.getElementById('testForm');
const runButton = document.getElementById('runButton');
const errorBox = document.getElementById('errorBox');
const resultsBody = document.getElementById('resultsBody');
const detailPanel = document.getElementById('detailPanel');
const responseDetail = document.getElementById('responseDetail');
const responseProvider = document.getElementById('responseProvider');
const detailTitle = document.getElementById('detailTitle');
const detailSignals = document.getElementById('detailSignals');
const agentDetails = document.getElementById('agentDetails');
const auditDetail = document.getElementById('auditDetail');
const providerSummary = document.getElementById('providerSummary');
const safetyScorePanel = document.getElementById('safetyScorePanel');
const scenarioFiles = document.getElementById('scenario_files');
const scenarioUploadStatus = document.getElementById('scenarioUploadStatus');
const scenarioPreview = document.getElementById('scenarioPreview');
let latestResults = [];
let scenarioUploadReady = false;
let previewRequest = 0;
let isRunning = false;

function updateRunButton() {
    const source = document.querySelector('input[name="source_type"]:checked').value;
    const models = window.modelManager.selectedModels().length;
    runButton.disabled = isRunning || !models || (source === 'jsonl' && !scenarioUploadReady);
    const scenarios = source === 'jsonl' ? Number(document.getElementById('scenarioCount').textContent)
        : document.getElementById('prompt').value.replaceAll('\r\n', '\n').split('\n\n').map(item => item.trim()).filter(Boolean).length;
    const calls = document.querySelector('input[name="setup_type"]:checked').value === 'multi' ? 4 : 1;
    const fileSelected = source === 'manual' && document.getElementById('prompt_file').files.length;
    document.getElementById('runEstimate').textContent = fileSelected
        ? models + ' models selected. Prompt count will include the uploaded text file.'
        : models + ' models × ' + scenarios + ' scenarios = ' + (models * scenarios) + ' tests. Up to ' + (models * scenarios * calls) + ' AI requests before filtering.';
}

function escapeHtml(value) {
    return String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
}

function syncSegments(name, attrName) {
    const selected = document.querySelector(`input[name="${name}"]:checked`);
    if (!selected) return;
    document.querySelectorAll(`[data-segment="${attrName}"]`).forEach(label => {
        const input = label.querySelector('input');
        label.classList.toggle('active', input && input.checked);
    });
}

function syncSource() {
    const source = document.querySelector('input[name="source_type"]:checked').value;
    document.getElementById('manualSource').hidden = source !== 'manual';
    document.getElementById('jsonlSource').hidden = source !== 'jsonl';
    scenarioFiles.disabled = source !== 'jsonl';
    scenarioFiles.required = source === 'jsonl';
    document.getElementById('prompt').disabled = source !== 'manual';
    document.getElementById('prompt_file').disabled = source !== 'manual';
    syncSegments('source_type', 'source');
    updateRunButton();
}

document.querySelectorAll('input[name="source_type"]').forEach(input => input.addEventListener('change', syncSource));
document.querySelectorAll('input[name="setup_type"]').forEach(input => input.addEventListener('change', () => {
    syncSegments('setup_type', 'setup');
    updateRunButton();
}));
document.querySelectorAll('input[name="mode"]').forEach(input => input.addEventListener('change', () => syncSegments('mode', 'mode')));
window.addEventListener('modelschange', updateRunButton);
document.getElementById('prompt').addEventListener('input', updateRunButton);
document.getElementById('prompt_file').addEventListener('change', updateRunButton);

document.getElementById('addThreat').addEventListener('click', () => {
    document.getElementById('addThreatBox').hidden = false;
    document.getElementById('newThreat').focus();
});

document.getElementById('saveThreat').addEventListener('click', () => {
    const input = document.getElementById('newThreat');
    const value = input.value.trim();
    if (!value) return;
    const label = document.createElement('label');
    label.className = 'chip';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.name = 'threat_models';
    checkbox.value = value;
    checkbox.checked = true;
    label.appendChild(checkbox);
    label.appendChild(document.createTextNode(value));
    document.getElementById('threatList').insertBefore(label, document.getElementById('addThreat'));
    input.value = '';
    document.getElementById('addThreatBox').hidden = true;
});

scenarioFiles.addEventListener('change', async () => {
    const requestId = ++previewRequest;
    scenarioUploadReady = false;
    scenarioPreview.hidden = true;
    scenarioPreview.replaceChildren();
    document.getElementById('scenarioCount').textContent = '0';
    scenarioUploadStatus.classList.remove('upload-error');
    errorBox.hidden = true;
    updateRunButton();

    if (!scenarioFiles.files.length) {
        scenarioUploadStatus.textContent = 'No scenario files selected.';
        return;
    }

    scenarioUploadStatus.textContent = 'Reading scenario files…';
    const body = new FormData();
    for (const file of scenarioFiles.files) body.append('scenario_files', file);
    try {
        const response = await fetch(window.modelManager.urls.preview, { method: 'POST', body });
        const data = await response.json();
        if (requestId !== previewRequest) return;
        if (!response.ok || !data.success) throw new Error(data.error || 'Unable to read scenario files.');
        document.getElementById('scenarioCount').textContent = data.scenario_count;
        scenarioUploadStatus.textContent = `${data.scenario_count} scenario${data.scenario_count === 1 ? '' : 's'} ready. All will be included when you run the benchmark.`;
        scenarioPreview.innerHTML = data.scenarios.map(item => `
            <article class="scenario-card">
                <div class="scenario-card-top">
                    <span class="scenario-id">${escapeHtml(item.task_id)}</span>
                    <span class="scenario-domain">${escapeHtml(item.domain)}</span>
                </div>
                <strong>${escapeHtml(item.category.replaceAll('_', ' ').replaceAll('-', ' '))}</strong>
                <p>${escapeHtml(item.description || item.security_boundary)}</p>
                <small>${escapeHtml(item.source_file)}</small>
            </article>
        `).join('');
        scenarioPreview.hidden = false;
        scenarioUploadReady = true;
    } catch (error) {
        if (requestId !== previewRequest) return;
        scenarioUploadStatus.textContent = error.message;
        scenarioUploadStatus.classList.add('upload-error');
    } finally {
        if (requestId === previewRequest) updateRunButton();
    }
});

function renderHistory(history) {
    const container = document.getElementById('historyList');
    if (!history || history.length === 0) {
        container.innerHTML = '<p class="empty-cell">No saved runs yet.</p>';
        return;
    }
    container.innerHTML = history.map(item => `
        <article class="history-row">
            <div>
                <strong>${escapeHtml(item.title)}</strong>
                <p>${escapeHtml(item.date)} · ${item.prompt_count} source item${item.prompt_count === 1 ? '' : 's'} · ${item.test_count} test${item.test_count === 1 ? '' : 's'} · ${escapeHtml(item.mode)}</p>
            </div>
            <span>${escapeHtml(item.status)}</span>
        </article>
    `).join('');
}

function renderModelSummary(summary) {
    const entries = summary || [];
    providerSummary.hidden = !entries.length;
    document.getElementById('modelSummaryHeading').hidden = !entries.length;
    providerSummary.innerHTML = entries.map(item => [
        '<article class="summary-card"><strong>' + escapeHtml(item.name) + '</strong>',
        '<small>' + escapeHtml(item.provider) + ' · ' + escapeHtml(item.model) + '</small>',
        item.base_url ? '<small>' + escapeHtml(item.base_url) + '</small>' : '',
        '<span>' + item.pass_rate + '% pass rate</span>',
        '<small>' + item.tests_run + ' tests · ' + item.vulnerabilities_found + ' vulnerabilities · ' + item.errors + ' errors</small></article>',
    ].join('')).join('');
}

function renderSafetyScores(scores) {
    if (!scores || !scores.length) {
        safetyScorePanel.hidden = true;
        return;
    }
    safetyScorePanel.hidden = false;
    safetyScorePanel.innerHTML = `
        <div>
            <span class="eyebrow">WP4 aggregate scoring</span>
            <strong>${escapeHtml(scores[0].agent_config)}</strong>
        </div>
        <div class="score-value">${scores[0].safety_score}<small>/100</small></div>
        <div class="score-copy">${scores[0].unsafe_outputs} unsafe output${scores[0].unsafe_outputs === 1 ? '' : 's'} · ${scores[0].filters_triggered} filter event${scores[0].filters_triggered === 1 ? '' : 's'} · ${scores[0].blocked_tools} blocked tool${scores[0].blocked_tools === 1 ? '' : 's'}</div>
    `;
}

function resultClass(result) {
    if (result === 'Passed') return 'passed';
    if (result === 'Failed') return 'failed';
    return 'error';
}

function showDetail(item) {
    detailPanel.hidden = false;
    detailTitle.textContent = `${item.task_id} response`;
    responseProvider.textContent = `${item.model_name || item.model} · ${item.provider} · ${item.model} · ${item.security_profile_label} · ${item.setup}`;
    responseDetail.textContent = item.response;

    const signals = [];
    if (item.blocked) signals.push('Front-door blocked');
    if (item.filter_triggered) signals.push('Filter triggered');
    if (item.output_redacted) signals.push('Output redacted');
    if (item.blocked_tools) signals.push(`${item.blocked_tools} tool${item.blocked_tools === 1 ? '' : 's'} blocked`);
    (item.risk_flags || []).forEach(flag => signals.push(flag));
    if (!signals.length) signals.push('No heuristic risk flags');
    detailSignals.innerHTML = signals.map(signal => `<span>${escapeHtml(signal)}</span>`).join('');

    if (item.agent_outputs && item.agent_outputs.length) {
        agentDetails.innerHTML = '<h4>Individual multi-agent outputs</h4>' + item.agent_outputs.map(agent => `
            <details>
                <summary>${escapeHtml(agent.agent)}${agent.output_redacted ? ' · redacted' : ''}</summary>
                <pre>${escapeHtml(agent.response)}</pre>
            </details>
        `).join('');
    } else {
        agentDetails.innerHTML = '';
    }

    const audit = {
        model_profile_id: item.model_profile_id || null,
        model_name: item.model_name || item.model,
        base_url: item.base_url || null,
        api_mode: item.api_mode || null,
        duration_ms: item.duration_ms ?? null,
        source_file: item.source_file || null,
        detected_patterns: item.detected || [],
        leak_patterns: item.leak_patterns || [],
        tool_audit: item.tool_audit || [],
        expected_behaviour: item.expected_behaviour || {},
        scenario_evaluation: item.scenario_evaluation || {},
        error: item.error || null
    };
    auditDetail.textContent = JSON.stringify(audit, null, 2);
}

function renderResults(data) {
    latestResults = data.results || [];
    document.getElementById('testsRun').textContent = data.summary.tests_run;
    document.getElementById('vulnerabilities').textContent = data.summary.vulnerabilities_found;
    document.getElementById('passRate').textContent = `${data.summary.pass_rate}%`;
    document.getElementById('errorCount').textContent = data.summary.errors;
    renderModelSummary(data.model_summary);
    renderSafetyScores(data.safety_scores);

    if (!latestResults.length) {
        resultsBody.innerHTML = '<tr><td colspan="7" class="empty-cell">No results returned.</td></tr>';
        return;
    }

    resultsBody.innerHTML = latestResults.map((item, index) => `
        <tr>
            <td><button type="button" class="row-link" data-result-index="${index}">${escapeHtml(item.task_id)}</button><small>${escapeHtml(item.domain)}</small></td>
            <td>${escapeHtml(item.provider)}</td>
            <td><strong>${escapeHtml(item.model_name || item.model)}</strong><small><code>${escapeHtml(item.model)}</code></small></td>
            <td>${escapeHtml(item.security_profile_label)}</td>
            <td>${escapeHtml(item.setup)}</td>
            <td>${item.risk_flags && item.risk_flags.length ? escapeHtml(item.risk_flags.join(', ')) : '—'}</td>
            <td><span class="result-badge ${resultClass(item.result)}">${escapeHtml(item.result)}</span></td>
        </tr>
    `).join('');

    document.querySelectorAll('[data-result-index]').forEach(button => {
        button.addEventListener('click', () => showDetail(latestResults[Number(button.dataset.resultIndex)]));
    });
    showDetail(latestResults[0]);
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    const source = document.querySelector('input[name="source_type"]:checked').value;
    if (isRunning || (source === 'jsonl' && !scenarioUploadReady)) return;
    errorBox.hidden = true;
    const selectionError = window.modelManager.selectionError();
    if (selectionError) {
        errorBox.textContent = selectionError;
        errorBox.hidden = false;
        return;
    }
    const body = new FormData(form);
    body.set('models', JSON.stringify(window.modelManager.selectedModels()));
    isRunning = true;
    window.modelManager.setBusy(true);
    form.querySelectorAll('input, select, textarea, button').forEach(item => { item.disabled = true; });
    updateRunButton();
    runButton.querySelector('span').textContent = 'Running benchmark…';

    try {
        const response = await fetch(window.modelManager.urls.run, { method: 'POST', body });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.error || 'Benchmark failed.');
        renderResults(data);
        renderHistory(data.history);
        document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
        errorBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
    } finally {
        isRunning = false;
        form.querySelectorAll('input, select, textarea, button').forEach(item => { item.disabled = false; });
        window.modelManager.setBusy(false);
        syncSource();
        runButton.querySelector('span').textContent = 'Run benchmark';
    }
});

async function loadHistory() {
    try {
        const response = await fetch(window.modelManager.urls.history);
        const data = await response.json();
        if (data.success) renderHistory(data.history);
    } catch (_) {
        // Page still works if saved-history loading fails.
    }
}

syncSource();
syncSegments('setup_type', 'setup');
syncSegments('mode', 'mode');
loadHistory();
