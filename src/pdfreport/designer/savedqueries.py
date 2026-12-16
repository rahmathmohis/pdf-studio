"""Saved queries: a small library of named, checked SELECTs that can be applied to template rows.

Support data only. What drives a report (its queries, pages and settings) stays in the legacy metadata tables; applying a
saved query copies its SQL into a row's QRY_TXT there. This table just remembers the query, its sample values and the
meaning of its columns.
"""
from __future__ import annotations

import json
import re
from typing import Any

from pdfreport.errors import ConfigError

TABLE = "CRCA_ANTM_STG.PDF_STUDIO_SAVED_QUERY"
NAME_OK = re.compile(r"^[a-z][a-z0-9_]{1,60}$")
PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}", re.I)
FROM_TABLE = re.compile(r"\b(?:FROM|JOIN)\s+(\{db_name\}\.[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+|[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+)", re.I)
ROLES = ("dimension", "measure", "time_dimension", "identifier")


def placeholders(sql: str) -> list[str]:
    seen: list[str] = []
    for m in PLACEHOLDER.finditer(sql or ""):
        n = m.group(1).lower()
        if n != "db_name" and n not in seen:
            seen.append(n)
    return seen


def tables_in(sql: str) -> list[str]:
    out: list[str] = []
    for m in FROM_TABLE.finditer(sql or ""):
        t = m.group(1).upper().replace("{DB_NAME}", "{db_name}")
        if t not in out:
            out.append(t)
    return out


def fill(sql: str, values: dict[str, str], db: str) -> str:
    """The query with run values written in (for reading only; the report itself binds them)."""
    def one(m):
        n = m.group(1).lower()
        if n == "db_name":
            return db
        return str(values[n]) if values.get(n) not in (None, "") else m.group(0)
    return PLACEHOLDER.sub(one, sql or "")


class SavedQueries:
    def __init__(self, conn, db: str):
        self._conn, self._db = conn, db
        self._ready = False

    def _t(self) -> str:
        return f"{self._db}.{TABLE}"

    def _ensure(self) -> None:
        if self._ready:
            return
        self._conn.cursor().execute(
            f"CREATE TABLE IF NOT EXISTS {self._t()} (NAME VARCHAR(80) NOT NULL, TITLE VARCHAR(200), NOTE VARCHAR(2000), SQL_TXT VARCHAR(16777216), "
            "SAMPLES VARCHAR(16777216), FIELDS VARCHAR(16777216), UPDT_DTM TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(), UPDT_BY VARCHAR(200))")
        self._ready = True

    @staticmethod
    def _row(r) -> dict[str, Any]:
        name, title, note, sql, samples, fields, at = r
        return {"name": name, "title": title or name, "note": note or "", "sql": sql or "", "samples": json.loads(samples or "{}"),
                "fields": json.loads(fields or "[]"), "updated": at.isoformat() if at else None,
                "placeholders": placeholders(sql or ""), "tables": tables_in(sql or "")}

    def list(self) -> list[dict[str, Any]]:
        self._ensure()
        cur = self._conn.cursor()
        cur.execute(f"SELECT NAME, TITLE, NOTE, SQL_TXT, SAMPLES, FIELDS, UPDT_DTM FROM {self._t()} ORDER BY NAME")
        return [self._row(r) for r in cur.fetchall()]

    def save(self, name: str, title: str, note: str, sql: str, samples: dict, fields: list, who: str = "designer") -> dict:
        name = str(name or "").strip().lower()
        if not NAME_OK.match(name):
            raise ConfigError("name: lower-case letters, digits and _, starting with a letter")
        sql = str(sql or "").strip().rstrip(";").strip()
        if not sql:
            raise ConfigError("a saved query needs SQL")
        clean = [{"name": str(f.get("name", "")), "label": str(f.get("label", "")), "description": str(f.get("description", "")),
                  "role": f.get("role") if f.get("role") in ROLES else "dimension"} for f in fields or [] if f.get("name")]
        self._ensure()
        self._conn.autocommit(False)
        try:
            cur = self._conn.cursor()
            cur.execute(f"DELETE FROM {self._t()} WHERE NAME = %s", (name,))
            cur.execute(f"INSERT INTO {self._t()} (NAME, TITLE, NOTE, SQL_TXT, SAMPLES, FIELDS, UPDT_BY) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (name, str(title or name)[:200], str(note or "")[:2000], sql, json.dumps(samples or {}), json.dumps(clean), who))
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            self._conn.autocommit(True)
        return next(q for q in self.list() if q["name"] == name)

    def delete(self, name: str) -> None:
        self._ensure()
        self._conn.cursor().execute(f"DELETE FROM {self._t()} WHERE NAME = %s", (str(name).lower(),))
