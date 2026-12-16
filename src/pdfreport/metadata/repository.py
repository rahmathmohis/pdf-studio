"""Reads the two metadata tables. Only PST_ACTV and NA rows are visible to the renderer."""
from __future__ import annotations

import threading
from typing import Any, Mapping, Protocol, Sequence

from pdfreport.config import IDENT
from pdfreport.errors import ConfigError, RowError

ACTIVE_CODES = ("PST_ACTV", "NA")
LAYOUT_TABLE = "CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG"
CHART_TABLE = "CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_GRPH_MTDT_STG"
Row = Mapping[str, Any]


class Repository(Protocol):
    def layout(self, sub_area: str) -> list[Row]: ...
    def templates(self) -> dict[str, list[Row]]: ...
    def chart(self, sub_area: str, page_sub_area: str, page: int, frame: int, order: Any) -> Row | None: ...


def _prefer_active(rows: Sequence[Row], key_columns: Sequence[str]) -> list[Row]:
    """PST_ACTV wins over NA for the same row key, so a published row hides its loaded sample."""
    best: dict[tuple, Row] = {}
    for row in rows:
        key = tuple(str(row[c]) for c in key_columns)
        if key not in best or (row["EDL_SOR_CD"] == "PST_ACTV" and best[key]["EDL_SOR_CD"] != "PST_ACTV"):
            best[key] = row
    return list(best.values())


LAYOUT_KEY = ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR")


class SnowflakeRepository:
    """Needs a connection opened with paramstyle="qmark".

    Each table is read once per sub-area (two queries for a whole report) and answered from memory afterwards.
    Call `refresh()` to see rows published after this repository was created.
    """

    def __init__(self, conn, db_name: str):
        if not IDENT.match(db_name):
            raise ConfigError("database name is not a valid identifier")
        self._conn, self._db = conn, db_name
        self._layout: dict[str, list[dict[str, Any]]] = {}
        self._chart: dict[str, dict[tuple, dict[str, Any]]] = {}
        self._templates: dict[str, list[Row]] | None = None
        self._lock = threading.Lock()

    def refresh(self) -> None:
        with self._lock:
            self._templates = None
            self._layout.clear()
            self._chart.clear()

    def _select(self, table: str, where: str, params: tuple) -> list[dict[str, Any]]:
        cur = self._conn.cursor()
        marks = ", ".join(["?"] * len(ACTIVE_CODES))
        cur.execute(f"SELECT * FROM {self._db}.{table} WHERE {where} AND EDL_SOR_CD IN ({marks}) "
                    "ORDER BY PAGE_NMBR, FRM_NUM, ROW_ORDR", params + ACTIVE_CODES)
        names = [d[0].upper() for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    def layout(self, sub_area: str) -> list[Row]:
        with self._lock:
            if sub_area not in self._layout:
                rows = _prefer_active(self._select(LAYOUT_TABLE, "PDF_SUB_AREA_NM = ?", (sub_area,)), LAYOUT_KEY)
                self._layout[sub_area] = sorted(rows, key=lambda r: (r["PAGE_NMBR"], r["FRM_NUM"], r["ROW_ORDR"]))
            rows = self._layout[sub_area]
        if not rows:
            raise RowError(f"{sub_area}: no active rows in {LAYOUT_TABLE} (EDL_SOR_CD PST_ACTV or NA)")
        return list(rows)

    def templates(self) -> dict[str, list[Row]]:
        """Rows of every report template (sub-areas starting RPT_), by sub-area."""
        with self._lock:
            if self._templates is None:
                rows = _prefer_active(self._select(LAYOUT_TABLE, "STARTSWITH(PDF_SUB_AREA_NM, ?)", ("RPT_",)), LAYOUT_KEY)
                grouped: dict[str, list[Row]] = {}
                for r in sorted(rows, key=lambda r: (r["PDF_SUB_AREA_NM"], r["ROW_ORDR"])):
                    grouped.setdefault(r["PDF_SUB_AREA_NM"], []).append(r)
                self._templates = grouped
            return {k: list(v) for k, v in self._templates.items()}

    def chart(self, sub_area: str, page_sub_area: str, page: int, frame: int, order: Any) -> Row | None:
        with self._lock:
            if sub_area not in self._chart:
                rows = _prefer_active(self._select(CHART_TABLE, "PDF_SUB_AREA_NM = ?", (sub_area,)), LAYOUT_KEY)
                self._chart[sub_area] = {(r["PAGE_SUB_AREA_NM"], int(r["PAGE_NMBR"]), int(r["FRM_NUM"]), float(r["ROW_ORDR"])): r
                                         for r in rows}
            index = self._chart[sub_area]
        return index.get((page_sub_area, int(page), int(frame), float(order)))


class MemoryRepository:
    """Rows held in memory: used by tests and, later, to preview an unpublished draft."""

    def __init__(self, layout: Sequence[Row], chart: Sequence[Row] = ()):
        self._layout, self._chart = list(layout), list(chart)

    def templates(self) -> dict[str, list[Row]]:
        grouped: dict[str, list[Row]] = {}
        for r in _prefer_active([r for r in self._layout if r["PDF_SUB_AREA_NM"].startswith("RPT_")
                                 and r["EDL_SOR_CD"] in ACTIVE_CODES], LAYOUT_KEY):
            grouped.setdefault(r["PDF_SUB_AREA_NM"], []).append(r)
        return grouped

    def layout(self, sub_area: str) -> list[Row]:
        rows = _prefer_active([r for r in self._layout if r["PDF_SUB_AREA_NM"] == sub_area
                               and r["EDL_SOR_CD"] in ACTIVE_CODES], LAYOUT_KEY)
        if not rows:
            raise RowError(f"{sub_area}: no active rows")
        return sorted(rows, key=lambda r: (r["PAGE_NMBR"], r["FRM_NUM"], r["ROW_ORDR"]))

    def chart(self, sub_area: str, page_sub_area: str, page: int, frame: int, order: Any) -> Row | None:
        for row in _prefer_active([r for r in self._chart if r["EDL_SOR_CD"] in ACTIVE_CODES], LAYOUT_KEY):
            if (row["PDF_SUB_AREA_NM"], row["PAGE_SUB_AREA_NM"], row["PAGE_NMBR"], row["FRM_NUM"],
                    float(row["ROW_ORDR"])) == (sub_area, page_sub_area, page, frame, float(order)):
                return row
        return None
