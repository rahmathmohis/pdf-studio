"""bar_graph: vertical bars with optional bar numbers, marker symbol, colour bands and text boxes."""
from __future__ import annotations

import ast
import io
import itertools
import math

import matplotlib
import numpy as np
from matplotlib.figure import Figure

from pdfreport.charts import params, parts
from pdfreport.charts.spec import ChartSpec
from pdfreport.charts.text import font_for, parse_styled
from pdfreport.errors import RowError

X_QUERY_LABELS = 7   # the x_axis_query turns a min/max pair into this many range labels


def render(spec: ChartSpec) -> bytes | None:
    """Draw the bar chart for `spec` and return PNG bytes, or None when the data query is empty."""
    rows = params.run_query(spec, "QRY_TXT", spec.primary_sql)
    if not rows:
        return None
    x_values = ["" if r[0] is None else str(r[0]) for r in rows]
    y_values = [float(r[1]) for r in rows]
    extra = _secondary(spec, len(rows))
    if extra["x_labels"]:
        x_values = extra["x_labels"]

    ctl = params.controls(spec)
    width = params.number(spec, "IMG_WIDTH")
    bg = params.text(spec, "IMG_BG_CLR")
    fig = Figure(figsize=(width, params.number(spec, "IMG_HEIGHT")))
    ax = fig.add_subplot(111)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    bar_width = params.number(spec, "BAR_WIDTH")
    spacing = params.number(spec, "BAR_SPACING")
    total = len(rows) * bar_width + (len(rows) - 1) * spacing
    gap = total * params.number(spec, "Y_AXIS_GAP")
    positions = [gap + i * (bar_width + spacing) for i in range(len(rows))]
    bars = ax.bar(positions, y_values, color=_bar_colors(spec, y_values, extra["thresholds"]), width=bar_width,
                  edgecolor=params.text(spec, "BAR_EDGECOLOR"), linewidth=params.number(spec, "BAR_LINEWIDTH"))
    if params.integer(spec, "BAR_NUM_IND"):
        _bar_numbers(spec, ax, bars, y_values)

    ax.set_xlim(-bar_width / 2, positions[-1] + bar_width / 2 + total * params.number(spec, "XLIM_EXT"))
    tick_size = params.pair(spec, "TICK_LABL_SIZE")
    tick_len = params.pair(spec, "TIC_LEN")
    _y_axis(spec, ax, max(y_values), tick_len[0], tick_size[0], ctl)
    pad_x = params.integer(spec, "PADING_X")
    if params.integer(spec, "SHOW_XLABLE"):
        ax.set_xticks(positions)
        ax.set_xticklabels(x_values, visible=bool(params.integer(spec, "XLABLE_VISIBLE")), rotation=0,
                           ha="center", fontfamily=font_for("".join(x_values)))
        ax.tick_params(axis="x", which="both", length=tick_len[1], labelsize=tick_size[1], top=False, bottom=True,
                       labeltop=False, labelbottom=True, pad=pad_x)
    else:
        ax.set_xticks([])
    _x_labels(spec, ax, pad_x)
    _y_labels(spec, ax, ctl.get("y_axis_font"))
    _titles(spec, ax)
    _frame_and_grid(spec, ax)
    _marker_and_value(spec, ax, bars, extra["bar_pos"], extra["symbol"])
    fig.subplots_adjust(bottom=params.number(spec, "SUBPLOT_BOTTOM"), top=params.number(spec, "SUBPLOT_TOP"),
                        left=params.number(spec, "SUBPLOT_LEFT"), right=params.number(spec, "SUBPLOT_RIGHT"))
    buf = io.BytesIO()
    parts.note(fig, 85)
    fig.savefig(buf, format="png", dpi=85, facecolor=fig.get_facecolor())
    return buf.getvalue()


