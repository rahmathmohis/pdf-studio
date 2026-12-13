"""TBL_STYL_DYNMC: styles and number formats that depend on the data in the table.

Three forms live in the same column (all JSON):
  row rules   {"row_rules": [{"condition_column", "condition_value", "row_range", "style"}]}
  cell rules  {"columns": [..] | "column": n, "conditions": {"> 0": "BACKGROUND,#33CC33~TEXTCOLOR,white"}}
  formats     {"column": n, "format": {"< 0": "({abs})"}}
"""
from __future__ import annotations

import re
from typing import Any

from reportlab.lib import colors
from reportlab.lib.colors import HexColor

from pdfreport.metadata.parse import json_cell

NUMERIC_OPS = ("<", ">", "=", "!")


def load(text: str, where: str) -> dict:
    """The parsed config; the 'Y' flag some rows carry, and an empty cell, mean no rules."""
    if not text.strip() or text.strip() == "Y":
        return {}
    config = json_cell(text, where, "TBL_STYL_DYNMC")
    return config if isinstance(config, dict) else {}


_OPS = {"==": lambda a, b: a == b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, "!=": lambda a, b: a != b,
        ">": lambda a, b: a > b, "<": lambda a, b: a < b, "= ": lambda a, b: a == b}
CELL_OPS = ("==", ">=", "<=", "!=", ">", "<")
ROW_OPS = CELL_OPS + ("= ",)


def _compare(op_text: str, number: float, prefixes: tuple[str, ...]) -> bool | None:
    """Evaluate '== 5', '>= 3', '< 0' ... against `number`. None when the text has no such operator.
    Raises ValueError when the operand is not a number."""
    for op in prefixes:
        if op_text.startswith(op):
            return _OPS[op](number, float(op_text[len(op):].strip()))
    return None


def _row_condition(condition: str, text: str) -> bool:
    if any(op in condition for op in NUMERIC_OPS):
        clean = re.sub(r"[^\d.-]", "", text.replace(",", ""))
        if clean and clean not in ("-", "."):
            try:
                met = _compare(condition, float(clean), ROW_OPS)
            except ValueError:
                met = None
            if met:
                return True
    lower, cond = text.lower(), condition
    for prefix, test in (("contains:", lambda t, s: s in t), ("equals:", lambda t, s: t == s),
                         ("startswith:", lambda t, s: t.startswith(s)), ("endswith:", lambda t, s: t.endswith(s))):
        if cond.startswith(prefix):
            return test(lower, cond[len(prefix):].lower())
    if not any(op in cond for op in NUMERIC_OPS):
        return cond.lower() in lower
    return False


def _rows_in_range(row_range: Any, count: int) -> list[int]:
    if row_range == -1:
        return [count - 1] if count else []
    if row_range == "data":
        return list(range(1, count))
    if isinstance(row_range, list) and len(row_range) == 2:
        start, end = (count + v if v < 0 else v for v in row_range)
        return list(range(max(0, start), min(count, end + 1)))
    return list(range(count))


def row_rule_styles(config: dict, data: list[list[str]]) -> list[tuple]:
    """Whole-row styles for the rows that meet each rule."""
    styles: list[tuple] = []
    cols = len(data[0]) if data else 0
    for rule in config.get("rules", config.get("row_rules", [])):
        column = rule.get("condition_column", 0)
        if column >= cols:
            continue
        for r in _rows_in_range(rule.get("row_range", "all"), len(data)):
            if not _row_condition(str(rule.get("condition_value", "")), str(data[r][column])):
                continue
            style = rule.get("style", "")
            if isinstance(style, dict):
                styles += _dict_style(style, r, cols)
            else:
                for part in style.split("~"):
                    if "," in part:
                        cmd, value = (s.strip() for s in part.split(",", 1))
                        styles += [(cmd, (c, r), (c, r), value) for c in range(cols)]
    return styles


def _dict_style(style: dict, row: int, cols: int) -> list[tuple]:
    out = []
    for c in range(cols):
        cell = ((c, row), (c, row))
        if "background_color" in style:
            out.append(("BACKGROUND", *cell, style["background_color"]))
        if "text_color" in style:
            out.append(("TEXTCOLOR", *cell, style["text_color"]))
        if str(style.get("font_weight", "")).lower() == "bold":
            out.append(("FONTNAME", *cell, "Helvetica-Bold"))
        if "font_size" in style:
            out.append(("FONTSIZE", *cell, int(style["font_size"])))
        if "alignment" in style:
            out.append(("ALIGN", *cell, str(style["alignment"]).upper()))
    return out


def _text_condition(key: str, text: str) -> bool:
    if key.startswith("=="):
        return text == key.split("==")[1].strip().strip("\"'")
    if key.startswith("!="):
        return text != key.split("!=")[1].strip().strip("\"'")
    if key.startswith("contains"):
        return key.split("contains")[1].strip().strip("\"'") in text
    return False


def _cell_condition(key: str, text: str) -> bool:
    """Numeric comparison when the cell reads as a number, otherwise ==, != or contains on the text."""
    try:
        number = float(text.replace("$", "").replace(",", "").replace("%", ""))
        return bool(_compare(key, number, CELL_OPS))
    except ValueError:
        return _text_condition(key, text)


def _style_value(value: str):
    if value.startswith("#"):
        return HexColor(value)
    return getattr(colors, value.lower(), value)


def cell_rule_styles(config: dict, data: list[list[str]]) -> list[tuple]:
    """Per-cell styles from the first matching condition. The first table row is never styled."""
    if "columns" in config and "conditions" in config:
        targets, conditions = config["columns"], config["conditions"]
    elif "column" in config and "conditions" in config:
        targets, conditions = [config["column"]], config["conditions"]
    else:
        targets, conditions = None, config
    styles: list[tuple] = []
    for i, row in enumerate(data):
        if i == 0:
            continue
        for j, cell in enumerate(row):
            if targets:
                if isinstance(targets[0], int):
                    if j not in targets:
                        continue
                elif j >= len(data[0]) or str(data[0][j]).strip() not in targets:
                    continue
            text = str(cell).strip()
            for key, style in conditions.items():
                if not isinstance(style, str) or not _cell_condition(key, text):
                    continue
                for part in style.split("~"):
                    if "," in part:
                        cmd, value = part.split(",", 1)
                        styles.append((cmd.strip().upper(), (j, i), (j, i), _style_value(value.strip())))
                break
    return styles


def format_cell(config: dict, value: str, column: int, row: int) -> str:
    """Display text for one cell from a {"column": n, "format": {...}} rule; unchanged when no rule applies."""
    if row == 0 or config.get("column") != column or "format" not in config:
        return value
    try:
        number = float(value.replace("$", "").replace(",", "").replace("%", "").replace("(", "").replace(")", "").strip())
    except ValueError:
        return value
    for key, template in config["format"].items():
        try:
            met = _compare(key, number, CELL_OPS)
        except ValueError:
            return value
        if met:
            if number == int(number):
                return template.replace("{abs}", f"{abs(int(number)):,}").replace("{}", f"{int(number):,}")
            return template.replace("{abs}", f"{abs(number):,.1f}").replace("{}", f"{number:,.2f}")
    return value
