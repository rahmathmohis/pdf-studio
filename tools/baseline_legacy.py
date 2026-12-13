"""Phase 1 baseline: run the untouched legacy renderer locally against the seeded database.

AWS (S3, Glue, Spark), email and the legacy Snowflake helper are replaced by local stubs; nothing is
written outside --out. The legacy code is only read (imported from legacy_project/), never changed.
Usage: python tools/baseline_legacy.py --tin 352528741 --out out/baseline
"""
import argparse
import importlib.util
import io
import json
import logging
import re
import shutil
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
LEGACY = ROOT.parent / "legacy_project" / "jobs" / "glue_pdf_runner" / "legacy"
ASSETS = ROOT.parent / "_scratch" / "baseline_assets"      # Fonts/, Images/ (never committed)
MERGE_JSON = ROOT / "assets" / "config" / "CRCA_DX_EOC_INTRM_MERGE_PDF_SHEETS.json"
FAMILIES = ("PDF_LOGO_PAGE", "PDF_OVERALL_PAGE_INTERIM_REPORT", "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE")
PREFIX = "files/crcadx/properties/EOC/"


class Cursor:
    """Wraps the real Snowflake cursor; the legacy warehouse switch is ignored."""
    def __init__(self, real):
        self.real = real

    def execute(self, query, *a, **k):
        if re.match(r"\s*USE WAREHOUSE", query, re.I):
            return self
        self.real.execute(query, *a, **k)
        return self

    def __getattr__(self, name):
        return getattr(self.real, name)


class Storage:
    """Stands in for S3: assets come from ASSETS, uploads are kept in memory."""
    def __init__(self):
        self.parts, self.missing = {}, set()

    def _path(self, key):
        rel = key.removeprefix(PREFIX)
        p = ASSETS / rel
        if not p.is_file():
            self.missing.add(rel)
            raise FileNotFoundError(rel)
        return p

    def download_file(self, bucket, key, dest, *a, **k):
        shutil.copyfile(self._path(key), dest)

    def get_object(self, Bucket, Key, **k):
        return {"Body": io.BytesIO(self._path(Key).read_bytes())}

    def upload_file(self, path, bucket, key, **k):
        self.parts[bucket, key] = Path(path).read_bytes()

    def copy_object(self, CopySource, Bucket, Key, **k):
        self.parts[Bucket, Key] = self.parts[CopySource["Bucket"], CopySource["Key"]]

    def __getattr__(self, name):                       # any other S3 call is a no-op
        return lambda *a, **k: {}


def _module(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name] = m


