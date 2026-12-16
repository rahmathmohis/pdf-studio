"""Simple charts for any report: simple_bar, simple_hbar, simple_line, simple_pie.

The query returns the label in the first column and one or more numeric series in the others.
Everything else is read from the chart row's CHRT_CNTRLS JSON (all optional):
  title, x_label, y_label, colors (list), show_values (bool), legend (bool), grid (bool), prefix, suffix, decimals
The Studio's chart builder writes these; nobody has to type them.
"""
from __future__ import annotations

import io
import json
from typing import Any

from matplotlib.figure import Figure

from pdfreport.charts import params, parts
from pdfreport.charts.spec import ChartSpec
from pdfreport.errors import RowError

PALETTE = ["#2563eb", "#0f766e", "#f59e0b", "#7c3aed", "#dc2626", "#0891b2", "#65a30d", "#db2777"]
INK, MUTED, GRID = "#1f2937", "#6b7280", "#e5e7eb"


def _controls(spec: ChartSpec) -> dict:
    """CHRT_CNTRLS written by the chart builder: JSON (true/false allowed); an empty cell means defaults."""
    raw = str(spec.meta.get("CHRT_CNTRLS") or "").strip()
    if not raw:
        return {}
    try:
        found = json.loads(raw)
    except ValueError:
        raise RowError(f"{spec.where}: column CHRT_CNTRLS is not valid JSON: {raw[:80]!r}") from None
    if not isinstance(found, dict):
        raise RowError(f"{spec.where}: column CHRT_CNTRLS must be a JSON object")
    return found


def _number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _fmt(ctl: dict, v: float) -> str:
    if v != v:
        return ""
    d = int(ctl.get("decimals", 0 if abs(v) >= 100 else 1 if v != int(v) else 0))
    return f"{ctl.get('prefix', '')}{v:,.{d}f}{ctl.get('suffix', '')}"


def _data(spec: ChartSpec) -> tuple[list[str], list[list[float]], list[str]]:
    rows = params.run_query(spec, "QRY_TXT", spec.primary_sql)
    if not rows:
        return [], [], []
    width = len(rows[0])
    if width < 2:
        raise RowError(f"{spec.where}: the chart query must return a label column and at least one number column")
    labels = ["" if r[0] is None else str(r[0]) for r in rows]
    series = [[_number(r[i]) for r in rows] for i in range(1, width)]
    return labels, series, [f"Series {i}" for i in range(1, width)]


def render(spec: ChartSpec, kind: str) -> bytes | None:
    labels, series, names = _data(spec)
    if not labels:
        return None
    ctl = _controls(spec)
    colors = [c for c in ctl.get("colors", []) if c] or PALETTE
    w_in, h_in = max(spec.width_pt, 80) / 72, max(spec.height_pt, 60) / 72
    fig = Figure(figsize=(w_in, h_in), facecolor="white")
    ax = fig.add_subplot(111)
    n = len(series)
    if kind == "simple_pie":
        vals = [max(v, 0) for v in series[0]]
        if not sum(vals):
            return None
        # CHRT_CNTRLS: hole (0 = full pie, 0.42 = the classic donut), percent (slice labels as %),
        # label_min_frac (skip percentage labels on slices smaller than this fraction).
        hole = _number(ctl.get("hole") if ctl.get("hole") not in (None, "") else 0.42)
        hole = max(0.0, min(0.95, hole))
        label_min = _number(ctl.get("label_min_frac") or 0.02)
        fmt_pct = lambda p: f"{p * 100:.1f}%" if p >= label_min else ""
        out = ax.pie(vals, colors=[colors[i % len(colors)] for i in range(len(vals))], startangle=90, counterclock=False,
                     wedgeprops={"width": 1.0 - hole, "edgecolor": "white"},
                     autopct=(lambda p: fmt_pct(p)) if ctl.get("percent") else None, pctdistance=0.78)
        wedges = out[0]
        ax.legend(wedges, [f"{l}  {_fmt(ctl, v)}" for l, v in zip(labels, series[0])], loc="center left", bbox_to_anchor=(1.0, 0.5),
                  frameon=False, fontsize=8, labelcolor=INK)
        ax.set_aspect("equal")
    else:
        idx = range(len(labels))
        if kind == "simple_line":
            for s, vals in enumerate(series):
                ax.plot(list(idx), vals, color=colors[s % len(colors)], linewidth=2.2, marker="o", markersize=4)
                if ctl.get("fill", n == 1):
                    ax.fill_between(list(idx), vals, color=colors[s % len(colors)], alpha=.12)
        else:
            bw = 0.8 / n
            for s, vals in enumerate(series):
                pos = [i - 0.4 + bw * (s + .5) for i in idx]
                bars = (ax.barh if kind == "simple_hbar" else ax.bar)(pos, vals, bw * .92, color=colors[s % len(colors)])
                if ctl.get("show_values", True):
                    ax.bar_label(bars, labels=[_fmt(ctl, v) for v in vals], fontsize=7, color=INK, padding=2)
        ticks = list(idx)
        if kind == "simple_hbar":
            ax.set_yticks(ticks, labels, fontsize=8, color=INK); ax.invert_yaxis()
        else:
            ax.set_xticks(ticks, labels, fontsize=8, color=INK, rotation=0 if max(map(len, labels)) < 9 or len(labels) < 6 else 30,
                          ha="center" if len(labels) < 6 else "right")
        if ctl.get("grid", True):
            ax.grid(axis="x" if kind == "simple_hbar" else "y", color=GRID, linewidth=.8); ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID)
        ax.tick_params(colors=MUTED, labelsize=8, length=0)
        horizontal = kind == "simple_hbar"
        if ctl.get("x_label"):
            (ax.set_ylabel if horizontal else ax.set_xlabel)(ctl["x_label"], fontsize=8, color=MUTED)
        if ctl.get("y_label"):
            (ax.set_xlabel if horizontal else ax.set_ylabel)(ctl["y_label"], fontsize=8, color=MUTED)
        if n > 1 and ctl.get("legend", True):
            heads = ctl.get("series") or names
            ax.legend([heads[i] if i < len(heads) else names[i] for i in range(n)], frameon=False, fontsize=8, labelcolor=INK, loc="lower right", bbox_to_anchor=(1, 1), ncol=n)
    if ctl.get("title"):
        fig.suptitle(ctl["title"], x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.90 if ctl.get("title") else 0.96))
    buf = io.BytesIO()
    parts.note(fig, 170)
    fig.savefig(buf, format="png", dpi=170, facecolor="white")
    return buf.getvalue()


def make(kind: str):
    return lambda spec: render(spec, kind)
