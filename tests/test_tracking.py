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


def test_table_cells_are_recorded_with_row_numbers_across_a_split():
    rec = Recorder()
    build(story(lambda k, f: Tracked(f, (k,), rec)))
    pieces = [r for r in rec.rects if r["key"][0] == "table"]
    cells = [c for r in pieces for c in r["parts"]]
    assert {c["row"] for c in cells} == set(range(120))                      # every row, none numbered twice from the top
    first = pieces[0]["parts"][0]
    assert (first["kind"], first["row"], first["col"], first["label"]) == ("cell", 0, 0, "row 0")
    assert pieces[1]["parts"][0]["row"] == 0 and pieces[1]["parts"][2]["row"] > 1      # repeated header, then the rows that follow
    assert all(0 <= c["x"] and c["x"] + c["w"] <= pieces[0]["w"] + 0.01 for c in cells)


def test_chart_parts_are_only_measured_while_collecting():
    from matplotlib.figure import Figure
    from pdfreport.charts import parts
    def draw():
        fig = Figure(figsize=(3, 2)); ax = fig.add_subplot(111); ax.bar([0, 1], [3, 5]); ax.set_title("Hello")
        parts.note(fig, 85)
    draw()                                         # no collector: nothing happens
    with parts.collecting() as found:
        draw()
    kinds = {p["kind"] for p in found}
    assert {"bar", "title", "x-tick", "y-tick", "plot"} <= kinds
    assert all(0 <= p["x"] <= 1 and 0 <= p["y"] <= 1 and p["w"] > 0 for p in found)
