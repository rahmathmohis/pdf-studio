"""hrzntl_graph: the small two-bar percentile chart placed in table cells."""
from __future__ import annotations

import io
from dataclasses import dataclass

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from pdfreport.charts import params, parts
from pdfreport.charts.spec import ChartSpec
from pdfreport.charts.text import font_for
from pdfreport.errors import RowError

CONTRACT_PAGES = ("eoc_pdf_interim_cntrct_lvl_page", "eoc_pdf_infrmtnl_cntrct_lvl_page")
AVERAGE_PAGES = ("provider_org_summary_page", "quality_metrics_section", "quality_metrics_infrmtnl_section")
COST_PAGES = ("epsd_cost_dtls", "epsd_cost_dtls_infrmtnl")
QUALITY_PAGES = ("quality_metrics_section", "quality_metrics_infrmtnl_section")
QUARTILE_STEPS = (0.0, 0.25, 0.50, 0.75, 1.0)
DEFAULT_CELL_PARAMS = {"lbl_min_pct": 13, "lbl_out_gap": 5, "lbl_in_gap": 8}   # percent, see IMG_CLMNS_PARAMS


@dataclass(frozen=True)
class Settings:
    """Everything the drawing needs from the metadata row, the cell parameters and the page."""
    colors: list[str]
    size: tuple[float, float]
    background: str
    grid: bool
    grid_style: str
    grid_color: str
    grid_span: list
    pad_x: float
    tick_len: float
    bar_height: float
    bar_y: list
    label_va: str
    font_size: float
    tick_size: float | None
    xlim_ext: float | None
    margins: dict | None
    indicators: list
    second_bar: int
    bar_labels: int
    axis_labels: int
    symbols: int
    prefix: str
    suffix: str
    decimals: int
    axis_ha: str
    label_gap: float
    label_min: float
    label_out: float
    label_in: float
    average: bool
    cost_page: bool


def render(spec: ChartSpec) -> bytes | None:
    """Draw the table-cell chart and return PNG bytes."""
    texts = spec.cell_text or ("", "")
    average = (spec.sub_area.lower() in CONTRACT_PAGES and spec.page_sub_area.lower() in AVERAGE_PAGES
               and _is_average_metric(*texts))
    settings = _settings(spec, average)
    bars, percentiles, missing = _values(spec, {"clm_data_1": texts[0]}, average)
    labels = _tick_labels(settings, percentiles)
    return _draw(settings, bars, percentiles, labels, missing)


def _is_average_metric(first: str | None, second: str | None) -> bool:
    """True for 'Average ...' metrics: decided by the last description segment, else by the metric name."""
    description = str(second or "").split("|||SPLIT|||")[-1].strip().lower()
    return description.startswith("average") if description else "average" in str(first or "").lower()


def _settings(spec: ChartSpec, average: bool) -> Settings:
    """Read and check the metadata cells of the chart."""
    ctl = params.controls(spec)
    for key in ("vrtcl_ln_indicators", "bar_indctr", "show_bar_labels", "show_axis_labels", "show_symbols"):
        if key not in ctl:
            raise RowError(f"{spec.where}: column CHRT_CNTRLS has no key {key!r}")
    raw_colors = params.text(spec, "COLORS")
    if "," not in raw_colors:
        raise RowError(f"{spec.where}: column COLORS needs at least 4 comma-separated colours, got {raw_colors!r}")
    colors = [c.strip() for c in raw_colors.split(",")]
    if len(colors) < 4:
        raise RowError(f"{spec.where}: column COLORS needs 4 colours (track, your bar, base bar, label), got {len(colors)}")
    grid = bool(params.integer(spec, "GRD_LN_IND"))
    grid_span = params.pair(spec, "VRTCL_LN_PARAM") if grid else []
    bar_y = params.pair(spec, "HRZNTL_BAR_Y_AXIS")
    cell = {**DEFAULT_CELL_PARAMS, **spec.cell_params}
    margins = {k: params.optional_number(spec, f"SUBPLOT_{k.upper()}") for k in ("left", "right", "top", "bottom")}
    size_text = params.text(spec, "BAR_NUM_PARAM").strip()
    return Settings(
        colors=colors,
        size=(params.number(spec, "IMG_WIDTH"), params.number(spec, "IMG_HEIGHT")),
        background=params.text(spec, "IMG_BG_CLR"),
        grid=grid, grid_style=params.text(spec, "GRD_LN_STYL"), grid_color=params.text(spec, "GRD_LN_CLR"),
        grid_span=grid_span,
        pad_x=params.number(spec, "PADING_X"), tick_len=params.number(spec, "TIC_LEN"),
        bar_height=params.number(spec, "BAR_WIDTH"), bar_y=bar_y,
        label_va=params.text(spec, "XLABLE_PARAM_L"),
        font_size=params.to_float(spec, "BAR_NUM_PARAM", size_text, "font size") if size_text else 24.0,
        tick_size=params.optional_number(spec, "TICK_LABL_SIZE"),
        xlim_ext=params.optional_number(spec, "XLIM_EXT"),
        margins=margins if all(v is not None for v in margins.values()) else None,
        indicators=ctl["vrtcl_ln_indicators"], second_bar=ctl["bar_indctr"], bar_labels=ctl["show_bar_labels"],
        axis_labels=ctl["show_axis_labels"], symbols=ctl["show_symbols"],
        prefix="" if average else ctl.get("prfx", "$ "), suffix="" if average else ctl.get("sufx", ""),
        decimals=2 if average else ctl.get("decimal_places", 0),
        axis_ha=ctl.get("axis_lbl_ha", "center"), label_gap=ctl.get("val_lbl_gap", 1) / 100,
        label_min=cell["lbl_min_pct"] / 100, label_out=cell["lbl_out_gap"] / 100, label_in=cell["lbl_in_gap"] / 100,
        average=average, cost_page=bool(ctl.get("quartile_lt")) or (spec.sub_area.lower() in CONTRACT_PAGES and spec.page_sub_area.lower() in COST_PAGES))


