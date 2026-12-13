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
    r = sub.add_parser("render", help="render one report for one provider TIN")
    r.add_argument("--env", default=".env", type=Path)
    r.add_argument("--report", default="interim", help="report name in config/reports (default interim)")
    r.add_argument("--tin", required=True, help="9-digit provider TIN")
    r.add_argument("--out", default=Path("out/render"), type=Path, help="output folder")
    r.add_argument("--assets", default=Path("assets"), type=Path, help="folder with Fonts/ and Images/")
    f = sub.add_parser("assets", help="copy the font files the reports need into assets/Fonts")
    f.add_argument("--dest", default=Path("assets/Fonts"), type=Path)
    c = sub.add_parser("compare", help="compare a rendered PDF with the reference PDF")
    c.add_argument("--candidate", type=Path, required=True, help="the PDF to judge")
    c.add_argument("--reference", type=Path, required=True, help="the reference PDF")
    c.add_argument("--out", default=Path("out/compare"), type=Path, help="where the side-by-side and diff images go")
    a = sub.add_parser("all", help="init, load-metadata, seed, assets, render and compare in one go")
    a.add_argument("--env", default=".env", type=Path)
    a.add_argument("--tin", default="352528741", help="provider TIN to render (default: the reference provider)")
    a.add_argument("--report", default="interim")
    a.add_argument("--reference", type=Path, required=True, help="the reference PDF to compare with")
    a.add_argument("--out", default=Path("out"), type=Path)
    a.add_argument("--assets", default=Path("assets"), type=Path)
    g = sub.add_parser("designer", help="open the web Designer (edits the two metadata tables)")
    g.add_argument("--env", default=".env", type=Path)
    g.add_argument("--port", default=8765, type=int)
    g.add_argument("--no-browser", action="store_true", help="do not open the page in the browser")
    g.add_argument("--assets", default=Path("assets"), type=Path)
    g.add_argument("--out", default=Path("out"), type=Path)
    e = sub.add_parser("assist-eval", help="score the AI assistant on the edit requests in eval/assistant_tasks.json")
    e.add_argument("--env", default=".env", type=Path)
    e.add_argument("--live", action="store_true", help="call the Cortex model (uses Snowflake credits); default is the scripted check")
    e.add_argument("--only", help="comma-separated task ids")
    e.add_argument("--out", default=Path("out"), type=Path)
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
        return report.run(args.env, args.report, args.tin, args.out, args.assets)
    if args.command == "assets":
        from pdfreport import assets
        from pdfreport.errors import ConfigError
        try:
            print("ok     fonts in place: " + ", ".join(assets.fetch_fonts(args.dest)))
        except ConfigError as exc:
            print("FIX    " + str(exc))
            return 1
        return 0
    if args.command == "assist-eval":
        from pdfreport.assistant import report as assist_report
        return assist_report.run(args.env, args.live, set(args.only.split(",")) if args.only else None, args.out)
    if args.command == "designer":
        from pdfreport.designer import launch
        return launch.run(args.env, args.port, args.assets, args.out, not args.no_browser)
    if args.command == "all":
        from pdfreport import pipeline
        return pipeline.run(args.env, args.tin, args.report, args.reference, args.out, args.assets)
    if args.command == "compare":
        from pdfreport.compare.run import compare
        return 0 if compare(args.candidate, args.reference, args.out) else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
