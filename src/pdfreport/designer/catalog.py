"""What the home page shows: the report templates, the providers a report can be run for, and the source data."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from pdfreport import templates
from pdfreport.designer.store import ARCHIVED, PREVIOUS, PUBLISHED
from pdfreport.errors import ConfigError

SOURCE_SCHEMA = "CRCA_ANTM_DX"
SUMMARY = "VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY"
INFORMATIONAL_SQL = re.compile(r"EPSD_INFRMTNL_IND\)?\s*=\s*'Y'", re.I)


def stamp(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else (str(value) if value is not None else None)


def etag(rows) -> str:
    """Changes whenever any stored cell of the template or page changes (names the cached thumbnail)."""
    text = json.dumps([[str(r.get(k)) for k in sorted(r)] for r in rows], sort_keys=True)
    return hashlib.sha1(text.encode()).hexdigest()[:10]


def providers(runner_engine, db: str) -> list[dict]:
    """Every provider with data, newest first by contract count. `informational` says which kind of report fits."""
    sql = (f"SELECT PRNCPL_ACCTBL_PROV_TIN, MAX(PRNCPL_ACCTBL_PROV_NM), COUNT(DISTINCT CNTRCT_ID), UPPER(EPSD_INFRMTNL_IND) "
           f"FROM {db}.{SOURCE_SCHEMA}.{SUMMARY} GROUP BY PRNCPL_ACCTBL_PROV_TIN, UPPER(EPSD_INFRMTNL_IND) "
           "ORDER BY 3 DESC, 1")
    answer = runner_engine.result(sql, ())
    merged: dict[str, dict] = {}
    for tin, name, contracts, ind in answer.rows:
        p = merged.setdefault(str(tin), {"tin": str(tin), "name": name, "contracts": 0, "informational": False, "interim": False})
        p["contracts"] += int(contracts)
        p["informational" if ind == "Y" else "interim"] = True
    return list(merged.values())


def is_informational(defn: templates.ReportDef) -> bool:
    return bool(INFORMATIONAL_SQL.search(defn.provider_sql))


def sample_tin(defn: templates.ReportDef, provs: list[dict]) -> str | None:
    """The provider used for the thumbnail: the one with the most contracts of the right kind."""
    kind = "informational" if is_informational(defn) else "interim"
    fit = [p for p in provs if p[kind]]
    return (fit or provs or [{}])[0].get("tin")


def library(store, repo, provs: list[dict]) -> list[dict]:
    """One card per template: its definition, page sections, versions and last change."""
    activity: dict[str, dict[str, dict]] = {}
    for a in store.activity():
        activity.setdefault(a["sub_area"], {})[a["code"]] = a
    out = []
    active_rows = repo.templates()
    for sub, rows in sorted(active_rows.items()):
        try:
            d = templates.parse(rows)
        except Exception as exc:                                # a broken template is shown, not hidden
            out.append({"name": templates.template_name(sub), "title": templates.template_name(sub), "error": str(exc),
                        "status": "broken", "parts": [], "etag": etag(rows)})
            continue
        codes = activity.get(sub, {})
        live = [codes[c] for c in (PUBLISHED, "NA") if c in codes]
        drafts = [c for c in codes if c not in (PUBLISHED, "NA", PREVIOUS, ARCHIVED, "PST_TMP")]
        parts = []
        for p in d.parts:
            pc = activity.get(p.sub_area, {})
            parts.append({"sub_area": p.sub_area, "per": p.per, "rows": sum(v["rows"] for k, v in pc.items() if k in (PUBLISHED, "NA")),
                          "draft": any(k not in (PUBLISHED, "NA", PREVIOUS, ARCHIVED, "PST_TMP") for k in pc),
                          "missing": not any(k in (PUBLISHED, "NA") for k in pc)})
        # the whole template's etag covers its pages too, so a published page edit refreshes the thumbnail
        page_rows = [r for p in d.parts[:1] for r in repo.layout(p.sub_area)] if parts and not parts[0]["missing"] else []
        out.append({
            "name": d.name, "title": d.title, "description": d.description, "category": d.category or "General",
            "file_name": d.file_name, "informational": is_informational(d), "sub_area": sub,
            "parts": parts, "pages": len(parts), "etag": etag(rows + page_rows),
            "status": "draft" if any(p["draft"] for p in parts) or drafts else "published",
            "can_roll_back": PREVIOUS in codes, "updated": stamp(max((a["at"] for a in live), default=None)),
            "run": (live[0]["run"] if live else None), "sample_tin": sample_tin(d, provs),
            "footer": bool(d.footer),
        })
    for sub, codes in sorted(activity.items()):                 # archived templates, for the "Archived" filter
        if sub.startswith(templates.PREFIX) and ARCHIVED in codes and not any(c in codes for c in (PUBLISHED, "NA")):
            out.append({"name": templates.template_name(sub), "title": templates.template_name(sub).replace("_", " ").title(),
                        "status": "archived", "parts": [], "pages": 0, "category": "Archived", "etag": "",
                        "updated": stamp(codes[ARCHIVED]["at"]), "description": "", "sample_tin": None})
    return out


def page_sections(store) -> list[dict]:
    """Every page sub-area (not templates) with its state, for the part picker and the Studio list."""
    out: dict[str, dict] = {}
    for a in store.activity():
        if a["sub_area"].startswith(templates.PREFIX):
            continue
        s = out.setdefault(a["sub_area"], {"name": a["sub_area"], "rows": 0, "codes": {}, "updated": None})
        s["codes"][a["code"]] = a["rows"]
        if a["code"] in (PUBLISHED, "NA"):
            s["rows"] += a["rows"]
            s["updated"] = max(filter(None, [s["updated"], stamp(a["at"])]), default=None)
    return sorted(out.values(), key=lambda s: s["name"])


# ---- source data browser (read only) ------------------------------------------------------------------------

def source_tables(engine, db: str) -> list[dict]:
    answer = engine.result(f"SELECT TABLE_NAME, ROW_COUNT, BYTES, COMMENT FROM {db}.INFORMATION_SCHEMA.TABLES "
                           "WHERE TABLE_SCHEMA = ? AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME", (SOURCE_SCHEMA,))
    return [{"name": n, "rows": int(r or 0), "bytes": int(b or 0), "comment": c} for n, r, b, c in answer.rows]


def table_sample(engine, db: str, name: str, limit: int = 25) -> dict:
    tables = {t["name"] for t in source_tables(engine, db)}
    if name not in tables:                                      # the name is checked against the catalog, never pasted blindly
        raise ConfigError(f"{name} is not a source table")
    cols = engine.result(f"SELECT COLUMN_NAME, DATA_TYPE FROM {db}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = ? "
                         "AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION", (SOURCE_SCHEMA, name))
    sample = engine.result(f"SELECT * FROM {db}.{SOURCE_SCHEMA}.{name} LIMIT {int(limit)}", ())
    clean = lambda v: float(v) if isinstance(v, Decimal) else (stamp(v) if isinstance(v, (datetime,)) or hasattr(v, "isoformat") else v)
    return {"name": name, "columns": [{"name": c, "type": t} for c, t in cols.rows], "rows": [[clean(v) for v in r] for r in sample.rows]}


# ---- every table and view the role can see in the account (read only) -------------------------------------------

import re as _re
import time as _time

_FQN = _re.compile(r"^[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+$")
_ACCOUNT: dict = {"at": 0.0, "items": []}


def _show(conn, what: str, kind: str) -> list[dict]:
    cur = conn.cursor()
    cur.execute(f"SHOW {what} IN ACCOUNT")
    names = [d[0].lower() for d in cur.description]
    out = []
    for r in cur.fetchall():
        row = dict(zip(names, r))
        out.append({"db": row.get("database_name"), "schema": row.get("schema_name"), "name": row.get("name"), "type": kind,
                    "rows": int(row["rows"]) if row.get("rows") not in (None, "") else None,
                    "bytes": int(row["bytes"]) if row.get("bytes") not in (None, "") else None, "comment": row.get("comment") or ""})
    return out


def account_tables(conn, refresh: bool = False) -> list[dict]:
    """All tables and views in every database the role can see. Cached for two minutes."""
    if not refresh and _ACCOUNT["items"] and _time.time() - _ACCOUNT["at"] < 120:
        return _ACCOUNT["items"]
    items = _show(conn, "TABLES", "TABLE") + _show(conn, "VIEWS", "VIEW")
    items = [i for i in items if i["db"] and i["schema"] and i["name"] and i["schema"] != "INFORMATION_SCHEMA"]
    for i in items:
        i["fqn"] = f'{i["db"]}.{i["schema"]}.{i["name"]}'
    items.sort(key=lambda i: (i["db"], i["schema"], i["name"]))
    _ACCOUNT.update(at=_time.time(), items=items)
    return items


def account_sample(conn, fqn: str, limit: int = 25) -> dict:
    """Columns and first rows of one table of the account list. The name must be in that list, so nothing is pasted blindly."""
    if not _FQN.match(fqn or ""):
        raise ConfigError("use DATABASE.SCHEMA.TABLE")
    found = next((i for i in account_tables(conn) if i["fqn"].upper() == fqn.upper()), None)
    if found is None:
        raise ConfigError(f"{fqn} is not a table or view this role can see")
    q = lambda x: '"' + x.replace('"', '""') + '"'
    cur = conn.cursor()
    cur.execute(f"SELECT COLUMN_NAME, DATA_TYPE FROM {q(found['db'])}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION",
                (found["schema"], found["name"]))
    cols = cur.fetchall()
    cur.execute(f"SELECT * FROM {q(found['db'])}.{q(found['schema'])}.{q(found['name'])} LIMIT {int(limit)}")
    rows = cur.fetchall()
    clean = lambda v: float(v) if isinstance(v, Decimal) else (stamp(v) if hasattr(v, "isoformat") else v)
    return {"name": found["name"], "fqn": found["fqn"], "columns": [{"name": c, "type": t} for c, t in cols], "rows": [[clean(v) for v in r] for r in rows]}
