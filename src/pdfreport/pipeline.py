"""`pdfreport all`: create tables, load metadata, seed, fetch fonts, render and compare, stopping at the first failure."""
from __future__ import annotations

from pathlib import Path

from pdfreport import assets as assets_mod, report, setup
from pdfreport.compare.run import compare
from pdfreport.errors import ConfigError


def run(env: Path, tin: str, report_name: str, reference: Path, out: Path, assets: Path) -> int:
    def fonts() -> int:
        try:
            print("ok     fonts in place: " + ", ".join(assets_mod.fetch_fonts(assets / "Fonts")))
        except ConfigError as exc:
            print("FIX    " + str(exc))
            return 1
        return 0

    steps = [("init", lambda: setup.init(env, False)),
             ("load-metadata", lambda: setup.load_metadata(env, False)),
             ("seed", lambda: setup.seed(env, [], False)),
             ("assets", fonts),
             ("render", lambda: report.run(env, report_name, tin, out / "render", assets))]
    for name, step in steps:
        print(f"-- {name}")
        if step():
            print(f"FIX    stopped at {name}")
            return 1
    made = sorted((out / "render").glob(f"*{tin}*.pdf"), key=lambda f: f.stat().st_mtime)
    if not made:
        print("FIX    render wrote no PDF for this TIN")
        return 1
    candidate = made[-1]
    print("-- compare")
    return 0 if compare(candidate, reference, out / "compare") else 1
