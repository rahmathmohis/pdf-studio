"""Read the legacy pipe-delimited metadata files and load them into the two tables."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pdfreport.errors import RowError

RUN_ID = "SAMPLE_LOAD"
NULL_TOKENS = {"null"}  # NULL / null mean SQL NULL; an empty cell stays an empty string (the legacy renderer needs it)


@dataclass(frozen=True)
class Source:
    key: str
    file: str
    table: str          # schema.table inside the database
    required: tuple[str, ...]
    unique: tuple[str, ...]


SOURCES = (
    Source("layout", "CRCA_DX_AUDT_PDF_MTDT_Load.txt", "CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG",
           ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR", "CMPNT_TYPE"),
           ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR")),
    Source("chart", "CRCA_DX_AUDT_PDF_GRPH_MTDT_Load.txt", "CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_GRPH_MTDT_STG",
           ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR"),
           ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR")),
)


def read(path: Path, src: Source) -> tuple[list[str], list[list[str | None]]]:
    """Parse one file. Fails with the file, line and column of the first problem."""
    lines = [l for l in path.read_text(encoding="utf-8").split("\n") if l.strip()]
    cols = lines[0].rstrip("\r").split("|")
    rows, seen = [], {}
    for n, line in enumerate(lines[1:], start=2):
        parts = line.rstrip("\r").split("|")
        if len(parts) != len(cols):
            raise RowError(f"{src.file} line {n}: {len(parts)} fields, header has {len(cols)}")
        row = [None if p.strip().lower() in NULL_TOKENS else p.replace("\\\\", "\\") for p in parts]  # file escape: \\ is one backslash, as in Snowflake COPY
        rec = dict(zip(cols, row))
        for c in src.required:
            if rec.get(c) in (None, ""):
                raise RowError(f"{src.file} line {n}: required column {c} is empty")
        key = tuple(rec[c] for c in src.unique)
        if key in seen:
            raise RowError(f"{src.file} line {n}: duplicate row key {key}, first seen on line {seen[key]}")
        seen[key] = n
        rows.append(row)
    return cols, rows


def load(conn, db_name: str, data_dir: Path, clnt_id: int, tnnt_id: int, dry_run: bool = False) -> list[str]:
    """Load both files; returns a report line per file. Replaces only rows this loader wrote earlier."""
    report = []
    for src in SOURCES:
        cols, rows = read(data_dir / src.file, src)
        if dry_run:
            report.append(f"{src.key}: {len(rows)} rows, {len(cols)} columns parsed from {src.file} (nothing written)")
            continue
        table = f"{db_name}.{src.table}"
        cur = conn.cursor()
        cur.execute(f"SELECT COLUMN_NAME, DATA_TYPE FROM {db_name}.INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s", tuple(src.table.split(".")))
        live = dict(cur.fetchall())
        unknown = [c for c in cols if c not in live]
        if unknown:
            raise RowError(f"{src.file}: columns not in {src.table}: {unknown}")
        now = datetime.utcnow()
        edl = {"EDL_LOAD_DTM": now, "EDL_INCRMNTL_LOAD_DTM": now, "EDL_RUN_ID": RUN_ID,
               "EDL_SOR_CD": "NA", "EDL_CLNT_ID": clnt_id, "EDL_TNNT_ID": tnnt_id}
        all_cols = list(cols) + [c for c in edl if c not in cols]
        sql = f"INSERT INTO {table} ({', '.join(all_cols)}) VALUES ({', '.join(['%s'] * len(all_cols))})"
        text = [live[c] == "TEXT" for c in cols]   # empty text cells stay '', other empty cells become NULL
        rows = [[v if v != "" or t else None for v, t in zip(r, text)] for r in rows]
        data = [tuple(r) + tuple(edl[c] for c in edl if c not in cols) for r in rows]
        conn.autocommit(False)
        try:
            cur.execute(f"DELETE FROM {table} WHERE EDL_RUN_ID = %s", (RUN_ID,))
            cur.executemany(sql, data)
            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE EDL_RUN_ID = %s", (RUN_ID,))
            got = cur.fetchone()[0]
            if got != len(rows):
                raise RowError(f"{src.key}: file has {len(rows)} rows but the table has {got} after the load")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.autocommit(True)
        report.append(f"{src.key}: {len(rows)} rows in file, {got} in {src.table} (match)")
    return report
