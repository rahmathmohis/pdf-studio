"""Page number text from a part's PAGE_NUM_CNFG."""
from __future__ import annotations

from reportlab.lib.colors import HexColor

from pdfreport.metadata.settings import PageNumber

PAGE_WIDTH = 612.0


def _segments(cfg: PageNumber, current: int, total: int) -> list[tuple[str, bool]]:
    """(text, bold) pieces of the format. Only the two numbers are bold, and only when bold_numbers is set."""
    if not cfg.bold_numbers:
        return [(cfg.format.format(current=current, total=total), False)]
    before, rest = cfg.format.split("{current}", 1)
    between, after = rest.split("{total}", 1)
    return [(before, False), (str(current), True), (between, False), (str(total), True), (after, False)]


def draw_page_number(canvas, cfg: PageNumber, current: int, total: int) -> None:
    pieces = [(t, cfg.font_name + "b" if bold else cfg.font_name) for t, bold in _segments(cfg, current, total) if t]
    width = sum(canvas.stringWidth(t, font, cfg.font_size) for t, font in pieces)
    x = cfg.x if cfg.x is not None else (PAGE_WIDTH - width) / 2
    canvas.setFillColor(HexColor(cfg.color) if cfg.color.startswith("#") else HexColor("#000000"))
    for text, font in pieces:
        canvas.setFont(font, cfg.font_size)
        canvas.drawString(x, cfg.y, text)
        x += canvas.stringWidth(text, font, cfg.font_size)
