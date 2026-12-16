"""Extra simple chart types any report can use, mirroring the Studio chart engine that was retired.

The query returns the label in the first column and one or more numeric series in the others.
Everything else is read from the chart row's CHRT_CNTRLS JSON (all optional):
  title, x_label, y_label, colors (list), legend (bool), grid (bool), prefix, suffix, decimals
  mode (stacked|grouped|area) for simple_column / simple_area;
  series (list of names) for multi-series legends;
  zones (list of {min,max,color} or {value,color}) for threshold lines or gauge bands;
  gauge_min / gauge_max for simple_gauge; area_fill for simple_sparkline.
  highlight (series index or name) for simple_line / simple_column / simple_area;
  ranges / markers for simple_cost_band; points / compare_value for simple_quartile_bar;
  provider_index / highlight_color for simple_distribution; shape / size for simple_icon_badge.
These are written by the Designer's chart builder; nobody has to type them.
"""
from __future__ import annotations

import io
import math
from typing import Any

from matplotlib.figure import Figure
from matplotlib.patches import Arc, Polygon, Rectangle

from pdfreport.charts import parts
from pdfreport.charts import params
from pdfreport.charts.simple import PALETTE, INK, MUTED, GRID, _number, _fmt, _data, _controls
from pdfreport.charts.spec import ChartSpec
from pdfreport.errors import QueryError, RowError


def _palette(ctl: dict) -> list[str]:
    return [c for c in ctl.get("colors", []) if c] or PALETTE


def _zones(ctl: dict) -> list[dict]:
    """Threshold lines from CHRT_CNTRLS.zones ({value,color}) — used by scatter/line/sparkline."""
    raw = ctl.get("zones") or []
    if not isinstance(raw, list):
        return []
    out = []
    for z in raw:
        if isinstance(z, dict):
            v = _number(z.get("value"))
            if v == v:  # not NaN
                out.append({"value": v, "color": str(z.get("color") or "#C00000")})
    return out


def _gauge_bands(ctl: dict, lo: float, hi: float) -> list[dict]:
    """Coloured arcs from CHRT_CNTRLS.zones ({min,max,color}); missing min/max use the gauge ends."""
    raw = ctl.get("zones") or []
    if not isinstance(raw, list):
        return []
    rng = (hi - lo) or 1.0
    out = []
    for z in raw:
        if isinstance(z, dict):
            b_lo = _number(z.get("min")) if z.get("min") not in (None, "") else lo
            b_hi = _number(z.get("max")) if z.get("max") not in (None, "") else hi
            f0 = max(0.0, min(1.0, (b_lo - lo) / rng))
            f1 = max(f0, min(1.0, (b_hi - lo) / rng))
            out.append((f0, f1, str(z.get("color") or "#DDEBF7")))
    return out


def _rows_optional(spec: ChartSpec) -> list | None:
    """Rows of the chart query, or None when there is no query (some primitives draw from controls alone)."""
    if not str(spec.primary_sql or "").strip():
        return None
    try:
        return params.run_query(spec, "QRY_TXT", spec.primary_sql)
    except (RowError, QueryError):
        return None


def _highlight_index(ctl: dict, n: int, styles: list[dict]) -> int | None:
    """The series to emphasise: CHRT_CNTRLS.highlight as an index or a series name; None means none."""
    h = ctl.get("highlight")
    if h is None or h == "":
        return None
    if isinstance(h, (int, float)) and not isinstance(h, bool):
        i = int(h)
        return i if 0 <= i < n else None
    name = str(h)
    for i, st in enumerate(styles):
        if st["label"] == name:
            return i
    return None


def _series_styles(ctl: dict, n: int, names: list[str], pal: list[str]) -> list[dict]:
    """Per-series colour/width/marker overrides: CHRT_CNTRLS.series may be plain names or {name, color, ...}."""
    raw = ctl.get("series") or []
    out: list[dict] = []
    for i in range(n):
        e = raw[i] if i < len(raw) else None
        style = {"label": names[i], "color": pal[i % len(pal)], "line_width": 2.0, "marker": "o", "dash": 0.0, "alpha": 1.0}
        if isinstance(e, str):
            style["label"] = e
        elif isinstance(e, dict):
            style["label"] = str(e.get("name") or names[i])
            for key, default in (("color", pal[i % len(pal)]), ("line_width", 2.0), ("marker", "o"), ("dash", 0.0), ("alpha", 1.0)):
                v = e.get(key)
                if v not in (None, ""):
                    style[key] = _number(v) if key in ("line_width", "dash", "alpha") else str(v)
        out.append({**style, "label": style["label"] or names[i]})
    return out


