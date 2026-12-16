"""compare_text: basic/deep normalization, first_diff offsets, NO_DATA/MISSING."""
import pytest

from pdfreport.validate.compare import compare_text
from pdfreport.validate.model import MATCH, MATCHED_NORMALIZED, MISMATCH, MISSING, NO_DATA


def test_equal_after_basic_normalisation_matches():
    out = compare_text("  Hello   World ", "hello world")
    assert out["status"] == MATCH
    assert out["matched"] is True
    assert out["first_diff"] is None


def test_equal_after_deep_normalisation_is_matched_normalized():
    # Deep pass folds numeric precision (93.70 == 93.7) — legacy MATCHED_PHASE2.
    out = compare_text("93.70", "93.7")
    assert out["status"] == MATCHED_NORMALIZED
    assert out["matched"] is True


def test_dash_variants_match_when_dash_as_empty():
    # A lone dash in a cell is an empty cell on the PDF side (dash_as_empty).
    out = compare_text("-", "", dash_as_empty=True)
    assert out["status"] == MATCHED_NORMALIZED


def test_differing_text_is_mismatch_with_first_diff():
    out = compare_text("The quick brown fox", "The quick blue fox")
    assert out["status"] == MISMATCH
    assert out["matched"] is False
    fd = out["first_diff"]
    assert fd is not None
    assert fd["offset"] > 0                 # some position inside the strings
    assert "brown" in fd["pdf_snippet"] and "blue" in fd["sf_snippet"]


def test_first_diff_reports_tail_extension():
    out = compare_text("same prefix", "same prefix and more")
    assert out["status"] == MISMATCH
    assert out["first_diff"]["offset"] == len("same prefix")


def test_both_empty_is_no_data():
    out = compare_text("", None)
    assert out["status"] == NO_DATA
    assert out["first_diff"] is None


def test_exactly_one_empty_is_missing():
    out = compare_text("", "expected body")
    assert out["status"] == MISSING
    assert out["matched"] is False
    assert out["sf_len"] == len("expected body")


def test_html_is_stripped_before_comparison():
    out = compare_text("<b>Alpha</b> <br/>beta", "Alpha beta")
    assert out["status"] == MATCH
