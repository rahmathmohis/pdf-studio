"""One Designer session: the open draft, its undo stack and the calls the web page makes. No HTTP in here."""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pdfreport import assetstore, report as report_mod, templates
from pdfreport.assistant import agent as assistant, dry_run as dry_run_mod
from pdfreport.assistant.model import CortexModel
from pdfreport.assistant.settings import load as load_assistant
import base64
import re
import tempfile
import time
from dataclasses import replace

from pdfreport.config import SnowflakeSettings
from pdfreport.data.connection import connect
from pdfreport.data.engine import QueryEngine
from pdfreport.metadata.repository import SnowflakeRepository
from pdfreport.designer import catalog, codecs, preview, review, schema, validate, values
from pdfreport.designer import ops as component_ops
from pdfreport.designer.jobs import Jobs
from pdfreport.designer.validation import Validations
from pdfreport.designer import savedqueries
from pdfreport.designer.columns import columns
from pdfreport.designer.draft import CHART, LAYOUT, NOT_EDITABLE, Draft
from pdfreport.designer.store import PUBLISHED, Store, check_code
from pdfreport.errors import ConfigError, QueryError, RowError

DEFAULT_DRAFT = "DR_MAIN"
CODED = values.CODED
SYSTEM_PREFIX = "EDL_"


class DraftConflict(ConfigError):
    """The open draft changed in another tab/session/process since this page's edit was planned (HTTP 409)."""


