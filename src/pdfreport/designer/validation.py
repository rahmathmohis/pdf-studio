"""Background validation runs for the web app: a published template, or a snapshot of the draft being edited."""
from __future__ import annotations

import copy
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from pdfreport import report as report_mod
from pdfreport.data.connection import connect
from pdfreport.designer import preview
from pdfreport.errors import ConfigError
from pdfreport.metadata.repository import SnowflakeRepository
from pdfreport.validate.service import validate_report

ROOT = Path(tempfile.gettempdir()) / "pdfreport-validations"
KEEP = 24


@dataclass
class Validation:
    id: str
    template: str
    tin: str
    sub_area: str = ""                 # set when this validates a Studio draft
    state: str = "queued"              # queued | running | done | error
    message: str = ""
    created: float = field(default_factory=time.time)
    seconds: float = 0.0
    pdf: str = ""
    report: dict | None = None         # the scan manifest (validate.model.ScanReport.to_dict)
    params: dict = field(default_factory=dict)
    draft: object | None = None        # a snapshot of the open draft, taken when the run starts

    def view(self, full: bool = False) -> dict:
        out = {"id": self.id, "template": self.template, "tin": self.tin, "sub_area": self.sub_area, "draft": self.draft is not None,
               "state": self.state, "message": self.message, "seconds": round(self.seconds, 1), "pdf": self.pdf,
               "created": self.created, "summary": (self.report or {}).get("summary")}
        if full:
            out["report"] = self.report
        return out


class Validations:
    def __init__(self, session):
        self.s = session
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="validate")
        self._runs: dict[str, Validation] = {}
        self._lock = threading.Lock()
        ROOT.mkdir(parents=True, exist_ok=True)

    def start(self, template: str, tin: str, draft=None, params: dict | None = None) -> dict:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError(f"provider TIN {tin!r} must be 9 digits")
        run = Validation(uuid.uuid4().hex[:10], template, tin, params=dict(params or {}))
        if draft is not None:
            run.draft, run.sub_area = copy.deepcopy(draft), draft.sub_area       # what is on screen now, not what is saved
        with self._lock:
            self._runs[run.id] = run
        self._pool.submit(self._run, run)
        self._trim()
        return run.view()

    def get(self, run_id: str) -> Validation:
        run = self._runs.get(run_id)
        if run is None:
            raise ConfigError("unknown validation")
        return run

    def recent(self) -> list[dict]:
        return [r.view() for r in sorted(self._runs.values(), key=lambda r: -r.created)]

    def folder(self, run_id: str) -> Path:
        return ROOT / run_id

    def _trim(self) -> None:
        with self._lock:
            for run in sorted(self._runs.values(), key=lambda r: -r.created)[KEEP:]:
                self._runs.pop(run.id, None)
                shutil.rmtree(self.folder(run.id), ignore_errors=True)

    def _run(self, run: Validation) -> None:
        started = time.time()
        run.state = "running"
        conn = None
        try:
            settings = self.s.settings
            conn = connect(settings, paramstyle="qmark")
            base = SnowflakeRepository(conn, settings.database)
            report = report_mod.load_report(base, run.template)
            repo = base
            if run.draft is not None:
                repo = preview.DraftRepository(base, run.draft)
                report = preview.preview_report(report, run.draft.sub_area)
            result, pdf = validate_report(conn, settings, report, repo, run.tin, self.folder(run.id), self.s.assets(),
                                          engine=self.s.engine, params=run.params)
            run.pdf, run.report, run.state = pdf.name, result.to_dict(), "done"
        except Exception as exc:                       # a failed run is a result to show, not a crashed server
            run.state, run.message = "error", f"{type(exc).__name__}: {str(exc)[:400]}"
        finally:
            run.seconds = time.time() - started
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
