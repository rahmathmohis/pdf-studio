"""Report templates, stored as rows of the layout metadata table.

A template is the set of rows whose PDF_SUB_AREA_NM is `RPT_<NAME>`:

  one `report` row      QRY_TXT      the provider/contract query         S3_FILE_NM   output file name template
                        FF_QF_NM     {"title", "description", "category"}  PAGE_NUM_CNFG the "Page n of N" footer
  one `report_part` row per part, in ROW_ORDR order
                        PAGE_SUB_AREA_NM  the page sub-area that part draws
                        ALGNMNT           'provider' (once) or 'contract' (once per contract)

So the table that holds the page layouts also holds which pages make which report. No other store is involved.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from pdfreport.errors import ConfigError, RowError
from pdfreport.writer.build import Footer

PREFIX = "RPT_"
HEADER, PART = "report", "report_part"
PER = ("provider", "contract")


@dataclass(frozen=True)
class Part:
    sub_area: str
    per: str


NAME_OK = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
LEVELS = ("run", "provider")


@dataclass(frozen=True)
class Param:
    """A value the person running the report picks (report month, contract, ...). It fills `{name}` in every query.

    `sql` returns the choices: first column the value, optional second column the label. It may use `{db_name}`, the
    provider (`{temp_prov_tin}`, only for level 'provider') and any parameter listed before it.
    Stored inside the report row's FF_QF_NM JSON, so the legacy metadata table stays the one source."""
    name: str
    label: str
    sql: str
    level: str = "run"
    required: bool = True
    default: str = ""

    def view(self) -> dict:
        return {"name": self.name, "label": self.label, "sql": self.sql, "level": self.level, "required": self.required, "default": self.default}


def parse_params(raw: Any, where: str) -> tuple[Param, ...]:
    if raw in (None, ""):
        return ()
    if not isinstance(raw, list):
        raise RowError(f"{where}: params must be a list")
    out: list[Param] = []
    for i, p in enumerate(raw, start=1):
        if not isinstance(p, dict):
            raise RowError(f"{where}: parameter {i} must be an object")
        name = str(p.get("name", "")).strip()
        if not NAME_OK.match(name):
            raise RowError(f"{where}: parameter {i} name {name!r} must be lower case letters, digits and _ (start with a letter)")
        if name == "db_name" or any(q.name == name for q in out):
            raise RowError(f"{where}: parameter name {name!r} is reserved or repeated")
        level = str(p.get("level") or "run").strip().lower()
        if level not in LEVELS:
            raise RowError(f"{where}: parameter {name} level must be one of {LEVELS}")
        sql = str(p.get("sql", "")).strip()
        if not sql:
            raise RowError(f"{where}: parameter {name} has no query for its choices")
        out.append(Param(name, str(p.get("label") or name.replace("_", " ").title()).strip(), sql, level,
                         bool(p.get("required", True)), str(p.get("default") or "")))
    return tuple(out)


@dataclass(frozen=True)
class ReportDef:
    name: str                       # lower case, without the prefix, e.g. "interim"
    title: str
    file_name: str
    provider_sql: str
    parts: tuple[Part, ...]
    footer: Footer | None
    description: str = ""
    category: str = ""
    params: tuple[Param, ...] = ()

    @property
    def sub_area(self) -> str:
        return PREFIX + self.name.upper()


def is_template_area(sub_area: str) -> bool:
    return sub_area.upper().startswith(PREFIX)


def template_name(sub_area: str) -> str:
    return sub_area[len(PREFIX):].lower()


def _json(value: Any, where: str, column: str) -> dict:
    if value in (None, ""):
        return {}
    try:
        found = json.loads(value)
    except ValueError as exc:
        raise RowError(f"{where}: column {column} is not valid JSON ({exc})") from None
    if not isinstance(found, dict):
        raise RowError(f"{where}: column {column} must be a JSON object")
    return found


