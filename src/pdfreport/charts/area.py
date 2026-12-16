"""area_graph: a cost line over three coloured zones with a legend panel on the right."""
from __future__ import annotations

import ast
import io
import math
from dataclasses import dataclass

from matplotlib import patches
from matplotlib.figure import Figure

from pdfreport.charts import params, parts
from pdfreport.charts.spec import ChartSpec
from pdfreport.charts.text import font_for
from pdfreport.errors import RowError

ZONES = 3
GRAPH_SHARE = 5.625 / (5.625 + 4.375)     # width of the plot area against the legend panel
LEGEND_Y = (-2.860, -3.960, -5.060)       # vertical slots of the three zone swatches in the legend axes
HEADROOM = 1.15                           # the top zone ends 15 % above the highest data value


@dataclass(frozen=True)
class LabelBox:
    """One entry of THRSHLD_VAL_LBL_PARAMS: font and box style of a value label."""
    size: int
    weight: str
    boxstyle: str
    pad: float
    face: str
    edge: str
    width: float

    def bbox(self, edge: str | None = None, pad_scale: float = 0.8) -> dict:
        return dict(boxstyle=f"{self.boxstyle},pad={self.pad * pad_scale}", facecolor=self.face,
                    edgecolor=edge or self.edge, linewidth=self.width)


def render(spec: ChartSpec) -> bytes | None:
    """Draw the area chart for `spec` and return PNG bytes, or None when the data query is empty."""
    rows = params.run_query(spec, "QRY_TXT", spec.primary_sql)
    if not rows:
        return None
    values = [float(r[1]) for r in rows]
    x_labels = [str(r[0]) for r in rows] if isinstance(rows[0][0], str) else [str(i) for i in range(len(rows))]
    thresholds = _thresholds(spec, max(values))

    colors = [c.strip() for c in params.text(spec, "COLORS").split(",")]
    zone_labels = [c.strip() for c in params.text(spec, "ZONE_LABELS").split(",")]
    if len(colors) < ZONES or len(zone_labels) < ZONES:
        raise RowError(f"{spec.where}: columns COLORS and ZONE_LABELS need {ZONES} comma-separated entries each")
    line = params.fields(spec, "AREA_LN_PARAMS", 4)
    line_color = line[0]
    line_width = params.to_float(spec, "AREA_LN_PARAMS", line[1], "line width")
    marker = line[2]
    marker_size = params.to_float(spec, "AREA_LN_PARAMS", line[3], "marker size")
    boxes = _label_boxes(spec)
    border_colors = [b.edge for b in boxes]
    size = params.to_int(spec, "TICK_LABL_SIZE", params.text(spec, "TICK_LABL_SIZE"), "value")

    bg = params.text(spec, "IMG_BG_CLR")
    fig = Figure(figsize=(params.number(spec, "IMG_WIDTH"), params.number(spec, "IMG_HEIGHT")))
    fig.patch.set_facecolor(bg)
    left, right = params.number(spec, "SUBPLOT_LEFT"), params.number(spec, "SUBPLOT_RIGHT")
    top, bottom = params.number(spec, "SUBPLOT_TOP"), params.number(spec, "SUBPLOT_BOTTOM")
    graph_bottom = bottom + 0.015
    ax = fig.add_axes([left + 0.01, graph_bottom, GRAPH_SHARE * (right - left), top - graph_bottom + 0.02])
    legend = fig.add_axes([left + GRAPH_SHARE * (right - left) + 0.02, bottom - 0.053,
                           (1 - GRAPH_SHARE) * (right - left) - 0.02, (top - bottom) + 0.173])
    legend.axis("off")
    legend.set_xlim(0, 1)
    legend.set_ylim(-5.55, 1.3)

    for i in range(ZONES):
        ax.axhspan(0 if i == 0 else thresholds[i - 1], thresholds[i], alpha=1.0, color=colors[i], zorder=1)
    _threshold_lines(spec, ax, thresholds, boxes, border_colors, len(values))
    ax.plot(list(range(len(values))), values, color=line_color, linewidth=line_width, marker=marker,
            markersize=marker_size, markerfacecolor=line_color, markeredgecolor=line_color, markeredgewidth=2,
            clip_on=False, zorder=4)
    _value_labels(ax, values, thresholds, boxes[3])

    ax.set_xlim(0, len(values) - 1)
    ax.set_ylim(0, max(thresholds))
    step = max(thresholds) / 5
    ticks = [int(i * step) for i in range(6)]
    ax.set_yticks([float(t) for t in ticks])
    ax.set_yticklabels([f"${t:,}" for t in ticks], fontsize=size - 1)
    for label in ax.yaxis.get_ticklabels():
        label.set_zorder(30)
    ax.yaxis.set_zorder(30)
    ax.tick_params(axis="y", zorder=30)
    ax.set_xticks(list(range(len(values))))
    ax.set_xticklabels([""] * len(values))
    ax.tick_params(axis="x", pad=2, length=0)
    _x_captions(ax, x_labels, size)
    ax.set_xlabel("")
    ax.grid(False)
    _spines(spec, ax)
    _y_caption(spec, fig)
    _legend(spec, legend, colors, zone_labels, border_colors, line_color, marker)

    fig.patch.set_edgecolor("#D3D3D3")
    fig.patch.set_linewidth(1.5)
    buf = io.BytesIO()
    parts.note(fig, 85)
    fig.savefig(buf, format="png", dpi=85, facecolor=fig.get_facecolor())
    return buf.getvalue()


