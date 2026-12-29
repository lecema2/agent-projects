import tempfile,threading,json,time
from unittest import TestCase
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import app,runtime
from routing import Router
from test_engine import reply

class RuntimeTests(TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app,'DB',app.Path(folder)/'jobs.db'))
        self.enterContext(patch.object(app,'KEY','mock'))
        self.enterContext(patch.object(app,'router',Router()))
        self.enterContext(patch.dict(app.os.environ,CAFE_MODEL='main',CAFE_BACKUP_MODEL='',CAFE_REVIEW_MODEL=''))
        app.init()
        self.p=dict(csv=(app.ROOT/'demo.csv').read_text(encoding='utf8'),question='@边牧 渠道',online=True,net=True)
    def wait(self,j,state):
        for _ in range(400):
            row=app.sql('select state,data from jobs where id=?',j)[0]
            if row[0]==state:return json.loads(row[1])
            time.sleep(.02)
        self.fail((state,row))
    def test_quota(self):
        def fake(messages,tools,model):
            return reply('channels') if len(messages)==2 else reply()
        with patch.object(app,'provider',fake):
            j=app.action(dict(self.p,budget=1))
            self.wait(j,'预算耗尽')
            self.assertEqual(len(runtime.recent(app.sql)[0][3]['calls']),1)
            app.action(dict(id=j,op='increase'))
            d=self.wait(j,'待复核')
            self.assertEqual(d['budget'],6)
            self.assertEqual(sum(x['tokens'] for x in runtime.recent(app.sql)[0][3]['calls']),36)
    def test_reject_invalid_limit(self):
        for n in (0,101,True,3.1):
            with self.assertRaises(ValueError):app.action(dict(self.p,budget=n))
    def test_atomic(self):
        j=app.sql("INSERT INTO jobs(state,data) VALUES('运行中',?) RETURNING id",json.dumps(dict(budget=3)))[0][0]
        def call(_):
            with runtime.scope(app.sql,j,'test'):
                try:runtime.guarded(lambda *a:reply(),[],None,'fake')
                except runtime.BudgetExceeded:return 0
                return 1
        with ThreadPoolExecutor(10) as pool:self.assertEqual(sum(pool.map(call,range(25))),3)
    def control(self,op):
        entered=threading.Event()
        release=threading.Event()
        calls=[]
        def fake(role,ctx):
            calls.append(role)
            entered.set()
            release.wait(4)
            return 'done',5
        with patch.object(app,'chat',fake):
            j=app.action(dict(self.p,question='@边牧 @金毛'))
            self.assertTrue(entered.wait(4))
            app.action(dict(id=j,op=op))
            release.set()
            self.wait(j,'已暂停' if op=='pause' else '已取消')
            self.assertEqual(calls,['边牧'])
            if op=='pause':
                app.action(dict(id=j,op='resume'))
                self.wait(j,'待复核')
                self.assertEqual(calls,['边牧','金毛'])
            else:
                with self.assertRaises(ValueError):app.action(dict(id=j,op='resume'))
    def test_pause(self):self.control('pause')
    def test_cancel(self):self.control('cancel')
    def test_restart(self):
        for s in ['运行中','暂停中','取消中']:
            app.sql("INSERT INTO jobs(state,data) VALUES(?,?)",s,'{}')
        app.sql("INSERT INTO attempts(job,outcome) VALUES(1,'请求中')")
        app.init()
        self.assertEqual(app.sql('select state from jobs order by id'),[('中断',),('已暂停',),('已取消',)])
        self.assertEqual(app.sql('select outcome from attempts'),[('结果未知',)])
    def test_fallback_record(self):
        def fake(messages,tools,model):
            if model=='main':raise TimeoutError()
            return reply('channels') if len(messages)==2 else reply()
        with patch.object(app,'provider',fake),patch.dict(app.os.environ,CAFE_BACKUP_MODEL='alt'):
            j=app.action(self.p)
            self.wait(j,'待复核')
            calls=runtime.recent(app.sql)[0][3]['calls']
            self.assertEqual([c['model'] for c in calls],['main','alt','main','alt'])
            self.assertIsNone(calls[0]['tokens'])
            self.assertNotIn('messages',str(calls))

