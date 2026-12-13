"""Preview an unpublished draft through the real renderer. The draft is held in memory; nothing is written."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pymupdf

from pdfreport import report as report_mod
from pdfreport.designer.draft import CHART, LAYOUT, Draft
from pdfreport.errors import ConfigError
from pdfreport.layout.tracking import Recorder, row_key
from pdfreport.metadata.repository import MemoryRepository, SnowflakeRepository

PREVIEW_DPI = 110


class DraftRepository:
    """Serves the draft for its own sub-area and the published rows for every other one."""

    def __init__(self, base, draft: Draft):
        live = lambda rows: [{**r, "EDL_SOR_CD": "PST_ACTV"} for r in rows]      # noqa: E731
        self._base, self._sub = base, draft.sub_area
        self._draft = MemoryRepository(live(draft.rows(LAYOUT)), live(draft.rows(CHART)))

    def layout(self, sub_area: str):
        return (self._draft if sub_area == self._sub else self._base).layout(sub_area)

    def chart(self, sub_area, page_sub_area, page, frame, order):
        return (self._draft if sub_area == self._sub else self._base).chart(sub_area, page_sub_area, page, frame, order)


def reports_using(sub_area: str, directory: Path = report_mod.REPORTS_DIR) -> list[str]:
    names = []
    for path in sorted(directory.glob("*.json")):
        if any(p["sub_area"] == sub_area for p in json.loads(path.read_text(encoding="utf-8"))["parts"]):
            names.append(path.stem)
    return names


def preview_report(report: report_mod.ReportDef, sub_area: str) -> report_mod.ReportDef:
    """Only the parts that use the sub-area, without the report footer: faster, and what the user is editing."""
    parts = tuple(p for p in report.parts if p.sub_area == sub_area)
    if not parts:
        raise ConfigError(f"report '{report.name}' does not use {sub_area}")
    return replace(report, parts=parts, footer=None)


def render_draft(conn, settings, draft: Draft, report_name: str, tin: str, out_dir: Path, assets: Path,
                 dpi: int = PREVIEW_DPI) -> tuple[list[dict], list[dict]]:
    """Render the draft's report part. Returns (pages, rects): one PNG per page, and where each draft row was drawn
    (page number, and x, y, w, h in points from the top-left corner of that page)."""
    rep = preview_report(report_mod.load_report(report_name), draft.sub_area)
    repo = DraftRepository(SnowflakeRepository(conn, settings.database), draft)
    out_dir.mkdir(parents=True, exist_ok=True)
    recorder = Recorder()
    pdf = report_mod.render(conn, settings, rep, tin, out_dir, assets, repo=repo, recorder=recorder)
    pages, files = [], []
    with pymupdf.open(pdf) as doc:
        for n, page in enumerate(doc, start=1):
            png = out_dir / f"preview_{n:02d}.png"
            page.get_pixmap(dpi=dpi).save(png)
            files.append(png)
            pages.append({"file": png.name, "width": page.rect.width, "height": page.rect.height})
    for stale in out_dir.glob("preview_*.png"):
        if stale not in files:
            stale.unlink()
    ids = {row_key(e.data["PAGE_SUB_AREA_NM"], e.data["PAGE_NMBR"], e.data["FRM_NUM"], e.data["ROW_ORDR"]): e.id
           for e in draft.entries if e.table == LAYOUT}
    rects = [{"row": ids[r["key"]], "page": r["page"], "x": round(r["x"], 2), "y": round(r["y"], 2),
              "w": round(r["w"], 2), "h": round(r["h"], 2)} for r in recorder.rects if r["key"] in ids]
    return pages, rects
