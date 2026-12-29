"""Local MCP stdio subset. Each client owns a dedicated server process."""
import json,sys,subprocess,threading
from contextlib import contextmanager
from pathlib import Path

VERSION='2025-03-26'
FIELDS={'reconcile':['原始分','重复分','剔除退款分','销售分'],
        'channels':['渠道分','去重人数','销售分']}
CATALOG=[dict(name=n,description='读取订单汇总（金额为分） '+','.join(keys),
    inputSchema=dict(type='object',properties={'facts':dict(type='object',required=keys)},
                     required=['facts'],additionalProperties=False)) for n,keys in FIELDS.items()]

def serve():
    ready=started=False
    for line in sys.stdin.buffer:
        response=dict(jsonrpc='2.0',id=None)
        try:
            q=json.loads(line)
            method=q['method']
            if 'id' not in q:
                if method=='notifications/initialized' and started: ready=True
                continue
            response['id']=q['id']
            if method=='initialize':
                started=True
                result=dict(protocolVersion=VERSION,capabilities=dict(tools={}),
                            serverInfo=dict(name='dogcafe',version='4.0'))
            elif method=='ping': result={}
            elif not ready: raise ValueError
            elif method=='tools/list': result=dict(tools=CATALOG)
            elif method=='tools/call':
                p=q['params']
                if set(p['arguments'])!={'facts'}: raise ValueError
                data={k:p['arguments']['facts'][k] for k in FIELDS[p['name']]}
                result=dict(content=[dict(type='text',text=json.dumps(data,ensure_ascii=False))],isError=False)
            else: raise NotImplementedError
            response['result']=result
        except NotImplementedError:
            response['error']=dict(code=-32601,message='Unknown method')
        except (KeyError,ValueError,TypeError):
            response['error']=dict(code=-32602,message='Invalid request or arguments')
        print(json.dumps(response),flush=True)

@contextmanager
def connect():
    with subprocess.Popen([sys.executable,'-I',str(Path(__file__).resolve())],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        seq=0
        def rpc(method,params=None,notify=False):
            nonlocal seq
            seq+=1
            packet=dict(jsonrpc='2.0',method=method,params=params or {})
            if not notify: packet['id']=seq
            timer=threading.Timer(5,child.kill)
            timer.start()
            try:
                child.stdin.write((json.dumps(packet)+'\n').encode())
                child.stdin.flush()
                if notify:return
                reply=json.loads(child.stdout.readline(2000000))
                if reply.get('id')!=seq or 'error' in reply: raise ValueError('MCP '+method)
                return reply['result']
            finally: timer.cancel()
        try:
            hello=rpc('initialize',dict(protocolVersion=VERSION,capabilities={},clientInfo=dict(name='cafe',version='4')))
            if hello['protocolVersion']!=VERSION: raise ValueError('MCP version')
            rpc('notifications/initialized',notify=True)
            catalog=rpc('tools/list')['tools']
            tools=[dict(type='function',function=dict(name=t['name'],description=t['description'],
                   parameters=dict(type='object',properties={},additionalProperties=False)))
                   for t in catalog if t['name'] in FIELDS]
            def call(name,facts):
                result=rpc('tools/call',dict(name=name,arguments=dict(facts=facts)))
                return json.loads(result['content'][0]['text'])
            yield tools,call
        finally:
            child.stdin.close()
            try: child.wait(timeout=1)
            except subprocess.TimeoutExpired: child.kill()

if __name__=='__main__':serve()
