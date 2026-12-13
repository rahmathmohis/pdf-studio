"""Frame objects that remember where their content ended, and the border/header painters for page callbacks."""
from __future__ import annotations

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.platypus import Frame

from pdfreport.metadata.settings import HeaderLine, HeaderLogo, HeaderText

PAGE_HEIGHT = 792.0
ENTITY = re.compile(r"&#?\w+;")


class BorderFrame(Frame):
    """A frame with no padding that records the y where its content ended, for the border."""

    def __init__(self, x: float, y: float, width: float, height: float, frame_id: str,
                 border_width: float, border_color: str, border_sides: tuple[str, ...]):
        super().__init__(x, y, width, height, id=frame_id, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.border_width, self.border_color, self.border_sides = border_width, border_color, border_sides
        self.content_bottom: float | None = None

    def add(self, flowable, canv, trySplit=0):
        added = super().add(flowable, canv, trySplit)
        self.content_bottom = self._y
        return added


def _stroke(color: str):
    if color.startswith("#"):
        return HexColor(color)
    return getattr(colors, color, colors.black)


def draw_borders(canvas, frames: list[BorderFrame]) -> None:
    """Border sides from the frame top down to the end of its content, for frames that have content."""
    canvas.saveState()
    for frame in frames:
        if not frame.border_width or frame.border_width <= 0 or not frame.content_bottom:
            continue
        canvas.setStrokeColor(_stroke(frame.border_color))
        canvas.setLineWidth(frame.border_width)
        top, bottom = frame._y1 + frame._height, frame.content_bottom
        left, right = frame._x1, frame._x1 + frame._width
        if "left" in frame.border_sides:
            canvas.line(left, top, left, bottom)
        if "right" in frame.border_sides:
            canvas.line(right, top, right, bottom)
        if "top" in frame.border_sides:
            canvas.line(left, top, right, top)
        if "bottom" in frame.border_sides:
            canvas.line(left, bottom, right, bottom)
    canvas.restoreState()


def _rgb(color: str) -> tuple[float, float, float]:
    text = color.lstrip("#")
    if len(text) < 6:
        return 0.0, 0.0, 0.0
    return int(text[0:2], 16) / 255, int(text[2:4], 16) / 255, int(text[4:6], 16) / 255


def draw_header(canvas, texts: list[tuple[HeaderText, str]], lines: tuple[HeaderLine, ...], logo: HeaderLogo | None,
                images_dir: Path) -> None:
    """Header text (already resolved), rules and the logo. y positions are measured from the top of the page."""
    canvas.saveState()
    for item, content in texts:
        canvas.setFont(item.font_name, item.font_size)
        canvas.setFillColorRGB(*_rgb(item.color))
        text = ENTITY.sub(lambda m: html.unescape(m.group(0)), content)
        y = PAGE_HEIGHT - item.y_from_top
        {"center": canvas.drawCentredString, "right": canvas.drawRightString}.get(item.align, canvas.drawString)(item.x, y, text)
    for line in lines:
        canvas.setStrokeColorRGB(*_rgb(line.color))
        canvas.setLineWidth(line.thickness)
        y = PAGE_HEIGHT - line.y_from_top
        canvas.line(line.x_start, y, line.x_end, y)
    if logo:
        canvas.drawImage(str(images_dir / logo.image), logo.x, PAGE_HEIGHT - logo.y_from_top - logo.height,
                         width=logo.width, height=logo.height, preserveAspectRatio=True, mask="auto")
    canvas.restoreState()
