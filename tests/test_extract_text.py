"""Text extraction: y-threshold header/body split, page ranges, cleanup, table exclusion."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import pymupdf
from fakes.pdf_factory import paragraph_pages, table_pdf, text_pdf

from pdfreport.validate.extract import extract_text
from pdfreport.validate.profile import CleanupChain


@pytest.fixture(scope="module")
def simple_pdf(tmp_path_factory):
    return text_pdf(tmp_path_factory.mktemp("tx") / "simple.pdf",
                    header="Quarterly Report Header", body=["Body paragraph one.", "Body paragraph two."])


def test_body_extraction_drops_header_block(simple_pdf):
    text = extract_text(simple_pdf.read_bytes(), 1, 1, header_y_threshold=50, header_indc="body")
    assert "Quarterly Report Header" not in text
    assert "Body paragraph one" in text and "Body paragraph two" in text


def test_header_extraction_keeps_only_header(simple_pdf):
    text = extract_text(simple_pdf.read_bytes(), 1, 1, header_y_threshold=50, header_indc="header")
    assert "Quarterly Report Header" in text
    assert "Body paragraph" not in text


def test_page_range_bounds(tmp_path):
    pdf = paragraph_pages(tmp_path / "pages.pdf", [["Page one"], ["Page two"], ["Page three"]])
    text = extract_text(pdf.read_bytes(), 2, 2, header_y_threshold=None)
    assert "Page two" in text
    assert "Page one" not in text and "Page three" not in text


def test_empty_bytes_returns_empty():
    assert extract_text(b"") == ""


def test_cleanup_chain_and_page_of_tail(tmp_path):
    pdf = text_pdf(tmp_path / "clean.pdf", header=None, body=["a&nbsp;&nbsp;b", "Page 1 of 9"], footer="")
    chain = CleanupChain.compile([{"pattern": "&nbsp;", "replace": " "},
                                  {"pattern": "\\s{2,}", "replace": " "}], "test")
    text = extract_text(pdf.read_bytes(), 1, 1, header_y_threshold=None, cleanup=chain)
    assert "a b" in text
    assert "Page" not in text           # "Page X of Y" tail stripped
    assert "  " not in text             # collapsed spaces


def test_table_exclusion_drops_table_text(tmp_path):
    pdf = table_pdf(tmp_path / "tbl.pdf", [[["M", "V", "H"], ["A", "1.5", "z"]]])
    all_text = extract_text(pdf.read_bytes(), 1, 1, header_y_threshold=None)
    assert "A" in all_text              # table text present when not excluded
    excluded = extract_text(pdf.read_bytes(), 1, 1, header_y_threshold=None,
                            exclude_table_bboxes=True, expected_headers=[["m", "v", "h"]])
    assert "A" not in excluded


def test_ignore_bands_drop_a_running_header_item_between_heading_and_body(tmp_path):
    # lines land at pymupdf y0 ~ 9 (header), 79, 99: the band drops only the one in the middle
    pdf = text_pdf(tmp_path / "bands.pdf", header="Running header", body=["Heading row", "Header item", "Body row"], footer="")
    plain = extract_text(pdf.read_bytes(), 1, 1)
    assert "Header item" in plain and "Running header" in plain
    banded = extract_text(pdf.read_bytes(), 1, 1, ignore_bands=((95.0, 105.0),))
    assert "Header item" not in banded and "Heading row" in banded and "Body row" in banded
