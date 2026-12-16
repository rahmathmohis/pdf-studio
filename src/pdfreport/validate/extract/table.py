"""Table extraction to the legacy Snowflake shape: header-set matching, cross-page
merge, embedded-header split, empty-column removal.

A pure port of `target_file_table_txt_extracts` in pdf_table_extraction.py built on
pymupdf `find_tables()`. Returns `Table(headers, rows)` objects — no pandas in the
core. The star/dash cell-icon fill (needs cv2) and the sub-measure re-shape are the
optional phase-4/5 extras and are not ported here.
"""
from __future__ import annotations

import re

import pymupdf

from pdfreport.validate.extract._fitz import FIND_TABLES_LOCK
from pdfreport.validate.model import Table


def _expected_sets(expected_headers: list[list[str]] | list[str] | None) -> list[list[str]]:
    """Expected headers to a list of clean (lowered) header lists."""
    if not expected_headers:
        return []
    if isinstance(expected_headers[0], list):
        return [[str(h).replace("\n", " ").strip().lower() for h in s] for s in expected_headers]
    return [[str(h).replace("\n", " ").strip().lower() for h in expected_headers]]


def _headers_match(cleaned: list[str], expected: list[str]) -> bool:
    """Exact length, and every expected header present (case-insensitive, order-free)."""
    if len(cleaned) != len(expected):
        return False
    cleaned_lower = [str(h).lower().strip() for h in cleaned]
    return all(any(e == h for h in cleaned_lower) for e in expected)


def _normalise_row(row: list) -> list[str]:
    return [str(c).replace("\n", " ").strip() if c is not None else "" for c in row]


def _drop_empty_columns(table_data: list[list]) -> list[list]:
    """Legacy empty-column removal: a column whose header is empty and that has no
    non-empty cell anywhere drops."""
    if not table_data:
        return table_data
    num_cols = len(table_data[0])
    drop: list[int] = []
    for col in range(num_cols):
        header = table_data[0][col]
        if header is None or not str(header).strip():
            has_data = any(
                col < len(row) and row[col] is not None and str(row[col]).strip()
                for row in table_data[1:]
            )
            if not has_data:
                drop.append(col)
    for col in sorted(drop, reverse=True):
        for row in table_data:
            if col < len(row):
                row.pop(col)
    return table_data


def _drop_empty_rows(table_data: list[list]) -> list[list]:
    """A row with no content in any cell is a layout artifact (a spacer or a border row), not data; the header stays."""
    return table_data[:1] + [row for row in table_data[1:] if any(c is not None and str(c).strip() for c in row)]


def _embedded_header_split(table_sub_list: list[list[str]], expected_lists: list[list[str]],
                           current_hdr: list[str]) -> list[list[list[str]]]:
    """pymupdf merges tables stacked one under another into one. Split it again at EVERY data row that is exactly another
    expected header set, so a page of nine tables comes back as nine tables."""
    if len(expected_lists) <= 1 or len(table_sub_list) <= 2:
        return [table_sub_list]
    wanted = {tuple(str(h).lower().strip() for h in labels) for labels in expected_lists}
    parts, start = [], 0
    for i in range(1, len(table_sub_list)):
        row = tuple(str(c).lower().strip() for c in table_sub_list[i])
        own = tuple(str(c).lower().strip() for c in table_sub_list[start])
        if row in wanted and row != own:                 # a header repeated across a page break is not a new table
            parts.append(table_sub_list[start:i])
            start = i
    parts.append(table_sub_list[start:])
    return parts


