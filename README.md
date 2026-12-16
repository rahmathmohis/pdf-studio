# PDF Studio (pdfreport)

Metadata-driven PDF reports from Snowflake. **Everything the application uses lives in Snowflake**: report
templates, page layouts, chart settings, images, fonts and the source data. The repository holds code and the
one-time installer data only. All member data is synthetic.

| What | Where in Snowflake |
|---|---|
| Report templates (which pages, in which order, file name, footer, provider query) | rows `RPT_<NAME>` of `CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_MTDT_STG` |
| Page layouts (text, tables, spacers, images) | the same table, one sub-area per page section |
| Chart settings | `CRCA_ANTM_STG.CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` |
| Images and fonts | internal stage `CRCA_ANTM_STG.PDF_ASSETS` (`Images/`, `Fonts/`, `Thumbs/`) |
| Source data | `CRCA_ANTM_DX.*` |

Metadata is stored only in the two metadata tables. Versions use `EDL_SOR_CD`: `PST_ACTV`/`NA` live,
`PST_PREV` previous version (roll back), `DR_*` drafts, `PST_ARCH` archived.
The application keeps nothing locally except a throw-away download cache in the system temp folder.

## Run

1. Python 3.12+ and `python -m venv .venv`, then `.venv\Scripts\pip install -e .[dev]`.
2. Copy `.env.example` to `.env` and fill in account, user, role, warehouse, database and a PAT (never committed).
3. First time only, in an empty database: `pdfreport install` (tables, stage, metadata, templates, images, fonts, sample data).
4. `pdfreport designer` opens the web app (template library, studio, generate, data, assets).

`pdfreport doctor` checks the connection and that templates, images and fonts are in Snowflake.

## Commands

| Command | Purpose |
|---|---|
| `doctor` | connection and content check (read-only) |
| `install` | first-time setup: `init`, `load-metadata`, `templates`, `assets`, `seed` |
| `designer [--port N]` | the web app |
| `render --report NAME --tin T` | one PDF to the temp folder |
| `compare --candidate A --reference B` | text, spans, lines and pixel comparison with a reference PDF |
| `validate --template NAME --tin T` | check a PDF against Snowflake; everything is derived from the template's metadata (docs/VALIDATION.md). Also the **Validate** page and the Studio's Validate button |
| `init`, `load-metadata`, `templates`, `assets`, `seed` | the individual install steps (idempotent) |
| `assist-eval [--live]` | score the AI assistant |

## Speed

A report issues hundreds of small queries. `data/engine.py` runs them on a pool of connections, starts every query
of every page before the first page is built, and remembers answers; metadata is read in two queries per page
section. The 22-page interim report went from 3 min 47 s to about 35 s and still matches the reference PDF.

## Layout

    src/pdfreport/   config -> metadata -> data (engine) -> components -> charts -> layout -> writer; templates.py,
                     assetstore.py, designer/ (web app: server, session, catalog, jobs, static/)
    sql/ddl.sql      tables and the asset stage
    data/            installer inputs only: metadata/, seed/, images/ (never read at run time)
    tests/           offline tests (fake connections)
    docs/            ARCHITECTURE, METADATA_GUIDE, SEED, INFORMATIONAL, UI

## Tests

    .venv\Scripts\python.exe -m pytest tests
    node --test tests/js

## Pinned

`matplotlib==3.10.7` (3.11 lays chart text out differently and no longer matches the reference pictures).
