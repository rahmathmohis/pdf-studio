"""An editable copy of one sub-area's rows, changed only through typed operations, with undo and redo.

The same operations are what the Phase 7 assistant proposes, so manual and AI edits share one path and one validator.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from pdfreport.designer.schema import KEY
from pdfreport.errors import RowError

LAYOUT, CHART = "layout", "chart"
NOT_EDITABLE = {"EDL_LOAD_DTM", "EDL_RUN_ID", "EDL_SOR_CD", "KF_TMS", "EDL_SCRTY_LVL_CD", "EDL_OFSHR_ACSBL_IND",
                "EDL_CLNT_ID", "EDL_TNNT_ID", "EDL_CREAT_DTM", "EDL_INCRMNTL_LOAD_DTM", "PDF_SUB_AREA_NM"}


@dataclass
class Entry:
    id: str
    table: str            # LAYOUT or CHART
    data: dict[str, Any]


def _same(a: Any, b: Any) -> bool:
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return str(a) == str(b)


def position(data: dict[str, Any]) -> tuple:
    return tuple(str(data.get(c)) if c in ("PAGE_SUB_AREA_NM",) else Decimal(str(data.get(c))) for c in KEY[1:])


@dataclass
class Draft:
    sub_area: str
    entries: list[Entry]
    template: dict[str, Any]                 # system columns copied onto new rows
    _next: int = 1
    _undo: list[list[Entry]] = field(default_factory=list)
    _redo: list[list[Entry]] = field(default_factory=list)

    @classmethod
    def from_rows(cls, sub_area: str, layout: list[dict], chart: list[dict]) -> "Draft":
        if not layout:
            raise RowError(f"{sub_area}: nothing to edit, the sub-area has no rows")
        d = cls(sub_area, [], {k: v for k, v in layout[0].items() if k in NOT_EDITABLE})
        d.entries = [Entry(d._new_id(), LAYOUT, dict(r)) for r in layout] + [Entry(d._new_id(), CHART, dict(r)) for r in chart]
        d._sort()
        return d

    def _new_id(self) -> str:
        self._next += 1
        return f"r{self._next - 1}"

    def _sort(self) -> None:
        self.entries.sort(key=lambda e: (e.table != LAYOUT, position(e.data)))

    def get(self, row_id: str) -> Entry:
        for e in self.entries:
            if e.id == row_id:
                return e
        raise RowError(f"no row {row_id} in {self.sub_area}")

    def chart_of(self, entry: Entry) -> Entry | None:
        key = position(entry.data)
        return next((e for e in self.entries if e.table == CHART and position(e.data) == key), None)

    def rows(self, table: str) -> list[dict]:
        return [dict(e.data) for e in self.entries if e.table == table]

    # -- operations --------------------------------------------------------------------------------------
    def _commit(self, change) -> Any:
        before = copy.deepcopy(self.entries)
        try:
            result = change()
        except Exception:
            self.entries = before
            raise
        self._undo.append(before)
        self._redo.clear()
        self._sort()
        return result

    def set_field(self, row_id: str, column: str, value: Any) -> None:
        if column in NOT_EDITABLE:
            raise RowError(f"{column} is set by the system and cannot be edited")
        e = self.get(row_id)
        if column not in e.data:
            raise RowError(f"{column} is not a column of the {e.table} table")

        def change():
            moves = column in KEY and e.table == LAYOUT
            chart = self.chart_of(e) if moves else None
            e.data[column] = value
            if chart:
                chart.data[column] = value
        self._commit(change)

    def move_row(self, row_id: str, page: int, frame: int, order: Any) -> None:
        e = self.get(row_id)

        def change():
            chart = self.chart_of(e)
            for entry in (e, chart):
                if entry:
                    entry.data.update({"PAGE_NMBR": page, "FRM_NUM": frame, "ROW_ORDR": order})
        self._commit(change)

    def add_row(self, table: str, data: dict[str, Any]) -> str:
        def change():
            row = {**{k: None for k in self.entries[0].data}, **self.template, **data, "PDF_SUB_AREA_NM": self.sub_area} \
                if table == LAYOUT else {**{k: None for k in next((e.data for e in self.entries if e.table == CHART), data)},
                                         **self.template, **data, "PDF_SUB_AREA_NM": self.sub_area}
            e = Entry(self._new_id(), table, row)
            if any(x.table == table and position(x.data) == position(row) for x in self.entries):
                raise RowError("a row already exists at that page, frame and row order")
            self.entries.append(e)
            return e.id
        return self._commit(change)

    def delete_row(self, row_id: str) -> None:
        e = self.get(row_id)

        def change():
            gone = {e.id} | ({c.id for c in [self.chart_of(e)] if c} if e.table == LAYOUT else set())
            self.entries = [x for x in self.entries if x.id not in gone]
        self._commit(change)

    def duplicate_row(self, row_id: str) -> str:
        e = self.get(row_id)
        layout = [x for x in self.entries if x.table == LAYOUT and x.data["PAGE_NMBR"] == e.data["PAGE_NMBR"]
                  and x.data["FRM_NUM"] == e.data["FRM_NUM"]]
        order = max(Decimal(str(x.data["ROW_ORDR"])) for x in layout) + 1
        data = {**e.data, "ROW_ORDR": order}
        for c in ("REQ_FONTS", "PAGE_POS_CNFG", "FRAME_CNFG", "PAGE_NUM_CNFG", "HDR_TXT_CNFG", "HDR_LINE_CNFG", "HDR_LOGO_CNFG"):
            if c in data:
                data[c] = None            # page settings belong to the first row of a page only
        return self.add_row(e.table, data)

    def batch(self, change) -> Any:
        """Run several operations as one undo step; if any fails, none of them stays."""
        start, before = len(self._undo), copy.deepcopy(self.entries)
        try:
            result = change(self)
        except Exception:
            self.entries = before
            del self._undo[start:]
            raise
        if len(self._undo) > start:
            del self._undo[start + 1:]          # keep only the state before the first operation
        return result

    # -- undo --------------------------------------------------------------------------------------------
    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self.entries)
        self.entries = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self.entries)
        self.entries = self._redo.pop()
        return True

    def changed_from(self, other: "Draft | list[Entry]") -> bool:
        base = other.entries if isinstance(other, Draft) else other
        a = [(e.table, e.data) for e in self.entries]
        b = [(e.table, e.data) for e in base]
        return len(a) != len(b) or any(x[0] != y[0] or any(not _same(x[1].get(k), y[1].get(k)) for k in x[1] if k not in NOT_EDITABLE) for x, y in zip(a, b))
