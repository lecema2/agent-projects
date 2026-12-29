import json,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
import app
from test_engine import reply

class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        last=body['messages'][-1]
        if last['role']=='tool' and json.loads(last['content'])['销售分']==78000:
            result=reply()
        else:
            result=reply('reconcile')
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())

class Provider(unittest.TestCase):
    def test_http_tools(self):
        facts=app.audit((app.ROOT/'demo.csv').read_text(encoding='utf8'),True)
        with ThreadingHTTPServer(('127.0.0.1',0),Fake) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                url='http://127.0.0.1:'+str(server.server_port)
                with patch.dict(app.os.environ,{'CAFE_URL':url,'NO_PROXY':'127.0.0.1'}),patch.object(app,'KEY','fake'):
                    answer,tokens=app.chat('比格',['test',facts,{}])
                    self.assertIn('reconcile',answer)
                    self.assertEqual(tokens,24)
            finally:server.shutdown()

