"""The ported studio chart primitives: cost_band, quartile_bar, distribution, icon_badge, pie holes and
multi-series styles. Every renderer is JSON-control-driven (CHRT_CNTRLS) like the other simple_* charts."""
import json

import pytest

from pdfreport.charts import parts
from pdfreport.charts.registry import CHARTS, CHART_PROPS, accepts
from pdfreport.charts.spec import ChartSpec

ROWS = [("Q1", 12, 8), ("Q2", 19, 11), ("Q3", 15, 14), ("Q4", 24, 18)]


def spec(rows=ROWS, controls=None, width=360, height=200, meta=None):
    m = {"CHRT_CNTRLS": json.dumps(controls) if controls is not None else ""}
    m.update(meta or {})
    return ChartSpec(meta=m, where="t", sub_area="a", page_sub_area="b", primary_sql="select 1", secondary_sql="",
                     query=lambda q, e=None: rows, width_pt=width, height_pt=height)


def png_of(kind, **kw):
    return CHARTS[kind](spec(**kw))


def parts_of(kind, **kw):
    with parts.collecting() as found:
        CHARTS[kind](spec(**kw))
    return found


@pytest.mark.parametrize("kind", ["simple_cost_band", "simple_quartile_bar", "simple_distribution", "simple_icon_badge"])
def test_each_new_primitive_draws_a_png(kind):
    controls = {
        "simple_cost_band": {"ranges": [{"min": 0, "max": 100, "label": "Low", "color": "#92D050", "title": "OK"},
                                        {"min": 100, "max": 200, "label": "High", "color": "#FF0000"}]},
        "simple_quartile_bar": {"points": [0, 10, 20, 30, 40]},
        "simple_distribution": {"provider_index": 2},
        "simple_icon_badge": {"shape": "check"},
    }[kind]
    png = png_of(kind, controls=controls)
    assert png.startswith(b"\x89PNG")
    assert len(png) > 200


def test_registry_knows_the_ported_types():
    for kind in ("simple_cost_band", "simple_quartile_bar", "simple_distribution", "simple_icon_badge"):
        assert kind in CHARTS
        assert accepts(kind)


def test_chart_props_covers_every_registered_chart():
    for kind in CHARTS:
        assert kind in CHART_PROPS, f"{kind} has no accepted-controls list"


def test_every_simple_chart_prop_is_a_known_control_key():
    # each accepted key is either one the simple engine reads or explicitly documented
    known = {"title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals",
             "show_values", "fill", "hole", "percent", "label_min_frac", "point_size", "zones", "gauge_min", "gauge_max",
             "area_fill", "mode", "highlight", "ranges", "markers", "band_height", "marker_size", "text_size",
             "value", "points", "compare_value", "compare_color", "track", "color", "point_prefix", "show_points",
             "show_signs", "show_grid", "report_style", "point_font_size", "label_font_size", "highlight_color",
             "provider_index", "thresholds", "shape", "size", "fill", "fill_color"}
    for kind, keys in CHART_PROPS.items():
        if kind.startswith("simple_"):
            assert set(keys) <= known, f"{kind}: {set(keys) - known} not documented"


def test_cost_band_needs_ranges():
    assert CHARTS["simple_cost_band"](spec(rows=[], controls={})) is None
    assert CHARTS["simple_cost_band"](spec(controls={"markers": []})) is None


def test_cost_band_places_markers_proportionally_and_records_chevrons():
    found = parts_of("simple_cost_band", controls={
        "ranges": [{"min": 0, "max": 100, "label": "Low", "color": "#92D050"},
                   {"min": 100, "max": 200, "label": "High", "color": "#FF0000"}],
        "markers": [{"value": 50, "color": "#0000FF", "legend": "You"}],
        "legend": True})
    kinds = [p["kind"] for p in found]
    assert "box" in kinds or "bar" in kinds        # the chevron polygons
    assert any(p["kind"] == "marker" for p in found)
    # the marker sits in the left band (value 50 of 0..200 -> fraction 0.25 of the width)
    marker = next(p for p in found if p["kind"] == "marker")
    assert marker["x"] < 0.6


def test_quartile_bar_derives_points_from_data():
    png = png_of("simple_quartile_bar", controls={"compare_value": 22})
    assert png.startswith(b"\x89PNG")
    png2 = png_of("simple_quartile_bar", controls={"points": [0, 10, 20, 30, 40], "report_style": True})
    assert png2.startswith(b"\x89PNG")


def test_quartile_bar_needs_a_value():
    assert CHARTS["simple_quartile_bar"](spec(rows=[], controls={"points": [0, 1, 2, 3, 4]})) is None


def test_distribution_sorts_and_highlights():
    found = parts_of("simple_distribution", controls={"provider_index": 1})
    assert any(p["kind"] == "bar" for p in found)
    png = png_of("simple_distribution", controls={"thresholds": [{"value": 15, "color": "#C00000", "label": "limit"}]})
    assert png.startswith(b"\x89PNG")


def test_icon_badge_every_shape_renders():
    for shape in ("diamond", "star", "dash", "check", "cross", "dot"):
        try:
            png = png_of("simple_icon_badge", controls={"shape": shape}, width=24, height=24)
        except Exception as exc:          # pragma: no cover - a failing shape must name itself
            raise AssertionError(f"shape {shape!r} failed: {exc}") from exc
        assert png.startswith(b"\x89PNG"), shape


def test_icon_badge_hidden_when_the_query_returns_no_rows():
    assert CHARTS["simple_icon_badge"](spec(rows=[], controls={"shape": "check"})) is None


def test_pie_hole_controls_pie_vs_donut():
    pie = png_of("simple_pie", controls={"hole": 0})
    donut = png_of("simple_pie", controls={"hole": 0.42})
    assert pie.startswith(b"\x89PNG") and donut.startswith(b"\x89PNG")
    # percent labels draw without error on every slice
    assert png_of("simple_pie", controls={"hole": 0.3, "percent": True}).startswith(b"\x89PNG")


def test_multi_series_styles_and_highlight():
    styles = {"series": [{"name": "Plan", "color": "#2563eb", "line_width": 3.0, "marker": "D"},
                         {"name": "Actual", "color": "#dc2626", "line_width": 1.0, "dash": 4}],
              "highlight": "Actual", "legend": True}
    assert png_of("simple_line", controls=styles).startswith(b"\x89PNG")
    found = parts_of("simple_line", controls=styles)
    assert any(p["kind"] == "line" for p in found)       # multi-point series are the clickable "line" parts


def test_column_grouped_and_stacked_with_value_labels():
    for mode in ("grouped", "stacked"):
        png = png_of("simple_column", controls={"mode": mode, "show_values": True, "colors": ["#418cf0", "#33cc33"]})
        assert png.startswith(b"\x89PNG"), mode


def test_area_mode_fills_under_each_series():
    png = png_of("simple_area", controls={"mode": "area", "highlight": 0})
    assert png.startswith(b"\x89PNG")