def _thresholds(spec: ChartSpec, top_value: float) -> list[float]:
    """Zone limits [low, high, top]: from the cost_zones and max_y_limit queries, topped up above the data."""
    low = high = 0.0
    top = None
    if spec.secondary_sql.strip():
        try:
            queries = ast.literal_eval(spec.secondary_sql)
        except (ValueError, SyntaxError):
            raise RowError(f"{spec.where}: QRY_TXT_SCNDRY is not a python dict literal") from None
        if not isinstance(queries, dict):
            raise RowError(f"{spec.where}: QRY_TXT_SCNDRY must be a dict of queries")
        if queries.get("cost_zones"):
            found = params.run_query(spec, "QRY_TXT_SCNDRY[cost_zones]", queries["cost_zones"])
            if found and len(found[0]) >= 2 and found[0][0] is not None and found[0][1] is not None:
                low, high = float(found[0][0]), float(found[0][1])
        if queries.get("max_y_limit"):
            found = params.run_query(spec, "QRY_TXT_SCNDRY[max_y_limit]", queries["max_y_limit"])
            if found and found[0][0] is not None:
                top = float(found[0][0])
    if top is None:
        top = high * 4
    return [low, high, max(top, top_value * HEADROOM)]


def _label_boxes(spec: ChartSpec) -> list[LabelBox]:
    """THRSHLD_VAL_LBL_PARAMS: [baseline colour entry, lower threshold, upper threshold, data points]."""
    column = "THRSHLD_VAL_LBL_PARAMS"
    entries = params.literal(spec, column, (list, tuple))
    if len(entries) < 4:
        raise RowError(f"{spec.where}: column {column} needs 4 entries, got {len(entries)}")
    boxes = []
    for entry in entries:
        p = str(entry).split(",")
        if len(p) < 7:
            raise RowError(f"{spec.where}: column {column} entry {entry!r} needs 7 comma-separated fields")
        boxes.append(LabelBox(params.to_int(spec, column, p[0], "font size"), p[1], p[2],
                              params.to_float(spec, column, p[3], "pad"), p[4], p[5],
                              params.to_float(spec, column, p[6], "line width")))
    return boxes


def _threshold_lines(spec, ax, thresholds, boxes, border_colors, n_points) -> None:
    """Zone boundary lines (baseline and the two thresholds) with a boxed value on each threshold."""
    style, width = params.text(spec, "THRSHLD_LN_STYL"), params.number(spec, "THRSHLD_LN_WID")
    fallback = params.text(spec, "THRSHLD_LN_CLR")
    ax.axhline(y=0, color=border_colors[0], linestyle=style, linewidth=width, alpha=1.0, zorder=2)
    for idx, threshold in enumerate(thresholds[:-1]):
        color = border_colors[idx + 1] if idx + 1 < len(border_colors) else fallback
        ax.axhline(y=threshold, color=color, linestyle=style, linewidth=width, alpha=1.0, zorder=2)
        box = boxes[idx + 1]
        edge = border_colors[idx * 2] if idx * 2 < len(border_colors) else box.edge
        ax.annotate(f"{int(threshold):,}", xy=(0.15 / max(n_points - 1, 1), threshold), xycoords=("axes fraction", "data"),
                    xytext=(0, 0), textcoords="offset points", ha="center", va="center", fontsize=box.size,
                    fontweight=box.weight, bbox=box.bbox(edge), zorder=5)


def _value_labels(ax, values, thresholds, box: LabelBox) -> None:
    """A boxed value next to every point; the position avoids the threshold lines and neighbouring points."""
    top = max(thresholds)
    spread = top - min(thresholds)
    proximity = 0.15 * spread
    for i, value in enumerate(values):
        above = min((value - t for t in thresholds if value - t >= 0), default=math.inf)
        below = min((t - value for t in thresholds if value - t < 0), default=math.inf)
        offset_x, offset_y, va, ha, arrow = 0, 14, "bottom", "center", False
        if above < proximity or below < proximity:
            offset_x, offset_y, va, ha = -12, 0, "center", "right"
        elif value > top * 0.85:
            offset_y, va = -20, "top"
        if 0 < i < len(values) - 1:
            valley = value < values[i - 1] and value < values[i + 1]
            if (valley or value > top * 0.85) and value > 0.08 * top:
                offset_y, va = -14, "top"
            else:
                offset_y, va = 14, "bottom"
            offset_x, ha = 0, "center"
        if i == 0 and len(values) > 1:
            offset_x, offset_y, ha, va, arrow = _first_slot(value, thresholds)
        if i == len(values) - 1:
            offset_x, ha = -25, "right"
        ax.annotate(f"{math.floor(value + 0.5):,}", xy=(i, value), xytext=(offset_x, offset_y), textcoords="offset points",
                    ha=ha, va=va, fontsize=box.size, fontweight=box.weight, bbox=box.bbox(),
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2, shrinkB=6) if arrow else None, zorder=10)


