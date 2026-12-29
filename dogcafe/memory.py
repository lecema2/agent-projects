"""Local sparse retrieval with deterministic, bounded context."""
from collections import Counter
from math import log,sqrt
import json,re

ALIASES={'退货':'退款','退钱':'退款','重复计入':'重复','买家':'用户','人数':'用户数',
         '投放费用':'预算','排行':'排名','销售金额':'销售额','直播间':'直播'}

def normalize(q):
    for a,b in ALIASES.items():q=q.replace(a,b)
    return re.sub(r'继续|上次|刚才|之前|再看|一下|[\W_]','',q.lower())

def terms(q):
    s=normalize(q)
    return Counter(s[i:i+2] for i in range(len(s)-1))

def size(obj):
    return len(json.dumps(obj,ensure_ascii=False))

def retrieve(rows,question,budget=800):
    docs=[terms(r['问题']) for r in rows]
    df=Counter(k for doc in docs for k in doc)
    def vector(counts):
        v={k:(1+log(n))*(1+log((1+len(rows))/(1+df[k]))) for k,n in counts.items()}
        norm=sqrt(sum(x*x for x in v.values())) or 1
        return {k:x/norm for k,x in v.items()}
    query=vector(terms(question))
    ranked=[]
    for index,(r,doc) in enumerate(zip(rows,docs)):
        sim=sum(query.get(k,0)*v for k,v in vector(doc).items())
        if query and sim<0.08:continue
        score=.96*sim+.04/(1+index) if query else 0
        ranked.append((score,r))
    ranked.sort(key=lambda x:(x[0],x[1]['id']),reverse=True)
    result={'短期':[],'长期':[]}
    seen=set()
    first=None
    for score,r in ranked:
        kind=r['来源']
        key=normalize(r['问题']) or r['问题'],r['口径'],r['销售分']
        if key in seen or len(result[kind])>=(3 if kind=='短期' else 5):continue
        text=r['问题']
        if len(text)>120:
            starts=list(range(0,len(text)-119,40))+[len(text)-120]
            start=max(starts,key=lambda i:sum(query.get(k,0) for k in terms(text[i:i+120])))
            text=text[start:start+120]
        item=dict(id=r['id'],问题=text,口径=r['口径'],销售分=r['销售分'],得分=round(score,3))
        result[kind].append(item)
        if size(result)>budget:
            result[kind].pop()
            continue
        seen.add(key)
        if first is None:first=item
    return result,dict(候选=len(rows),入选=len(seen),字符=size(result),预算=budget,
                       策略='TF-IDF + 近期加权' if query else '最近任务',首选=first)
