"""Validate one report for one provider: render it, derive what to check from its metadata, scan, return the report.

The inputs are exactly what the renderer takes, a `ReportDef` and a metadata `Repository`, so one function serves the
command line (published template), the Designer dashboard (published template) and Studio (the draft being edited,
through the Designer's `DraftRepository`).
"""
from __future__ import annotations

from pathlib import Path

from pdfreport import report as report_mod
from pdfreport.data.access import Runner
from pdfreport.validate.derive import derive_profile
from pdfreport.validate.model import ScanReport
from pdfreport.validate.run import scan
from pdfreport.validate.source import RepoSource


def validate_report(conn, settings, report, repo, tin: str, out_dir: Path, assets: Path, *, engine,
                    params: dict | None = None, workers: int = 2) -> tuple[ScanReport, Path]:
    """(scan report, the rendered PDF). Artifacts go under `out_dir`; the manifest under `out_dir/validate/<scan id>`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf = report_mod.render(conn, settings, report, tin, out_dir, assets, repo=repo, engine=engine, params=params)
    profile = derive_profile(report, repo)
    source = RepoSource(Runner(engine, settings.database, {}), repo, report, params)
    result = scan(profile, [pdf], tin, out_dir / "validate", source=source, workers=workers, echo=False)
    from pdfreport.validate.report import write_manifest
    write_manifest(result, out_dir / "validate" / result.scan["id"])
    return result, pdf
