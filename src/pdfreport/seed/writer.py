"""Write built seed rows into the source tables. Re-running replaces only the rows this seeder wrote."""
from __future__ import annotations

from datetime import date, datetime

from pdfreport.errors import RowError

RUN_ID = "SEED"
CHUNK = 1000
FILL_DTM = datetime(2026, 2, 10, 10, 0, 0)


def _columns(cur, db: str, schema: str, table: str) -> dict[str, tuple]:
    cur.execute(f"SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE, COLUMN_DEFAULT "
                f"FROM {db}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s", (schema, table))
    cols = {r[0]: r[1:] for r in cur.fetchall()}
    if not cols:
        raise RowError(f"{schema}.{table} does not exist in {db}; run `pdfreport init` first")
    return cols


def _filler(dtype: str, length: int | None):
    if dtype == "TEXT":
        return "SEED"[: length or 4]
    if dtype == "NUMBER" or dtype == "FIXED" or dtype == "FLOAT":
        return 0
    if dtype == "DATE":
        return date(2000, 1, 1)
    return FILL_DTM


def load(conn, db: str, schema: str, data: dict[str, list[dict]], clnt_id: int, tnnt_id: int) -> list[str]:
    edl = {"EDL_RUN_ID": RUN_ID, "EDL_SOR_CD": "NA", "EDL_CLNT_ID": clnt_id, "EDL_TNNT_ID": tnnt_id,
           "EDL_LOAD_DTM": FILL_DTM, "EDL_INCRMNTL_LOAD_DTM": FILL_DTM}
    cur = conn.cursor()
    report = []
    conn.autocommit(False)
    try:
        for table, rows in data.items():
            cols = _columns(cur, db, schema, table)
            used = {k for r in rows for k in r}
            unknown = sorted(used - set(cols))
            if unknown:
                raise RowError(f"{table}: columns not in the table: {unknown}")
            names = sorted(used | set(edl) | {n for n, (_, _, nullable, default) in cols.items()
                                              if nullable == "NO" and default is None})
            fallback = {n: (_filler(cols[n][0], cols[n][1]) if cols[n][2] == "NO" and cols[n][3] is None else None)
                        for n in names}
            sql = f"INSERT INTO {db}.{schema}.{table} ({', '.join(names)}) VALUES ({', '.join(['%s'] * len(names))})"
            cur.execute(f"DELETE FROM {db}.{schema}.{table} WHERE EDL_RUN_ID = %s", (RUN_ID,))
            tuples = [tuple(edl[n] if n in edl else r.get(n, fallback[n]) if r.get(n) is not None else fallback[n]
                            for n in names) for r in rows]
            for i in range(0, len(tuples), CHUNK):
                cur.executemany(sql, tuples[i:i + CHUNK])
            cur.execute(f"SELECT COUNT(*) FROM {db}.{schema}.{table} WHERE EDL_RUN_ID = %s", (RUN_ID,))
            got = cur.fetchone()[0]
            if got != len(rows):
                raise RowError(f"{table}: built {len(rows)} rows but the table has {got} after the load")
            report.append(f"{table}: {got} rows (match)")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.autocommit(True)
    return report
