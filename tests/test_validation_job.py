"""The Designer's validation runs: lifecycle, failure as a result, the draft snapshot, and the request guards.
Snowflake and the renderer are stubbed; the validator itself is covered by the other test files."""
import time
from decimal import Decimal
from pathlib import Path

import pytest

from pdfreport.designer import validation as v
from pdfreport.designer.draft import Draft
from pdfreport.designer.session import Session
from pdfreport.errors import ConfigError
from pdfreport.validate.model import ScanReport


class FakeConn:
    def close(self):
        pass


class FakeSession:
    settings = type("S", (), {"database": "DB"})()
    engine = object()

    def assets(self):
        return Path(".")


def _wait(vals, run_id, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        run = vals.get(run_id)
        if run.state in ("done", "error"):
            return run
        time.sleep(0.02)
    raise AssertionError("validation did not finish")


@pytest.fixture
def stubbed(monkeypatch, tmp_path):
    monkeypatch.setattr(v, "ROOT", tmp_path)
    monkeypatch.setattr(v, "connect", lambda *a, **k: FakeConn())
    monkeypatch.setattr(v, "SnowflakeRepository", lambda conn, db: "base-repo")
    monkeypatch.setattr(v.report_mod, "load_report", lambda repo, name: type("R", (), {"name": name})())
    calls = {}

    def ok(conn, settings, report, repo, tin, out_dir, assets, **kw):
        calls.update(report=report, repo=repo, tin=tin, params=kw.get("params"))
        return ScanReport(scan={"id": "v_1", "tin": tin}, audit={}, areas=[], exit_code=0), Path("x.pdf")

    monkeypatch.setattr(v, "validate_report", ok)
    return calls


def _draft():
    layout = [{"PAGE_NMBR": 1, "FRM_NUM": 1, "ROW_ORDR": Decimal("1"), "CMPNT_TYPE": "text", "PAGE_SUB_AREA_NM": "A", "QRY_TXT": "SELECT 1"}]
    return Draft.from_rows("SUB", layout, [])


def test_a_published_template_run_finishes_with_a_summary(stubbed):
    vals = v.Validations(FakeSession())
    started = vals.start("interim", "123456789", params={"x": "1"})
    assert started["state"] in ("queued", "running", "done") and started["draft"] is False
    run = _wait(vals, started["id"])
    assert run.state == "done" and run.pdf == "x.pdf"
    assert run.view()["summary"]["overall"] == "PASS"
    assert run.view(full=True)["report"]["scan"]["tin"] == "123456789"
    assert stubbed["repo"] == "base-repo" and stubbed["params"] == {"x": "1"}
    assert vals.recent()[0]["id"] == run.id


def test_a_failure_is_a_result_not_a_crash(stubbed, monkeypatch):
    monkeypatch.setattr(v, "validate_report", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no contracts")))
    vals = v.Validations(FakeSession())
    run = _wait(vals, vals.start("interim", "123456789")["id"])
    assert run.state == "error" and "no contracts" in run.message and run.view()["summary"] is None


def test_the_tin_is_checked_before_anything_starts(stubbed):
    with pytest.raises(ConfigError, match="9 digits"):
        v.Validations(FakeSession()).start("interim", "12")


def test_a_draft_run_validates_the_snapshot_taken_at_start(stubbed, monkeypatch):
    seen = {}
    monkeypatch.setattr(v.preview, "DraftRepository", lambda base, draft: seen.update(draft=draft) or "draft-repo")
    monkeypatch.setattr(v.preview, "preview_report", lambda report, sub: type("R", (), {"name": "interim", "sub": sub})())
    draft = _draft()
    vals = v.Validations(FakeSession())
    started = vals.start("interim", "123456789", draft=draft)
    draft.entries.clear()                                          # the user keeps editing after pressing Validate
    run = _wait(vals, started["id"])
    assert run.state == "done" and started["draft"] is True and started["sub_area"] == "SUB"
    assert stubbed["repo"] == "draft-repo" and stubbed["report"].sub == "SUB"
    assert len(seen["draft"].entries) == 1                         # the snapshot, not the edited draft


def test_validating_a_draft_needs_an_open_draft():
    s = Session.__new__(Session)
    s.draft = None
    with pytest.raises(ConfigError, match="open a page section"):
        s.validate_start("interim", "123456789", draft=True)


def test_the_routes_are_registered():
    import inspect
    from pdfreport.designer import server
    text = inspect.getsource(server)
    for route in ('"/api/validate"', '"/api/validate/job"', '"/api/validate/recent"'):
        assert route in text
    assert 'parts[0] == "validation"' in text
