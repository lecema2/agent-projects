// MergeGuard 2.0: deterministic, explainable record linkage. No model/network dependency.
export function parseCSV(input) {
 if(typeof input!=='string'||!input.trim()||input.length>8_000_000)throw Error('请提供不超过 8 MB 的 UTF-8 CSV');
 let s=input.replace(/^\uFEFF/,''),rows=[],row=[],v='',q=false,closed=false;
 for(let i=0;i<s.length;i++){let c=s[i];if(q){if(c==='"'&&s[i+1]==='"'){v+='"';i++}else if(c==='"'){q=false;closed=true}else v+=c;continue}
 if(c==='\r'&&s[i+1]==='\n')continue;
 if(c===','||c==='\r'||c==='\n'){row.push(v);v='';closed=false;if(c!==','){rows.push(row);row=[]}continue}
 if(closed)throw Error('CSV 引号后包含非法字符');if(c==='"'){if(v)throw Error('CSV 引号位置非法');q=true}else v+=c}
 if(q)throw Error('CSV 引号未闭合');if(row.length||v||closed){row.push(v);rows.push(row)}
 rows=rows.filter(r=>r.some(x=>x.trim()));if(rows.length<2)throw Error('至少需要表头和一条数据');
 let headers=rows.shift().map(x=>x.trim());if(headers.some(x=>!x)||new Set(headers).size!==headers.length)throw Error('空表头或重名字段');
 if(headers.length>50||rows.length>1500)throw Error('单表最多 1500 行、50 列，请拆分');
 const records=rows.map((r,i)=>{if(r.length!==headers.length)throw Error('第 '+(i+2)+' 条记录列数不匹配');return Object.fromEntries(headers.map((h,j)=>[h,r[j]]))});
 return {headers,records};
}
const clamp=x=>Math.max(0,Math.min(1,x));
export const normalize=s=>String(s??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&(?:[a-z]+|#\d+);/g,' ').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const exact=s=>String(s??'').normalize('NFKC').trim().toLowerCase().replace(/\s+/g,' ');
const doi=s=>exact(s).replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/,'');
const has=v=>String(v??'').trim()!==''&&!/^(?:null|n\/a|nan|undefined)$/i.test(String(v).trim());
function words(s){return new Set(normalize(s).split(' ').filter(Boolean))}
function grams(s){let x=normalize(s).replace(/ /g,'');let r=new Set();for(let i=0;i<x.length-1;i++)r.add(x.slice(i,i+2));return r}
function jac(a,b){if(!a.size||!b.size)return 0;let n=0;for(const x of a)if(b.has(x))n++;return n/(a.size+b.size-n)}
function surname(s){return new Set(String(s??'').split(/[,;|]/).map(v=>normalize(v).split(' ').at(-1)).filter(Boolean))}
function number(v){let s=String(v).trim().replace(/,/g,'');return /^[-+]?\d+(?:\.\d+)?$/.test(s)?Number(s):NaN}
const operators=['fuzzy','exact','authors','numeric','identifier'];
function signature(v,op){if(!has(v))return null;if(op==='fuzzy'){const n=normalize(v);return n?{n,w:words(v),g:grams(v)}:null}if(op==='authors')return surname(v);if(op==='numeric'){let n=number(v);return Number.isFinite(n)?n:null}if(op==='identifier')return doi(v);return exact(v)}
function similarity(a,b,r){if(a===null||b===null)return null;switch(r.op){case'fuzzy':return a.n===b.n?1:Math.max(jac(a.w,b.w),jac(a.g,b.g));case'authors':return jac(a,b);case'numeric':return Math.abs(a-b)<=r.tolerance?1:0;default:return a===b?1:0}}
const copy=x=>JSON.parse(JSON.stringify(x));
const find=(table,opts)=>table.headers.find(h=>opts.includes(h.toLowerCase()))??'';
export function suggestPolicy(a,b){
 const rules=[];
 function add(aliases,label,op,weight,severity,min,tolerance=0){let l=find(a,aliases),r=find(b,aliases);if(l&&r)rules.push({left:l,right:r,label,op,weight,severity,min,tolerance})}
 add(['title','name','标题','名称'],'标题 / 名称','fuzzy',70,'warn',.65);
 if(!rules.length){const common=a.headers.find(h=>b.headers.includes(h)&&!/^id$/i.test(h));if(common)rules.push({left:common,right:common,label:common,op:'fuzzy',weight:70,severity:'warn',min:.65,tolerance:0});else rules.push({left:a.headers[0],right:b.headers[0],label:'主字段',op:'fuzzy',weight:70,severity:'warn',min:.65,tolerance:0})}
 add(['authors','author','作者'],'作者','authors',20,'warn',.2);
 add(['year','年份','出版年'],'年份','numeric',10,'warn',1,0);
 add(['doi','digital_object_identifier'],'DOI','identifier',35,'block',1);
 return {rules,primary:0,candidateMin:.48,safeMin:.93,minCoverage:.85,margin:.08,allowRiskOverride:true};
}
export function validatePolicy(a,b,p){
 if(!p||!Array.isArray(p.rules)||!p.rules.length||p.rules.length>12)throw Error('设置 1–12 条匹配规则');
 if(!Number.isInteger(p.primary)||p.primary<0||p.primary>=p.rules.length)throw Error('必须选择主匹配条件');
 for(const key of ['candidateMin','safeMin','minCoverage','margin'])if(typeof p[key]!=='number'||!Number.isFinite(p[key])||p[key]<0||p[key]>1)throw Error('阈值必须在 0–100% 之间');
 if(p.candidateMin<.2||p.safeMin<.65||p.safeMin<p.candidateMin||p.minCoverage<.3||p.margin>.5)throw Error('候选阈值至少20%，低风险阈值至少65%，覆盖率至少30%，竞争差距至多50%');
 let l=new Set(),r=new Set();
 for(const x of p.rules){if(!a.headers.includes(x.left)||!b.headers.includes(x.right)||l.has(x.left)||r.has(x.right))throw Error('规则字段不存在或被重复映射');l.add(x.left);r.add(x.right);if(!operators.includes(x.op)||!['ignore','warn','block'].includes(x.severity)||typeof x.weight!=='number'||!(x.weight>0&&x.weight<=100)||typeof x.min!=='number'||!(x.min>=0&&x.min<=1)||typeof x.tolerance!=='number'||!(x.tolerance>=0&&x.tolerance<=1e9))throw Error('规则值无效')}
 if(typeof p.allowRiskOverride!=='boolean')throw Error('请设置高风险例外权限');
 return copy(p)
}
export function profile(table){return {rows:table.records.length,columns:table.headers.length,fields:table.headers.map(h=>{const cells=table.records.map(r=>r[h]).filter(has),counts=new Map();for(const v of cells){let k=exact(v);counts.set(k,(counts.get(k)??0)+1)}return {name:h,missing:table.records.length-cells.length,distinct:counts.size,repeated:cells.length-counts.size,example:cells[0]??''}})}}
export function scan(a,b,policy){
 const p=validatePolicy(a,b,policy),rules=p.rules,tot=rules.reduce((s,r)=>s+r.weight,0);
 const ls=a.records.map(row=>rules.map(r=>signature(row[r.left],r.op))),rs=b.records.map(row=>rules.map(r=>signature(row[r.right],r.op)));
 const found=[];let compared=0;const op=rules[p.primary].op,idx=new Map();
 const keys=s=>s===null?[]:op==='fuzzy'?[...s.w].map(v=>'w:'+v).concat([...s.g].map(v=>'g:'+v),['e:'+s.n]):op==='authors'?[...s]:[s];
 if(op!=='numeric')rs.forEach((row,j)=>{for(const k of keys(row[p.primary])){if(!idx.has(k))idx.set(k,[]);idx.get(k).push(j)}});
 for(let i=0;i<ls.length;i++){if(ls[i][p.primary]===null)continue;const possible=op==='numeric'?rs.keys():new Set(keys(ls[i][p.primary]).flatMap(k=>idx.get(k)??[]));for(const j of possible){const main=similarity(ls[i][p.primary],rs[j][p.primary],rules[p.primary]);if(main===null||main+1e-10<p.candidateMin)continue;compared++;
 let numerator=0,available=0,blocking=false,warning=false;
 const evidence=rules.map((r,k)=>{const v=similarity(ls[i][k],rs[j][k],r),left=a.records[i][r.left],right=b.records[j][r.right];let state='missing';if(v!==null){available+=r.weight;numerator+=v*r.weight;state=v>=r.min?'match':'mismatch';if(state==='mismatch'){if(r.severity==='block')blocking=true;if(r.severity==='warn')warning=true}}else if(r.severity==='block'){warning=true}return {rule:k,left,right,sim:v,state,severity:r.severity,label:r.label||r.left+' / '+r.right,op:r.op}});
 const score=available?numerator/available:0,coverage=available/tot;found.push({id:'A'+(i+1)+'-B'+(j+1),i,j,score,coverage,primary:main,evidence,blocking,warning});
 if(found.length>18000)throw Error('候选过多（超过 18,000 对）；请提高主字段阈值或改用更唯一的主字段');
 }}
 found.sort((x,y)=>y.score-x.score||y.coverage-x.coverage||x.i-y.i||x.j-y.j);
 const ai=new Map(),bi=new Map();for(const c of found){if(!ai.has(c.i))ai.set(c.i,[]);if(!bi.has(c.j))bi.set(c.j,[]);ai.get(c.i).push(c);bi.get(c.j).push(c)}
 for(const c of found){const alts=[...new Map([...ai.get(c.i),...bi.get(c.j)].filter(x=>x.id!==c.id).map(x=>[x.id,x])).values()].sort((x,y)=>y.score-x.score);c.alternatives=alts.slice(0,5).map(x=>({id:x.id,score:x.score}));c.competitors=alts.length;c.gap=alts.length?c.score-alts[0].score:1;c.riskReasons=[];
 if(c.blocking)c.riskReasons.push('存在禁止合并的关键字段冲突');
 if(c.warning)c.riskReasons.push('冲突或关键字段缺失，需人工核实');
 if(c.coverage<p.minCoverage)c.riskReasons.push('证据覆盖率低于策略要求');
 if(c.gap<p.margin)c.riskReasons.push('竞争候选过近，存在一对多歧义'+(c.gap<0?'（另有更高分候选）':''));
 const singleEvidence=c.evidence.filter(e=>e.sim!==null).length<2&&!(rules[p.primary].op==='identifier'&&c.primary===1);
 if(singleEvidence)c.riskReasons.push('仅有单一匹配证据，不能作为低风险批量候选');
 const weak=c.coverage<p.minCoverage||c.gap<p.margin||singleEvidence;
 c.level=c.blocking?'blocked':c.warning||weak?'high':c.score>=p.safeMin?'low':'review';
 if(!c.riskReasons.length)c.riskReasons.push(c.level==='low'?'规则相似度达到低风险阈值；仍需确认':'相似度尚未达到低风险阈值');
 }
 return {policy:p,candidates:found,compared,totalPairs:a.records.length*b.records.length};
}
export function toCSV(rows){
 if(!rows.length)return '';const hs=Object.keys(rows[0]);const quote=v=>{let s=String(v??'');if(/^[\s\u0000-\u001f]*[=+\-@]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};return [hs,...rows.map(r=>hs.map(h=>r[h]))].map(r=>r.map(quote).join(',')).join('\r\n');
}
export class Project {
 constructor(left,right,policy,meta={}){this.leftText=left;this.rightText=right;this.a=parseCSV(left);this.b=parseCSV(right);this.meta={leftName:String(meta.leftName??'来源 A'),rightName:String(meta.rightName??'来源 B'),dataset:String(meta.dataset??'custom')};this.basePolicy=validatePolicy(this.a,this.b,policy??suggestPolicy(this.a,this.b));this.policy=copy(this.basePolicy);this.run=scan(this.a,this.b,this.policy);this.active=new Map();this.events=[];this.revision=1;this.next=0}
 get(id){const c=this.run.candidates.find(x=>x.id===id);if(!c)throw Error('候选不存在');return c}
 status(id){return this.active.get(id)?.status??'pending'}
 blocker(c){return this.run.candidates.find(x=>x.id!==c.id&&this.status(x.id)==='merged'&&(c.i===x.i||c.j===x.j))}
 append(type,props){const e={eventId:++this.next,revision:this.revision,type,at:new Date().toISOString(),...copy(props)};this.events.push(e);return e}
 check(id,status,reason='',choices={}){
 const c=this.get(id);if(this.status(id)!=='pending')throw Error('请先撤回该候选的原操作');if(!['merged','rejected'].includes(status))throw Error('未知决定');
 if(status==='merged'){if(c.level==='blocked')throw Error('关键字段硬阻断：必须修改规则并重新检测，而不是强制合并');if(this.blocker(c))throw Error('一对一约束：同一源记录已参与其他合并');
 if(c.level==='high'&&(!this.policy.allowRiskOverride||String(reason).trim().length<8))throw Error('高风险操作需要开启例外并填写至少 8 字符的复核理由')}
 if(Object.keys(choices).some(k=>!Number.isInteger(Number(k))||Number(k)<0||Number(k)>=this.policy.rules.length||!['A','B'].includes(choices[k])))throw Error('字段选择无效');
 return c
 }
 decide(id,status,reason='',choices={},prefer='A'){
 const c=this.check(id,status,reason,choices);if(!['A','B'].includes(prefer))throw Error('无效首选来源');const act={status,reason:String(reason).slice(0,1000),choices:copy(choices),prefer,risk:c.level};const event=this.append('decision',{id,...act});this.active.set(id,{...act,eventId:event.eventId});return event
 }
 batchPreview(){let usedA=new Set(),usedB=new Set(),ids=[];for(const c of this.run.candidates){if(this.status(c.id)!=='pending'||c.level!=='low'||this.blocker(c)||usedA.has(c.i)||usedB.has(c.j))continue;usedA.add(c.i);usedB.add(c.j);ids.push(c.id)}return ids}
 batch(ids){const allowed=new Set(this.batchPreview());if(!Array.isArray(ids)||!ids.length||new Set(ids).size!==ids.length||ids.some(id=>!allowed.has(id)))throw Error('批量合并只允许当前低风险、不冲突的候选');for(const id of ids)this.check(id,'merged','',{});let e=this.append('batch',{ids:[...ids],status:'merged',reason:'用户确认低风险批量审核'});for(const id of ids)this.active.set(id,{status:'merged',eventId:e.eventId,reason:e.reason,choices:{},prefer:'A',risk:'low'});return e}
 undo(id,reason='人工撤回'){const act=this.active.get(id);if(!act)throw Error('没有可撤回的当前决定');this.active.delete(id);return this.append('undo',{id,undoes:act.eventId,reason:String(reason).slice(0,1000)})}
 undoBatch(eventId){const e=this.events.find(x=>x.eventId===eventId&&x.type==='batch');if(!e)throw Error('批次不存在');const ids=e.ids.filter(id=>this.active.get(id)?.eventId===eventId);if(!ids.length)throw Error('批次已撤回或重新审核');ids.forEach(id=>this.active.delete(id));return this.append('undo_batch',{ids,undoes:eventId,reason:'整体撤回本批次仍生效的决定'})}
 reconfigure(p){const next=scan(this.a,this.b,p);const old={policy:this.policy,active:[...this.active.entries()]};this.revision++;this.active.clear();this.policy=next.policy;this.run=next;return this.append('policy_change',{previous:old,policy:this.policy})}
 stats(){let merged=0,rejected=0,risk={low:0,review:0,high:0,blocked:0};for(const c of this.run.candidates){let st=this.status(c.id);if(st==='merged')merged++;else if(st==='rejected')rejected++;else risk[c.level]++}return {input:this.a.records.length+this.b.records.length,candidates:this.run.candidates.length,merged,rejected,pending:this.run.candidates.length-merged-rejected,output:this.a.records.length+this.b.records.length-merged,risk}}
 output(mode='canonical'){
 const rows=[],usedA=new Set(),usedB=new Set(),rules=this.policy.rules,ar=new Set(rules.map(r=>r.left)),br=new Set(rules.map(r=>r.right));let seq=0;
 const add=(i,j,act)=>{let a=i===null?null:this.a.records[i],b=j===null?null:this.b.records[j];const row={record_id:'R'+(++seq),source_A_row:i===null?'':i+1,source_B_row:j===null?'':j+1,decision:act?'merged':'original',decision_event:act?.eventId??''};
 if(mode==='raw'){Object.assign(row,Object.fromEntries(this.a.headers.map(h=>['A.'+h,a?.[h]??''])),Object.fromEntries(this.b.headers.map(h=>['B.'+h,b?.[h]??''])));rows.push(row);return}
 const conflicts=[];rules.forEach((r,k)=>{let l=a?.[r.left]??'',rt=b?.[r.right]??'',pref=act?.choices?.[k]??act?.prefer??'A';row['统一.'+r.left]=pref==='B'?(has(rt)?rt:l):(has(l)?l:rt);if(has(l)&&has(rt)&&exact(l)!==exact(rt))conflicts.push(r.left)});
 row.conflict_fields=conflicts.join('; ');for(const h of this.a.headers)if(!ar.has(h))row['A.'+h]=a?.[h]??'';for(const h of this.b.headers)if(!br.has(h))row['B.'+h]=b?.[h]??'';rows.push(row)
 };
 for(const c of this.run.candidates)if(this.status(c.id)==='merged'){usedA.add(c.i);usedB.add(c.j);add(c.i,c.j,this.active.get(c.id))}
 this.a.records.forEach((r,i)=>{if(!usedA.has(i))add(i,null,null)});this.b.records.forEach((r,j)=>{if(!usedB.has(j))add(null,j,null)});return rows
 }
 snapshot(){return {format:'mergeguard-project-v2',left:this.leftText,right:this.rightText,meta:copy(this.meta),basePolicy:copy(this.basePolicy),events:copy(this.events)}}
 audit(){return {format:'mergeguard-audit-v2',meta:copy(this.meta),basePolicy:copy(this.basePolicy),currentPolicy:copy(this.policy),revision:this.revision,stats:this.stats(),events:copy(this.events),active:[...this.active.entries()],limitations:'一对一跨表合并；未审核候选保持独立。审计不是防篡改签名。'}}
 static restore(s){if(s?.format!=='mergeguard-project-v2'||!Array.isArray(s.events)||s.events.length>20000)throw Error('无效或过大的项目文件');const d=new Project(s.left,s.right,s.basePolicy,s.meta);for(const e of s.events){if(e.eventId!==d.next+1)throw Error('事件序列不完整');let n;if(e.type==='decision')n=d.decide(e.id,e.status,e.reason,e.choices,e.prefer);else if(e.type==='batch')n=d.batch(e.ids);else if(e.type==='undo'){if(d.active.get(e.id)?.eventId!==e.undoes)throw Error('撤回目标已变更');n=d.undo(e.id,e.reason)}else if(e.type==='undo_batch')n=d.undoBatch(e.undoes);else if(e.type==='policy_change')n=d.reconfigure(e.policy);else throw Error('未知事件');if(n.revision!==e.revision)throw Error('事件版本不一致');n.at=typeof e.at==='string'?e.at:n.at;}return d}
}
