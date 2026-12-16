"""Text extraction: header/body split by a y-threshold, table-bbox exclusion, cleanup.

A pure port of the legacy CVBC path (`_cvbc_extract_text_internal` in
pdf_text_extraction_handler.py) without its diagnostics and thread juggling: pages in
[page_start, page_end] are scanned block by block; blocks above the y threshold are
kept or dropped depending on `header_indc`; blocks overlapping a matched table bbox are
excluded; then the cleanup chain runs (the "Page X of Y" and control-char stripping are
the tail rules, always applied).
"""
from __future__ import annotations

import re

import pymupdf

from pdfreport.validate.extract._fitz import FIND_TABLES_LOCK
from pdfreport.validate.profile import CleanupChain

_PAGE_OF = re.compile(r"\bPage\s+\d+\s+of\s+\d+\b", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]")
_SPACES = re.compile(r" {2,}")


def _normalise_header_sets(sets: list[list[str]] | list[str] | None) -> list[list[str]]:
    """Expected headers to the canonical shape: a list of clean header lists."""
    if not sets:
        return []
    if isinstance(sets[0], list):
        return [[str(h).replace("\n", " ").strip().lower() for h in s] for s in sets]
    return [[str(h).replace("\n", " ").strip().lower() for h in sets]]


def _matched_table_bboxes(page, expected_headers: list[list[str]]) -> list[tuple[float, float, float, float]]:
    """Tables whose header row (or first data row) matches any expected header set."""
    with FIND_TABLES_LOCK:
        tables = list(page.find_tables())
        pre = []
        for t in tables:
            pdf_headers: list[str] = []
            pdf_first: list[str] = []
            try:
                if t.header and t.header.names:
                    pdf_headers = [str(h).replace("\n", " ").strip().lower() for h in t.header.names if h]
                extracted = t.extract()
                if extracted:
                    pdf_first = [str(c).replace("\n", " ").strip().lower() for c in extracted[0] if c]
            except Exception:
                continue
            pre.append((t.bbox, pdf_headers, pdf_first))
    rects = []
    for bbox, pdf_headers, pdf_first in pre:
        for expected in expected_headers:
            matched = (pdf_headers and (set(pdf_headers) == set(expected) or any(h in expected for h in pdf_headers)))
            matched |= (pdf_first and (set(pdf_first) == set(expected) or any(h in expected for h in pdf_first)))
            if matched:
                rects.append(bbox)
                break
    return rects


def extract_text(doc_bytes: bytes, page_start: int = 1, page_end: int | None = None, *,
                 header_y_threshold: float | None = None, header_indc: str = "body",
                 exclude_table_bboxes: bool = False, expected_headers: list[list[str]] | list[str] | None = None,
                 cleanup: CleanupChain | None = None, ignore_bands: tuple = ()) -> str:
    """Extract and clean text from pages [page_start, page_end] (1-based inclusive).

    - `header_indc` "body" drops blocks above the threshold (page headers); "header"
      keeps only blocks above it.
    - `exclude_table_bboxes` drops blocks that intersect a table whose header row
      matches `expected_headers` (CVBC's table exclusion).
    - `cleanup` rules run before the always-applied tail (newline/bullet/page-number/
      control-char/space collapse).
    """
    if not doc_bytes:
        return ""
    doc = pymupdf.open(stream=doc_bytes, filetype="pdf")
    try:
        start = max(0, page_start - 1)
        end = min(len(doc), page_end) if page_end is not None else len(doc)
        if start >= end:
            return ""
        expected = _normalise_header_sets(expected_headers)
        text_parts: list[str] = []
        for page_num in range(start, end):
            page = doc.load_page(page_num)
            table_rects = _matched_table_bboxes(page, expected) if exclude_table_bboxes and expected else []
            try:
                all_blocks = page.get_text("blocks")
            except Exception:
                with FIND_TABLES_LOCK:
                    all_blocks = page.get_text("blocks")
            for block in all_blocks:
                if len(block) < 5:
                    continue
                x0, y0, x1, y1, text = block[0], block[1], block[2], block[3], block[4]
                if header_y_threshold is not None:
                    if header_indc.lower() == "body":
                        if y0 < header_y_threshold:
                            continue
                    elif y0 >= header_y_threshold:
                        continue
                if any(lo <= y0 < hi for lo, hi in ignore_bands):
                    continue
                if table_rects:
                    inside = False
                    for rect in table_rects:
                        if _intersects((x0, y0, x1, y1), rect):
                            inside = True
                            break
                    if inside:
                        continue
                if text.strip() == ".":
                    continue
                text_parts.append(text)
        raw = "".join(text_parts)
    finally:
        doc.close()
    return _finish(raw, cleanup)


def _intersects(a: tuple, b: tuple) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0


def _finish(raw: str, cleanup: CleanupChain | None) -> str:
    """Apply the profile cleanup chain then the ported tail (newline/bullet/controls)."""
    text = raw.replace("\n", " ")
    if cleanup is not None:
        text = cleanup.apply(text)
    text = text.replace("•", "")
    text = _PAGE_OF.sub("", text)
    text = _CONTROL.sub("", text)
    text = _SPACES.sub(" ", text)
    return text.rstrip()
