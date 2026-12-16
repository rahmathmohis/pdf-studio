"""table: query rows as a ReportLab table with metadata-driven widths, styles, conditional styles and chart cells."""
from __future__ import annotations

import io

from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, Paragraph, Table, TableStyle

from pdfreport.charts.registry import CHARTS
from pdfreport.components import table_dynamic as dynamic
from pdfreport.components.common import escape_amp
from pdfreport.components.context import Context
from pdfreport.components.images import chart_spec, jpeg, render_noted
from pdfreport.components.table_style import cell_style, parse_table_style
from pdfreport.data.access import Result
from pdfreport.errors import RowError
from pdfreport.metadata.parse import float_list, literal_cell
from pdfreport.metadata.rows import LayoutRow

SPLIT = "|||SPLIT|||"
CHART_KEYS = ("img_cell_width", "img_cell_height", "IMG_QUERY", "page_nmbr", "frame_no", "row_ordr")


def _data(result: Result) -> list[list[str]]:
    """Cells as display text: NULL is empty and a literal backslash-n becomes a line break."""
    return [[c.replace("\\n", "<br/>") if isinstance(c, str) else ("" if c is None else str(c)) for c in r]
            for r in result.rows]


def _widths(row: LayoutRow, available: float) -> list[float] | None:
    if not row.col_widths.strip():
        return None
    parts = float_list(row.col_widths, row.where, "CLM_WDTH")
    stars = parts.count(None)
    share = (available - sum(p for p in parts if p is not None)) / stars if stars else 0
    return [share if p is None else p for p in parts]


def _chart_columns(row: LayoutRow) -> dict[int, dict]:
    params = literal_cell(row.image_columns, row.where, "IMG_CLMNS_PARAMS")
    if not params:
        return {}
    if not isinstance(params, dict):
        raise RowError(f"{row.where}: column IMG_CLMNS_PARAMS must be a dictionary keyed by column number")
    return {int(k): v for k, v in params.items() if isinstance(k, int) or str(k).isdigit()}


def _chart_cell(row: LayoutRow, ctx: Context, params: dict, first: str, second: str, style, r: int, c: int):
    """One generated chart in a table cell; a cell with no chart says 'Metadata Missing'."""
    missing = [k for k in CHART_KEYS if params.get(k) is None]
    if missing:
        raise RowError(f"{row.where}: column IMG_CLMNS_PARAMS for column {c} is missing {', '.join(missing)}")
    width, height = float(params["img_cell_width"]), float(params["img_cell_height"])
    spec = chart_spec(row, ctx, (int(params["page_nmbr"]), int(params["frame_no"]), params["row_ordr"]),
                      params["IMG_QUERY"], params.get("IMG_SECONDARY_QUERY") or "", width, height, (first, second), params)
    png, found = render_noted(CHARTS["hrzntl_graph"], spec, ctx)
    if png is None:
        return Paragraph("Metadata Missing", style)
    image = Image(io.BytesIO(jpeg(png)), width=width, height=height)
    image.chart_parts = found
    return image


def _table_data(row: LayoutRow, result: Result) -> list[list[str]]:
    """Header row (if any) followed by the data rows; 'No content available' when the query returned nothing."""
    data = _data(result)
    headers = literal_cell(row.header_list, row.where, "HDR_LST") if row.header_list.strip() else None
    if headers:
        headers = list(headers)
        if data and len(headers) < len(data[0]):
            headers = [""] + headers
        return [headers] + data
    return data or [["No content available"]]


def prefetch_cells(row: LayoutRow, ctx: Context, result: Result) -> None:
    """Start the chart-cell queries of a table now, so the cells find their answers ready."""
    charts = _chart_columns(row)
    if not charts:
        return
    for line in _table_data(row, result):
        extra = {"clm_data_1": line[0] if line else ""}
        for params in charts.values():
            ctx.runner.prefetch(params.get("IMG_QUERY") or "", extra)
            ctx.runner.prefetch(params.get("IMG_SECONDARY_QUERY") or "", extra)


def _text_cell(text: str, style, r: int, c: int):
    """A text cell; 'head|||SPLIT|||description' becomes a right-aligned head over a left-aligned description."""
    if SPLIT not in text:
        return Paragraph(text, style)
    head, desc = text.split(SPLIT, 1)
    return [Paragraph(head.strip(), ParagraphStyle(f"split_head_{r}_{c}", parent=style, alignment=2, spaceAfter=2,
                                                   fontName="calibri")),
            Paragraph(desc.strip(), ParagraphStyle(f"split_desc_{r}_{c}", parent=style, alignment=0))]


def build(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    if result is None:
        raise RowError(f"{row.where}: a table needs a query in column QRY_TXT")
    table = _table_data(row, result)
    commands = parse_table_style(row.table_style, row.where)
    config = dynamic.load(row.dynamic_style, row.where)
    commands += dynamic.row_rule_styles(config, table)
    commands += dynamic.cell_rule_styles(config, table)
    charts = _chart_columns(row)
    rows, cols = len(table), len(table[0])
    first_col = [r[0] if r else "" for r in table]
    second_col = [r[1] if len(r) > 1 else "" for r in table]
    cells = []
    for i, line in enumerate(table):
        out = []
        for j, cell in enumerate(line):
            style = cell_style(commands, i, j, rows, cols)
            if j in charts:
                out.append(_chart_cell(row, ctx, charts[j], first_col[i], second_col[i], style, i, j))
            else:
                text = escape_amp(dynamic.format_cell(config, str(cell), j, i))
                out.append(_text_cell(text, style, i, j))
        cells.append(out)
    heights = [float(row.element_height)] * rows if row.element_height else None
    flowable = Table(cells, colWidths=_widths(row, width), rowHeights=heights, spaceBefore=0, spaceAfter=0)
    flowable.setStyle(TableStyle(commands))
    if row.h_align.strip():
        flowable.hAlign = row.h_align.strip().upper()
    flowable.splitByRow = True
    return [flowable]
