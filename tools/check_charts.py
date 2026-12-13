"""Compare the new chart layer with the legacy PDFGraphFramework, pixel by pixel.

Phase 1 (own process, so matplotlib font state is not shared): the untouched legacy renderer runs the
interim contract-level report for one provider; every create_*_chart call is recorded together with the
PNG that legacy produced. Phase 2: each recorded call is rendered again with pdfreport.charts and the two
PNGs are compared. Usage: python tools/check_charts.py [--tin 352528741] [--reuse]
"""
import argparse
import importlib.util
import inspect
import io
import json
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
ASSET_FONTS = ROOT.parent / "_scratch" / "baseline_assets" / "Fonts"
FAMILY = "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE"
PERIOD, RUN_END = "2025-01-01", "2025-09-30"
KINDS = {"create_bar_chart": "bar_graph", "create_area_chart": "area_graph",
         "create_cost_range_chart": "rect_graph", "create_horizontal_bar_chart": "hrzntl_graph"}
PLAIN = ("db_name", "temp_prov_tin", "temp_prov_nm", "temp_cntrct_id", "temp_cntrct_nm", "msrmnt_prd_strt_dt")


# ---------------------------------------------------------------- phase 1: legacy

def _install_recorder(graph, out: Path, records: list) -> None:
    """Wrap the four legacy create_* functions so each call and its PNG are written to `out`."""
    for name, kind in KINDS.items():
        original = getattr(graph, name)
        if getattr(original, "_recorded", False):
            continue

        def wrapper(*args, _orig=original, _kind=kind, **kwargs):
            bound = inspect.signature(_orig).bind(*args, **kwargs)
            bound.apply_defaults()
            a = bound.arguments
            image = _orig(*args, **kwargs)
            number = len(records)
            rec = {"n": number, "kind": _kind, "pdf_sub_area": a["pdf_sub_area_nm"], "page_sub_area": a["page_sub_area_nm"],
                   "tin": a["temp_prov_tin"], "prov_nm": a["temp_prov_nm"], "cntrct_id": a["temp_cntrct_id"],
                   "cntrct_nm": a["temp_cntrct_nm"], "period": str(a["msrmnt_prd_strt_dt"]), "db": a["sfDbNm"],
                   "stg": a["sfSchmNm_stg"], "params": {k: v for k, v in a["image_params"].items()},
                   "clm1": a.get("clm_data_1"), "clm2": a.get("clm_data_2"), "legacy_png": image is not None}
            if image is not None:
                image.save(out / f"{number:03d}_legacy.png", format="PNG")
            records.append(rec)
            (out / f"{number:03d}.json").write_text(json.dumps(rec, default=str), encoding="utf-8")
            return image

        wrapper._recorded = True
        setattr(graph, name, wrapper)


def legacy_phase(tin: str, out: Path) -> int:
    """Run the legacy interim contract-level report for every contract of `tin`, recording the chart calls."""
    import baseline_legacy as bl
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    settings = load_snowflake(ROOT / ".env")
    conn = connect(settings)
    cur = conn.cursor()
    cur.execute(f"SELECT DISTINCT CNTRCT_ID FROM {settings.database}.CRCA_ANTM_DX.VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY "
                f"WHERE PRNCPL_ACCTBL_PROV_TIN = %s AND EPSD_INFRMTNL_IND = 'N' ORDER BY 1", (tin,))
    contracts = [r[0] for r in cur.fetchall()]
    if not contracts:
        print("no contracts found for", tin)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    records: list = []
    original_load = bl.load_legacy

    def load_and_record(step, c, storage):
        module = original_load(step, c, storage)
        _install_recorder(module.PDFGraphFramework, out, records)
        return module

    bl.load_legacy = load_and_record
    storage = bl.Storage()
    for contract in contracts:
        print("legacy:", FAMILY, contract, flush=True)
        bl.render_part(conn, storage, settings.database, tin, FAMILY, contract, PERIOD, RUN_END, True)
    print("recorded", len(records), "chart calls")
    return 0


# ---------------------------------------------------------------- phase 2: new code