def _percentiles(vals: list[float], qs: tuple = (0, 25, 50, 75, 100)) -> list[float]:
    """The values at the given percentiles of the data (piecewise-linear, like the Studio)."""
    s = sorted(v for v in vals if v == v)
    if not s:
        return []
    out = []
    for q in qs:
        k = (len(s) - 1) * q / 100.0
        lo, hi = math.floor(k), math.ceil(k)
        out.append(float(s[lo]) if lo == hi else s[lo] * (hi - k) + s[hi] * (k - lo))
    return out


def _shape_patch(ax, shape: str, x: float, y: float, r: float, color: str) -> None:
    """A studio-style marker shape (diamond, star, triangle or circle) centred on (x, y).

    Drawn as a matplotlib plot marker so the Designer records it as a clickable "marker" part.
    """
    symbol = {"diamond": "D", "star": "*", "triangle": "^", "circle": "o"}.get(shape, "D")
    ax.plot([x], [y], marker=symbol, markersize=max(r * 2.6, 3.0), color=color, linestyle="none")


def _draw_zones(ax, ctl: dict) -> None:
    for z in _zones(ctl):
        ax.axhline(z["value"], color=z["color"], linewidth=1.0, linestyle="--", alpha=0.8)


def _style(ax, ctl: dict, horizontal: bool = False) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    if ctl.get("grid", True):
        ax.grid(axis="y" if not horizontal else "x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    if ctl.get("x_label"):
        (ax.set_ylabel if horizontal else ax.set_xlabel)(ctl["x_label"], fontsize=8, color=MUTED)
    if ctl.get("y_label"):
        (ax.set_xlabel if horizontal else ax.set_ylabel)(ctl["y_label"], fontsize=8, color=MUTED)


def _legend(ax, ctl: dict, names: list[str], n: int) -> None:
    if n <= 1 or not ctl.get("legend", True):
        return
    heads = ctl.get("series") or names
    labels = [heads[i] if i < len(heads) else names[i] for i in range(n)]
    handles = ax.get_legend_handles_labels()[0]
    ax.legend(handles[:n], labels, frameon=False, fontsize=8, labelcolor=INK, loc="upper left")


def _save(fig, ctl: dict) -> bytes:
    if ctl.get("title"):
        fig.suptitle(ctl["title"], x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.90 if ctl.get("title") else 0.96))
    buf = io.BytesIO()
    parts.note(fig, 170)
    fig.savefig(buf, format="png", dpi=170, facecolor="white")
    return buf.getvalue()


def _axes(spec: ChartSpec, ctl: dict, min_w: float = 80, min_h: float = 60):
    w_in, h_in = max(spec.width_pt, min_w) / 72, max(spec.height_pt, min_h) / 72
    fig = Figure(figsize=(w_in, h_in), facecolor="white")
    return fig, fig.add_subplot(111)


def render_scatter(spec: ChartSpec) -> bytes | None:
    labels, series, names = _data(spec)
    if not labels or len(series) < 1:
        return None
    ctl = _controls(spec)
    pal = _palette(ctl)
    fig, ax = _axes(spec, ctl)
    for s, vals in enumerate(series):
        ax.scatter(range(len(vals)), vals, s=22, color=pal[s % len(pal)], zorder=3)
    _style(ax, ctl)
    ax.set_xticks(range(len(labels)), labels, fontsize=8, color=INK, rotation=30, ha="right")
    _draw_zones(ax, ctl)
    _legend(ax, ctl, names, len(series))
    return _save(fig, ctl)


