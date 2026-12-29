"""Compile bounded intent selections to an executable role graph."""
import json
from engine import validate

OPTIONS={'rank':'边牧','audit':'比格','compare':'柯基'}
SIGNALS={'rank':('渠道','排名','贡献','第一','最高'),
         'audit':('重复','去重','扣减','核账','退款','对账'),
         'compare':('对比','切换','两种','前后','变化','口径','反转')}
BROAD=('预算','投放','全面','综合','建议')

def plan(question,send=None):
    selected={k for k,words in SIGNALS.items() if any(w in question for w in words)}
    broad=any(w in question for w in BROAD)
    if broad: selected.update(OPTIONS)
    source='本地关键词'
    tokens=0
    if send:
        try:
            reply=send([dict(role='system',content='仅输出JSON数组，选择所需任务。rank 渠道排名，audit 订单核账，compare 退款口径对比。综合决策选全部。'),
                        dict(role='user',content=question)],None)
            tokens=reply.get('usage',{}).get('total_tokens',0)
            picks=json.loads(reply['choices'][0]['message']['content'])
            if not isinstance(picks,list) or not 1<=len(picks)<=3 or set(picks)-OPTIONS.keys():
                raise ValueError
            selected.update(picks)
            source='模型选择 + 规则校验'
        except (ValueError,KeyError,IndexError,TypeError,AttributeError,OSError):
            source='模型规划失败 · 规则回退'
    if not selected:
        selected={'rank','audit'}
        source+=' · 默认复核'
    graph={role:[] for key,role in OPTIONS.items() if key in selected}
    if len(graph)>1: graph['金毛']=list(graph)
    return validate(graph),source,tokens

def comparison(a,b):
    def summary(x):
        c=x['渠道分']
        return {'销售分':x['销售分'],'并列第一':sorted(k for k,v in c.items() if v==max(c.values()))}
    both={x['口径']:summary(x) for x in (a,b)}
    net,gross=both['净额'],both['含退款原额']
    return dict(both,差额分=gross['销售分']-net['销售分'],首位变化=net['并列第一']!=gross['并列第一'])

def explain(both):
    def show(key):
        row=both[key]
        return f"{key} {row['销售分']/100:.2f} 元，第一名 {'、'.join(row['并列第一']) or '无'}"
    return show('含退款原额')+' → '+show('净额')+f"。差额 {both['差额分']/100:.2f} 元。"