def _spec_class():
    from pdfreport.charts.spec import ChartSpec

    @dataclass(frozen=True)
    class CellSpec(ChartSpec):
        """ChartSpec plus the IMG_CLMNS_PARAMS label settings (proposed ChartSpec field `cell_params`)."""
        cell_params: Mapping = field(default_factory=dict)

    return CellSpec


def _meta_row(conn, rec: dict) -> dict:
    """The GRPH metadata row of a recorded call: UPPERCASE keys, empty text cells as ''."""
    from snowflake.connector.constants import FIELD_ID_TO_NAME
    p = rec["params"]
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {rec['db']}.{rec['stg']}.CRCA_DX_AUDT_PDF_GRPH_MTDT_STG "
                f"WHERE pdf_sub_area_nm = %s AND page_sub_area_nm = %s AND page_nmbr = %s AND frm_num = %s AND row_ordr = %s "
                f"AND EDL_SOR_CD IN ('PST_ACTV','NA') ORDER BY page_nmbr, frm_num, row_ordr",
                (rec["pdf_sub_area"], rec["page_sub_area"], p["page_nmbr"], p["frame_no"], p["row_ordr"]))
    row = cur.fetchone()
    if row is None:
        raise SystemExit(f"no GRPH metadata row for call {rec['n']}")
    meta = {}
    for col, value in zip(cur.description, row):
        is_text = FIELD_ID_TO_NAME.get(col.type_code) == "TEXT"
        meta[col.name.upper()] = "" if value is None and is_text else value
    return meta


def _build_spec(conn, rec: dict):
    p = rec["params"]
    where = f"{rec['pdf_sub_area']}/{rec['page_sub_area']}/p{p['page_nmbr']}/f{p['frame_no']}/r{p['row_ordr']}"

    def query(sql, extras=None):
        values = {"db_name": rec["db"], "temp_prov_tin": rec["tin"], "temp_prov_nm": rec["prov_nm"],
                  "temp_cntrct_id": rec["cntrct_id"], "temp_cntrct_nm": rec["cntrct_nm"],
                  "msrmnt_prd_strt_dt": rec["period"], **(extras or {})}
        cur = conn.cursor()
        cur.execute(sql.format(**values))
        return cur.fetchall()

    cell = rec["kind"] == "hrzntl_graph"
    return _spec_class()(
        meta=_meta_row(conn, rec), where=where, sub_area=rec["pdf_sub_area"], page_sub_area=rec["page_sub_area"],
        primary_sql=p.get("query") or "", secondary_sql=p.get("secondary_query") or "", query=query,
        width_pt=0.0, height_pt=0.0, cell_text=(rec["clm1"] or "", rec["clm2"] or "") if cell else None,
        cell_params={k: p[k] for k in ("lbl_min_pct", "lbl_out_gap", "lbl_in_gap") if k in p})


def _pixels(png: bytes | Path):
    import numpy as np
    from PIL import Image
    src = io.BytesIO(png) if isinstance(png, bytes) else png
    return np.asarray(Image.open(src).convert("RGBA"))


def new_phase(out: Path) -> int:
    """Render every recorded call with the new code and print the pixel comparison."""
    import numpy as np
    from pdfreport.charts.fonts import register_fonts
    from pdfreport.charts.registry import CHARTS
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    register_fonts(ASSET_FONTS)
    conn = connect(load_snowflake(ROOT / ".env"))
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("[0-9][0-9][0-9].json"))]
    print(f"{'chart':<62} {'legacy px':>11} {'new px':>11} {'differing':>10}")
    bad = 0
    for rec in records:
        p = rec["params"]
        key = f"{rec['kind']} p{int(float(p['page_nmbr']))}/f{int(float(p['frame_no']))}/r{int(float(p['row_ordr']))} {rec['cntrct_id']}"
        if rec["kind"] == "hrzntl_graph":
            key += f" [{str(rec['clm1'])[:22]}]"
        new = CHARTS[rec["kind"]](_build_spec(conn, rec))
        if not rec["legacy_png"]:
            verdict = "both None" if new is None else "NEW DREW, legacy None"
            bad += new is not None
            print(f"{key:<62} {'none':>11} {'none' if new is None else 'image':>11} {verdict:>10}")
            continue
        if new is None:
            bad += 1
            print(f"{key:<62} {'image':>11} {'none':>11} {'NEW NONE':>10}")
            continue
        old_px, new_px = _pixels(out / f"{rec['n']:03d}_legacy.png"), _pixels(new)
        size_old, size_new = f"{old_px.shape[1]}x{old_px.shape[0]}", f"{new_px.shape[1]}x{new_px.shape[0]}"
        if old_px.shape != new_px.shape:
            diff = "SIZE"
        else:
            diff = int((old_px != new_px).any(axis=2).sum())
        bad += diff != 0
        print(f"{key:<62} {size_old:>11} {size_new:>11} {diff!s:>10}")
        if diff not in (0,):
            (out / f"{rec['n']:03d}_new.png").write_bytes(new)
    print(f"{len(records)} charts, {bad} with differences")
    return 1 if bad else 0


