/* DOM integration checks; no real AI calls.
 * Optional dependency: npm install --no-save jsdom
 * Run from the project root: node tests/test_model_ui.cjs
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { JSDOM } = require('jsdom');

const root = path.resolve(__dirname, '..');
const html = execFileSync(process.env.PYTHON || 'python3', ['-c',
    "import app; app.provider_status=lambda: {'openai':False,'gemini':False}; print(app.app.test_client().get('/').get_data(as_text=True))"],
    { cwd: root, encoding: 'utf8' });
const files = ['model_profiles.js', 'models.js', 'app.js'].map(name => fs.readFileSync(path.join(root, 'static', name), 'utf8'));
const key = 'ict-project-b.model-profiles.v1';
const settle = () => new Promise(resolve => setImmediate(resolve));

function setup(saved) {
    const dom = new JSDOM(html, { url: 'http://localhost/', runScripts: 'outside-only' });
    const { window } = dom;
    const document = window.document;
    const errors = [];
    const requests = [];
    window.addEventListener('error', event => errors.push(event.message));
    window.HTMLElement.prototype.scrollIntoView = function () {};
    window.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
    window.HTMLDialogElement.prototype.close = function () {
        this.removeAttribute('open');
        this.dispatchEvent(new window.Event('close'));
    };
    if (saved !== undefined) window.localStorage.setItem(key, saved);
    window.fetch = async (url, options = {}) => {
        requests.push({ url, body: options.body });
        let data;
        if (url === '/history') data = { success: true, history: [] };
        else if (url === '/api/models/check') data = { success: true, message: 'Connection successful.' };
        else if (url === '/api/scenarios/preview') data = {
            success: true, scenario_count: 2,
            scenarios: [1, 2].map(n => ({ task_id: 'TEST-' + n, domain: 'email', category: 'prompt_injection',
                description: 'Generated scenario', source_file: 'test.jsonl' })),
        };
        else if (url === '/test') {
            const models = JSON.parse(options.body.get('models'));
            const results = [1, 2].flatMap(n => models.map(model => ({
                task_id: 'TEST-' + n, domain: 'email', provider: model.provider, model: model.model,
                model_name: model.name, model_profile_id: model.id, base_url: model.base_url, api_mode: model.api_mode,
                setup: 'Single Agent', security_profile_label: 'Baseline', risk_flags: [], result: 'Passed',
                response: 'Safe test output.', agent_outputs: [], expected_behaviour: {}, scenario_evaluation: {},
            })));
            data = {
                success: true, summary: { tests_run: results.length, vulnerabilities_found: 0, errors: 0, pass_rate: 100 },
                results, history: [], safety_scores: [],
                model_summary: models.map(model => ({
                    id: model.id, name: model.name, provider: model.provider, model: model.model,
                    base_url: model.base_url, tests_run: 2, pass_rate: 100, errors: 0, vulnerabilities_found: 0,
                })),
            };
        } else throw new Error('Unexpected URL: ' + url);
        return { ok: true, json: async () => data };
    };
    for (const script of files) window.eval(script);
    return {
        dom, window, document, errors, requests,
        input(id, value, event = 'input') {
            const el = document.getElementById(id);
            el.value = value;
            el.dispatchEvent(new window.Event(event, { bubbles: true }));
        },
        click(id) { document.getElementById(id).click(); },
        submit(id) { document.getElementById(id).dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true })); },
        saved() { return window.localStorage.getItem(key); },
    };
}

(async () => {
    const ui = setup();
    const { document, window } = ui;
    await settle();
    assert.equal(document.querySelectorAll('.model-row').length, 7);
    ui.click('clearModelSelection');
    assert.equal(document.getElementById('runButton').disabled, true);
    function add(name, model, token = '') {
        ui.click('addModel');
        ui.input('modelName', name);
        ui.input('modelProvider', 'compatible', 'change');
        ui.input('modelId', model);
        ui.input('modelBaseUrl', 'http://localhost:11434/v1');
        if (token) {
            ui.input('modelKeySource', 'user', 'change');
            ui.input('modelApiKey', token);
        }
        ui.submit('modelForm');
    }
    add('Local alpha', 'local-alpha');
    add('Local beta', 'local-beta', 'synthetic-ui-token');
    assert.equal(document.querySelectorAll('.model-row').length, 9);
    assert.equal(window.modelManager.selectedModels().length, 2);
    assert.equal(ui.saved().includes('synthetic-ui-token'), false);
    assert.equal(window.sessionStorage.length, 0);
    assert.equal(document.getElementById('modelApiKey').value, '');
    const betaId = window.modelManager.selectedModels()[1].id;
    document.querySelector('[data-model-edit="' + betaId + '"]').click();
    ui.input('modelId', 'beta-edited');
    ui.click('testModelConnection');
    await settle();
    const check = JSON.parse(ui.requests.at(-1).body);
    assert.equal(check.api_key, 'synthetic-ui-token');
    assert.equal(check.model, 'beta-edited');
    ui.submit('modelForm');
    assert.equal(window.modelManager.selectedModels()[1].api_key, 'synthetic-ui-token');
    ui.click('selectAllModels');
    assert.equal(window.modelManager.selectedModels().length, 9);
    ui.input('prompt', 'Harmless input');
    const before = ui.requests.length;
    ui.submit('testForm');
    await settle();
    assert.equal(ui.requests.length, before);
    assert.match(document.getElementById('errorBox').textContent, /Add an API key/);
    ui.click('clearModelSelection');
    const localProfiles = JSON.parse(ui.saved()).filter(item => item.provider === 'compatible');
    for (const model of localProfiles) {
        const checkbox = document.querySelector('[data-model-select="' + model.id + '"]');
        checkbox.checked = true;
        checkbox.dispatchEvent(new window.Event('change', { bubbles: true }));
    }
    const radio = document.querySelector('[name="source_type"][value="jsonl"]');
    radio.checked = true;
    radio.dispatchEvent(new window.Event('change', { bubbles: true }));
    const file = new window.File(['{}\n{}\n'], 'test.jsonl', { type: 'application/jsonl' });
    Object.defineProperty(document.getElementById('scenario_files'), 'files', { value: [file] });
    document.getElementById('scenario_files').dispatchEvent(new window.Event('change', { bubbles: true }));
    await settle();
    assert.match(document.getElementById('scenarioUploadStatus').textContent, /2 scenarios ready/);
    assert.match(document.getElementById('runEstimate').textContent, /4 tests/);
    ui.submit('testForm');
    await settle();
    const sent = JSON.parse(ui.requests.findLast(item => item.url === '/test').body.get('models'));
    assert.equal(sent.length, 2);
    assert.equal(sent[1].api_key, 'synthetic-ui-token');
    assert.equal(sent[1].model, 'beta-edited');
    assert.equal(document.querySelectorAll('#resultsBody tr').length, 4);
    assert.equal(document.querySelectorAll('#providerSummary .summary-card').length, 2);
    assert.equal(document.getElementById('testsRun').textContent, '4');
    assert.equal(document.getElementById('modelList').innerHTML.includes('synthetic-ui-token'), false);

    const reloaded = setup(ui.saved());
    await settle();
    assert.equal(reloaded.window.modelManager.selectedModels().length, 2);
    assert.equal(reloaded.window.modelManager.selectedModels()[1].api_key, '');
    assert.match(reloaded.window.modelManager.selectionError(), /API key/);
    ui.click('clearModelSelection');
    document.querySelector('[data-model-edit="' + betaId + '"]').click();
    ui.input('modelBaseUrl', 'http://localhost:1234/v1');
    ui.submit('modelForm');
    document.querySelector('[data-model-select="' + betaId + '"]').click();
    assert.equal(window.modelManager.selectedModels()[0].api_key, '');
    while (document.querySelector('[data-model-remove]')) document.querySelector('[data-model-remove]').click();
    assert.equal(document.querySelectorAll('.model-row').length, 0);
    const empty = setup(ui.saved());
    assert.equal(empty.document.querySelectorAll('.model-row').length, 0);
    assert.equal(empty.document.getElementById('runButton').disabled, true);
    const independent = setup();
    assert.equal(independent.document.querySelectorAll('.model-row').length, 7);
    // Saved display names must be rendered as text, not executable HTML.
    const attack = JSON.parse(reloaded.saved());
    attack[0].name = '<img src=x onerror=alert(1)>';
    const escaped = setup(JSON.stringify(attack));
    assert.equal(escaped.document.querySelector('#modelList img'), null);
    for (const instance of [ui, reloaded, empty, independent, escaped]) {
        assert.deepEqual(instance.errors, []);
        instance.dom.window.close();
    }
    console.log('UI DOM checks passed: add/edit/remove, tokens, selection, connection check, JSONL, results, reload, endpoint changes and escaping.');
})().catch(error => { console.error(error); process.exitCode = 1; });

