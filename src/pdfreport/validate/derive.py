"""Derive a scan profile from a template's own metadata: nothing is authored per report.

A report is made of the two metadata tables, so everything the validator needs about its *structure* is already
there: the template says which parts exist and whether each runs once or per contract; a part's rows say which page
sections it has, in which order, and which components each draws; the part's page settings say which running
header texts (`HDR_TXT_CNFG`) its pages show. Read through a
`Repository`, so the same derivation works on a published template and on an unpublished Studio draft.

What the tables cannot say stays an optional hand-written profile: unusual cleanup, extra ignore bands, a
contract-heading convention other than `[<n>. <name>]`.
"""
from __future__ import annotations

from pdfreport.metadata.settings import read_settings
from pdfreport.templates import ReportDef
from pdfreport.validate.profile import (DEFAULT_CLEANUP, DEFAULT_CONTRACT_HEADER_REGEX, AreaSpec, CleanupChain,
                                        ComponentSpec, ExecutionSpec, ScanProfile)

PAGE_HEIGHT = 792.0          # the writer builds US-letter pages (writer/build.py)
OPTIONAL = "_optnl"


def base_kind(raw_type) -> str:
    kind = str(raw_type or "").strip().lower()
    return kind[: -len(OPTIONAL)] if kind.endswith(OPTIONAL) else kind


def _sections(rows) -> list[str]:
    """Page sections in drawing order: by the first page they appear on."""
    first: dict[str, tuple] = {}
    for index, r in enumerate(rows):
        first.setdefault(str(r["PAGE_SUB_AREA_NM"]), (float(r["PAGE_NMBR"]), index))
    return sorted(first, key=first.get)


def _header_sql(settings, page_numbers: set[int]) -> tuple[str, ...]:
    """The queries of the header texts this section's page shows (a header skips the pages in its `except_pages`).
    They are drawn onto the page, so what they say is checked with the rest of the page text."""
    return tuple(t.sql for t in settings.header_texts if any(n not in t.except_pages for n in page_numbers))


def derive_profile(report: ReportDef, repo, *, page_height: float = PAGE_HEIGHT) -> ScanProfile:
    areas: list[AreaSpec] = []
    taken: set[str] = set()
    for part in report.parts:
        rows = repo.layout(part.sub_area)
        settings = read_settings(rows)
        for section in _sections(rows):
            mine = [r for r in rows if str(r["PAGE_SUB_AREA_NM"]) == section]
            text_types = sorted({str(r["CMPNT_TYPE"]).lower() for r in mine if base_kind(r["CMPNT_TYPE"]) in ("text", "box_text", "table")})
            table_types = sorted({str(r["CMPNT_TYPE"]).lower() for r in mine if base_kind(r["CMPNT_TYPE"]) == "table"})
            if not text_types:
                continue                                  # a section of pictures and spacers has no text to check
            where = f"{report.name}/{part.sub_area}/{section}"
            components = [ComponentSpec(kind="text", component_types=text_types, cleanup=CleanupChain.compile(DEFAULT_CLEANUP, where))]
            if table_types:
                components.append(ComponentSpec(kind="tables", component_types=table_types, cleanup=CleanupChain.compile(DEFAULT_CLEANUP, where)))
            name = section if section not in taken else f"{part.sub_area}/{section}"
            taken.add(name)
            numbers = {int(r["PAGE_NMBR"]) for r in mine}
            areas.append(AreaSpec(name=name, level=part.per, indicator="text_table" if table_types else "text",
                                  header_sql=_header_sql(settings, numbers),
                                  sub_area=part.sub_area, section=section, components=tuple(components)))
    execution = (ExecutionSpec(select="", from_clause="", contract_header_regex=DEFAULT_CONTRACT_HEADER_REGEX)
                 if any(a.level == "contract" for a in areas) else None)
    return ScanProfile(name=report.name, file_subject_area_nm=report.sub_area, report=report.name,
                       execution=execution, areas=tuple(areas))
