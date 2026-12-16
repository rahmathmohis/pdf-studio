"""A header item can leave some pages of its part out (`except_pages`), so one page layout can hold a cover and the body."""
import json

from pdfreport.designer import codecs
from pdfreport.metadata.settings import read_settings


def _row(page, frame, order, **extra):
    base = {"PDF_SUB_AREA_NM": "ALL", "PAGE_SUB_AREA_NM": f"P{page}", "PAGE_NMBR": page, "FRM_NUM": frame, "ROW_ORDR": order,
            "REQ_FONTS": None, "PAGE_NUM_CNFG": None, "PAGE_POS_CNFG": None,
            "FRAME_CNFG": json.dumps({"frame_type": "full", "frame_width": 500}), "HDR_TXT_CNFG": None,
            "HDR_LINE_CNFG": None, "HDR_LOGO_CNFG": None}
    return {**base, **extra}


def test_header_items_read_except_pages():
    text = json.dumps({"text": "SELECT 'x'", "font_name": "calibri", "font_size": 10, "text_color": "#000", "x_pos": 1, "y_pos": 2,
                       "except_pages": [1, "2"]})
    line = json.dumps({"color": "#000", "thickness": 1, "y_pos": 3, "x_start": 0, "x_end": 9})
    s = read_settings([_row(1, 1, 1, HDR_TXT_CNFG=text, HDR_LINE_CNFG=line), _row(2, 1, 1)])
    assert s.header_texts[0].except_pages == (1, 2)
    assert s.header_lines[0].except_pages == ()


def test_designer_round_trip_keeps_except_pages_and_drops_an_empty_list():
    stored = json.dumps({"text": "SELECT 1", "font_name": "calibri", "font_size": 10, "text_color": "#000", "x_pos": 1, "y_pos": 2,
                         "except_pages": [1]})
    form = codecs.decode("HDR_TXT_CNFG", stored)
    assert form["except_pages"] == [1]
    assert json.loads(codecs.encode("HDR_TXT_CNFG", form))["except_pages"] == [1]
    assert "except_pages" not in json.loads(codecs.encode("HDR_TXT_CNFG", {**form, "except_pages": []}))
