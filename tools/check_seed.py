"""Development check: chart queries return the values read from the reference chart images.

Runs the IMG_CLMNS_PARAMS queries of the quality and cost pages for every seeded metric/category and
compares them with data/seed/reference.toml. Exit code 1 if anything differs.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pdfreport.config import load_snowflake  # noqa: E402
from pdfreport.data.connection import connect  # noqa: E402
from pdfreport.seed import spec as seed_spec  # noqa: E402



def img_params(cur, db, page):
    cur.execute(f"SELECT IMG_CLMNS_PARAMS FROM {db}.CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG "
                f"WHERE EDL_SOR_CD IN ('PST_ACTV','NA') AND PAGE_SUB_AREA_NM = %s AND IMG_CLMNS_PARAMS IS NOT NULL "
                f"AND TRIM(IMG_CLMNS_PARAMS) <> ''", (page,))
    return [json.loads(r[0]) for r in cur.fetchall()]


def run(cur, sql, ctx):
    cur.execute(sql.format(**ctx))
    return cur.fetchall()


def close(a, b, tol):
    return a is not None and abs(float(a) - float(b)) <= tol


def main() -> int:
    s = load_snowflake(Path(".env"))
    conn = connect(s)
    cur = conn.cursor()
    spec = seed_spec.load(Path(os.environ.get("SPEC", "data/seed/reference.toml")))
    TIN, MSRMNT = spec.provider.tin, spec.provider.measure_start.isoformat()
    bad = 0

    def check(label, ok, got):
        nonlocal bad
        if not ok:
            bad += 1
            print(f"DIFF  {label}: got {got}")

    quality = img_params(cur, s.database, "QUALITY_METRICS_SECTION")
    cost = img_params(cur, s.database, "EPSD_COST_DTLS")
    n = 0
    for c in spec.contracts:
        ctx = dict(db_name=s.database, temp_prov_tin=TIN, msrmnt_prd_strt_dt=MSRMNT, temp_cntrct_id=c.id)
        for m in c.metrics:
            for block in quality:
                for col in block.values():
                    if m.group == "Informational" and col.get("row_ordr") != 14 or m.group != "Informational" and col.get("row_ordr") != 11:
                        continue
                    q = run(cur, col["IMG_QUERY"], {**ctx, "clm_data_1": m.name})
                    p = run(cur, col["IMG_SECONDARY_QUERY"], {**ctx, "clm_data_1": m.name})
                    n += 1
                    if m.you is not None:
                        check(f"{c.key}/{m.id} you", q and close(q[0][0], m.you, 0.06), q)
                    check(f"{c.key}/{m.id} quartiles", p and len(p) == 1 and
                          all(close(a, b, 0.5) for a, b in zip(p[0][1:4], m.q)), p)
        for k in c.categories:
            for block in cost:
                for col in block.values():
                    ctxk = {**ctx, "clm_data_1": k.name}
                    q = run(cur, col["IMG_QUERY"], ctxk)
                    p = run(cur, col["IMG_SECONDARY_QUERY"], ctxk)
                    n += 1
                    if col.get("img_cell_width") == 110:
                        check(f"{c.key}/{k.code} pct", q and close(q[0][0], int(100 * k.n / c.valid + 0.5), 0) and
                              close(q[0][1], k.base_pct, 0), q)
                    else:
                        check(f"{c.key}/{k.code} $", q and close(q[0][0], k.you, 0.5) and close(q[0][1], k.base, 0.5), q)
                        check(f"{c.key}/{k.code} quartiles", p and all(close(a, b, 0.5) for a, b in zip(p[0][1:4], k.q)), p)
    conn.close()
    print(f"checked {n} chart queries, {bad} difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
