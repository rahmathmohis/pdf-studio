"""Local web server for the Designer: JSON calls plus the static page. Binds to 127.0.0.1 only."""
from __future__ import annotations

import json
import mimetypes
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from pdfreport.designer.session import Session

STATIC = Path(__file__).parent / "static"
TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}   # Windows registry types can be wrong for modules
HEADER = "X-Designer"           # a custom header makes other web pages unable to post here without a CORS preflight


def make_handler(session: Session):
    routes = {
        "/api/open": lambda a: session.open(a["sub_area"], a.get("code"), bool(a.get("fresh"))),
        "/api/row": lambda a: session.row(a["id"]),
        "/api/op": lambda a: session.op(a["op"], a.get("args", {}), a.get("revision"), a.get("etag")),
        "/api/save": lambda a: session.save(),
        "/api/publish": lambda a: session.publish(),
        "/api/rollback": lambda a: session.roll_back(),
        "/api/discard": lambda a: session.discard(),
        "/api/preview": lambda a: session.preview(a["report"], a["tin"], a.get("dpi", 110), a.get("params")),
        "/api/compare": lambda a: session.compare(a.get("against", "live")),
        "/api/columns": lambda a: session.columns(a["id"]),
        "/api/check": lambda a: session.check_queries(),
        "/api/overview": lambda a: session.overview(),
        "/api/home": lambda a: session.home(),
        "/api/template": lambda a: session.template(a["name"]),
        "/api/section/create": lambda a: session.section_create(a["name"], a.get("title", "New page")),
        "/api/template/save": lambda a: session.template_save(a["name"], a["fields"]),
        "/api/template/create": lambda a: session.template_create(a["name"], a.get("fields", {}), a.get("copy_of")),
        "/api/template/archive": lambda a: session.template_archive(a["name"]),
        "/api/template/restore": lambda a: session.template_restore(a["name"]),
        "/api/template/rollback": lambda a: session.template_roll_back(a["name"]),
        "/api/providers": lambda a: {"providers": session.providers(bool(a.get("fresh")))},
        "/api/tables": lambda a: session.tables(),
        "/api/table": lambda a: session.table(a["name"], a.get("limit", 25)),
        "/api/account/tables": lambda a: session.account_tables(bool(a.get("refresh"))),
        "/api/account/table": lambda a: session.account_table(a["fqn"], a.get("limit", 25)),
        "/api/refresh": lambda a: session.refresh_data(),
        "/api/assets": lambda a: session.assets_list(),
        "/api/assets/upload": lambda a: session.asset_upload(a["kind"], a["name"], a["data"]),
        "/api/assets/remove": lambda a: session.asset_remove(a["kind"], a["name"]),
        "/api/render": lambda a: session.render_start(a["template"], list(a["tins"]), a.get("params")),
        "/api/job": lambda a: session.job(a["id"]),
        "/api/validate": lambda a: session.validate_start(a["template"], a["tin"], bool(a.get("draft")), a.get("params")),
        "/api/validate/job": lambda a: session.validate_job(a["id"]),
        "/api/validate/recent": lambda a: session.validate_recent(),
        "/api/params/options": lambda a: session.param_options(a["template"], a["name"], a.get("values", {}), a.get("tin")),
        "/api/query/run": lambda a: session.query_run(a.get("sql", ""), a.get("tin"), a.get("values"), a.get("limit", 25)),
        "/api/params/test": lambda a: session.param_test(a["params"], a["name"], a.get("values", {}), a.get("tin")),
        "/api/queries": lambda a: session.queries_list(),
        "/api/queries/save": lambda a: session.query_save(a),
        "/api/queries/delete": lambda a: session.query_delete(a["name"]),
        "/api/queries/check": lambda a: session.query_check(a),
        "/api/template/queries": lambda a: session.template_queries(a["name"], a.get("values")),
        "/api/queries/apply": lambda a: session.apply_query(a["sub_area"], a["row"], a["sql"]),
        "/api/jobs": lambda a: {"jobs": session.jobs.recent()},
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

        def _file(self, file: Path, kind: str, disposition: str | None = None) -> None:
            if not file.is_file():
                return self._json(404, {"error": "no such file"})
            body = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "private, max-age=300")
            if disposition:
                self.send_header("Content-Disposition", f'{disposition}; filename="{file.name}"')
            self.end_headers()
            self.wfile.write(body)

        def _dynamic(self, url) -> bool:
            """GET routes that serve generated files; True when handled."""
            path, query = url.path, parse_qs(url.query)
            parts = [unquote(p) for p in path.strip("/").split("/")]
            try:
                if parts[0] == "thumb" and len(parts) == 2:
                    with session.lock:
                        state, data = session.thumb(parts[1], (query.get("etag") or [""])[0])
                    if state == "ready":
                        self._send(200, data, "image/png")
                    else:
                        self._json(202 if state == "pending" else 404, {"state": state})
                    return True
                if parts[0] == "job" and len(parts) == 3:
                    job = session.jobs.get(parts[1])
                    name = Path(parts[2]).name
                    folder = session.jobs.folder(job.id)
                    if name.endswith(".pdf"):
                        self._file(folder / name, "application/pdf", "attachment" if "download" in query else "inline")
                    else:
                        self._file(folder / name, "image/png")
                    return True
                if parts[0] == "validation" and len(parts) == 3:
                    run = session.validations.get(parts[1])
                    self._file(session.validations.folder(run.id) / Path(parts[2]).name, "application/pdf", "attachment" if "download" in query else "inline")
                    return True
                if parts[0] == "asset" and len(parts) == 3 and parts[1] in ("Images", "Fonts"):
                    root = session.assets()
                    self._file(root / parts[1] / Path(parts[2]).name, mimetypes.guess_type(parts[2])[0] or "application/octet-stream")
                    return True
            except session.ERRORS as exc:
                self._json(422, {"error": str(exc)})
                return True
            return False

        def do_GET(self):
            url = urlparse(self.path)
            path = url.path
            if self._dynamic(url):
                return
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
                    try:
                        result = routes[path](args)
                    except session.ERRORS:
                        raise
                    except Exception as exc:
                        if not session.is_stale(exc):
                            raise
                        session.reset_connections()          # a session that sat idle for hours: log in again, once
                        result = routes[path](args)
                self._json(200, result)
            except session.DraftConflict as exc:
                self._json(409, {"error": str(exc)})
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
