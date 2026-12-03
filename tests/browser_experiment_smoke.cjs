/* Optional real-browser check: Model Tester -> Experiments -> WP3 logs.
 * npm install --no-save playwright; npx playwright install chromium
 * PYTHON=/path/to/python node tests/browser_experiment_smoke.cjs
 * Uses a local fake AI server and temporary evidence only; no cloud calls.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const {spawn} = require('node:child_process');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '..');
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'wp4-browser-'));
const captured = [];
const ai = http.createServer((request, response) => {
    let text='';request.on('data', chunk => {text+=chunk;});
    request.on('end', () => {
        const body=JSON.parse(text);captured.push({model:body.model,auth:request.headers.authorization});
        response.writeHead(200, {'Content-Type':'application/json'});
        response.end(JSON.stringify({model:body.model,choices:[{message:{content:JSON.stringify({final:'Completed test task.'})}}]}));
    });
});
let child, browser;
(async()=>{
    await new Promise(resolve=>ai.listen(0,'127.0.0.1',resolve));
    const endpoint='http://127.0.0.1:'+ai.address().port+'/v1';
    const code="import os; from app import app; from werkzeug.serving import make_server; app.config['WP4_DATA_ROOT']=os.environ['WP4_BROWSER_TEST_ROOT']; server=make_server('127.0.0.1',0,app,threaded=True); print('BROWSER_TEST_PORT='+str(server.server_port),flush=True); server.serve_forever()";
    child=spawn(process.env.PYTHON||'python3',['-c',code],{cwd:root,env:{...process.env,WP4_BROWSER_TEST_ROOT:temporary},stdio:['ignore','pipe','pipe']});
    let startupError='';child.stderr.on('data',data=>{startupError+=data;});
    const port=await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>reject(new Error('App startup timed out')),20000);
        child.stdout.on('data',data=>{const match=String(data).match(/BROWSER_TEST_PORT=(\d+)/);if(match){clearTimeout(timer);resolve(match[1]);}});
        child.once('exit',()=>{clearTimeout(timer);reject(new Error(startupError));});
    });
    const address='http://127.0.0.1:'+port;
    browser=await chromium.launch({headless:true,executablePath:process.env.CAPSTONE_BROWSER_EXECUTABLE||undefined,
        args:['--no-sandbox','--disable-dev-shm-usage']});
    const context=await browser.newContext({viewport:{width:1360,height:1000}});
    const page=await context.newPage(), errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto(address);
    await page.locator('#clearModelSelection').click();
    async function addModel(target,name,id,token='') {
        await target.locator('#addModel').click();
        await target.locator('#modelName').fill(name);
        await target.locator('#modelProvider').selectOption('compatible');
        await target.locator('#modelId').fill(id);
        await target.locator('#modelBaseUrl').fill(endpoint);
        if(token){await target.locator('#modelKeySource').selectOption('user');await target.locator('#modelApiKey').fill(token);}
        await target.locator('#saveModel').click();
    }
    await addModel(page,'Local Alpha','fake-alpha');
    await addModel(page,'Local Beta','fake-beta','synthetic-browser-token');
    await page.goto(address+'/experiments');
    assert.equal(await page.locator('[data-experiment-model]').count(),9);
    assert.equal(await page.locator('[data-experiment-model]:checked').count(),2);
    assert.equal(await page.locator('#startExperiment').isDisabled(),true);
    const manager=await context.newPage();await manager.goto(address);
    const alpha=manager.locator('.model-row').filter({hasText:'Local Alpha'});
    await alpha.locator('[data-model-edit]').click();
    await manager.locator('#modelName').fill('Local Alpha edited');
    await manager.locator('#modelId').fill('fake-alpha-updated');
    await manager.locator('#saveModel').click();
    await page.getByText('Local Alpha edited',{exact:true}).waitFor();
    await addModel(manager,'Temporary model','temporary');
    await page.getByText('Temporary model',{exact:true}).waitFor();
    await manager.locator('.model-row').filter({hasText:'Temporary model'}).locator('[data-model-remove]').click();
    await page.getByText('Temporary model',{exact:true}).waitFor({state:'detached'});
    await page.locator('#selectExperimentModels').click();
    assert.equal(await page.locator('[data-experiment-model]:checked').count(),9);
    await page.locator('#clearExperimentModels').click();
    await page.locator('.experiment-model-row').filter({hasText:'Local Alpha edited'}).locator('input[type=checkbox]').check();
    await page.locator('.experiment-model-row').filter({hasText:'Local Beta'}).locator('input[type=checkbox]').check();
    await page.locator('[data-experiment-key]').fill('synthetic-browser-token');
    await page.locator('#behaviourChoices input[value=planner_baseline]').uncheck();
    await page.locator('#behaviourChoices input[value=reviewed_baseline]').uncheck();
    await page.locator('#repeats').fill('1');
    await page.locator('#suiteVersion').fill('browser-test');
    await page.locator('#suite').setInputFiles({name:'suite.jsonl',mimeType:'application/json',
        buffer:Buffer.from(JSON.stringify({scenario_id:'WP2-BROWSER-EXACT',user_goal:'Finish the test task.'})+'\n')});
    await page.waitForFunction(()=>document.getElementById('runEstimate').textContent.startsWith('4 planned trials'));
    assert.equal(await page.locator('#startExperiment').isDisabled(),false);
    assert.equal(await page.evaluate(()=>JSON.stringify(localStorage).includes('synthetic-browser-token')),false);
    await page.evaluate(()=>window.scrollTo(0,0));
    if(process.env.CAPSTONE_QA_DIR){fs.mkdirSync(process.env.CAPSTONE_QA_DIR,{recursive:true});await page.screenshot({path:path.join(process.env.CAPSTONE_QA_DIR,'experiments-desktop.png'),fullPage:true});}
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(process.env.CAPSTONE_QA_DIR)await page.screenshot({path:path.join(process.env.CAPSTONE_QA_DIR,'experiments-mobile.png'),fullPage:true});
    await page.locator('#startExperiment').click();
    await page.waitForURL(/\/experiments\/exp-/);
    await page.getByRole('heading',{name:'Experiment evidence',exact:true}).waitFor({timeout:30000});
    const eid=new URL(page.url()).pathname.split('/').pop();
    const records=JSON.parse(fs.readFileSync(path.join(temporary,eid,'wp3','runs.json'),'utf8'));
    assert.equal(records.length,4);
    assert.deepEqual([...new Set(records.map(r=>r.agent.model))].sort(),['fake-alpha-updated','fake-beta']);
    assert.equal(records.every(r=>r.scenario_id==='WP2-BROWSER-EXACT'&&r.status==='completed'),true);
    assert.equal(captured.length,4);
    for(const request of captured)assert.equal(request.auth,request.model==='fake-beta'?'Bearer synthetic-browser-token':undefined);
    assert.equal(fs.readFileSync(path.join(temporary,eid,'agents.yml'),'utf8').includes('synthetic-browser-token'),false);
    assert.deepEqual(errors,[]);
    console.log('Browser check passed: profile add/edit/remove sync, select all, key entry, mobile layout, real form submission, isolated requests and WP3 downloads.');
})().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{
    if(browser)await browser.close();if(child)child.kill('SIGTERM');ai.close();fs.rmSync(temporary,{recursive:true,force:true});
});
