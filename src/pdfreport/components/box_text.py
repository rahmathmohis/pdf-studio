"""box_text: a paragraph inside a bordered, filled box.

Column use: ELMNT_WDTH is the box's left margin, ELMNT_HGHT is the box width, SPC_HGHT the space before and after.
"""
from __future__ import annotations

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from pdfreport.components.common import escape_amp, paragraph_style, to_color
from pdfreport.components.context import Context
from pdfreport.components.text import first_cell_text
from pdfreport.data.access import Result
from pdfreport.metadata.rows import LayoutRow


def build(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    size = float(row.need("font_size"))
    pad = float(row.need("box_pad"))
    border_width = float(row.need("box_border_width"))
    space = float(row.need("space_height"))
    colors = {name: to_color(row.need(field), row.where, col) for name, field, col in
              (("border", "box_border_color", "BX_BRDR_CLR"), ("back", "box_background", "BX_BG_CLR"),
               ("text", "text_color", "TXT_CLR"))}
    style = paragraph_style("box_text", fontName=row.need("font_name"), fontSize=size, leading=size * 1.2,
                            alignment=TA_CENTER if row.need("align") == "CENTER" else TA_LEFT,
                            spaceBefore=0, spaceAfter=0, textColor=colors["text"])
    box_width = float(row.element_height) if row.element_height else width
    left = float(row.element_width) if row.element_width else 0.0
    box = Table([[Paragraph(escape_amp(first_cell_text(result)), style)]], colWidths=[box_width],
                spaceBefore=max(space, 0), spaceAfter=space)
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors["back"]), ("BOX", (0, 0), (-1, -1), border_width, colors["border"]),
        ("TOPPADDING", (0, 0), (-1, -1), max(0, pad - size * 0.15)), ("BOTTOMPADDING", (0, 0), (-1, -1), pad + size * 0.15),
        ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    rest = width - left - box_width
    cells = ([Spacer(left, 1)] if left > 0 else []) + [box, Spacer(rest, 1)]
    widths = ([left] if left > 0 else []) + [box_width, rest]
    outer = Table([cells], colWidths=widths)
    outer.setStyle(TableStyle([(side, (0, 0), (-1, -1), 0) for side in
                               ("TOPPADDING", "BOTTOMPADDING", "LEFTPADDING", "RIGHTPADDING")]))
    return [outer]
