"""Offline checks of the informational seed: the numbers the informational pages query, without a database."""
from pathlib import Path

import pytest

from pdfreport.seed import build, spec

PATH = Path(__file__).resolve().parents[1] / "data" / "seed" / "informational.toml"


def half_up(x: float) -> int:
    return int(x + 0.5)


def percentile(values, q):
    v = sorted(values)
    pos = q * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


@pytest.fixture(scope="module")
def seeded():
    s = spec.load(PATH)
    return s, build.build(s)


def test_every_row_is_informational(seeded):
    _, data = seeded
    for table in (build.LVL, build.SMRY, build.CARE):
        assert data[table] and {r["EPSD_INFRMTNL_IND"] for r in data[table]} == {"Y"}, table
    assert not data[build.HIST] and not data[build.THRSHLDS]
    assert all(r["CMNDBL_THRSHLD_AMT"] is None and r["GAIN_SHR_LMT_AMT"] is None and r.get("SHR_SVNGS_AMT") is None
               for r in data[build.SMRY])


def test_overall_page_rows(seeded):
    s, data = seeded
    mine = {r["CNTRCT_SQNC_NBR"]: r for r in data[build.SMRY] if r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin}
    got = [(mine[i]["CNTRCT_NM"], mine[i]["EPSD_VLD_CNT"], half_up(mine[i]["AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT"]))
           for i in sorted(mine)]
    assert got == [("Coronary Artery Bypass Graft", 1, 58471), ("Femur/Pelvis Fracture", 9, 22877),
                   ("Heart Valve Replacement or Repair", 3, 58810),
                   ("Human Immunodeficiency Virus (HIV) Infection", 54, 975), ("Non-acute PCI", 1, 8965)]
    assert [c.id for c in s.contracts] == sorted(c.id for c in s.contracts)          # provider query orders by id


def test_episode_one_cost_summary(seeded):
    s, data = seeded
    lvl = [r for r in data[build.LVL] if r["CNTRCT_ID"] == "INFO_1_CABG" and r["EPSD_EXCLSN_IND"] != "Y"]
    own = [r for r in lvl if r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin]
    assert (len(own), sum(r["EPSD_SPND_AMT"] for r in own), round(own[0]["EPSD_RISK_FCTR"], 2)) == (1, 59594, 1.02)
    assert half_up(own[0]["EPSD_ADJSTD_SPND_AMT"]) == 58471
    assert len(lvl) == 38 and sum(r["EPSD_SPND_AMT"] for r in lvl) == 1272859
    assert round(sum(r["EPSD_SPND_AMT"] for r in lvl) / 38) == 33496
    assert round(sum(r["EPSD_RISK_FCTR"] for r in lvl) / 38, 2) == 0.93
    assert round(sum(r["EPSD_ADJSTD_SPND_AMT"] for r in lvl) / 38) == 36157
    excluded = [r for r in data[build.LVL] if r["CNTRCT_ID"] == "INFO_1_CABG" and r["EPSD_EXCLSN_IND"] == "Y"]
    assert len(excluded) == 1 and excluded[0]["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin


def test_quartile_band_and_distribution(seeded):
    _, data = seeded
    avgs = [r["AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT"] for r in data[build.SMRY] if r["CNTRCT_ID"] == "INFO_1_CABG"]
    assert len(avgs) == 17
    assert [half_up(percentile(avgs, q)) for q in (0.25, 0.5, 0.75)] == [29106, 39378, 46004]


def test_quality_metrics_and_drugs(seeded):
    _, data = seeded
    rows = [r for r in data[build.MSR] if r["CNTRCT_ID"] == "INFO_1_CABG"]
    assert [(r["MSR_NM"], round(r["PROV_ORG_MSR_CMPLNC_RT"], 1), r["PROV_BASE_ORG_AVG_MSR_RT_NBR"]) for r in rows] == [
        ("Follow-up care within the post-trigger window", 100.0, 71.1), ("Admission within the post-trigger window", 0.0, 10.5),
        ("Major morbidity", 100.0, 36.8), ("Mortality", 0.0, 1.9), ("Difference in Average MED/Day", 100.0, 100.0)]
    assert {r["CMPST_NM"] for r in rows} == {"Informational"}
    drugs = [r for r in data[build.RX] if r["CNTRCT_ID"] == "INFO_1_CABG"]
    assert [(r["LBL_NM"], sum(x["NDC_SPND_AMT"] for x in drugs if x["LBL_NM"] == r["LBL_NM"])) for r in drugs[::2]] == [
        ("OXYCODONE HCL (IR) 10 MG TAB", 20), ("CLOPIDOGREL 75 MG TABLET", 20), ("INDOMETHACIN 50 MG CAPSULE", 20),
        ("METHOCARBAMOL 500 MG TABLET", 20), ("NICOTINE 7 MG/24HR PATCH", 20)]


def test_care_category_rows_refer_to_included_episodes(seeded):
    s, data = seeded
    included = {r["EPSD_ID"] for r in data[build.LVL] if r["EPSD_EXCLSN_IND"] == "N"}
    own = [r for r in data[build.CARE] if r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin]
    assert {r["EPSD_ID"] for r in data[build.CARE]} <= included
    assert len({r["EPSD_ID"] for r in own}) == 1                       # "Total episodes included: 1"
    claims = {r["CARE_CTGRY_TYPE_TXT"]: int(r["CARE_CTGRY_CLM_CNT"] >= 1) for r in own}
    assert list(claims.values()) == [1, 1, 0, 1, 0, 1, 1, 1, 0]


def test_peers_per_care_category_are_a_multiple_of_four_and_unique_rows(seeded):
    _, data = seeded
    for cat in {r["CARE_CTGRY_CD"] for r in data[build.CARE]}:
        rows = [r for r in data[build.CARE] if r["CARE_CTGRY_CD"] == cat]
        assert len({r["PRNCPL_ACCTBL_PROV_TIN"] for r in rows}) == 13
        keys = [(r["PRNCPL_ACCTBL_PROV_TIN"], r["EPSD_ID"], r["RNDRG_PROV_ID"]) for r in rows]
        assert len(keys) == len(set(keys))


def test_informational_contract_needs_no_thresholds_but_interim_contract_does(tmp_path):
    from pdfreport.errors import ConfigError
    text = ('[provider]\ntin = "1"\nname = "n"\npayer = "p"\nspecialty = "s"\ncounty = "c"\nreport_month = "February 2026"\n'
            'measure_start = 2025-01-01\nmeasure_end = 2025-12-31\nrun_start = 2025-01-01\nrun_end = 2025-09-30\n'
            'load_dtm = 2026-02-10T10:00:00\nreport_date = 2026-02-10\n'
            '[[contract]]\nkey = "k"\nid = "K"\nname = "N"\nshort = "N"\nseq = 1\ntotal_episodes = 1\nvalid = 1\ncost = 5\n'
            'base_episodes = 2\nbase_cost = 9\nprovider_avgs = [5, 4]\n')
    f = tmp_path / "x.toml"
    f.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="missing field"):
        spec.load(f)
    f.write_text(text + "informational = true\n", encoding="utf-8")
    assert spec.load(f).contracts[0].informational
