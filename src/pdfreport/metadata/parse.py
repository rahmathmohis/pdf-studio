"""Parsers for the encoded text cells. Every failure names the row and the column."""
from __future__ import annotations

import ast
import json
from typing import Any

from pdfreport.errors import RowError


def json_cell(text: str, where: str, column: str) -> Any:
    """Strict JSON; an empty cell gives None."""
    if not text.strip():
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RowError(f"{where}: column {column} is not valid JSON ({exc.msg} at position {exc.pos})") from None


def literal_cell(text: str, where: str, column: str) -> Any:
    """A Python literal (list or dict); an empty cell gives None."""
    if not text.strip():
        return None
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError) as exc:
        raise RowError(f"{where}: column {column} is not a valid list or dictionary ({exc})") from None


def float_list(text: str, where: str, column: str) -> list[float | None]:
    """'250,176,*' -> [250.0, 176.0, None]; '*' becomes None (fill the remaining width)."""
    out: list[float | None] = []
    for part in text.split(","):
        part = part.strip()
        if part == "*":
            out.append(None)
            continue
        try:
            out.append(float(part))
        except ValueError:
            raise RowError(f"{where}: column {column} has {part!r}, expected a number or *") from None
    return out
