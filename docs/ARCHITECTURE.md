# Architecture

## Principles
1. **Snowflake is the only store.** Templates, page layouts, chart settings, images, fonts, thumbnails and source data are
   in Snowflake. The repository contains code and one-time installer data (`data/`, `sql/`). Nothing is read from local
   files at run time except a throw-away download cache of the image/font stage (system temp folder).
2. **Metadata only in the two metadata tables.** `CRCA_DX_AUDT_PDF_MTDT_STG` (layout, and templates as `RPT_*` rows) and
   `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` (charts). State and versions live in `EDL_SOR_CD`.
3. **One-way dependencies:** `config -> metadata -> data -> components -> charts -> layout -> writer`; `templates.py`
   and `assetstore.py` sit beside them; `designer/` (the web app) uses all of them.
4. **The renderer knows no report, sheet, TIN or payer.** Everything report-specific is a metadata row.
5. **Typed input.** Encoded cells (JSON/literals) are produced from typed fields by `designer/codecs.py`; nobody edits them as text.
6. **SQL safety:** every stored query is compiled with bound values and guarded as one read-only SELECT before it runs.

## Template model (`templates.py`)
Sub-area `RPT_<NAME>`: one `report` row (provider query in `QRY_TXT`, file name in `S3_FILE_NM`, title/description/category
as JSON in `FF_QF_NM`, footer JSON in `PAGE_NUM_CNFG`) and one `report_part` row per part (`PAGE_SUB_AREA_NM` = page section,
`ALGNMNT` = `provider` or `contract`, `ROW_ORDR` = position).

## Versions (`designer/store.py`)
`PST_ACTV`/`NA` live; a draft code (`DR_*`) is invisible to the renderer; publishing moves live rows to `PST_PREV` and the
draft to `PST_ACTV` in one transaction; roll back swaps them; `PST_ARCH` retires a template. Each write sets `QUERY_TAG`.

## Speed (`data/engine.py`, `layout/part.py`)
Report SQL runs on a pool of connections (logins serialized, one retry on a broken connection). Before the first page is
built every query of every part is started (`prefetch_part`), table chart-cell queries as soon as their table rows arrive.
Identical (SQL, bound values) share one execution. Metadata is read once per page section. The Designer keeps one engine
for its lifetime, so re-previews only run queries whose text changed.

## Web app (`designer/`)
Standard-library HTTP server bound to 127.0.0.1; POSTs need the `X-Designer` header. `session.py` is the application
(no HTTP in it); `catalog.py` builds the library; `jobs.py` runs PDF generation and thumbnails in the background
(thumbnails are cached on the stage under `Thumbs/`, keyed by a hash of the template and its first page). Static front end in `designer/static/`.
