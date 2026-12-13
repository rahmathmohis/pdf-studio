import json
from pathlib import Path

import pytest

from pdfreport.designer import codecs
from pdfreport.designer.draft import CHART, LAYOUT, Draft
from pdfreport.designer.validate import validate
from pdfreport.errors import RowError
from pdfreport.metadata import loader

DATA = Path(__file__).resolve().parents[1] / "data" / "metadata"
SRC = {s.key: s for s in loader.SOURCES}


def _records(key, file):
    cols, rows = loader.read(DATA / file, SRC[key])
    out = []
    for r in rows:
        rec = dict(zip(cols, r))
        rec["EDL_SOR_CD"] = "NA"
        out.append(rec)
    return out


@pytest.fixture(scope="module")
def sample():
    layout = _records("layout", "CRCA_DX_AUDT_PDF_MTDT_Load.txt")
    chart = _records("chart", "CRCA_DX_AUDT_PDF_GRPH_MTDT_Load.txt")
    return layout, chart


def _draft(sample, sub_area):
    layout, chart = sample
    return Draft.from_rows(sub_area, [r for r in layout if r["PDF_SUB_AREA_NM"] == sub_area],
                           [r for r in chart if r["PDF_SUB_AREA_NM"] == sub_area])


def test_every_stored_json_value_survives_decode_then_encode(sample):
    layout, _ = sample
    columns = [*codecs.schema.OBJECTS, *codecs.schema.LISTS, "TBL_STYL", "TBL_STYL_DYNMC", "IMG_CLMNS_PARAMS"]
    checked = 0
    for r in layout:
        for c in columns:
            v = r.get(c)
            if v in (None, ""):
                continue
            checked += 1
            out = codecs.encode(c, codecs.decode(c, v))
            if c == "TBL_STYL" or v == "Y":
                assert out == v
            else:
                a = json.loads(v)
                assert (json.loads(out) if out else None) == a or (a in (None, {}, []) and out is None), (c, v[:80])
    assert checked > 150


def test_published_sample_rows_have_no_problems(sample):
    layout, _ = sample
    for sub_area in sorted({r["PDF_SUB_AREA_NM"] for r in layout}):
        assert validate(_draft(sample, sub_area), "DB") == [], sub_area