def render_gauge(spec: ChartSpec) -> bytes | None:
    """Semicircular gauge (0-100 by default). CHRT_CNTRLS: gauge_min, gauge_max, zones (coloured arcs)."""
    labels, series, _ = _data(spec)
    if not series or not series[0]:
        return None
    ctl = _controls(spec)
    raw = series[0][0]
    v = _number(raw)
    lo, hi = _number(ctl.get("gauge_min") or 0), _number(ctl.get("gauge_max") or 100)
    if hi <= lo:
        hi = lo + 1
    frac = 0.0 if v != v else max(0.0, min(1.0, (v - lo) / (hi - lo)))
    fig, ax = _axes(spec, ctl)
    R = 0.5
    # base arc, coloured bands, then grey filler for uncovered ranges
    drawn = _gauge_bands(ctl, lo, hi)
    ax.add_patch(Arc((0, 0), 2 * R, 2 * R, theta1=180, theta2=360, color="#E7EDF5", linewidth=7))
    for f0, f1, color in drawn:
        ax.add_patch(Arc((0, 0), 2 * R, 2 * R, theta1=180 + 180 * f0, theta2=180 + 180 * f1, color=color, linewidth=7))
    start = 0.0
    for f0, f1, _ in sorted(drawn, key=lambda t: t[0]):
        if f0 > start:
            ax.add_patch(Arc((0, 0), 2 * R, 2 * R, theta1=180 + 180 * start, theta2=180 + 180 * f0, color="#E7EDF5", linewidth=7))
        start = max(start, f1)
    if start < 1.0:
        ax.add_patch(Arc((0, 0), 2 * R, 2 * R, theta1=180 + 180 * start, theta2=360, color="#E7EDF5", linewidth=7))
    # needle
    ang = math.radians(180 + 180 * frac)
    tip = (R * math.cos(ang), R * math.sin(ang))
    ax.plot([0, tip[0]], [0, tip[1]], color=INK, linewidth=2)
    ax.scatter([0], [0], s=24, color=INK, zorder=5)
    ax.text(0, -0.14, _fmt(ctl, v), ha="center", va="top", fontsize=13, fontweight="bold", color=INK)
    ax.text(-R, 0.40, _fmt(ctl, lo), ha="left", fontsize=8, color=MUTED)
    ax.text(R, 0.40, _fmt(ctl, hi), ha="right", fontsize=8, color=MUTED)
    ax.set_xlim(-0.62, 0.62)
    ax.set_ylim(-0.20, 0.62)
    ax.set_aspect("equal")
    ax.axis("off")
    return _save(fig, ctl)


def render_sparkline(spec: ChartSpec) -> bytes | None:
    labels, series, _ = _data(spec)
    if not series or not series[0]:
        return None
    ctl = _controls(spec)
    pal = _palette(ctl)
    vals = series[0]
    fig, ax = _axes(spec, ctl)
    xs = list(range(len(vals)))
    if ctl.get("area_fill"):
        ax.fill_between(xs, vals, color=pal[0], alpha=0.15)
    ax.plot(xs, vals, color=pal[0], linewidth=1.4, marker="o", markersize=2.5)
    _draw_zones(ax, ctl)
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    return _save(fig, ctl)


def render_column(spec: ChartSpec) -> bytes | None:
    """Columns with stacked or grouped mode, per-series styles and a highlighted series.

    CHRT_CNTRLS: mode = stacked|grouped (default grouped), series (names or {name,color}),
    highlight (series index or name), show_values (value labels on top), zones (threshold lines).
    """
    labels, series, names = _data(spec)
    if not labels or len(series) < 1:
        return None
    ctl = _controls(spec)
    pal = _palette(ctl)
    styles = _series_styles(ctl, len(series), names, pal)
    hl = _highlight_index(ctl, len(series), styles)
    fig, ax = _axes(spec, ctl)
    idx = list(range(len(labels)))
    if ctl.get("mode") == "stacked":
        bottom = [0.0] * len(labels)
        for s, vals in enumerate(series):
            alpha = 1.0 if hl is None or s == hl else styles[s]["alpha"] * 0.45
            bars = ax.bar(idx, vals, 0.7, bottom=bottom, color=styles[s]["color"], alpha=alpha)
            bottom = [b + v for b, v in zip(bottom, vals)]
            if ctl.get("show_values"):
                ax.bar_label(bars, labels=[_fmt(ctl, v) if v else "" for v in vals], fontsize=7, color=INK, padding=2)
    else:
        n, bw = len(series), 0.8 / max(len(series), 1)
        for s, vals in enumerate(series):
            pos = [i - 0.4 + bw * (s + 0.5) for i in idx]
            alpha = 1.0 if hl is None or s == hl else styles[s]["alpha"] * 0.45
            bars = ax.bar(pos, vals, bw * 0.9, color=styles[s]["color"], alpha=alpha)
            if ctl.get("show_values"):
                ax.bar_label(bars, labels=[_fmt(ctl, v) if v else "" for v in vals], fontsize=7, color=INK, padding=2)
    _style(ax, ctl)
    ax.set_xticks(idx, labels, fontsize=8, color=INK, rotation=30, ha="right")
    _draw_zones(ax, ctl)
    _legend(ax, ctl, [st["label"] for st in styles], len(series))
    return _save(fig, ctl)


