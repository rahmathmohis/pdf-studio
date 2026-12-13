# PROGRESS

Resume point for a new session. Keep this current: done, next, open questions.

## Done
- Phase 0 inventory: reference PDF, DDL, samples, merge JSON found; `legacy_project/` split from `all_files.txt` (411 files).
- Fonts: Windows Calibri v6.27 accepted by the user; widths match the reference (1,293 spans checked).
- Venv created in `rebuild/.venv` (ReportLab 5.1.3, matplotlib 3.11.2, PyPDF2 3.0.1, pandas 3.1.2, snowflake-connector-python 5.4.0, PyMuPDF 2.2, Python 3.14.7).
- Four read-only audits written to `G:\PDF Studio\_scratch\audit_*.md` (generic framework, charts, data map, AI/designer).
- `docs/AUDIT.md` and `docs/ARCHITECTURE.md` written (design proposal, no code yet).

## Next
1. User reviews Phase 0 and answers D1-D10 (see `docs/AUDIT.md` section 0).
2. Phase 1 baseline: run the vendored legacy renderer locally with stubbed AWS/Glue.
3. Phase 2 database scripts (needs D1 and user approval of target DB/schemas before any DDL/DML).

## Open questions
See `docs/AUDIT.md` section 0 (D1 credentials, D2 run config and driver query, D3 draft preview, D4 ACTV/NA tie-break,
D5 EDL ids, D6 reference PDF location, D7 provider names, D8 reference PDFs and merge JSONs for other report families,
D9 bold page numbers key, D10 no-raw-JSON scope).

## Environment notes
- Use `rebuild/.venv/Scripts/python.exe`. The system Python lacks matplotlib; `python -I` drops user site-packages.
- Reference PDF: `G:\PDF Studio\CVBCEXG_VanderbiltUniversi_28741_InterimPerformanceReport_TNFEB26 (1).pdf` (kept outside git).
- Merge JSON copy: `assets/config/CRCA_DX_EOC_INTRM_MERGE_PDF_SHEETS.json`.