# ---------------------------------------------------------------- variants: branches the report data never reaches

LEGACY = ROOT.parent / "legacy_project" / "jobs" / "glue_pdf_runner" / "legacy"
GRPH_FILE = ROOT / "data" / "metadata" / "CRCA_DX_AUDT_PDF_GRPH_MTDT_Load.txt"
INTERIM, INFO = "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE", "EOC_PDF_INFRMTNL_CNTRCT_LVL_PAGE"
BAR_A = (INTERIM, "INTRM_EPSD_SMMRY_PAGE", "2", "5", "14")
BAR_B = (INTERIM, "INTRM_EPSD_SMMRY_PAGE", "2", "5", "16")
BAR_SPLIT = (INFO, "INFO_EPSD_SMMRY_PAGE", "1", "4", "10")      # '$#,##0' axis and the split x caption
RECT_4 = (INFO, "INFO_EPSD_SMMRY_PAGE", "1", "3", "3")          # four boxes
RECT_3 = (INTERIM, "INTRM_EPSD_SMMRY_PAGE", "2", "3", "3")
HEIGHTS = [(i, v) for i, v in enumerate([12, 30, 45, 48, 50, 61, 70, 20])]
# name, chart kind, metadata row, metadata overrides, primary rows, answers to the other queries
VARIANTS = [
    ("bar y max <= 1", "bar", BAR_A, {"CHRT_CNTRLS": "{'y_axis_font': 'calibri'}"}, [(i, v) for i, v in enumerate([0, 1, 0.4, 0.2])], {}),
    ("bar y max < 5", "bar", BAR_A, {"CHRT_CNTRLS": "{'prfx': '#'}"}, [(i, v) for i, v in enumerate([1, 2, 3, 4, 2, 1, 3, 4])], {}),
    ("bar y max >= 5", "bar", BAR_A, {"CHRT_CNTRLS": "{'sufx': 'k', 'conversion': 10}"}, HEIGHTS, {}),
    ("bar viridis", "bar", BAR_A, {"COLOR_IND": "0"}, HEIGHTS, {}),
    ("bar colour by threshold", "bar", BAR_B, {"COLOR_IND": "2"}, HEIGHTS, {"CT": [(30, 50)]}),
    ("bar symbol+recolour+value", "bar", BAR_B, {"THRSHLD_SYMBL_IND": "1", "THRSHLD_VAL_IND": "1", "BAR_CLR_IND": "1"}, HEIGHTS, {"POS": [(3,)]}),
    ("bar x range labels", "bar", BAR_B, {"SHOW_XLABLE": "1", "XLABLE_VISIBLE": "1"}, HEIGHTS[:7], {"XQ": [(70, 770)]}),
    ("bar bold x label", "bar", BAR_A, {"XLABEL_L": "<b>Cost</b> a\u2666", "XLABEL_R": "", "SPLIT_IND": "0"}, HEIGHTS, {}),
    ("bar y label top+bottom", "bar", BAR_A, {"YLABEL_T": "top text"}, HEIGHTS, {}),
    ("bar split caption, $ axis", "bar", BAR_SPLIT, {}, HEIGHTS, {"POS": [(2,)]}),
    ("rect 4 boxes", "rect", RECT_4, {}, [(1500, 2500, 3500)], {"S": [(1800, 3600)]}),
    ("rect 3 boxes, default colours", "rect", RECT_3, {"COLORS": ""}, [(900, 1700)], {"S": [(400, 5000)]}),
    ("rect 3 boxes, value at edge", "rect", RECT_3, {}, [(900, 1700)], {"S": [(900, 1700)]}),
]
SECONDARY_KEYS = (("color_thresholds", "CT"), ("spcfd_bar_pos", "POS"), ("x_axis_query", "XQ"))


