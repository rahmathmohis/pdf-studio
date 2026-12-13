"""One validator for every edit, manual or assisted. Returns problems; never raises for a bad row."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pdfreport.charts.registry import CHARTS
from pdfreport.components.registry import COMPONENTS
from pdfreport.components.table_style import parse_table_style
from pdfreport.data.guard import check_read_only
from pdfreport.data.template import compile_template
from pdfreport.designer import codecs
from pdfreport.designer.draft import CHART, LAYOUT, Draft, position
from pdfreport.errors import ConfigError, QueryError, RowError
from pdfreport.metadata.rows import parse_layout_row
from pdfreport.metadata.settings import read_settings

VALUES = {"temp_prov_tin", "temp_prov_nm", "temp_cntrct_id", "temp_cntrct_nm", "msrmnt_prd_strt_dt",
          "cntrct_seq_nbr", "epsd_infrmtnl_ind"}
QUERIES = ("QRY_TXT", "QRY_TXT_SCNDRY")


@dataclass(frozen=True)
class Problem:
    row_id: str
    column: str
    message: str


def _check_sql(sql: Any, db: str) -> str | None:
    """The same steps the renderer takes: compile the template, then require one read-only SELECT."""
    if not sql or not str(sql).strip():
        return None
    try:
        check_read_only(compile_template(str(sql).strip(), db, VALUES).sql)
    except (QueryError, ConfigError, RowError) as exc:
        return str(exc)
    return None


def validate(draft: Draft, db: str = "DB") -> list[Problem]:
    problems: list[Problem] = []
    seen: dict[tuple, str] = {}
    layout = [e for e in draft.entries if e.table == LAYOUT]
    for e in draft.entries:
        key = (e.table, position(e.data))
        if key in seen:
            problems.append(Problem(e.id, "ROW_ORDR", f"same page, frame and row as {seen[key]}"))
        seen[key] = e.id
    for e in layout:
        try:
            row = parse_layout_row(e.data)
        except (RowError, KeyError, ValueError, ArithmeticError) as exc:
            problems.append(Problem(e.id, "CMPNT_TYPE", str(exc)))
            continue
        if row.kind not in COMPONENTS:
            problems.append(Problem(e.id, "CMPNT_TYPE", f"unknown component '{row.kind}'"))
        for col in QUERIES + ("HDR_LST", "TBL_STYL", "TBL_STYL_DYNMC", "IMG_CLMNS_PARAMS", *codecs.schema.SETTINGS):
            try:
                value = codecs.decode(col, e.data.get(col))
                runs = col == "QRY_TXT_SCNDRY" or (col == "QRY_TXT" and (row.optional or COMPONENTS[row.kind].runs_query)) \
                    if row.kind in COMPONENTS else False
                if col in QUERIES and runs:
                    for sql in (codecs.named_queries(value) if col == "QRY_TXT_SCNDRY" else [value]):
                        if msg := _check_sql(sql, db):
                            problems.append(Problem(e.id, col, msg))
                if col == "TBL_STYL" and value:
                    parse_table_style("~".join(value), row.where)
            except (RowError, ValueError, KeyError) as exc:
                problems.append(Problem(e.id, col, str(exc)))
        if row.kind == "image":
            chart = draft.chart_of(e)
            if chart is None:
                problems.append(Problem(e.id, "IMG_TYP", "no chart settings row at this position"))
            elif row.image_type not in CHARTS:
                problems.append(Problem(e.id, "IMG_TYP", f"unknown chart type '{row.image_type}'"))
            elif msg := _check_sql(chart.data.get("GRPH_QRY"), db):
                problems.append(Problem(chart.id, "GRPH_QRY", msg))
    cells = set()                                  # charts drawn inside table cells are named by their table row
    for e in layout:
        try:
            for c in codecs.decode("IMG_CLMNS_PARAMS", e.data.get("IMG_CLMNS_PARAMS")) or []:
                cells.add((int(c["page_nmbr"]), int(c["frame_no"]), Decimal(str(c["row_ordr"]))))
        except (RowError, KeyError, ValueError):
            pass
    for e in draft.entries:
        d = e.data
        used = (int(d["PAGE_NMBR"]), int(d["FRM_NUM"]), Decimal(str(d["ROW_ORDR"]))) in cells
        if e.table == CHART and not used and not any(position(x.data) == position(e.data) and x.table == LAYOUT for x in draft.entries):
            problems.append(Problem(e.id, "ROW_ORDR", "chart settings without a matching image row"))
    try:
        read_settings([e.data for e in layout])
    except (RowError, KeyError, ValueError) as exc:
        problems.append(Problem(layout[0].id if layout else "", "PAGE_POS_CNFG", str(exc)))
    return problems
