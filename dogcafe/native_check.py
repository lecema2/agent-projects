"""Exercise a real local service process twice using a temporary database."""
import tempfile,time,subprocess,sys,os,socket,urllib.error
from pathlib import Path
from contextlib import contextmanager
import container_check as probe

@contextmanager
def running(port,db):
    env=dict(os.environ,CAFE_DB=str(db),CAFE_CONTAINER='0',CAFE_FORMULA_DOCKER='0',DEEPSEEK_API_KEY='')
    source="import app; app.PORT="+str(port)+"; server=app.ThreadingHTTPServer(('127.0.0.1',app.PORT),app.Handler);app.init();server.serve_forever()"
    p=subprocess.Popen([sys.executable,'-c',source],cwd=Path(__file__).resolve().parent,env=env)
    try:
        for _ in range(60):
            if p.poll() is not None:raise RuntimeError('local service exited')
            try:
                if probe.request('/health')['ready']:break
            except OSError:time.sleep(.1)
        else:raise TimeoutError('service startup')
        yield
    finally:
        if p.poll() is None:p.terminate()
        p.wait(timeout=10)

def main():
    from contextlib import ExitStack
    if not __debug__:raise SystemExit('Run without -O')
    with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
        db=Path(tmp)/'jobs.db'
        def start():
            with socket.socket() as listener:
                listener.bind(('127.0.0.1',0))
                port=listener.getsockname()[1]
            probe.BASE='http://127.0.0.1:'+str(port)
            stack.enter_context(running(port,db))
        start()
        probe.check(restart=lambda:(stack.close(),start()))
    print('PASS: local process, health, restricted formula, MCP, approval, restart persistence, document')

if __name__=='__main__':main()