class FakeCursor:
    """Answers the legacy metadata SELECT with one row and every other statement from `answers`."""
    def __init__(self, meta: dict, answers: dict):
        self.row, self.answers, self.last = tuple(meta.values()), answers, ""
        self.description = [(name.lower(),) for name in meta]

    def execute(self, sql, *a, **k):
        self.last = sql

    def fetchall(self):
        return [self.row] if "GRPH_MTDT" in self.last else self.answers[self.last]


def variants_phase() -> int:
    """Chart branches that the sample report does not use: legacy and new on the same synthetic input."""
    import csv
    import types
    import pandas as pd
    from pdfreport.charts import bar, rect
    from pdfreport.charts.fonts import register_fonts
    sys.modules.setdefault("boto3", types.ModuleType("boto3"))
    sys.path.insert(0, str(LEGACY))
    import PDFGraphFramework as legacy
    pd.options.future.infer_string = False
    register_fonts(ASSET_FONTS)
    with open(GRPH_FILE, encoding="utf-8", newline="") as fh:
        table = list(csv.reader(fh, delimiter="|"))
    head, rows = table[0], table[1:]
    key_columns = ("PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR")
    bad = 0
    print(f"{'variant':<32} {'legacy px':>11} {'new px':>11} {'differing':>10}")
    for number, (name, kind, base, override, data, answers) in enumerate(VARIANTS):
        row = next(r for r in rows if tuple(r[head.index(c)] for c in key_columns) == base)
        meta = {**dict(zip(head, row)), **override}
        served = {"Q": data, **answers}
        if kind == "bar":
            wanted = {key: sql for key, sql in SECONDARY_KEYS if sql in answers}
            secondary, create, draw = (repr(wanted) if wanted else None), legacy.create_bar_chart, bar.render
        else:
            secondary, create, draw = ("S" if "S" in answers else None), legacy.create_cost_range_chart, rect.render
        params = {"query": "Q", "secondary_query": secondary, "page_nmbr": 1, "frame_no": 1, "row_ordr": 9000 + number}
        old = create(FakeCursor(meta, served), "P", "D", "t", "n", "c", "n", params, "2025-01-01", "db", "s", "stg", "dev")
        spec = _spec_class()(meta=meta, where=f"variant {name}", sub_area="D", page_sub_area="P", primary_sql="Q",
                             secondary_sql=secondary or "", query=lambda sql, extras=None: served[sql],
                             width_pt=0.0, height_pt=0.0)
        buf = io.BytesIO()
        old.save(buf, format="PNG")
        a, b = _pixels(buf.getvalue()), _pixels(draw(spec))
        diff = "SIZE" if a.shape != b.shape else int((a != b).any(axis=2).sum())
        bad += diff != 0
        print(f"{name:<32} {a.shape[1]:>5}x{a.shape[0]:<5} {b.shape[1]:>5}x{b.shape[0]:<5} {diff!s:>10}")
    print(f"{len(VARIANTS)} variants, {bad} with differences")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tin", default="352528741")
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "check_charts")
    ap.add_argument("--phase", choices=("all", "legacy", "new", "variants"), default="all")
    ap.add_argument("--reuse", action="store_true", help="skip the legacy run when its recording exists")
    a = ap.parse_args()
    if a.phase == "variants":
        return variants_phase()
    if a.phase == "legacy":
        return legacy_phase(a.tin, a.out)
    if a.phase == "all" and not (a.reuse and any(a.out.glob("*.json"))):
        for old in a.out.glob("*") if a.out.is_dir() else []:
            old.unlink()
        code = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--phase", "legacy",
                               "--tin", a.tin, "--out", str(a.out)]).returncode
        if code:
            print("legacy phase failed")
            return code
    return new_phase(a.out)


if __name__ == "__main__":
    sys.exit(main())
