"""A report is an ordered list of parts. This module reads the report definition and renders one provider's PDF."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping

from pdfreport.components.context import Context
from pdfreport.config import SnowflakeSettings
from pdfreport.data.access import Runner
from pdfreport.errors import ConfigError, RowError
from pdfreport.layout.part import layout_part
from pdfreport.metadata.repository import SnowflakeRepository
from pdfreport.writer.build import Footer, write_pdf

REPORTS_DIR = Path("config/reports")
FAMILY = {"calibri": ("calibri", "calibrib", "calibrii", "calibriz")}


@dataclass(frozen=True)
class Part:
    sub_area: str
    per: str                      # provider | contract


@dataclass(frozen=True)
class ReportDef:
    name: str
    file_name: str
    provider_sql: str
    parts: tuple[Part, ...]
    footer: Footer | None


def load_report(name: str, directory: Path = REPORTS_DIR) -> ReportDef:
    path = directory / f"{name}.json"
    if not path.is_file():
        known = sorted(p.stem for p in directory.glob("*.json"))
        raise ConfigError(f"report {name!r} not found in {directory}; known reports: {', '.join(known) or 'none'}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    f = raw.get("footer")
    footer = Footer(f["text"], float(f["x"]), float(f["y"]), f["font_name"], float(f["font_size"]), f["color"],
                    frozenset(int(i) for i in f.get("skip_pages", []))) if f else None
    parts = tuple(Part(p["sub_area"], p["per"]) for p in raw["parts"])
    return ReportDef(raw["name"], raw["file_name"], raw["provider_sql"], parts, footer)


def register_fonts(fonts_dir: Path, files: set[str]) -> None:
    """Register each TTF under its file name without extension, and the calibri bold/italic family."""
    for file in sorted(files):
        name = Path(file).stem
        if name in pdfmetrics.getRegisteredFontNames():
            continue
        path = fonts_dir / file
        if not path.is_file() and name in pdfmetrics.standardFonts:
            continue        # a built-in PDF font such as Helvetica needs no file
        if not path.is_file():
            raise ConfigError(f"font file {file} is not in {fonts_dir}")
        pdfmetrics.registerFont(TTFont(name, str(path)))
    if "calibri" in pdfmetrics.getRegisteredFontNames() and all(n in pdfmetrics.getRegisteredFontNames() for n in FAMILY["calibri"]):
        normal, bold, italic, bold_italic = FAMILY["calibri"]
        pdfmetrics.registerFontFamily("calibri", normal=normal, bold=bold, italic=italic, boldItalic=bold_italic)


def _contracts(runner: Runner, report: ReportDef, tin: str) -> list[dict[str, str]]:
    result = runner.run(report.provider_sql, what="provider query")
    if not result.rows:
        raise RowError(f"provider {tin}: the provider query returned no contracts")
    return [{"temp_prov_nm": str(r[0]), "temp_cntrct_id": str(r[1]), "temp_cntrct_nm": str(r[2]),
             "temp_cntrct_shrt_nm": str(r[3]), "msrmnt_prd_strt_dt": str(r[4]), "cntrct_seq_nbr": str(r[5])}
            for r in result.rows]


def render(conn, settings: SnowflakeSettings, report: ReportDef, tin: str, out_dir: Path, assets: Path,
           repo=None, recorder=None) -> Path:
    """Render the report for one provider TIN. `conn` must use paramstyle 'qmark'.
    `repo` replaces the metadata repository (the Designer passes its unpublished draft)."""
    base = {"temp_prov_tin": tin, "epsd_infrmtnl_ind": "N", "temp_prov_nm": "", "temp_cntrct_id": "",
            "temp_cntrct_nm": "", "msrmnt_prd_strt_dt": "", "cntrct_seq_nbr": ""}
    runner = Runner(conn, settings.database, base)
    contracts = _contracts(runner, report, tin)
    repo = repo or SnowflakeRepository(conn, settings.database)
    layouts, fonts = [], set()
    for number, part in enumerate(report.parts):
        scopes = contracts if part.per == "contract" else contracts[:1]
        for index, values in enumerate(scopes):
            ctx = Context(runner.with_values(**values), repo, assets / "Images", recorder)
            rows = repo.layout(part.sub_area)
            fonts |= set(json.loads(rows[0]["REQ_FONTS"] or "[]"))
            register_fonts(assets / "Fonts", fonts)
            layouts.append(layout_part(ctx, part.sub_area, f"p{number}c{index}", rows))
    provider = contracts[0]["temp_prov_nm"].replace("'", "").replace("/", "").replace(" ", "")
    path = out_dir / report.file_name.format(provider=provider, tin=tin)
    write_pdf(layouts, report.footer, path)
    return path


def run(env: Path, report_name: str, tin: str, out_dir: Path, assets: Path) -> int:
    """`pdfreport render`: connect, render, print the file and its page count."""
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    from pdfreport.errors import QueryError
    try:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError("--tin must be 9 digits")
        settings = load_snowflake(env)
        report = load_report(report_name)
        conn = connect(settings, paramstyle="qmark")
        try:
            path = render(conn, settings, report, tin, out_dir, assets)
        finally:
            conn.close()
    except (ConfigError, QueryError, RowError) as exc:
        print("FIX    " + str(exc))
        return 1
    print(f"ok     wrote {path}")
    return 0
