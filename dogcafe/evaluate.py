"""Replay real offline workers without touching the user's DB."""
import app,json
from unittest.mock import patch
cases=[('哪个渠道第一？','边牧'),('渠道排名','边牧'),('最高贡献','边牧'),
       ('重复多计多少钱','比格'),('订单核账','比格'),('退款扣减','比格'),
       ('两种口径','柯基'),('切换前后','柯基'),('退款前后排名','边牧 比格 柯基 金毛'),
       ('全面复核','边牧 比格 柯基 金毛'),('能加预算吗','边牧 比格 柯基 金毛'),('检查一下','边牧 比格 金毛')]
def replay(q,fixed):
    raw=(app.ROOT/'demo.csv').read_text(encoding='utf8')
    a,b=[app.audit(raw,net) for net in (True,False)]
    d=dict(graph=app.load_graph() if fixed else None,question=q,online=False,
           facts=a,comparison=app.comparison(a,b),notes={},tokens={})
    with patch.object(app,'save') as save:
        app.work(1,d)
        assert save.call_args.args[-1]=='待复核'
    return d
if __name__=='__main__':
    rows=[]
    for q,expected in cases:
        x,y=replay(q,True),replay(q,False)
        rows.append(dict(question=q,baseline=len(x['notes']),adaptive=len(y['notes']),
            roles=list(y['graph']),expected=expected,match=set(expected.split())==set(y['notes']),
            facts_equal=x['facts']==y['facts']))
    print(json.dumps(rows,ensure_ascii=False,indent=2))
