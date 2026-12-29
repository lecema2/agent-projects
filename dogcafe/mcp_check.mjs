// No Python client imports or shared transport implementation.
import {spawn} from 'node:child_process'
import {createInterface} from 'node:readline'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
import {once} from 'node:events'
const child=spawn(process.env.CAFE_PYTHON||'python',['-I',fileURLToPath(new URL('./bridge.py',import.meta.url))],{stdio:['pipe','pipe','inherit']})
const closed=once(child,'close')
const source=createInterface({input:child.stdout,crlfDelay:Infinity})[Symbol.asyncIterator]()
const deadline=setTimeout(()=>child.kill(),10000)
let seq=0
async function call(method,params={},error=null){
 const id='req-'+(++seq)
 child.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n')
 const line=await source.next()
 assert(!line.done,'server closed')
 const packet=JSON.parse(line.value)
 assert.equal(packet.id,id)
 assert.equal(packet.jsonrpc,'2.0')
 if(error!==null){assert.equal(packet.error.code,error);return}
 assert(!packet.error,JSON.stringify(packet.error))
 return packet.result
}
try{
 const init=await call('initialize',{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'independent-js',version:'1'}})
 assert.equal(init.protocolVersion,'2025-03-26')
 child.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n')
 await call('ping')
 const {tools}=await call('tools/list')
 assert.deepEqual(tools.map(t=>t.name).sort(),['channels','reconcile'])
 const facts={原始分:152000,重复分:24000,剔除退款分:50000,销售分:78000,去重人数:3,渠道分:{搜索:42000,直播:36000}}
 for(const tool of tools){
   const response=await call('tools/call',{name:tool.name,arguments:{facts}})
   const data=JSON.parse(response.content[0].text)
   assert.equal(data.销售分,78000)
   assert.equal('渠道分' in data,tool.name==='channels')
   assert.equal('重复分' in data,tool.name==='reconcile')
 }
 await call('tools/call',{name:'unknown',arguments:{facts}},-32602)
 await call('tools/call',{name:'channels',arguments:{facts:{}}},-32602)
 await call('not-a-method',{},-32601)
 await call('ping')
 console.log('PASS: '+seq+' requests, '+tools.length+' tools, independent Node -> Python stdio')
}finally{
 child.stdin.end()
 const [code]=await closed
 clearTimeout(deadline)
 assert.equal(code,0)
}

