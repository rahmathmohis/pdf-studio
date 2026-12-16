"""Template filters (run parameters) live in the report row's FF_QF_NM JSON, so the legacy table stays the one source."""
import json

import pytest

from pdfreport import templates
from pdfreport.errors import RowError


def _def(params):
    return templates.ReportDef("t", "T", "{tin}.pdf", "SELECT 1", (templates.Part("PDF_X", "provider"),), None, "", "", params)


def test_params_survive_a_round_trip_through_the_header_row():
    p = templates.Param("report_month", "Report month", "SELECT DISTINCT d FROM x", "run", True, "")
    q = templates.Param("contract", "Contract", "SELECT id, nm FROM y WHERE t = '{temp_prov_tin}'", "provider", False, "ALL")
    rows = templates.to_rows(_def((p, q)))
    header = next(r for r in rows if r["CMPNT_TYPE"] == "report")
    assert json.loads(header["FF_QF_NM"])["params"][1]["level"] == "provider"
    assert templates.parse(rows).params == (p, q)


def test_a_template_without_filters_stores_no_params_key():
    rows = templates.to_rows(_def(()))
    assert "params" not in json.loads(rows[0]["FF_QF_NM"])


@pytest.mark.parametrize("bad", [
    [{"name": "Bad Name", "sql": "SELECT 1"}],
    [{"name": "ok_name", "sql": ""}],
    [{"name": "ok_name", "sql": "SELECT 1", "level": "galaxy"}],
    [{"name": "db_name", "sql": "SELECT 1"}],
    [{"name": "a1", "sql": "SELECT 1"}, {"name": "a1", "sql": "SELECT 2"}],
])
def test_bad_filters_are_refused_with_a_reason(bad):
    with pytest.raises(RowError):
        templates.parse_params(bad, "template T")


def test_the_interim_template_filters_like_the_legacy_driver():
    """TIN is the provider picked; the two dates are optional filters, blank = the legacy report-date rule / any run."""
    import tomllib
    from pathlib import Path
    from pdfreport.data.template import compile_template
    from pdfreport.designer import validate
    raw = tomllib.loads((Path(__file__).parents[1] / "data/metadata/templates.toml").read_text(encoding="utf-8"))["template"]
    t = next(x for x in raw if x["name"] == "interim")
    params = templates.parse_params(t.get("params"), "interim")
    assert [(p.name, p.required) for p in params] == [("msrmnt_prd_strt_dt", False), ("run_prd_end_dt", False)]
    allowed = set(validate.VALUES) | {p.name for p in params}
    sql = t["provider_sql"]
    for needed in ("VB_DX_EOC_CNFG_QTRLY", "EXTRCT_VAL = 'Y'", "TRMNTN_DT = '8888-12-31'", "EOC_AUDT_DT_QTRLY", "EPSD_INFRMTNL_IND) = 'N'"):
        assert needed in sql
    compiled = compile_template(sql, "DB", allowed)
    assert set(compiled.names) == {"temp_prov_tin", "msrmnt_prd_strt_dt", "run_prd_end_dt"}
    for p in params:
        compile_template(p.sql, "DB", allowed)
