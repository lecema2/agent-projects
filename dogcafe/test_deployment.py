import json,threading,urllib.request,tempfile,os,unittest
from pathlib import Path
from unittest.mock import patch
import app,calculator

class Deployment(unittest.TestCase):
    def test_container_policy(self):
        cmd=calculator.docker_command()
        for arg in ['--pull=never','--network=none','--read-only','--user=10001:10001','--cap-drop=ALL','--memory=96m','--pids-limit=16']:
            self.assertIn(arg,cmd)
        self.assertFalse(any('docker.sock' in x or '--privileged' in x for x in cmd))
    def test_container_must_not_fall_back(self):
        a=app.audit((app.ROOT/'demo.csv').read_text(encoding='utf8'),True)
        with patch.dict(os.environ,CAFE_FORMULA_DOCKER='1'),patch.object(calculator.subprocess,'run') as run:
            run.return_value.returncode=125
            with self.assertRaises(RuntimeError):calculator.isolated('sales',a)
            self.assertEqual(run.call_count,1)
            self.assertEqual(run.call_args.args[0][0],'docker')
    def test_health(self):
        with tempfile.TemporaryDirectory() as root,patch.object(app,'DB',Path(root)/'app.db'),app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as srv,patch.object(app,'PORT',srv.server_port):
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            op=urllib.request.build_opener(urllib.request.ProxyHandler({})).open
            url=f'http://127.0.0.1:{srv.server_port}/health'
            try:
                with self.assertRaises(urllib.error.HTTPError) as err:op(url)
                self.assertEqual(err.exception.code,503)
                err.exception.close()
                app.init()
                with op(url) as response:self.assertEqual(json.load(response),dict(ready=True,version='10'))
            finally:srv.shutdown()

