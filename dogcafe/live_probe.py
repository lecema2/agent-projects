"""Opt-in single-role integration check using only the synthetic sample."""
import app,json,sys,time,tempfile
from pathlib import Path

def main():
    if sys.argv[1:]!=['--confirm-live'] or not app.KEY:
        raise SystemExit('Requires DEEPSEEK_API_KEY and --confirm-live. Paid provider requests may occur.')
    with tempfile.TemporaryDirectory() as folder:
        app.DB=Path(folder)/'probe.sqlite'
        app.init()
        j=app.action(dict(question='@边牧 最高渠道及销售额，调用 channels 并以元回答。',budget=5,
                          csv=(app.ROOT/'demo.csv').read_text(encoding='utf8'),online=True,mode='auto',net=True))
        while True:
            _,_,state,d=app.runtime.recent(app.sql)[0]
            if state!='运行中':break
            time.sleep(.3)
        note=d['notes'].get('边牧','')
        print(json.dumps(dict(state=state,attempts=len(d['calls']),answer=note,
              usage=[c['tokens'] for c in d['calls']]),ensure_ascii=False))
        app.pool.shutdown(wait=True)
        if state!='待复核' or not all(x in note for x in ('channels','搜索','420')):raise SystemExit(1)

if __name__=='__main__':main()

