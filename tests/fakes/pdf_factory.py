"""Tiny reportlab PDFs for the validator tests: text pages with a y-separable header,
tabulated pages, and contract-page slices. Mirrors tests/test_compare.py's style.

Page geometry (letter 612x792, Helvetica 12): a line drawn at reportlab y=770 lands at
pymupdf block y0 ~9; y=700 -> y0 ~79. Tests use a y threshold of 50 to split them.
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph

Y_HEADER = 770          # reportlab y for the page header (pymupdf y0 ~ 9)
Y_BODY = 700            # first body line (pymupdf y0 ~ 79)
Y_STEP = 20             # between body lines
Y_FOOTER = 20
Y_MARKER = 745          # the contract heading line of a contract page (pymupdf y0 ~ 35, inside the header band)
Y_THRESHOLD = 50        # splits header blocks (y0 < 50) from body blocks


def text_pdf(path: Path, *, header: str | None = "Quarterly Report Header", body: list[str] | None = None,
             pages: int = 1, footer: str = "Page 1 of 1") -> Path:
    """A one- or multi-page text page: an optional header line, body lines, page footer."""
    body = body or ["Body paragraph one.", "Body paragraph two."]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(612, 792))
    c.setFont("Helvetica", 12)
    for page in range(1, pages + 1):
        if header:
            c.drawString(60, Y_HEADER, header)
        for i, line in enumerate(body):
            c.drawString(60, Y_BODY - i * Y_STEP, line)
        if footer:
            c.setFont("Helvetica", 10)
            c.drawString(250, Y_FOOTER, footer)
            c.setFont("Helvetica", 12)
        c.showPage()
    c.save()
    return path


def _table(path: Path, table: list[list[str]]) -> Path:
    """A page whose only content is one bordered table."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    story = []
    data = [list(row) for row in table]
    t = Table(data, colWidths=[120, 80] * (max(1, len(data[0]) // 2)),
              style=TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    story.append(Spacer(1, 120))
    story.append(t)
    doc.build(story)
    return path


def table_pdf(path: Path, tables: list[list[list[str]]]) -> Path:
    """One page per table; each table is [headers, row, ...]."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = [path.with_name(f"{path.stem}__{i}.pdf") for i in range(len(tables))]
    for part, table in zip(parts, tables):
        _table(part, table)
    if len(parts) == 1:
        parts[0].replace(path)
    else:
        import pymupdf
        docs = [pymupdf.open(str(p)) for p in parts]
        out = pymupdf.open()
        for d in docs:
            out.insert_pdf(d)
        out.save(str(path))
        out.close()
        for d in docs:
            d.close()
        for p in parts:
            p.unlink(missing_ok=True)
    return path


def contract_pdf(path: Path, contracts: list[dict], *, first_line: str = "Provider page") -> Path:
    """A provider/logo page, then one page per contract starting with the boundary
    line "[<seq>. <name>]" (what `contract_header_regex` matches on the first line)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(612, 792))
    c.setFont("Helvetica", 12)
    c.drawString(60, Y_BODY, first_line)
    c.showPage()
    for pc in contracts:
        c.drawString(60, Y_MARKER, f"[{pc['cntrct_seq_nbr']}. {pc['cntrct_nm']}] Overall Summary")      # the heading line in the header band, as in the rendered report
        c.drawString(60, Y_BODY - Y_STEP, f"Contract {pc['cntrct_id']} body text.")
        c.showPage()
    c.save()
    return path


def paragraph_pages(path: Path, lines_per_page: list[list[str]]) -> Path:
    """Pages of plain paragraphs, for page-range bounds tests."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(612, 792))
    c.setFont("Helvetica", 12)
    for page_lines in lines_per_page:
        for i, line in enumerate(page_lines):
            c.drawString(60, Y_BODY - i * Y_STEP, line)
        c.showPage()
    c.save()
    return path
