"""Draft etag conflict detection: a stable hash of the rows, returned by view/open and checked by op."""
import json
from pathlib import Path

import pytest

from pdfreport.designer import codecs
from pdfreport.designer.draft import CHART, LAYOUT, Draft
from pdfreport.designer.session import DraftConflict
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


def _draft(sample, sub_area="PDF_ACPTBL_CMNDL_THRSHLDS_ANL"):
    layout, chart = sample
    return Draft.from_rows(sub_area, [r for r in layout if r["PDF_SUB_AREA_NM"] == sub_area],
                           [r for r in chart if r["PDF_SUB_AREA_NM"] == sub_area])


def _session(sample):
    from types import SimpleNamespace
    from pdfreport.designer.session import Session
    s = Session(SimpleNamespace(database="DB"))
    s.draft = _draft(sample)
    s.saved = []
    return s


def test_view_reports_a_stable_etag(sample):
    s = _session(sample)
    first, second = s.view()["etag"], s.view()["etag"]
    assert first == second and len(first) == 12


def test_etag_changes_when_a_row_changes(sample):
    s = _session(sample)
    before = s.draft_etag()
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 11}, None, s.draft_etag())
    assert s.draft_etag() != before


def test_same_content_in_two_drafts_gives_the_same_etag(sample):
    a, b = _session(sample), _session(sample)
    assert a.draft_etag() == b.draft_etag()


def test_op_with_stale_etag_is_refused_with_409_error(sample):
    s = _session(sample)
    stale = s.draft_etag()
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 9}, None, stale)
    assert s.draft.get(row.id).data["FNT_SIZE"] == 9
    with pytest.raises(DraftConflict, match="out of date"):
        s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 10}, None, stale)
    assert s.draft.get(row.id).data["FNT_SIZE"] == 9        # the stale edit never landed


def test_op_with_current_etag_applies(sample):
    s = _session(sample)
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    current = s.draft_etag()
    out = s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 12}, None, current)
    assert out["etag"] != current and out["etag"] == s.draft_etag()
    s.op("undo", {}, None, out["etag"])
    assert s.draft.get(row.id).data["FNT_SIZE"] != 12


def test_revision_check_still_guards(sample):
    s = _session(sample)
    rev = s.revision
    stale = s.draft_etag()
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    with pytest.raises(DraftConflict, match="out of date"):
        s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 99}, rev + 5, stale)


def test_a_lagging_tab_is_refused_after_another_tab_edits(sample):
    """The Designer runs one Session per server (`pdfreport designer` on 127.0.0.1), so several browser tabs
    share the draft. A tab that planned an op from an old etag must be refused after another tab changed the rows.
    (Cross-process detection would need the etag persisted with the draft; the in-memory content hash is what
    the two-tabs-on-one-server case needs, and it also removes the revision-counter guessing gap.)"""
    s = _session(sample)
    e0 = s.draft_etag()
    row = next(e for e in s.draft.entries if e.table == LAYOUT)
    s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 7}, None, e0)          # tab A edits
    with pytest.raises(DraftConflict, match="out of date"):
        s.op("set_field", {"id": row.id, "column": "FNT_SIZE", "value": 8}, None, e0)      # tab B is stale