def _first_slot(value: float, thresholds: list[float]) -> tuple:
    """Place the first label above, below or right of its point, whichever clears the threshold boxes.

    Returns (offset_x, offset_y, ha, va, use_arrow); heights are fractions of the y axis.
    """
    top = max(thresholds)
    frac = value / top
    height, offset, gap = 0.085, 0.06, 0.01
    bands = [(t / top - height / 2, t / top + height / 2) for t in thresholds[:-1]]

    def free(lo: float, hi: float) -> bool:
        return lo >= 0 and hi <= 1 and all(hi + gap <= b_lo or lo - gap >= b_hi for b_lo, b_hi in bands)

    if free(frac + offset, frac + offset + height):
        return 0, 14, "center", "bottom", False
    if free(frac - offset - height, frac - offset):
        return 0, -14, "center", "top", False
    if free(frac - height / 2, frac + height / 2):
        return 12, 0, "left", "center", False
    return 70, 0, "left", "center", True


def _x_captions(ax, labels: list[str], size: int) -> None:
    """Free text under the axis: a label with a line break is drawn as two lines."""
    for x, label in enumerate(labels):
        first, _, second = label.partition("\n")
        ax.text(x, -0.056, first, ha="center", va="top", fontsize=size + 3, fontfamily=font_for(first),
                transform=ax.get_xaxis_transform(), zorder=25)
        if "\n" in label:
            ax.text(x, -0.126, second, ha="center", va="top", fontsize=size + 1, fontfamily=font_for(second),
                    transform=ax.get_xaxis_transform(), zorder=25)


def _spines(spec: ChartSpec, ax) -> None:
    """Visibility and width of the four frame lines; left and bottom are drawn 35 % thicker."""
    for side, name, scale in (("top", "TOP", 1), ("right", "RIGHT", 1), ("left", "LEFT", 1.35), ("bottom", "BOTTOM", 1.35)):
        spine = ax.spines[side]
        spine.set_visible(bool(params.integer(spec, f"{name}_LN")))
        spine.set_linewidth(params.number(spec, f"{name}_LN_WIDTH") * scale)
        spine.set_zorder(100)


def _y_caption(spec: ChartSpec, fig) -> None:
    """The rotated y caption in figure coordinates (YLABLE_PARAM_B: x,y,ha,va,size,rotation,color,weight)."""
    caption = params.text(spec, "YLABEL_B")
    if not caption or not params.text(spec, "YLABLE_PARAM_B"):
        return
    col = "YLABLE_PARAM_B"
    p = params.fields(spec, col, 8)
    fig.text(params.to_float(spec, col, p[0], "x") + 0.010, params.to_float(spec, col, p[1], "y") + 0.03, caption,
             fontsize=params.to_int(spec, col, p[4], "font size") + 1, fontweight=p[7], color=p[6],
             rotation=params.to_int(spec, col, p[5], "rotation"), ha=p[2], va=p[3], fontfamily=font_for(caption))


def _legend(spec, legend, colors, labels, border_colors, line_color, marker) -> None:
    """Right-hand panel: boxed title, the line legend and one swatch per zone (highest zone first)."""
    title = params.text(spec, "TEXT_BOX_TITLE").replace("\\n", "\n")
    if title:
        legend.add_patch(patches.Rectangle((0.04, -0.784), 0.925, 1.360, facecolor="white", edgecolor="#6495ED",
                                           linewidth=1.5, alpha=1.0))
        legend.text(0.5, -0.784 + 1.360 / 2, title, ha="center", va="center", fontsize=18, fontweight="bold",
                    color="black", wrap=True, fontfamily=font_for(title))
    y = -1.760
    legend.plot([0.22, 0.3064], [y, y], color=line_color, linewidth=2.0)
    legend.plot(0.2632, y, marker=marker, markersize=4, markerfacecolor=line_color, markeredgecolor=line_color,
                markeredgewidth=1)
    legend.text(0.335, y, "Your cost performance", ha="left", va="center", fontsize=16, fontweight="normal",
                color="black", fontfamily=font_for("Your cost performance"))
    borders = list(reversed(border_colors[:3] if len(border_colors) >= 3 else colors))
    for i, (color, label) in enumerate(zip(reversed(colors), reversed(labels))):
        legend.add_patch(patches.Rectangle((0.22, LEGEND_Y[i] - 0.1904), 0.0864, 0.3808, facecolor=color,
                                           edgecolor=borders[i], linewidth=2.5, alpha=1.0))
        legend.text(0.335, LEGEND_Y[i], label, ha="left", va="center", fontsize=16, fontweight="normal",
                    color="black", fontfamily=font_for(label))