def _floats(spec: ChartSpec, what: str, row, allow_none: bool = False) -> list[float | None]:
    """float() of every value of a query row, with an error that names the query."""
    out = []
    for v in row:
        if v is None and allow_none:
            out.append(None)
            continue
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            raise RowError(f"{spec.where}: {what} returned {v!r}, a number is required") from None
    return out


def _values(spec: ChartSpec, extras: dict, average: bool):
    """Run both queries: ([your value, base value, scale max], [P0, P25, P50, P75, P100], n/a flags)."""
    quality = spec.page_sub_area.lower() in QUALITY_PAGES
    rows = params.run_query(spec, "QRY_TXT", spec.primary_sql, extras)
    raw = list(rows[0]) if rows else ([None, None, 0.0] if quality else [])
    missing = [quality and v is None for v in raw[:2]]
    if raw:
        bars = [0.0 if v is None else v for v in _floats(spec, "QRY_TXT", raw, allow_none=quality)]
    else:
        bars = [0.0, 0.0, 0.0]
    if len(bars) < 3:
        raise RowError(f"{spec.where}: QRY_TXT must return three columns (your value, base value, scale max)")
    percentiles = [0.0] * 5
    if spec.secondary_sql.strip():
        found = params.run_query(spec, "QRY_TXT_SCNDRY", spec.secondary_sql, extras)
        if found:
            percentiles = _floats(spec, "QRY_TXT_SCNDRY", found[0])
            if len(percentiles) < 5:
                raise RowError(f"{spec.where}: QRY_TXT_SCNDRY must return five percentile columns, got {len(percentiles)}")
            if average:
                percentiles = [round(v, 1) for v in percentiles]
    if all(v == 0 for v in percentiles) or percentiles[4] == 0 or round(percentiles[4]) == 0:
        percentiles = percentiles[:4] + [100.0]      # a scale of zero would draw nothing
    if bars[2] <= 0:
        bars[2] = percentiles[4]
    return bars, percentiles, missing


def _tick_labels(s: Settings, percentiles: list[float]) -> list[str]:
    """Texts for the P25, P50 and P75 positions of the axis."""
    out = []
    for v in percentiles[1:4]:
        if s.cost_page:
            out.append(f"< {s.prefix}{int(v)}{s.suffix}")
        elif s.average:
            out.append(f"{s.prefix}{v:.1f}{s.suffix}")
        else:
            out.append(f"{s.prefix}{int(v)}{s.suffix}")
    return out


def _bar_length(value: float, scale: float, percentiles: list[float]) -> float:
    """Map a value to a bar length so that P0, P25, P50, P75 and P100 sit at 0, 25, 50, 75 and 100 % of the scale."""
    if value <= percentiles[0]:
        return 0.0
    for i in range(4):
        if value == percentiles[i + 1]:
            return QUARTILE_STEPS[i + 1] * scale
        if percentiles[i] < value < percentiles[i + 1]:
            ratio = (value - percentiles[i]) / (percentiles[i + 1] - percentiles[i])
            return (QUARTILE_STEPS[i] + ratio * (QUARTILE_STEPS[i + 1] - QUARTILE_STEPS[i])) * scale
    return scale


