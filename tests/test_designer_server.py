import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from pdfreport.designer import preview, server
from pdfreport.designer.session import DraftConflict
from pdfreport.designer.draft import Draft
from pdfreport.designer.store import Store, check_code
from pdfreport.errors import ConfigError, RowError


class FakeSession:
    ERRORS = (ConfigError, RowError)
    DraftConflict = DraftConflict
    lock = threading.RLock()
    out = None
    reset = 0

    def is_stale(self, exc):
        return "master token" in str(exc).lower()

    def reset_connections(self):
        self.reset += 1

    def open(self, sub_area, code=None, fresh=False):
        if sub_area == "bad":
            raise RowError("no such sub-area")
        if sub_area == "expired" and not self.reset:
            raise RuntimeError("Master token can never be renewed")
        if sub_area == "boom":
            raise ZeroDivisionError("bug")
        return {"opened": sub_area}


@pytest.fixture
def base():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(FakeSession()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def post(url, body, header=True):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"X-Designer": "1"} if header else {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_page_is_served_and_files_outside_static_are_not(base):
    assert b"PDF Studio" in urllib.request.urlopen(base + "/").read()
    assert urllib.request.urlopen(base + "/js/app.js").headers["Content-Type"].startswith("text/javascript")   # modules need a JS type
    for path in ("/..%2f..%2fcli.py", "/../cli.py", "/nothing.js"):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + path)
        assert e.value.code == 404


def test_posts_need_the_designer_header(base):
    assert post(base + "/api/open", {"sub_area": "x"}, header=False)[0] == 403
    assert post(base + "/api/open", {"sub_area": "x"}) == (200, {"opened": "x"})


def test_user_errors_are_422_and_bugs_are_500_with_a_message(base):
    assert post(base + "/api/open", {"sub_area": "bad"}) == (422, {"error": "no such sub-area"})
    status, body = post(base + "/api/open", {"sub_area": "boom"})
    assert status == 500 and "ZeroDivisionError" in body["error"]
    assert post(base + "/api/open", {"sub_area": "expired"}) == (200, {"opened": "expired"})   # reconnects and retries once


def test_a_stale_draft_edit_is_a_409_conflict():
    class Conflicting(FakeSession):
        def op(self, name, args, revision=None, etag=None):
            raise DraftConflict("this page is out of date: the draft changed elsewhere")

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(Conflicting()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_port}"
    try:
        status, body = post(url + "/api/op", {"op": "set_field", "args": {"id": "r1", "column": "FNT_SIZE", "value": 9}, "etag": "stale"})
        assert status == 409 and "out of date" in body["error"]
    finally:
        httpd.shutdown()


class Cursor:
    def __init__(self, log):
        self.log = log

    def execute(self, sql, params=()):
        self.log.append((" ".join(sql.split()), params))

    def fetchone(self):
        return (3,)


class Conn:
    def __init__(self):
        self.log = []

    def cursor(self):
        return Cursor(self.log)

    def autocommit(self, on):
        self.log.append(("autocommit", on))

    def commit(self):
        self.log.append(("commit",))

    def rollback(self):
        self.log.append(("rollback",))


def test_publish_is_one_transaction_that_keeps_the_old_version():
    conn = Conn()
    Store(conn, "DB", 1, 1).publish("SUB", "DR_MAIN")
    kinds = [e[0] if len(e) == 1 or e[0] == "autocommit" else e[0].split(" ")[0] for e in conn.log]
    assert kinds[0] == "autocommit" and conn.log[0][1] is False
    assert kinds.count("commit") == 1 and "rollback" not in kinds
    updates = [e for e in conn.log if e[0].startswith("UPDATE")]
    assert any(e[1][0] == "PST_PREV" for e in updates) and any(e[1][0] == "PST_ACTV" for e in updates)


def test_failed_publish_rolls_back():
    class Failing(Conn):
        def cursor(self):
            c = Cursor(self.log)
            c.execute = lambda sql, params=(): (_ for _ in ()).throw(RuntimeError("db down"))
            return c
    conn = Failing()
    with pytest.raises(RuntimeError):
        Store(conn, "DB", 1, 1).publish("SUB", "DR_MAIN")
    assert ("rollback",) in conn.log and ("commit",) not in conn.log


@pytest.mark.parametrize("code", ["PST_ACTV", "NA", "PST_PREV", "TOO_LONG_NAME", "lower", "1ABC", "A B", ""])
def test_draft_names_that_could_be_seen_by_the_renderer_are_refused(code):
    with pytest.raises(ConfigError):
        check_code(code)


def test_a_draft_hides_the_published_rows_only_for_its_own_sub_area():
    row = {"PDF_SUB_AREA_NM": "A", "PAGE_SUB_AREA_NM": "P", "PAGE_NMBR": 1, "FRM_NUM": 1, "ROW_ORDR": 1, "CMPNT_TYPE": "text",
           "EDL_SOR_CD": "DR_MAIN"}
    draft = Draft.from_rows("A", [row], [])
    other = SimpleNamespace(layout=lambda sub: [{"from": "published", "sub": sub}], chart=lambda *a: None)
    repo = preview.DraftRepository(other, draft)
    assert repo.layout("A")[0]["CMPNT_TYPE"] == "text" and repo.layout("A")[0]["EDL_SOR_CD"] == "PST_ACTV"
    assert repo.layout("B") == [{"from": "published", "sub": "B"}]


def test_reports_using_finds_the_templates_that_list_a_sub_area():
    from pdfreport import templates
    from pdfreport.metadata.repository import MemoryRepository
    from pdfreport.templates import Footer, Part, ReportDef
    d = ReportDef("thresholds", "T", "f.pdf", "SELECT 1", (Part("PDF_ACPTBL_CMNDL_THRSHLDS_ANL", "provider"),), None)
    rows = [{**r, "EDL_SOR_CD": "PST_ACTV"} for r in templates.to_rows(d)]
    repo = MemoryRepository(rows)
    found = preview.reports_using(repo, ["PDF_ACPTBL_CMNDL_THRSHLDS_ANL", "PDF_LOGO_PAGE_INFORMATIONAL_REPORT"])
    assert found == {"PDF_ACPTBL_CMNDL_THRSHLDS_ANL": ["thresholds"], "PDF_LOGO_PAGE_INFORMATIONAL_REPORT": []}


def test_query_tag_is_set_for_the_transaction_and_cleared_after():
    conn = Conn()
    Store(conn, "DB", 1, 1).publish("SUB", "DR_MAIN", tag='{"assistant": []}')
    statements = [e[0] for e in conn.log if e[0].split(" ")[0] in ("ALTER", "SELECT", "DELETE", "UPDATE")]
    assert statements[0].startswith("ALTER SESSION SET QUERY_TAG") and statements[-1].startswith("ALTER SESSION UNSET QUERY_TAG")


def test_dry_run_returns_column_names_without_fetching_rows_and_binds_values():
    from pdfreport.assistant import dry_run

    class Cur:
        description = [("A", None), ("B", None)]

        def execute(self, sql, params=()):
            self.seen = (sql, params)

    cur = Cur()
    conn = SimpleNamespace(cursor=lambda: cur)
    columns = dry_run.make(conn, "DB")("SELECT a, b FROM {db_name}.S.T WHERE X = '{temp_prov_tin}'")
    assert columns == ["A", "B"] and cur.seen[0].endswith(") LIMIT 0") and cur.seen[1] == ["0"]
