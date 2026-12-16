import pytest

from pdfreport import templates
from pdfreport.designer import catalog
from pdfreport.errors import RowError
from pdfreport.metadata.repository import MemoryRepository
from pdfreport.templates import Footer, Part, ReportDef


def sample(**kw):
    base = dict(name="interim", title="Interim", file_name="{provider}_{tin}.pdf", provider_sql="SELECT 1",
                parts=(Part("PDF_LOGO_PAGE", "provider"), Part("EOC_PAGE", "contract")),
                footer=Footer("Page {actual_page_number} of {total_pages}", 258, 10, "calibri", 8, "#000000", frozenset({0})),
                description="d", category="Performance")
    base.update(kw)
    return ReportDef(**base)


def test_round_trip_through_rows():
    d = sample()
    rows = templates.to_rows(d)
    assert {r["PDF_SUB_AREA_NM"] for r in rows} == {"RPT_INTERIM"}
    assert all(set(r) == set(rows[0]) for r in rows)       # every row carries every column
    assert templates.parse(rows) == d


def test_parts_keep_their_order():
    d = sample(parts=(Part("B", "provider"), Part("A", "contract"), Part("C", "provider")))
    rows = list(reversed(templates.to_rows(d)))
    assert [p.sub_area for p in templates.parse(rows).parts] == ["B", "A", "C"]


@pytest.mark.parametrize("damage", ["no_header", "no_parts", "bad_per", "no_sql"])
def test_broken_templates_say_what_is_wrong(damage):
    rows = templates.to_rows(sample())
    if damage == "no_header":
        rows = rows[1:]
    elif damage == "no_parts":
        rows = rows[:1]
    elif damage == "bad_per":
        rows[1]["ALGNMNT"] = "page"
    else:
        rows[0]["QRY_TXT"] = ""
    with pytest.raises(RowError):
        templates.parse(rows)


def test_memory_repository_lists_only_active_templates():
    rows = [{**r, "EDL_SOR_CD": "PST_ACTV"} for r in templates.to_rows(sample())]
    rows += [{**r, "PDF_SUB_AREA_NM": "RPT_OLD", "EDL_SOR_CD": "PST_PREV"} for r in templates.to_rows(sample())]
    assert list(MemoryRepository(rows).templates()) == ["RPT_INTERIM"]


def test_catalog_helpers():
    assert catalog.is_informational(sample(provider_sql="... UPPER(EPSD_INFRMTNL_IND) = 'Y' ..."))
    assert not catalog.is_informational(sample(provider_sql="... UPPER(EPSD_INFRMTNL_IND) = 'N' ..."))
    provs = [{"tin": "1", "interim": True, "informational": False}, {"tin": "2", "interim": False, "informational": True}]
    assert catalog.sample_tin(sample(provider_sql="EPSD_INFRMTNL_IND = 'Y'"), provs) == "2"
    assert catalog.sample_tin(sample(), provs) == "1"
    assert catalog.etag([{"a": 1}]) != catalog.etag([{"a": 2}])
