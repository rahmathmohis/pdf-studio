"""Dev tool: draw the charts of one contract's summary page and compare each with the picture embedded in the reference PDF.

    python tools/chart_vs_reference.py --tin 352528741 --contract 0 --ref-page 4 [--save out/charts]
"""
import argparse
import io
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

from pdfreport import report
from pdfreport.charts.registry import CHARTS
from pdfreport.components.context import Context
from pdfreport.components.images import chart_spec, jpeg
from pdfreport.config import load_snowflake
from pdfreport.data.access import Runner
from pdfreport.data.connection import connect
from pdfreport.metadata.repository import SnowflakeRepository
from pdfreport.metadata.rows import parse_layout_row

REFERENCE = Path("G:/PDF Studio/CVBCEXG_VanderbiltUniversi_28741_InterimPerformanceReport_TNFEB26 (1).pdf")


import os
if os.environ.get("NOLIGA"):
    from matplotlib import text as _t
    _init = _t.Text.__init__
    def _patched(self, *a, **k):
        _init(self, *a, **k)
        self.set_fontfeatures(("-liga",))
    _t.Text.__init__ = _patched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tin", required=True)
    ap.add_argument("--contract", type=int, default=0)
    ap.add_argument("--ref-page", type=int, required=True)
    ap.add_argument("--save", type=Path)
    a = ap.parse_args()
    s = load_snowflake(".env")
    conn = connect(s, paramstyle="qmark")
    base = {"temp_prov_tin": a.tin, "epsd_infrmtnl_ind": "N", "temp_prov_nm": "", "temp_cntrct_id": "",
            "temp_cntrct_nm": "", "msrmnt_prd_strt_dt": "", "cntrct_seq_nbr": ""}
    definition = report.load_report("interim")
    runner = Runner(conn, s.database, base)
    values = report._contracts(runner, definition, a.tin)[a.contract]
    repo = SnowflakeRepository(conn, s.database)
    ctx = Context(runner.with_values(**values), repo, Path("assets/Images"))
    ref = pymupdf.open(REFERENCE)
    pictures = []
    for img in ref[a.ref_page - 1].get_images(full=True):
        pix = pymupdf.Pixmap(ref, img[0])
        if pix.width > 300:
            pictures.append(np.array(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")))
    for raw in repo.layout("EOC_PDF_INTERIM_CNTRCT_LVL_PAGE"):
        row = parse_layout_row(raw)
        if row.kind != "image" or row.page_sub_area != "INTRM_EPSD_SMMRY_PAGE":
            continue
        spec = chart_spec(row, ctx, (row.page, row.frame, row.order), row.sql, row.sql2, row.image_width_pt, row.image_height_pt)
        png = CHARTS[row.image_type](spec)
        if png is None:
            continue
        mine = np.array(Image.open(io.BytesIO(jpeg(png))).convert("RGB"))
        if a.save:
            a.save.mkdir(parents=True, exist_ok=True)
            Image.fromarray(mine).save(a.save / f"{row.image_type}_{row.frame}_{row.order}.png")
        match = next((p for p in pictures if abs(p.shape[0] - mine.shape[0]) <= 1 and abs(p.shape[1] - mine.shape[1]) <= 1), None)
        if match is None:
            print(f"{row.image_type} frame {row.frame} row {row.order}: mine {mine.shape[1]}x{mine.shape[0]}, no reference picture of that size")
            continue
        h, w = min(match.shape[0], mine.shape[0]), min(match.shape[1], mine.shape[1])
        d = (np.abs(match[:h, :w].astype(int) - mine[:h, :w].astype(int)).max(axis=2) > 16).sum()
        h, w = min(match.shape[0], mine.shape[0]), min(match.shape[1], mine.shape[1])
        if a.save:
            mask = np.abs(match[:h, :w].astype(int) - mine[:h, :w].astype(int)).max(axis=2) > 16
            shown = (match[:h, :w] * 0.4 + 153).astype(np.uint8)
            shown[mask] = (255, 0, 0)
            Image.fromarray(shown).save(a.save / f"diff_{row.image_type}_{row.frame}_{row.order}.png")
            Image.fromarray(match).save(a.save / f"ref_{row.image_type}_{row.frame}_{row.order}.png")
        print(f"{row.image_type} frame {row.frame} row {row.order}: mine {mine.shape[1]}x{mine.shape[0]} ref {match.shape[1]}x{match.shape[0]}  differing {d} px ({d / (h * w) * 100:.1f}%)")


main()