def _draw(s: Settings, bars: list[float], percentiles: list[float], labels: list[str], missing: list[bool]) -> bytes:
    """Draw the bars, labels, axis and symbols, then place the value labels from the measured text widths."""
    scale = bars[2]
    yours = _bar_length(bars[0], scale, percentiles)
    base = _bar_length(bars[1], scale, percentiles)
    fig = Figure(figsize=s.size)
    ax = fig.add_subplot(111)
    ax.set_facecolor(s.background)
    track, mine, theirs, label_color = s.colors[:4]
    y_mine, y_base = float(s.bar_y[1]), float(s.bar_y[0])

    def bar(y: float, length: float, color: str) -> None:
        ax.barh(y, scale, color=track, height=s.bar_height, edgecolor=track, linewidth=2)
        ax.barh(y, length, color=color, height=s.bar_height, edgecolor=track, linewidth=2)

    def value_label(y: float, value: float, length: float, is_missing: bool, row: int):
        shown = format(value, f".{s.decimals}f") if s.decimals > 0 else str(int(value))
        text = "N/A" if is_missing else f"{s.prefix}{shown}{s.suffix}"
        x = length + scale * s.label_out if length < scale * s.label_min else length - scale * s.label_in
        anchored = s.label_va in ("bottom", "baseline")
        label = ax.text(x, y - (s.bar_height / 2 if anchored else 0), text, va=s.label_va, color=label_color,
                        fontsize=s.font_size, weight="bold", fontfamily=font_for(text))
        return label, length, row

    pending = []
    bar(y_mine, yours, mine)
    if s.bar_labels == 1:
        pending.append(value_label(y_mine, bars[0], yours, missing[0], 1))
    if s.second_bar == 1:
        bar(y_base, base, theirs)
        if s.bar_labels == 1:
            pending.append(value_label(y_base, bars[1], base, len(missing) > 1 and missing[1], 0))

    ax.set_yticks([])
    ax.set_yticklabels([])
    splits = [False] * len(labels)
    if s.axis_labels == 1:
        splits = [s.axis_ha == "split" and bool(s.suffix) and l.endswith(s.suffix) for l in labels]
        labels = [l[:-len(s.suffix)] if cut else l for l, cut in zip(labels, splits)]
        ax.set_xticks([scale / 4 * k for k in (1, 2, 3)])
        ax.set_xticklabels(labels)
        ax.tick_params(axis="x", which="both", length=s.tick_len, pad=s.pad_x, labelsize=s.tick_size or s.font_size)
        for tick in ax.get_xticklabels():
            tick.set_fontfamily("calibri")
        ax.xaxis.set_label_position("top")
        ax.xaxis.tick_top()
        for x, tick, cut in zip(ax.get_xticks(), ax.get_xticklabels(), splits):
            tick.set_horizontalalignment("right" if s.axis_ha == "split" else s.axis_ha)
            if cut:
                ax.text(x, tick.get_position()[1], s.suffix, transform=tick.get_transform(), ha="left",
                        va=tick.get_verticalalignment(), fontproperties=tick.get_fontproperties(), color=tick.get_color())
    else:
        ax.set_xticks([])
        ax.set_xticklabels([])
    for side in ax.spines.values():
        side.set_visible(False)
    if s.grid:
        for k, flag in enumerate(s.indicators[:5]):
            if flag == 1:
                ax.plot([scale / 4 * k] * 2, [float(s.grid_span[0]), float(s.grid_span[1])], color=s.grid_color,
                        linestyle=s.grid_style, alpha=1)

    symbols = {}
    if s.symbols == 1:
        rows = [(1, y_mine, yours)] + ([(0, y_base, base)] if s.second_bar == 1 else [])
        for row, y, length in rows:
            plus_color = "white" if length / scale * 100 > 95 else "black"
            symbols[row] = (ax.text(scale * 0.03, y, "-", fontsize=20, ha="center", va="center", color="white", weight="bold"),
                            ax.text(scale * 0.97, y, "+", fontsize=20, ha="center", va="center", color=plus_color, weight="bold"))
    fig.tight_layout()
    if s.xlim_ext is not None:
        ax.set_xlim(0, scale * (1 + s.xlim_ext))
    fig.subplots_adjust(**(s.margins or dict(left=0.0, right=1.0, top=0.85, bottom=0.15)))
    fig.patch.set_facecolor(s.background)
    canvas = FigureCanvasAgg(fig)
    _place_labels(ax, canvas, pending, symbols, scale, s)
    buf = io.BytesIO()
    parts.note(fig, 85)
    canvas.print_figure(buf, format="png", dpi=85, facecolor=fig.get_facecolor())
    return buf.getvalue()


def _place_labels(ax, canvas, pending, symbols, scale: float, s: Settings) -> None:
    """Right-align each value label inside its bar when it fits between the - and + symbols, else put it outside."""
    if not pending:
        return
    renderer = canvas.get_renderer()
    x_min, x_max = ax.get_xlim()
    inverse = ax.transData.inverted()

    def extent(artist) -> tuple[float, float]:
        box = artist.get_window_extent(renderer)
        return inverse.transform((box.x0, 0))[0], inverse.transform((box.x1, 0))[0]

    pad = (x_max - x_min) * 0.01
    for label, bar_end, row in pending:
        minus_right, plus_left = (extent(symbols[row][0])[1], extent(symbols[row][1])[0]) if row in symbols else (x_min, x_max)
        left, right = extent(label)
        limit = min(bar_end - (x_max - x_min) * s.label_gap, plus_left - pad)
        if bar_end >= scale * s.label_min and limit - (right - left) >= minus_right + pad:
            label.set_x(limit)
            label.set_horizontalalignment("right")
        else:
            label.set_x(bar_end + scale * s.label_out)
            label.set_horizontalalignment("left")
            label.set_color("black")
            label.set_fontweight("normal")