def test_edit_undo_redo(sample):
    d = _draft(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    row = next(e for e in d.entries if e.table == LAYOUT and e.data["CMPNT_TYPE"] == "table")
    before = row.data["FNT_SIZE"]
    d.set_field(row.id, "FNT_SIZE", 9)
    assert d.get(row.id).data["FNT_SIZE"] == 9
    assert d.undo() and d.get(row.id).data["FNT_SIZE"] == before
    assert d.redo() and d.get(row.id).data["FNT_SIZE"] == 9


def test_bad_edit_is_reported_and_leaves_the_draft_unchanged(sample):
    d = _draft(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    with pytest.raises(RowError):
        d.set_field(d.entries[0].id, "EDL_SOR_CD", "PST_ACTV")
    row = next(e for e in d.entries if e.table == LAYOUT and e.data["CMPNT_TYPE"] == "table")
    d.set_field(row.id, "QRY_TXT", "DELETE FROM t")
    assert any(p.column == "QRY_TXT" for p in validate(d, "DB"))
    d.set_field(row.id, "CMPNT_TYPE", "sparkle")
    assert any("unknown component" in p.message for p in validate(d, "DB"))


def test_moving_an_image_row_moves_its_chart_settings(sample):
    d = _draft(sample, "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE")
    image = next(e for e in d.entries if e.table == LAYOUT and e.data["CMPNT_TYPE"] == "image")
    chart = d.chart_of(image)
    assert chart
    d.move_row(image.id, image.data["PAGE_NMBR"], image.data["FRM_NUM"], 99)
    assert d.chart_of(d.get(image.id)).data["ROW_ORDR"] == 99
    assert validate(d, "DB") == []
    d.delete_row(image.id)
    assert not any(e.id == chart.id for e in d.entries)


def _session(sample, sub_area):
    from types import SimpleNamespace
    from pdfreport.designer.session import Session
    s = Session(SimpleNamespace(database="DB"), None, None)
    s.draft = _draft(sample, sub_area)
    s.saved = []
    return s


def test_batch_is_one_undo_step_and_all_or_nothing(sample):
    s = _session(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    ids = [e.id for e in s.draft.entries if e.table == LAYOUT][:2]
    orders = {i: s.draft.get(i).data["ROW_ORDR"] for i in ids}
    s.op("batch", {"ops": [{"op": "set_field", "args": {"id": i, "column": "PAGE_SUB_AREA_NM", "value": "X"}} for i in ids]})
    assert all(s.draft.get(i).data["PAGE_SUB_AREA_NM"] == "X" for i in ids)
    s.op("undo", {})
    assert all(s.draft.get(i).data["PAGE_SUB_AREA_NM"] != "X" for i in ids)
    with pytest.raises(Exception):
        s.op("batch", {"ops": [{"op": "set_field", "args": {"id": ids[0], "column": "PAGE_SUB_AREA_NM", "value": "Y"}},
                               {"op": "delete_row", "args": {"id": "no-such-row"}}]})
    assert s.draft.get(ids[0]).data["PAGE_SUB_AREA_NM"] != "Y" and {i: s.draft.get(i).data["ROW_ORDR"] for i in ids} == orders
    with pytest.raises(Exception):
        s.op("batch", {"ops": [{"op": "batch", "args": {"ops": []}}]})


def test_a_stale_page_is_refused(sample):
    s = _session(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    rev = s.revision
    s.op("set_field", {"id": row.id, "column": "PAGE_SUB_AREA_NM", "value": "A"}, rev)
    assert s.revision == rev + 1
    with pytest.raises(Exception, match="out of date"):
        s.op("set_field", {"id": row.id, "column": "PAGE_SUB_AREA_NM", "value": "B"}, rev)
    assert s.draft.get(row.id).data["PAGE_SUB_AREA_NM"] == "A"


def test_compare_matches_rows_by_position_and_reports_each_kind_of_change(sample):
    from pdfreport.designer import review
    base = _draft(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    work = _draft(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    assert review.compare(base, work) == []
    rows = [e for e in work.entries if e.table == LAYOUT]
    work.set_field(rows[0].id, "FNT_SIZE", 17)
    work.delete_row(rows[-1].id)
    work.add_row(LAYOUT, {"PAGE_NMBR": 9, "FRM_NUM": 1, "ROW_ORDR": 1, "CMPNT_TYPE": "empty_space", "SPC_HGHT": 5})
    kinds = sorted(c["change"] for c in review.compare(base, work))
    assert kinds == ["added", "changed", "deleted"]
    with pytest.raises(Exception, match="no earlier version"):
        review.compare(None, work)


def test_query_check_reports_each_row_and_skips_picture_files(sample):
    from pdfreport.designer import review
    from pdfreport.errors import QueryError

    def dry(sql):
        if "BAD" in sql:
            raise QueryError("dry run failed: bad column")
        return ["A", "B"]
    d = _draft(sample, "PDF_ACPTBL_CMNDL_THRSHLDS_ANL")
    row = next(e for e in d.entries if e.table == LAYOUT and e.data.get("QRY_TXT"))
    d.set_field(row.id, "QRY_TXT", "SELECT BAD FROM t")
    out = review.check_queries(dry, d)
    assert any(o["row"] == row.id and not o["ok"] and "bad column" in o["error"] for o in out)
    assert all(o["ok"] for o in out if o["row"] != row.id)
    assert review.columns_of(dry, d, next(o['row'] for o in out if o['ok'])) == ['A', 'B']
