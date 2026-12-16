"""Which pages belong to which area: pages follow the template's parts in order; a provider part is drawn once, a contract
part once per contract; the contract's heading is a check on that, not the way pages are found."""
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pymupdf
from fakes.pdf_factory import contract_pdf, text_pdf

from pdfreport.validate.extract.pages import header_text, names_contract, parts, resolve_layout, resolve_pages
from pdfreport.validate.model import AreaPageRange, ProviderContract
from pdfreport.validate.profile import AreaSpec, ComponentSpec, load

CONTRACTS = [{"cntrct_seq_nbr": 1, "cntrct_nm": "Asthma acute exacerbation", "cntrct_id": "C1"},
             {"cntrct_seq_nbr": 2, "cntrct_nm": "Back/Neck Pain", "cntrct_id": "C2"}]


def _pc(spec) -> ProviderContract:
    return ProviderContract(tin="1", cntrct_id=spec["cntrct_id"], cntrct_nm=spec["cntrct_nm"], cntrct_seq_nbr=str(spec["cntrct_seq_nbr"]))


def _area(name, level, sub_area="", extra=0):
    return AreaSpec(name=name, level=level, indicator="text", sub_area=sub_area, extra_pages=extra, components=(ComponentSpec(kind="text"),))


def _profile(*areas):
    return replace(load("interim"), areas=tuple(areas))


def _pdf(tmp_path, pages):
    """A PDF of `pages` blank-ish pages; contract pages carry the heading in the header band."""
    out = pymupdf.open()
    for n, kind in enumerate(pages):
        is_contract = kind in ("c1", "c2")                                  # "cover" and "chart" are plain pages
        one = contract_pdf(tmp_path / f"p{n}.pdf", [CONTRACTS[int(kind[1:]) - 1]] if is_contract else [], first_line=kind)
        with pymupdf.open(one) as src:
            at = 1 if is_contract else 0
            out.insert_pdf(src, from_page=at, to_page=at)
    return out


def test_header_text_reads_only_the_top_band(tmp_path):
    pdf = contract_pdf(tmp_path / "c.pdf", CONTRACTS[:1])
    with pymupdf.open(pdf) as doc:
        assert "[1. Asthma acute exacerbation]" in header_text(doc[1])
        assert "body text" not in header_text(doc[1])


def test_areas_group_into_the_template_parts_in_order():
    profile = _profile(_area("A", "provider", "P1"), _area("B", "provider", "P1"), _area("C", "contract", "P2"), _area("D", "provider", "P3"))
    assert [[a.name for a in g] for g in parts(profile)] == [["A", "B"], ["C"], ["D"]]
    hand = _profile(_area("A", "provider"), _area("B", "provider"), _area("C", "contract"))          # no sub_area: grouped by level
    assert [[a.name for a in g] for g in parts(hand)] == [["A", "B"], ["C"]]


def test_pages_follow_the_parts_provider_once_then_each_contract(tmp_path):
    # page 1 logo, page 2 overall, then 2 pages per contract: summary, detail
    profile = _profile(_area("LOGO", "provider", "P1"), _area("OVERALL", "provider", "P2"),
                       _area("SUMMARY", "contract", "P3"), _area("DETAIL", "contract", "P3"))
    doc = _pdf(tmp_path, ["logo", "overall", "c1", "c1", "c2", "c2"])
    with doc:
        layout = resolve_layout(doc, profile, [_pc(c) for c in CONTRACTS])
    one, two = (layout[_pc(c).key()] for c in CONTRACTS)
    assert one["LOGO"].pages() == two["LOGO"].pages() == [1]                 # a provider area is the same for every contract
    assert one["OVERALL"].pages() == [2]
    assert (one["SUMMARY"].pages(), one["DETAIL"].pages()) == ([3], [4])
    assert (two["SUMMARY"].pages(), two["DETAIL"].pages()) == ([5], [6])


