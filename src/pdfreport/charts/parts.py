"""Where each drawn element of a chart sits inside its picture, for the Designer's clickable canvas.

Off in normal rendering: `note` returns at once unless a `collecting()` block is open, so no figure is measured and
the PNG is exactly what it was. Each chart calls `note(fig, ...)` right before it saves the figure.

A part is {"kind", "label", "x", "y", "w", "h"} with x, y, w, h as fractions (0..1) of the picture, origin top-left.
`kind` names the thing drawn (bar, bar-label, title, x-label, y-label, x-tick, y-tick, legend, text, line, area,
wedge, box, marker, plot); the Designer maps it to the chart-setting columns that control it.
"""
from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.transforms import Bbox

_state = threading.local()


@contextmanager
def collecting() -> Iterator[list[dict]]:
    """Charts saved inside this block add their parts to the yielded list (the last chart saved wins)."""
    found: list[dict] = []
    previous = getattr(_state, "sink", None)
    _state.sink = found
    try:
        yield found
    finally:
        _state.sink = previous


def note(fig, dpi: float, *, tight: bool = False, pad_inches: float = 0.0) -> None:
    """Record the parts of `fig` as they will appear in the PNG saved at `dpi` (`tight` = bbox_inches='tight')."""
    sink = getattr(_state, "sink", None)
    if sink is None:
        return
    sink.clear()
    try:
        sink.extend(_measure(fig, dpi, tight, pad_inches))
    except Exception:          # a measuring problem must never stop a report from being drawn
        sink.clear()


def _measure(fig, dpi: float, tight: bool, pad_inches: float) -> list[dict]:
    old_dpi = fig.dpi
    canvas = fig.canvas if isinstance(fig.canvas, FigureCanvasAgg) else FigureCanvasAgg(fig)
    fig.set_dpi(dpi)
    try:
        renderer = canvas.get_renderer()
        fig.draw_without_rendering()
        if tight:
            box = fig.get_tightbbox(renderer, bbox_extra_artists=None)
            area = Bbox.from_extents(box.x0 * dpi - pad_inches * dpi, box.y0 * dpi - pad_inches * dpi,
                                     box.x1 * dpi + pad_inches * dpi, box.y1 * dpi + pad_inches * dpi)
        else:
            area = Bbox.from_extents(0, 0, fig.get_figwidth() * dpi, fig.get_figheight() * dpi)
        out: list[dict] = []

        def add(kind: str, label: str, artist) -> None:
            if not artist.get_visible():
                return
            b = artist.get_window_extent(renderer)
            if b.width < 1 or b.height < 1 or area.width <= 0 or area.height <= 0:
                return
            x0, x1 = (b.x0 - area.x0) / area.width, (b.x1 - area.x0) / area.width
            y0, y1 = (area.y1 - b.y1) / area.height, (area.y1 - b.y0) / area.height
            x0, y0, x1, y1 = max(0.0, x0), max(0.0, y0), min(1.0, x1), min(1.0, y1)
            if x1 - x0 > 0.0005 and y1 - y0 > 0.0005:
                out.append({"kind": kind, "label": label, "x": round(x0, 5), "y": round(y0, 5),
                            "w": round(x1 - x0, 5), "h": round(y1 - y0, 5)})

        for ax in fig.axes:
            if ax.axison and ax.patch.get_visible():
                add("plot", "Plot area", ax.patch)
            for i, patch in enumerate(ax.patches):
                add("box" if patch.__class__.__name__ == "Polygon" else "bar", f"Shape {i + 1}", patch)
            for i, line in enumerate(ax.lines):
                add("marker" if line.get_marker() not in (None, "None", "", " ") and len(line.get_xdata()) <= 2 else "line",
                    f"Line {i + 1}", line)
            for i, coll in enumerate(ax.collections):
                add("area", f"Filled area {i + 1}", coll)
            for i, text in enumerate(ax.texts):
                if text.get_text().strip():
                    add("text", text.get_text().strip().replace("\n", " ")[:40], text)
            for title in (ax.title, ax._left_title, ax._right_title):
                if title.get_text().strip():
                    add("title", title.get_text().strip()[:40], title)
            for axis, name in ((ax.xaxis, "x"), (ax.yaxis, "y")):
                if axis.label.get_text().strip():
                    add(f"{name}-label", axis.label.get_text().strip()[:40], axis.label)
                for tick in axis.get_ticklabels():
                    if tick.get_text().strip():
                        add(f"{name}-tick", tick.get_text().strip().replace("\n", " ")[:30], tick)
            legend = ax.get_legend()
            if legend is not None:
                add("legend", "Legend", legend)
        if getattr(fig, "_suptitle", None) is not None and fig._suptitle.get_text().strip():
            add("title", fig._suptitle.get_text().strip()[:40], fig._suptitle)
        return out
    finally:
        fig.set_dpi(old_dpi)