def render_line(spec: ChartSpec) -> bytes | None:
    """Multi-series line/area chart with per-series styles and an emphasised series.

    CHRT_CNTRLS: mode = area (fill under each series), series (names or {name,color,line_width,marker,dash}),
    highlight (series index or name), zones (threshold lines).
    """
    labels, series, names = _data(spec)
    if not labels or len(series) < 1:
        return None
    ctl = _controls(spec)
    pal = _palette(ctl)
    styles = _series_styles(ctl, len(series), names, pal)
    hl = _highlight_index(ctl, len(series), styles)
    fig, ax = _axes(spec, ctl)
    idx = list(range(len(labels)))
    for s, vals in enumerate(series):
        st = styles[s]
        alpha = 1.0 if hl is None or s == hl else st["alpha"] * 0.45
        lw = st["line_width"] + (1.2 if hl == s else 0.0)
        if st["dash"]:
            ax.plot(idx, vals, color=st["color"], linewidth=lw, marker=st["marker"], markersize=3.5 if hl != s else 5.0,
                    linestyle=(0, (st["dash"], 1.6)), alpha=alpha)
        else:
            ax.plot(idx, vals, color=st["color"], linewidth=lw, marker=st["marker"], markersize=3.5 if hl != s else 5.0, alpha=alpha)
        if ctl.get("mode") == "area":
            ax.fill_between(idx, vals, color=st["color"], alpha=0.10 * (1.0 if hl is None or s == hl else 0.45))
    _style(ax, ctl)
    ax.set_xticks(idx, labels, fontsize=8, color=INK, rotation=30, ha="right")
    _draw_zones(ax, ctl)
    _legend(ax, ctl, [st["label"] for st in styles], len(series))
    return _save(fig, ctl)


