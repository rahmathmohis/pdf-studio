"""ScanReport -> JSON manifest writer + a flat CSV export.

The manifest (design §4.7) is the primary artifact: out/validate/<scan_id>/manifest.json
holds scan identity, audit row, per-area checks and the summary; the CSV export writes
one row per check (legacy-ish flat view).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from pdfreport.validate.model import ScanReport


def write_manifest(report: ScanReport, out_dir: Path) -> Path:
    """Write manifest.json and return its path (created with parents)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "manifest.json"
    with path.open("w", encoding="utf-8") as fh:
        json.dump(report.to_dict(), fh, indent=2, ensure_ascii=False)
    return path


def write_csv(report: ScanReport, out_dir: Path) -> Path:
    """One flat row per check: area, contract, kind, status, counts, first error."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "checks.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["area", "contract", "kind", "status", "matched", "pdf_pages",
                         "expected", "extracted", "mismatched_cells", "first_diff", "error"])
        for area in report.areas:
            for check in area.checks:
                cells = len(check.mismatched_cells)
                first = json.dumps(check.first_diff) if check.first_diff else ""
                writer.writerow([check.area, check.pc_key, check.kind, check.status,
                                 "1" if check.matched else "0", " ".join(map(str, area.pages)),
                                 json.dumps(check.expected), json.dumps(check.extracted),
                                 cells, first, check.error or ""])
    return path
