from unittest import TestCase
from unittest.mock import patch
import app

class AuditReceipts(TestCase):
    def test_locations(self):
        raw=(app.ROOT/'demo.csv').read_text(encoding='utf8')
        a=app.audit(raw,True)
        self.assertEqual(a['重复位置'],[[3,5]])
        self.assertEqual(a['重复记录数'],1)
    def test_zero(self):
        a=app.audit('order,user,channel,amount,status\n1,X,A,0,paid\n1,X,A,0,paid',True)
        self.assertEqual(a['重复记录数'],1)
        self.assertEqual(a['重复分'],0)
    def test_limit(self):
        a=app.audit('order,user,channel,amount,status\n'+'1,X,A,2,paid\n'*12,True)
        self.assertEqual(a['重复记录数'],11)
        self.assertEqual(len(a['重复位置']),8)
    def test_summary(self):
        raw=(app.ROOT/'demo.csv').read_text(encoding='utf8')
        for q in ['核账','预算']:
            d=dict(question=q,graph=app.load_graph(),facts=app.audit(raw,True),online=False,notes={},tokens={})
            with patch.object(app,'save'):app.work(1,d)
            self.assertEqual('预算' in d['notes']['金毛'],q=='预算')
            self.assertIn('780.00',d['notes']['金毛'])

