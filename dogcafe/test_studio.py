import unittest,threading,json,urllib.request,urllib.error
from unittest.mock import patch,Mock
import app,studio
from guard import Busy

def member(name='查验',tool='todo'):
    return dict(name=name,tool=tool,task='核对风险')
def data():
    return dict(question='查找风险',files=[dict(name='需求.md',text='上线计划\n风险：延期\n'),dict(name='test.py',text='def run(x=[]):\n    try: pass\n    except: pass')],team=[member(),member('开发','python')])

class Review(unittest.TestCase):
    def test_flow(self):
        d=studio.analyze(data())
        self.assertEqual(d['graph']['主编'],['查验','开发'])
        self.assertEqual(d['events'][-1]['node'],'主编')
        self.assertIn('F1:L2',d['notes']['查验'])
        self.assertIn('可变默认',d['notes']['开发'])
        self.assertIn('F2:L3',d['notes']['开发'])
    def test_never_run(self):
        self.assertEqual(studio.inspect_python('raise RuntimeError()'),[])
    def test_syntax(self):
        self.assertEqual(studio.inspect_python('x=1\ndef f(:')[0][0],2)
    def test_duplicate(self):
        with self.assertRaises(ValueError):studio.analyze(dict(data(),team=[member(),member()]))
    def test_invalid(self):
        for name in ('../file.txt','f.exe','a/b.txt','bad.md\n'):
            with self.assertRaises(ValueError):studio.analyze(dict(data(),files=[dict(name=name,text='x')]))
    def test_empty(self):
        for files in ([],data()['files']*5,[dict(name='x.md',text='a'*150001)]):
            with self.assertRaises(ValueError):studio.analyze(dict(data(),files=files))
    def test_unsupported(self):
        with self.assertRaises(ValueError):studio.analyze(dict(data(),team=[member(tool='shell')]))
    def test_search(self):
        d=studio.analyze(dict(data(),team=[member(tool='search')]))
        self.assertEqual(d['evidence']['查验'][0]['line'],2)
    def test_unmatched(self):
        model=Mock()
        studio.analyze(dict(data(),files=[dict(name='x.txt',text='无内容')]),model)
        model.assert_not_called()
    def test_busy(self):
        with self.assertRaises(Busy):studio.submit(data(),threading.BoundedSemaphore(0),None)
    def test_invalid_citation(self):
        for txt in ('没有证据','结论 [F7:L3]'):
            with self.assertRaises(ValueError):
                studio.analyze(data(),lambda *_:dict(choices=[dict(message=dict(content=txt))]))
    def test_online(self):
        d=studio.analyze(dict(data(),team=[member()]),lambda *_:dict(choices=[dict(message=dict(content='结论 [F1:L2]'))],usage=dict(total_tokens=20)))
        self.assertEqual(sum(d['tokens'].values()),40)
    def test_http(self):
        with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as srv,patch.object(app,'PORT',srv.server_port):
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                base=f'http://127.0.0.1:{srv.server_port}'
                op=urllib.request.build_opener(urllib.request.ProxyHandler({})).open
                with op(base+'/studio.html') as r:self.assertIn('文件协作',r.read().decode())
                with self.assertRaises(urllib.error.HTTPError) as err:op(urllib.request.Request(base+'/studio',json.dumps(data()).encode()))
                self.assertEqual(err.exception.code,403)
                err.exception.close()
                with op(urllib.request.Request(base+'/studio',json.dumps(data()).encode(),{'Origin':base})) as r:
                    self.assertIn('主编',json.load(r)['notes'])
            finally:srv.shutdown()

