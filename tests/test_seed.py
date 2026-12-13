"""Offline checks of the seed builders: the numbers the report queries will see, without a database."""
from collections import defaultdict
from pathlib import Path

import pytest

from pdfreport.errors import ConfigError
from pdfreport.seed import build, population, spec

SEED_DIR = Path(__file__).resolve().parents[1] / "data" / "seed"
SPECS = sorted(SEED_DIR.glob("*.toml"))
PII = {"MCID", "PRMRY_MBR_ID", "SCNDRY_MBR_ID", "MBR_KEY", "FRST_NM", "LAST_NM", "MID_INIT_NM", "BRTH_DT",
       "GNDR_CD", "SBSCRBR_ID", "SSN", "MDCD_NBR", "HC_ID", "EPSD_WNDW_STRT_DT", "EPSD_WNDW_END_DT"}


def half_up(x: float) -> int:
    return int(x + 0.5)


def percentile(values: list[float], q: float) -> float:
    v = sorted(values)
    pos = q * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


@pytest.fixture(scope="module", params=SPECS, ids=lambda p: p.stem)
def seeded(request):
    s = spec.load(request.param)
    return s, build.build(s)


def test_build_is_deterministic(seeded):
    s, data = seeded
    assert build.build(s) == data


def test_no_member_identifiers_anywhere(seeded):
    _, data = seeded
    for table, rows in data.items():
        assert not PII & {k for r in rows for k in r}, table


def test_provider_base_totals_match_the_report(seeded):
    s, data = seeded
    for c in s.contracts:
        inc = [r for r in data[build.LVL] if r["CNTRCT_ID"] == c.id and r["EPSD_EXCLSN_IND"] != "Y"]
        assert len(inc) == c.base_episodes and sum(r["EPSD_SPND_AMT"] for r in inc) == c.base_cost, c.key
        own = [r for r in data[build.LVL] if r["CNTRCT_ID"] == c.id and r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin]
        assert len(own) == c.total_episodes, c.key
        assert sum(r["EPSD_SPND_AMT"] for r in own if r["EPSD_EXCLSN_IND"] == "N") == c.cost, c.key


def test_provider_summary_rows(seeded):
    s, data = seeded
    for c in s.contracts:
        rows = [r for r in data[build.SMRY] if r["CNTRCT_ID"] == c.id]
        assert len(rows) == len(c.provider_avgs), c.key
        mine = [r for r in rows if r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin]
        assert len(mine) == 1 and mine[0]["EPSD_VLD_CNT"] == c.valid and mine[0]["COST_BAND_RATNG_TXT"] == c.band


def test_cost_histogram_matches_printed_counts(seeded):
    s, data = seeded
    for c in s.contracts:
        if not c.bin_edges:
            continue
        low, width = population.bin_range(c)
        avgs = [r["AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT"] for r in data[build.SMRY]
                if r["CNTRCT_ID"] == c.id and r["EPSD_VLD_CNT"] > 0]
        lo, hi = min(avgs), max(avgs)
        w = (hi - lo) / 7
        assert [round(lo + k * w) for k in range(1, 7)] == [round(e) for e in c.bin_edges], c.key
        costs = [r["EPSD_ADJSTD_SPND_AMT"] for r in data[build.LVL] if r["CNTRCT_ID"] == c.id
                 and r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin and r["EPSD_EXCLSN_IND"] == "N"]
        got = [sum(1 for v in costs if min(6, int((v - lo) // w)) == k) for k in range(7)]
        got[0] += sum(1 for v in costs if v < lo)
        assert got == list(c.bin_counts), c.key


def test_care_category_values_match_the_page(seeded):
    s, data = seeded
    for c in s.contracts:
        rows = [r for r in data[build.CARE] if r["CNTRCT_ID"] == c.id]
        for k in c.categories:
            cat = [r for r in rows if r["CARE_CTGRY_CD"] == k.code]
            mine = [r for r in cat if r["PRNCPL_ACCTBL_PROV_TIN"] == s.provider.tin]
            used = [r for r in mine if r["CARE_CTGRY_CLM_CNT"] >= 1]
            assert len(used) == k.n and half_up(100 * len(used) / len(mine)) == half_up(100 * k.n / c.valid), (c.key, k.code)
            assert half_up(sum(r["CARE_CTGRY_ADJSTD_SPND_AMT"] for r in used) / len(used)) == k.you if used else k.you == 0
            hits = [r for r in cat if r["CARE_CTGRY_CLM_CNT"] >= 1]
            assert half_up(100 * len(hits) / len(cat)) == half_up(k.base_pct), (c.key, k.code, "base %")
            assert abs(sum(r["CARE_CTGRY_ADJSTD_SPND_AMT"] for r in hits) / len(hits) - k.base) < 0.5, (c.key, k.code)
            per_tin = defaultdict(list)
            for r in cat:
                per_tin[r["PRNCPL_ACCTBL_PROV_TIN"]].append(r)
            avgs = [(sum(x["CARE_CTGRY_ADJSTD_SPND_AMT"] for x in v if x["CARE_CTGRY_CLM_CNT"] >= 1)
                     / max(1, sum(1 for x in v if x["CARE_CTGRY_CLM_CNT"] >= 1))) for v in per_tin.values()]
            assert [half_up(percentile(avgs, q)) for q in (0.25, 0.5, 0.75)] == [half_up(x) for x in k.q], (c.key, k.code)


def test_unknown_field_is_reported_with_its_place(tmp_path):
    f = tmp_path / "bad.toml"
    f.write_text('[provider]\ntin = "1"\nbogus = 2\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="provider: unknown field"):
        spec.load(f)


def test_every_contract_gets_one_threshold_row():
    from pdfreport.seed import build, spec
    from pathlib import Path
    sp = spec.load(Path(__file__).resolve().parents[1] / "data" / "seed" / "reference.toml")
    rows = build.build(sp)[build.THRSHLDS]
    assert len(rows) == len(sp.contracts)
    assert all(r["ACPTBL_THRSHLD_AMT"] and r["EPSD_WAVE_NBR"] == 1 for r in rows)
