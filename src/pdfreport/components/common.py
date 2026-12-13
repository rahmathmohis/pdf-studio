"""Small helpers shared by the component modules."""
from __future__ import annotations

import re

from reportlab.lib import colors
from reportlab.lib.colors import HexColor, toColor
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

from pdfreport.errors import RowError

_BARE_AMP = re.compile(r"&(?!#?\w+;)")


def escape_amp(text: str) -> str:
    """Escape an '&' that does not start an entity (data such as 'A&M'), which Paragraph would misread."""
    return _BARE_AMP.sub("&amp;", text)


def to_color(value, where: str, column: str):
    """'#RRGGBB' or a ReportLab colour name -> colour object."""
    if hasattr(value, "rgb"):
        return value
    text = str(value).strip()
    try:
        return HexColor(text) if text.startswith("#") else toColor(text)
    except (ValueError, AttributeError):
        raise RowError(f"{where}: column {column} has an unknown colour {text!r}") from None


def named_color(text: str):
    """A colour from '#hex' or a ReportLab name; None when it is neither."""
    if text.startswith("#"):
        return HexColor(text)
    return getattr(colors, text, None)


def paragraph_style(name: str, **kwargs) -> ParagraphStyle:
    """A style based on ReportLab's Normal style; every attribute Paragraph needs is present."""
    return ParagraphStyle(name, parent=getSampleStyleSheet()["Normal"], **kwargs)
