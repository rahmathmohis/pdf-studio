# pdfreport

Rebuild of the Episodes-of-Care PDF report platform. A report's layout and charts are rows in two Snowflake tables;
Python only reads them, runs their queries, and draws. All member data is synthetic.

## Set up

1. Python 3.14 (3.11+ should work), then:

       python -m venv .venv
       .venv\Scripts\pip install -e .[dev]

2. Copy `.env.example` to `.env` and fill in the Snowflake account, user, role, warehouse, database and a PAT.
   `.env` is git-ignored; nothing in the code prints it.
3. `pdfreport doctor` checks the environment and connection (read-only).

## One command

    pdfreport all --reference "path\to\reference.pdf"

runs, in order: `init` (create database, schemas, tables; never replaces anything) -> `load-metadata` -> `seed` ->
`assets` (copy Calibri/Arial from Windows, DejaVu from matplotlib) -> `render` (TIN 352528741) -> `compare`.
It stops at the first failing step and exits non-zero.

## Commands

| Command | What it does |
|---|---|
| `doctor` | environment and connection check |
| `init [--dry-run]` | create the database, schemas and tables from `sql/ddl.sql` |
| `load-metadata [--dry-run]` | load `data/metadata/*.txt` into the two metadata tables |
| `seed [--spec ...] [--dry-run]` | write synthetic source rows (`data/seed/*.toml`); replaces only its own rows |
| `assets` | copy fonts into `assets/Fonts` (git-ignored) |
| `render --tin T [--report interim\|thresholds\|final_letter]` | write a PDF to `out/render` |
| `compare --candidate A --reference B` | page count and size, text, spans, lines, pixels; images in `out/compare` |
| `all --reference B` | all of the above in order |
| `assist-eval [--live]` | score the AI assistant on `eval/assistant_tasks.json` (docs/PHASE7.md) |
| `designer [--port N]` | studio page: click rows on the page, edit, preview, review changes, publish, roll back (docs/PHASE_UI2.md, PHASE_UI3.md) |

## Layout

    config/reports/   report order and file names (6 fields each)
    data/metadata/    the two metadata sample files
    data/seed/        synthetic data specs
    sql/ddl.sql       tables, with row access clauses removed (changes listed in docs/AUDIT.md section 10)
    src/pdfreport/    config -> metadata -> data -> components -> charts -> layout -> writer, plus compare
    tests/            offline tests (no Snowflake needed)
    docs/             ARCHITECTURE, AUDIT, BASELINE, SEED, PHASE4, METADATA_GUIDE

Add or change a report: `docs/METADATA_GUIDE.md`.

## Tests

    .venv\Scripts\python -m pytest tests

Offline; they use in-memory metadata and a fake connection.

## Pinned versions

`matplotlib==3.10.7`: 3.11 lays chart text out differently and no longer matches the reference pictures.
