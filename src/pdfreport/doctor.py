"""`pdfreport doctor`: says what works and what to fix. Read-only. Never prints secrets."""
from __future__ import annotations

import sys
from pathlib import Path

from pdfreport.config import SnowflakeSettings, load_snowflake
from pdfreport.errors import ConfigError



def _line(ok: bool | None, text: str) -> None:
    mark = {True: "ok     ", False: "FIX    ", None: "info   "}[ok]
    print(f"{mark}{text}")


def _scrub(text: str, s: SnowflakeSettings) -> str:
    return text.replace(s.secret, "<secret>") if s.secret else text


def _snowflake(s: SnowflakeSettings) -> bool:
    from pdfreport.data.connection import connect

    try:
        conn = connect(s, paramstyle="qmark")
    except Exception as exc:  # connector raises many types; report the cause without secrets
        _line(False, "Snowflake connection failed: " + _scrub(str(exc).splitlines()[0], s)[:300])
        return False
    try:
        cur = conn.cursor()
        cur.execute("SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_ACCOUNT_NAME()")
        user, role, account = cur.fetchone()
        _line(True, f"Snowflake connected as {user} with role {role} on account {account}")
        cur.execute("SHOW WAREHOUSES")
        names = [r[0] for r in cur.fetchall()]
        _line(None, "Warehouses you can see: " + (", ".join(names) or "none"))
        cur.execute("SHOW DATABASES")
        names = [r[1] for r in cur.fetchall()]
        _line(None, "Databases you can see: " + (", ".join(names) or "none"))
        return _content(conn, s)
    except Exception as exc:
        _line(False, "Snowflake query failed: " + _scrub(str(exc).splitlines()[0], s)[:300])
        return False
    finally:
        conn.close()


def _content(conn, s: SnowflakeSettings) -> bool:
    """Everything the app reads lives in Snowflake: templates, page layouts, images and fonts."""
    from pdfreport import assetstore
    from pdfreport.metadata.repository import SnowflakeRepository
    if not s.database:
        _line(False, "Set SNOWFLAKE_DATABASE in .env")
        return False
    ok = True
    try:
        found = SnowflakeRepository(conn, s.database).templates()
        _line(bool(found), f"{len(found)} report templates in {s.database}" if found else
              "no report templates in Snowflake: run `pdfreport install`")
        ok &= bool(found)
        files = assetstore.listing(conn, s.database)
        fonts = [f for f in files if f["kind"] == "Fonts"]
        _line(bool(files), f"{len(files) - len(fonts)} images and {len(fonts)} fonts on the stage" if files else
              "the asset stage is empty: run `pdfreport assets`")
        ok &= bool(files)
    except Exception as exc:
        _line(False, "content check failed: " + _scrub(str(exc).splitlines()[0], s)[:300])
        return False
    return ok


def run(env_path: Path) -> int:
    ok = True
    _line(sys.version_info >= (3, 12), f"Python {sys.version.split()[0]}")
    try:
        settings = load_snowflake(env_path)
    except ConfigError as exc:
        _line(False, str(exc))
        return 1
    missing = settings.missing()
    if missing:
        _line(False, "Fill these in .env: " + ", ".join(missing))
        return 1
    _line(True, f"Settings read: account {settings.account}, user {settings.user}, role {settings.role}")
    _line(None, f"Warehouse: {settings.warehouse or 'not chosen yet'}; database: {settings.database or 'not chosen yet'}")
    ok &= _snowflake(settings)
    return 0 if ok else 1
