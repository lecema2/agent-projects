import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {reviewCandidate} from './ai.mjs';
const key=process.env.DEEPSEEK_API_KEY,model=process.env.DEEPSEEK_MODEL||'deepseek-chat',port=Number(process.env.PORT||8787);
if(!Number.isInteger(port)||port<1024||port>65535)throw Error('Invalid port');
let last=0,busy=false;
const json=(res,status,body)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(body))};
const server=createServer(async(req,res)=>{try{
 // Local server only. Reject cross-origin/foreign Host to reduce local proxy abuse.
 if(!['localhost:'+port,'127.0.0.1:'+port].includes(req.headers.host)){return json(res,403,{error:'Invalid Host'})}
 if(req.headers.origin&&!['http://localhost:'+port,'http://127.0.0.1:'+port].includes(req.headers.origin))return json(res,403,{error:'Invalid Origin'});
 if(req.method==='GET'&&(req.url==='/'||req.url==='/index.html')){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','X-Content-Type-Options':'nosniff','Cache-Control':'no-store'});return res.end(await readFile(new URL('./index.html',import.meta.url)))}
 if(req.method==='GET'&&req.url==='/api/status')return json(res,200,{available:Boolean(key)});
 if(req.method==='POST'&&req.url==='/api/review'){
  if(!key)return json(res,503,{error:'未配置模型 Token'});
  if(!req.headers.origin||!String(req.headers['content-type']).startsWith('application/json'))return json(res,403,{error:'仅接受本地网页同源 JSON 请求'});
  if(busy||Date.now()-last<1500)return json(res,429,{error:'请稍后再请求'});
  let buf='',tooBig=false;for await(const c of req){buf+=c;if(buf.length>60_000){tooBig=true;break}}if(tooBig)return json(res,413,{error:'候选数据过大'});
  let input;try{input=JSON.parse(buf)}catch{return json(res,400,{error:'JSON 无效'})}
  busy=true;last=Date.now();try{return json(res,200,await reviewCandidate(input,{key,model}))}finally{busy=false}
 }
 return json(res,404,{error:'Not found'});
 }catch(e){json(res,502,{error:e.message.slice(0,250)})}
});server.listen(port,'127.0.0.1',()=>console.log('MergeGuard Web: http://127.0.0.1:'+port+(key?' (DeepSeek enabled)':' (offline only)')));
