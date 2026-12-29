import statistics,time,json
from engine import execute
from app import load_graph

def simulate(n,p):
    time.sleep(.05)
    return n,0

def bench(k):
    samples=[]
    for _ in range(20):
        graph=load_graph()
        start=time.perf_counter()
        execute(graph,dict(notes={},tokens={}),simulate,lambda:None,limit=k)
        samples.append(round(1000*(time.perf_counter()-start),2))
    return dict(median_ms=statistics.median(samples),samples_ms=samples)
if __name__=='__main__':
    print(json.dumps(dict(mock_delay_ms=50,serial=bench(1),parallel=bench(2)),indent=2))