def test_interleaved_parts_are_laid_out_in_template_order(tmp_path):
    """provider, contract, provider: the second provider part comes AFTER all the contracts, not before them."""
    profile = _profile(_area("COVER", "provider", "P1"), _area("BODY", "contract", "P2"), _area("APPENDIX", "provider", "P3"))
    doc = _pdf(tmp_path, ["cover", "c1", "c2", "appendix"])
    with doc:
        layout = resolve_layout(doc, profile, [_pc(c) for c in CONTRACTS])
    first = layout[_pc(CONTRACTS[0]).key()]
    assert (first["COVER"].pages(), first["BODY"].pages(), first["APPENDIX"].pages()) == ([1], [2], [4])
    assert layout[_pc(CONTRACTS[1]).key()]["BODY"].pages() == [3]


def test_extra_pages_widen_an_area_and_push_the_next_one(tmp_path):
    profile = _profile(_area("WIDE", "contract", "P", extra=1), _area("NEXT", "contract", "P"))
    doc = _pdf(tmp_path, ["c1", "c1", "c1"])
    with doc:
        got = resolve_pages(doc, profile, _pc(CONTRACTS[0]))
    assert got["WIDE"].pages() == [1, 2] and got["NEXT"].pages() == [3]


def test_pages_past_the_end_of_the_file_are_empty_not_invented(tmp_path):
    profile = _profile(_area("ONLY", "contract", "P"), _area("MORE", "contract", "P"))
    doc = _pdf(tmp_path, ["c1"])
    with doc:
        got = resolve_pages(doc, profile, _pc(CONTRACTS[0]))
    assert got["ONLY"].pages() == [1] and got["MORE"].pages() == []


def test_the_contract_heading_checks_the_layout(tmp_path):
    profile = _profile(_area("BODY", "contract", "P"))
    doc = _pdf(tmp_path, ["c1", "c2"])
    provider_only = _profile(_area("COVER", "provider", "P"))
    with doc:
        right = resolve_pages(doc, profile, _pc(CONTRACTS[0]))
        assert names_contract(doc, profile, _pc(CONTRACTS[0]), right) is True
        wrong = {"BODY": AreaPageRange("BODY", "contract", 2, 2)}            # a layout that put contract 1 on contract 2's page
        assert names_contract(doc, profile, _pc(CONTRACTS[0]), wrong) is False
        assert names_contract(doc, provider_only, _pc(CONTRACTS[0]), {}) is None            # nothing to check


def test_empty_range_has_no_pages():
    assert AreaPageRange("A", "contract", 0, 0).pages() == []


def test_a_section_with_nothing_to_draw_for_a_contract_has_no_page(tmp_path):
    """Optional rows whose queries return nothing are dropped by the renderer: contract 2 has no INTRO page, so its
    pages start one earlier and every later page shifts with it."""
    profile = _profile(_area("INTRO", "contract", "P"), _area("BODY", "contract", "P"))
    doc = _pdf(tmp_path, ["c1", "c1", "c2"])                     # contract 1: INTRO + BODY; contract 2: BODY only
    contracts = [_pc(c) for c in CONTRACTS]
    with doc:
        layout = resolve_layout(doc, profile, contracts, lambda pc, area: not (pc.cntrct_id == "C2" and area.name == "INTRO"))
    one, two = (layout[pc.key()] for pc in contracts)
    assert (one["INTRO"].pages(), one["BODY"].pages()) == ([1], [2])
    assert (two["INTRO"].pages(), two["BODY"].pages()) == ([], [3])


def test_the_heading_is_only_enforced_where_the_report_uses_the_convention(tmp_path):
    from pdfreport.validate.extract.pages import convention_used
    profile = _profile(_area("BODY", "contract", "P"))
    contracts = [_pc(c) for c in CONTRACTS]
    named = _pdf(tmp_path, ["c1", "c2"])
    with named:
        assert convention_used(named, profile, contracts) is True
    plain = pymupdf.open()
    plain.new_page().insert_text((60, 300), "No heading anywhere")
    with plain:
        assert convention_used(plain, profile, contracts) is False
