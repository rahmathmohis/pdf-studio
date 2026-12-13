"""Parsers for metadata cells. A bad cell raises RowError naming the row and the column."""
from __future__ import annotations

import ast
from typing import Any

from pdfreport.charts.spec import ChartSpec
from pdfreport.errors import RowError


def _fail(spec: ChartSpec, column: str, reason: str) -> RowError:
    return RowError(f"{spec.where}: column {column} {reason}")


def cell(spec: ChartSpec, column: str) -> Any:
    """The raw value of a column; a column missing from the metadata row is an error."""
    if column not in spec.meta:
        raise _fail(spec, column, "is missing from the chart metadata row")
    return spec.meta[column]


def text(spec: ChartSpec, column: str) -> str:
    """A text cell; an empty cell is ''."""
    value = cell(spec, column)
    return "" if value is None else str(value)


def number(spec: ChartSpec, column: str) -> float:
    """A required numeric cell as float."""
    value = cell(spec, column)
    if value is None or value == "":
        raise _fail(spec, column, "is empty but a number is required")
    try:
        return float(value)
    except (TypeError, ValueError):
        raise _fail(spec, column, f"must be a number, got {value!r}") from None


def integer(spec: ChartSpec, column: str) -> int:
    """A required whole-number cell (0/1 flags, widths, paddings) as int."""
    value = number(spec, column)
    if value != int(value):
        raise _fail(spec, column, f"must be a whole number, got {cell(spec, column)!r}")
    return int(value)


def optional_number(spec: ChartSpec, column: str) -> float | None:
    """A numeric cell that may be empty (None or NaN means 'not set')."""
    value = cell(spec, column)
    if value is None or value == "":
        return None
    result = number(spec, column)
    return None if result != result else result


def to_float(spec: ChartSpec, column: str, value: Any, what: str) -> float:
    """float() of one field taken out of a list cell, with a message that names the column."""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise _fail(spec, column, f"{what} must be a number, got {value!r}") from None


def to_int(spec: ChartSpec, column: str, value: Any, what: str) -> int:
    """int() of one field taken out of a list cell, with a message that names the column."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise _fail(spec, column, f"{what} must be a whole number, got {value!r}") from None


def fields(spec: ChartSpec, column: str, count: int, *, strip: bool = False, separator: str = ",") -> list[str]:
    """Split a comma-list cell and require at least `count` fields.

    Legacy does not strip blanks around the fields (except the COLORS of area/horizontal charts),
    so `strip` is explicit.
    """
    parts = text(spec, column).split(separator)
    if strip:
        parts = [p.strip() for p in parts]
    if len(parts) < count:
        raise _fail(spec, column, f"needs {count} comma-separated fields, got {len(parts)}: {text(spec, column)!r}")
    return parts


def literal(spec: ChartSpec, column: str, kind: type | tuple[type, ...]) -> Any:
    """A python-literal cell (list, dict, ...) of the expected type."""
    raw = text(spec, column)
    try:
        value = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        raise _fail(spec, column, f"is not a valid python literal: {raw!r}") from None
    if not isinstance(value, kind):
        names = kind.__name__ if isinstance(kind, type) else " or ".join(k.__name__ for k in kind)
        raise _fail(spec, column, f"must be a {names}, got {raw!r}")
    return value


def pair(spec: ChartSpec, column: str) -> list:
    """A literal list with at least two entries, e.g. TIC_LEN '[15,7]'."""
    value = literal(spec, column, (list, tuple))
    if len(value) < 2:
        raise _fail(spec, column, f"needs two entries, got {text(spec, column)!r}")
    return list(value)


def controls(spec: ChartSpec) -> dict:
    """CHRT_CNTRLS as a dict; an empty cell means no controls."""
    if not text(spec, "CHRT_CNTRLS").strip():
        return {}
    return literal(spec, "CHRT_CNTRLS", dict)


def rotation(spec: ChartSpec, column: str, value: str) -> str | float:
    """A text rotation field: 'vertical'/'horizontal' or degrees."""
    if value in ("vertical", "horizontal"):
        return value
    return to_float(spec, column, value, "rotation")


def run_query(spec: ChartSpec, column: str, sql: str, extras: dict | None = None) -> list[tuple]:
    """Run chart SQL through the spec; `column` names where the SQL came from, for errors."""
    if not sql or not sql.strip():
        raise RowError(f"{spec.where}: {column} is empty but the chart needs it")
    return spec.query(sql, extras)
