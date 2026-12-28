"""Fixed-origin classroom HTTPS entry. No local files, cookies, credentials or redirect forwarding."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import ssl,json,os,http.client,socket
HOME=Path(os.environ['LOCALAPPDATA'])/'ExamLab'/'Campus051'
ORIGIN='zhiheng-campus-050.zhiheng-study-7d24.workers.dev'
OPS=set('assistant code login admin-login password-login set-password logout state study practice lesson record video publish generate audit import analysis paper switch draft submit inbox read-inbox end-others profile wall post reply assign toggle'.split())
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def answer(self,status,d):
        b=json.dumps(d,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        self.answer(200,{'server':'campus-pc','version':'0.5.1'}) if self.path=='/health' else self.answer(404,{})
    def do_POST(self):
        op=self.path[1:]
        if op not in OPS or self.headers.get_content_type()!='application/json':return self.answer(400,{})
        size=self.headers.get('Content-Length','')
        if not size.isdecimal() or not 0<int(size)<=500000:return self.answer(400,{})
        upstream=http.client.HTTPSConnection(ORIGIN,timeout=65 if op in ('lesson','practice','generate','video','assistant') else (35 if op=='code' else 21))
        try:
            upstream.request('POST','/'+op,self.rfile.read(int(size)),{'Content-Type':'application/json','Authorization':self.headers.get('Authorization',''),'User-Agent':'Zhiheng/0.5.1 PC'})
            resp=upstream.getresponse()
            status=resp.status
            data=json.load(resp)
            if not isinstance(data,dict) or 300<=status<400:raise ValueError()
        except Exception:
            status,data=502,{'code':'PC_UPSTREAM','error':'已连接组长电脑，但电脑未取得云端响应。请稍后再试。'}
        finally:upstream.close()
        self.answer(status,data)
class Server(ThreadingHTTPServer):
    def get_request(self):
        conn,addr=super().get_request()
        conn.settimeout(15)
        return ctx.wrap_socket(conn,server_side=True,do_handshake_on_connect=False),addr
    def handle_error(self,*a):pass
if __name__=='__main__':
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(HOME/'public.pem',HOME/'server.key')
    Server(('172.29.221.179',18751),Handler).serve_forever()
