"""One Designer session: the open draft, its undo stack and the calls the web page makes. No HTTP in here."""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pdfreport import report as report_mod
from pdfreport.assistant import agent as assistant, dry_run as dry_run_mod
from pdfreport.assistant.model import CortexModel
from pdfreport.assistant.settings import load as load_assistant
from pdfreport.config import SnowflakeSettings
from pdfreport.data.connection import connect
from pdfreport.designer import codecs, preview, review, schema, validate, values
from pdfreport.designer.columns import columns
from pdfreport.designer.draft import CHART, LAYOUT, NOT_EDITABLE, Draft
from pdfreport.designer.store import PUBLISHED, Store, check_code
from pdfreport.errors import ConfigError, QueryError, RowError

DEFAULT_DRAFT = "DR_MAIN"
CODED = values.CODED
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
        self.revision = 0                       # counts content changes of the open draft; a stale page is refused
        self.pending: assistant.Proposal | None = None
        self.applied: list[dict] = []          # proposals applied to this draft, written into QUERY_TAG when it is saved
        self.saved: list | None = None          # entries as last saved or loaded, to tell whether there are unsaved edits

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
        return {t: {n: c.kind for n, c in cols.items()} for t, cols in columns().items()}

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
        return {"sub_area": d.sub_area, "code": self.code, "revision": self.revision, "unsaved": d.changed_from(self.saved),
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
    def open(self, sub_area: str, code: str | None = None, fresh: bool = False) -> dict:
        code = check_code(code or DEFAULT_DRAFT)
        store = self.store()
        draft = None if fresh else store.load_draft(sub_area, code)
        self.draft = draft or store.load_published(sub_area)
        self.code = code
        self.pending, self.applied = None, []
        self.revision += 1
        self.saved = [type(e)(e.id, e.table, dict(e.data)) for e in self.draft.entries]
        return {"from_draft": draft is not None, **self.view()}

    def _one(self, name: str, args: dict) -> str | None:
        """Apply one operation to the draft; returns the id of a row it created."""
        d = self.draft
        if name == "set_field":
            e = d.get(args["id"])
            d.set_field(args["id"], args["column"], values.coerce(e.table, args["column"], args.get("value")))
        elif name == "move_row":
            d.move_row(args["id"], int(args["page"]), int(args["frame"]), Decimal(str(args["order"])))
        elif name == "add_row":
            data = {k: values.coerce(args["table"], k, v) for k, v in args.get("data", {}).items()}
            if args["table"] == LAYOUT and "PAGE_SUB_AREA_NM" not in data:      # a new row joins the page part of its neighbours
                near = next((e for e in d.entries if e.table == LAYOUT and str(e.data["PAGE_NMBR"]) == str(data.get("PAGE_NMBR"))), None)
                data["PAGE_SUB_AREA_NM"] = near.data.get("PAGE_SUB_AREA_NM") if near else None
            return d.add_row(args["table"], data)
        elif name == "delete_row":
            d.delete_row(args["id"])
        elif name == "duplicate_row":
            return d.duplicate_row(args["id"])
        else:
            raise ConfigError(f"unknown operation '{name}'")
        return None

    def op(self, name: str, args: dict, revision: int | None = None) -> dict:
        """One operation, or `batch` (a list of operations that is one undo step and fails as a whole)."""
        d = self.draft
        if d is None:
            raise ConfigError("open a sub-area first")
        if revision is not None and revision != self.revision:
            raise ConfigError("this page is out of date: the draft changed elsewhere (another tab or the assistant). Reload it.")
        new_id = None
        if name == "undo":
            d.undo()
        elif name == "redo":
            d.redo()
        elif name == "batch":
            steps = args.get("ops", [])
            if not steps or any(s.get("op") == "batch" for s in steps):
                raise ConfigError("a batch needs a list of operations and cannot contain another batch")
            d.batch(lambda _: [self._one(s["op"], s.get("args", {})) for s in steps])
        else:
            new_id = self._one(name, args)
        self.revision += 1
        return {**self.view(), **({"new_id": new_id} if new_id else {})}

    # -- state changes in Snowflake ---------------------------------------------------------------------
    def save(self) -> dict:
        n = self.store().save_draft(self.draft, self.code, self._tag())
        self.saved = [type(e)(e.id, e.table, dict(e.data)) for e in self.draft.entries]
        return {"saved": n, **self.view()}

    def publish(self) -> dict:
        problems = validate.validate(self.draft, self.settings.database)
        if problems:
            raise RowError(f"{len(problems)} problem(s) must be fixed before publishing; first: {problems[0].message}")
        store = self.store()
        store.save_draft(self.draft, self.code, self._tag())
        store.publish(self.draft.sub_area, self.code, self._tag())
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def roll_back(self) -> dict:
        self.store().roll_back(self.draft.sub_area)
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def discard(self) -> dict:
        self.store().discard(self.draft.sub_area, self.code)
        return self.open(self.draft.sub_area, self.code, fresh=True)

    def preview(self, report: str, tin: str, dpi: int = preview.PREVIEW_DPI) -> dict:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError("provider TIN must be 9 digits")
        pages, rects = preview.render_draft(self._render_conn(), self.settings, self.draft, report, tin,
                                            self.out / "designer", self.assets, max(60, min(int(dpi), 220)))
        return {"pages": pages, "rects": rects, "revision": self.revision}

    # -- review ------------------------------------------------------------------------------------------
    def compare(self, against: str) -> dict:
        if self.draft is None:
            raise ConfigError("open a sub-area first")
        store = self.store()
        base = store.load_previous(self.draft.sub_area) if against == "previous" else store.load_published(self.draft.sub_area)
        return {"against": against, "changes": review.compare(base, self.draft)}

    def _dry(self):
        return dry_run_mod.make(self._render_conn(), self.settings.database)

    def columns(self, row_id: str) -> dict:
        return {"columns": review.columns_of(self._dry(), self.draft, row_id)}

    def check_queries(self) -> dict:
        if self.draft is None:
            raise ConfigError("open a sub-area first")
        return {"queries": review.check_queries(self._dry(), self.draft)}

    # -- assistant ---------------------------------------------------------------------------------------
    def _tag(self) -> str | None:
        return json.dumps({"app": "pdfreport-designer", "assistant": self.applied}) if self.applied else None

    def _proposal_view(self) -> dict | None:
        p = self.pending
        if p is None:
            return None
        return {"request": p.request, "ok": p.ok, "changes": p.changes, "problems": p.problems, "unsupported": list(p.unsupported),
                "needs_input": list(p.needs_input), "model": p.model, "prompt": p.prompt,
                "tokens": {"input": p.input_tokens, "output": p.output_tokens}, "seconds": round(p.seconds, 1)}

    def assist(self, request: str) -> dict:
        if self.draft is None:
            raise ConfigError("open a sub-area first")
        if not request.strip():
            raise ConfigError("type what you want changed")
        cfg = load_assistant()
        model = CortexModel(self.settings, cfg.model, cfg.timeout_seconds)
        dry = dry_run_mod.make(self._render_conn(), self.settings.database)
        self.pending = assistant.propose(model, cfg, self.draft, request, self.settings.database, dry)
        return {"proposal": self._proposal_view()}

    def assist_apply(self) -> dict:
        if self.pending is None:
            raise ConfigError("there is no proposal to apply")
        assistant.apply(self.draft, self.pending)
        self.revision += 1
        ops_json = json.dumps([o.as_json() for o in self.pending.ops], sort_keys=True)
        self.applied.append({"proposal": hashlib.sha256(ops_json.encode()).hexdigest()[:12], "prompt": self.pending.prompt,
                             "model": self.pending.model})
        self.pending = None
        return {"proposal": None, **self.view()}

    def assist_reject(self) -> dict:
        self.pending = None
        return {"proposal": None}

    ERRORS = (ConfigError, QueryError, RowError)
    PUBLISHED = PUBLISHED
