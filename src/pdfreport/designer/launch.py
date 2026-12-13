"""`pdfreport designer`."""
from __future__ import annotations

import webbrowser
from pathlib import Path

from pdfreport.config import load_snowflake
from pdfreport.designer.server import serve
from pdfreport.designer.session import Session
from pdfreport.errors import ConfigError


def run(env: Path, port: int, assets: Path, out: Path, open_browser: bool = True) -> int:
    try:
        settings = load_snowflake(env)
        if not settings.database:
            raise ConfigError("Set SNOWFLAKE_DATABASE in .env")
        session = Session(settings, assets, out)
        session.store().sub_areas()               # fail now, with a clear message, if Snowflake cannot be reached
    except Exception as exc:
        print("FIX    " + str(exc))
        return 1
    serve(session, port, on_ready=(lambda: webbrowser.open(f"http://127.0.0.1:{port}")) if open_browser else None)
    return 0