def _secondary(spec: ChartSpec, n_rows: int) -> dict:
    """Run the queries of the QRY_TXT_SCNDRY dict: colour thresholds, marked bar, x range labels."""
    out = {"thresholds": [], "bar_pos": params.integer(spec, "SPCFD_BAR_POS"),
           "symbol": bool(params.integer(spec, "THRSHLD_SYMBL_IND")), "x_labels": None}
    if not spec.secondary_sql.strip():
        return out
    try:
        queries = ast.literal_eval(spec.secondary_sql)
    except (ValueError, SyntaxError):
        raise RowError(f"{spec.where}: QRY_TXT_SCNDRY is not a python dict literal") from None
    if not isinstance(queries, dict):
        raise RowError(f"{spec.where}: QRY_TXT_SCNDRY must be a dict of queries")
    if queries.get("color_thresholds"):
        found = params.run_query(spec, "QRY_TXT_SCNDRY[color_thresholds]", queries["color_thresholds"])
        out["thresholds"] = [float(v) for v in found[0]] if found else []
    if queries.get("spcfd_bar_pos"):
        found = params.run_query(spec, "QRY_TXT_SCNDRY[spcfd_bar_pos]", queries["spcfd_bar_pos"])
        if found and found[0][0] is not None:
            out["bar_pos"] = int(found[0][0])
        else:
            out["symbol"] = False
    if queries.get("x_axis_query"):
        found = params.run_query(spec, "QRY_TXT_SCNDRY[x_axis_query]", queries["x_axis_query"])
        if found and len(found[0]) > 1 and found[0][0] is not None and found[0][1] is not None:
            out["x_labels"] = _range_labels(spec, found[0][0], found[0][1], n_rows)
    return out


def _range_labels(spec: ChartSpec, low, high, n_rows: int) -> list[str] | None:
    """Seven price-range labels between low and high; None when they do not match the bar count."""
    try:
        a = float(str(low).replace("$", "").replace(",", "").strip())
        b = float(str(high).replace("$", "").replace(",", "").strip())
    except ValueError:
        raise RowError(f"{spec.where}: QRY_TXT_SCNDRY[x_axis_query] returned non-numeric {low!r}, {high!r}") from None
    step = (b - a) / X_QUERY_LABELS
    points = [a + i * step for i in range(X_QUERY_LABELS)]
    labels = []
    for i, point in enumerate(points):
        if i == 0:
            labels.append(f"Below \n${int(point)}")
        elif i == len(points) - 1:
            labels.append(f"Above \n${int(point)}")
        else:
            labels.append(f"${int(points[i - 1])}-\n${int(point)}")
    return labels if len(labels) == n_rows else None


def _bar_colors(spec: ChartSpec, y_values: list[float], thresholds: list[float]):
    """One colour per bar: COLOR_IND 1 cycles COLORS, 2 picks by threshold band, else viridis."""
    mode = params.integer(spec, "COLOR_IND")
    colors = params.text(spec, "COLORS").split(",")
    if mode == 1:
        cycle = itertools.cycle(colors)
        return [next(cycle) for _ in y_values]
    if mode == 2:
        limits = sorted(thresholds)
        picked = []
        for value in y_values:
            band = next((i for i, limit in enumerate(limits) if value <= limit), len(limits))
            picked.append(colors[min(band, len(colors) - 1)])
        return picked
    return matplotlib.colormaps["viridis"](np.linspace(0, 1, len(y_values)))


def _bar_numbers(spec: ChartSpec, ax, bars, y_values: list[float]) -> None:
    """Write the integer value above every bar (BAR_NUM_PARAM: size,color,weight,ha,va)."""
    size, color, weight, ha, va = params.fields(spec, "BAR_NUM_PARAM", 5)[:5]
    size = params.to_int(spec, "BAR_NUM_PARAM", size, "font size")
    top = max(y_values)
    for bar in bars:
        height = float(bar.get_height())
        ax.text(bar.get_x() + bar.get_width() / 2, height + top * 0.05, str(int(height)),
                ha=ha, va=va, fontsize=size, color=color, fontweight=weight)


