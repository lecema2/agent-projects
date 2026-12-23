import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';
// Web DOM contract test, not browser screenshot or actual human trial.
test('UI user-flow: load two sources, configure, risk exception, undo, result and audit',()=>{
 let html=readFileSync(new URL('../index.html',import.meta.url),'utf8'),code=html.match(/<script type="module">([\s\S]*?)<\/script>/)[1],elements=new Map();
 const el=id=>{if(!elements.has(id))elements.set(id,{innerHTML:'',textContent:'',value:'',checked:true,dataset:{},classList:{add(){},remove(){},toggle(){}},showModal(){this.open=true},close(){this.open=false},querySelectorAll:()=>[],click(){},focus(){},setSelectionRange(){}});return elements.get(id)};
 const ctx=vm.createContext({document:{getElementById:el,querySelectorAll:()=>[],querySelector:()=>null,addEventListener(){}},location:{protocol:'file:'},console,setTimeout:()=>0,clearTimeout(){},navigator:{},Date});
 vm.runInContext(code,ctx);let run=s=>vm.runInContext(s,ctx);
 assert.match(el('main').innerHTML,/数据导入|导入与认识数据/);assert.match(el('main').innerHTML,/字段质量/);
 run("setTab('policy')");assert.match(el('main').innerHTML,/字段映射与比较条件/);assert.match(el('main').innerHTML,/硬阻断/);
 run("setTab('review'); action('goto-case')");assert.match(el('main').innerHTML,/高风险/);assert.match(el('main').innerHTML,/2001/);assert.match(el('main').innerHTML,/2003/);
 run("action('merge')");assert.equal(el('dialog').open,true);el('reason').value='演示错误复核并从日志撤回';el('dialogOK').onclick();assert.equal(run('project.stats().output'),104);
 run("action('undo',selected)");assert.equal(run('project.stats().output'),105);run("setTab('audit')");assert.match(el('main').innerHTML,/单条撤回/);
 run("setTab('result')");assert.match(el('main').innerHTML,/统一字段/);assert.match(el('main').innerHTML,/仍有/);
 run("dirty=false;selectDataset('scholar','review')");assert.equal(run('project.stats().input'),212);assert.match(el('main').innerHTML,/高风险/);
});

test('switching project during an AI request drops stale advice and navigation follows selected candidate',async()=>{
 const html=readFileSync(new URL('../index.html',import.meta.url),'utf8'),code=html.match(/<script type="module">([\s\S]*?)<\/script>/)[1],elements=new Map();
 const el=id=>{if(!elements.has(id))elements.set(id,{innerHTML:'',textContent:'',value:'',checked:true,dataset:{},classList:{add(){},remove(){},toggle(){}},showModal(){this.open=true},close(){this.open=false},querySelectorAll:()=>[],click(){}});return elements.get(id)};
 let resolveResponse;
 const ctx=vm.createContext({document:{getElementById:el,querySelectorAll:()=>[],querySelector:()=>null,addEventListener(){}},location:{protocol:'file:'},console,setTimeout:()=>0,clearTimeout(){},navigator:{},Date,fetch:()=>new Promise(resolve=>{resolveResponse=resolve})});
 vm.runInContext(code,ctx);const run=s=>vm.runInContext(s,ctx);
 run("setTab('review'); filter='blocked'; choose(project.run.candidates.at(-1).id)");
 assert.equal(run('filter'),'all');assert.equal(run('page'),1);
 run("apiReady=true; action('ask-ai')");el('dialogOK').onclick();assert.equal(typeof resolveResponse,'function');
 run("selectDataset('scholar','review')");assert.equal(run('aiNotes.size'),0);
 resolveResponse({ok:true,json:async()=>({recommendation:'match',evidence:['stale']})});
 await new Promise(resolve=>setImmediate(resolve));assert.equal(run('aiNotes.size'),0);
});
