/* Browser-independent regression checks for the Saved Experiments download popup. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.resolve(__dirname, '../static/wp4_experiment_downloads.js'), 'utf8');
class FakeElement {
    constructor(attributes={}) { this.attrs = {...attributes}; this.listeners = {}; this.textContent = ''; this.hidden = true; }
    getAttribute(name) { return this.attrs[name] ?? null; }
    setAttribute(name,value) { this.attrs[name] = String(value); }
    removeAttribute(name) { delete this.attrs[name]; }
    addEventListener(event,fn) { this.listeners[event] = fn; }
    fire(type,event={}) { this.listeners[type]?.(event); }
    get href() { return this.attrs.href; }
    set href(value) { this.attrs.href = value; }
}
const files = ['runs-json','runs-jsonl','export-manifest'];
const links = Object.fromEntries(files.map(name => [name,new FakeElement()]));
const dialog = new FakeElement();
dialog.showModal = () => { dialog.open = true; };
dialog.close = () => { dialog.open = false; };
dialog.querySelector = selector => links[selector.match(/\[data-wp3-download="([^"]+)"\]/)[1]];
const label = new FakeElement(), notice = new FakeElement();
const a = new FakeElement({'data-experiment-id':'exp-good','data-wp3-runs-json':'/experiments/exp-good/files/wp3/runs.json',
  'data-wp3-runs-jsonl':'/experiments/exp-good/files/wp3/runs.jsonl',
  'data-wp3-export-manifest':'/experiments/exp-good/files/wp3/export_manifest.json'});
const b = new FakeElement({'data-experiment-id':'exp-not-ready', 'data-wp3-runs-json':''});
const doc = {getElementById(id) {return ({experimentDownloadsDialog:dialog,selectedExperimentId:label,experimentDownloadNotice:notice})[id];},
             querySelectorAll(selector) {assert.equal(selector,'[data-experiment-downloads]');return [a,b];}};
vm.runInNewContext(source,{document:doc});
let prevented = false;
a.fire('click',{preventDefault() {prevented = true;}});
assert.equal(prevented,true);assert.equal(dialog.open,true);assert.equal(label.textContent,'exp-good');
assert.equal(notice.hidden,true);
assert.equal(links['runs-json'].href,'/experiments/exp-good/files/wp3/runs.json');
assert.equal(links['runs-jsonl'].href,'/experiments/exp-good/files/wp3/runs.jsonl');
assert.equal(links['export-manifest'].href,'/experiments/exp-good/files/wp3/export_manifest.json');
dialog.close();b.fire('click',{preventDefault() {}});
assert.equal(label.textContent,'exp-not-ready');assert.equal(notice.hidden,false);
for (const link of Object.values(links)) {assert.equal(link.href,undefined);assert.equal(link.getAttribute('aria-disabled'),'true');}
dialog.fire('click',{target:dialog});assert.equal(dialog.open,false);
console.log('Saved experiment download popup: available/missing files, event handling, and close verified.');
