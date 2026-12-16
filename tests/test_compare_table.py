"""compare_table: positional two-pass cell comparison, per-cell mismatches."""
from pdfreport.validate.compare import compare_table
from pdfreport.validate.model import MATCH, MATCHED_NORMALIZED, MISMATCH, MISSING, NO_DATA, Table


def _tbl(rows):
    return [Table.from_sub_list(rows)]


def test_equal_tables_match():
    out = compare_table(_tbl([["M", "V"], ["A", "1.5"], ["B", "2.5"]]),
                        _tbl([["M", "V"], ["A", "1.5"], ["B", "2.5"]]))
    assert out["status"] == MATCH
    assert out["matched"] is True
    assert out["mismatched_cells"] == []


def test_header_case_and_space_variants_match():
    out = compare_table(_tbl([["Measure Name", "Value"], ["A", "1.5"]]),
                        _tbl([["measure name", "value"], ["A", "1.5"]]))
    assert out["matched"] is True


def test_deep_match_reports_matched_normalized():
    # Numeric precision folded by the deep pass -> MATCHED_NORMALIZED.
    out = compare_table(_tbl([["M", "V"], ["A", "93.70"]]),
                        _tbl([["M", "V"], ["A", "93.7"]]))
    assert out["status"] == MATCHED_NORMALIZED
    assert out["matched"] is True


def test_cell_mismatch_is_reported_with_column_label():
    out = compare_table(_tbl([["M", "V"], ["A", "1.5"], ["B", "2.5"]]),
                        _tbl([["M", "V"], ["A", "1.5"], ["B", "9.9"]]))
    assert out["status"] == MISMATCH
    cells = out["mismatched_cells"]
    assert len(cells) == 1
    assert cells[0]["row"] == 2          # data row 2 (1-based, header excluded)
    assert cells[0]["col"] == "V"
    assert cells[0]["pdf_value"] == "2.5" and cells[0]["sf_value"] == "9.9"


def test_missing_row_is_unmatched():
    out = compare_table(_tbl([["M", "V"], ["A", "1.5"]]),
                        _tbl([["M", "V"], ["A", "1.5"], ["B", "2.5"]]))
    assert out["status"] == MISMATCH
    assert out["table_count_pdf"] == 1 and out["table_count_sf"] == 1
    assert out["tables"][0]["unmatched_rows"] == 1


def test_table_count_mismatch_is_failure():
    out = compare_table(_tbl([["M", "V"], ["A", "1.5"]]), [])
    assert out["status"] == MISSING
    assert out["matched"] is False


def test_header_mismatch_is_reported():
    out = compare_table(_tbl([["M", "V"], ["A", "1.5"]]),
                        _tbl([["M", "X"], ["A", "1.5"]]))
    assert out["status"] == MISMATCH
    assert out["header_mismatches"][0]["pdf_header"] == "V"
    assert out["header_mismatches"][0]["sf_header"] == "X"


def test_dash_cell_matches_empty_when_dash_as_empty():
    out = compare_table(_tbl([["M", "V"], ["A", "-"]]),
                        _tbl([["M", "V"], ["A", ""]]),
                        dash_as_empty=True)
    assert out["matched"] is True


def test_none_sides_are_no_data():
    out = compare_table(None, None)
    assert out["status"] == NO_DATA
