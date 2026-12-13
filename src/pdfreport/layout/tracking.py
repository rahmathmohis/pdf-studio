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

    def add(self, key: tuple, canvas, x: float, y: float, w: float, h: float) -> None:
        page_w, page_h = canvas._pagesize
        self.rects.append({"key": key, "page": canvas.getPageNumber(), "x": x, "y": page_h - (y + h), "w": w, "h": h,
                           "page_w": page_w, "page_h": page_h})


class Tracked(Flowable):
    """Delegates everything to `inner`; only notes the rectangle when it is drawn."""

    def __init__(self, inner: Flowable, key: tuple, recorder: Recorder):
        super().__init__()
        self.inner, self.key, self.recorder = inner, key, recorder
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
        return [Tracked(p, self.key, self.recorder) for p in self.inner.split(avail_width, avail_height)]

    def draw(self):
        e, f = self.canv._currentMatrix[4], self.canv._currentMatrix[5]
        self.recorder.add(self.key, self.canv, e, f, self._box_width, self.height)
        self.inner.drawOn(self.canv, 0, 0)
