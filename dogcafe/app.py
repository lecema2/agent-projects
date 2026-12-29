import runtime,uuid
import studio
from calculator import isolated
from routing import Router
from memory import retrieve
import hashlib,bridge
from guard import Busy,Breaker
from planner import plan,comparison,explain
from agent import run_agent
from engine import validate, execute
import csv, io, json, os, sqlite3, threading, time, urllib.request, webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import closing
from decimal import Decimal, InvalidOperation

ROOT = Path(__file__).resolve().parent
DB = Path(os.getenv('CAFE_DB',str(ROOT / 'cafe.sqlite')))
CONTAINER = os.getenv('CAFE_CONTAINER')=='1'
KEY = os.getenv('DEEPSEEK_API_KEY')
PORT = 8721
pool = ThreadPoolExecutor(3)
roles = {'边牧':'分析渠道贡献，给出一个运营建议', '比格':'质疑指标和样本偏差，列出待核实问题',
         '金毛':'综合前两位意见，区分事实和假设，给出可执行的复核清单'}

def audit(raw, net):
    rows = csv.reader(io.StringIO(raw.strip().lstrip('\ufeff')))
    if next(rows, []) != ['order','user','channel','amount','status']:
        raise ValueError('表头应为 order,user,channel,amount,status')
    seen, buyers, channels = {}, set(), {}
    positions,examples,count = {},[],0
    gross = duplicates = refunded = total = 0
    for i, row in enumerate(rows, 2):
        if len(row)!=5 or not all(x.strip() for x in row):
            raise ValueError(f'第 {i} 行字段缺失或数量不符')
        oid, uid, channel, amount, status = map(str.strip,row)
        try:
            value = Decimal(amount)
            if not value.is_finite() or not 0 <= value <= 10**10 or value.as_tuple().exponent < -2:
                raise ValueError
            cents = int(value * 100)
        except (InvalidOperation, ValueError):
            raise ValueError(f'第 {i} 行金额异常')
        if status not in ('paid','refund'):
            raise ValueError(f'第 {i} 行状态应为 paid 或 refund')
        gross += cents
        record = uid, channel, cents, status
        if oid in seen:
            if seen[oid]!=record:
                raise ValueError(f'第 {i} 行订单号重复且内容冲突，请人工核对')
            duplicates += cents
            count+=1
            if len(examples)<8:examples.append([positions[oid],i])
            continue
        seen[oid] = record
        positions[oid]=i
        if net and status=='refund':
            refunded += cents
            continue
        total += cents
        buyers.add(uid)
        channels[channel] = channels.get(channel,0)+cents
    if not seen or len(channels)>50:
        raise ValueError('请提供订单，最多支持 50 个渠道')
    with closing(sqlite3.connect(':memory:')) as check:
        check.execute('CREATE TABLE orders(oid TEXT, uid TEXT, channel TEXT, cents INTEGER, status TEXT)')
        check.executemany('INSERT INTO orders VALUES(?,?,?,?,?)',
            ((oid, uid, channel, int(Decimal(amount)*100), status)
             for oid,uid,channel,amount,status in
             (map(str.strip,row) for row in list(csv.reader(io.StringIO(raw.strip())))[1:])))
        base = ' FROM (SELECT DISTINCT * FROM orders) WHERE ?=0 OR status=?'
        args = (net,'paid')
        metrics = check.execute('SELECT coalesce(sum(cents),0),count(distinct uid)'+base,args).fetchone()
        by_channel = dict(check.execute('SELECT channel,sum(cents)'+base+' GROUP BY channel',args))
        if (gross != total + duplicates + refunded or metrics != (total,len(buyers))
                or by_channel != channels):
            raise ValueError('SQL 复算不一致，请检查数据')
    return dict(重复记录数=count,重复位置=examples,原始分=gross,重复分=duplicates,剔除退款分=refunded,销售分=total,
                去重人数=len(buyers),渠道分=channels,口径='净额' if net else '含退款原额')

def sql(statement,*args):
    with closing(sqlite3.connect(DB, timeout=10)) as conn, conn:
        return conn.execute(statement,args).fetchall()

def init():
    sql('CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, stamp TEXT DEFAULT CURRENT_TIMESTAMP, state TEXT, data TEXT)')
    sql("CREATE INDEX IF NOT EXISTS idx_memory ON jobs(json_extract(data,'$.scope'),state,id DESC)")
    runtime.init(sql)

router=Router()
changes=threading.Condition()
revision=0

def publish():
    global revision
    with changes:
        revision+=1
        changes.notify_all()

