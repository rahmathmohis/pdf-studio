"""Optional record of where each metadata row was drawn (page and rectangle), for the Designer's clickable preview.

Off in normal rendering: nothing is wrapped and the PDF is built exactly as before. The Designer turns it on and the
wrapper draws the inner flowable unchanged, so the pages are identical (checked by tests/test_tracking.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from reportlab.platypus import Flowable


def row_key(page_sub_area: Any, page: Any, frame: Any, order: Any) -> tuple:
    """Same key from a parsed row and from a stored row: 3, '3', Decimal('3.00') all give '3'."""
    return (str(page_sub_area), int(page), int(frame), format(Decimal(str(order)).normalize(), "f"))


@dataclass
class Recorder:
    rects: list[dict[str, Any]] = field(default_factory=list)

    def add(self, key: tuple, canvas, x: float, y: float, w: float, h: float, parts: list | None = None) -> None:
        page_w, page_h = canvas._pagesize
        self.rects.append({"key": key, "page": canvas.getPageNumber(), "x": x, "y": page_h - (y + h), "w": w, "h": h,
                           "page_w": page_w, "page_h": page_h, "parts": parts or []})


def _plain(value) -> str:
    """Readable text of a table cell value (a Paragraph, a list of them, a string)."""
    if isinstance(value, (list, tuple)):
        return " ".join(filter(None, (_plain(v) for v in value)))
    if hasattr(value, "getPlainText"):
        try:
            return value.getPlainText().strip()
        except Exception:
            return ""
    return "" if value is None or hasattr(value, "chart_parts") else str(value).strip()


def _chart_parts(image, x: float, y: float, w: float, h: float, cell: dict | None = None) -> list[dict]:
    """The parts a chart picture reported (fractions of the picture) as rectangles in points inside the row box."""
    return [{"kind": p["kind"], "label": p["label"], "x": x + p["x"] * w, "y": y + p["y"] * h, "w": p["w"] * w,
             "h": p["h"] * h, **({"cell": cell} if cell else {})} for p in getattr(image, "chart_parts", ())]


def _repeat(table) -> int:
    rows = getattr(table, "repeatRows", 0)
    return len(rows) if isinstance(rows, (list, tuple)) else int(rows or 0)


def describe(inner: Flowable, width: float, height: float, row0: int = 0, repeated: int = 0) -> list[dict]:
    """Clickable inner parts of a drawn flowable, in points from the top-left of its box: table cells and chart elements."""
    try:
        if hasattr(inner, "chart_parts"):
            return _chart_parts(inner, 0, 0, width, height)
        if hasattr(inner, "_cellvalues") and getattr(inner, "_colWidths", None) and getattr(inner, "_rowHeights", None):
            out, top = [], 0.0
            for i, rh in enumerate(inner._rowHeights):
                left = 0.0
                for j, cw in enumerate(inner._colWidths):
                    value = inner._cellvalues[i][j]
                    cell = {"row": i if i < repeated else row0 + i - repeated, "col": j}
                    out.append({"kind": "cell", "label": _plain(value)[:40], "x": left, "y": top, "w": cw, "h": rh, **cell})
                    image = value[0] if isinstance(value, (list, tuple)) and value else value
                    if hasattr(image, "chart_parts"):
                        iw, ih = float(image.drawWidth), float(image.drawHeight)
                        out += _chart_parts(image, left + (cw - iw) / 2, top + (rh - ih) / 2, iw, ih, cell)
                    left += cw
                top += rh
            return out
    except Exception:         # never let a measuring problem stop the report
        return []
    return []


class Tracked(Flowable):
    """Delegates everything to `inner`; only notes the rectangle when it is drawn."""

    def __init__(self, inner: Flowable, key: tuple, recorder: Recorder, row0: int = 0, repeated: int = 0):
        super().__init__()
        self.inner, self.key, self.recorder, self.row0, self.repeated = inner, key, recorder, row0, repeated
        for name in ("hAlign", "vAlign", "keepWithNext"):
            if hasattr(inner, name):
                setattr(self, name, getattr(inner, name))

    def wrap(self, avail_width, avail_height):
        self.width, self.height = self.inner.wrap(avail_width, avail_height)
        self._box_width = self.width if self.width > 2 else avail_width      # a spacer is 1 pt wide: show it frame-wide
        return self.width, self.height

    def getSpaceBefore(self):
        return self.inner.getSpaceBefore()

    def getSpaceAfter(self):
        return self.inner.getSpaceAfter()

    def split(self, avail_width, avail_height):
        pieces, row0, repeated = [], self.row0, self.repeated
        for n, p in enumerate(self.inner.split(avail_width, avail_height)):
            pieces.append(Tracked(p, self.key, self.recorder, row0, repeated))
            if n == 0 and not repeated:
                repeated = _repeat(self.inner)                          # later pieces start with the repeated header rows
            row0 += len(getattr(p, "_cellvalues", ()) or ()) - (repeated if n or self.repeated else 0)
        return pieces

    def draw(self):
        e, f = self.canv._currentMatrix[4], self.canv._currentMatrix[5]
        self.recorder.add(self.key, self.canv, e, f, self._box_width, self.height,
                          describe(self.inner, self.width, self.height, self.row0, self.repeated))
        self.inner.drawOn(self.canv, 0, 0)
