"""Command line entry point."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdfreport import doctor, report, setup


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pdfreport", description="Metadata-driven PDF reports from Snowflake.")
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("doctor", help="check the environment and the Snowflake connection (read-only)")
    d.add_argument("--env", default=".env", type=Path, help="settings file (default .env)")
    i = sub.add_parser("init", help="create the database, schemas and tables (idempotent, never replaces anything)")
    i.add_argument("--env", default=".env", type=Path)
    i.add_argument("--dry-run", action="store_true", help="print the statements and do nothing")
    m = sub.add_parser("load-metadata", help="load the two metadata sample files into the two tables")
    m.add_argument("--env", default=".env", type=Path)
    m.add_argument("--dry-run", action="store_true", help="parse and check the files, write nothing")
    sd = sub.add_parser("seed", help="load deterministic synthetic source data (replaces only its own rows)")
    sd.add_argument("--env", default=".env", type=Path)
    sd.add_argument("--spec", type=Path, action="append", default=[], help="seed spec file (repeatable; default every data/seed/*.toml)")
    sd.add_argument("--dry-run", action="store_true", help="build the rows and print counts, write nothing")
    r = sub.add_parser("render", help="render one template for one provider TIN")
    r.add_argument("--env", default=".env", type=Path)
    r.add_argument("--report", default="interim", help="template name stored in Snowflake (default interim)")
    r.add_argument("--tin", required=True, help="9-digit provider TIN")
    r.add_argument("--out", default=None, type=Path, help="output folder (default: the system temp folder)")
    t = sub.add_parser("templates", help="write the report templates in data/metadata/templates.toml into Snowflake")
    t.add_argument("--env", default=".env", type=Path)
    t.add_argument("--dry-run", action="store_true")
    ins = sub.add_parser("install", help="first-time setup: tables, metadata, templates, images and fonts, sample data")
    ins.add_argument("--env", default=".env", type=Path)
    up = sub.add_parser("assets", help="upload the report images and fonts to the Snowflake stage")
    up.add_argument("--env", default=".env", type=Path)
    c = sub.add_parser("compare", help="compare a rendered PDF with the reference PDF")
    c.add_argument("--candidate", type=Path, required=True, help="the PDF to judge")
    c.add_argument("--reference", type=Path, required=True, help="the reference PDF")
    c.add_argument("--out", default=Path("out/compare"), type=Path, help="where the side-by-side and diff images go")
    v = sub.add_parser("validate", help="run a config-driven PDF vs Snowflake validation scan")
    v.add_argument("--template", help="validate any template built from the two metadata tables: structure, expected values and page "
               "layout are derived from its own metadata (no profile file)")
    v.add_argument("--profile", help="a hand-written profile (src/pdfreport/validate/profiles/<name>.toml) for what the metadata "
               "cannot say; use instead of --template")
    v.add_argument("--tin", required=True, help="9-digit provider TIN")
    v.add_argument("--pdf", type=Path, help="PDF(s) to validate: a file, a folder or a glob; "
                                            "default: render --report <profile.report> --tin first")
    v.add_argument("--out", default=Path("out/validate"), type=Path, help="where the JSON manifest + checkpoint go")
    v.add_argument("--env", default=".env", type=Path, help="settings file (default .env)")
    v.add_argument("--only-area", help="comma-separated PAGE_SUBJ_AREA_NM subset")
    v.add_argument("--resume", action="store_true", help="resume from the out/<scan_id>.jsonl checkpoint")
    v.add_argument("--workers", default=4, type=int, help="parallel provider-contract workers (default 4)")
    v.add_argument("--source", choices=["snowflake", "fake"], default="snowflake",
                   help="expected-side data source (fake = canned offline rows; tests)")
    g = sub.add_parser("designer", help="open the web Designer (edits the two metadata tables)")
    g.add_argument("--env", default=".env", type=Path)
    g.add_argument("--port", default=8765, type=int)
    g.add_argument("--no-browser", action="store_true", help="do not open the page in the browser")
    e = sub.add_parser("assist-eval", help="score the AI assistant on the edit requests in eval/assistant_tasks.json")
    e.add_argument("--env", default=".env", type=Path)
    e.add_argument("--live", action="store_true", help="call the Cortex model (uses Snowflake credits); default is the scripted check")
    e.add_argument("--only", help="comma-separated task ids")
    e.add_argument("--out", default=Path("."), type=Path)
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor.run(args.env)
    if args.command == "init":
        return setup.init(args.env, args.dry_run)
    if args.command == "load-metadata":
        return setup.load_metadata(args.env, args.dry_run)
    if args.command == "seed":
        return setup.seed(args.env, args.spec, args.dry_run)
    if args.command == "render":
        import tempfile
        return report.run(args.env, args.report, args.tin, args.out or Path(tempfile.gettempdir()) / "pdfreport-render")
    if args.command == "templates":
        return setup.load_templates(args.env, args.dry_run)
    if args.command == "install":
        return setup.install(args.env)
    if args.command == "assets":
        return setup.upload_assets(args.env)
    if args.command == "assist-eval":
        from pdfreport.assistant import report as assist_report
        return assist_report.run(args.env, args.live, set(args.only.split(",")) if args.only else None, args.out)
    if args.command == "designer":
        from pdfreport.designer import launch
        return launch.run(args.env, args.port, not args.no_browser)
    if args.command == "compare":
        from pdfreport.compare.run import compare
        return 0 if compare(args.candidate, args.reference, args.out) else 1
    if args.command == "validate":
        from pdfreport.validate.run import run
        return run(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
