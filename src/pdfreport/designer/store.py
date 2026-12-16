"""Reads and writes the two metadata tables for the Designer. Nothing else is touched.

States of a row, all in EDL_SOR_CD (10 characters at most):
  PST_ACTV / NA   what the renderer uses          <draft code>   a draft (default DR_MAIN), invisible to the renderer
  PST_PREV        the version before the last publish, kept so a publish can be rolled back
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pdfreport.designer.draft import CHART, LAYOUT, Draft
from pdfreport.errors import ConfigError, RowError
from pdfreport.metadata.repository import ACTIVE_CODES, CHART_TABLE, LAYOUT_KEY, LAYOUT_TABLE, _prefer_active

PUBLISHED, PREVIOUS, TEMP, ARCHIVED = "PST_ACTV", "PST_PREV", "PST_TMP", "PST_ARCH"
RESERVED = {*ACTIVE_CODES, PREVIOUS, TEMP, ARCHIVED}
DRAFT_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,9}$")
RUN_ID = "DESIGNER"
TABLES = {LAYOUT: LAYOUT_TABLE, CHART: CHART_TABLE}


def check_code(code: str) -> str:
    if not DRAFT_CODE.match(code) or code in RESERVED:
        raise ConfigError(f"draft name '{code}': use 1-10 capital letters, digits or _, starting with a letter, and not "
                          f"{', '.join(sorted(RESERVED))}")
    return code


class Store:
    """`conn` is a normal (format-style) connection; writes run in one transaction each."""

    def __init__(self, conn, db: str, clnt_id: int, tnnt_id: int):
        self._conn, self._db, self._ids = conn, db, (clnt_id, tnnt_id)

    def _table(self, table: str) -> str:
        return f"{self._db}.{TABLES[table]}"

    def _select(self, table: str, where: str, params: tuple) -> list[dict[str, Any]]:
        cur = self._conn.cursor()
        cur.execute(f"SELECT * FROM {self._table(table)} WHERE {where} ORDER BY PAGE_NMBR, FRM_NUM, ROW_ORDR", params)
        names = [d[0].upper() for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    def sub_areas(self) -> dict[str, dict[str, int]]:
        """{sub_area: {EDL_SOR_CD: number of layout rows}}"""
        cur = self._conn.cursor()
        cur.execute(f"SELECT PDF_SUB_AREA_NM, EDL_SOR_CD, COUNT(*) FROM {self._table(LAYOUT)} GROUP BY 1, 2 ORDER BY 1, 2")
        out: dict[str, dict[str, int]] = {}
        for sub, code, n in cur.fetchall():
            out.setdefault(sub, {})[code] = n
        return out

    def activity(self) -> list[dict[str, Any]]:
        """One entry per (sub-area, state): rows, last write time and who wrote them. Drives the template library."""
        cur = self._conn.cursor()
        cur.execute(f"SELECT PDF_SUB_AREA_NM, EDL_SOR_CD, COUNT(*), MAX(EDL_LOAD_DTM), MAX(EDL_RUN_ID) "
                    f"FROM {self._table(LAYOUT)} GROUP BY 1, 2 ORDER BY 1, 2")
        return [{"sub_area": a, "code": c, "rows": int(n), "at": t, "run": r} for a, c, n, t, r in cur.fetchall()]

    def retire(self, sub_area: str) -> None:
        """Take a sub-area out of use (reversible: its rows become PST_ARCH, nothing is deleted)."""
        def work(cur):
            for table in (LAYOUT, CHART):
                cur.execute(f"UPDATE {self._table(table)} SET EDL_SOR_CD = %s WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD IN (%s, %s)",
                            (ARCHIVED, sub_area, *ACTIVE_CODES))
        self._transaction(work)

    def restore(self, sub_area: str) -> None:
        def work(cur):
            for table in (LAYOUT, CHART):
                cur.execute(f"UPDATE {self._table(table)} SET EDL_SOR_CD = %s WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s",
                            (PUBLISHED, sub_area, ARCHIVED))
        self._transaction(work)

    def write_published(self, draft: Draft, tag: str | None = None) -> None:
        """Save `draft` as the new published version in one go (the replaced version stays as PST_PREV)."""
        code = "DR_TPL"
        self.save_draft(draft, code, tag)
        self.publish(draft.sub_area, code, tag)

    def load_published(self, sub_area: str) -> Draft:
        marks = ", ".join(["%s"] * len(ACTIVE_CODES))
        where = f"PDF_SUB_AREA_NM = %s AND EDL_SOR_CD IN ({marks})"
        layout = _prefer_active(self._select(LAYOUT, where, (sub_area, *ACTIVE_CODES)), LAYOUT_KEY)
        chart = _prefer_active(self._select(CHART, where, (sub_area, *ACTIVE_CODES)), LAYOUT_KEY)
        return Draft.from_rows(sub_area, layout, chart)

    def load_previous(self, sub_area: str) -> Draft | None:
        """The version the last publish replaced (PST_PREV), or None."""
        where = "PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s"
        layout = self._select(LAYOUT, where, (sub_area, PREVIOUS))
        if not layout:
            return None
        return Draft.from_rows(sub_area, layout, self._select(CHART, where, (sub_area, PREVIOUS)))

    def load_draft(self, sub_area: str, code: str) -> Draft | None:
        check_code(code)
        where = "PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s"
        layout = self._select(LAYOUT, where, (sub_area, code))
        if not layout:
            return None
        return Draft.from_rows(sub_area, layout, self._select(CHART, where, (sub_area, code)))

    def _columns(self, table: str) -> list[str]:
        schema, name = TABLES[table].split(".")
        cur = self._conn.cursor()
        cur.execute(f"SELECT COLUMN_NAME FROM {self._db}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s "
                    "ORDER BY ORDINAL_POSITION", (schema, name))
        return [r[0] for r in cur.fetchall()]

    def _transaction(self, work, tag: str | None = None) -> None:
        """Run `work(cursor)` in one transaction. `tag` goes into Snowflake's QUERY_TAG, so the query history says who wrote."""
        self._conn.autocommit(False)
        try:
            if tag:
                self._conn.cursor().execute("ALTER SESSION SET QUERY_TAG = %s", (tag[:2000],))
            work(self._conn.cursor())
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            if tag:
                self._conn.cursor().execute("ALTER SESSION UNSET QUERY_TAG")
            self._conn.autocommit(True)

    def save_draft(self, draft: Draft, code: str, tag: str | None = None) -> int:
        """Replace this sub-area's draft rows with the draft's current rows; returns the number written."""
        check_code(code)
        now = datetime.utcnow()
        wrote = 0

        def work(cur):
            nonlocal wrote
            for table in (LAYOUT, CHART):
                cur.execute(f"DELETE FROM {self._table(table)} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s",
                            (draft.sub_area, code))
                rows = draft.rows(table)
                if not rows:
                    continue
                live = self._columns(table)
                stray = [c for c in rows[0] if c not in live]
                if stray:
                    raise RowError(f"columns not in {TABLES[table]}: {stray}")
                system = {"EDL_LOAD_DTM": now, "EDL_INCRMNTL_LOAD_DTM": now, "EDL_RUN_ID": RUN_ID, "EDL_SOR_CD": code,
                          "EDL_CLNT_ID": self._ids[0], "EDL_TNNT_ID": self._ids[1]}
                cols = [c for c in live if c in rows[0] or c in system]
                sql = f"INSERT INTO {self._table(table)} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
                cur.executemany(sql, [tuple({**r, **system}.get(c) for c in cols) for r in rows])
                wrote += len(rows)
        self._transaction(work, tag)
        return wrote

    def publish(self, sub_area: str, code: str, tag: str | None = None) -> None:
        """Drafts become PST_ACTV; what was live becomes PST_PREV. One transaction, so the renderer never sees half."""
        check_code(code)

        def work(cur):
            for table in (LAYOUT, CHART):
                t, p = self._table(table), (sub_area,)
                cur.execute(f"SELECT COUNT(*) FROM {t} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s", (sub_area, code))
                if table == LAYOUT and cur.fetchone()[0] == 0:
                    raise RowError(f"{sub_area}: no saved draft '{code}' to publish")
                cur.execute(f"DELETE FROM {t} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s", (sub_area, PREVIOUS))
                cur.execute(f"UPDATE {t} SET EDL_SOR_CD = %s WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD IN (%s, %s)",
                            (PREVIOUS, *p, *ACTIVE_CODES))
                cur.execute(f"UPDATE {t} SET EDL_SOR_CD = %s WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s",
                            (PUBLISHED, sub_area, code))
        self._transaction(work, tag)

    def roll_back(self, sub_area: str) -> None:
        """Swap the live rows with the ones the last publish replaced."""
        def work(cur):
            for table in (LAYOUT, CHART):
                t = self._table(table)
                cur.execute(f"SELECT COUNT(*) FROM {t} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s", (sub_area, PREVIOUS))
                if table == LAYOUT and cur.fetchone()[0] == 0:
                    raise RowError(f"{sub_area}: there is no earlier version to go back to")
                for src, dst in ((PUBLISHED, TEMP), (PREVIOUS, PUBLISHED), (TEMP, PREVIOUS)):
                    cur.execute(f"UPDATE {t} SET EDL_SOR_CD = %s WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s",
                                (dst, sub_area, src))
        self._transaction(work)

    def discard(self, sub_area: str, code: str) -> None:
        check_code(code)

        def work(cur):
            for table in (LAYOUT, CHART):
                cur.execute(f"DELETE FROM {self._table(table)} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = %s", (sub_area, code))
        self._transaction(work)
