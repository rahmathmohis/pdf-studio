"""Status semantics and CheckResult / ScanReport (de)serialisation round trips."""
import pytest

from pdfreport.validate.model import (ERROR, MATCH, MATCHED_NORMALIZED, MISMATCH, MISSING, NO_DATA, PASS_STATUSES,
                                      SKIPPED, FAIL_STATUSES, SKIP_STATUSES, AreaResult, CheckResult,
                                      ComponentExpected, ScanReport, Table)


def test_status_vocabulary_is_stable():
    assert sorted(ALL()) == ["ERROR", "MATCH", "MATCHED_NORMALIZED", "MISMATCH", "MISSING", "NO_DATA", "SKIPPED"]


def ALL():
    return (MATCH, MATCHED_NORMALIZED, MISMATCH, MISSING, NO_DATA, SKIPPED, ERROR)


@pytest.mark.parametrize("status", [MATCH, MATCHED_NORMALIZED])
def test_pass_statuses(status):
    assert status in PASS_STATUSES


@pytest.mark.parametrize("status", [MISMATCH, MISSING])
def test_fail_statuses(status):
    assert status in FAIL_STATUSES


@pytest.mark.parametrize("status", [NO_DATA, SKIPPED])
def test_skip_statuses(status):
    assert status in SKIP_STATUSES


def test_check_result_round_trip():
    original = CheckResult(area="QUALITY_METRICS_SECTION", pc_key="123456789.C1.2025-01-01", kind="tables",
                           status=MISMATCH, matched=False, expected={"tables": 1, "rows": 2},
                           extracted={"tables": 1, "rows": 2},
                           mismatched_cells=[{"table": 0, "row": 2, "col": "Value", "pdf_value": "1.5",
                                              "sf_value": "1.50"}],
                           header_mismatches=[{"col_index": 1, "pdf_header": "V", "sf_header": "Value"}],
                           first_diff=None, elapsed_ms=12, error=None)
    assert CheckResult.from_dict(original.to_dict()) == original


def test_check_result_from_compare_counts_expected_extracted():
    expected = ComponentExpected(text="hello")
    extracted = ComponentExpected(text="hello")
    result = CheckResult.from_compare("A", "k", "text", MATCH, expected=expected, extracted=extracted)
    assert result.matched is True and result.expected == {"len": 5} and result.extracted == {"len": 5}


def test_error_result_is_never_matched():
    result = CheckResult.from_compare("A", "k", "text", ERROR, error="boom")
    assert result.matched is False


def test_area_result_status_rollup():
    area = AreaResult(name="X", level="contract", pages=[2],
                      checks=[CheckResult(area="X", pc_key="k", kind="text", status=MATCH, matched=True)])
    assert area.status() == MATCH
    area.checks.append(CheckResult(area="X", pc_key="k", kind="tables", status=MISMATCH))
    assert area.status() == MISMATCH
    area.checks.append(CheckResult(area="X", pc_key="k", kind="tables", status=ERROR))
    assert area.status() == ERROR


def test_scan_report_summary_and_round_trip(tmp_path):
    checks = [CheckResult.from_compare("A", "k1", "text", MATCH, expected=ComponentExpected(text="x"),
                                       extracted=ComponentExpected(text="x")),
              CheckResult.from_compare("A", "k2", "tables", MISMATCH,
                                       expected=ComponentExpected(tables=[Table.from_sub_list([["a"], ["1"]])]),
                                       extracted=ComponentExpected(tables=[Table.from_sub_list([["a"], ["2"]])])),
              CheckResult.from_compare("B", "k1", "text", NO_DATA),
              CheckResult.from_compare("C", "k1", "text", ERROR, error="boom")]
    report = ScanReport(scan={"id": "v_t", "profile": "interim", "tin": "123456789"},
                        audit={"load_dtm": "x", "rpt_dt": "y"},
                        areas=[AreaResult("A", "provider", [1], checks[:2]),
                               AreaResult("B", "contract", [2], checks[2:3]),
                               AreaResult("C", "contract", [], checks[3:])])
    assert report.summary["checks_total"] == 4
    assert report.summary["checks_passed"] == 1
    assert report.summary["checks_failed"] == 1
    assert report.summary["checks_error"] == 1
    assert report.summary["checks_skipped"] == 1
    assert report.summary["overall"] == "FAIL"
    assert report.exit_code == 1

    again = ScanReport.from_dict(report.to_dict())
    assert again.summary == report.summary
    assert again.areas[1].checks[0].status == NO_DATA
    assert again.areas[2].checks[0].error == "boom"


def test_table_sub_list_round_trip():
    t = Table.from_sub_list([["Measure", "Value"], ["A", "1.5"]])
    assert t.headers == ["Measure", "Value"] and t.rows == [["A", "1.5"]]
    assert t.sub_list() == [["Measure", "Value"], ["A", "1.5"]]
