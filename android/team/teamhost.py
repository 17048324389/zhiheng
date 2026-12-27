"""Android team build. Optional chat only, no campus config, files or accounts."""
import os
import threading
from pathlib import Path

_http = None

def start(home):
    global _http
    if _http is None:
        path = Path(home)
        os.environ.update(ZH_MODE="demo", ZH_SKIP_DOTENV="1", EXAM_DB=str(path/"practice.db"))
        import server
        import mobile_gateway
        server.gateway = mobile_gateway.MobileGateway(path)
        server.learning.gateway = server.gateway
        import web
        server.ROOT = Path(web.__file__).resolve().parent.parent
        if not (server.ROOT/"web"/"index.html").is_file():
            raise RuntimeError("Web assets were not extracted")
        server.init()
        # Preserve the WebView storage origin across cold starts when possible.
        port_file = path/"team_port"
        try:
            port = int(port_file.read_text())
            assert 1024 <= port <= 65535
            http = server.ThreadingHTTPServer(("127.0.0.1",port),server.Handler)
        except (ValueError,AssertionError,OSError):
            http = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        server.PORT = http.server_port
        port_file.write_text(str(server.PORT))
        threading.Thread(target=http.serve_forever,daemon=True).start()
        _http = http
    return "http://127.0.0.1:"+str(_http.server_port)
