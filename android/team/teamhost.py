"""Android campus app. Separate device-only practice store."""
import os
import threading
from pathlib import Path

_http = None

def start(home):
    global _http
    if _http is None:
        path = Path(home)
        os.environ.update(ZH_MODE="school", CLASS_NAMES="个人练习", ZH_SKIP_DOTENV="1", EXAM_DB=str(path/"device50.db"))
        import server
        import campus_host,sqlite3,json,contextlib
        server.Handler=campus_host.CampusHandler
        import web
        server.ROOT = Path(web.__file__).resolve().parent.parent
        if not (server.ROOT/"web"/"index.html").is_file():
            raise RuntimeError("Web assets were not extracted")
        server.init()
        with contextlib.closing(sqlite3.connect(server.DB)) as db,db:
            if not db.execute('SELECT COUNT(*) FROM papers').fetchone()[0]:
                for title,qs in [('移动开发 · 阶段测验',server.QUESTIONS),('布局与交互小测',server.QUESTIONS[3:6]),('Android 开发基础',server.QUESTIONS[:5])]:
                    db.execute("INSERT INTO papers(title,qs,owner,grade,start) VALUES(?,?,?,'个人练习',0)",(title,json.dumps(qs),'@local'))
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