def render_cost_band(spec: ChartSpec) -> bytes | None:
    """Equal-width chevron cost bands with titled zones and value markers (Studio cost_band).

    CHRT_CNTRLS: ranges = [{min, max, label, color, title}], markers = [{value, color, shape, legend}],
    band_height, marker_size, text_size, legend (bool), colors used for markers without one.
    """
    ctl = _controls(spec)
    ranges = ctl.get("ranges") or []
    if not isinstance(ranges, list) or not ranges:
        return None
    markers = ctl.get("markers") or []
    if not isinstance(markers, list):
        markers = []
    pal = _palette(ctl)
    w, h = max(spec.width_pt, 80), max(spec.height_pt, 60)
    tf = _number(ctl.get("text_size") or 7.5) or 7.5
    mr = _number(ctl.get("marker_size") or 5) or 5
    n = len(ranges)
    has_titles = any(r.get("title") for r in ranges)
    top = tf + 4.5 if has_titles else 2
    bh = _number(ctl.get("band_height") or 20.0) or 20.0
    bh = min(bh, h - top - 8)
    x0, x1 = 2.0, w - 2.0
    seg = (x1 - x0) / n
    fig, ax = _axes(spec, ctl)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.invert_yaxis()
    ax.set_aspect("auto")
    ax.axis("off")

    def pos(v: float) -> float:
        for i, r in enumerate(ranges):
            lo, hi = r.get("min"), r.get("max")
            lo_ok = lo in (None, "") or v >= _number(lo)
            hi_ok = hi in (None, "") or v < _number(hi) or i == n - 1
            if lo_ok and hi_ok:
                if lo in (None, "") and hi in (None, ""):
                    frac = 0.5
                elif lo in (None, ""):
                    frac = max(0.15, min(0.9, v / _number(hi))) if _number(hi) else 0.5
                elif hi in (None, ""):
                    frac = max(0.1, min(0.85, (v - _number(lo)) / (_number(lo) or 1)))
                else:
                    frac = (v - _number(lo)) / ((_number(hi) - _number(lo)) or 1)
                return x0 + seg * (i + max(0.0, min(1.0, frac)))
        return x0

    tip = 10.0
    for i, r in enumerate(ranges):
        a, b = x0 + i * seg, x0 + (i + 1) * seg
        mid = top + bh / 2
        color = str(r.get("color") or pal[i % len(pal)])
        if n == 1:
            pts = [(a + tip, top), (b - tip, top), (b, mid), (b - tip, top + bh), (a + tip, top + bh), (a, mid)]
        elif i == 0:
            pts = [(a + tip, top), (b, top), (b, top + bh), (a + tip, top + bh), (a, mid)]
        elif i == n - 1:
            pts = [(a, top), (b - tip, top), (b, mid), (b - tip, top + bh), (a, top + bh)]
        else:
            pts = [(a, top), (b, top), (b, top + bh), (a, top + bh)]
        ax.add_patch(Polygon(pts, closed=True, color=color))
        if r.get("title"):
            ax.text((a + b) / 2, tf + 1.5, str(r["title"]), ha="center", fontsize=tf, style="italic", color="#404040")
        ax.text((a + b) / 2, mid + tf * 0.35, str(r.get("label") or ""), ha="center", va="center",
                fontsize=tf, fontweight="bold", color=str(r.get("text_color") or "#FFFFFF"))

    my = top + bh + 2 + mr
    for i, m in enumerate(markers):
        if m.get("value") in (None, ""):
            continue
        v = _number(m["value"])
        if v != v:
            continue
        _shape_patch(ax, str(m.get("shape") or "diamond"), pos(v), my, mr, str(m.get("color") or "#0000FF"))
    if ctl.get("legend", True) and any(m.get("legend") for m in markers):
        handles = []
        for m in markers:
            if not m.get("legend"):
                continue
            handles.append((str(m.get("legend")), str(m.get("shape") or "diamond"), str(m.get("color") or "#0000FF")))
        dummy = [ax.scatter([], [], s=(2 * 4.2) ** 2, color=c, marker={"diamond": "D", "star": "*", "triangle": "^", "circle": "o"}.get(sh, "D")) for _, sh, c in handles]
        ax.legend(dummy, [t for t, _, _ in handles], frameon=True, fontsize=8, loc="lower center",
                  bbox_to_anchor=(0.5, -0.02), ncol=len(handles), borderpad=0.6, handletextpad=0.5)
    return _save(fig, ctl)


