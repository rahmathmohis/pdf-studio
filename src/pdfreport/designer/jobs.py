"""Background work for the web app: generating PDFs for providers, and the thumbnails on the template cards."""
from __future__ import annotations

import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from pdfreport import assetstore, report as report_mod
from pdfreport.data.connection import connect
from pdfreport.errors import ConfigError, QueryError, RowError
from pdfreport.metadata.repository import SnowflakeRepository

ROOT = Path(tempfile.gettempdir()) / "pdfreport-jobs"
KEEP = 24
PAGE_DPI = 90
THUMB_DPI = 44


@dataclass
class Job:
    id: str
    template: str
    tin: str
    state: str = "queued"          # queued | running | done | error
    message: str = ""
    created: float = field(default_factory=time.time)
    seconds: float = 0.0
    pdf: str = ""
    pages: list[dict] = field(default_factory=list)
    queries: int = 0
    params: dict = field(default_factory=dict)

    def view(self) -> dict:
        return {"id": self.id, "template": self.template, "tin": self.tin, "state": self.state, "message": self.message,
                "seconds": round(self.seconds, 1), "pdf": self.pdf, "pages": self.pages, "queries": self.queries,
                "created": self.created, "params": self.params}


class Jobs:
    def __init__(self, session):
        self.s = session
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="job")
        self._thumb_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="thumb")
        self._jobs: dict[str, Job] = {}
        self._thumbs: dict[tuple[str, str], bytes | None] = {}
        self._thumb_busy: set[tuple[str, str]] = set()
        self._lock = threading.Lock()
        ROOT.mkdir(parents=True, exist_ok=True)

    # ---- full reports -------------------------------------------------------------------------------------
    def start(self, template: str, tins: list[str], params: dict | None = None) -> list[dict]:
        out = []
        for tin in tins:
            if not (tin.isdigit() and len(tin) == 9):
                raise ConfigError(f"provider TIN {tin!r} must be 9 digits")
            job = Job(uuid.uuid4().hex[:10], template, tin, params=dict(params or {}))
            with self._lock:
                self._jobs[job.id] = job
            self._pool.submit(self._run, job)
            out.append(job.view())
        self._trim()
        return out

    def get(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise ConfigError("unknown job")
        return job

    def recent(self) -> list[dict]:
        return [j.view() for j in sorted(self._jobs.values(), key=lambda j: -j.created)]

    def folder(self, job_id: str) -> Path:
        return ROOT / job_id

    def _trim(self) -> None:
        with self._lock:
            for job in sorted(self._jobs.values(), key=lambda j: -j.created)[KEEP:]:
                self._jobs.pop(job.id, None)
                shutil.rmtree(self.folder(job.id), ignore_errors=True)

    def _run(self, job: Job) -> None:
        started = time.time()
        job.state = "running"
        conn = None
        try:
            conn = connect(self.s.settings, paramstyle="qmark")
            repo = SnowflakeRepository(conn, self.s.settings.database)
            defn = report_mod.load_report(repo, job.template)
            before = self.s.engine.executed
            folder = self.folder(job.id)
            pdf = report_mod.render(conn, self.s.settings, defn, job.tin, folder, self.s.assets(), repo=repo, engine=self.s.engine, params=job.params)
            with pymupdf.open(pdf) as doc:
                for n, page in enumerate(doc, start=1):
                    page.get_pixmap(dpi=PAGE_DPI).save(folder / f"page_{n:02d}.png")
                    job.pages.append({"n": n, "file": f"page_{n:02d}.png", "width": page.rect.width, "height": page.rect.height})
            job.pdf = pdf.name
            job.queries = self.s.engine.executed - before
            job.state = "done"
        except (ConfigError, QueryError, RowError) as exc:
            job.state, job.message = "error", str(exc)
        except Exception as exc:                                   # a bug: report it on the job, keep the server up
            job.state, job.message = "error", f"unexpected error: {type(exc).__name__}: {exc}"
        finally:
            job.seconds = time.time() - started
            if conn is not None:
                conn.close()

    # ---- thumbnails ---------------------------------------------------------------------------------------
    def thumb(self, name: str, etag: str, tin: str | None) -> tuple[str, bytes | None]:
        """('ready', png) | ('pending', None) | ('none', None). A new thumbnail is made in the background."""
        key = (name, etag)
        with self._lock:
            if key in self._thumbs:
                return ("ready", self._thumbs[key]) if self._thumbs[key] else ("none", None)
            if key in self._thumb_busy:
                return "pending", None
            if not tin:
                return "none", None
            self._thumb_busy.add(key)
        self._thumb_pool.submit(self._make_thumb, key, tin)
        return "pending", None

    def _make_thumb(self, key: tuple[str, str], tin: str) -> None:
        name, etag = key
        file = f"{name}_{etag}.png"
        conn, data = None, None
        try:
            conn = connect(self.s.settings, paramstyle="qmark")
            data = assetstore.fetch_bytes(conn, self.s.settings.database, "Thumbs", file)
            if data is None:
                repo = SnowflakeRepository(conn, self.s.settings.database)
                defn = report_mod.load_report(repo, name)
                folder = Path(tempfile.mkdtemp(prefix="pdfreport-thumb-"))
                pdf = report_mod.render(conn, self.s.settings, defn, tin, folder, self.s.assets(), repo=repo,
                                        engine=self.s.engine, only_first_page=True)
                with pymupdf.open(pdf) as doc:
                    data = doc[0].get_pixmap(dpi=THUMB_DPI).tobytes("png")
                shutil.rmtree(folder, ignore_errors=True)
                assetstore.put_bytes(conn, self.s.settings.database, "Thumbs", file, data)
        except Exception:                                          # a card without a picture is fine; the template page says why
            data = None
        finally:
            if conn is not None:
                conn.close()
            with self._lock:
                self._thumbs[key] = data
                self._thumb_busy.discard(key)
