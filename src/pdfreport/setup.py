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
IMAGES = ROOT / "data" / "images"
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


def load_templates(env: Path, dry_run: bool = False) -> int:
    """Write the report templates in data/metadata/templates.toml into the layout table (rows RPT_<NAME>)."""
    import tomllib
    from datetime import datetime
    from pdfreport import templates
    from pdfreport.metadata import loader
    from pdfreport.templates import Part, ReportDef
    from pdfreport.writer.build import Footer
    try:
        s = _settings(env)
        raw = tomllib.loads((DATA / "templates.toml").read_text(encoding="utf-8"))["template"]
        defs = []
        for t in raw:
            f = t.get("footer")
            footer = Footer(f["text"], float(f["x"]), float(f["y"]), f["font_name"], float(f["font_size"]), f["color"],
                            frozenset(f.get("skip_pages", []))) if f else None
            defs.append(ReportDef(t["name"], t["title"], t["file_name"], t["provider_sql"],
                                  tuple(Part(p["sub_area"], p["per"]) for p in t["parts"]), footer,
                                  t.get("description", ""), t.get("category", ""),
                                  templates.parse_params(t.get("params"), f"template {t['name']}")))
        if dry_run:
            for d in defs:
                print(f"would write template {d.sub_area}: {len(d.parts)} parts")
            return 0
        rows = [r for d in defs for r in templates.to_rows(d)]
        for d in defs:                                      # prove every row parses before anything is written
            templates.parse([r for r in rows if r["PDF_SUB_AREA_NM"] == d.sub_area])
        conn = connect(s)
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT COLUMN_NAME FROM {s.database}.INFORMATION_SCHEMA.COLUMNS "
                        "WHERE TABLE_SCHEMA = 'CRCA_ANTM_STG' AND TABLE_NAME = 'CRCA_DX_AUDT_PDF_MTDT_STG'")
            live = {r[0] for r in cur.fetchall()}
            now = datetime.utcnow()
            edl = {"EDL_LOAD_DTM": now, "EDL_INCRMNTL_LOAD_DTM": now, "EDL_RUN_ID": loader.RUN_ID, "EDL_SOR_CD": "NA",
                   "EDL_CLNT_ID": s.edl_clnt_id, "EDL_TNNT_ID": s.edl_tnnt_id}
            table = f"{s.database}.CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG"
            conn.autocommit(False)
            try:
                for d in defs:      # replace only the sample rows of a template; an edited (published) version is left alone
                    cur.execute(f"DELETE FROM {table} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = 'NA'", (d.sub_area,))
                    cur.execute(f"SELECT COUNT(*) FROM {table} WHERE PDF_SUB_AREA_NM = %s AND EDL_SOR_CD = 'PST_ACTV'", (d.sub_area,))
                    if cur.fetchone()[0]:
                        continue
                    for r in (r for r in rows if r["PDF_SUB_AREA_NM"] == d.sub_area):
                        data = {**r, **edl}
                        unknown = [c for c in data if c not in live]
                        if unknown:
                            raise RowError(f"columns not in the layout table: {unknown}")
                        cols = list(data)
                        cur.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                                    tuple(data[c] for c in cols))
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.autocommit(True)
        finally:
            conn.close()
    except (ConfigError, RowError, QueryError, KeyError) as exc:
        print("FIX    " + str(exc))
        return 1
    print(f"ok     {len(defs)} templates written: " + ", ".join(d.name for d in defs))
    return 0


def upload_assets(env: Path) -> int:
    """Put the report images and the fonts on the Snowflake stage (the only place the application reads them from)."""
    import tempfile
    from pdfreport import assets as fonts_mod, assetstore
    try:
        s = _settings(env)
        conn = connect(s)
        try:
            for p in sorted(IMAGES.glob("*")):
                if p.suffix.lower() in assetstore.IMAGE_TYPES:
                    assetstore.upload(conn, s.database, "Images", p)
            tmp = Path(tempfile.mkdtemp(prefix="pdfreport-fonts-"))
            for name in fonts_mod.fetch_fonts(tmp):
                assetstore.upload(conn, s.database, "Fonts", tmp / name)
            files = assetstore.listing(conn, s.database)
        finally:
            conn.close()
    except (ConfigError, QueryError) as exc:
        print("FIX    " + str(exc))
        return 1
    print(f"ok     {len([f for f in files if f['kind'] == 'Images'])} images and "
          f"{len([f for f in files if f['kind'] == 'Fonts'])} fonts are on the stage")
    return 0


def install(env: Path) -> int:
    """First-time setup of a Snowflake database: tables, metadata, templates, images and fonts, sample data."""
    for name, step in (("init", lambda: init(env, False)), ("load-metadata", lambda: load_metadata(env, False)),
                       ("templates", lambda: load_templates(env)), ("assets", lambda: upload_assets(env)),
                       ("seed", lambda: seed(env, [], False))):
        print(f"-- {name}")
        if step():
            print(f"FIX    stopped at {name}")
            return 1
    return 0
