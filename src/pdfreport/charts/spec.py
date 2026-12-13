"""What a chart renderer receives. Charts never open a connection: they call `query`."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

Rows = list[tuple]


@dataclass(frozen=True)
class ChartSpec:
    meta: Mapping[str, Any]          # the chart-metadata row, UPPERCASE column names; empty text cells are ''
    where: str                       # "sub-area / page / frame / row", for error messages
    sub_area: str                    # PDF_SUB_AREA_NM of the running layout
    page_sub_area: str               # PAGE_SUB_AREA_NM of the running layout
    primary_sql: str                 # layout QRY_TXT (or IMG_QUERY for a table-cell chart); may be ''
    secondary_sql: str               # layout QRY_TXT_SCNDRY (or IMG_SECONDARY_QUERY); may be ''
    query: Callable[[str, Mapping[str, str] | None], Rows]   # run a SQL template with the run values bound
    width_pt: float                  # placed width in points (IMG_WDTH_PX or img_cell_width)
    height_pt: float                 # placed height in points
    cell_text: tuple[str, str] | None = None   # (first, second) column text of a table row, for table-cell charts
    cell_params: Mapping[str, Any] = field(default_factory=dict)   # IMG_CLMNS_PARAMS of the cell: lbl_min_pct, lbl_out_gap, lbl_in_gap
