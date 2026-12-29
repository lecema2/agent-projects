from unittest import TestCase
from memory import retrieve,size
from memory_eval import dataset,compare

class MemoryTests(TestCase):
    def test_old(self):
        _,meta=retrieve(dataset(),'上次直播间退钱')
        self.assertEqual(meta['首选']['id'],1)
    def test_unrelated(self):
        self.assertIsNone(retrieve(dataset(),'天气预报')[1]['首选'])
    def test_continue(self):
        self.assertEqual(retrieve(dataset(),'继续')[1]['首选']['id'],12)
    def test_budget(self):
        rows=[dict(r,问题=str(r['id'])+'金额'*220) for r in dataset()]
        hits,meta=retrieve(rows,'金额')
        self.assertGreater(meta['入选'],0)
        self.assertLessEqual(size(hits),800)
        self.assertLess(meta['入选'],5)
    def test_dedup(self):
        rows=dataset()
        rows.insert(0,dict(rows[-1],id=13))
        hits,_=retrieve(rows,'直播退款')
        self.assertEqual([i['id'] for i in hits['长期']],[13])
    def test_tail(self):
        _,meta=retrieve([dict(dataset()[0],问题='无'*350+'直播退款')],'直播退款')
        self.assertIn('直播退款',meta['首选']['问题'])
    def test_regression(self):
        for row in compare():
            if row['target']:self.assertIn(row['target'],row['retrieval'])
