"""Temporary, token-gated Wi-Fi access to the local demo."""
import http.client, ipaddress, subprocess, secrets, threading, sys, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
import qrcode
from qrcode.image.pure import PyPNGImage

root=Path(__file__).resolve().parent
os.chdir(root)
def current_wifi():
    wifi=subprocess.check_output(['powershell.exe','-NoProfile','-Command',
        "[Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.NetworkInterfaceType -eq 'Wireless80211' -and $_.OperationalStatus -eq 'Up' } | ForEach-Object { $_.GetIPProperties().UnicastAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } | ForEach-Object { $_.Address.ToString() + '/' + $_.PrefixLength } }"]).decode().splitlines()
    for item in wifi:
        ip=ipaddress.ip_interface(item.strip())
        if ip.ip.is_private and not ip.ip.is_link_local:
            return ip
    raise RuntimeError("Connect PC to iPhone hotspot first, then retry.")
addr=current_wifi()
host=str(addr.ip)
port=8766
token=secrets.token_urlsafe(24)
entry='/join/'+token
url=f'http://{host}:{port}'+entry
qr=root/'build'/f'iphone-{host}.png'
qr.parent.mkdir(exist_ok=True)
local='127.0.0.1:8765'

class Mobile(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if ipaddress.ip_address(self.client_address[0]) not in addr.network or self.headers.get('Host')!=f'{host}:{port}':
            return self.send_error(403)
        if self.command=='GET' and secrets.compare_digest(self.path.encode(),entry.encode()):
            self.send_response(303)
            self.send_header('Set-Cookie',f'join={token}; HttpOnly; SameSite=Lax; Max-Age=1800; Path=/')
            self.send_header('Location','/')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            return
        c=SimpleCookie(self.headers.get('Cookie',''))
        if 'join' not in c or not secrets.compare_digest(c['join'].value.encode(),token.encode()):
            return self.send_error(403,'Scan the current QR code on your computer')
        headers={'Host':local}
        if 'sid' in c:headers['Cookie']='sid='+c['sid'].coded_value
        body=None
        if self.command=='POST':
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=500000 or self.headers.get_content_type()!='application/json':
                return self.send_error(400)
            body=self.rfile.read(size)
            headers['Content-Type']='application/json'
        conn=http.client.HTTPConnection(local,timeout=245)
        try:
            conn.request(self.command,self.path,body,headers)
            r=conn.getresponse()
            data=r.read()
            self.send_response(r.status)
            for key in ('Content-Type','Set-Cookie','Cache-Control'):
                if r.getheader(key):self.send_header(key,r.getheader(key))
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            self.send_error(502,'Start the local exam server')
        finally:
            conn.close()
    do_POST=do_GET

if __name__=='__main__':
    conn=http.client.HTTPConnection(local,timeout=3)
    try:
        conn.request("GET","/")
        if '知衡' not in conn.getresponse().read().decode():
            raise RuntimeError("Check the ExamLab server on port 8765.")
    except OSError:
        sys.exit("Start ExamLab on the PC first, then retry.")
    finally:
        conn.close()
    try:
        srv=ThreadingHTTPServer((host,port),Mobile)
    except OSError as err:
        if err.errno in (10048,98) and qr.exists() and '--show' in sys.argv:
            os.startfile(qr)
            sys.exit()
        raise
    qrcode.make(url,image_factory=PyPNGImage,box_size=8).save(str(qr))
    (qr.parent/'iphone.pid').write_text(str(os.getpid()))
    if '--show' in sys.argv:os.startfile(qr)
    if '--test' in sys.argv:
        import urllib.request, http.cookiejar, json
        def check():
            client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            base=f'http://{host}:{port}/'
            try:client.open(base)
            except urllib.error.HTTPError as e:assert e.code==403
            else:raise AssertionError()
            assert '知衡' in client.open(url).read().decode()
            def post(op,data):
                req=urllib.request.Request(base+op,json.dumps(data).encode(),{'Content-Type':'application/json'})
                return json.load(client.open(req))
            assert post('state',{})['login']
            print('Wi-Fi access checks passed',flush=True)
        threading.Thread(target=check,daemon=True).start()
    print(f'Wi-Fi {host} for 30 minutes. Ctrl+C to end.',flush=True)
    timer=threading.Timer(1800,srv.shutdown)
    timer.daemon=True
    timer.start()
    try:srv.serve_forever()
    finally:
        srv.server_close()
        qr.unlink(missing_ok=True)
