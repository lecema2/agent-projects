"""Deterministic offline release checks. No live model or user DB required."""
import csv,io,json,random,sys
from pathlib import Path
from collections import defaultdict
from time import perf_counter
from statistics import median
import app,evaluate,memory_eval

def oracle(seed):
    rng=random.Random(seed)
    entries=[]
    for i in range(rng.randint(1,70)):
        entries.append((i,rng.randrange(10),rng.choice(['直播','搜索','内容,推荐']),rng.randint(0,100000),rng.choice(['paid','paid','refund'])))
    extras=rng.choices(entries,k=rng.randint(0,len(entries)*2))
    records=entries+extras
    rng.shuffle(records)
    raw=io.StringIO()
    writer=csv.writer(raw)
    writer.writerow(['order','user','channel','amount','status'])
    for oid,uid,channel,value,status in records:
        writer.writerow([oid,uid,channel,f'{value//100}.{value%100:02}',status])
    for net in (False,True):
        active=[r for r in entries if not net or r[-1]=='paid']
        channels=defaultdict(int)
        for r in active:channels[r[2]]+=r[3]
        expected={'销售分':sum(r[3] for r in active),'去重人数':len({r[1] for r in active}),
                  '渠道分':dict(channels),'重复记录数':len(extras),'重复分':sum(r[3] for r in extras),
                  '剔除退款分':sum(r[3] for r in entries if net and r[-1]=='refund')}
        got=app.audit(raw.getvalue(),net)
        if any(got[k]!=v for k,v in expected.items()):
            raise AssertionError((seed,net,expected,got))

def main():
    start=perf_counter()
    for seed in range(250):oracle(seed)
    timings=[]
    results=[]
    for q,expected in evaluate.cases:
        baseline=evaluate.replay(q,True)
        t=perf_counter()
        adaptive=evaluate.replay(q,False)
        timings.append(round((perf_counter()-t)*1000,2))
        results.append(dict(question=q,match=set(adaptive['notes'])==set(expected.split()),
                 baseline=len(baseline['notes']),nodes=len(adaptive['notes']),
                 consistent=baseline['facts']==adaptive['facts']))
    rows=memory_eval.compare()
    positives=[x for x in rows if x['target'] is not None]
    negatives=[x for x in rows if x['target'] is None]
    def hits(key):return sum(x['target'] in x[key][:5] for x in positives)
    clean=sum(not x['retrieval'] for x in negatives)
    report=dict(python=sys.version.split()[0],mode='offline',random_checks=500,seeds=[0,249],
       scenarios=results,baseline_nodes=sum(x['baseline'] for x in results),
       adaptive_nodes=sum(x['nodes'] for x in results),positive_cases=len(positives),
       recall_hits=hits('retrieval'),baseline_hits=hits('baseline'),unrelated_correct=clean,
       unrelated_cases=len(negatives),median_local_ms=round(median(timings),2),
       replay_ms=timings,elapsed_s=round(perf_counter()-start,2))
    report['passed']=len(results)==12 and all(x['match'] and x['consistent'] for x in results) and hits('retrieval')==len(positives)==12 and clean==len(negatives)==2
    Path('quality-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print({k:v for k,v in report.items() if k not in ['scenarios','replay_ms']})
    if not report['passed']:raise SystemExit(1)

if __name__=='__main__':main()

