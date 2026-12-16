"""Component recipes: one call adds a whole component as ONE undo step.

A recipe turns a request into the typed row operations the Designer already has
(`add_row`), which `Session.op` then runs as one `batch`: atomic, validated, one Undo.
The column values mirror what the Studio page does client-side (chartbuilder.js,
palette.js), so a recipe called over the API produces exactly the rows the UI produces.

Only recipes that add something over a single typed op live here: `set_field`,
`move_row` and `duplicate_row` already cover the rest.
"""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from pdfreport.designer.draft import CHART, LAYOUT
from pdfreport.errors import RowError


def _append_slot(entries, page: int) -> tuple[int, int, int]:
    """(page, frame, order) just after the last row of the page: the frame of that row, order + 1."""
    on_page = [e for e in entries if e.table == LAYOUT and str(e.data.get("PAGE_NMBR")) == str(page)]
    if not on_page:
        raise RowError(f"page {page} has no rows to add after; add to a page that exists")
    last = max(on_page, key=lambda e: (Decimal(str(e.data["FRM_NUM"])), Decimal(str(e.data["ROW_ORDR"]))))
    order = Decimal(str(last.data["ROW_ORDR"])) + 1
    return int(page), int(Decimal(str(last.data["FRM_NUM"]))), int(order) if order == order.to_integral_value() else float(order)


def insert_chart(entries, *, page: int, chart_type: str = "simple_bar", sql: str = "SELECT 'A' AS LABEL, 10 AS VALUE",
                 width: int = 520, height: int = 220, controls: dict[str, Any] | None = None) -> list[dict]:
    """A chart: the `image` layout row plus its chart-settings row (CHRT_CNTRLS), at the end of `page`."""
    page, frame, order = _append_slot(entries, page)
    at = {"PAGE_NMBR": page, "FRM_NUM": frame, "ROW_ORDR": order}
    return [
        {"op": "add_row", "args": {"table": LAYOUT, "data": {**at, "CMPNT_TYPE": "image", "IMG_TYP": chart_type, "QRY_TXT": sql,
                                                                "IMG_WDTH_PX": int(width), "IMG_HGHT_PX": int(height)}}},
        {"op": "add_row", "args": {"table": CHART, "data": {**at, "CHRT_CNTRLS": json.dumps(controls or {})}}},
    ]


def insert_table(entries, *, page: int, headers: list[str], sql: str, font_size: int = 9) -> list[dict]:
    """A table row with its header labels (HDR_LST), at the end of `page`."""
    labels = [str(h) for h in headers if str(h).strip()]
    if not labels:
        raise RowError("insert_table needs at least one header label")
    page, frame, order = _append_slot(entries, page)
    return [{"op": "add_row", "args": {"table": LAYOUT, "data": {
        "PAGE_NMBR": page, "FRM_NUM": frame, "ROW_ORDR": order, "CMPNT_TYPE": "table", "QRY_TXT": sql,
        "HDR_LST": labels, "FNT_NM": "Helvetica", "FNT_SIZE": font_size}}}]


RECIPES = {"insert_chart": insert_chart, "insert_table": insert_table}
