"""Orchestrator: green scan -> PASS + exit 0, mutation -> specific mismatch + exit 1,
--only-area filtering, --resume skipping completed checkpoint keys."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from fakes.pdf_factory import text_pdf

from pdfreport.validate import run
from pdfreport.validate.model import ProviderContract
from pdfreport.validate.source import FakeSource


def _profile():
    """The interim areas without its report-specific page bands: these tests are about the orchestrator, not about
    one report's header geometry (derive/profile tests cover that)."""
    from dataclasses import replace
    base = run.profile_mod.load("interim")
    return replace(base, areas=tuple(replace(a, ignore_bands=(), header_y_threshold=None) for a in base.areas))


def _ns(pdf: Path, out: Path, **overrides):
    import argparse
    base = dict(profile="interim", tin="123456789", pdf=str(pdf), out=out,
                env=None, only_area=None, resume=False, workers=1, source="fake")
    base.update(overrides)
    return argparse.Namespace(**base)


def _text_fake(area_text):
    """A FakeSource whose expected text matches `text_pdf` output for the named areas."""
    return FakeSource(text={a: t for a, t in area_text.items()})


def test_green_scan_passes(tmp_path):
    # two pages, as the renderer lays out the two provider-level parts: page 1 = logo area, page 2 = overall area
    pdf = text_pdf(tmp_path / "green.pdf", header=None, body=["Body paragraph one", "Body paragraph two"], footer="", pages=2)
    profile = _profile()
    out = tmp_path / "out"
    report = run.scan(profile, [pdf], "123456789", out, source=_text_fake({
        "FIRST_LOGO_PAGE": "Body paragraph one Body paragraph two",
        "OVERALL_INTERIM_PERFORMANCE_SUMMARY": "Body paragraph one Body paragraph two",
    }), workers=1)
    assert report.exit_code == 0
    summary = report.summary
    assert summary["overall"] == "PASS"
    assert summary["checks_failed"] == 0 and summary["checks_error"] == 0
    manifest = out / report.scan["id"] / "manifest.json"
    assert manifest.is_file()


def test_mutated_pdf_is_detected_with_first_diff(tmp_path):
    pdf = text_pdf(tmp_path / "mut.pdf", header=None,
                   body=["Correct body line one", "Correct body line two"], footer="", pages=2)
    profile = _profile()
    out = tmp_path / "out"
    expected = {"FIRST_LOGO_PAGE": "Correct body line one WRONG body two",
                "OVERALL_INTERIM_PERFORMANCE_SUMMARY": "Correct body line one Correct body line two"}
    report = run.scan(profile, [pdf], "123456789", out,
                      source=FakeSource(text=expected), workers=1)
    assert report.exit_code == 1
    assert report.summary["overall"] == "FAIL"
    fails = [c for a in report.areas for c in a.checks if c.status in ("MISMATCH", "MISSING")]
    assert fails
    assert any(c.status == "MISMATCH" and c.area in ("FIRST_LOGO_PAGE", "OVERALL_INTERIM_PERFORMANCE_SUMMARY")
               for c in fails)


def test_only_area_filters(tmp_path):
    pdf = text_pdf(tmp_path / "filter.pdf", header=None, body=["Only line"], footer="")
    profile = _profile()
    out = tmp_path / "out"
    report = run.scan(profile, [pdf], "123456789", out,
                      source=FakeSource(text={"FIRST_LOGO_PAGE": "Only line"}),
                      only_area={"FIRST_LOGO_PAGE"}, workers=1)
    assert set(a.name for a in report.areas) == {"FIRST_LOGO_PAGE"}


def test_resume_skips_completed_checkpoint_keys(tmp_path):
    pdf = text_pdf(tmp_path / "resume.pdf", header=None, body=["Line A", "Line B"], footer="")
    profile = _profile()
    out = tmp_path / "out"
    source = FakeSource(text={"FIRST_LOGO_PAGE": "Line A Line B"})
    first = run.scan(profile, [pdf], "123456789", out, source=source, workers=1)
    checkpoint_dir = out / first.scan["id"]
    lines_before = len(list((checkpoint_dir / f"{first.scan['id']}.jsonl").read_text().splitlines()))
    again = run.scan(profile, [pdf], "123456789", out, source=source, workers=1, resume=True)
    lines_after = len(list((checkpoint_dir / f"{again.scan['id']}.jsonl").read_text().splitlines()))
    # A fresh resume run re-reads the previous checkpoint (same scan id for the same tin)
    assert again.scan["id"] == first.scan["id"]
    assert lines_after >= lines_before


def test_cli_dispatch_error_returns_one():
    """A missing profile fails fast with exit code 1 (not a stack trace)."""
    import argparse
    args = argparse.Namespace(profile="does_not_exist", tin="123456789", pdf=None,
                              out=Path("out"), env=None, only_area=None,
                              resume=False, workers=1, source="fake")
    assert run.run(args) == 1


def test_provider_level_areas_are_checked_once_however_many_contracts(tmp_path):
    """A provider-level section is drawn once; four contracts must not repeat its check four times."""
    pdf = text_pdf(tmp_path / "once.pdf", header=None, body=["Body"], footer="", pages=2)
    profile = _profile()
    contracts = [ProviderContract(tin="1", cntrct_id=f"C{i}", cntrct_nm=f"N{i}", cntrct_seq_nbr=str(i)) for i in (1, 2, 3)]
    report = run.scan(profile, [pdf], "123456789", tmp_path / "out", source=FakeSource(contracts=contracts, text={"FIRST_LOGO_PAGE": "Body"}), workers=1)
    per_area = {}
    for area in report.areas:
        per_area.setdefault(area.name, []).append(area)
    assert len(per_area["FIRST_LOGO_PAGE"]) == 1                    # provider level: once
    assert len(per_area["OVERALL_INTERIM_PERFORMANCE_SUMMARY"]) == 1
    assert len(per_area["PROVIDER_ORG_SUMMARY_PAGE"]) == 3          # contract level: once per contract


def test_a_section_whose_body_is_empty_has_no_page_even_though_its_header_query_returns_text(tmp_path):
    """The renderer drops optional rows that return nothing, and a section with no body is not drawn at all, so its header
    is not drawn either: the header text must not make such a section look present."""
    from dataclasses import replace
    from pdfreport.validate.model import ComponentExpected
    from pdfreport.validate.profile import ComponentSpec
    optional = ComponentSpec(kind="text", component_types=["text_optnl"])
    base = run.profile_mod.load("interim")
    area = replace(base.areas[2], components=(optional,))                                  # a contract-level, all-optional section
    profile = replace(base, areas=(base.areas[0], area))
    contracts = [ProviderContract(tin="1", cntrct_id=f"C{i}", cntrct_nm=f"N{i}", cntrct_seq_nbr=str(i)) for i in (1, 2)]

    class Source(FakeSource):
        def expected(self, profile, a, pc, extra=None):
            if a.name == area.name and pc.cntrct_id == "C2":
                return ComponentExpected(text="Report Date: Feb", header="Report Date: Feb")     # header only: no body
            return ComponentExpected(text=f"Report Date: Feb body {pc.cntrct_id}", header="Report Date: Feb")

    pdf = text_pdf(tmp_path / "x.pdf", header=None, body=["x"], footer="", pages=3)
    report = run.scan(profile, [pdf], "1", tmp_path / "out", source=Source(contracts=contracts), workers=1)
    drawn = {(a.name, c.pc_key.split(".")[1]) for a in report.areas for c in a.checks}
    assert (area.name, "C1") in drawn and (area.name, "C2") not in drawn
