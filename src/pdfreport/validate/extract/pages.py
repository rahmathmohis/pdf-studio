"""Which pages of the rendered PDF belong to which area.

The renderer draws a template part by part, in the template's order: a provider-level part once, a contract-level part
once per contract (every contract, in order), and inside a part the page sections follow PAGE_NMBR. So pages follow the
parts: walking the parts in order, each area takes `1 + extra_pages` consecutive pages. Nothing is searched for.

A contract's heading (`[<n>. <name>]` by default) is then only a *check* on that walk: if none of the pages predicted
for a contract names it, the layout is not what the profile says (an area that runs over onto a second page, say), and
the scan reports that once instead of comparing the wrong pages.
"""
from __future__ import annotations

from typing import Callable

import pymupdf

from pdfreport.validate.extract._fitz import FIND_TABLES_LOCK
from pdfreport.validate.model import AreaPageRange, ProviderContract
from pdfreport.validate.profile import AreaSpec, ScanProfile

HEADER_BAND = 58.0       # points from the top: the page header and its heading line (contract marker); body starts below


def header_text(page, band: float = HEADER_BAND) -> str:
    """The text of the blocks in the top band of `page`, in reading order, whitespace collapsed."""
    with FIND_TABLES_LOCK:
        try:
            blocks = page.get_text("blocks")
        except Exception:
            return ""
    top = sorted((b for b in blocks if len(b) >= 5 and b[1] < band and b[4] and b[4].strip()), key=lambda b: (b[1], b[0]))
    return " ".join(" ".join(b[4].split()) for b in top)


def parts(profile: ScanProfile) -> list[list[AreaSpec]]:
    """Consecutive areas that belong to one template part (same `sub_area`; hand-written profiles group by level)."""
    groups: list[tuple[str, list[AreaSpec]]] = []
    for area in profile.areas:
        key = area.sub_area or area.level
        if groups and groups[-1][0] == key and groups[-1][1][0].level == area.level:
            groups[-1][1].append(area)
        else:
            groups.append((key, [area]))
    return [areas for _, areas in groups]


def _span(area: AreaSpec, start: int, total: int) -> AreaPageRange:
    first = start if 1 <= start <= total else 0
    return AreaPageRange(name=area.name, level=area.level, start=first, end=min(start + area.extra_pages, total) if first else 0)


Present = Callable[[ProviderContract, AreaSpec], bool]


def resolve_layout(doc: pymupdf.Document, profile: ScanProfile, contracts: list[ProviderContract],
                   present: Present | None = None) -> dict[str, dict[str, AreaPageRange]]:
    """contract key -> area name -> pages, for every contract, by walking the template's parts in order.

    `present(contract, area)` says whether the area has a page for that contract. A section made only of optional rows
    whose queries return nothing is dropped by the renderer, so which sections a contract gets can depend on its data."""
    present = present or (lambda pc, area: True)
    total = len(doc)
    layout: dict[str, dict[str, AreaPageRange]] = {pc.key(): {} for pc in contracts}
    cursor = 1
    for areas in parts(profile):
        if areas[0].level == "provider":
            for area in areas:
                span = _span(area, cursor, total)
                for ranges in layout.values():
                    ranges[area.name] = span                     # drawn once: the same pages whichever contract asks
                cursor += 1 + area.extra_pages
        else:
            for pc in contracts:
                for area in areas:
                    if not present(pc, area):
                        layout[pc.key()][area.name] = AreaPageRange(name=area.name, level=area.level, start=0, end=0)
                        continue
                    layout[pc.key()][area.name] = _span(area, cursor, total)
                    cursor += 1 + area.extra_pages
    return layout


def resolve_pages(doc: pymupdf.Document, profile: ScanProfile, pc: ProviderContract) -> dict[str, AreaPageRange]:
    """The pages of one contract alone (it is the only contract in the report)."""
    return resolve_layout(doc, profile, [pc])[pc.key()]


def convention_used(doc: pymupdf.Document, profile: ScanProfile, contracts: list[ProviderContract]) -> bool:
    """Does this report name its contracts in the page header at all? Some templates never do, and then there is nothing to check."""
    patterns = [p for p in (profile.contract_header_pattern(pc.to_dict()) for pc in contracts) if p is not None]
    return bool(patterns) and any(pat.search(header_text(page)) for page in doc for pat in patterns)


def names_contract(doc: pymupdf.Document, profile: ScanProfile, pc: ProviderContract, ranges: dict[str, AreaPageRange]) -> bool | None:
    """Does any page predicted for this contract's own areas name it? None when there is nothing to check."""
    pattern = profile.contract_header_pattern(pc.to_dict())
    pages = sorted({n for a in profile.areas if a.level == "contract" for n in (ranges.get(a.name) or AreaPageRange(a.name, a.level, 0, 0)).pages()})
    if pattern is None or not pages:
        return None
    return any(pattern.search(header_text(doc.load_page(n - 1))) for n in pages if 1 <= n <= len(doc))
