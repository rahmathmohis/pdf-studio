"""What the Designer shows for each component type and metadata column. Field kinds drive the forms and the codecs.

Kinds: text, sql (long text), int, number, choice, color, list (one item per line), object (named sub-fields),
rules (table style, one rule per line), cond (dynamic cell rules), cells (per-column chart cells).
"""
from __future__ import annotations

from typing import Any

Field = dict[str, Any]


def f(name: str, label: str, kind: str = "text", **extra: Any) -> Field:
    return {"name": name, "label": label, "kind": kind, **extra}


ALIGN = ["LEFT", "CENTER", "RIGHT"]
FONT_SUB = [f("font_name", "Font"), f("font_size", "Size", "number"), f("text_color", "Color", "color")]

OBJECTS: dict[str, list[Field]] = {
    "PAGE_POS_CNFG": [f("start_x", "Left margin", "number"), f("start_y", "Bottom margin", "number"),
                      f("page_top_y", "Top of content", "number")],
    "FRAME_CNFG": [f("frame_type", "Frame", "choice", choices=["full", "left", "right"]),
                   f("frame_width", "Width", "number"), f("gap", "Gap", "number"),
                   f("frame_border_width", "Border width", "number"), f("frame_border_color", "Border color", "color"),
                   f("frame_border_sides", "Border sides", "list")],
    "HDR_TXT_CNFG": [f("text", "Text or query", "sql"), *FONT_SUB, f("x_pos", "X", "number"), f("y_pos", "Y", "number"),
                     f("align", "Align", "choice", choices=[a.lower() for a in ALIGN]),
                     f("except_pages", "Not on pages", "pages")],
    "HDR_LINE_CNFG": [f("color", "Color", "color"), f("thickness", "Thickness", "number"), f("y_pos", "Y", "number"),
                      f("x_start", "From X", "number"), f("x_end", "To X", "number"), f("except_pages", "Not on pages", "pages")],
    "HDR_LOGO_CNFG": [f("header_image", "Image file"), f("x_pos", "X", "number"), f("y_pos", "Y", "number"),
                      f("width", "Width", "number"), f("height", "Height", "number"), f("except_pages", "Not on pages", "pages")],
    "PAGE_NUM_CNFG": [f("format", "Format"), f("font_name", "Font"), f("font_size", "Size", "number"),
                      f("text_color", "Color", "color"), f("x_pos", "X", "number"), f("y_pos", "Y", "number"),
                      f("bold_numbers", "Bold numbers", "bool")],
}
LISTS = {"REQ_FONTS": "Font files", "HDR_LST": "Table header labels"}
# JSON columns the Designer edits as forms; the key is the column.
COMPLEX = {"TBL_STYL_DYNMC": "cond", "IMG_CLMNS_PARAMS": "cells", "TBL_STYL": "rules", "QRY_TXT_SCNDRY": "secondary"}
CELL_FIELDS = [f("page_nmbr", "Page", "int"), f("frame_no", "Frame", "int"), f("row_ordr", "Row", "number"),
               f("img_cell_width", "Width", "number"), f("img_cell_height", "Height", "number"),
               f("IMG_QUERY", "Query", "sql")]

CHART_TYPES = ["simple_bar", "simple_hbar", "simple_line", "simple_pie", "simple_scatter", "simple_gauge",
               "simple_sparkline", "simple_column", "simple_area", "simple_cost_band", "simple_quartile_bar",
               "simple_distribution", "simple_icon_badge",
               "bar_graph", "area_graph", "rect_graph", "hrzntl_graph"]
TEXT = [f("QRY_TXT", "Query", "sql"), f("FNT_NM", "Font"), f("FNT_SIZE", "Size", "number"),
        f("ALGNMNT", "Align", "choice", choices=ALIGN), f("TXT_CLR", "Color", "color"),
        f("LFT_PDDNG", "Left indent", "number"), f("RGHT_PDDNG", "Right indent", "number")]
BOX = TEXT + [f("BX_BRDR_WDTH", "Border width", "number"), f("BX_BRDR_CLR", "Border color", "color"),
              f("BX_BG_CLR", "Background", "color"), f("BOX_PDDNG", "Padding", "number"),
              f("LFT_PDDNG", "Left pad", "number"), f("RGHT_PDDNG", "Right pad", "number"),
              f("ELMNT_WDTH", "Left margin", "number"), f("ELMNT_HGHT", "Box width", "number"), f("SPC_HGHT", "Space above and below", "number")]
TABLE = [f("QRY_TXT", "Query", "sql"), f("FNT_NM", "Font"), f("FNT_SIZE", "Size", "number"),
         f("CLM_WDTH", "Column widths (e.g. 250,176,*)"), f("HDR_LST", "Header labels", "list"),
         f("TBL_STYL", "Style rules", "rules"), f("TBL_STYL_DYNMC", "Data-driven rules", "cond"),
         f("ELMNT_HGHT", "Row height (pt)", "number"), f("H_ALGN", "Table align", "choice", choices=ALIGN),
         f("IMG_CLMNS_PARAMS", "Charts inside cells", "cells")]
COMPONENT_FIELDS: dict[str, list[Field]] = {
    "text": TEXT, "box_text": BOX, "table": TABLE,
    "empty_space": [f("SPC_HGHT", "Height", "number"), f("QRY_TXT", "Only when this query returns rows (optional rows)", "sql")],
    "static_image": [f("QRY_TXT", "Query (file name)", "sql"), f("IMG_WDTH", "Width", "number"),
                     f("IMG_HGHT", "Height", "number"), f("H_ALGN", "Align", "choice", choices=ALIGN)],
    "image": [f("IMG_TYP", "Chart type", "choice", choices=CHART_TYPES), f("QRY_TXT", "Data query", "sql"),
              f("H_ALGN", "Align", "choice", choices=ALIGN), f("IMG_WDTH_PX", "Width", "number"),
              f("IMG_HGHT_PX", "Height", "number"), f("QRY_TXT_SCNDRY", "Extra queries", "secondary")],
}
# Settings columns that only some rows of a part carry.
SETTINGS = ["REQ_FONTS", "PAGE_POS_CNFG", "FRAME_CNFG", "HDR_TXT_CNFG", "HDR_LINE_CNFG", "HDR_LOGO_CNFG", "PAGE_NUM_CNFG"]
KEY = ["PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR"]
CHART_FIELDS = [f("GRPH_QRY", "Query", "sql"), f("TITLE", "Title", "sql"), f("TITTLE_PARAM", "Title settings"),
                f("IMG_WIDTH", "Width", "number"), f("IMG_HEIGHT", "Height", "number"),
                f("IMG_BG_CLR", "Background", "color"), f("COLORS", "Colors"), f("BAR_WIDTH", "Bar width", "number"),
                f("BAR_SPACING", "Bar spacing", "number"), f("XLABEL_L", "X label left"),
                f("XLABEL_R", "X label right"), f("YLABEL_B", "Y label bottom"), f("YLABEL_T", "Y label top")]


def describe() -> dict[str, Any]:
    return {"components": COMPONENT_FIELDS, "objects": OBJECTS, "lists": LISTS, "settings": SETTINGS,
            "chart": CHART_FIELDS, "cell_fields": CELL_FIELDS, "key": KEY}
