import unittest,json
from engine import execute,validate
from agent import run_agent
from app import audit,ROOT
from unittest.mock import Mock

def data():return dict(notes={},tokens={})
class Scheduler(unittest.TestCase):
    def test_cycle(self):
        with self.assertRaises(ValueError):validate({'a':['b'],'b':['a']})
    def test_dependency(self):
        with self.assertRaises(ValueError):validate({'a':['b']})
    def test_missing_checkpoint(self):
        with self.assertRaises(ValueError):execute({'a':[],'b':['a']},dict(notes={'b':1}),None,None)
    def test_timeout(self):
        fn=Mock(side_effect=[TimeoutError(),('ok',1)])
        d=data()
        execute({'a':[]},d,fn,lambda:None)
        self.assertEqual(fn.call_count,2)
        self.assertEqual(d['notes'],{'a':'ok'})
    def test_limit(self):
        fn=Mock(side_effect=TimeoutError())
        with self.assertRaises(TimeoutError):execute({'a':[],'b':['a']},data(),fn,lambda:None)
        self.assertEqual(fn.call_count,2)
    def test_isolation(self):
        def f(n,p):
            if n=='c': self.assertEqual(p,{'a':'a'})
            return n,1
        execute({'a':[],'b':[],'c':['a']},data(),f,lambda:None)

def reply(name=None,args='{}'):
    msg=dict(role='assistant',content='ok')
    if name: msg.update(content=None,tool_calls=[dict(id='1',type='function',function=dict(name=name,arguments=args))])
    return dict(choices=[dict(message=msg)],usage=dict(total_tokens=12))

class Tools(unittest.TestCase):
    def call_agent(self,*responses):
        self.send=Mock(side_effect=responses)
        return run_agent('边牧','分析','test',audit((ROOT/'demo.csv').read_text(encoding='utf8'),True),{},self.send,[])
    def test_roundtrip(self):
        self.assertEqual(self.call_agent(reply('channels'),reply()),('ok',24))
        msg=self.send.call_args.args[0][-1]
        self.assertEqual(json.loads(msg['content'])['销售分'],78000)
        self.assertEqual(msg['tool_call_id'],'1')
    def test_unknown(self):
        with self.assertRaises(ValueError):self.call_agent(reply('unknown'))
    def test_arguments(self):
        with self.assertRaises(ValueError):self.call_agent(reply('channels','{"extra":1}'))
    def test_no_tool(self):
        with self.assertRaises(ValueError):self.call_agent(reply())
    def test_repeat(self):
        with self.assertRaises(ValueError):self.call_agent(reply('channels'),reply('channels'))
    def test_limit(self):
        with self.assertRaises(ValueError):self.call_agent(reply('channels'),reply('reconcile'),reply('channels'))
        self.assertEqual(self.send.call_count,3)

