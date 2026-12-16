"""Report images and fonts live on a Snowflake internal stage. This module mirrors them into a throw-away cache.

ReportLab and matplotlib read fonts and pictures from disk, so the stage is downloaded once into the system temp
folder (`<temp>/pdfreport-assets/<database>/{Images,Fonts}`) and refreshed only when the stage listing changes.
Nothing in the repository holds a font or a picture; deleting the cache loses nothing.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import threading
from pathlib import Path

from pdfreport.config import SnowflakeSettings
from pdfreport.errors import ConfigError

STAGE = "CRCA_ANTM_STG.PDF_ASSETS"
KINDS = ("Images", "Fonts")
SIDE = ("Thumbs",)              # kept on the stage but never needed by the renderer
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".svg"}
_lock = threading.Lock()


def stage_ref(db: str) -> str:
    return f"@{db}.{STAGE}"


def cache_root(db: str) -> Path:
    return Path(tempfile.gettempdir()) / "pdfreport-assets" / db


def listing(conn, db: str) -> list[dict]:
    """[{kind, name, size, md5, modified}] for every file on the stage."""
    cur = conn.cursor()
    cur.execute(f"LIST {stage_ref(db)}")
    out = []
    for name, size, md5, modified in cur.fetchall():
        parts = name.split("/", 2)                       # pdf_assets/<Kind>/<file>
        if len(parts) == 3 and parts[1] in KINDS:
            out.append({"kind": parts[1], "name": parts[2], "size": int(size), "md5": md5, "modified": str(modified)})
    return sorted(out, key=lambda r: (r["kind"], r["name"].lower()))


def _fingerprint(files: list[dict]) -> str:
    return hashlib.sha1(json.dumps([(f["kind"], f["name"], f["md5"]) for f in files]).encode()).hexdigest()


def sync(conn, settings: SnowflakeSettings) -> Path:
    """Make the cache match the stage; returns the folder holding Images/ and Fonts/. Cheap when nothing changed."""
    db = settings.database
    root = cache_root(db)
    with _lock:
        files = listing(conn, db)
        if not files:
            raise ConfigError(f"the stage {stage_ref(db)} is empty; run `pdfreport install` to upload images and fonts")
        mark = root / ".fingerprint"
        want = _fingerprint(files)
        if mark.is_file() and mark.read_text() == want and all((root / f["kind"] / f["name"]).is_file() for f in files):
            return root
        cur = conn.cursor()
        for kind in KINDS:
            target = root / kind
            target.mkdir(parents=True, exist_ok=True)
            cur.execute(f"GET {stage_ref(db)}/{kind}/ 'file://{target.as_posix()}/' PARALLEL=8")
        mark.write_text(want)
    return root


def upload(conn, db: str, kind: str, path: Path, name: str | None = None) -> str:
    """Put one local file on the stage under Images/ or Fonts/ (replacing a file of the same name)."""
    if kind not in KINDS + SIDE:
        raise ConfigError(f"asset kind must be one of {KINDS + SIDE}")
    if not path.is_file():
        raise ConfigError(f"{path} is not a file")
    src = path
    if name and name != path.name:                       # PUT keeps the file name, so stage it under the wanted one
        tmp = Path(tempfile.mkdtemp(prefix="pdfreport-up-")) / name
        tmp.write_bytes(path.read_bytes())
        src = tmp
    conn.cursor().execute(f"PUT 'file://{src.as_posix()}' {stage_ref(db)}/{kind} AUTO_COMPRESS=FALSE OVERWRITE=TRUE")
    return src.name


def remove(conn, db: str, kind: str, name: str) -> None:
    if kind not in KINDS or "/" in name or ".." in name:
        raise ConfigError("bad asset name")
    conn.cursor().execute(f"REMOVE {stage_ref(db)}/{kind}/{name}")


def put_bytes(conn, db: str, kind: str, name: str, data: bytes) -> None:
    folder = Path(tempfile.mkdtemp(prefix="pdfreport-put-"))
    path = folder / name
    path.write_bytes(data)
    upload(conn, db, kind, path)


def fetch_bytes(conn, db: str, kind: str, name: str) -> bytes | None:
    """One small file from the stage, or None when it is not there."""
    cur = conn.cursor()
    cur.execute(f"LIST {stage_ref(db)}/{kind}/{name}")
    if not cur.fetchall():
        return None
    folder = Path(tempfile.mkdtemp(prefix="pdfreport-get-"))
    cur.execute(f"GET {stage_ref(db)}/{kind}/{name} 'file://{folder.as_posix()}/'")
    got = folder / name
    return got.read_bytes() if got.is_file() else None
