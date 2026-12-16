"""Component recipes through the real Session.op: one recipe = one batch = one undo step, rows use the real
columns, and a stale etag is refused. (The first version of these tests only called the pure functions and
missed that the recipes were wired wrong.)"""
import json
from decimal import Decimal

import pytest

from pdfreport.designer import ops
from pdfreport.designer.draft import CHART, LAYOUT, Draft
from pdfreport.designer.session import DraftConflict, Session
from pdfreport.errors import RowError


def _session():
    layout = [{"PAGE_NMBR": 1, "FRM_NUM": 1, "ROW_ORDR": Decimal("1"), "CMPNT_TYPE": "text",
               "PAGE_SUB_AREA_NM": "AREA", "QRY_TXT": "SELECT 'x' AS TXT", "FNT_NM": "Helvetica", "FNT_SIZE": 10}]
    s = Session.__new__(Session)             # no Snowflake: op/view only need the draft
    s.draft = Draft.from_rows("AREA", layout, [])
    s.revision, s.code, s.saved, s.pending, s.applied = 1, "DR_MAIN", [], None, []
    s.settings = type("S", (), {"database": "DB"})()
    return s


def _no_validation(monkeypatch):
    from pdfreport.designer import session as session_mod
    monkeypatch.setattr(session_mod.validate, "validate", lambda draft, db: [])


def test_insert_chart_adds_image_and_chart_rows_in_one_undo_step(monkeypatch):
    _no_validation(monkeypatch)
    s = _session()
    before = len(s.draft.entries)
    out = s.op("insert_chart", {"page": 1, "chart_type": "simple_gauge", "controls": {"title": "T"}})
    assert len(s.draft.entries) == before + 2
    image = next(e for e in s.draft.entries if e.table == LAYOUT and e.data.get("IMG_TYP") == "simple_gauge")
    chart = next(e for e in s.draft.entries if e.table == CHART)
    assert image.data["CMPNT_TYPE"] == "image" and str(image.data["IMG_WDTH_PX"]) == "520"
    assert json.loads(chart.data["CHRT_CNTRLS"]) == {"title": "T"}
    assert str(chart.data["ROW_ORDR"]) == str(image.data["ROW_ORDR"]) and Decimal(str(image.data["ROW_ORDR"])) > 1
    assert chart.data["PAGE_SUB_AREA_NM"] == "AREA"          # joins the page part of its neighbours
    assert out["new_id"]
    s.op("undo", {})                                          # ONE undo removes both rows
    assert len(s.draft.entries) == before


def test_insert_table_uses_header_labels(monkeypatch):
    _no_validation(monkeypatch)
    s = _session()
    s.op("insert_table", {"page": 1, "headers": ["Measure", "Value"], "sql": "SELECT 'a' AS M, 1 AS V"})
    table = next(e for e in s.draft.entries if e.data.get("CMPNT_TYPE") == "table")
    assert "Measure" in str(table.data["HDR_LST"])
    s.op("undo", {})
    assert not any(e.data.get("CMPNT_TYPE") == "table" for e in s.draft.entries)


def test_insert_table_needs_headers():
    with pytest.raises(RowError):
        ops.insert_table(_session().draft.entries, page=1, headers=[" "], sql="SELECT 1")


def test_adding_to_a_page_that_does_not_exist_is_refused():
    with pytest.raises(RowError):
        ops.insert_chart(_session().draft.entries, page=9)


def test_stale_etag_is_refused_over_op(monkeypatch):
    _no_validation(monkeypatch)
    s = _session()
    stale = s.draft_etag()
    s.op("set_field", {"id": s.draft.entries[0].id, "column": "QRY_TXT", "value": "SELECT 'y' AS TXT"})
    with pytest.raises(DraftConflict):
        s.op("set_field", {"id": s.draft.entries[0].id, "column": "QRY_TXT", "value": "SELECT 'z' AS TXT"}, etag=stale)
    s.op("set_field", {"id": s.draft.entries[0].id, "column": "QRY_TXT", "value": "SELECT 'z' AS TXT"}, etag=s.draft_etag())


def test_server_route_passes_the_etag():
    import inspect
    from pdfreport.designer import server
    assert 'a.get("etag")' in inspect.getsource(server)
