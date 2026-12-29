"""Run only in a dedicated Compose project. No calls to paid services."""
import json,subprocess,os,sys,time,urllib.request,uuid
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import calculator,app

BASE='http://127.0.0.1:8721'
ROOT=Path(__file__).resolve().parent
PROJECT='dogcafe-test-'+uuid.uuid4().hex[:10]

def run(*args,timeout=360):
    subprocess.run(args,cwd=ROOT,check=True,timeout=timeout)

def compose(*args):
    run('docker','compose','-p',PROJECT,'--profile','tools',*args)

def request(path,payload=None):
    req=urllib.request.Request(BASE+path, None if payload is None else json.dumps(payload).encode(),
        headers={'Origin':BASE,'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=6) as resp:
        return json.load(resp)

def restart_web():
    compose("restart","web")
    compose("up","-d","--wait","--wait-timeout","60","web")

def check(restart=restart_web):
    assert request('/health')['ready']
    raw=(ROOT/'demo.csv').read_text(encoding='utf8')
    job=request('/jobs',dict(question='@边牧 @比格 @金毛 核对重复订单',csv=raw,
                mode='auto',online=False,net=True,formula='sales/buyers/100'))
    for _ in range(80):
        item=next(row for row in request('/jobs')['jobs'] if row[0]==job)
        if item[2]!='运行中':break
        time.sleep(.25)
    assert item[2]=='待复核',item[2]
    d=item[3]
    assert d['facts']['销售分']==78000 and d['formula']['value']=='260'
    assert len(d['notes'])==3 and len(d['mcp'])==2
    request('/jobs',dict(id=job,op='approve'))
    restart()
    assert request('/health')['ready']
    assert any(r[0]==job and r[2]=='已确认' for r in request('/jobs')['jobs'])
    assert request('/studio',dict(files=[dict(name='a.md',text='TODO 验收')],question='验收',
           team=[dict(name='质检',task='验收',tool='todo')]))['evidence']['质检'][0]['ref']=='F1:L1'

def main():
    if not __debug__:raise SystemExit('Run without -O')
    compose('config','--quiet')
    run('docker','version','--format','{{.Server.Version}}',timeout=15)
    compose('build','web','formula')
    with patch.dict(os.environ,CAFE_FORMULA_DOCKER='1'):
        facts=app.audit((ROOT/'demo.csv').read_text(encoding='utf8'),True)
        assert calculator.isolated('sales / buyers / 100',facts)=='260'
        try:calculator.isolated('sales ** 3',facts)
        except ValueError:pass
        else:raise AssertionError('unexpected operator accepted')
    try:
        compose('up','-d','--wait','--wait-timeout','60','web')
        check()
    finally:
        compose('down','--volumes')
    print('PASS: container health, restricted formula, MCP, order, restart persistence, document')

if __name__=='__main__':main()

