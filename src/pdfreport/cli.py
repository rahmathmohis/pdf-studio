"""Command line entry point."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdfreport import doctor, setup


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
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor.run(args.env)
    if args.command == "init":
        return setup.init(args.env, args.dry_run)
    if args.command == "load-metadata":
        return setup.load_metadata(args.env, args.dry_run)
    if args.command == "seed":
        return setup.seed(args.env, args.spec, args.dry_run)
    return 2


if __name__ == "__main__":
    sys.exit(main())
