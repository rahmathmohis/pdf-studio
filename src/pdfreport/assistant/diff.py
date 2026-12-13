"""What a proposal changes, row by row, in words a person can check."""
from __future__ import annotations

import json
from typing import Any

from pdfreport.designer import codecs
from pdfreport.designer.draft import LAYOUT, NOT_EDITABLE, Draft

CODED = codecs.schema.OBJECTS.keys() | codecs.schema.LISTS.keys() | codecs.schema.COMPLEX.keys()


def _show(table: str, column: str, value: Any) -> Any:
    if value is None:
        return None
    shown = codecs.decode(column, value) if table == LAYOUT and column in CODED else value
    if hasattr(shown, "is_finite"):
        shown = float(shown) if shown != shown.to_integral_value() else int(shown)
    return shown if isinstance(shown, (int, float, str, list, dict)) else str(shown)


def _same(a: Any, b: Any) -> bool:
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def _where(entry) -> str:
    d = entry.data
    return f"{entry.table} page {d['PAGE_NMBR']}, frame {d['FRM_NUM']}, row {d['ROW_ORDR']}"


def diff(before: Draft, after: Draft) -> list[dict]:
    """Added, deleted and changed rows. Rows are matched by their id, which copies keep."""
    old = {e.id: e for e in before.entries}
    new = {e.id: e for e in after.entries}
    out: list[dict] = []
    for i, e in new.items():
        if i not in old:
            out.append({"change": "added", "row": _where(e), "fields": {c: _show(e.table, c, v) for c, v in e.data.items()
                                                                          if v is not None and c not in NOT_EDITABLE}})
    for i, e in old.items():
        if i not in new:
            out.append({"change": "deleted", "row": _where(e), "summary": str(e.data.get("CMPNT_TYPE") or "chart settings")})
    for i, e in new.items():
        if i in old:
            fields = {}
            for c, v in e.data.items():
                a, b = _show(e.table, c, old[i].data.get(c)), _show(e.table, c, v)
                if c not in NOT_EDITABLE and not _same(a, b):
                    fields[c] = {"from": a, "to": b}
            if fields:
                moved = any(c in fields for c in ("PAGE_NMBR", "FRM_NUM", "ROW_ORDR"))
                out.append({"change": "moved" if moved and len(fields) <= 3 else "changed",
                            "row": _where(old[i]), "fields": fields})
    return out
