from unittest import TestCase
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from pathlib import Path
import app
from routing import Router

class Workspace(TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(app,'DB',Path(tmp)/'test.db'))
        self.enterContext(patch.object(app,'pool'))
        app.init()

    def create(self,question,**extra):
        j=app.submit(dict(question=question,thread='topic',csv=(app.ROOT/'demo.csv').read_text(encoding='utf8'),mode='auto',net=True,online=False,**extra))
        data=app.json.loads(app.sql('select data from jobs where id=?',j)[0][0])
        app.work(j,data)
        return data

    def test_mentions(self):
        d=self.create('@边牧 @比格 @金毛 预算')
        self.assertEqual(d['thread'],'topic')
        self.assertEqual(d['graph'],{'边牧':[],'比格':[],'金毛':['边牧','比格']})
        self.assertEqual(len(d['notes']),3)

    def test_direct(self):
        self.assertEqual(list(self.create('@柯基 对比退款')['notes']),['柯基'])

    def test_no_arbitrary_model(self):
        with self.assertRaises(ValueError):self.create('排名',preferred='unknown')

    def test_override(self):
        fn=Mock()
        Router().run(fn,[],[],'金毛',override='selected')
        self.assertEqual(fn.call_args.args[-1],'selected')

    def test_groups(self):
        self.assertEqual(self.create('@金毛 汇总')['graph']['金毛'],['边牧','比格'])
