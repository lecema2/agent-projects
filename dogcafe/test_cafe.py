import unittest, tempfile, json, time, threading, urllib.request
from unittest.mock import patch
import app

raw = (app.ROOT/'demo.csv').read_text(encoding='utf8')
payload = dict(csv=raw,net=True,online=False,question='test')

class Tests(unittest.TestCase):
    def test_net(self):
        a=app.audit(raw,True)
        self.assertEqual((a['销售分'],a['去重人数'],a['渠道分']),(78000,3,{'直播':36000,'搜索':42000}))
    def test_original(self):
        self.assertEqual(app.audit(raw,False)['渠道分'],{'直播':86000,'搜索':42000})
    def test_conflict(self):
        with self.assertRaises(ValueError): app.audit(raw.replace('240','241',1),True)
    def test_money(self):
        for val in ['NaN','-1','3.141','Infinity','']:
            with self.assertRaises(ValueError): app.audit(raw.replace('300',val),True)
    def test_empty(self):
        with self.assertRaises(ValueError): app.audit('',False)
    def test_refund(self):
        self.assertEqual(app.audit(raw.replace('paid','refund'),True)['销售分'],0)
    def test_precision(self):
        self.assertEqual(app.audit(raw.replace('300','0.01'),True)['销售分'],48001)
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(app,'DB',app.Path(folder.name)/'db'))
        app.init()
    def wait(self,state):
        for i in range(200):
            if app.sql('select state from jobs')==[(state,)]: return
            time.sleep(.02)
        self.fail(state)
    def test_retry(self):
        calls=[]
        barrier=threading.Barrier(2,timeout=2)
        def fake(role,ctx):
            calls.append(role)
            if len(calls)<=2: barrier.wait()
            if role=='比格' and calls.count(role)==1: raise ValueError
            return 'ok',9
        with patch.object(app,'KEY','fake'),patch.object(app,'chat',fake):
            j=app.action(dict(payload,online=True))
            self.wait('失败')
            app.action(dict(id=j,op='retry'))
            self.wait('待复核')
            self.assertEqual(calls.count('边牧'),1)
            self.assertEqual(calls[-1],'金毛')
            self.assertEqual(app.action(dict(id=j,op='approve')),[(j,)])
            self.assertFalse(app.action(dict(id=j,op='approve')))
    def test_http(self):
        with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as srv,patch.object(app,'PORT',srv.server_port):
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                url=f'http://127.0.0.1:{srv.server_port}'
                call=urllib.request.build_opener(urllib.request.ProxyHandler({})).open
                for path in ['/','/demo.csv','/cache.js']:
                    with call(url+path) as r: self.assertTrue(r.read())
                with call(urllib.request.Request(url+'/jobs',json.dumps(payload).encode(),{'Origin':url})) as r: self.assertEqual(json.load(r),1)
                self.wait('待复核')
                with call(url+'/jobs') as r: self.assertEqual(json.load(r)['jobs'][0][3]['facts']['销售分'],78000)
            finally: srv.shutdown()

