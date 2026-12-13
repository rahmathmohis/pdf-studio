"""Draft built from the sample metadata files, with no database. Used by tests and the assistant evaluation."""
from __future__ import annotations

from pathlib import Path

from pdfreport.designer.draft import Draft
from pdfreport.metadata import loader

DATA = Path(__file__).resolve().parents[3] / "data" / "metadata"
FILES = {"layout": "CRCA_DX_AUDT_PDF_MTDT_Load.txt", "chart": "CRCA_DX_AUDT_PDF_GRPH_MTDT_Load.txt"}


def sample_rows(key: str) -> list[dict]:
    source = next(s for s in loader.SOURCES if s.key == key)
    cols, rows = loader.read(DATA / FILES[key], source)
    return [{**dict(zip(cols, r)), "EDL_SOR_CD": "NA"} for r in rows]


def sample_draft(sub_area: str) -> Draft:
    pick = lambda rows: [r for r in rows if r["PDF_SUB_AREA_NM"] == sub_area]      # noqa: E731
    return Draft.from_rows(sub_area, pick(sample_rows("layout")), pick(sample_rows("chart")))
