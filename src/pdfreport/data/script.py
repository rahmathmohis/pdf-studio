"""Run the DDL script. Only idempotent CREATE ... IF NOT EXISTS statements are allowed."""
from __future__ import annotations

import re
from pathlib import Path

from pdfreport.config import IDENT
from pdfreport.errors import QueryError

ALLOWED = re.compile(r"^CREATE (DATABASE|SCHEMA|TABLE|STAGE) IF NOT EXISTS ", re.I)


def statements(path: Path, db_name: str) -> list[str]:
    """Fill {db_name}, drop comments, split on statement ends, refuse anything but safe creates."""
    if not IDENT.match(db_name):
        raise QueryError("database name is not a valid identifier")
    text = path.read_text(encoding="utf-8").replace("{db_name}", db_name)
    text = "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("--"))
    out = [p.strip() for p in re.split(r";\s*(?:\n|$)", text) if p.strip()]
    for stmt in out:
        if not ALLOWED.match(stmt):
            raise QueryError("only CREATE ... IF NOT EXISTS is allowed in the DDL script: " + stmt[:60])
    return out


def run(cursor, path: Path, db_name: str) -> list[str]:
    """Execute every statement; return the object names created or confirmed."""
    done = []
    for stmt in statements(path, db_name):
        cursor.execute(stmt)
        done.append(re.match(r"CREATE \w+ IF NOT EXISTS (\S+)", stmt, re.I).group(1))
    return done