slots=threading.BoundedSemaphore(6)

def send(messages,tools):
    return router.run(provider,messages,tools)

def provider(messages,tools,model):
    body=dict(model=model,max_tokens=450,
              messages=messages)
    if tools: body["tools"]=tools
    req = urllib.request.Request(os.getenv('CAFE_URL','https://api.deepseek.com/chat/completions'),
        json.dumps(body).encode(),{'Authorization':'Bearer '+KEY,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=40) as res:
        obj = json.load(res)
    return obj

def chat(role, context, preferred=None):
    trace=[]
    def route(messages,tools):return router.run(provider,messages,tools,role,trace,preferred)
    answer,tokens=run_agent(role,roles[role],*context,send=route,trace=trace)
    return answer+'\n模型与工具 · '+' → '.join(trace),tokens

def save(j,d,state='运行中'):
    sql('''UPDATE jobs SET state=CASE
            WHEN state='取消中' THEN CASE WHEN ?='运行中' THEN state ELSE '已取消' END
            WHEN state='暂停中' THEN CASE WHEN ?='运行中' THEN state ELSE '已暂停' END
            ELSE ? END,data=? WHERE id=? AND state IN ('运行中','暂停中','取消中')''',
        state,state,state,json.dumps(d),j)

    publish()

class DemoFailure(Exception): pass

def load_graph():
    g=validate(json.loads((ROOT/'workflow.json').read_text(encoding='utf8')))
    if g.keys()!=roles.keys() or set(g['金毛'])!={'边牧','比格'}:
        raise ValueError('工作台要求三角色，金毛依赖另两位')
    return g

def work(j,d):
    try:
        tracked=bool(d.get('trace'))
        def stopping():
            return tracked and sql('SELECT state FROM jobs WHERE id=?',j)!=[('运行中',)]
        if stopping():raise runtime.Stopped
        a = d['facts']
        if not d.get('graph'):
            with runtime.scope(sql,j,'规划'):
                d['graph'],d['source'],d['planner_tokens']=plan(d.get('follow','')+' '+d['question'],send if d.get('mode')=='model' else None)
            save(j,d)
        graph=d['graph']
        with bridge.connect() as (tools,call):
            c=call('channels',a)['渠道分']
            ledger=call('reconcile',a)
            if ledger['原始分']-ledger['重复分']-ledger['剔除退款分']!=ledger['销售分']:
                raise ValueError('MCP reconciliation')
            d['mcp']=[t['function']['name'] for t in tools]
        save(j,d)
        def invoke(role,parents):
            if tracked:
                with runtime.scope(sql,j,role):
                    return perform(role,parents)
            return perform(role,parents)
        def perform(role,parents):
            if role=='柯基':
                return explain(d['comparison']),0
            if d['online']:
                args=[role,[d['question'],a,dict(parents,历史参考=d.get('memory',{}))]]
                if d.get('preferred'):args.append(d['preferred'])
                return chat(*args)
            if role=='比格' and d.get('fault'):
                raise DemoFailure()
            if role=='边牧':
                msg='无有效订单'
                if c:
                    top=max(c.values())
                    leaders='、'.join(k for k,v in c.items() if v==top)
                    msg=f"销售额第一：{leaders}，{top/100:.2f} 元。"
                    if a['销售分']:msg+=f"单个第一名渠道占比 {top/a['销售分']:.1%}。" 
            elif role=='比格':
                msg=f"重复多计 {a['重复分']/100:.2f} 元，扣除退款 {a['剔除退款分']/100:.2f} 元。买家已跨渠道去重。"
                for first,repeat in a.get('重复位置',[])[:3]:
                    msg+=f"第 {repeat} 行与第 {first} 行重复。"
                if a.get('重复记录数',0)>3:msg+='仅展示前三处。'
            else:
                msg=f"{a['口径']} = {a['原始分']/100:.2f} − 重复 {a['重复分']/100:.2f} − 退款扣减 {a['剔除退款分']/100:.2f} = {a['销售分']/100:.2f} 元。"
                question=d.get('question','')
                if any(w in question for w in ('预算','投放','ROI','成本')):
                    msg+='缺少投放成本和利润，无法据此判断预算。'
                if any(w in question for w in ('重复','核对','核账')) and a.get('重复记录数'):
                    msg+=f"已剔除 {a['重复记录数']} 条重复记录，请检查上游是否重复导入。"
                if '柯基' in parents:msg+=parents['柯基']
            return msg,0
        execute(graph,d,invoke,lambda:save(j,d),stop=stopping)
        save(j,d,'待复核')
    except runtime.Stopped:
        save(j,d,'中断')
    except runtime.BudgetExceeded:
        d['error']='已达到本任务的模型请求上限。提高上限后可从检查点继续。'
        save(j,d,'预算耗尽')
    except Exception as err:
        d['error'] = type(err).__name__+' '+str(getattr(err,'code',''))+'，请检查服务地址、模型或密钥'
        if isinstance(err,ValueError): d['error']='模型返回的工具调用或证据不符合要求，已停止该节点。'
        if isinstance(err,Busy): d['error']=str(err)+'，请稍后重试'
        if isinstance(err,DemoFailure): d['error']='已模拟比格失败。点击重试，观察边牧是否重复执行。'
        save(j,d,'失败')

def search_memory(scope,session,question):
    def recent(condition,args,count,kind):
        rows=sql("SELECT id,coalesce(json_extract(data,'$.follow'),json_extract(data,'$.question')),json_extract(data,'$.facts.口径'),json_extract(data,'$.facts.销售分') FROM jobs WHERE json_extract(data,'$.scope')=? AND "+condition+" ORDER BY id DESC LIMIT ?",scope,*args,count)
        return [dict(id=i,问题=q,口径=b,销售分=v,来源=kind) for i,q,b,v in rows]
    history=recent("json_extract(data,'$.session')=? AND state='待复核'",[session],3,'短期')
    history+=recent("state='已确认'",[],200,'长期')
    return retrieve(sorted(history,key=lambda r:-r['id']),question)

def recall(scope,session):
    return search_memory(scope,session,'')[0]

def action(p):
    if p.get('op') in ('pause','cancel'):
        target='暂停中' if p['op']=='pause' else '取消中'
        changed=sql('''UPDATE jobs SET state=CASE
           WHEN state IN ('已暂停','预算耗尽','失败','中断') THEN '已取消' ELSE ? END
           WHERE id=? AND (state='运行中' OR (?='取消中' AND state IN
           ('暂停中','已暂停','预算耗尽','失败','中断'))) RETURNING id''',
           target,int(p['id']),target)
        if not changed:raise ValueError('当前状态无法执行此操作')
        publish()
        return changed
    if p.get('op')=='approve' and 'id' not in p:raise ValueError('缺少任务编号')
    if p.get('op')=='approve':
        result=submit(p)
        publish()
        return result
    if not slots.acquire(False): raise Busy('任务队列已满，稍后再试')
    try: return submit(p)
    except Exception:
        slots.release()
        raise

def models():
    return list(dict.fromkeys(filter(None,[os.getenv('CAFE_MODEL','deepseek-chat'),os.getenv('CAFE_REVIEW_MODEL'),os.getenv('CAFE_BACKUP_MODEL')]))) if KEY else []

def submit(p):
    if 'id' in p:
        j = int(p['id'])
        if p['op']=='approve':
            return sql("UPDATE jobs SET state='已确认' WHERE id=? AND state='待复核' RETURNING id",j)
        if p['op']=='increase':
            row=sql('''UPDATE jobs SET state='运行中',data=json_set(data,'$.budget',min(100,json_extract(data,'$.budget')+5))
            WHERE id=? AND state='预算耗尽' AND json_extract(data,'$.budget')<100 RETURNING data''',j)
        elif p['op'] in ('retry','resume'):
            states=('已暂停','已暂停') if p['op']=='resume' else ('失败','中断')
            row=sql("UPDATE jobs SET state='运行中' WHERE id=? AND state IN (?,?) RETURNING data",j,*states)
        else:raise ValueError('未知操作')
        if not row:
            raise ValueError('任务状态已变化')
        d = json.loads(row[0][0])
        d.pop('error',None)
        d['fault']=False
    else:
        if p['online'] and not KEY:
            raise ValueError('未配置密钥')
        mode=p.get('mode','fixed')
        if mode not in ('fixed','auto','model'): raise ValueError('未知模式')
        if mode=='model' and not p['online']: raise ValueError('模型规划需要开启模型协作')
        if p.get('fault') and not p['online']: mode='fixed'
        facts=audit(p['csv'],p['net'])
        both=comparison(facts,audit(p['csv'],not p['net']))
        d = dict(mode=mode,comparison=both,source='固定流程',graph=load_graph() if mode=='fixed' else None,fault=bool(p.get('fault') and not p['online']),facts=facts,question=p['question'][:500],online=p['online'],notes={},tokens={})
        budget=p.get('budget',24)
        if type(budget)!=int or not 1<=budget<=100:raise ValueError('请求上限必须是 1 到 100 的整数')
        d.update(trace=uuid.uuid4().hex,budget=budget)
        d['thread']=str(p.get('thread',''))[:64]
        preferred=p.get('preferred')
        if preferred:
            if preferred not in models() or not d['online']:raise ValueError('模型不可用')
            d['preferred']=preferred
        mentions=[name for name in ['边牧','比格','柯基','金毛'] if '@'+name in d['question']]
        if mentions and not d['fault']:
            graph={name:[] for name in mentions if name!='金毛'}
            if '金毛' in mentions:
                if not graph:graph={'边牧':[],'比格':[]}
                graph['金毛']=list(graph)
            d.update(graph=validate(graph),source='指定成员')
        expr=p.get('formula','').strip()
        if expr:
            d['formula']={'expr':expr,'value':isolated(expr,facts)}
        if p.get('remember'):
            scope=hashlib.sha256(p['csv'].strip().encode()).hexdigest()
            session=str(p.get('session','local'))[:80]
            memory,d['retrieval']=search_memory(scope,session,d['question'])
            d.update(scope=scope,session=session,memory=memory)
            if mode=='auto' and any(w in d['question'] for w in ('继续','刚才','上次')):
                prior=d['retrieval']['首选']
                if prior:
                    d['follow']=prior['问题']
        j = sql("INSERT INTO jobs(state,data) VALUES('运行中',?) RETURNING id",json.dumps(d))[0][0]
    publish()
    pool.submit(work,j,d).add_done_callback(lambda _:slots.release())
    return j

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,mime='application/json',status=200):
        raw = data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{PORT}':
            return self.send_error(403)
        if self.path=='/health':
            try:
                sql('SELECT id FROM jobs LIMIT 1')
            except sqlite3.Error:
                return self.reply({'ready':False},status=503)
            return self.reply({'ready':True,'version':'10'})
        if self.path=='/events':
            self.send_response(200)
            self.send_header('Content-Type','text/event-stream')
            self.send_header('Cache-Control','no-cache')
            self.end_headers()
            previous=-1
            try:
                while True:
                    with changes:
                        changes.wait_for(lambda:revision!=previous,timeout=12)
                        current=revision
                    line=f'id: {current}\ndata: {current}\n\n' if previous!=current else ': keepalive\n\n'
                    self.wfile.write(line.encode())
                    self.wfile.flush()
                    previous=current
            except OSError:return
        if self.path=='/jobs':
            return self.reply(dict(key=bool(KEY),models=models(),demo=KEY=='simulation',jobs=runtime.recent(sql)))
        if self.path in ('/','/studio.html','/audit.html','/cache.js','/demo.csv'):
            name = self.path[1:] or 'index.html'
            return self.reply((ROOT/name).read_bytes(),{'studio.html':'text/html','audit.html':'text/html','index.html':'text/html','cache.js':'text/javascript','demo.csv':'text/csv'}[name])
        self.send_error(404)

    def do_POST(self):
        if self.path not in ('/jobs','/studio') or self.headers.get('Origin')!=f'http://127.0.0.1:{PORT}' or self.headers.get('Host')!=f'127.0.0.1:{PORT}':
            return self.send_error(403)
        try:
            n = int(self.headers['Content-Length'])
            if not 0<n<=1500000:
                raise ValueError('请求超过 1.5 MB')
            payload=json.loads(self.rfile.read(n))
            if self.path=='/studio':
                try:
                    report=studio.submit(payload,slots,send if KEY and KEY!='simulation' else None)
                except Busy:raise
                except ValueError as error:
                    return self.reply(str(error),status=400)
                except Exception:
                    return self.reply('任务未完成，请检查文件格式与模型服务。可关闭在线模式重试。',status=400)
                return self.reply(report)
            self.reply(action(payload))
        except Busy as err:
            self.reply(str(err),status=429)
        except Exception as err:
            self.reply(str(err),status=400)

if __name__=='__main__':
    try:
        server = ThreadingHTTPServer(('0.0.0.0' if CONTAINER else '127.0.0.1',PORT),Handler)
    except OSError as exc:
        raise SystemExit(f'无法启动本地端口 {PORT}。请先关闭其他演示窗口再试。{exc}')
    init()
    print(f'http://127.0.0.1:{PORT}')
    if not CONTAINER:webbrowser.open(f'http://127.0.0.1:{PORT}')
    server.serve_forever()

