"""Read-only helpers behind the Designer's publish review: compare versions, list a query's columns, check every query."""
from __future__ import annotations

from dataclasses import replace

from pdfreport.assistant.diff import diff
from pdfreport.designer.draft import LAYOUT, Draft, position
from pdfreport.errors import ConfigError, QueryError, RowError


def compare(base: Draft | None, draft: Draft) -> list[dict]:
    """What `draft` changes compared with `base`. Rows are matched by page, frame and order (ids differ between loads)."""
    if base is None:
        raise ConfigError("there is no earlier version to compare with")
    ids = {(e.table, position(e.data)): e.id for e in draft.entries}
    aligned = [replace(e, id=ids.get((e.table, position(e.data)), "old-" + e.id)) for e in base.entries]
    return diff(replace(base, entries=aligned), draft)


def columns_of(dry_run, draft: Draft, row_id: str) -> list[str]:
    """Column names the row's main query returns, from a dry run (no rows fetched)."""
    e = draft.get(row_id)
    sql = e.data.get("QRY_TXT") if e.table == LAYOUT else e.data.get("GRPH_QRY")
    if not (sql or "").strip():
        raise RowError("this row has no query")
    return dry_run(sql)


def check_queries(dry_run, draft: Draft) -> list[dict]:
    """Dry-run every main query in the draft: {row, ok, columns | error}."""
    out = []
    for e in draft.entries:
        sql = e.data.get("QRY_TXT") if e.table == LAYOUT else e.data.get("GRPH_QRY")
        if not (sql or "").strip() or (e.table == LAYOUT and e.data.get("CMPNT_TYPE", "").lower().startswith("static_image")):
            continue
        try:
            out.append({"row": e.id, "ok": True, "columns": dry_run(sql)})
        except (QueryError, ConfigError) as exc:
            out.append({"row": e.id, "ok": False, "error": str(exc)})
    return out