def _y_axis(spec: ChartSpec, ax, top_value: float, tick_len, label_size, ctl: dict) -> None:
    """Y limits, ticks and labels. Mode 'nice' picks a 0.2/0.5/1/2 step; otherwise fixed rules by data size."""
    prefix, suffix, conversion = ctl.get("prfx", ""), ctl.get("sufx", ""), ctl.get("conversion", 1)

    def shown(value) -> str:
        return f"{round(value / conversion)}" if conversion != 1 else f"{int(value)}"

    def fixed(ticks, limit) -> None:
        labels = [f"{prefix}{shown(v)}{suffix}" for v in ticks]
        ax.set_yticks(ticks)
        ax.set_yticklabels(labels, fontsize=21, fontfamily=font_for("".join(labels)))
        ax.tick_params(axis="y", which="both", length=tick_len, labelsize=label_size)
        ax.set_ylim(0, limit)

    if ctl.get("y_tick_mode") == "nice" and top_value > 0:
        magnitude = 10 ** math.floor(math.log10(top_value))
        mantissa = top_value / magnitude
        step = magnitude * (0.2 if mantissa < 1.5 else 0.5 if mantissa < 3.5 else 1 if mantissa < 5 else 2)
        ticks = [i * step for i in range(math.ceil(top_value / step - 1e-9) + 1)]
        if top_value > ctl.get("y_top_ratio", 1) * ticks[-1]:
            ticks.append(ticks[-1] + step)          # headroom so bar numbers stay inside the axes
        if ctl.get("num_format") == "$#,##0":
            labels = [f"${math.floor(v / conversion + 0.5):,}" for v in ticks]
        else:
            labels = [f"{prefix}{math.floor(v / conversion + 0.5) if step >= conversion else f'{round(v / conversion, 1):g}'}{suffix}"
                      for v in ticks]
        ax.set_yticks(ticks)
        ax.set_yticklabels(labels)
        ax.tick_params(axis="y", which="both", length=tick_len, labelsize=label_size)
        ax.set_ylim(0, ticks[-1])
    elif top_value <= 1:
        fixed([i * (1 / 5) for i in range(6)], 1)
    elif top_value < 5:
        fixed(list(range(0, 6)), 5)
    else:
        limit = math.ceil(top_value / 10) * 10
        fixed(list(range(0, limit + 1, limit // 5)), limit)
    if ctl.get("y_axis_font"):
        for label in ax.get_yticklabels():
            label.set_fontfamily(ctl["y_axis_font"])


def _x_labels(spec: ChartSpec, ax, pad_x: int) -> None:
    """X caption: text-box mode when XLABEL_R is set (left part(s) plus right text), else a plain x label."""
    left = params.text(spec, "XLABEL_L")
    right = params.text(spec, "XLABEL_R")
    raw_l = params.text(spec, "XLABLE_PARAM_L")
    param_l = raw_l.split("); ax.set_xticklabels(") if "); ax.set_xticklabels(" in raw_l else raw_l.split(",")

    def box(p):
        return dict(facecolor=p[7].strip() if len(p) > 7 else "white", edgecolor="none", pad=3)

    def put(column, p, label):
        if len(p) < 6:
            raise RowError(f"{spec.where}: column {column} needs 6 comma-separated fields, got {len(p)}")
        s = parse_styled(label)
        ax.text(params.to_float(spec, column, p[0], "x"), params.to_float(spec, column, p[1], "y"), s.text,
                color=p[5], ha=p[2], fontsize=params.to_float(spec, column, p[4], "font size"),
                fontweight=s.weight, fontstyle=s.style, fontfamily=s.family, bbox=box(p), transform=ax.transAxes)

    if right:
        if params.integer(spec, "SPLIT_IND"):
            parts = left.split(" ")
            if len(parts) < 2:
                raise RowError(f"{spec.where}: column XLABEL_L must hold two words when SPLIT_IND is set, got {left!r}")
            put("XLABLE_PARAM_L", param_l, parts[0])
            put("XLABLE_PARAM_L_2", params.fields(spec, "XLABLE_PARAM_L_2", 6), parts[1])
        else:
            put("XLABLE_PARAM_L", param_l, left)
        put("XLABLE_PARAM_R", params.fields(spec, "XLABLE_PARAM_R", 6), right)
    else:
        if len(param_l) < 5:
            raise RowError(f"{spec.where}: column XLABLE_PARAM_L needs 5 comma-separated fields, got {len(param_l)}")
        s = parse_styled(left)
        ax.set_xlabel(s.text, fontsize=params.to_float(spec, "XLABLE_PARAM_L", param_l[4], "font size"), labelpad=pad_x,
                      fontweight=s.weight, fontstyle=s.style, fontfamily=s.family)


def _y_labels(spec: ChartSpec, ax, y_font: str | None) -> None:
    """Y caption: two free-placed texts when YLABEL_T is set, else a normal y label."""
    bottom = params.text(spec, "YLABEL_B")
    top = params.text(spec, "YLABEL_T")
    if top:
        for caption, column in ((bottom, "YLABLE_PARAM_B"), (top, "YLABLE_PARAM_T")):
            p = params.fields(spec, column, 8)
            ax.text(params.to_float(spec, column, p[0], "x"), params.to_float(spec, column, p[1], "y"), caption,
                    ha=p[2], color=p[6], va=p[3], fontsize=params.to_float(spec, column, p[4], "font size"),
                    rotation=params.rotation(spec, column, p[5]), fontweight=p[7],
                    fontfamily=y_font or font_for(caption), transform=ax.transAxes)
    else:
        p = params.fields(spec, "YLABLE_PARAM_B", 8)
        ax.set_ylabel(bottom, fontsize=params.to_float(spec, "YLABLE_PARAM_B", p[4], "font size"), fontweight=p[7],
                      color=p[6], labelpad=params.integer(spec, "PADING_Y"), fontfamily=y_font or font_for(bottom))


def _titles(spec: ChartSpec, ax) -> None:
    """Draw the TITLE lines at the positions of TITTLE_PARAM (x,y,color,size,weight,ha,va,opacity)."""
    if not params.text(spec, "TITLE").strip():
        return
    titles = params.literal(spec, "TITLE", (list, tuple))
    layout = params.literal(spec, "TITTLE_PARAM", (list, tuple))
    for i, title in enumerate(titles):
        if not title:
            continue
        if i >= len(layout) or len(layout[i]) != 8:
            raise RowError(f"{spec.where}: column TITTLE_PARAM entry {i + 1} must have 8 fields for TITLE entry {i + 1}")
        x, y, color, size, weight, ha, va, opacity = layout[i]
        x = params.to_float(spec, "TITTLE_PARAM", x, "x")
        y = params.to_float(spec, "TITTLE_PARAM", y, "y")
        size = params.to_int(spec, "TITTLE_PARAM", size, "size")
        opacity = params.to_float(spec, "TITTLE_PARAM", opacity, "opacity")
        s = parse_styled(title)
        ax.text(x, y, s.text, color=color, fontsize=size, weight=weight, fontstyle=s.style, ha=ha, va=va,
                alpha=opacity, fontfamily=s.family, transform=ax.transAxes)
        if s.underline:        # matplotlib has no underline: draw a short line under the text
            ax.plot([x, x + len(s.text) * size * 0.0006], [y - 0.02, y - 0.02], color=color, linewidth=1.5,
                    alpha=opacity, transform=ax.transAxes)


def _frame_and_grid(spec: ChartSpec, ax) -> None:
    """Spines (visibility and width) and horizontal grid lines."""
    for side, name in (("top", "TOP_LN"), ("right", "RIGHT_LN"), ("left", "LEFT_LN"), ("bottom", "BOTTOM_LN")):
        ax.spines[side].set_visible(params.integer(spec, name))
    for side, name in (("top", "TOP_LN_WIDTH"), ("right", "RIGHT_LN_WIDTH"), ("left", "LEFT_LN_WIDTH"),
                       ("bottom", "BOTTOM_LN_WIDTH")):
        ax.spines[side].set_linewidth(params.integer(spec, name))
    if params.integer(spec, "GRD_LN_IND"):
        ax.grid(axis="y", linestyle=params.text(spec, "GRD_LN_STYL"), linewidth=params.number(spec, "GRD_LN_WIDTH"),
                color=params.text(spec, "GRD_LN_CLR"), alpha=params.number(spec, "GRD_LN_TRNSPRCY"), zorder=0)
        ax.set_axisbelow(True)


def _marker_and_value(spec: ChartSpec, ax, bars, position: int, symbol: bool) -> None:
    """Recolour the marked bar, put a symbol on top of it and optionally its percentage label."""
    recolor = params.integer(spec, "BAR_CLR_IND")
    show_value = params.integer(spec, "THRSHLD_VAL_IND")
    if not (recolor or symbol or show_value):
        return
    if not -len(bars) <= position < len(bars):
        raise RowError(f"{spec.where}: column SPCFD_BAR_POS is {position} but the chart has {len(bars)} bars")
    bar = bars[position]
    if recolor:
        bar.set_color(params.text(spec, "BAR_CLR"))
    centre, height = bar.get_x() + bar.get_width() / 2, float(bar.get_height())
    if symbol:
        ax.scatter(centre, height, color=params.text(spec, "THRSHLD_SYMBL_CLR"), marker=params.text(spec, "THRSHLD_SYMBL"),
                   s=params.integer(spec, "THRSHLD_SYMBL_SIZE"), clip_on=False)
    if show_value:
        p = params.fields(spec, "THRSHLD_PARAMS", 7)
        col = "THRSHLD_PARAMS"
        ax.annotate(f"{height:.2f}" + "%", xy=(centre, height),
                    xytext=(params.to_int(spec, col, p[0], "dx"), params.to_int(spec, col, p[1], "dy")),
                    textcoords="offset points", ha=p[2], va=p[3], color=p[4],
                    fontsize=params.to_int(spec, col, p[5], "font size"), fontweight=p[6])