def render_quartile_bar(spec: ChartSpec) -> bytes | None:
    """In-cell percentile (quartile) bar: a value's bar length is its position on the 0/25/50/75/100 scale.

    CHRT_CNTRLS: points (5 values; derived from the data when absent), compare_value, compare_color, track,
    color, fmt (prefix/suffix/decimals), point_prefix, show_points, show_signs, show_grid, report_style.
    The current value is the first number of the query (or CHRT_CNTRLS.value when set).
    """
    ctl = _controls(spec)
    rows = _rows_optional(spec)
    raw0 = ctl.get("value")
    if raw0 is None or raw0 == "":
        if not rows:
            return None
        if not rows[0] or len(rows[0]) < 2:
            raise RowError(f"{spec.where}: the chart query must return a label column and at least one number column")
        raw0 = rows[0][1]
    value = _number(raw0)
    if value != value:
        return None
    points = ctl.get("points")
    if not isinstance(points, list) or not points:
        points = _percentiles([_number(r[1]) for r in rows]) if rows else [value]
    pts = [_number(p) if p not in (None, "") else None for p in (list(points) + [None] * 5)[:5]]
    pos_at = [0.0, 0.25, 0.5, 0.75, 1.0]

    def position(v):
        known = [(pos_at[i], p) for i, p in enumerate(pts) if p is not None]
        if len(known) < 2:
            return None
        v = _number(v)
        for (fa, a), (fb, b) in zip(known, known[1:]):
            if min(a, b) <= v <= max(a, b):
                if a == b:
                    return fb if v == a and fb == 1.0 else fa
                return fa + (fb - fa) * (v - a) / (b - a)
        asc = known[-1][1] >= known[0][1]
        return 1.0 if (v > known[-1][1]) == asc else 0.0

    w, h = max(spec.width_pt, 80), max(spec.height_pt, 30)
    compare = ctl.get("compare_value")
    compare = None if compare in (None, "") else _number(compare)
    color = str(ctl.get("color") or "#6D9EEB")
    compare_color = str(ctl.get("compare_color") or "#666666")
    track = str(ctl.get("track") or "#C9C9C9")
    show_points = ctl.get("show_points", True)
    pfs, lfs = _number(ctl.get("point_font_size") or 6), _number(ctl.get("label_font_size") or 6.2)
    show_signs = ctl.get("show_signs", True)
    show_grid = ctl.get("show_grid", True)
    report_style = bool(ctl.get("report_style"))
    fig, ax = _axes(spec, ctl, min_h=30)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.invert_yaxis()
    ax.axis("off")
    top = pfs + 3 if show_points else 1
    n_bars = 2 if compare is not None else 1
    bar_h = (h - top - 2) / n_bars
    pad = 7
    tx0, tx1 = pad, w - pad
    tw = tx1 - tx0
    for i in range(n_bars):
        y = top + i * bar_h
        ax.add_patch(Rectangle((tx0, y + 0.6), tw, max(bar_h - 1.2, 0.5), color=track))
    prefix = str(ctl.get("point_prefix") or "")
    for q in (0.25, 0.5, 0.75):
        gx = tx0 + tw * q
        if show_grid:
            ax.plot([gx, gx], [top, h - 2], color="white", linewidth=0.6)
        if show_points and pts[int(q * 4)] is not None:
            ax.text(gx, pfs + 1, prefix + _fmt(ctl, pts[int(q * 4)]), ha="center", fontsize=pfs, color="#404040")
    for i, (v, col) in enumerate(((value, color), (compare, compare_color))):
        if i >= n_bars or v is None:
            continue
        p = position(v)
        if p is None:
            continue
        if show_signs:
            ax.text(1, top + bar_h / 2 + 2, "-", fontsize=6, fontweight="bold")
            ax.text(w - 0.5, top + bar_h / 2 + 2.3, "+", fontsize=6.5, fontweight="bold", ha="right")
        y = top + i * bar_h
        if report_style and pts[0] is not None and pts[1] is not None and v <= pts[0] < pts[1]:
            p = 1.0
        if v == v:
            bw = tw * max(0.0, min(1.0, _number(p)))
            ax.add_patch(Rectangle((tx0, y + 0.6), max(bw, 0.5), max(bar_h - 1.2, 0.5), color=col))
            label = _fmt(ctl, v)
            lw_px = 6.2 * 0.55 * len(label)
            inside = bw >= lw_px
            ax.text(tx0 + bw - 2 if inside else tx0 + bw + 2, y + bar_h / 2 + 2.2, label,
                    ha="right" if inside else "left", va="center", fontsize=lfs, fontweight="bold",
                    color="#FFFFFF" if inside else "#000000")
    return _save(fig, ctl)


def render_distribution(spec: ChartSpec) -> bytes | None:
    """Histogram of one series, sorted ascending, with one bar highlighted (Studio distribution).

    CHRT_CNTRLS: provider_index (row to highlight; default the middle), highlight_color, colors,
    thresholds (list of {value,color,label} dashed lines).
    """
    labels, series, _ = _data(spec)
    if not labels or not series or not series[0]:
        return None
    ctl = _controls(spec)
    pal = _palette(ctl)
    vals = series[0]
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    s_vals = [vals[i] for i in order]
    s_labels = [labels[i] for i in order]
    raw_idx = ctl.get("provider_index")
    if raw_idx in (None, ""):
        pidx = len(s_vals) // 2
    else:
        pidx = max(0, min(len(s_vals) - 1, int(_number(raw_idx))))
    base = str(ctl.get("color") or (pal[1] if len(pal) > 1 else pal[0]))
    hi_color = str(ctl.get("highlight_color") or pal[0])
    fig, ax = _axes(spec, ctl)
    given = ctl.get("colors")
    cols = [hi_color if i == pidx else (given[i] if given and i < len(given) else base) for i in range(len(s_vals))]
    ax.bar(range(len(s_vals)), s_vals, 0.7, color=cols)
    _style(ax, ctl)
    if len(s_labels) <= 32:
        ax.set_xticks(range(len(s_labels)), s_labels, fontsize=8, color=INK, rotation=30, ha="right")
    for t in ctl.get("thresholds") or []:
        if isinstance(t, dict) and t.get("value") not in (None, ""):
            ax.axhline(_number(t["value"]), color=str(t.get("color") or "#C00000"), linewidth=1.0, linestyle="--", alpha=0.8)
            if t.get("label"):
                ax.text(1.0, _number(t["value"]), str(t["label"]), transform=ax.get_yaxis_transform(),
                        ha="right", va="bottom", fontsize=6.5, color=str(t.get("color") or "#C00000"))
    return _save(fig, ctl)


