"""A scan profile derived from a template's own metadata: areas, order, level, body top and component types,
with nothing authored per report. Works on any Repository, so a Studio draft derives the same way."""
import json

from pdfreport.metadata.repository import MemoryRepository
from pdfreport.templates import Part, ReportDef
from pdfreport.validate.derive import base_kind, derive_profile

POS = json.dumps({"start_x": 20, "start_y": 25, "page_top_y": 755})
FRAME = json.dumps({"frame_type": "full", "frame_width": 545, "gap": 5, "frame_border_width": 0,
                    "frame_border_color": "#FFFFFF", "frame_border_sides": []})
HDR_TXT = json.dumps({"text": "SELECT 'Report Date'", "font_name": "calibri", "font_size": 10, "text_color": "#000000",
                      "y_pos": 23.2, "x_pos": 555.3, "align": "right", "except_pages": [1]})


def row(sub_area, section, page, order, kind, header=False, **more):
    r = {"PDF_SUB_AREA_NM": sub_area, "PAGE_SUB_AREA_NM": section, "PAGE_NMBR": page, "FRM_NUM": 1, "ROW_ORDR": order,
         "CMPNT_TYPE": kind, "EDL_SOR_CD": "PST_ACTV", "QRY_TXT": "SELECT 1", "REQ_FONTS": "[]",
         "PAGE_POS_CNFG": POS, "FRAME_CNFG": FRAME, "HDR_TXT_CNFG": HDR_TXT if header else "", "HDR_LINE_CNFG": "",
         "HDR_LOGO_CNFG": "", "PAGE_NUM_CNFG": "{}"}
    r.update(more)
    return r


def repo():
    layout = [
        # a provider part: one section on page 1, header hidden there (except_pages [1])
        row("PART_A", "COVER", 1, 1, "text", header=True),
        row("PART_A", "COVER", 1, 2, "box_text"),
        row("PART_A", "COVER", 1, 3, "empty_space", QRY_TXT=""),
        # a contract part: two sections, the second has a table (and an optional table) and a chart
        row("PART_B", "SUMMARY", 2, 1, "text", header=True),
        row("PART_B", "SUMMARY", 2, 2, "table", HDR_LST='["M", "V"]'),
        row("PART_B", "SUMMARY", 2, 3, "table_optnl", HDR_LST='["M", "V"]'),
        row("PART_B", "CHARTS", 3, 1, "image", QRY_TXT=""),
        row("PART_B", "LIST", 4, 1, "text_optnl"),
    ]
    return MemoryRepository(layout)


def report():
    return ReportDef(name="demo", title="Demo", file_name="demo.pdf", provider_sql="SELECT 1",
                     parts=(Part("PART_A", "provider"), Part("PART_B", "contract")), footer=None)


def test_areas_follow_the_parts_and_page_sections_in_order():
    profile = derive_profile(report(), repo())
    assert [(a.name, a.level) for a in profile.areas] == [("COVER", "provider"), ("SUMMARY", "contract"), ("LIST", "contract")]
    assert [a.sub_area for a in profile.areas] == ["PART_A", "PART_B", "PART_B"]
    assert profile.report == "demo"


def test_a_section_with_no_text_is_not_an_area():
    names = [a.name for a in derive_profile(report(), repo()).areas]
    assert "CHARTS" not in names                       # only a picture: nothing to read from the page


def test_components_follow_the_row_types_present():
    cover, summary, listing = derive_profile(report(), repo()).areas
    assert [c.kind for c in cover.components] == ["text"]
    assert cover.indicator == "text"
    assert [c.kind for c in summary.components] == ["text", "tables"]
    assert summary.indicator == "text_table"
    assert sorted(summary.components[1].component_types) == ["table", "table_optnl"]
    assert listing.components[0].component_types == ["text_optnl"]        # optional variants are matched as stored
    assert len(summary.components[0].cleanup) > 5                         # the default cleanup chain


def test_header_texts_are_expected_only_on_the_pages_that_show_them():
    cover, summary, listing = derive_profile(report(), repo()).areas
    assert cover.header_sql == ()                                  # the header skips page 1
    assert summary.header_sql == ("SELECT 'Report Date'",)         # pages 2 and 4 show it
    assert listing.header_sql == ("SELECT 'Report Date'",)
    assert all(a.header_y_threshold is None for a in (cover, summary, listing))      # the header band is checked, not cut off


def test_a_contract_part_gets_the_default_contract_heading_pattern():
    profile = derive_profile(report(), repo())
    pattern = profile.contract_header_pattern({"cntrct_seq_nbr": "2", "cntrct_nm": "Back/Neck Pain"})
    assert pattern.search("Report Date [2. Back/Neck Pain] A. Episode Summary")
    assert not pattern.search("[3. Back/Neck Pain]")
    only_provider = ReportDef(name="p", title="P", file_name="p.pdf", provider_sql="SELECT 1", parts=(Part("PART_A", "provider"),), footer=None)
    assert derive_profile(only_provider, repo()).contract_header_pattern({}) is None


def test_the_same_section_name_in_two_parts_stays_distinct():
    layout = [row("PART_A", "SAME", 1, 1, "text"), row("PART_B", "SAME", 1, 1, "text")]
    two = ReportDef(name="d", title="D", file_name="d.pdf", provider_sql="SELECT 1",
                    parts=(Part("PART_A", "provider"), Part("PART_B", "provider")), footer=None)
    names = [a.name for a in derive_profile(two, MemoryRepository(layout)).areas]
    assert names == ["SAME", "PART_B/SAME"]


def test_base_kind_drops_the_optional_suffix():
    assert base_kind("Table_OPTNL") == "table" and base_kind("text") == "text"


def test_two_rows_with_header_config_draw_two_header_items_as_the_renderer_does():
    layout = [row("PART_B", "S", 2, 1, "text", header=True), row("PART_B", "S", 2, 2, "text", header=True)]
    only = ReportDef(name="d", title="D", file_name="d.pdf", provider_sql="SELECT 1", parts=(Part("PART_B", "provider"),), footer=None)
    assert len(derive_profile(only, MemoryRepository(layout)).areas[0].header_sql) == 2
