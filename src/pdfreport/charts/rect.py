"""rect_graph: equal-width coloured boxes for cost ranges with a diamond and a star marker."""
from __future__ import annotations

import io

from matplotlib import patches
from matplotlib.figure import Figure

from pdfreport.charts import params, parts
from pdfreport.charts.spec import ChartSpec
from pdfreport.charts.text import font_for, parse_styled
from pdfreport.errors import RowError

DEFAULT_FILLS = ["#4CAF50", "#6E6E6E", "#F44336", "#FF9800", "#9C27B0", "#2196F3", "#795548"]
FIGURE_HEIGHT = 2        # inches
Y_TOP = 1.8              # y range of the axes, boxes stand between BOX_LOW and BOX_HIGH
BOX_LOW, BOX_HIGH = 0.3, 1.3


def render(spec: ChartSpec) -> bytes | None:
    """Draw the cost-range chart and return PNG bytes, or None when the thresholds are missing or not positive."""
    rows = params.run_query(spec, "QRY_TXT", spec.primary_sql)
    if not rows or len(rows[0]) < 2:
        return None
    first, second = rows[0][0], rows[0][1]
    if first is None or first <= 0 or second is None or second <= 0:
        return None            # the chart would divide by zero; legacy shows no image
    thresholds = sorted(float(v) for v in rows[0] if v is not None)
    avg_cost, base_cost = _marker_values(spec)

    ctl = params.controls(spec)
    boxes = len(thresholds) + 1
    fills, text_colors = _colors(spec, boxes)
    captions = [c.strip() for c in params.text(spec, "ZONE_LABELS").split(",")]
    if len(captions) != boxes:
        raise RowError(f"{spec.where}: column ZONE_LABELS has {len(captions)} entries but the data gives {boxes} boxes")
    diamond, star = ctl.get("diamond_size", 30), ctl.get("star_size", 52)

    fig = Figure(figsize=(ctl.get("figure_width", 14), FIGURE_HEIGHT))
    ax = fig.add_subplot(111)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

    total = thresholds[-1] * 1.2
    width = total / boxes
    _draw_boxes(ax, fills, width)
    _range_labels(ax, thresholds, text_colors, width, ctl.get("value_font_size") or 32)
    _captions(ax, captions, width, ctl.get("label_font_size") or (28 if boxes == 3 else 26))

    def position(value: float) -> float:
        """x position of a cost value: linear inside its box, the last box ends at 1.5 x its start."""
        for i in range(boxes):
            if i == 0 and value <= thresholds[0]:
                return value / thresholds[0] * width
            if i == boxes - 1 and value >= thresholds[-1]:
                return i * width + min((value - thresholds[-1]) / (thresholds[-1] * 1.5 - thresholds[-1]), 1.0) * width
            if 0 < i < boxes - 1 and thresholds[i - 1] <= value <= thresholds[i]:
                return i * width + (value - thresholds[i - 1]) / (thresholds[i] - thresholds[i - 1]) * width
        return (boxes - 1) * width + width * 0.9

    # marker sizes are in points, the y axis spans Y_TOP units over the figure height; shift so the tips meet y=BOX_LOW
    points_per_unit = fig.get_figheight() * 72 / Y_TOP
    diamond_y = BOX_LOW - diamond * (0.5 ** 0.5 - 5 / 30) / points_per_unit
    star_y = BOX_LOW - star * (0.5 - 6 / 52) / points_per_unit
    ax.plot(position(avg_cost), diamond_y, marker="d", color="#0000FF", markersize=diamond, markeredgewidth=0, clip_on=False)
    ax.plot(position(base_cost), star_y, marker="*", color="#6495ED", markersize=star, markeredgewidth=0, clip_on=False)

    ax.axis("off")
    margin = width * 0.2 * 1.1
    ax.set_xlim(-margin, total + margin)
    ax.set_ylim(0, Y_TOP)
    buf = io.BytesIO()
    parts.note(fig, 85, tight=True)
    fig.savefig(buf, format="png", dpi=85, bbox_inches="tight", pad_inches=0, facecolor=fig.get_facecolor())
    return buf.getvalue()