def _footer(raw: Mapping[str, Any], where: str) -> Footer | None:
    f = _json(raw.get("PAGE_NUM_CNFG"), where, "PAGE_NUM_CNFG")
    if not f:
        return None
    try:
        return Footer(str(f["text"]), float(f["x"]), float(f["y"]), str(f["font_name"]), float(f["font_size"]),
                      str(f["color"]), frozenset(int(i) for i in f.get("skip_pages", [])))
    except (KeyError, TypeError, ValueError) as exc:
        raise RowError(f"{where}: column PAGE_NUM_CNFG is incomplete ({exc!r}); needs text, x, y, font_name, font_size, color") from None


def parse(rows: Sequence[Mapping[str, Any]]) -> ReportDef:
    """Build a ReportDef from the rows of one RPT_ sub-area."""
    if not rows:
        raise ConfigError("template has no rows")
    sub = rows[0]["PDF_SUB_AREA_NM"]
    where = f"template {sub}"
    header = [r for r in rows if str(r["CMPNT_TYPE"]).lower() == HEADER]
    parts = sorted((r for r in rows if str(r["CMPNT_TYPE"]).lower() == PART), key=lambda r: float(r["ROW_ORDR"]))
    if len(header) != 1:
        raise RowError(f"{where}: needs exactly one row with CMPNT_TYPE '{HEADER}', found {len(header)}")
    if not parts:
        raise RowError(f"{where}: needs at least one row with CMPNT_TYPE '{PART}'")
    h = header[0]
    info = _json(h.get("FF_QF_NM"), where, "FF_QF_NM")
    for field_name, column in (("provider query", "QRY_TXT"), ("file name", "S3_FILE_NM")):
        if not str(h.get(column) or "").strip():
            raise RowError(f"{where}: the {HEADER} row has no {field_name} (column {column})")
    out = []
    for r in parts:
        per = str(r.get("ALGNMNT") or "").strip().lower()
        if per not in PER:
            raise RowError(f"{where}: part {r['ROW_ORDR']} column ALGNMNT must be one of {PER}, found {per!r}")
        out.append(Part(str(r["PAGE_SUB_AREA_NM"]), per))
    name = template_name(sub)
    return ReportDef(name, str(info.get("title") or name.replace("_", " ").title()), str(h["S3_FILE_NM"]),
                     str(h["QRY_TXT"]), tuple(out), _footer(h, where),
                     str(info.get("description") or ""), str(info.get("category") or ""), parse_params(info.get("params"), where))


def to_rows(d: ReportDef) -> list[dict[str, Any]]:
    """The metadata rows that store `d` (system columns EDL_* are added by whoever writes them)."""
    sub = d.sub_area
    base = {"PDF_SUB_AREA_NM": sub, "PAGE_SUB_AREA_NM": "REPORT", "PAGE_NMBR": 0, "FRM_NUM": 0}
    footer = None
    if d.footer:
        f = d.footer
        footer = json.dumps({"text": f.text, "x": f.x, "y": f.y, "font_name": f.font_name, "font_size": f.font_size,
                             "color": f.color, "skip_pages": sorted(f.skip)})
    rows = [{**base, "ROW_ORDR": 0, "CMPNT_TYPE": HEADER, "QRY_TXT": d.provider_sql, "S3_FILE_NM": d.file_name,
             "FF_QF_NM": json.dumps({"title": d.title, "description": d.description, "category": d.category,
                                    **({"params": [p.view() for p in d.params]} if d.params else {})}),
             "PAGE_NUM_CNFG": footer}]
    for i, p in enumerate(d.parts, start=1):
        rows.append({**base, "PAGE_SUB_AREA_NM": p.sub_area, "ROW_ORDR": i, "CMPNT_TYPE": PART, "ALGNMNT": p.per})
    keys = {k for r in rows for k in r}
    return [{k: r.get(k) for k in sorted(keys)} for r in rows]       # every row carries every column


def part_names(d: ReportDef) -> list[str]:
    return [p.sub_area for p in d.parts]