def plain(value: Any) -> Any:
    """Make a database value JSON-safe."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class Session:
    def __init__(self, settings: SnowflakeSettings):
        self.settings = settings
        self.out = Path(tempfile.gettempdir()) / "pdfreport-studio"
        self.lock = threading.RLock()
        self._plain, self._qmark = None, None
        self.engine = QueryEngine(lambda: connect(settings, paramstyle="qmark"))
        self.jobs = Jobs(self)
        self.validations = Validations(self)
        self._assets: tuple[float, Path] | None = None
        self._providers: tuple[float, list[dict]] | None = None
        self.draft: Draft | None = None
        self.code = DEFAULT_DRAFT
        self.revision = 0                       # counts content changes of the open draft; a stale page is refused
        self.pending: assistant.Proposal | None = None
        self.applied: list[dict] = []          # proposals applied to this draft, written into QUERY_TAG when it is saved
        self.saved: list | None = None          # entries as last saved or loaded, to tell whether there are unsaved edits

    STALE = ("master token", "re-authentication", "reauthentication", "session no longer exists", "authentication token has expired",
             "connection is closed", "timed out")

    def is_stale(self, exc: BaseException) -> bool:
        return any(w in str(exc).lower() or w in type(exc).__name__.lower() for w in self.STALE)

    def reset_connections(self) -> None:
        """Drop every Snowflake connection (they are opened again on next use). Used when a long-idle session has expired."""
        for conn in (self._plain, self._qmark):
            try:
                if conn is not None:
                    conn.close()
            except Exception:
                pass
        self._plain = self._qmark = None
        self._assets = None
        self.engine.reset()

    def assets(self) -> Path:
        """Folder with Images/ and Fonts/, mirrored from the Snowflake stage (checked at most once a minute)."""
        if self._assets is None or time.time() - self._assets[0] > 60:
            self._assets = (time.time(), assetstore.sync(self._render_conn(), self.settings))
        return self._assets[1]

    def repo(self) -> SnowflakeRepository:
        return SnowflakeRepository(self._render_conn(), self.settings.database)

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
        subs = {n: c for n, c in self.store().sub_areas().items() if not templates.is_template_area(n)}
        using = preview.reports_using(self.repo(), list(subs))
        return {"database": self.settings.database,
                "sub_areas": [{"name": n, "codes": c, "reports": using.get(n, [])} for n, c in subs.items()],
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
                "etag": self.draft_etag(),
                "can_undo": bool(d._undo), "can_redo": bool(d._redo),
                "rows": [{"id": e.id, "table": e.table, "page": plain(e.data["PAGE_NMBR"]), "frame": plain(e.data["FRM_NUM"]),
                          "order": plain(e.data["ROW_ORDR"]), "type": e.data.get("CMPNT_TYPE") or "chart",
                          "label": self._label(e), "problems": by_row.get(e.id, [])} for e in d.entries],
                "problems": [{"row": p.row_id, "column": p.column, "message": p.message} for p in problems]}

    def draft_etag(self) -> str:
        """A stable fingerprint of the draft's rows: identical content in another tab, session or process
        gives the same etag, so a stale page is refused no matter how its revision count drifted."""
        text = json.dumps([[e.table, sorted([[k, str(e.data.get(k))] for k in e.data])] for e in self.draft.entries],
                          sort_keys=True, default=str)
        return hashlib.sha1(text.encode()).hexdigest()[:12]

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
            for column in self.kinds()[args["table"]]:       # a first chart settings row of a page still gets every column to edit
                data.setdefault(column, None)
            if data.get("PAGE_SUB_AREA_NM") is None:      # a new row (and its chart settings) joins the page part of its neighbours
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

    def op(self, name: str, args: dict, revision: int | None = None, etag: str | None = None) -> dict:
        """One operation, or `batch` (a list of operations that is one undo step and fails as a whole)."""
        d = self.draft
        if d is None:
            raise ConfigError("open a sub-area first")
        if etag is not None and etag != self.draft_etag():
            raise DraftConflict("this page is out of date: the draft changed elsewhere (another tab or the assistant). Reload it.")
        if revision is not None and revision != self.revision:
            raise DraftConflict("this page is out of date: the draft changed elsewhere (another tab or the assistant). Reload it.")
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
        elif name in component_ops.RECIPES:
            steps = component_ops.RECIPES[name](d.entries, **args)        # one component = one batch = one undo step
            made: list = []
            d.batch(lambda _: made.extend(self._one(s["op"], s["args"]) for s in steps))
            new_id = next((i for i in reversed(made) if i), None)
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

    def preview(self, report: str, tin: str, dpi: int = preview.PREVIEW_DPI, params: dict | None = None) -> dict:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError("provider TIN must be 9 digits")
        pages, rects = preview.render_draft(self._render_conn(), self.settings, self.draft, report, tin,
                                            self.out / "designer", self.assets(), max(60, min(int(dpi), 220)), engine=self.engine, params=params)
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

    # -- library: templates, providers, data, assets, reports ------------------------------------------------
    def providers(self, fresh: bool = False) -> list[dict]:
        if fresh or self._providers is None or time.time() - self._providers[0] > 120:
            self._providers = (time.time(), catalog.providers(self.engine, self.settings.database))
        return self._providers[1]

    def home(self) -> dict:
        self._sync_params()
        provs = self.providers()
        return {"database": self.settings.database, "account": self.settings.account, "user": self.settings.user,
                "role": self.settings.role, "warehouse": self.settings.warehouse,
                "templates": catalog.library(self.store(), self.repo(), provs), "providers": provs,
                "sections": catalog.page_sections(self.store()), "jobs": self.jobs.recent()}

    def template(self, name: str) -> dict:
        d = report_mod.load_report(self.repo(), name)
        sections = {s["name"]: s for s in catalog.page_sections(self.store())}
        f = d.footer
        return {"name": d.name, "title": d.title, "description": d.description, "category": d.category,
                "file_name": d.file_name, "provider_sql": d.provider_sql,
                "footer": None if f is None else {"text": f.text, "x": f.x, "y": f.y, "font_name": f.font_name,
                                                  "font_size": f.font_size, "color": f.color, "skip_pages": sorted(f.skip)},
                "parts": [{"sub_area": p.sub_area, "per": p.per, **({k: sections[p.sub_area][k] for k in ("rows", "codes", "updated")}
                                                                     if p.sub_area in sections else {"missing": True})} for p in d.parts],
                "params": [p.view() for p in d.params],
                "informational": catalog.is_informational(d), "sections": list(sections.values())}

    NAME = re.compile(r"^[a-z][a-z0-9_]{1,31}$")

    def _build(self, name: str, f: dict) -> templates.ReportDef:
        if not self.NAME.match(name):
            raise ConfigError("template id: 2-32 lower-case letters, digits or _, starting with a letter")
        known = {s["name"] for s in catalog.page_sections(self.store())}
        parts = []
        for p in f.get("parts", []):
            if p.get("sub_area") not in known:
                raise ConfigError(f"page section {p.get('sub_area')!r} does not exist")
            if p.get("per") not in templates.PER:
                raise ConfigError("each part is drawn once per 'provider' or once per 'contract'")
            parts.append(templates.Part(p["sub_area"], p["per"]))
        if not parts:
            raise ConfigError("a template needs at least one page section")
        for key, label in (("title", "title"), ("file_name", "file name"), ("provider_sql", "provider query")):
            if not str(f.get(key, "")).strip():
                raise ConfigError(f"the {label} is required")
        fo = f.get("footer")
        footer = None if not fo else templates.Footer(str(fo["text"]), float(fo["x"]), float(fo["y"]), str(fo["font_name"]),
                                                        float(fo["font_size"]), str(fo["color"]),
                                                        frozenset(int(i) for i in fo.get("skip_pages", [])))
        sql = str(f["provider_sql"])
        params = templates.parse_params(f.get("params"), f"template {name}")
        validate.VALUES.update(p.name for p in params)
        for p in params:
            self._check_param_sql(p)
        from pdfreport.data.guard import check_read_only
        check_read_only(sql.replace("{db_name}", self.settings.database).replace("{temp_prov_tin}", "000000000"))
        return templates.ReportDef(name, str(f["title"]).strip(), str(f["file_name"]).strip(), sql, tuple(parts), footer,
                                   str(f.get("description", "")).strip(), str(f.get("category", "")).strip(), params)

    def _check_param_sql(self, p: templates.Param) -> None:
        from pdfreport.data.guard import check_read_only
        from pdfreport.data.template import compile_template
        try:
            check_read_only(compile_template(p.sql, self.settings.database, validate.VALUES).sql)
        except (QueryError, ConfigError, RowError) as exc:
            raise ConfigError(f"filter {p.label!r}: {exc}") from None

    def _sync_params(self) -> None:
        """Let queries use every template's filter names as placeholders (once per server run)."""
        if getattr(self, "_synced", False):
            return
        for d in report_mod.list_reports(self.repo()):
            validate.VALUES.update(p.name for p in d.params)
        self._synced = True

    def param_options(self, template: str, name: str, values: dict, tin: str | None = None) -> dict:
        """The choices of one filter, given the provider and the filters picked before it."""
        d = report_mod.load_report(self.repo(), template)
        param = next((p for p in d.params if p.name == name), None)
        if param is None:
            raise ConfigError(f"template {template!r} has no filter {name!r}")
        return self.run_param_query(param, d.params, values, tin)

    def query_run(self, sql: str, tin: str | None = None, values: dict | None = None, limit: int = 25) -> dict:
        """Run a query the way the report would (read-only, placeholders filled) and return the first rows. For the query builder."""
        from pdfreport.data.access import Runner
        text = str(sql or "").strip().rstrip(";").strip()
        if not text:
            raise ConfigError("write or build a query first")
        self._sync_params()
        base = {n: "" for n in validate.VALUES}
        base.update({"temp_prov_tin": str(tin or ""), "epsd_infrmtnl_ind": "N", **{k: str(v) for k, v in (values or {}).items() if k in validate.VALUES}})
        limit = max(1, min(int(limit), 200))
        result = Runner(self.engine, self.settings.database, base).run(f"SELECT * FROM (\n{text}\n) LIMIT {limit}", what="query")
        return {"columns": result.columns, "rows": [[plain(v) for v in r] for r in result.rows]}

    # -- saved queries and the queries of a template -------------------------------------------------------------
    def saved_queries(self) -> savedqueries.SavedQueries:
        self.store()
        return savedqueries.SavedQueries(self._plain, self.settings.database)

    def queries_list(self) -> dict:
        return {"queries": self.saved_queries().list(), "values": sorted(validate.VALUES)}

    def query_save(self, a: dict) -> dict:
        sql = str(a.get("sql", ""))
        from pdfreport.data import guard
        guard.check_read_only(sql.replace("{db_name}", self.settings.database))
        return {"query": self.saved_queries().save(a.get("name"), a.get("title"), a.get("note"), sql, a.get("samples"), a.get("fields"))}

    def query_delete(self, name: str) -> dict:
        self.saved_queries().delete(name)
        return {"deleted": name}

    def query_check(self, a: dict) -> dict:
        """Run a query with sample values; say what it reads, what it needs and what comes back."""
        sql = str(a.get("sql", "")).strip().rstrip(";").strip()
        self._sync_params()
        needs = savedqueries.placeholders(sql)
        known = set(validate.VALUES)
        checks = [{"ok": bool(sql), "check": "Has a query"}]
        from pdfreport.data import guard
        try:
            guard.check_read_only(sql.replace("{db_name}", self.settings.database))
            checks.append({"ok": True, "check": "Read-only: a single SELECT"})
        except Exception as e:      # noqa: BLE001 - shown to the user
            checks.append({"ok": False, "check": "Read-only: a single SELECT", "detail": str(e)})
        unknown = [n for n in needs if n not in known]
        checks.append({"ok": not unknown, "check": "Every {value} is a run value or a template filter",
                       "detail": ("not known here: " + ", ".join(unknown)) if unknown else ""})
        values = {k: str(v) for k, v in (a.get("values") or {}).items()}
        if a.get("tin"):
            values.setdefault("temp_prov_tin", str(a["tin"]))
        missing = [n for n in needs if n in known and not values.get(n)]
        out: dict[str, Any] = {"placeholders": needs, "unknown": unknown, "tables": savedqueries.tables_in(sql), "checks": checks, "missing": missing}
        if all(c["ok"] for c in checks) and sql:
            try:
                r = self.query_run(sql, a.get("tin"), values, 10)
                out.update(columns=r["columns"], rows=r["rows"])
                checks.append({"ok": True, "check": f"Runs and returns {len(r['rows'])} row(s) (first 10 shown)"})
            except Exception as e:      # noqa: BLE001
                checks.append({"ok": False, "check": "Runs on Snowflake", "detail": str(e)})
        return out

    def template_queries(self, template: str, values: dict | None = None) -> dict:
        """Every query a template's pages run: the stored SQL, the SQL with run values written in, and the tables it reads."""
        d = report_mod.load_report(self.repo(), template)
        values = {k: str(v) for k, v in (values or {}).items()}
        store, rows = self.store(), []
        for part in d.parts:
            draft = store.load_published(part.sub_area)
            for e in draft.entries:
                if e.table != LAYOUT or not e.data.get("QRY_TXT"):
                    continue
                sql = str(e.data["QRY_TXT"])
                rows.append({"sub_area": part.sub_area, "per": part.per, "id": e.id,
                             "page": plain(e.data["PAGE_NMBR"]), "frame": plain(e.data["FRM_NUM"]), "row": plain(e.data["ROW_ORDR"]),
                             "type": str(e.data.get("CMPNT_TYPE") or ""), "sql": sql, "filled": savedqueries.fill(sql, values, self.settings.database),
                             "tables": savedqueries.tables_in(sql), "placeholders": savedqueries.placeholders(sql)})
        return {"template": template, "title": d.title, "queries": rows, "filters": [p.view() for p in d.params]}

    def apply_query(self, sub_area: str, row_id_page: dict, sql: str) -> dict:
        """Write `sql` into QRY_TXT of one row and keep it as the draft of that page (not published)."""
        view = self.open(sub_area, None, False)
        row = next((r for r in view["rows"] if str(r["page"]) == str(row_id_page["page"]) and str(r["frame"]) == str(row_id_page["frame"])
                    and str(r["order"]) == str(row_id_page["row"]) and r["table"] == LAYOUT), None)
        if row is None:
            raise ConfigError("that row is no longer on the page; reload the Data screen")
        self.op("set_field", {"id": row["id"], "column": "QRY_TXT", "value": sql}, None)
        self.save()
        return {"sub_area": sub_area, "id": row["id"]}

    def param_test(self, params: list, name: str, values: dict, tin: str | None) -> dict:
        """Try the choices query of a filter that is still being edited (the template need not be saved yet)."""
        parsed = templates.parse_params(params, "filters")
        validate.VALUES.update(p.name for p in parsed)
        param = next((p for p in parsed if p.name == name), None)
        if param is None:
            raise ConfigError(f"no filter called {name!r}")
        self._check_param_sql(param)
        return self.run_param_query(param, parsed, values, tin)

    def run_param_query(self, param: templates.Param, all_params, values: dict, tin: str | None) -> dict:
        from pdfreport.data.access import Runner
        base = {"temp_prov_tin": str(tin or ""), "epsd_infrmtnl_ind": "N", "temp_prov_nm": "", "temp_cntrct_id": "",
                "temp_cntrct_nm": "", "msrmnt_prd_strt_dt": "", "cntrct_seq_nbr": "",
                **{p.name: "" for p in all_params}, **{k: str(v) for k, v in (values or {}).items() if k in {p.name for p in all_params}}}
        if param.level == "provider" and not tin:
            raise ConfigError(f"choose a provider first: the choices of {param.label!r} depend on it")
        result = Runner(self.engine, self.settings.database, base).run(param.sql, what=f"filter {param.label!r}")
        options, seen = [], set()
        for row in result.rows[:500]:
            value = "" if row[0] is None else str(plain(row[0]))
            if value in seen:
                continue
            seen.add(value)
            options.append({"value": value, "label": str(plain(row[1])) if len(row) > 1 and row[1] is not None else value})
        return {"name": param.name, "options": options, "truncated": len(result.rows) > 500}

    def _write_template(self, d: templates.ReportDef) -> None:
        rows = templates.to_rows(d)
        templates.parse(rows)
        self.store().write_published(Draft.from_rows(d.sub_area, rows, []), json.dumps({"app": "pdfreport", "template": d.name}))

    SECTION = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")

    def section_create(self, name: str, title: str = "New page") -> dict:
        """A brand-new page section with a heading and a text line, so a template can start from nothing."""
        name = name.strip().upper()
        if not self.SECTION.match(name):
            raise ConfigError("page section name: 3-64 capital letters, digits or _, starting with a letter")
        if name in {x["name"] for x in catalog.page_sections(self.store())}:
            raise ConfigError(f"a page section called {name} already exists")
        blank = {c: None for c in columns()[LAYOUT] if not c.startswith(SYSTEM_PREFIX) and c not in NOT_EDITABLE}
        base = {**blank, "PDF_SUB_AREA_NM": name, "PAGE_SUB_AREA_NM": name, "PAGE_NMBR": 1, "FRM_NUM": 1}
        title = (title or "New page").replace("'", "''")
        rows = [
            {**base, "ROW_ORDR": 1, "CMPNT_TYPE": "text", "QRY_TXT": f"SELECT '{title}' AS TXT", "FNT_NM": "calibrib", "FNT_SIZE": 18, "ALGNMNT": "LEFT",
             "REQ_FONTS": '["calibri.ttf","calibrib.ttf","calibrii.ttf","Helvetica.ttf"]', "PAGE_POS_CNFG": '{ "start_x": 30, "start_y": 50, "page_top_y": 715 }',
             "FRAME_CNFG": '{ "frame_type": "full", "frame_width": 530, "gap": 2, "frame_border_width": 0, "frame_border_color": "#FFFFFF", "frame_border_sides": [] }'},
            {**base, "ROW_ORDR": 2, "CMPNT_TYPE": "empty_space", "SPC_HGHT": 8},
            {**base, "ROW_ORDR": 3, "CMPNT_TYPE": "text", "QRY_TXT": "SELECT 'Add text, tables and charts from the Add component button.' AS TXT", "FNT_NM": "calibri", "FNT_SIZE": 10, "ALGNMNT": "LEFT"},
        ]
        self.store().write_published(Draft.from_rows(name, rows, []), json.dumps({"app": "pdfreport", "section": name}))
        return {"created": name}

    def template_save(self, name: str, fields: dict) -> dict:
        report_mod.load_report(self.repo(), name)                    # must exist
        self._write_template(self._build(name, fields))
        return {"saved": name}

    def template_create(self, name: str, fields: dict, copy_of: str | None = None) -> dict:
        if templates.PREFIX + name.upper() in self.repo().templates():
            raise ConfigError(f"a template called {name!r} already exists")
        if copy_of:
            src = report_mod.load_report(self.repo(), copy_of)
            fields = {"title": src.title + " (copy)", "description": src.description, "category": src.category,
                      "file_name": src.file_name, "provider_sql": src.provider_sql, "parts": [{"sub_area": p.sub_area, "per": p.per} for p in src.parts],
                      "footer": None if not src.footer else {"text": src.footer.text, "x": src.footer.x, "y": src.footer.y,
                                                             "font_name": src.footer.font_name, "font_size": src.footer.font_size,
                                                             "color": src.footer.color, "skip_pages": sorted(src.footer.skip)},
                      "params": [p.view() for p in src.params],
                      **{k: v for k, v in fields.items() if v}}
        self._write_template(self._build(name, fields))
        return {"created": name}

    def template_archive(self, name: str) -> dict:
        self.store().retire(templates.PREFIX + name.upper())
        return {"archived": name}

    def template_restore(self, name: str) -> dict:
        self.store().restore(templates.PREFIX + name.upper())
        return {"restored": name}

    def template_roll_back(self, name: str) -> dict:
        self.store().roll_back(templates.PREFIX + name.upper())
        return {"rolled_back": name}

    def thumb(self, name: str, etag: str) -> tuple[str, bytes | None]:
        lib = {t["name"]: t for t in catalog.library(self.store(), self.repo(), self.providers())}
        t = lib.get(name)
        return self.jobs.thumb(name, etag or (t or {}).get("etag", ""), (t or {}).get("sample_tin"))

    def tables(self) -> dict:
        return {"tables": catalog.source_tables(self.engine, self.settings.database), "schema": catalog.SOURCE_SCHEMA}

    def table(self, name: str, limit: int = 25) -> dict:
        return catalog.table_sample(self.engine, self.settings.database, name, max(1, min(int(limit), 200)))

    def account_tables(self, refresh: bool = False) -> dict:
        self.store()
        return {"tables": catalog.account_tables(self._plain, refresh), "database": self.settings.database}

    def account_table(self, fqn: str, limit: int = 25) -> dict:
        self.store()
        return catalog.account_sample(self._plain, fqn, max(1, min(int(limit), 200)))

    def refresh_data(self) -> dict:
        self.engine.forget()
        catalog._ACCOUNT.update(at=0.0, items=[])
        self._providers = None
        return {"ok": True}

    def assets_list(self) -> dict:
        files = assetstore.listing(self._render_conn(), self.settings.database)
        return {"files": [f for f in files], "stage": assetstore.stage_ref(self.settings.database)}

    def asset_upload(self, kind: str, name: str, data_b64: str) -> dict:
        if not re.match(r"^[\w .()-]{1,80}\.[A-Za-z0-9]{2,5}$", name):
            raise ConfigError("file name: letters, digits, space, - _ . ( ) and an extension")
        raw = base64.b64decode(data_b64)
        if len(raw) > 8_000_000:
            raise ConfigError("files up to 8 MB")
        if kind == "Images" and Path(name).suffix.lower() not in assetstore.IMAGE_TYPES:
            raise ConfigError("images: png, jpg, gif or svg")
        if kind == "Fonts" and Path(name).suffix.lower() != ".ttf":
            raise ConfigError("fonts: .ttf files")
        assetstore.put_bytes(self._render_conn(), self.settings.database, kind, name, raw)
        self._assets = None
        return self.assets_list()

    def asset_remove(self, kind: str, name: str) -> dict:
        assetstore.remove(self._render_conn(), self.settings.database, kind, name)
        self._assets = None
        return self.assets_list()

    def render_start(self, template: str, tins: list[str], params: dict | None = None) -> dict:
        d = report_mod.load_report(self.repo(), template)
        known = {p.name for p in d.params}
        params = {k: str(v) for k, v in (params or {}).items() if k in known}
        missing = [p.label for p in d.params if p.required and not params.get(p.name) and not p.default]
        if missing:
            raise ConfigError("choose a value for: " + ", ".join(missing))
        return {"jobs": self.jobs.start(template, [str(t).strip() for t in tins], params)}

    def job(self, job_id: str) -> dict:
        return self.jobs.get(job_id).view()

    # -- validation ---------------------------------------------------------------------------------------
    def validate_start(self, template: str, tin: str, draft: bool = False, params: dict | None = None) -> dict:
        """Validate a published template, or (draft=True) what is open in the Studio right now, through the real renderer."""
        if draft:
            if self.draft is None:
                raise ConfigError("open a page section in the Studio first")
            if template not in preview.reports_using(self.repo(), [self.draft.sub_area]).get(self.draft.sub_area, []):
                raise ConfigError(f"template '{template}' does not draw {self.draft.sub_area}")
        report_mod.load_report(self.repo(), template)                                  # unknown name: fail now, not in the job
        return self.validations.start(template, str(tin).strip(), self.draft if draft else None, params)

    def validate_job(self, run_id: str) -> dict:
        return self.validations.get(run_id).view(full=True)

    def validate_recent(self) -> dict:
        d = self.draft
        using = preview.reports_using(self.repo(), [d.sub_area]).get(d.sub_area, []) if d is not None else []
        return {"runs": self.validations.recent(), "draft": None if d is None else {"sub_area": d.sub_area, "code": self.code, "templates": using}}

    ERRORS = (ConfigError, QueryError, RowError)
    PUBLISHED = PUBLISHED