def _marker_values(spec: ChartSpec) -> tuple[float, float]:
    """(your average cost, provider base average cost) from the secondary query; (0, 0) without a row."""
    if not spec.secondary_sql.strip():
        return 0.0, 0.0
    rows = params.run_query(spec, "QRY_TXT_SCNDRY", spec.secondary_sql)
    if not rows:
        return 0.0, 0.0
    if len(rows[0]) < 2:
        raise RowError(f"{spec.where}: QRY_TXT_SCNDRY must return two columns (average cost, base average cost)")
    return tuple(0.0 if v is None else float(v) for v in rows[0][:2])


def _colors(spec: ChartSpec, boxes: int) -> tuple[list[str], list[str]]:
    """Box fills and range-text colours from COLORS: 2n entries = fills + text, n = fills + white text."""
    raw = params.text(spec, "COLORS")
    items = raw.split(",") if raw and raw.lower() not in ("none", "null") else []
    if len(items) >= boxes * 2:
        return items[:boxes], items[boxes:boxes * 2]
    if len(items) >= boxes:
        return items[:boxes], ["white"] * boxes
    if boxes > len(DEFAULT_FILLS):
        raise RowError(f"{spec.where}: column COLORS needs at least {boxes} colours for {boxes} boxes")
    return DEFAULT_FILLS[:boxes], ["white"] * boxes


def _draw_boxes(ax, fills: list[str], width: float) -> None:
    """The boxes side by side; the first and last one end in a triangular tip."""
    n = len(fills)
    tip = width * 0.1
    for i, fill in enumerate(fills):
        x = i * width
        ax.add_patch(patches.Rectangle((x, BOX_LOW), width, 1, fill=True, edgecolor="none", linewidth=0, facecolor=fill))
        if i == 0:
            points = [(x, BOX_LOW), (x - tip, 0.8), (x, BOX_HIGH)]
        elif i == n - 1:
            points = [(x + width, BOX_LOW), (x + width + tip, 0.8), (x + width, BOX_HIGH)]
        else:
            continue
        ax.add_patch(patches.Polygon(points, closed=True, fill=True, edgecolor="none", linewidth=0, facecolor=fill))


def _range_labels(ax, thresholds: list[float], colors: list[str], width: float, size: int) -> None:
    """Text inside the boxes: 'Less than', 'a to b' (dollar signs escaped for mathtext) and 'More than'."""
    n = len(thresholds) + 1
    for i in range(n):
        if i == 0:
            label, x, ha = f"Less than ${int(thresholds[0]):,}   ", width - 0.02, "right"
        elif i == n - 1:
            label, x, ha = f"   More than ${int(thresholds[-1]):,}", i * width + 0.02, "left"
        else:
            label, x, ha = f"\\${int(thresholds[i - 1]):,} to \\${int(thresholds[i]):,}", i * width + width / 2, "center"
        ax.text(x, 0.8, label, ha=ha, va="center", color=colors[i], fontsize=size, fontweight="bold",
                fontstyle="normal", fontfamily=font_for(label))


def _captions(ax, captions: list[str], width: float, size: int) -> None:
    """Black captions above the boxes. Four boxes are centred; otherwise the outer ones lean outwards."""
    n = len(captions)
    for i, caption in enumerate(captions):
        s = parse_styled(caption)
        text, x, ha = s.text, i * width + width / 2, "center"
        if n != 4:
            if i == 0:
                text, x, ha = f"{s.text}    ", width - 0.001, "right"
            elif i == n - 1:
                x, ha = i * width + 0.001, "left"
            else:
                text = f"    {s.text}"
        ax.text(x, 1.5, text, ha=ha, va="center", color="black", fontsize=size, fontweight=s.weight,
                fontstyle=s.style, fontfamily=s.family)
