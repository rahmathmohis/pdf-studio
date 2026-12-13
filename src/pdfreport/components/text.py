"""text: the first cell of the query result as one paragraph."""
from __future__ import annotations

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import Paragraph

from pdfreport.components.common import escape_amp, paragraph_style
from pdfreport.components.context import Context
from pdfreport.data.access import Result
from pdfreport.metadata.rows import LayoutRow

NO_CONTENT = "No content available"


def first_cell_text(result: Result | None) -> str:
    return NO_CONTENT if result is None or not result.rows else str(result.first)


def build(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    size = float(row.need("font_size"))
    style = paragraph_style(
        "text", fontName=row.need("font_name"), fontSize=size, leading=size * 1.2, spaceBefore=0, spaceAfter=0,
        alignment=TA_CENTER if row.need("align").upper() == "CENTER" else TA_LEFT,
        leftIndent=row.left_pad or 0, rightIndent=row.right_pad or 0)
    return [Paragraph(escape_amp(first_cell_text(result)), style)]
