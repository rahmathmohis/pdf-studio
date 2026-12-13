"""TBL_STYL: 'CMD,col,row,col,row,value~CMD,...' -> ReportLab TableStyle commands, and per-cell paragraph styles."""
from __future__ import annotations

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle

from pdfreport.components.common import paragraph_style
from pdfreport.errors import RowError

LINE_COMMANDS = {"GRID", "BOX", "LINEBELOW", "LINEABOVE", "LINEBEFORE", "LINEAFTER"}
ALIGN = {"LEFT": 0, "CENTER": 1, "CENTRE": 1, "RIGHT": 2, "JUSTIFY": 4}


def _color(text: str):
    if text.startswith("#"):
        return HexColor(text)
    return getattr(colors, text, text)


def _value(text: str):
    if text.startswith("#"):
        return HexColor(text)
    if hasattr(colors, text):
        return getattr(colors, text)
    if text.isdigit():
        return int(text)
    if text.replace(".", "", 1).isdigit():
        return float(text)
    return text


def _dash(parts: list[str], index: int) -> list[float]:
    """The dash list '[0,10,14,100000]' that may span several comma-separated parts."""
    text, i = parts[index].strip(), index + 1
    while "]" not in text and i < len(parts):
        text += "," + parts[i].strip()
        i += 1
    return [float(x) for x in text.replace("[", "").replace("]", "").split(",") if x.strip()]


def _command(line: str) -> tuple:
    parts = line.strip().split(",")
    cmd = parts[0].strip()
    start = (int(parts[1]), int(parts[2]))
    end = (int(parts[3]), int(parts[4]))
    if len(parts) == 5:
        return (cmd, start, end)
    if cmd == "ROWBACKGROUNDS":
        found = [_color(p.strip().replace("[", "").replace("]", "")) for p in parts[5:]]
        return (cmd, start, end, [c for c in found if not isinstance(c, str)])
    if cmd == "SPAN":
        return (cmd, start, end)
    value = _value(parts[5].strip())
    if len(parts) > 6 and cmd in LINE_COMMANDS:
        color = _color(parts[6].strip())
        if len(parts) > 7:
            if parts[7].strip().startswith("["):
                return (cmd, start, end, value, color, 0, _dash(parts, 7))
            return (cmd, start, end, value, color, int(parts[7].strip()))
        return (cmd, start, end, value, color)
    return (cmd, start, end, value)


def parse_table_style(text: str, where: str) -> list[tuple]:
    """Parse TBL_STYL. A malformed entry fails with the row and the entry text."""
    commands = []
    for line in text.split("~"):
        if not line.strip() or len(line.strip().split(",")) < 5:
            continue
        try:
            commands.append(_command(line))
        except (ValueError, IndexError) as exc:
            raise RowError(f"{where}: column TBL_STYL entry {line.strip()!r} is invalid ({exc})") from None
    return commands


def cell_style(commands: list[tuple], row: int, col: int, rows: int, cols: int) -> ParagraphStyle:
    """Font, size, alignment and colour for one cell; later matching commands win."""
    kwargs: dict = {}
    for cmd, (sc, sr), (ec, er), *rest in commands:
        ec = cols - 1 if ec == -1 else cols - 2 if ec == -2 else ec
        er = rows - 1 if er == -1 else rows - 2 if er == -2 else er
        if not (sc <= col <= ec and sr <= row <= er) or not rest:
            continue
        value = rest[0]
        if cmd == "FONTNAME":
            kwargs["fontName"] = value
        elif cmd == "FONTSIZE":
            kwargs["fontSize"] = value
            kwargs["leading"] = value + 2
        elif cmd == "ALIGN":
            kwargs["alignment"] = ALIGN.get(value, 0)
        elif cmd == "TEXTCOLOR":
            kwargs["textColor"] = value
    return paragraph_style(f"cell_{row}_{col}", **kwargs)
