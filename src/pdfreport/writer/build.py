"""Build the final PDF: all parts in one document, with the 'Page n of N' footer drawn once the page count is known."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import BaseDocTemplate

from pdfreport.layout.part import PartLayout
from pdfreport.writer.numbers import draw_page_number


@dataclass(frozen=True)
class Footer:
    text: str            # 'Page {actual_page_number} of {total_pages}'
    x: float
    y: float
    font_name: str
    font_size: float
    color: str
    skip: frozenset[int]  # zero-based pages that carry no number (and are not counted)


def _numbered_canvas(footer: Footer | None, own: dict):
    class NumberedCanvas(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._states: list[dict] = []

        def showPage(self):
            self._states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            skip = footer.skip if footer else frozenset()
            total = sum(1 for i, st in enumerate(self._states) if i not in skip and st.get("_part_key", "") not in own)
            per_part: dict[str, int] = {}
            for state in self._states:
                per_part[state.get("_part_key", "")] = per_part.get(state.get("_part_key", ""), 0) + 1
            number, seen = 0, {}
            for index, state in enumerate(self._states):
                self.__dict__.update(state)
                key = state.get("_part_key", "")
                if key in own:
                    seen[key] = seen.get(key, 0) + 1
                    draw_page_number(self, own[key], seen[key], per_part[key])
                elif footer and index not in skip:
                    number += 1
                    self.setFont(footer.font_name, footer.font_size)
                    self.setFillColor(HexColor(footer.color))
                    self.drawString(footer.x, footer.y, footer.text.format(actual_page_number=number, total_pages=total))
                super().showPage()
            super().save()
    return NumberedCanvas


def write_pdf(parts: list[PartLayout], footer: Footer | None, path: Path) -> int:
    """Write the document; returns the page count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(path), pagesize=letter, pageCompression=1)
    doc.addPageTemplates([t for part in parts for t in part.templates])
    story = []
    for i, part in enumerate(parts):
        if i:
            from reportlab.platypus import NextPageTemplate, PageBreak
            story += [NextPageTemplate(part.templates[0].id), PageBreak()]
        story += part.story
    doc.build(story, canvasmaker=_numbered_canvas(footer, {p.key: p.page_number for p in parts if p.page_number}))
    return doc.page
