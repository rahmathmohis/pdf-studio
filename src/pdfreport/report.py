"""Render one provider's PDF from a template (a list of parts) read from Snowflake."""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from pdfreport import assetstore, templates
from pdfreport.charts import fonts as chart_fonts
from pdfreport.components.context import Context
from pdfreport.config import SnowflakeSettings
from pdfreport.data.access import Runner
from pdfreport.data.engine import QueryEngine
from pdfreport.errors import ConfigError, RowError
from pdfreport.layout.part import layout_part, prefetch_part
from pdfreport.metadata.repository import SnowflakeRepository
from pdfreport.metadata.rows import parse_layout_row
from pdfreport.metadata.settings import read_settings
from pdfreport.templates import Part, ReportDef
from pdfreport.writer.build import write_pdf

FAMILY = {"calibri": ("calibri", "calibrib", "calibrii", "calibriz")}

__all__ = ["Part", "ReportDef", "load_report", "list_reports", "register_fonts", "render", "run"]


def load_report(repo, name: str) -> ReportDef:
    """The template called `name` (e.g. "interim") from the repository (Snowflake or a draft in memory)."""
    found = repo.templates()
    key = templates.PREFIX + name.upper()
    if key not in found:
        known = ", ".join(sorted(templates.template_name(k) for k in found)) or "none"
        raise ConfigError(f"template {name!r} not found in Snowflake; known templates: {known}")
    return templates.parse(found[key])


def list_reports(repo) -> list[ReportDef]:
    return [templates.parse(rows) for _, rows in sorted(repo.templates().items())]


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
            raise ConfigError(f"font file {file} is not on the asset stage; upload it with `pdfreport install`")
        pdfmetrics.registerFont(TTFont(name, str(path)))
    names = pdfmetrics.getRegisteredFontNames()
    if "calibri" in names and all(n in names for n in FAMILY["calibri"]):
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
           repo=None, recorder=None, engine: QueryEngine | None = None, only_first_page: bool = False,
           params: dict[str, str] | None = None) -> Path:
    """Render the report for one provider TIN. `conn` (paramstyle 'qmark') reads the metadata; `engine` (optional) runs the
    report queries in parallel and remembers answers between renders. `repo` replaces the metadata repository
    (the Designer passes its unpublished draft)."""
    chosen = {k: str(v) for k, v in (params or {}).items() if k in {p.name for p in report.params}}
    missing = [p.label for p in report.params if p.required and not chosen.get(p.name) and not p.default]
    if missing:
        raise ConfigError("choose a value for: " + ", ".join(missing))
    chosen = {**{p.name: p.default for p in report.params}, **{k: v for k, v in chosen.items() if v != ""}}
    base = {"temp_prov_tin": tin, "epsd_infrmtnl_ind": "N", "temp_prov_nm": "", "temp_cntrct_id": "",
            "temp_cntrct_nm": "", "msrmnt_prd_strt_dt": "", "cntrct_seq_nbr": "", **chosen}
    runner = Runner(engine or conn, settings.database, base)
    contracts = _contracts(runner, report, tin)
    repo = repo or SnowflakeRepository(conn, settings.database)
    images_dir, fonts_dir = assets / "Images", assets / "Fonts"
    plan, fonts = [], set()
    for number, part in enumerate(report.parts):
        scopes = contracts if part.per == "contract" else contracts[:1]
        if only_first_page:
            scopes = scopes[:1]
        rows = repo.layout(part.sub_area)
        fonts |= set(json.loads(rows[0]["REQ_FONTS"] or "[]"))
        for index, values in enumerate(scopes):
            ctx = Context(runner.with_values(**{**values, **{k: v for k, v in chosen.items() if v != ""}}), repo, images_dir, recorder)
            plan.append((ctx, part.sub_area, f"p{number}c{index}", rows))
        if only_first_page:
            break
    register_fonts(fonts_dir, fonts)
    chart_fonts.register_fonts(fonts_dir)
    for ctx, _sub, _key, rows in plan:            # every query of every part starts before the first page is built
        prefetch_part(ctx, [parse_layout_row(r) for r in rows], read_settings(rows))
    layouts = [layout_part(ctx, sub, key, rows) for ctx, sub, key, rows in plan]
    provider = contracts[0]["temp_prov_nm"].replace("'", "").replace("/", "").replace(" ", "")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / report.file_name.format(provider=provider, tin=tin)
    write_pdf(layouts, None if only_first_page else report.footer, path)
    return path


def run(env: Path, report_name: str, tin: str, out_dir: Path) -> int:
    """`pdfreport render`: connect, render, print the file and its page count."""
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    from pdfreport.errors import QueryError
    try:
        if not (tin.isdigit() and len(tin) == 9):
            raise ConfigError("--tin must be 9 digits")
        settings = load_snowflake(env)
        conn = connect(settings, paramstyle="qmark")
        engine = QueryEngine(lambda: connect(settings, paramstyle="qmark"))
        try:
            assets = assetstore.sync(conn, settings)
            report = load_report(SnowflakeRepository(conn, settings.database), report_name)
            path = render(conn, settings, report, tin, out_dir, assets, engine=engine)
        finally:
            engine.close()
            conn.close()
    except (ConfigError, QueryError, RowError) as exc:
        print("FIX    " + str(exc))
        return 1
    print(f"ok     wrote {path}")
    return 0
