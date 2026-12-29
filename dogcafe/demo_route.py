"""Offline interview exercise using the real router, MCP and calculator."""
from unittest.mock import patch
import os,json,tempfile
from pathlib import Path
import app

def simulated(messages,tools,model):
    if __name__=='__main__':
        import time
        time.sleep(1.2)
    if model=='demo-main':raise TimeoutError()
    def request(name,args):
        return dict(tool_calls=[dict(id=name,type='function',function=dict(name=name,arguments=json.dumps(args)))],role='assistant',content=None)
    if messages[-1]['role']!='tool':
        msg=request('channels',{})
    elif messages[-1]['tool_call_id']=='channels':
        observation=json.loads(messages[-1]['content'])
        if observation['去重人数']:
            msg=request('calculate',{'expression':'sales / buyers / 100'})
        else:msg=dict(content='没有计入买家，无法计算。')
    else:
        value=json.loads(messages[-1]['content'])['result']
        msg=dict(content=f'模拟回复 · 每位计入买家平均销售额 {value} 元。该指标按人数计算。')
    return dict(choices=[dict(message=msg)])

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,CAFE_MODEL='demo-main',CAFE_BACKUP_MODEL='demo-backup',CAFE_REVIEW_MODEL=''),app.ThreadingHTTPServer(('127.0.0.1',app.PORT),app.Handler) as server:
        app.KEY='simulation'
        app.provider=simulated
        app.DB=Path(folder)/'demo.sqlite'
        app.init()
        print('Offline simulation: enable model collaboration, use local routing.')
        app.webbrowser.open('http://127.0.0.1:8721')
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        app.pool.shutdown(wait=True)
