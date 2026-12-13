# PROGRESS

Resume point for a new session. Keep this current: done, next, open questions.

## Done
- Phase 0 inventory: reference PDF, DDL, samples, merge JSON found; `legacy_project/` split from `all_files.txt` (411 files).
- Fonts: Windows Calibri v6.27 accepted by the user; widths match the reference (1,293 spans checked).
- Venv in `rebuild/.venv` (ReportLab 5.1.3, matplotlib 3.11.2, PyPDF2 3.0.1, pandas 3.1.2, snowflake-connector-python 5.4.0, PyMuPDF 2.2, Python 3.14.7).
- Four read-only audits in `G:\PDF Studio\_scratch\audit_*.md`; `docs/AUDIT.md` and `docs/ARCHITECTURE.md` written.
- Phase 2 database (measured):
  - `pdfreport doctor` connects with the PAT from `.env` (never printed).
  - `pdfreport init` created database `PDF_REBUILD`, schemas `CRCA_ANTM_DX` / `CRCA_ANTM_STG` and 14 tables (17 objects) from `sql/ddl.sql`. It only runs `CREATE ... IF NOT EXISTS`.
  - `pdfreport load-metadata` loaded 357 layout rows and 14 chart rows, run twice with the same result. Counts equal the files.
  - 11 offline tests pass.
- Phase 3 seed (measured):
  - `pdfreport seed` loaded 13,321 episode rows, 682 provider summaries, 18,827 care-category rows and the small tables for two providers; a re-run replaced them (counts equal the build).
  - Every interim layout query runs without error. For the reference provider they return the numbers printed on pages 1-22 (overall table, contract tables, provider base, histogram labels and counts, quality and drug tables). `tools/check_seed.py`: 87 chart queries, 0 differences.
  - Edge provider (TIN 900000001) exercises the gain-share, quality-not-met, risk-share, no-data and long-name branches and the positive-total overall table.
  - 24 offline tests pass. See `docs/SEED.md`.

## Decisions made on the user's delegation ("use your best decision")
- Target is a **new** database `PDF_REBUILD`, warehouse `PDF_STUDIO_WH`. `D01_CRCA` is untouched: 8 of its 11 source tables differ from the DDL (types and column counts), so reusing it would hide real differences.
- Sample metadata rows load with `EDL_SOR_CD='NA'`, `EDL_RUN_ID='SAMPLE_LOAD'`. Reloading replaces only that run's rows.
- One document is built directly with the "Page n of N" footer. There is no separate PyPDF2 merge step. The merge JSON is only read for footer position and order.
- D2-D10 in `docs/AUDIT.md` section 0 are taken as accepted, including the optional `bold_numbers` key (D9).
- JSON stays only where it helps the AI assistant; forms and the API use typed fields.
- The runtime currently uses `ACCOUNTADMIN`. A least-privilege role (read on the source schema, write on the two STG tables) is a later improvement.

## Next
1. Phase 5 harden: tests, README, one-command run, docs/METADATA_GUIDE.md, seed for thresholds and informational data, least-privilege role.

## Environment notes
- Use `rebuild/.venv/Scripts/python.exe`. The system Python lacks matplotlib; `python -I` drops user site-packages.
- Reference PDF: `G:\PDF Studio\CVBCEXG_VanderbiltUniversi_28741_InterimPerformanceReport_TNFEB26 (1).pdf` (kept outside git).
- Merge JSON copy: `assets/config/CRCA_DX_EOC_INTRM_MERGE_PDF_SHEETS.json`.

## Known estimates (tune in Phase 4)
- Distribution-chart bars are read from image pixels (about 1 px). P0/P100 of the quality and cost charts are estimated where no label shows them.
- The `reference.toml` Back/Neck provider bar count (403 slots) comes from an inferred bar pitch; confirm when that chart is rebuilt.

## Phase 1 (done, awaiting review)
Legacy renderer ran unmodified on the seeded database: 22 pages, text identical on all pages, pixel diff 0% on 7 pages and 0.27-1.75% on the chart pages. Details in docs/BASELINE.md. Loader fixed for empty cells and file escapes.

## Phase 4 (done, awaiting review)
`pdfreport render` and `pdfreport compare` exist. `compare` PASSES all 22 pages of the reference provider (max 0.45% differing pixels, page 6). matplotlib is pinned to 3.10.7 because 3.11's text layout differs from the reference. See docs/PHASE4.md. 59 offline tests pass.

## Phase 5 (in review)
`pdfreport all`, README, docs/METADATA_GUIDE.md, threshold seed rows, 62 tests. Compare still PASS 22/22. Open items in docs/PHASE5.md.

## Phase 6 (in review)
`pdfreport designer`: draft, preview, validate, publish and roll back through `EDL_SOR_CD`; forms instead of JSON. Proven against the live database. 82 tests. See docs/PHASE6.md.

## Phase 7 (in review)
Assistant inside the Designer: typed ops, Cortex REST (`claude-sonnet-4-5`), capped repair loop, dry-run SQL check, approve/reject, 26-request eval. Live 25/26 (tuned on the same set), scripted 26/26. 106 tests. See docs/PHASE7.md.

## Fresh-clone check
Clone of 334c52a, new venv, `pip install -e .[dev]`: 106 tests pass; `pdfreport all` ran init, load-metadata, seed, assets, render, compare: PASS 22 of 22 pages (same pixel numbers). Used the existing PDF_REBUILD database and this machine's Windows fonts.

## UI Phase 2: studio shell and canvas core (done)
See docs/PHASE_UI2.md. 110 pytest + 8 node tests pass; compare still 22/22. Mouse drag/resize not yet driven in a browser.

## UI Phase 3: inspectors, data tools, publish workflow (done)
See docs/PHASE_UI3.md. 112 pytest + 13 node tests pass; compare 22/22; browser walk-through done on the live DB.

## UI Phase 4: verify and polish (done)
See docs/PHASE_UI4.md. All UI phases complete.
