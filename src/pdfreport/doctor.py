"""`pdfreport doctor`: says what works and what to fix. Read-only. Never prints secrets."""
from __future__ import annotations

import sys
from pathlib import Path

from pdfreport.config import SnowflakeSettings, load_snowflake
from pdfreport.errors import ConfigError

FONT_FILES = ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf")
FONT_DIRS = (Path("C:/Windows/Fonts"),)


def _line(ok: bool | None, text: str) -> None:
    mark = {True: "ok     ", False: "FIX    ", None: "info   "}[ok]
    print(f"{mark}{text}")


def _scrub(text: str, s: SnowflakeSettings) -> str:
    return text.replace(s.secret, "<secret>") if s.secret else text


def _fonts() -> bool:
    found = {f: next((d / f for d in FONT_DIRS if (d / f).is_file()), None) for f in FONT_FILES}
    missing = [f for f, p in found.items() if p is None]
    _line(not missing, "Calibri fonts: " + ("all four found" if not missing else "missing " + ", ".join(missing)))
    return not missing


def _snowflake(s: SnowflakeSettings) -> bool:
    from pdfreport.data.connection import connect

    try:
        conn = connect(s)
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
        return True
    except Exception as exc:
        _line(False, "Snowflake query failed: " + _scrub(str(exc).splitlines()[0], s)[:300])
        return False
    finally:
        conn.close()


def run(env_path: Path) -> int:
    ok = True
    _line(sys.version_info >= (3, 12), f"Python {sys.version.split()[0]}")
    ok &= _fonts()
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
