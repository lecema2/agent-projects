import unittest,tempfile,json,threading
from unittest.mock import patch
import app,bridge
from guard import Busy,Breaker

class V4(unittest.TestCase):
    def test_mcp(self):
        with bridge.connect() as (tools,call):
            self.assertEqual(len(tools),2)
            a=app.audit((app.ROOT/'demo.csv').read_text(encoding='utf8'),True)
            self.assertEqual(call('channels',a)['销售分'],78000)
            self.assertNotIn('渠道分',call('reconcile',a))
            with self.assertRaises(ValueError):call('unknown',a)
    def test_breaker(self):
        now=[0]
        b=Breaker(lambda:now[0])
        def fail(): raise TimeoutError()
        for _ in range(3):
            with self.assertRaises(TimeoutError):b.run(fail)
        with self.assertRaises(Busy):b.run(lambda:1)
        now[0]=21
        def probe():
            with self.assertRaises(Busy):b.run(lambda:1)
            return 2
        self.assertEqual(b.run(probe),2)
        self.assertEqual(b.run(lambda:1),1)
    def test_overload(self):
        with patch.object(app,'slots',threading.BoundedSemaphore(0)):
            with self.assertRaises(Busy):app.action({})
    def test_memory(self):
        with tempfile.TemporaryDirectory() as t,patch.object(app,'DB',app.Path(t)/'db'):
            app.init()
            for i in range(11):
                d=dict(scope='a',session='s',question=str(i),facts={'口径':'净额','销售分':i})
                app.sql('insert into jobs(state,data) values(?,?)','已确认' if i<7 else '待复核',json.dumps(d))
            m=app.recall('a','s')
            self.assertEqual(len(m['短期']),3)
            self.assertEqual(len(app.recall('a','other')['长期']),5)
            self.assertFalse(app.recall('a','other')['短期'])
            self.assertFalse(app.recall('b','s')['长期'])
