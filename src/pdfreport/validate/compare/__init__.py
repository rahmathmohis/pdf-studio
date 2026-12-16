"""Structured comparison: normalize -> compare_text / compare_table.

Both comparators return plain objects/dicts carrying *where* things differ
(first_diff, mismatched_cells, header_mismatches) with no MD5 phase gymnastics and no
OCR heuristics; status names stay compatible with the legacy vocabulary (§7.2).
"""
from pdfreport.validate.compare.normalize import basic, deep
from pdfreport.validate.compare.table import compare_table, compare_table_lists
from pdfreport.validate.compare.text import compare_text

__all__ = ["basic", "deep", "compare_table", "compare_table_lists", "compare_text"]