def render_icon_badge(spec: ChartSpec) -> bytes | None:
    """Round in-cell status icon: a ringed circle holding a check, a cross or a dot; tall diamond, star or dash.

    CHRT_CNTRLS: shape (diamond|star|dash|check|cross|dot), size, color, fill (for dot/ring). A query
    that returns no rows hides the badge entirely (so a cell chart can condition it on the row).
    """
    ctl = _controls(spec)
    rows = _rows_optional(spec)
    if rows is not None and not rows:
        return None
    shape = str(ctl.get("shape") or "dot")
    size = _number(ctl.get("size") or 16)
    if size != size or size <= 0:
        size = 16
    color = str(ctl.get("color") or "#1F3864")
    fill = str(ctl.get("fill_color") or "none")
    w, h = max(spec.width_pt, 24), max(spec.height_pt, 24)
    fig, ax = _axes(spec, ctl, min_w=24, min_h=24)
    cx, cy = w / 2, h / 2
    s0 = min(size, w * 0.9, h * 0.9)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.set_aspect("equal")
    ax.axis("off")
    sw = max(s0 * 0.09, 0.8)
    if shape == "diamond":
        ax.add_patch(Polygon([(cx, cy - s0 * 0.5), (cx + s0 * 0.3, cy), (cx, cy + s0 * 0.5), (cx - s0 * 0.3, cy)],
                             closed=True, color=color))
    elif shape == "star":
        pts = []
        for k in range(10):
            rad = s0 * 0.5 if k % 2 == 0 else s0 * 0.21
            ang = math.pi / 2 + k * math.pi / 5
            pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
        ax.add_patch(Polygon(pts, closed=True, color=color))
    elif shape == "dash":
        ax.add_patch(Rectangle((cx - s0 * 0.38, cy - s0 * 0.08), s0 * 0.76, s0 * 0.16, color=color))
    else:
        ax.add_patch(Arc((cx, cy), s0 * 0.92, s0 * 0.92, theta1=0, theta2=360, color=color, linewidth=sw))
        if shape == "dot" and fill:
            ax.add_patch(Arc((cx, cy), s0 * 0.55, s0 * 0.55, theta1=0, theta2=360, color=fill, linewidth=max(sw, s0 * 0.25)))
        if shape == "check":
            pts = [(cx - s0 * 0.23, cy + s0 * 0.02), (cx - s0 * 0.07, cy - s0 * 0.16), (cx + s0 * 0.23, cy + s0 * 0.16)]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, linewidth=sw * 1.3)
        elif shape == "cross":
            ax.plot([cx - s0 * 0.18, cx + s0 * 0.18], [cy - s0 * 0.18, cy + s0 * 0.18], color=color, linewidth=sw * 1.3)
            ax.plot([cx + s0 * 0.18, cx - s0 * 0.18], [cy - s0 * 0.18, cy + s0 * 0.18], color=color, linewidth=sw * 1.3)
    return _save(fig, ctl)


def make(kind: str):
    """Renderer for an extra simple chart kind, or None when the name isn't ours."""
    return {
        "simple_scatter": render_scatter,
        "simple_gauge": render_gauge,
        "simple_sparkline": render_sparkline,
        "simple_column": render_column,
        "simple_area": render_line,
        "simple_cost_band": render_cost_band,
        "simple_quartile_bar": render_quartile_bar,
        "simple_distribution": render_distribution,
        "simple_icon_badge": render_icon_badge,
    }.get(kind)
