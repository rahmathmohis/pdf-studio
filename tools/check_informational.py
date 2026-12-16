"""Development check: the informational layout queries return the numbers printed in the reference PDF.

Runs every query of the three informational sub-areas (text, table, chart rows) for provider 123456789 and
episode 1 (and the overall page) and compares the result with the values read from
EpisodeTestingGroup_123456789_InformationalReport_CY2024_TNAUG26.pdf. Exit code 1 if anything differs.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pdfreport.config import load_snowflake  # noqa: E402
from pdfreport.data.connection import connect  # noqa: E402

TIN, MSRMNT, CID, CNM, SEQ = "123456789", "2025-01-01", "INFO_1_CABG", "Coronary Artery Bypass Graft", "1"
SUBS = ("PDF_LOGO_PAGE_INFORMATIONAL_REPORT", "PDF_OVERALL_PAGE_INFORMATIONAL_REPORT", "EOC_PDF_INFRMTNL_CNTRCT_LVL_PAGE")
FOLLOW = ("Follow-up care within the post-trigger window", "Admission within the post-trigger window", "Major morbidity",
          "Mortality", "Difference in Average MED/Day")
CATEGORIES = [  # name, episodes with claims, your %, base %, your $, base $, quartile labels P25/P50/P75
    ("Outpatient professional", 1, 100, 89, 67, 389, (162, 298, 585)),
    ("Pharmacy*", 1, 100, 92, 216, 135, (73, 105, 124)),
    ("Emergency department or observation", 0, 0, 21, 0, 740, (522, 551, 588)),
    ("Outpatient lab", 1, 100, 39, 36, 25, (12, 20, 47)),
    ("Outpatient radiology", 0, 0, 15, 0, 54, (12, 25, 53)),
    ("Inpatient professional", 1, 100, 100, 9014, 5503, (4974, 5483, 6097)),
    ("Inpatient facility", 1, 100, 100, 48723, 29395, (22601, 29304, 38789)),
    ("Outpatient facility", 1, 100, 68, 415, 507, (52, 128, 313)),
    ("Other", 0, 0, 7, 0, 3359, (0, 2142, 4661)),
]


def main() -> int:
    s = load_snowflake(Path(".env"))
    conn = connect(s)
    cur = conn.cursor()
    ctx = {"db_name": s.database, "temp_prov_tin": TIN, "temp_prov_nm": "Episodes Testing Group", "temp_cntrct_id": CID,
           "temp_cntrct_nm": CNM, "msrmnt_prd_strt_dt": MSRMNT, "cntrct_seq_nbr": SEQ, "epsd_infrmtnl_ind": "Y"}
    bad = 0
    n = 0

    def sql(text: str, extra: dict | None = None) -> list[tuple]:
        c = {**ctx, **(extra or {})}
        text = re.sub(r"\{(\w+)\}", lambda m: str(c.get(m.group(1), m.group(0))), text).rstrip().rstrip(";")
        cur.execute(text)
        return cur.fetchall()

    def check(label: str, got, want) -> None:
        nonlocal bad, n
        n += 1
        if got != want:
            bad += 1
            print(f"DIFF  {label}\n      got  {got}\n      want {want}")

    cur.execute(f"SELECT PDF_SUB_AREA_NM, PAGE_NMBR, FRM_NUM, ROW_ORDR, CMPNT_TYPE, QRY_TXT, IMG_CLMNS_PARAMS FROM "
                f"{s.database}.CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG WHERE EDL_SOR_CD IN ('PST_ACTV','NA') "
                f"AND PDF_SUB_AREA_NM IN {SUBS} ORDER BY 1, 2, 3, 4")
    layout = {(r[0], r[1], r[2], int(r[3])): r for r in cur.fetchall()}

    def q(sub: str, page: int, frame: int, row: int, extra: dict | None = None) -> list[tuple]:
        text = layout[(sub, page, frame, row)][5]
        return sql(text, extra)

    def flat(rows) -> list:
        return [tuple(None if v is None else (float(v) if hasattr(v, "as_tuple") else v) for v in r) for r in rows]

    # cover page
    cover = {1: "State of Tennessee", 3: "Health Care Innovation", 5: "Initiative", 9: "Provider Report", 11: "February 2026",
             13: "01/01/2025 - 09/30/2025", 15: "Payer: Wellpoint", 17: "Episodes Testing Group", 19: "123456789",
             21: "Informational Report Without Thresholds"}
    for row, want in cover.items():
        got = q(SUBS[0], 1, 1, row)
        check(f"cover row {row}", [re.sub(r"<[^>]+>", "", r[0]) for r in got], [want])
    # overall page
    check("overall box", q(SUBS[1], 1, 2, 2)[0], ("Wellpoint", "Episodes Testing Group", "123456789"))
    got = [(re.sub(r"<[^>]+>", " ", a).replace("&nbsp;", "").split(), b, re.sub(r"<[^>]+>", "", c))
           for a, b, c in q(SUBS[1], 1, 3, 1)]
    want = [("1. Coronary Artery Bypass Graft 01/01/2025 - 09/30/2025", "1", "$58,471"),
            ("2. Femur/Pelvis Fracture 01/01/2025 - 09/30/2025", "9", "$22,877"),
            ("3. Heart Valve Replacement or Repair 01/01/2025 - 09/30/2025", "3", "$58,810"),
            ("4. Human Immunodeficiency Virus (HIV) Infection 01/01/2025 - 09/30/2025", "54", "$975"),
            ("5. Non-acute PCI 01/01/2025 - 09/30/2025", "1", "$8,965")]
    check("overall table", [(" ".join(a), b, c) for a, b, c in got], want)
    # page A
    check("A header", q(SUBS[2], 1, 1, 1)[0][0].replace("<u>", "").replace("</u>", ""),
          "[1. Coronary Artery Bypass Graft] A. Episode Summary (Informational-only)")
    check("A overview", [re.sub(r"<[^>]+>", "", x) for x in q(SUBS[2], 1, 2, 3)[0]],
          ["Total episodes: 2", "Total episodes included: 1", "Total episodes excluded: 1"])
    rows = q(SUBS[2], 1, 4, 3)
    check("A cost summary", [tuple(re.sub(r"<[^>]+>", "", v) for v in r) for r in rows],
          [("Parameters", "You", "Provider base"), ("1. Total cost across episodes", "$59,594", "$1,272,859"),
           ("2. Total # of included episodes", "1", "38"), ("3. Avg. episode cost (non adj.)", "$59,594", "$33,496"),
           ("4. Risk adjustment factor* (avg)", "1.02", "0.93"), ("5. Avg. episode cost (risk adj.)", "$58,471", "$36,157")])
    band = q(SUBS[2], 1, 3, 3)[0]
    check("A quartile band", [round(float(v)) for v in band], [29106, 39378, 46004])
    cur.execute(f"SELECT QRY_TXT_SCNDRY FROM {s.database}.CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG WHERE EDL_SOR_CD IN ('PST_ACTV','NA') "
                f"AND PDF_SUB_AREA_NM = '{SUBS[2]}' AND PAGE_NMBR = 1 AND FRM_NUM = 3 AND ROW_ORDR = 3")
    mine, base = sql(cur.fetchone()[0])[0]
    check("A your / base average", (round(float(mine)), round(float(base))), (58471, 36157))
    hist = q(SUBS[2], 1, 4, 8)
    check("A histogram counts", [int(y) for _, y in hist], [0, 0, 0, 0, 1, 0, 0])
    dist = q(SUBS[2], 1, 4, 10)
    check("A distribution bars", len(dist), 17)
    check("A quality summary", [(r[1], r[2], r[3]) for r in q(SUBS[2], 1, 5, 5)][1:],
          [(FOLLOW[0], "100.0%", "71.1%"), (FOLLOW[1], "0.0%", "10.5%"), (FOLLOW[2], "100.0%", "36.8%"),
           (FOLLOW[3], "0.0%", "1.9%"), (FOLLOW[4], "100.0%", "100.0%")])
    check("A drugs", [(r[1], r[2]) for r in q(SUBS[2], 1, 5, 11)],
          [("OXYCODONE HCL (IR) 10 MG TAB", "$20"), ("CLOPIDOGREL 75 MG TABLET", "$20"), ("INDOMETHACIN 50 MG CAPSULE", "$20"),
           ("METHOCARBAMOL 500 MG TABLET", "$20"), ("NICOTINE 7 MG/24HR PATCH", "$20")])
    # page B: metric rows and the chart queries behind them
    check("B metric list", [r[0] for r in q(SUBS[2], 2, 2, 7)], list(FOLLOW))
    wanted = {FOLLOW[0]: (100.0, (50, 100, 100)), FOLLOW[1]: (0.0, (0, 0, 0)), FOLLOW[2]: (100.0, (100, 100, 0)),
              FOLLOW[3]: (0.0, (0, 0, 0)), FOLLOW[4]: (100.0, (100, 100, 100))}
    cols = json.loads(layout[(SUBS[2], 2, 2, 7)][6])["2"]
    for name, (you, quart) in wanted.items():
        mine = sql(cols["IMG_QUERY"], {"clm_data_1": name})[0]
        p = sql(cols["IMG_SECONDARY_QUERY"], {"clm_data_1": name})[0]
        check(f"B {name} you", round(float(mine[0]), 1), you)
        check(f"B {name} quartile labels", tuple(int(float(v)) for v in p[1:4]), quart)
    # page C: care categories
    check("C total episodes", [r[0] for r in q(SUBS[2], 3, 2, 3)], ["Total episodes included: 1"])
    table = q(SUBS[2], 3, 2, 6)
    check("C care table", [(r[0], int(r[1])) for r in table], [(c[0], c[1]) for c in CATEGORIES])
    cols = json.loads(layout[(SUBS[2], 3, 2, 6)][6])
    for name, _, ypct, bpct, yamt, bamt, quart in CATEGORIES:
        a = sql(cols["2"]["IMG_QUERY"], {"clm_data_1": name})[0]
        check(f"C {name} percent", (round(float(a[0])), round(float(a[1]))), (ypct, bpct))
        b = sql(cols["3"]["IMG_QUERY"], {"clm_data_1": name})[0]
        check(f"C {name} dollars", (round(float(b[0])), round(float(b[1]))), (yamt, bamt))
        p = sql(cols["3"]["IMG_SECONDARY_QUERY"], {"clm_data_1": name})[0]
        check(f"C {name} quartile labels", tuple(int(float(v)) for v in p[1:4]), quart)
    # page E
    check("E header", q(SUBS[2], 4, 1, 1)[0][0].replace("<u>", "").replace("</u>", ""),
          "[1. Coronary Artery Bypass Graft] E. List of episodes with cost and quality information (informational-only)")
    conn.close()
    print(f"checked {n} values, {bad} difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