def extract_tables(doc_bytes: bytes, page_start: int = 1, page_end: int | None = None,
                   expected_headers: list[list[str]] | list[str] | None = None,
                   sub_measures: dict | None = None) -> list[Table]:
    """Extract and match tables from pages [page_start, page_end] (1-based inclusive).

    - headers are matched against `expected_headers` (one or many literal lists);
    - unmatched tables are kept only when they continue a previously matched table
      across a page boundary (letterhead-bleed / data-as-header continuation);
    - identical expected tables on consecutive pages merge; duplicates are dropped;
    - embedded-header rows split one physical table into two expected ones.

    `sub_measures` is accepted for profile compatibility and ignored in the core (the
    hierarchical re-shape is the optional phase-4 extra).
    """
    if not doc_bytes:
        return []
    doc = pymupdf.open(stream=doc_bytes, filetype="pdf")
    try:
        start = max(0, page_start - 1)
        end = min(len(doc), page_end) if page_end is not None else len(doc)
        expected = _expected_sets(expected_headers)
        all_tables: list[list[list[str]]] = []
        last_matched_col_count: int | None = None

        for page_num in range(start, end):
            page = doc.load_page(page_num)
            with FIND_TABLES_LOCK:
                try:
                    tables = list(page.find_tables())
                except Exception:
                    continue
                pre_extracted: list[list[list]] = []
                for t in tables:
                    try:
                        pre_extracted.append(t.extract())
                    except Exception:
                        pre_extracted.append([])

            for table_data in pre_extracted:
                if not table_data or len(table_data) == 0:
                    continue
                table_data = _drop_empty_rows(_drop_empty_columns([list(r) for r in table_data]))
                if len(table_data) == 0 or len(table_data[0]) == 1:
                    continue                    # no columns left, or single-column tables
                headers = _normalise_row(table_data[0])
                data_rows = [_normalise_row(r) for r in table_data[1:]]

                headers_match = False
                for expected_list in expected:
                    if _headers_match(headers, expected_list):
                        headers_match = True
                        break

                if not headers_match:
                    # Cross-page continuation: a letterhead header or a data-as-header
                    # row may start the next page of the same table.
                    if all_tables and last_matched_col_count is not None and len(headers) == last_matched_col_count:
                        non_empty = [h for h in headers if h]
                        letterhead = len(non_empty) == 1
                        data_as_header = bool(non_empty) and len(non_empty) == last_matched_col_count \
                            and bool(re.match(r"^\d", non_empty[0]))
                        if letterhead and data_rows:
                            all_tables[-1].extend(data_rows)
                            continue
                        if data_as_header:
                            all_tables[-1].extend([headers, *data_rows])
                            continue
                    continue

                sub = [headers, *data_rows]
                current_hdr = [h.lower().strip() for h in headers]
                for part in _embedded_header_split(sub, expected, current_hdr):
                    last_matched_col_count = len(part[0])
                    all_tables.append(part)

        return _merge_cross_page(all_tables, expected)
    finally:
        doc.close()


def _merge_cross_page(all_tables: list[list[list[str]]], expected: list[list[str]]) -> list[Table]:
    """Consecutive tables with identical, expected headers merge into one (dedupe)."""
    if len(all_tables) <= 1:
        return [Table.from_sub_list(t) for t in all_tables]
    expected_hdr = {tuple(h.lower().strip() for h in lst) for lst in expected}
    merged: list[list[list[str]]] = [all_tables[0]]
    for tbl in all_tables[1:]:
        prev = merged[-1]
        prev_hdr = tuple(h.lower().strip() for h in prev[0])
        curr_hdr = tuple(h.lower().strip() for h in tbl[0])
        if prev_hdr == curr_hdr and curr_hdr in expected_hdr:
            prev_data = [[str(c).lower().strip() for c in r] for r in prev[1:]]
            curr_data = [[str(c).lower().strip() for c in r] for r in tbl[1:]]
            is_duplicate = bool(curr_data) and len(curr_data) <= len(prev_data) \
                and prev_data[-len(curr_data):] == curr_data
            if not is_duplicate:
                merged[-1] = prev + tbl[1:]
        else:
            merged.append(tbl)
    return [Table.from_sub_list(t) for t in merged]
