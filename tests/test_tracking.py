import io

import pymupdf

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from pdfreport.layout.tracking import Recorder, Tracked


def story(wrap=None):
    style = getSampleStyleSheet()["Normal"]
    big = Table([[f"row {i}", "x" * 20] for i in range(120)], repeatRows=1)
    big.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, "black")]))
    items = [("intro", Paragraph("Title " * 40, style)), ("gap", Spacer(1, 30)), ("table", big), ("end", Paragraph("End", style))]
    return [wrap(k, f) if wrap else f for k, f in items]


def build(items) -> bytes:
    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=letter, invariant=1).build(items)
    return out.getvalue()


def test_wrapping_does_not_change_any_page_text_or_pixel():
    """The drawing commands carry an extra save/translate, so the bytes differ; every rendered page must not."""
    rec = Recorder()
    plain = pymupdf.open(stream=build(story()))
    tracked = pymupdf.open(stream=build(story(lambda k, f: Tracked(f, (k,), rec))))
    assert len(plain) == len(tracked) >= 2
    for a, b in zip(plain, tracked):
        assert a.get_text() == b.get_text() and a.get_pixmap(dpi=150).samples == b.get_pixmap(dpi=150).samples


def test_every_row_is_recorded_and_a_split_table_has_a_rectangle_on_each_page():
    rec = Recorder()
    build(story(lambda k, f: Tracked(f, (k,), rec)))
    by_key = {}
    for r in rec.rects:
        by_key.setdefault(r["key"][0], []).append(r)
    assert set(by_key) == {"intro", "gap", "table", "end"}
    pages = sorted({r["page"] for r in by_key["table"]})
    assert len(pages) >= 2 and len(by_key["table"]) == len(pages)
    for r in rec.rects:
        assert 0 <= r["x"] and r["y"] >= 0 and r["w"] > 0 and r["y"] + r["h"] <= r["page_h"] + 0.01
    assert by_key["intro"][0]["y"] < by_key["table"][0]["y"]            # rectangles use a top-left origin
