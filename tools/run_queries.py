"""Development check: run every interim layout query against the seeded data and print what it returns.

Placeholders are filled with plain str.format, the way the legacy renderer did. This is a check, not
the production query path (which binds values).
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pdfreport.config import load_snowflake  # noqa: E402
from pdfreport.data.connection import connect  # noqa: E402

import os  # noqa: E402

from pdfreport.seed import spec as seed_spec  # noqa: E402

SPEC = seed_spec.load(Path(os.environ.get("SPEC", "data/seed/reference.toml")))
TIN, MSRMNT = SPEC.provider.tin, SPEC.provider.measure_start.isoformat()
CONTRACTS = [(c.id, c.name, c.seq) for c in SPEC.contracts]
AREAS = ("PDF_LOGO_PAGE", "PDF_OVERALL_PAGE_INTERIM_REPORT", "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE")


def main(only: str | None) -> None:
    s = load_snowflake(Path(".env"))
    conn = connect(s)
    cur = conn.cursor()
    cur.execute(f"SELECT PDF_SUB_AREA_NM, PAGE_SUB_AREA_NM, PAGE_NMBR, FRM_NUM, ROW_ORDR, CMPNT_TYPE, QRY_TXT "
                f"FROM {s.database}.CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG "
                f"WHERE EDL_SOR_CD IN ('PST_ACTV','NA') AND QRY_TXT IS NOT NULL AND TRIM(QRY_TXT) <> '' "
                f"AND PDF_SUB_AREA_NM IN ({','.join(repr(a) for a in AREAS)}) ORDER BY 1,3,4,5")
    layout = cur.fetchall()
    for area, page, pno, frm, row, ctype, sql in layout:
        label = f"{page} F{frm}R{row} {ctype}"
        if only and only not in label:
            continue
        scope = CONTRACTS if area == "EOC_PDF_INTERIM_CNTRCT_LVL_PAGE" else CONTRACTS[:1]
        for cid, cname, seq in scope:
            ctx = dict(db_name=s.database, temp_prov_tin=TIN, temp_prov_nm=SPEC.provider.name,
                       msrmnt_prd_strt_dt=MSRMNT, temp_cntrct_id=cid, temp_cntrct_nm=cname, cntrct_seq_nbr=seq,
                       clm_data_1="x")
            try:
                cur.execute(sql.format(**ctx))
                rows = cur.fetchall()
                print(f"{label} [{cid}] {len(rows)} row(s): " + " | ".join(str(r)[:int(__import__("os").environ.get("WIDTH", "230"))] for r in rows[:int(__import__("os").environ.get("ROWS", "3"))]))
            except Exception as exc:                                   # report and carry on
                print(f"{label} [{cid}] ERROR {str(exc).splitlines()[0][:160]}")
    conn.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
