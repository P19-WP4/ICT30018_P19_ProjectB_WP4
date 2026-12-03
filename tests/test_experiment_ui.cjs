/* DOM checks for shared Model Tester profiles, selection and advanced configs. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { JSDOM } = require('jsdom');
const root = path.resolve(__dirname, '..');
const html = execFileSync(process.env.PYTHON || 'python3', ['-c', "from app import app; print(app.test_client().get('/experiments').get_data(as_text=True))"], {cwd:root, encoding:'utf8'});
const storageKey = 'ict-project-b.model-profiles.v1';
const profile = (id, extra = {}) => ({id, name:'Saved ' + id, provider:'compatible', model:'model-' + id,
    base_url:'http://localhost:1234/v1', api_mode:'chat', key_source:'none', timeout:120, selected:true, ...extra});
const tick = () => new Promise(resolve=>setTimeout(resolve, 5));
function setup(saved) {
    const dom = new JSDOM(html, {url:'http://localhost/experiments',runScripts:'outside-only'});
    const w = dom.window, d = w.document;
    if (saved !== undefined) w.localStorage.setItem(storageKey, typeof saved === 'string' ? saved : JSON.stringify(saved));
    w.wp4PreviewUrl='/experiments/config-preview';
    w.fetch = async (url, options) => {
        assert.equal(url,w.wp4PreviewUrl);
        try {
            const agents = JSON.parse(JSON.parse(options.body).config).agents;
            return {ok:true,json:async()=>({agents})};
        } catch (_) { return {ok:false,json:async()=>({error:'Invalid configuration.'})}; }
    };
    for (const name of ['model_profiles.js', 'wp4.js']) w.eval(fs.readFileSync(path.join(root,'static',name),'utf8'));
    return {dom, w, d,
        change(el, value) {el.value = value; el.dispatchEvent(new w.Event('change', {bubbles:true}));},
        saved(profiles) {w.localStorage.setItem(storageKey, JSON.stringify(profiles)); w.dispatchEvent(new w.StorageEvent('storage', {key:storageKey}));},
        submit() {const event=new w.Event('submit',{bubbles:true,cancelable:true});d.getElementById('experimentForm').dispatchEvent(event);return event;},
    };
}
(async()=>{
    const models = [profile('alpha'), profile('beta', {key_source:'user', name:'<img src=x onerror=alert(1)>', api_key:'must-never-restore'})];
    const ui = setup(models), {w,d}=ui;
    await tick();
    assert.equal(d.querySelectorAll('[data-experiment-model]').length,2);
    assert.equal(d.querySelectorAll('#experimentModelChoices img').length,0);
    assert.equal(d.getElementById('advancedAgentSection').disabled,true);
    assert.equal(d.getElementById('startExperiment').disabled,true);
    const key=d.querySelector('[data-experiment-key="beta"]');
    assert.equal(key.value,'');
    key.value='synthetic-experiment-token';key.dispatchEvent(new w.Event('input',{bubbles:true}));
    assert.equal(d.getElementById('startExperiment').disabled,false);
    ui.change(d.getElementById('scenarioIds'),'S1 S2 S2');
    assert.match(d.getElementById('runEstimate').textContent,/48 planned trials/);
    d.getElementById('clearExperimentModels').click();
    assert.equal(d.querySelectorAll('[data-experiment-model]:checked').length,0);
    assert.equal(ui.submit().defaultPrevented,true);
    d.getElementById('selectExperimentModels').click();
    for (const el of d.querySelectorAll('#behaviourChoices input')) el.checked=['react_baseline','react_guarded'].includes(el.value);
    d.getElementById('behaviourChoices').dispatchEvent(new w.Event('change',{bubbles:true}));
    assert.match(d.getElementById('runEstimate').textContent,/24 planned trials/);
    assert.equal(ui.submit().defaultPrevented,false);
    const data=new w.FormData(d.getElementById('experimentForm'));
    const sent=JSON.parse(data.get('model_profiles'));
    assert.equal(sent.length,2);
    assert.equal(sent[1].model,'model-beta');
    assert.equal(sent[1].api_key,'synthetic-experiment-token');
    assert.equal(data.has('agents'),false);
    assert.equal(w.localStorage.getItem(storageKey).includes('synthetic-experiment-token'),false);
    assert.equal(w.sessionStorage.length,0);
    await tick();
    assert.equal(d.getElementById('experimentModelPayload').value,'');
    models[1].base_url='http://localhost:4321/v1';ui.saved(models);
    assert.equal(d.querySelector('[data-experiment-key="beta"]').value,'');
    assert.equal(d.getElementById('startExperiment').disabled,true);
    ui.saved([profile('gamma')]);
    assert.equal(d.querySelectorAll('[data-experiment-model]').length,1);
    assert.equal(d.querySelector('[data-experiment-model]').dataset.experimentModel,'gamma');
    assert.equal(d.getElementById('startExperiment').disabled,false);
    // A change missed by the storage event requires review before model calls.
    w.localStorage.setItem(storageKey,JSON.stringify([profile('delta')]));
    assert.equal(ui.submit().defaultPrevented,true);
    assert.match(d.getElementById('configStatus').textContent,/changed/);
    assert.equal(ui.submit().defaultPrevented,false);
    ui.saved([]);
    assert.equal(d.querySelectorAll('[data-experiment-model]').length,0);
    assert.equal(d.getElementById('startExperiment').disabled,true);
    // Keep the existing advanced configuration workflow working.
    ui.change(d.getElementById('agentSource'),'advanced');await tick();
    assert.equal(d.getElementById('modelTesterSection').disabled,true);
    assert.equal(d.querySelectorAll('#agentChoices input:checked').length,4);
    d.getElementById('clearAgents').click();assert.equal(ui.submit().defaultPrevented,true);
    d.getElementById('selectAgents').click();
    d.getElementById('agentConfig').value=JSON.stringify({agents:[{id:'new',name:'<img src=x onerror=alert(1)>'}]});
    d.getElementById('agentConfig').dispatchEvent(new w.Event('input'));
    assert.equal(d.getElementById('startExperiment').disabled,true);
    d.getElementById('refreshAgents').click();await tick();
    assert.equal(d.querySelectorAll('#agentChoices input').length,1);
    assert.equal(d.querySelectorAll('#agentChoices img').length,0);
    assert.equal(d.getElementById('startExperiment').disabled,false);
    d.getElementById('agentConfig').value='invalid';
    d.getElementById('refreshAgents').click();await tick();
    assert.equal(d.getElementById('startExperiment').disabled,true);
    assert.match(d.getElementById('configStatus').textContent,/Invalid/);
    ui.dom.window.close();
    const broken=setup('invalid-json');
    assert.equal(broken.d.querySelectorAll('[data-experiment-model]').length,0);
    assert.equal(broken.d.getElementById('startExperiment').disabled,true);
    broken.dom.window.close();
    console.log('Experiment UI checks passed: shared profiles, live updates, selections, credentials, estimates, validation and advanced mode.');
})().catch(e=>{console.error(e);process.exitCode=1;});
