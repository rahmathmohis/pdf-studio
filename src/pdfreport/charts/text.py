"""Text helpers shared by the charts: <b>/<i>/<u> tags and font choice."""
from __future__ import annotations

import re
from typing import NamedTuple

REPORT_FONT = "calibri"        # matplotlib family of the registered Calibri files
FALLBACK_FONT = "DejaVu Sans"  # ships with matplotlib, covers symbols such as the diamond

_BOLD = re.compile(r"<b>(.*?)</b>")
_ITALIC = re.compile(r"<i>(.*?)</i>")
_UNDERLINE = re.compile(r"<u>(.*?)</u>")
_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")


class Styled(NamedTuple):
    """Text without tags plus the matplotlib style that the tags asked for."""
    text: str
    family: str
    weight: str
    style: str
    underline: bool


def unescape_unicode(text: str) -> str:
    """Turn a literal backslash-u escape written in a cell (for example the diamond) into the character."""
    return _ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), text)


def resolve_font(text: str, preferred: str = REPORT_FONT) -> str:
    """`preferred` for plain ASCII text, DejaVu Sans when the text has any other character."""
    return preferred if str(text).isascii() else FALLBACK_FONT


def font_for(text: str) -> str:
    """Font family for text that is drawn without tags (labels, ticks)."""
    return resolve_font(unescape_unicode(str(text)))


def parse_styled(raw: str) -> Styled:
    """Strip <b>, <i>, <u> pairs and return the style they ask for.

    Bold and italic only change weight/style. Legacy also set the family names 'calibrib',
    'calibrii' and 'calibriz'; those are file names, the Calibri files are all registered as
    family 'calibri', so matplotlib never matched them and drew DejaVu Sans. The output is kept
    pixel-identical by naming DejaVu Sans directly for any tagged text.
    """
    text = unescape_unicode(raw)
    bold = "<b>" in text and "</b>" in text
    italic = "<i>" in text and "</i>" in text
    underline = "<u>" in text and "</u>" in text
    if bold:
        text = _BOLD.sub(r"\1", text)
    if italic:
        text = _ITALIC.sub(r"\1", text)
    if underline:
        text = _UNDERLINE.sub(r"\1", text)
    preferred = FALLBACK_FONT if (bold or italic) else REPORT_FONT
    return Styled(text, resolve_font(text, preferred), "bold" if bold else "normal",
                  "italic" if italic else "normal", underline)
