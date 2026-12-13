"""Turn a value typed in a form (or proposed by the assistant) into what the column stores."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from pdfreport.designer import codecs, schema
from pdfreport.designer.columns import columns
from pdfreport.designer.draft import LAYOUT
from pdfreport.errors import RowError

CODED = {*schema.OBJECTS, *schema.LISTS, *schema.COMPLEX}


def coerce(table: str, column: str, value: Any) -> Any:
    info = columns()[table].get(column)
    if info is None:
        raise RowError(f"{column} is not a column of the {table} table")
    if table == LAYOUT and column in CODED:
        stored = codecs.encode(column, value)
    elif value in (None, ""):
        return None
    elif info.kind == "number":
        try:
            stored = Decimal(str(value))
        except InvalidOperation:
            raise RowError(f"{column}: '{value}' is not a number") from None
        if not stored.is_finite():
            raise RowError(f"{column}: '{value}' is not a number")
        return stored
    else:
        stored = str(value)
    if stored is not None and info.length and len(stored) > info.length:
        raise RowError(f"{column}: {len(stored)} characters, the column holds at most {info.length}")
    return stored