def load_legacy(step, conn, storage):
    spark = types.SimpleNamespace(defaultParallelism=1)

    class Job:
        def __init__(self, _c): pass
        def init(self, *a): pass
        def commit(self): pass

    _module("pyspark", SparkContext=types.SimpleNamespace(getOrCreate=lambda: spark))
    _module("pyspark.sql", SparkSession=None)
    _module("pyspark.context", SparkContext=None)
    _module("awsglue")
    _module("awsglue.context", GlueContext=lambda sc: types.SimpleNamespace(spark_context=sc))
    _module("awsglue.job", Job=Job)
    _module("awsglue.utils", getResolvedOptions=lambda argv, keys: {
        k: json.dumps(step) if k == "etl_stp_parms" else "{}" for k in keys if k in ("etl_stp_parms", "etl_sfn_parms")})
    factory = lambda *a, **k: storage
    _module("boto3", client=factory, session=types.SimpleNamespace(Session=lambda: types.SimpleNamespace(client=factory)))
    _module("botocore.exceptions", ClientError=type("ClientError", (Exception,), {}))
    _module("snowflake")
    _module("snowflake.connector", DatabaseError=RuntimeError)
    _module("ReduceReuseRecycle", load_log_config=lambda **k: logging.getLogger("eoc_pdf"),
            download_site_packages=lambda env: None)
    _module("ReduceReuseRecycle.snowflakefunc",
            get_snowflake_conn=lambda *a, **k: types.SimpleNamespace(cursor=lambda: Cursor(conn.cursor()), close=lambda: None))
    import pandas as pd
    pd.options.future.infer_string = False        # legacy expects NULL to stay None (pandas 3 makes it NaN)
    sys.path.insert(0, str(LEGACY))
    spec = importlib.util.spec_from_file_location("PDFGenericFramework", LEGACY / "PDFGenericFramework.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.send_failure_email = lambda *a, **k: None
    return mod


def render_part(conn, storage, db, tin, family, contract, period, end, quiet):
    where = f"AND MSRMNT_PRD_STRT_DT = '{period}' AND RUN_PRD_END_DT = '{end}'"
    if contract:
        where += f" AND CNTRCT_ID = '{contract}'"
    step = {"env": "dev", "app_cd": "crcadx", "sfDbNm": db, "pdf_sub_area_nm": family, "prov_tin_list": [tin],
            "where_condition": where, "max_parallel_threads": 1,
            "processing_level": "contract_level" if contract else "provider_level"}
    storage.parts.clear()
    if quiet:
        logging.disable(logging.CRITICAL)
    glue = load_legacy(step, conn, storage)
    try:
        glue.main()
    finally:
        glue._close_driver_resources()
        logging.disable(logging.NOTSET)
    parts = [v for (bucket, _), v in storage.parts.items() if bucket == glue.dataz_bkt]
    if len(parts) != 1:
        raise RuntimeError(f"{family} {contract}: expected one PDF part, got {len(parts)}")
    return parts[0]


def number_pages(writer):
    """The merge job's footer, read from the merge JSON (PAGE_SKIP pages stay unnumbered)."""
    from PyPDF2 import PdfReader, PdfWriter
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    cfg = json.loads(MERGE_JSON.read_text(encoding="utf-8"))
    font = cfg["FONT_NM"]
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(ASSETS / "Fonts" / (font + ".ttf"))))
    buf = io.BytesIO()
    writer.write(buf)
    pages = PdfReader(buf).pages
    skip = {int(p) for p in cfg.get("PAGE_SKIP") or []}
    total = len(pages) - len(skip & set(range(len(pages))))
    out, n = PdfWriter(), 0
    for i, page in enumerate(pages):
        if i not in skip:
            n += 1
            pk = io.BytesIO()
            c = canvas.Canvas(pk, pagesize=letter)
            c.setFont(font, int(cfg.get("FONT_SZ", 8)))
            c.setFillColor(HexColor(cfg["FONT_CLR"]))
            c.drawString(int(cfg.get("X_POS", 258)), int(cfg.get("Y_POS", 10)),
                         cfg["PAGE_FOOTER_TEXT"].format(actual_page_number=n, total_pages=total))
            c.save()
            pk.seek(0)
            page.merge_page(PdfReader(pk).pages[0])
        out.add_page(page)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tin", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    from PyPDF2 import PdfReader, PdfWriter
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    s = load_snowflake(ROOT / ".env")
    conn = connect(s)
    cur = conn.cursor()
    cur.execute(f"SELECT DISTINCT CNTRCT_ID, CNTRCT_SQNC_NBR, TO_CHAR(MSRMNT_PRD_STRT_DT), TO_CHAR(RUN_PRD_END_DT) "
                f"FROM {s.database}.CRCA_ANTM_DX.VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY WHERE PRNCPL_ACCTBL_PROV_TIN = %s "
                f"AND EPSD_INFRMTNL_IND = 'N' ORDER BY 2", (a.tin,))
    rows = cur.fetchall()
    contracts = [r[0] for r in rows]
    period, end = rows[0][2], rows[0][3]
    storage = Storage()
    plan = [(FAMILIES[0], None), (FAMILIES[1], None)] + [(FAMILIES[2], c) for c in contracts]
    writer = PdfWriter()
    try:
        for family, contract in plan:
            print("rendering", family, contract or "")
            writer.append(PdfReader(io.BytesIO(render_part(conn, storage, s.database, a.tin, family, contract,
                                                           period, end, not a.verbose))))
    except Exception as exc:
        print("FAILED:", type(exc).__name__, str(exc)[:300])
        print("missing assets:", sorted(storage.missing))
        return 1
    a.out.mkdir(parents=True, exist_ok=True)
    final = number_pages(writer)
    path = a.out / f"{a.tin}.pdf"
    with open(path, "wb") as fh:
        final.write(fh)
    print("wrote", path, len(final.pages), "pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
