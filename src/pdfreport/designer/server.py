"""Local web server for the Designer: JSON calls plus the static page. Binds to 127.0.0.1 only."""
from __future__ import annotations

import json
import mimetypes
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from pdfreport.designer.session import Session

STATIC = Path(__file__).parent / "static"
TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}   # Windows registry types can be wrong for modules
HEADER = "X-Designer"           # a custom header makes other web pages unable to post here without a CORS preflight


def make_handler(session: Session):
    routes = {
        "/api/open": lambda a: session.open(a["sub_area"], a.get("code"), bool(a.get("fresh"))),
        "/api/row": lambda a: session.row(a["id"]),
        "/api/op": lambda a: session.op(a["op"], a.get("args", {}), a.get("revision")),
        "/api/save": lambda a: session.save(),
        "/api/publish": lambda a: session.publish(),
        "/api/rollback": lambda a: session.roll_back(),
        "/api/discard": lambda a: session.discard(),
        "/api/preview": lambda a: session.preview(a["report"], a["tin"], a.get("dpi", 110)),
        "/api/compare": lambda a: session.compare(a.get("against", "live")),
        "/api/columns": lambda a: session.columns(a["id"]),
        "/api/check": lambda a: session.check_queries(),
        "/api/overview": lambda a: session.overview(),
        "/api/assist": lambda a: session.assist(str(a.get("request", ""))),
        "/api/assist/apply": lambda a: session.assist_apply(),
        "/api/assist/reject": lambda a: session.assist_reject(),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):          # keep the console quiet
            pass

        def _send(self, status: int, body: bytes, kind: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data) -> None:
            self._send(status, json.dumps(data).encode(), "application/json")

        def do_GET(self):
            path = urlparse(self.path).path
            if path.startswith("/preview/"):
                png = session.out / "designer" / Path(path).name
                if png.parent == session.out / "designer" and png.suffix == ".png" and png.is_file():
                    return self._send(200, png.read_bytes(), "image/png")
                return self._json(404, {"error": "no such preview page"})
            name = "index.html" if path == "/" else path.lstrip("/")
            file = (STATIC / name).resolve()
            if STATIC.resolve() not in file.parents or not file.is_file():
                return self._json(404, {"error": "not found"})
            kind = TYPES.get(file.suffix) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            self._send(200, file.read_bytes(), kind)

        def do_POST(self):
            path = urlparse(self.path).path
            if self.headers.get(HEADER) != "1" or path not in routes:
                return self._json(403 if path in routes else 404, {"error": "not allowed"})
            try:
                args = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                with session.lock:
                    result = routes[path](args)
                self._json(200, result)
            except session.ERRORS as exc:
                self._json(422, {"error": str(exc)})
            except Exception as exc:                                  # a bug: say so, keep the server up
                traceback.print_exc()
                self._json(500, {"error": f"unexpected error: {type(exc).__name__}: {exc}"})
    return Handler


def serve(session: Session, port: int, on_ready=None) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(session))
    print(f"ok     Designer at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    if on_ready:
        on_ready()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
