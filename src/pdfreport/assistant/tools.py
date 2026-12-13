"""The assistant's read-only tools. None of them returns query results or touches the database."""
from __future__ import annotations

import re
from typing import Any, Callable

from pdfreport.data.guard import check_read_only
from pdfreport.data.template import compile_template
from pdfreport.designer import codecs, schema, validate
from pdfreport.designer.draft import LAYOUT, Draft, Entry
from pdfreport.errors import ConfigError, QueryError, RowError

LIMIT_TEXT = 3000
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
DIGITS = re.compile(r"\d{6,}")
DryRun = Callable[[str], list[str]]          # sql -> column names (raises QueryError); only present when connected


def redact(text: str) -> str:
    """Remove e-mail addresses and long digit runs (possible identifiers) from the user's request."""
    return DIGITS.sub("[number]", EMAIL.sub("[email]", text))


def _key(e: Entry) -> str:
    d = e.data
    return f"{e.table} page={d['PAGE_NMBR']} frame={d['FRM_NUM']} order={d['ROW_ORDR']}"


def _short(text: Any, n: int = 90) -> str:
    return " ".join(str(text or "").split())[:n]


def outline_line(e: Entry) -> str:
    d = e.data
    if e.table == LAYOUT:
        header = codecs.decode("HDR_TXT_CNFG", d.get("HDR_TXT_CNFG")) or {}
        note = f" [page header text: {_short(header.get('text'), 70)}]" if header.get("text") else ""
        return f"{_key(e)} {d.get('CMPNT_TYPE')} section={d['PAGE_SUB_AREA_NM']} :: {_short(d.get('QRY_TXT'))}{note}"
    return f"{_key(e)} chart settings :: {_short(d.get('TITLE') or d.get('GRPH_QRY'))}"


def outline(draft: Draft, page: int | None = None, kind: str | None = None, contains: str | None = None) -> list[str]:
    lines = []
    for e in draft.entries:
        if page is not None and str(e.data["PAGE_NMBR"]) != str(page):
            continue
        if kind and str(e.data.get("CMPNT_TYPE") or "chart").lower().replace("_optnl", "") != kind.lower():
            continue
        line = outline_line(e)
        if contains and contains.lower() not in (line + " " + str(e.data.get("QRY_TXT") or "")).lower():
            continue
        lines.append(line)
    return lines


def get_row(draft: Draft, table: str, page: int, frame: int, order: Any) -> dict[str, Any]:
    from pdfreport.assistant.ops import Op, _find
    entry = _find(draft, Op("update_row", table, {"page": page, "frame": frame, "order": order}), "get_row")
    out = {}
    for column, value in entry.data.items():
        if value in (None, "") or column.startswith("EDL_") or column == "KF_TMS":
            continue
        shown = codecs.decode(column, value) if entry.table == LAYOUT and column in codecs.schema.OBJECTS | codecs.schema.LISTS | codecs.schema.COMPLEX else value
        out[column] = shown if not isinstance(shown, str) else shown[:LIMIT_TEXT]
    return out


def get_schema(component: str | None) -> dict[str, Any]:
    description = schema.describe()
    if component:
        if component not in description["components"]:
            raise RowError(f"unknown component '{component}'; choose from {sorted(description['components'])}")
        return {"component": component, "columns": description["components"][component]}
    return {"components": sorted(description["components"]), "settings_columns": description["settings"],
            "object_columns": description["objects"], "list_columns": description["lists"],
            "chart_settings_columns": description["chart"]}


def check_sql(sql: str, db: str, dry_run: DryRun | None) -> dict[str, Any]:
    """The same checks a stored query gets: compile, one read-only SELECT, then (when connected) a dry run for column names."""
    try:
        compiled = compile_template(sql.strip(), db, validate.VALUES)
        check_read_only(compiled.sql)
    except (QueryError, ConfigError, RowError) as exc:
        return {"ok": False, "error": str(exc)}
    if dry_run is None:
        return {"ok": True, "dry_run": "not run (no database connection)"}
    try:
        return {"ok": True, "columns": dry_run(sql)}
    except (QueryError, ConfigError) as exc:
        return {"ok": False, "error": str(exc)}


def run_tool(name: str, args: dict[str, Any], draft: Draft, db: str, dry_run: DryRun | None) -> Any:
    if not isinstance(args, dict):
        raise RowError(f"{name}: args must be an object")
    wanted = {"list_rows": {"page", "type", "contains"}, "get_row": {"table", "page", "frame", "order"},
              "get_schema": {"component"}, "check_sql": {"sql"}}
    if name not in wanted:
        raise RowError(f"unknown tool '{name}'; tools are {sorted(wanted)}")
    extra = set(args) - wanted[name]
    if extra:
        raise RowError(f"{name}: unknown argument(s) {sorted(extra)}; allowed {sorted(wanted[name])}")
    if name == "list_rows":
        return outline(draft, args.get("page"), args.get("type"), args.get("contains"))
    if name == "get_row":
        return get_row(draft, args.get("table", LAYOUT), args["page"], args["frame"], args["order"])
    if name == "get_schema":
        return get_schema(args.get("component"))
    return check_sql(str(args.get("sql", "")), db, dry_run)
