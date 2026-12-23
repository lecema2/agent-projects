import { readFileSync,writeFileSync } from 'node:fs';
const read=p=>readFileSync(new URL('../'+p,import.meta.url),'utf8').replace(/^\uFEFF/,'');
let acm=JSON.parse(read('data/acm.json')),scholar=JSON.parse(read('data/scholar.json'));
Object.assign(acm,{name:'DBLP × ACM',description:'论文数据库与 ACM 书目元数据：同名冲突、会议与期刊版本',leftName:'DBLP_sample.csv',rightName:'ACM_sample.csv'});
const data={acm,scholar};
import { parseCSV } from '../engine.mjs';
for(const d of Object.values(data)){d.countA=parseCSV(d.left).records.length;d.countB=parseCSV(d.right).records.length;delete d.truth;delete d.sampling;}
const html=read('ui.html').replace('/*__ENGINE__*/',()=>read('engine.mjs').replace(/^export /gm,'')).replace('/*__DATA__*/',()=> 'const DATA = '+JSON.stringify(data).replace(/</g,'\\u003c')+';');
writeFileSync(new URL('../index.html',import.meta.url),html);console.log('Built offline web app');
