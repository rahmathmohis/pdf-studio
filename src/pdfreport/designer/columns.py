"""Column types and lengths of the two metadata tables, read once from sql/ddl.sql (no database call)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pdfreport.designer.draft import CHART, LAYOUT

DDL = Path(__file__).resolve().parents[3] / "sql" / "ddl.sql"
TABLES = {LAYOUT: "CRCA_DX_AUDT_PDF_MTDT_STG", CHART: "CRCA_DX_AUDT_PDF_GRPH_MTDT_STG"}
COLUMN = re.compile(r"^\s+([A-Z][A-Z0-9_]*)\s+(VARCHAR\((\d+)\)|NUMBER\(\d+,\d+\)|TIMESTAMP_NTZ\(\d+\)|DATE)", re.M)


@dataclass(frozen=True)
class Column:
    name: str
    kind: str                 # number | text | time
    length: int | None        # VARCHAR size


@lru_cache(maxsize=1)
def columns() -> dict[str, dict[str, Column]]:
    text = DDL.read_text(encoding="utf-8")
    out: dict[str, dict[str, Column]] = {}
    for table, name in TABLES.items():
        start = text.index(f"{name} (")
        body = text[start: text.index(");", start)]
        found = {}
        for m in COLUMN.finditer(body):
            kind = "text" if m.group(2).startswith("VARCHAR") else "number" if m.group(2).startswith("NUMBER") else "time"
            found[m.group(1)] = Column(m.group(1), kind, int(m.group(3)) if m.group(3) else None)
        out[table] = found
    return out
