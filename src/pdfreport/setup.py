"""`pdfreport init` and `pdfreport load-metadata`."""
from __future__ import annotations

from pathlib import Path

from pdfreport.config import load_snowflake
from pdfreport.data import script
from pdfreport.data.connection import connect
from pdfreport.errors import ConfigError, QueryError, RowError
from pdfreport.metadata import loader
from pdfreport.seed import build, spec as seed_spec, writer

ROOT = Path(__file__).resolve().parents[2]
DDL = ROOT / "sql" / "ddl.sql"
DATA = ROOT / "data" / "metadata"
SEED_DIR = ROOT / "data" / "seed"
SOURCE_SCHEMA = "CRCA_ANTM_DX"


def _settings(env: Path):
    s = load_snowflake(env)
    if not s.database:
        raise ConfigError("Set SNOWFLAKE_DATABASE in .env")
    return s


def init(env: Path, dry_run: bool) -> int:
    try:
        s = _settings(env)
        if dry_run:
            for stmt in script.statements(DDL, s.database):
                print(stmt.split("(")[0].strip())
            return 0
        conn = connect(s)
        try:
            done = script.run(conn.cursor(), DDL, s.database)
        finally:
            conn.close()
    except (ConfigError, QueryError) as exc:
        print("FIX    " + str(exc))
        return 1
    print(f"ok     {len(done)} objects created or already present in {s.database}")
    return 0


def load_metadata(env: Path, dry_run: bool) -> int:
    try:
        s = _settings(env)
        conn = None if dry_run else connect(s)
        try:
            lines = loader.load(conn, s.database, DATA, s.edl_clnt_id, s.edl_tnnt_id, dry_run)
        finally:
            if conn:
                conn.close()
    except (ConfigError, RowError) as exc:
        print("FIX    " + str(exc))
        return 1
    for line in lines:
        print("ok     " + line)
    return 0


def seed(env: Path, spec_paths: list[Path], dry_run: bool) -> int:
    try:
        s = _settings(env)
        data = build.build_all([seed_spec.load(p) for p in (spec_paths or sorted(SEED_DIR.glob("*.toml")))])
        if dry_run:
            for table, rows in data.items():
                print(f"would write {len(rows):>6} rows to {table}")
            return 0
        conn = connect(s)
        try:
            lines = writer.load(conn, s.database, SOURCE_SCHEMA, data, s.edl_clnt_id, s.edl_tnnt_id)
        finally:
            conn.close()
    except (ConfigError, RowError) as exc:
        print("FIX    " + str(exc))
        return 1
    for line in lines:
        print("ok     " + line)
    return 0
