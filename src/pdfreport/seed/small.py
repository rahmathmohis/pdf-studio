"""Row builders for the small tables: metrics, metadata, drugs, eligibility, history, audit date."""
from __future__ import annotations

from datetime import date

from pdfreport.seed.spec import Contract, Metric, Provider

END_OF_TIME = date(8888, 12, 31)


def _run(c: Contract, p: Provider) -> dict:
    return {"RUN_RQST_ID": "SEED_RUN", "MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end,
            "RUN_PRD_STRT_DT": p.run_start, "RUN_PRD_END_DT": p.run_end, "CNTRCT_ID": c.id,
            "CNTRCT_NM": c.name, "CNTRCT_SHRT_NM": c.short, "LOAD_DTM": p.load_dtm}


def _p100(m: Metric) -> float:
    if m.p100 is not None:
        return m.p100
    if m.desc.lower().startswith("average"):
        return max(m.q[2] * 2, (m.you or 0) * 2, 1)
    return 100


def measures(c: Contract, p: Provider) -> list[dict]:
    return [{**_run(c, p), "RPRT_MNTH_NBR": "2", "PRNCPL_ACCTBL_PROV_TIN": p.tin, "PRNCPL_ACCTBL_PROV_NM": p.name,
             "QLTY_GATE_IND": c.gate, "MSR_NM": m.name, "MSR_ID": m.id, "PROV_ORG_MSR_CMPLNC_RT": m.you,
             "PROV_BASE_ORG_AVG_MSR_RT_NBR": m.base, "TRNCH_CUT_NBR": m.std, "PROV_PCTL_0_MTRC": m.p0,
             "PROV_PCTL_25_MTRC": m.q[0], "PROV_PCTL_50_MTRC": m.q[1], "PROV_PCTL_75_MTRC": m.q[2],
             "PROV_PCTL_100_MTRC": _p100(m), "CMPST_NM": m.group, "TRNCH_CUT_VAL_ACHVD_IND": m.ok,
             "PAYER_NM": p.payer} for m in c.metrics]


def metric_metadata(c: Contract, p: Provider) -> list[dict]:
    return [{"CNTRCT_ID": c.id, "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "MTRC_ID": m.id, "MTRC_NM": m.name,
             "MTRC_DESC": m.desc, "DSPLY_ORDR_NBR": i, "PDF_HDR_NM": m.name, "MTRC_EVAL_STTS_TXT": "Active",
             "LOAD_DTM": p.load_dtm} for i, m in enumerate(c.metrics, start=1)]


def category_metadata(c: Contract, p: Provider) -> list[dict]:
    return [{"CNTRCT_ID": c.id, "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "CARE_CTGRY_CD": k.code,
             "CARE_CTGRY_TYPE_TXT": k.name, "CARE_CTGRY_TYPE_ORDR_NBR": i, "PDF_HDR_CLMN_NM": k.name,
             "LOAD_DTM": p.load_dtm} for i, k in enumerate(c.categories, start=1)]


def drugs(c: Contract, p: Provider) -> list[dict]:
    rows = []
    for rank, (name, amount) in enumerate(c.drugs, start=1):
        first = amount * 3 // 5                      # each drug is spread over two NDC codes
        for part, value in enumerate((first, amount - first), start=1):
            rows.append({"RUN_RQST_ID": "SEED_RUN", "MSRMNT_PRD_STRT_DT": p.measure_start,
                         "MSRMNT_PRD_END_DT": p.measure_end, "RPT_MNTH_TXT": p.report_month, "CNTRCT_ID": c.id,
                         "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "PRNCPL_ACCTBL_PROV_TIN": p.tin,
                         "NDC": f"{c.seq}{rank:04d}{part:02d}", "LBL_NM": name, "NDC_SPND_AMT": value,
                         "NDC_SPND_RNK_NBR": rank, "LOAD_DTM": p.load_dtm})
    return rows


def history(c: Contract, p: Provider) -> list[dict]:
    year = p.measure_start.year
    current = c.cost / c.valid if c.valid else 0.0
    points = [(year - 2, date(year - 2, 12, 31), c.history[0]), (year - 1, date(year - 1, 12, 31), c.history[1]),
              (year, p.run_end, current)]
    return [{**_run(c, p), "MSRMNT_PRD_STRT_DT": date(y, 1, 1), "MSRMNT_PRD_END_DT": date(y, 12, 31),
             "RUN_PRD_STRT_DT": date(y, 1, 1), "RUN_PRD_END_DT": end, "PRNCPL_ACCTBL_PROV_TIN": p.tin,
             "PRNCPL_ACCTBL_PROV_NM": p.name, "RSK_ADJSTD_EPSD_SPND_AMT": value, "EPSD_INFRMTNL_IND": "N",
             "PAYER_NM": p.payer} for y, end, value in points]


def eligibility(p: Provider) -> list[dict]:
    return [{"PRNCPL_ACCTBL_PROV_TIN": p.tin, "PRNCPL_ACCTBL_PROV_NM": p.name,
             "MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end, "EXTRCT_NM": "ALL",
             "EXTRCT_VAL": "Y", "EFFCTV_DT": p.measure_start, "TRMNTN_DT": END_OF_TIME,
             "SPCLTY_DESC": p.specialty, "LOAD_DTM": p.load_dtm}]


def stop_loss(p: Provider) -> list[dict]:
    return [{"RUN_RQST_ID": "SEED_RUN", "MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end,
             "RUN_PRD_STRT_DT": p.run_start, "RUN_PRD_END_DT": p.run_end, "RPT_MNTH_TXT": p.report_month,
             "PRNCPL_ACCTBL_PROV_TIN": p.tin, "PRNCPL_ACCTBL_PROV_NM": p.name, "SPCLTY_DESC": p.specialty,
             "PRNCPL_ACCTBL_PROV_CNTY_NM": p.county, "STOP_LOSS_AMT": p.stop_loss, "LOAD_DTM": p.load_dtm}]


def audit_date(p: Provider) -> list[dict]:
    return [{"RPT_DT": p.report_date, "RPT_YEAR": p.report_date.year, "LOAD_DTM": p.load_dtm}]


def thresholds(c: Contract, p: Provider) -> list[dict]:
    """One wave-1 row per contract for the "Acceptable and Commendable Thresholds" report."""
    return [{"MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end,
             "CYR_VAL_TXT": str(p.measure_start.year), "CNTRCT_ID": c.id, "CNTRCT_NM": c.name,
             "CNTRCT_SHRT_NM": c.short, "EPSD_WAVE_NBR": 1, "ACPTBL_THRSHLD_AMT": c.acptbl,
             "CMNDBL_THRSHLD_AMT": c.cmndbl, "GAIN_SHR_LMT_AMT": c.gain_limit or 0, "PAYER_NM": p.payer,
             "LOAD_DTM": p.load_dtm}]
