"""Table extraction: header-set matching, empty-column removal, cross-page merge."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from fakes.pdf_factory import table_pdf

from pdfreport.validate.extract import extract_tables


def test_single_table_matches_expected_headers(tmp_path):
    pdf = table_pdf(tmp_path / "one.pdf", [[["M", "V"], ["A", "1.5"], ["B", "2.5"]]])
    tables = extract_tables(pdf.read_bytes(), 1, 1, expected_headers=[["M", "V"]])
    assert len(tables) == 1
    assert tables[0].headers == ["M", "V"]
    assert tables[0].rows == [["A", "1.5"], ["B", "2.5"]]


def test_headers_match_order_free_and_case_insensitive(tmp_path):
    pdf = table_pdf(tmp_path / "two.pdf", [[["value", "MEASURE"], ["1.5", "A"], ["2.5", "B"]]])
    tables = extract_tables(pdf.read_bytes(), 1, 1, expected_headers=[["measure", "value"]])
    assert len(tables) == 1
    assert tables[0].rows == [["1.5", "A"], ["2.5", "B"]]


def test_multiple_tables_are_kept_in_order(tmp_path):
    pdf = table_pdf(tmp_path / "multi.pdf", [
        [["M", "V"], ["A", "1.5"], ["B", "2.5"]],
        [["Q", "R"], ["x", "y"], ["z", "w"]],
    ])
    tables = extract_tables(pdf.read_bytes(), 1, 2,
                            expected_headers=[["M", "V"], ["Q", "R"]])
    assert len(tables) == 2
    assert tables[0].headers == ["M", "V"]
    assert tables[1].headers == ["Q", "R"]


def test_empty_column_with_no_data_is_dropped(tmp_path):
    pdf = table_pdf(tmp_path / "empty_col.pdf", [[["M", "", "V"], ["A", "", "1.5"], ["B", "", "2.5"]]])
    tables = extract_tables(pdf.read_bytes(), 1, 1,
                            expected_headers=[["M", "V"]])
    assert len(tables) == 1
    assert tables[0].headers == ["M", "V"]
    assert tables[0].rows == [["A", "1.5"], ["B", "2.5"]]


def test_identical_tables_across_pages_merge(tmp_path):
    pdf = table_pdf(tmp_path / "merge.pdf", [
        [["M", "V"], ["A", "1.5"], ["B", "2.5"]],
        [["M", "V"], ["C", "3.5"], ["D", "4.5"]],
    ])
    tables = extract_tables(pdf.read_bytes(), 1, 2, expected_headers=[["M", "V"]])
    assert len(tables) == 1
    assert tables[0].rows == [["A", "1.5"], ["B", "2.5"], ["C", "3.5"], ["D", "4.5"]]


def test_no_expected_headers_returns_empty():
    assert extract_tables(b"", 1, 1) == []


def test_fully_blank_rows_are_layout_artifacts_not_data():
    from pdfreport.validate.extract.table import _drop_empty_rows
    assert _drop_empty_rows([["M", "V"], ["", " "], ["A", "1"], [None, ""]]) == [["M", "V"], ["A", "1"]]
    assert _drop_empty_rows([["", ""]]) == [["", ""]]            # the header row always stays


def test_a_page_of_stacked_tables_is_split_at_every_embedded_header():
    """pymupdf returns tables stacked one under another as ONE table; nine of them must come back as nine."""
    from pdfreport.validate.extract.table import _embedded_header_split
    labels = [[f"Wave {n}", "Acceptable", "Commendable"] for n in range(1, 5)]
    merged = [labels[0], ["Asthma", "$1", "$2"], ["Back", "$3", "$4"], labels[1], ["Cabg", "$5", "$6"], labels[2], ["Hip", "$7", "$8"],
              ["Knee", "$9", "$10"], labels[3], ["Pci", "$11", "$12"]]
    parts = _embedded_header_split(merged, labels, [h.lower() for h in labels[0]])
    assert [p[0][0] for p in parts] == ["Wave 1", "Wave 2", "Wave 3", "Wave 4"]
    assert [len(p) - 1 for p in parts] == [2, 1, 2, 1]                     # data rows each keeps
    assert sum(len(p) for p in parts) == len(merged)                       # nothing lost, nothing duplicated


def test_a_header_repeated_across_a_page_break_is_not_a_new_table():
    from pdfreport.validate.extract.table import _embedded_header_split
    labels = [["Wave 1", "A"], ["Wave 2", "A"]]
    same = [labels[0], ["x", "1"], labels[0], ["y", "2"]]                  # the same header again: one table
    assert len(_embedded_header_split(same, labels, ["wave 1", "a"])) == 1
    assert _embedded_header_split([labels[0], ["x", "1"]], labels, ["wave 1", "a"]) == [[labels[0], ["x", "1"]]]
