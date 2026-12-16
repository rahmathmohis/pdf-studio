"""IMG_TYP name -> chart function. Adding a chart type means one module and one line here."""
from __future__ import annotations

from collections.abc import Callable

from pdfreport.charts import area, bar, horizontal, rect, simple, simple_extra
from pdfreport.charts.spec import ChartSpec

ChartFn = Callable[[ChartSpec], "bytes | None"]   # PNG bytes at 85 dpi, or None when there is nothing to draw
CHARTS: dict[str, ChartFn] = {
    "bar_graph": bar.render,
    "area_graph": area.render,
    "rect_graph": rect.render,
    "hrzntl_graph": horizontal.render,
    **{kind: simple.make(kind) for kind in ("simple_bar", "simple_hbar", "simple_line", "simple_pie")},
    **{kind: simple_extra.make(kind) for kind in (
        "simple_scatter", "simple_gauge", "simple_sparkline", "simple_column", "simple_area",
        "simple_cost_band", "simple_quartile_bar", "simple_distribution", "simple_icon_badge")},
}

# -- shared CHRT_CNTRLS keys every simple_* chart reads ------------------------------------------------
_COMMON = ("title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals")

#: IMG_TYP -> the CHRT_CNTRLS (JSON control) keys that chart's renderer actually reads. The Designer shows the
#: property rows of a chart from this map (mirror of the Studio's per-chart-type prop table; the JS side keeps
#: the same list in panels/parts.js so the inspector can intersect it with the clicked element's kind).
CHART_PROPS: dict[str, tuple[str, ...]] = {
    "simple_bar": (*_COMMON, "show_values"),
    "simple_hbar": (*_COMMON, "show_values"),
    "simple_line": (*_COMMON, "fill"),
    "simple_pie": (*_COMMON, "hole", "percent", "label_min_frac"),
    "simple_scatter": (*_COMMON, "point_size", "zones"),
    "simple_gauge": (*_COMMON, "gauge_min", "gauge_max", "zones"),
    "simple_sparkline": (*_COMMON, "area_fill", "zones"),
    "simple_column": (*_COMMON, "mode", "show_values", "highlight", "zones"),
    "simple_area": (*_COMMON, "mode", "highlight", "zones"),
    "simple_cost_band": ("ranges", "markers", "legend", "band_height", "marker_size", "text_size", "colors"),
    "simple_quartile_bar": ("value", "points", "compare_value", "compare_color", "track", "color",
                            "point_prefix", "show_points", "show_signs", "show_grid", "report_style",
                            "point_font_size", "label_font_size", "prefix", "suffix", "decimals"),
    "simple_distribution": ("colors", "color", "highlight_color", "provider_index", "thresholds",
                            "title", "x_label", "y_label", "legend", "grid", "prefix", "suffix", "decimals"),
    "simple_icon_badge": ("shape", "size", "color", "fill_color"),
    # Legacy charts read their settings from the chart-metadata columns, not from CHRT_CNTRLS.
    "bar_graph": (), "area_graph": (), "rect_graph": (), "hrzntl_graph": (),
}


def accepts(img_typ: str) -> set[str]:
    """The CHRT_CNTRLS keys `img_typ` reads (empty for legacy charts whose settings are metadata columns)."""
    return set(CHART_PROPS.get(img_typ, ()))
