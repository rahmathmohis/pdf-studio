"""The simple chart types any report can use: bar, hbar, line, pie. They read their settings from CHRT_CNTRLS (JSON)."""
import json

import pytest

from pdfreport.charts.registry import CHARTS
from pdfreport.charts.spec import ChartSpec
from pdfreport.errors import RowError

ROWS = [("Q1", 12, 8), ("Q2", 19, 11), ("Q3", 15, 14)]


def spec(rows=ROWS, controls=None):
    meta = {"CHRT_CNTRLS": json.dumps(controls) if controls is not None else ""}
    return ChartSpec(meta=meta, where="t", sub_area="a", page_sub_area="b", primary_sql="select 1", secondary_sql="",
                     query=lambda q, e=None: rows, width_pt=360, height_pt=200)


@pytest.mark.parametrize("kind", ["simple_bar", "simple_hbar", "simple_line", "simple_pie"])
def test_each_simple_chart_draws_a_png(kind):
    png = CHARTS[kind](spec(controls={"title": "T", "show_values": True, "colors": ["#ea580c"]}))
    assert png.startswith(b"\x89PNG")


def test_no_rows_means_no_image():
    assert CHARTS["simple_bar"](spec(rows=[])) is None


def test_one_column_is_a_clear_error():
    with pytest.raises(RowError, match="label column and at least one number"):
        CHARTS["simple_bar"](spec(rows=[("only",)]))


def test_bad_json_names_the_column():
    s = spec()
    s = ChartSpec(meta={"CHRT_CNTRLS": "{not json"}, where=s.where, sub_area="a", page_sub_area="b", primary_sql="x", secondary_sql="",
                  query=s.query, width_pt=100, height_pt=100)
    with pytest.raises(RowError, match="CHRT_CNTRLS"):
        CHARTS["simple_line"](s)


def test_quartile_lt_control_makes_any_section_draw_cost_style_axis_labels():
    """The '< $ 179' axis labels no longer depend on the legacy section name: CHRT_CNTRLS key quartile_lt turns them on."""
    from pdfreport.charts import horizontal

    base = {"vrtcl_ln_indicators": 1, "bar_indctr": 1, "show_bar_labels": 1, "show_axis_labels": 1, "show_symbols": 1}
    meta = {"COLORS": "#c0c0c0,#6495ed,#696969,white", "GRD_LN_IND": 0, "IMG_WIDTH": 8, "IMG_HEIGHT": 2, "IMG_BG_CLR": "#e9e9e9",
            "PADING_X": 1, "TIC_LEN": 1, "BAR_WIDTH": 1, "HRZNTL_BAR_Y_AXIS": "0,1", "XLABLE_PARAM_L": "bottom", "BAR_NUM_PARAM": "", "GRD_LN_STYL": "", "GRD_LN_CLR": "", "VRTCL_LN_PARAM": "",
            "TICK_LABL_SIZE": "", "XLIM_EXT": "", **{f"SUBPLOT_{k}": "" for k in ("LEFT", "RIGHT", "TOP", "BOTTOM")}}

    def labels(extra):
        m = {**meta, "CHRT_CNTRLS": repr({**base, **extra})}
        s = ChartSpec(meta=m, where="t", sub_area="MY_NEW_SECTION", page_sub_area="EPSD_COST_DTLS", primary_sql="", secondary_sql="",
                      query=lambda q, e=None: [], width_pt=300, height_pt=60)
        return horizontal._tick_labels(horizontal._settings(s, False), [0, 179, 304, 477, 900])

    assert labels({}) == ["$ 179", "$ 304", "$ 477"]
    assert labels({"quartile_lt": True}) == ["< $ 179", "< $ 304", "< $ 477"]
