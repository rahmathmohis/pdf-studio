"""Render the interim report with and without the Designer's row recorder; every page must be pixel-identical."""
from pathlib import Path

import pymupdf

from pdfreport import report
from pdfreport.config import load_snowflake
from pdfreport.data.connection import connect
from pdfreport.layout.tracking import Recorder

s = load_snowflake(".env")
conn = connect(s, paramstyle="qmark")
rep = report.load_report("interim")
out = Path("out/tracking")
out.mkdir(parents=True, exist_ok=True)
plain = report.render(conn, s, rep, "352528741", out / "plain", Path("assets"))
rec = Recorder()
tracked = report.render(conn, s, rep, "352528741", out / "tracked", Path("assets"), recorder=rec)
a, b = pymupdf.open(plain), pymupdf.open(tracked)
same = [x.get_text() == y.get_text() and x.get_pixmap(dpi=150).samples == y.get_pixmap(dpi=150).samples for x, y in zip(a, b)]
print(f"pages {len(a)} / {len(b)}; identical pages {sum(same)} of {len(same)}")
print(f"rectangles recorded: {len(rec.rects)}; distinct rows: {len({r['key'] + (r['page'],) for r in rec.rects})}")
conn.close()
