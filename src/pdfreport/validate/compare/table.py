"""compare_table: positional two-pass cell comparison with per-cell mismatches.

Port of legacy comparison.py `_compare_single_table` / `compare_table` without a
DataFrame in the middle: both sides are lists of tables, each `[headers, row, ...]`
(the shape the Snowflake side and the extractor both produce). Cells match by the
basic/deep two-pass test; mismatches are reported per table, per row, per column with
the column label; header aliases are informational. No OCR heuristics.
"""
from __future__ import annotations

from pdfreport.validate.compare.normalize import basic, deep
from pdfreport.validate.model import MATCH, MATCHED_NORMALIZED, MISMATCH, MISSING, NO_DATA, Table


def _as_sub_list(value) -> list[list[str]] | None:
    """Accept Table objects or legacy `[headers, ...rows]` lists; None when empty."""
    if value is None:
        return None
    if isinstance(value, Table):
        return value.sub_list()
    if isinstance(value, list):
        if not value:
            return None
        return [[str(c) if c is not None else "" for c in row] for row in value]
    return None


def compare_table_lists(pdf: list | None, sf: list | None, *, dash_as_empty: bool = True) -> dict:
    """Compare two table lists (each item a sub-list or Table). DataFrame-free."""
    pdf_data = [_as_sub_list(t) for t in (pdf or [])]
    sf_data = [_as_sub_list(t) for t in (sf or [])]

    if not pdf_data and not sf_data:
        return {"status": NO_DATA, "matched": False, "table_count_pdf": 0, "table_count_sf": 0,
                "tables": [], "mismatched_cells": [], "header_mismatches": []}
    if not pdf_data or not sf_data:
        return {"status": MISSING, "matched": False, "table_count_pdf": len(pdf_data),
                "table_count_sf": len(sf_data), "tables": [], "mismatched_cells": [], "header_mismatches": []}

    results: list[dict] = []
    max_tables = max(len(pdf_data), len(sf_data))
    for t_idx in range(max_tables):
        pdf_tbl = pdf_data[t_idx] if t_idx < len(pdf_data) else None
        sf_tbl = sf_data[t_idx] if t_idx < len(sf_data) else None
        results.append(_compare_single_table(pdf_tbl, sf_tbl, t_idx, dash_as_empty=dash_as_empty))

    all_matched = all(t["matched"] for t in results)
    count_match = len(pdf_data) == len(sf_data)
    any_deep = any(t.get("deep_matched_rows", 0) > 0 for t in results)
    if all_matched and count_match:
        status = MATCHED_NORMALIZED if any_deep else MATCH
    else:
        status = MISMATCH
    cells = [c for t in results for c in t["mismatched_cells"]]
    headers = [h for t in results for h in t["header_mismatches"]]
    return {"status": status, "matched": all_matched and count_match,
            "table_count_pdf": len(pdf_data), "table_count_sf": len(sf_data),
            "tables": results, "mismatched_cells": cells, "header_mismatches": headers}


def compare_table(pdf: list[Table] | list | None, sf: list[Table] | list | None, *,
                  by: str = "position", dash_as_empty: bool = True) -> dict:
    """Public entry: same as compare_table_lists; `by` is accepted for forwards
    compatibility (only positional matching is implemented in the core)."""
    return compare_table_lists(pdf, sf, dash_as_empty=dash_as_empty)


def _compare_single_table(pdf_tbl: list[list[str]] | None, sf_tbl: list[list[str]] | None,
                          table_index: int, *, dash_as_empty: bool) -> dict:
    if not pdf_tbl and not sf_tbl:
        return {"table": table_index, "matched": True, "status": MATCH,
                "row_count_pdf": 0, "row_count_sf": 0, "matched_rows": 0, "unmatched_rows": 0,
                "mismatched_cells": [], "header_mismatches": []}
    if not pdf_tbl or not sf_tbl:
        return {"table": table_index, "matched": False, "status": MISSING,
                "row_count_pdf": len(pdf_tbl or []) - 1, "row_count_sf": len(sf_tbl or []) - 1,
                "matched_rows": 0, "unmatched_rows": max(len(pdf_tbl or []), len(sf_tbl or [])),
                "mismatched_cells": [], "header_mismatches": []}

    pdf_headers = [str(c) for c in pdf_tbl[0]]
    sf_headers = [str(c) for c in sf_tbl[0]]
    pdf_rows = [[str(v) for v in row] for row in pdf_tbl[1:]]
    sf_rows = [[str(v) for v in row] for row in sf_tbl[1:]]

    n_cols = max(len(pdf_headers), len(sf_headers))
    header_mismatches = []
    for c_idx in range(n_cols):
        ph = pdf_headers[c_idx] if c_idx < len(pdf_headers) else ""
        sh = sf_headers[c_idx] if c_idx < len(sf_headers) else ""
        if _cell_pass(ph, sh, dash_as_empty) == "none":
            header_mismatches.append({"col_index": c_idx, "pdf_header": ph, "sf_header": sh})

    mismatched_cells: list[dict] = []
    matched_rows = unmatched_rows = deep_matched_rows = 0
    max_rows = max(len(pdf_rows), len(sf_rows))
    for r_idx in range(max_rows):
        pdf_row = pdf_rows[r_idx] if r_idx < len(pdf_rows) else []
        sf_row = sf_rows[r_idx] if r_idx < len(sf_rows) else []
        max_cols = max(len(pdf_row), len(sf_row), n_cols)
        row_mismatches: list[dict] = []
        row_deep = False
        for c_idx in range(max_cols):
            pdf_cell = pdf_row[c_idx] if c_idx < len(pdf_row) else ""
            sf_cell = sf_row[c_idx] if c_idx < len(sf_row) else ""
            passed = _cell_pass(pdf_cell, sf_cell, dash_as_empty)
            if passed == "basic" or passed == "deep":
                if passed == "deep":
                    row_deep = True
            else:
                col_label = pdf_headers[c_idx] if c_idx < len(pdf_headers) else str(c_idx)
                row_mismatches.append({"row": r_idx + 1, "col": col_label, "col_index": c_idx,
                                       "pdf_value": pdf_cell, "sf_value": sf_cell})
        if row_mismatches:
            unmatched_rows += 1
            mismatched_cells.extend(row_mismatches)
        else:
            matched_rows += 1
            if row_deep:
                deep_matched_rows += 1

    if unmatched_rows == 0 and not header_mismatches:
        status = MATCHED_NORMALIZED if deep_matched_rows > 0 else MATCH
    else:
        status = MISMATCH
    return {
        "table": table_index, "matched": unmatched_rows == 0 and not header_mismatches, "status": status,
        "row_count_pdf": len(pdf_rows), "row_count_sf": len(sf_rows),
        "matched_rows": matched_rows, "unmatched_rows": unmatched_rows,
        "deep_matched_rows": deep_matched_rows,
        "header_mismatches": header_mismatches, "mismatched_cells": mismatched_cells,
    }


def _cell_pass(pdf_val: str, sf_val: str, dash_as_empty: bool) -> str:
    """basic -> 'basic', deep -> 'deep', neither -> 'none' (two-pass legacy test)."""
    if basic(pdf_val) == basic(sf_val):
        return "basic"
    if deep(pdf_val, dash_as_empty=dash_as_empty) == deep(sf_val, dash_as_empty=dash_as_empty):
        return "deep"
    return "none"
