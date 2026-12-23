import {readFileSync,writeFileSync} from 'node:fs';import {performance} from 'node:perf_hooks';import {Project} from '../engine.mjs';
const read=id=>JSON.parse(readFileSync(new URL('../data/'+id+'.json',import.meta.url),'utf8').replace(/^\uFEFF/,''));
const results=[];
for(const id of ['acm','scholar']){const d=read(id),start=performance.now(),p=new Project(d.left,d.right),ms=+(performance.now()-start).toFixed(2),truth=new Set(d.truth.map(x=>x.join('|'))),key=c=>p.a.records[c.i].id+'|'+p.b.records[c.j].id;
 const metrics=c=>{let tp=c.filter(x=>truth.has(key(x))).length,fp=c.length-tp,fn=truth.size-tp;return {count:c.length,tp,fp,fn,precision:+(tp/(c.length||1)).toFixed(4),recall:+(tp/(truth.size||1)).toFixed(4)}};
 let groups=new Map();for(const [l,r] of d.truth){if(!groups.has(l))groups.set(l,new Set());groups.get(l).add(r)}
 const report={id,sourceRows:[p.a.records.length,p.b.records.length],truth:truth.size,truthOneToManyLeft:[...groups.values()].filter(x=>x.size>1).length,candidate:metrics(p.run.candidates),batchEligible:metrics(p.batchPreview().map(id=>p.get(id))),risk:p.stats().risk,runtimeMs:ms};
 if(id==='acm'){let c=p.run.candidates.find(c=>key(c)===d.falsePair.join('|')),before=p.stats().output;let blockedWithoutReason=false;try{p.decide(c.id,'merged')}catch{blockedWithoutReason=true}p.decide(c.id,'merged','演示：忽略年份差异造成误合并');let after=p.stats().output;p.undo(c.id);report.rollback={candidate:c.id,risk:c.level,score:c.score,before,after,restored:p.stats().output,blockedWithoutReason}}
 results.push(report)
}
writeFileSync(new URL('../evaluation.json',import.meta.url),JSON.stringify({method:'公开基准的有意构造子样本，候选标签不进入算法；一对多标准关系与产品一对一约束不同，不能声称全部能自动合并。',datasets:results},null,2)+'\n');console.log(JSON.stringify(results,null,2));
