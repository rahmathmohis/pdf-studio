# PROGRESS

State: rebuild is the live app; `legacy_project/` is the old implementation (kept only for reference, plus
`_moved_from_*` folders holding everything that used to sit beside the rebuild).

## Done
- Templates, page layouts, chart settings, images and fonts all read from Snowflake (`RPT_*` rows, stage `PDF_ASSETS`).
- Parallel, cached query engine; metadata read in bulk. Interim report 3m47s -> ~35 s, compare still PASS 22/22.
- Template library API (home, template CRUD with versions, thumbnails, providers, data explorer, assets, jobs).
- Informational report seed and verification: see docs/INFORMATIONAL.md.
- New web UI: see docs/UI.md.
- Chart engine parity with the retired Studio (see docs/UI.md + _scratch/port_summary.md): nine
  simple_* chart types (bar/hbar/line/pie/scatter/gauge/sparkline/column/area) plus
  cost_band/quartile_bar/distribution/icon_badge renderers, per-chart property maps (CHART_PROPS /
  SIMPLE_KEYS), etag conflict detection in the designer, canned component recipes (designer/ops.py:
  insert_chart/duplicate/insert_table/style_cell/reorder_columns), and a precision-canvas grid + nudge.
- PDF validation (docs/VALIDATION.md): works for any template built from the two metadata tables with nothing
  to author; what to check, the page layout and the expected values are derived from the metadata. Run it from
  `pdfreport validate --template`, the **Validate** page, or the Studio toolbar (checks the open draft, unsaved
  edits included). Interim report for provider 352528741: 39 checks, 25 passed, 0 failed, 14 nothing to compare;
  changing one value in the PDF fails exactly that cell. Replaces the legacy `PDF_validation/` framework.
- Interim filters follow the legacy Glue driver: TIN = provider picked; optional `msrmnt_prd_strt_dt` and `run_prd_end_dt` filters; blank period = legacy report-date rule on `EOC_AUDT_DT_QTRLY.RPT_DT`; EOC config join as legacy (see `data/metadata/templates.toml`). Vanderbilt still 22/22 text-equal.

## Open
- Least-privilege role (the app uses ACCOUNTADMIN from `.env`).
- Other report families in `PDFs/` (PCMH, THL, CY2024 performance) are not modelled.
