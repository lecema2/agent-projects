from unittest import TestCase
from unittest.mock import Mock,patch
from planner import plan,comparison
import app

class Planning(TestCase):
    def test_rank(self): self.assertEqual(plan('渠道排名')[0],{'边牧':[]})
    def test_audit(self): self.assertEqual(plan('重复')[0],{'比格':[]})
    def test_fallback(self): self.assertIn('回退',plan('重复',Mock(side_effect=TimeoutError()))[1])
    def test_invalid(self):
        g,src,_=plan('重复',lambda *_:dict(choices=[dict(message=dict(content='["exec"]'))]))
        self.assertEqual(g,{'比格':[]})
        self.assertIn('回退',src)
    def test_model(self):
        g,_,t=plan('看看',lambda *_:dict(choices=[dict(message=dict(content='["compare"]'))],usage=dict(total_tokens=11)))
        self.assertEqual((g,t),({'柯基':[]},11))
    def test_tied(self):
        a=dict(口径='净额',销售分=2,渠道分={'b':1,'a':1})
        b=dict(口径='含退款原额',销售分=3,渠道分={'b':2,'a':1})
        self.assertEqual(comparison(a,b)['净额']['并列第一'],['a','b'])
    def test_snapshot(self):
        d=dict(graph={'边牧':[]},notes={},tokens={},facts=app.audit((app.ROOT/'demo.csv').read_text(encoding='utf8'),True),online=False)
        with patch.object(app,'plan',side_effect=AssertionError),patch.object(app,'save'):
            app.work(1,d)
        self.assertEqual(list(d['notes']),['边牧'])
