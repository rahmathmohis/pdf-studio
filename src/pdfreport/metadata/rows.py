"""Typed layout rows. A bad cell fails with sub-area, page, frame, row and column."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping

from pdfreport.errors import RowError

OPTIONAL_SUFFIX = "_optnl"

TEXT = {"sql": "QRY_TXT", "font_name": "FNT_NM", "align": "ALGNMNT", "col_widths": "CLM_WDTH",
        "table_style": "TBL_STYL", "image_type": "IMG_TYP", "sql2": "QRY_TXT_SCNDRY", "h_align": "H_ALGN",
        "box_border_color": "BX_BRDR_CLR", "box_background": "BX_BG_CLR", "text_color": "TXT_CLR",
        "header_list": "HDR_LST", "dynamic_style": "TBL_STYL_DYNMC", "image_columns": "IMG_CLMNS_PARAMS",
        "line_color": "LINE_CLR", "line_thickness": "LINE_THCKNSS"}
NUMBER = {"font_size": "FNT_SIZE", "space_height": "SPC_HGHT", "image_width": "IMG_WDTH", "image_height": "IMG_HGHT",
          "image_width_pt": "IMG_WDTH_PX",
          "image_height_pt": "IMG_HGHT_PX", "element_width": "ELMNT_WDTH", "element_height": "ELMNT_HGHT",
          "left_pad": "LFT_PDDNG", "right_pad": "RGHT_PDDNG", "box_pad": "BOX_PDDNG",
          "box_border_width": "BX_BRDR_WDTH"}


@dataclass(frozen=True)
class LayoutRow:
    sub_area: str
    page_sub_area: str
    page: int
    frame: int
    order: Decimal
    kind: str                    # component type without the optional suffix, lower case
    optional: bool               # the row is dropped when its query returns no rows
    sql: str = ""
    font_name: str = ""
    align: str = ""
    col_widths: str = ""
    table_style: str = ""
    image_type: str = ""
    sql2: str = ""
    h_align: str = ""
    box_border_color: str = ""
    box_background: str = ""
    text_color: str = ""
    header_list: str = ""
    dynamic_style: str = ""
    image_columns: str = ""
    line_color: str = ""
    line_thickness: str = ""
    font_size: float | None = None
    space_height: float | None = None
    image_width: float | None = None
    image_height: float | None = None
    image_width_pt: float | None = None
    image_height_pt: float | None = None
    element_width: float | None = None
    element_height: float | None = None
    left_pad: float | None = None
    right_pad: float | None = None
    box_pad: float | None = None
    box_border_width: float | None = None

    @property
    def where(self) -> str:
        return f"{self.sub_area} / {self.page_sub_area} / page {self.page} / frame {self.frame} / row {self.order}"

    def need(self, field: str) -> Any:
        """The value of a column the component requires; fails naming the column when it is empty."""
        value = getattr(self, field)
        if value in (None, ""):
            column = {**TEXT, **NUMBER}[field]
            raise RowError(f"{self.where}: column {column} is required for {self.kind} and is empty")
        return value


def _text(raw: Mapping[str, Any], column: str) -> str:
    value = raw.get(column)
    return "" if value is None else str(value)


def _number(raw: Mapping[str, Any], column: str, where: str) -> float | None:
    value = raw.get(column)
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise RowError(f"{where}: column {column} must be a number, found {value!r}") from None


def parse_layout_row(raw: Mapping[str, Any]) -> LayoutRow:
    """Build a LayoutRow from one metadata row (UPPERCASE column names)."""
    where = (f"{raw.get('PDF_SUB_AREA_NM')} / {raw.get('PAGE_SUB_AREA_NM')} / page {raw.get('PAGE_NMBR')} / "
             f"frame {raw.get('FRM_NUM')} / row {raw.get('ROW_ORDR')}")
    kind = _text(raw, "CMPNT_TYPE").strip().lower()
    if not kind:
        raise RowError(f"{where}: column CMPNT_TYPE is empty")
    optional = kind.endswith(OPTIONAL_SUFFIX)
    if optional:
        kind = kind[: -len(OPTIONAL_SUFFIX)]
    fields: dict[str, Any] = {name: _text(raw, col) for name, col in TEXT.items()}
    fields.update({name: _number(raw, col, where) for name, col in NUMBER.items()})
    return LayoutRow(sub_area=raw["PDF_SUB_AREA_NM"], page_sub_area=raw["PAGE_SUB_AREA_NM"],
                     page=int(raw["PAGE_NMBR"]), frame=int(raw["FRM_NUM"]), order=Decimal(str(raw["ROW_ORDR"])),
                     kind=kind, optional=optional, **fields)
