"""Bounded DAG executor. Only the coordinator mutates checkpoints."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from time import perf_counter, time
from urllib.error import HTTPError

def validate(graph):
    if not isinstance(graph,dict) or not 1<=len(graph)<=32:
        raise ValueError('节点数量应为 1 到 32')
    for name,deps in graph.items():
        if not isinstance(deps,list) or len(set(deps))!=len(deps) or set(deps)-graph.keys():
            raise ValueError('依赖缺失或重复: '+name)
    seen=set()
    while len(seen)<len(graph):
        ready={n for n,deps in graph.items() if set(deps)<=seen}-seen
        if not ready:
            raise ValueError('循环依赖')
        seen.update(ready)
    return graph

def execute(graph, data, invoke, persist, limit=3, retries=1, stop=lambda:False):
    validate(graph)
    if limit<1: raise ValueError('parallelism')
    done=data['notes']
    if done.keys()-graph.keys() or any(set(graph[n])-done.keys() for n in done):
        raise ValueError('检查点不匹配')
    log=data.setdefault('events',[])
    attempts=dict.fromkeys(graph,0)
    running={}
    failed={}
    def event(n,status,ms=0):
        log.append(dict(node=n,status=status,ms=ms,at=round(time()*1000)))
        persist()
    with ThreadPoolExecutor(limit) as workers:
        while True:
            busy={n for n,_ in running.values()}
            for n,deps in graph.items():
                if len(running)>=limit or stop(): break
                if n in done or n in busy or n in failed or set(deps)-done.keys(): continue
                attempts[n]+=1
                event(n,'执行中')
                running[workers.submit(invoke,n,{k:done[k] for k in deps})]=(n,perf_counter())
            if not running: break
            for f in wait(running,return_when=FIRST_COMPLETED).done:
                n,start=running.pop(f)
                ms=round((perf_counter()-start)*1000)
                try:
                    answer,tokens=f.result()
                except Exception as exc:
                    transient=isinstance(exc,TimeoutError) or (isinstance(exc,HTTPError) and exc.code in (429,502,503,504))
                    if transient and attempts[n]<=retries:
                        event(n,'自动重试',ms)
                    else:
                        failed[n]=exc
                        event(n,'失败',ms)
                else:
                    done[n]=answer
                    data['tokens'][n]=tokens
                    event(n,'完成',ms)
    import runtime
    if stop():raise runtime.Stopped
    for exc in failed.values():
        if isinstance(exc,runtime.BudgetExceeded):raise exc
    if failed: raise next(iter(failed.values()))
    if len(done)!=len(graph): raise RuntimeError('blocked')

