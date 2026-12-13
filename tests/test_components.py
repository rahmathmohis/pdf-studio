import pytest

from pdfreport.components import table_dynamic as dyn
from pdfreport.components.table_style import cell_style, parse_table_style
from pdfreport.errors import RowError
from pdfreport.layout.frames import place_frames
from pdfreport.metadata.rows import parse_layout_row
from pdfreport.metadata.settings import FrameCfg, PageCfg

DATA = [["h", "Amount"], ["a", "($1,234)"], ["b", "$500"], ["c", "$0"]]


def test_cell_rules_use_the_first_matching_condition_and_skip_row_zero():
    config = {"columns": [1], "conditions": {"contains ($": "BACKGROUND,#FF0000", "> 0": "BACKGROUND,#33CC33", "== 0": "BACKGROUND,#696969"}}
    styles = dyn.cell_rule_styles(config, DATA)
    assert [(s[1], s[3].hexval()) for s in styles] == [((1, 1), "0xff0000"), ((1, 2), "0x33cc33"), ((1, 3), "0x696969")]


def test_row_rules_style_the_whole_row_when_the_condition_matches():
    config = {"row_rules": [{"condition_column": 0, "condition_value": "equals:B", "row_range": "all", "style": "BACKGROUND,red~TEXTCOLOR,white"}]}
    styles = dyn.row_rule_styles(config, DATA)
    assert {s[0] for s in styles} == {"BACKGROUND", "TEXTCOLOR"} and {s[1] for s in styles} == {(0, 2), (1, 2)}


def test_a_numeric_row_condition_reads_through_currency_and_commas():
    assert dyn._row_condition("< 0", "($1,234)") is False      # parentheses are not a minus sign
    assert dyn._row_condition(">= 500", "$500") is True


def test_format_rule_formats_integers_with_the_template():
    config = {"column": 1, "format": {"< 0": "(${abs})", ">= 0": "${}"}}
    assert dyn.format_cell(config, "-1234", 1, 1) == "($1,234)"
    assert dyn.format_cell(config, "text", 1, 1) == "text" and dyn.format_cell(config, "5", 0, 1) == "5"


def test_the_flag_y_means_no_dynamic_rules():
    assert dyn.load("Y", "w") == {} and dyn.load("", "w") == {}


def test_table_style_parses_lines_dashes_and_colours():
    styles = parse_table_style("FONTSIZE,0,0,-1,0,12~LINEAFTER,0,0,0,0,1,black,[0,10,14,100000]~SPAN,0,1,1,1~BACKGROUND,0,1,-1,-1,#E9E9E9", "w")
    assert [s[0] for s in styles] == ["FONTSIZE", "LINEAFTER", "SPAN", "BACKGROUND"]
    assert styles[1][6] == [0.0, 10.0, 14.0, 100000.0] and styles[0][3] == 12


def test_a_malformed_style_entry_names_the_row():
    with pytest.raises(RowError, match="TBL_STYL entry"):
        parse_table_style("FONTSIZE,a,0,-1,0,12", "page 3 / frame 2")


def test_cell_style_takes_the_last_matching_rule():
    styles = parse_table_style("FONTSIZE,0,0,-1,-1,10~FONTSIZE,0,1,-1,1,14~ALIGN,0,0,-1,-1,CENTER", "w")
    assert cell_style(styles, 1, 0, 3, 2).fontSize == 14 and cell_style(styles, 0, 0, 3, 2).fontSize == 10
    assert cell_style(styles, 0, 0, 3, 2).alignment == 1


def _cfg(kind, width, gap=0, height=None):
    return FrameCfg(kind, width, gap, height, 0, "black", ())


def test_full_frames_stack_from_the_top_with_gaps():
    page = PageCfg("P", 1, 20, 25, 755, {1: _cfg("full", 500, 5), 2: _cfg("full", 500, 5)})
    placed = place_frames(page, {1: 100, 2: 50}, "w")
    assert (placed[1].y, placed[2].y) == (655, 600)


def test_a_right_frame_sits_beside_the_left_frame():
    page = PageCfg("P", 1, 20, 25, 755, {1: _cfg("left", 300, 10), 2: _cfg("right", 200)})
    placed = place_frames(page, {1: 100, 2: 80}, "w")
    assert placed[2].x == 330 and placed[2].y == 755 - 80


def test_a_column_pair_that_does_not_fit_is_refused():
    page = PageCfg("P", 1, 20, 25, 755, {1: _cfg("left", 300, 10), 2: _cfg("right", 200)})
    with pytest.raises(RowError, match="new page"):
        place_frames(page, {1: 900, 2: 80}, "w")


def test_layout_row_reports_the_column_of_a_bad_number():
    raw = {"PDF_SUB_AREA_NM": "S", "PAGE_SUB_AREA_NM": "P", "PAGE_NMBR": 1, "FRM_NUM": 2, "ROW_ORDR": 3, "CMPNT_TYPE": "Text_Optnl",
           "FNT_SIZE": "big"}
    with pytest.raises(RowError, match="FNT_SIZE"):
        parse_layout_row(raw)
    raw["FNT_SIZE"] = None
    row = parse_layout_row(raw)
    assert row.kind == "text" and row.optional
    with pytest.raises(RowError, match="FNT_SIZE is required"):
        row.need("font_size")
