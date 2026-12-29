"""Temporary, isolated memory walkthrough with synthetic history."""
from tempfile import TemporaryDirectory
from pathlib import Path
import app
from memory_eval import history

if __name__=='__main__':
    with TemporaryDirectory() as folder, app.ThreadingHTTPServer(('127.0.0.1',app.PORT),app.Handler) as server:
        app.DB=Path(folder)/'demo.sqlite'
        app.init()
        raw=(app.ROOT/'demo.csv').read_text(encoding='utf8')
        scope=app.hashlib.sha256(raw.strip().encode()).hexdigest()
        for q in history:
            d=dict(scope=scope,session='seed',facts=app.audit(raw,True),question=q,
                   online=False,notes={'边牧':'模拟历史，仅用于检索演示'},tokens={},graph={'边牧':[]})
            app.sql("insert into jobs(state,data) values('已确认',?)",app.json.dumps(d))
        print('Demo http://127.0.0.1:8721 | Ctrl+C to stop')
        app.webbrowser.open('http://127.0.0.1:8721')
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        app.pool.shutdown(wait=True)
