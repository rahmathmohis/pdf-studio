"""One Designer session: the open draft, its undo stack and the calls the web page makes. No HTTP in here."""
from __future__ import annotations

import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pdfreport import report as report_mod
from pdfreport.config import SnowflakeSettings
from pdfreport.data.connection import connect
from pdfreport.designer import codecs, preview, schema, validate
from pdfreport.designer.draft import CHART, LAYOUT, NOT_EDITABLE, Draft
from pdfreport.designer.store import PUBLISHED, Store, check_code
from pdfreport.errors import ConfigError, QueryError, RowError

DEFAULT_DRAFT = "DR_MAIN"
CODED = {*schema.OBJECTS, *schema.LISTS, *schema.COMPLEX}
SYSTEM_PREFIX = "EDL_"


def plain(value: Any) -> Any:
    """Make a database value JSON-safe."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class Session:
    def __init__(self, settings: SnowflakeSettings, assets: Path, out: Path):
        self.settings, self.assets, self.out = settings, assets, out
        self.lock = threading.RLock()
        self._plain, self._qmark = None, None
        self.draft: Draft | None = None
        self.code = DEFAULT_DRAFT
        self.saved: list | None = None          # entries as last saved or loaded, to tell whether there are unsaved edits
        self._kinds: dict[str, dict[str, str]] = {}

    # -- connections -------------------------------------------------------------------------------------
    def _open(self, style: str | None):
        conn = connect(self.settings, paramstyle=style)
        return conn

    def store(self) -> Store:
        if self._plain is None or self._plain.is_closed():
            self._plain = self._open(None)
        return Store(self._plain, self.settings.database, self.settings.edl_clnt_id, self.settings.edl_tnnt_id)

    def _render_conn(self):
        if self._qmark is None or self._qmark.is_closed():
            self._qmark = self._open("qmark")
        return self._qmark

    def kinds(self) -> dict[str, dict[str, str]]:
        if not self._kinds:
            cur = self.store()._conn.cursor()
            for table, name in (("layout", "CRCA_DX_AUDT_PDF_MTDT_STG"), ("chart", "CRCA_DX_AUDT_PDF_GRPH_MTDT_STG")):
                cur.execute(f"SELECT COLUMN_NAME, DATA_TYPE FROM {self.settings.database}.INFORMATION_SCHEMA.COLUMNS "
                            "WHERE TABLE_SCHEMA = 'CRCA_ANTM_STG' AND TABLE_NAME = %s", (name,))
                self._kinds[table] = {c: ("number" if t == "FIXED" or t == "REAL" else "text") for c, t in cur.fetchall()}
        return self._kinds

    # -- reading -----------------------------------------------------------------------------------------
    def overview(self) -> dict:
        subs = self.store().sub_areas()
        return {"database": self.settings.database,
                "sub_areas": [{"name": n, "codes": c, "reports": preview.reports_using(n)} for n, c in subs.items()],
                "schema": schema.describe(), "draft_default": DEFAULT_DRAFT, "open": self.view() if self.draft else None}

    def _label(self, e) -> str:
        d = e.data
        if e.table == CHART:
            return f"chart settings: {d.get('TITLE') or d.get('GRPH_TBL_NM') or ''}"[:80]
        text = (d.get("QRY_TXT") or "").strip().replace("\n", " ")
        return (f"{d.get('CMPNT_TYPE')}: {text}" if text else str(d.get("CMPNT_TYPE")))[:90]

    def view(self) -> dict:
        d = self.draft
        problems = validate.validate(d, self.settings.database)
        by_row: dict[str, list[dict]] = {}
        for p in problems:
            by_row.setdefault(p.row_id, []).append({"column": p.column, "message": p.message})
        return {"sub_area": d.sub_area, "code": self.code, "unsaved": d.changed_from(self.saved),
                "can_undo": bool(d._undo), "can_redo": bool(d._redo),
                "rows": [{"id": e.id, "table": e.table, "page": plain(e.data["PAGE_NMBR"]), "frame": plain(e.data["FRM_NUM"]),
                          "order": plain(e.data["ROW_ORDR"]), "type": e.data.get("CMPNT_TYPE") or "chart",
                          "label": self._label(e), "problems": by_row.get(e.id, [])} for e in d.entries],
                "problems": [{"row": p.row_id, "column": p.column, "message": p.message} for p in problems]}

    def row(self, row_id: str) -> dict:
        e = self.draft.get(row_id)
        fields = {}
        for column, value in e.data.items():
            if column.startswith(SYSTEM_PREFIX) or column in NOT_EDITABLE or column == "KF_TMS":
                continue
            fields[column] = codecs.decode(column, value) if column in CODED and e.table == LAYOUT else plain(value)
        return {"id": e.id, "table": e.table, "fields": fields,
                "numeric": [c for c, k in self.kinds()[e.table].items() if k == "number"]}

    # -- editing -----------------------------------------------------------------------------------------
    def _coerce(self, table: str, column: str, value: Any) -> Any:
        if table == LAYOUT and column in CODED:
            return codecs.encode(column, value)
        if value in (None, ""):
            return None
        if self.kinds()[table].get(column) == "number":
            try:
                number = Decimal(str(value))
            except Exception:
                raise RowError(f"{column}: '{value}' is not a number") from None
            return number
        return str(value)

    def open(self, sub_area: str, code: str | None = None, fresh: bool = False) -> dict:
        code = check_code(code or DEFAULT_DRAFT)
        store = self.store()
        draft = None if fresh else store.load_draft(sub_area, code)
        self.draft = draft or store.load_published(sub_area)
        self.code = code
        self.saved = [type(e)(e.id, e.table, dict(e.data)) for e in self.draft.entries]
        return {"from_draft": draft is not None, **self.view()}

    def op(self, name: str, args: dict) -> dict:
        d = self.draft
        if d is None:
            raise ConfigError("open a sub-area first")
        if name == "set_field":
            e = d.get(args["id"])
            d.set_field(args["id"], args["column"], self._coerce(e.table, args["column"], args.get("value")))
        elif name == "move_row":
            d.move_row(args["id"], int(args["page"]), int(args["frame"]), Decimal(str(args["order"])))
        elif name == "add_row":
            data = {k: self._coerce(args["table"], k, v) for k, v in args.get("data", {}).items()}
            new = d.add_row(args["table"], data)
            return {**self.view(), "new_id": new}
        elif name == "delete_row":
            d.delete_row(args["id"])
        elif name == "duplicate_row":
            new = d.duplicate_row(args["id"])
            return {**self.view(), "new_id": new}
        elif name == "undo":
            d.undo()
        elif name == "redo":
            d.redo()
        else:
            raise ConfigError(f"unknown operation '{name}'")
        return self.view()

    # -- state changes in Snowflake ---------------------------------------------------------------------
    def save(self) -> dict:
        n = self.store().save_draft(self.draft, self.code)
        self.saved = [type(e)(e.id, e.table, dict(e.data)) for e in self.draft.entries]
        return {"saved": n, **self.view()}

    def publish(self) -> dict:
        problems = validate.validate(self.draft, self.settings.database)
        if problems:
            raise RowError(f"{len(problems)} problem(s) must be fixed before publishing; first: {problems[0].message}")
        store = self.store()
        store.save_draft(self.draft, self.code)
        store.publish(self.draft.sub_area, self.code)
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def roll_back(self) -> dict:
        self.store().roll_back(self.draft.sub_area)
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def discard(self) -> dict:
        self.store().discard(self.draft.sub_area, self.code)
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def preview(self, report: str, tin: str) -> list[str]:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError("provider TIN must be 9 digits")
        pages = preview.render_draft(self._render_conn(), self.settings, self.draft, report, tin, self.out / "designer", self.assets)
        return [p.name for p in pages]

    ERRORS = (ConfigError, QueryError, RowError)
    PUBLISHED = PUBLISHED
