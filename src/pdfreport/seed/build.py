"""Turn a seed spec into rows for every source table. Pure and deterministic: no database access."""
from __future__ import annotations

import random

from pdfreport.errors import ConfigError

from pdfreport.seed import care, care_flex, population, small
from pdfreport.seed.spec import Spec

LVL = "VB_DX_MBR_EPSD_LVL_DTL_QTRLY"
SMRY = "VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY"
CARE = "VB_DX_MBR_EPSD_CARE_CTGRY_DTL_QTRLY"
MSR = "VB_DX_EOC_PROV_MSR_DTL_QTRLY"
MSR_META = "VB_DX_EOC_QLTY_MTRCS_MTDTA_QTRLY"
CARE_META = "VB_DX_EOC_CARE_CTGRY_MTDTA_QTRLY"
RX = "VB_DX_EOC_RX_SPND_QTRLY"
HIST = "VB_DX_PROV_CNTCT_RSK_ADJSTD_CST_HIST_QTRLY"
CNFG = "VB_DX_EOC_CNFG_QTRLY"
EOC = "VB_DX_PROV_ORG_EOC_SMRY_QTRLY"
AUDIT = "EOC_AUDT_DT_QTRLY"
THRSHLDS = "VB_DX_ACPTBL_CMNDL_THRSHLDS_ANL"
TABLES = (LVL, SMRY, CARE, MSR, MSR_META, CARE_META, RX, HIST, CNFG, EOC, AUDIT, THRSHLDS)


def build(spec: Spec) -> dict[str, list[dict]]:
    return build_all([spec])


def build_all(specs: list[Spec]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {t: [] for t in TABLES}
    for spec in specs:
        for table, rows in _one(spec).items():
            out[table] += rows
    return out


def _one(spec: Spec) -> dict[str, list[dict]]:
    p = spec.provider
    out: dict[str, list[dict]] = {t: [] for t in TABLES}
    ids = population.Counter(spec.population.id_start)
    for c in spec.contracts:
        rng = random.Random(spec.population.seed + c.seq)
        try:
            built = population.build(c, p, spec.population, rng, spec.population.tin_start + c.seq * 100_000, ids)
        except ConfigError as exc:
            raise ConfigError(f"contract {c.key}: {exc}") from None
        out[LVL] += built.lvl
        out[SMRY] += built.smry
        if c.categories and c.valid:
            common = {"RUN_RQST_ID": population.RUN_ID, "MSRMNT_PRD_STRT_DT": p.measure_start,
                      "MSRMNT_PRD_END_DT": p.measure_end, "RUN_PRD_STRT_DT": p.run_start,
                      "RUN_PRD_END_DT": p.run_end, "RPT_MNTH_TXT": p.report_month, "CNTRCT_ID": c.id,
                      "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "LOAD_DTM": p.load_dtm}
            try:
                out[CARE] += (care_flex if c.informational else care).build(c, p, built, common, rng)
            except ConfigError as exc:
                raise ConfigError(f"contract {c.key}: {exc}") from None
        out[MSR] += small.measures(c, p)
        out[MSR_META] += small.metric_metadata(c, p)
        out[CARE_META] += small.category_metadata(c, p)
        out[RX] += small.drugs(c, p)
        if not c.informational:                       # informational contracts have no history chart or thresholds
            out[HIST] += small.history(c, p)
            out[THRSHLDS] += small.thresholds(c, p)
    out[CNFG] += small.eligibility(p)
    out[EOC] += small.stop_loss(p)
    if spec.population.audit_row:
        out[AUDIT] += small.audit_date(p)
    return out
