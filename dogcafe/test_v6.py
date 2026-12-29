import unittest,os,threading,urllib.request
from unittest.mock import Mock,patch
from urllib.error import HTTPError
import app
from routing import Router
from calculator import isolated
from test_engine import reply
from agent import run_agent

class V6(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,CAFE_MODEL='main',CAFE_BACKUP_MODEL='backup',CAFE_REVIEW_MODEL='review'))
        self.a=app.audit((app.ROOT/'demo.csv').read_text(encoding='utf8'),True)

    def test_timeout_switch(self):
        fn=Mock(side_effect=[TimeoutError(),{'ok':1}])
        self.assertEqual(Router().run(fn,[],[]),{'ok':1})
        self.assertEqual([x.args[-1] for x in fn.call_args_list],['main','backup'])

    def test_auth_blocks(self):
        fn=Mock(side_effect=HTTPError('',401,'',{},None))
        with self.assertRaises(HTTPError):Router().run(fn,[],[])
        fn.side_effect.close()
        self.assertEqual(fn.call_count,1)

    def test_review(self):
        fn=Mock()
        Router().run(fn,[],[],'金毛')
        self.assertEqual(fn.call_args.args[-1],'review')

    def test_expression(self):
        self.assertEqual(isolated('sales / buyers / 100',self.a),'260')

    def test_block(self):
        for x in ['sales / 0','unknown','sales ** 2','abs(sales)','sales.real','1'*101]:
            with self.assertRaises(ValueError):isolated(x,self.a)

    def test_observe(self):
        def model(messages,tools):
            if len(messages)==2:return reply('channels')
            if len(messages)==4:
                self.assertIn('78000',messages[-1]['content'])
                return reply('calculate','{"expression":"sales / buyers / 100"}')
            self.assertIn('260',messages[-1]['content'])
            return reply()
        log=[]
        self.assertEqual(run_agent('边牧','分析','客单价',self.a,{},model,log),('ok',36))
        self.assertEqual(log,['channels','calculate'])

    def test_stream(self):
        with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as srv,patch.object(app,'PORT',srv.server_port):
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with op.open(f'http://127.0.0.1:{srv.server_port}/events',timeout=2) as stream:
                    self.assertEqual(stream.headers.get_content_type(),'text/event-stream')
                    first=stream.readline()
                    self.assertTrue(stream.readline().startswith(b'data:'))
                    stream.readline()
                    app.publish()
                    self.assertNotEqual(first,stream.readline())
            finally:srv.shutdown()

    def test_demo(self):
        from demo_route import simulated
        with patch.dict(os.environ,CAFE_MODEL='demo-main',CAFE_BACKUP_MODEL='demo-backup'),patch.object(app,'provider',simulated),patch.object(app,'router',Router()):
            text,_=app.chat('边牧',['人均',self.a,{}])
            for part in ['260','demo-main 失败','demo-backup 成功','calculate']:
                self.assertIn(part,text)
