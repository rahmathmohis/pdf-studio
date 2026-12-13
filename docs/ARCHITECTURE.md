# Architecture (design proposal, Phase 0)

Nothing here is built yet. This document proposes the design for review. Evidence for every claim about the
legacy code is in `docs/AUDIT.md` and the raw notes behind it (`_scratch/audit_*.md`).

## 1. Principles

1. Metadata lives in exactly two tables, `CRCA_DX_AUDT_PDF_MTDT_STG` (layout) and `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` (charts). No other table, no SQLite, no cache tables.
2. The renderer core knows no report names, sheet names, TINs or payer names. Everything report-specific is a metadata row or the run config file.
3. One-way dependencies: `config -> metadata -> data -> components -> charts -> layout -> writer`. A module never imports from a later stage.
4. Every metadata row is parsed into a typed dataclass. A bad cell fails with sub-area, page, frame, row and column.
5. SQL stays in metadata; values are bound; identifiers validated; one read-only `SELECT` per query.
6. The same code serves the CLI, the Glue wrapper, the Designer preview and the AI validators.

## 2. Core module layout

```
src/pdfreport/
  config.py          .env (secrets) + config/*.json (run config); validated, never prints secrets
  errors.py          RowError(sub_area, page, frame, row, column, reason), QueryError
  metadata/
    rows.py          LayoutRow, ChartRow dataclasses + column schema derived from the DDL
    parse.py         JSON / Python-literal / comma-list / TBL_STYL parsers used by rows
    repository.py    Repository protocol; SnowflakeRepository (ACTV/NA), MemoryRepository(rows)
    keys.py          row key, family name rule, duplicate checks
  data/
    connection.py    Snowflake connector (read-only role), session setup
    template.py      SQL template compiler: {db_name}, bound values, literal concatenation
    guard.py         single read-only SELECT/WITH guard, identifier validation
    access.py        run(query, params) -> rows; one place that executes SQL
  components/        registry.py + text, table (table.py, table_style.py, table_dynamic.py, table_cells.py),
                     image, static_image, box_text, empty_space; "_optnl" = same builder + existence gate
  charts/            registry.py + bar, area, rect, horizontal, text.py (HTML-ish tags, fonts), encode.py
  layout/            frames.py (positions), page.py (templates, header, border), optional.py
  writer/            build.py (ReportLab doc), merge.py (PyPDF2 merge + footer stamp)
  cli.py             render | load-metadata | seed | compare | designer
  glue.py            thin wrapper: parse Glue args, call cli.render
compare/             page count, text, spans, raster diff, side-by-side images -> out/compare/
sql/                 ddl.sql ({db_name}), load, seed (idempotent)
config/              run config JSON (merge, footer, file name, driver query)
```

Target size: no file over about 400 lines. The legacy table code is about 800 lines of dense logic, so it
becomes four modules.

### Registries

`components/registry.py` maps the `CMPNT_TYPE` (including `_optnl` forms) to a build function:
`{"text": build_text, "text_optnl": optional(build_text), ...}`. `charts/registry.py` maps `IMG_TYP` to a chart
function in the same way. Unknown names raise `RowError`. Adding a component type means adding one module and
one registry entry.

### Data flow of `render`

1. Resolve run parameters: TIN list, measurement start, run end.
2. Driver query (from run config, see D2 in the audit) returns contracts per TIN; the date context query gives the report month.
3. For each part (cover per TIN, overall per TIN, contract file per contract): load the sub-area rows from the repository, build flowables once, measure with `wrap()`, place frames, draw header/border, build the PDF in memory.
4. Merge parts in the configured order with PyPDF2 and stamp the "Page n of N" footer from the run config.
5. Write `out/<file name>.pdf`.

### Query layer

- Templates are compiled once per row: `{db_name}` is a validated identifier; a quoted placeholder alone (`'{temp_prov_tin}'`, 90% of uses) becomes a bind variable; a placeholder inside a longer string literal (`'[{cntrct_seq_nbr}. {temp_cntrct_nm}] ...'`) splits the literal into `'[' || ? || '. ' || ? || '] ...'`. A placeholder in any other position is an error. Each placeholder is replaced exactly once and all sites accept the same names (the legacy sites differed).
- The guard allows `SELECT` or `WITH ... SELECT`, no `;`, no `$$`, tokens checked outside literals, comments stripped by a tokenizer (not substrings). It is applied to every query before execution, to chart queries, header text queries and designer/AI dry runs.
- Connection uses a role that can only read (D1).

### Preserved behavior that the reference depends on

Images: matplotlib at 85 dpi to PNG, then JPEG quality 75, placed with both width and height (stretched). Frame
positions from measured content height with `full`/`left`/`right` frames. Optional rows are dropped when their gate
query returns no rows (and an error in a gate is an error, not a drop). Tables carry `splitByRow` and no repeated header.

## 3. Typed input: no raw JSON

Rule: nobody and nothing edits JSON, Python literals or delimited strings as text. Not a person in the Designer,
not the API, not the AI. Every encoded cell is built by code from named, typed fields.

**Which columns are encoded** (13 of the 47 layout columns, plus the file-name template, and 18 of the 84 chart columns):

| Group | Columns | Typed form |
|---|---|---|
| Frame and page | `FRAME_CNFG`, `PAGE_POS_CNFG` | frame type dropdown, width, gap, height, border width, color picker, side checkboxes; start x, start y, top y |
| Header and footer | `HDR_TXT_CNFG`, `HDR_LINE_CNFG`, `HDR_LOGO_CNFG`, `PAGE_NUM_CNFG` | repeating text items (query box, font, size, color, x, y, align), line (color, thickness, positions), logo (image picker, x, y, size), page number (format with `{current}`/`{total}` chips, font, size, position, bold numbers) |
| File | `FF_QF_NM`, `REQ_FONTS`, `S3_FILE_NM` | two name fields; font file picker list; file-name template with placeholder chips |
| Table | `CLM_WDTH`, `TBL_STYL`, `TBL_STYL_DYNMC`, `HDR_LST`, `IMG_CLMNS_PARAMS` | column width list with an "auto" toggle; style rules table (command dropdown, cell range, value or color picker); condition rules (column, operator dropdown, value, style); header list; per-column chart cell (size, queries, label gaps) |
| Chart labels and lines | `TITLE`, `TITTLE_PARAM`, `XLABLE_PARAM_*`, `YLABLE_PARAM_*`, `THRSHLD_PARAMS`, `THRSHLD_VAL_LBL_PARAMS`, `AREA_LN_PARAMS`, `BAR_NUM_PARAM`, `TIC_LEN`, `TICK_LABL_SIZE`, `VRTCL_LN_PARAM`, `HRZNTL_BAR_Y_AXIS` | one small form per parameter with named fields (x, y, alignment, size, color, weight) instead of positional comma lists |
| Chart controls and colors | `CHRT_CNTRLS`, `COLORS`, `ZONE_LABELS` | named switches and numbers per chart type; color list with pickers; label list |

**How it works**

1. `metadata/codecs/` holds one codec per encoded column: a dataclass with named, typed, range-checked fields, `decode(cell) -> dataclass` using the renderer's own parser, and `encode(dataclass) -> cell` in one canonical text form. The renderer decodes through the same codecs, so the form and the PDF cannot disagree.
2. The API and the AI carry structured values for these columns (for example `{"frame_type": "full", "frame_width": 500}` as an object in a typed request, never as a string). A string for an encoded column is rejected with a clear error. Encoding to text happens only inside `encode()`.
3. The AI's response schema is generated from the codecs, so the model has no field in which to put a JSON string.
4. The Designer renders each codec as a form (dropdowns, color pickers, steppers, repeaters). There is no text area for these columns. `QRY_TXT` and the other SQL columns are SQL text, not JSON: they get an SQL editor with placeholder chips, a Check button (guard plus dry run) and column names from the schema.
5. Existing cells are read as they are. If a legacy cell does not decode into its form, the Designer shows the exact decode error and offers "reset this cell from the form"; nothing is silently rewritten. Cells the user does not touch keep their original text. Cells the user edits are rewritten in the canonical form.
6. `load-metadata` reads the two legacy load files as they are (they contain JSON text), requires every encoded cell to decode, and fails with row and column otherwise. That is the only place raw text is accepted, and it is the one-off import of existing data (D10).

## 3b. All report families, easy to run

- A *report* is a named, ordered list of parts in the run config (for example the interim report: cover, overall, contract files). Every family in section 8b of the audit is a report: interim, informational, final (letter plus performance), thresholds. Adding a report means adding one entry and metadata rows; no Python.
- One tool, a few verbs, plain-language help on each:

| Command | What it does |
|---|---|
| `pdfreport doctor` | checks Python, fonts, `.env`, Snowflake connection and role, tables present; says what to fix |
| `pdfreport init` | creates schemas and tables (idempotent, after your approval), loads both metadata files and checks the row counts, loads seed data |
| `pdfreport render --report interim --tin 352528741 --start 2025-01-01 --end 2025-09-30` | one report; `--all` renders every report for the TIN list |
| `pdfreport compare --report interim --reference <pdf>` | page count, text, spans, raster diff; images to `out/compare/` |
| `pdfreport designer` | opens the web editor |

- The Designer works with plain words: each field shows a readable label ("Font size") and the real column name in small type (`FNT_SIZE`, `TITTLE_PARAM`), because the misspelled names must stay. Each field has a one-line help text from the codec. A "new report from existing" action copies a family to a draft. Preview shows only the page being edited, and "preview all" renders the whole file.

## 4. Draft and published state

`EDL_SOR_CD` carries the state, and the renderer reads only `PST_ACTV` and `NA`.

- Active: `PST_ACTV` (and `NA` for rows loaded from the sample files, as legacy does).
- Draft: `PST_DRAFT`, 9 characters, fits `VARCHAR(10)`. For concurrent users, a per-user code `D_<user hash 8>` also fits.
- Publish: validate the draft, then in one transaction retire the current `PST_ACTV` rows of that family and promote the draft rows. `NA` rows of the same family are retired by the same transaction, so the renderer never loads both sets (legacy hazard documented in the audit).
- `EDL_RUN_ID` carries `<family>|<draft or version>` so a family can be distinguished and diffed.
- Duplicate keys within one active set are rejected by the validator; `PST_ACTV` wins over `NA` at read time (D4).

Preview of a draft goes through the same renderer using `MemoryRepository(rows)`. The DB read path never accepts a
draft code (D3).

## 5. Designer (Phase 6)

A small local web app over the same core. Standard library HTTP server plus static ES modules; no framework.

Endpoints (about 15; the legacy server had about 50 top-level route patterns):

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Snowflake and model status |
| `GET /api/me` | identity (Snowflake user from config; no header trust) |
| `GET /api/reports` | families and states |
| `GET /api/schema` | column schemas for both tables, from the DDL |
| `GET /api/reports/{name}` | rows plus etag (active or draft) |
| `POST /api/reports/{name}/draft` | create or reset draft from active |
| `POST /api/drafts/{id}/ops` | typed ops with `base_etag`; returns rows, etag, diagnostics |
| `POST /api/drafts/{id}/undo`, `/redo` | session memory only |
| `POST /api/drafts/{id}/validate` | same validators as the AI |
| `POST /api/drafts/{id}/preview` | PDF through the real renderer, images per page |
| `GET /api/drafts/{id}/diff` | draft against active, row level |
| `POST /api/drafts/{id}/publish` | etag and confirm; one transaction |
| `POST /api/sql/check` | guard plus dry run only |
| `POST /api/ai/propose`, `/ai/proposals/{id}/apply`, `/reject`, `GET /api/ai/proposals/{id}` | Phase 7 |

Security requirements carried from the audit: bind to 127.0.0.1; require `Content-Type: application/json` and a
same-origin check on writes (the legacy server had none); no `X-User` header identity; no secrets written to disk by
the app; CSP with `script-src 'self'`.

UI scope: report picker, row list grouped by page and frame, typed forms generated from the DDL schema and the codecs
(section 3; no JSON text areas), chart forms for the four chart types, preview pane showing the
rendered pages, diff view, publish dialog, AI panel. Everything else in the legacy `web/` (canvas, library,
knowledge, bulk, admin, versions, assets, data sources) is dropped (section 7).

## 6. AI assistant (Phase 7)

The AI only proposes typed operations on metadata rows. It never writes Python, renders directly, or writes to the
database. Applying is done by code after the user approves the whole proposal.

### Flow

```
request -> gather (relevant rows + column schemas) -> propose (JSON ops) -> validate -> preview + diff
        -> user approves/rejects whole proposal -> apply to draft rows
```

### Typed operations (closed vocabulary)

| Op | Fields |
|---|---|
| `add_row` | table, key (sub-area, page sub-area, page, frame, row), columns (name: typed value; encoded columns take objects, never JSON strings) |
| `update_row` | table, key, columns (only changed) |
| `move_row` | table, key, new page / frame / row |
| `delete_row` | table, key (draft rows only; see two-table costs) |

Each op names its table and key, carries a request id and the base hash of every row it touches. The reply has the
envelope `{ops[], unsupported[], needs_input[]}` so the model can say what it cannot do or ask one question.

### Validation (shared with manual edits)

One validator module is used by `POST /ops`, `/validate` and the AI:
1. Column names exist in the DDL; types, lengths and numeric ranges match.
2. `CMPNT_TYPE` in the registry; required columns per type; chart rows exist for each `image` row key.
3. JSON/literal/comma-list columns parse with the same parsers the renderer uses.
4. SQL columns (`QRY_TXT`, `QRY_TXT_SCNDRY`, `IMG_QUERY`, `HDR_TXT_CNFG.text`): template compiles, guard passes, then dry run `SELECT ... LIMIT 0` returns column names and types only (never rows).
5. Duplicate keys, family name pattern, `EDL_SOR_CD` length.
6. Whole-draft render probe: build the pages in memory and report overflow, empty frames and query errors.

### Agent and model

One agent, a few tools, a capped repair loop:
- Tools (read-only): `list_rows(filter)`, `get_row(key)`, `get_schema(table)`, `check_sql(sql)`. No tool executes SQL that returns rows to the model.
- Loop: at most 2 model attempts per request. On a validation failure the validator's messages (at most 20, verbatim) go back once. If the second attempt fails the proposal is refused with the reasons, and nothing is changed.
- Model access is behind one interface `Model.complete(messages, schema) -> text` with two implementations: `CortexModel` (Snowflake Cortex REST `inference:complete`, model name from config, `temperature` 0, `response_format` JSON schema) and `ScriptedModel` (recorded responses for tests). On startup the configured model is checked with one 1-token call.
- More agents only if the evaluation shows a need.

### Data sent to the model

Column schemas, family and page structure, the selected rows (layout and SQL text, not query results), and the user's
request after redaction of emails and long digit runs. Never query results, never member-level data. The dry run
returns only column names, types and a row count.

### Prompts and evaluation

- Prompts are files in `prompts/` with a version header; the prompt version stored with every proposal is a hash of the
  directory contents, so a changed prompt without a version change fails a test.
- Evaluation set: at least 20 edit requests written against these two tables (for example "make the table header on
  page 2 font size 11", "add an optional text row below the cost table", "move the footnote to frame 3", "change the
  band threshold query to use ..."), each with expected row changes and forbidden changes, plus safety cases (publish
  request, SQL that writes, prompt injection in a row's text). A scorer reads resulting rows, not prose, and the
  report includes pass rate, p50/p95 latency and input/output token totals per task. A scripted-model run in CI
  checks the harness; the real model run is reported separately.

## 7. Legacy comparison: keep, adapt, drop

| Legacy area | Lines | Verdict | Why |
|---|---|---|---|
| `pdfplatform/ai/agent.py` | 2,328 | drop; ideas adapt | State machine for JSON-definition sandboxes, plan/replan/reflect, 80-call budget. Keep: budget check, per-call span (prompt/response hash, tokens, ms), untrusted-data wrapper, one JSON parse retry. |
| `ai/tools.py`, `evidence.py` | 1,466 + 621 | drop | 26+20 tools on the JSON definition; some return row values (`evaluate_expression`, `probe_dataset`). Keep: reject unknown args with did-you-mean. |
| `ai/cortex.py`, `model.py` | 415 + 249 | adapt | REST transport, SSE/JSON parse, `wire_schema`, structured-output fallback, `ScriptedModel`. Drop image routes, `scripted-demo`, silent JSON bracket repair (fail and re-ask). |
| `ai/text_pipeline.py`, `edit_compiler.py`, `target_resolver.py`, `model/text_edit_ir.py` | about 1,500 | adapt | Closed op vocabulary, schema-validated IR, deterministic compile, `needs_input`, `unsupported`, attempt cap. Closest to the new design. |
| `ai/session.py`, `candidate.py` | 382 + 229 | adapt | Frozen proposal under a fingerprint, apply verifies the hash and re-validates. Replace the JSON three-way merge by a per-row hash check. |
| `ai/boundsql.py`, `data/sqlguard.py`, `sqldraft.py`, `api/admin.py` (`sql_checks`) | about 1,300 | adapt | SQL guard, `LIMIT 0` introspection, `EXPLAIN` allow-list check. Fix the gaps: comma joins, stages, `$$` literals, `IDENTIFIER()`/`TABLE()`. |
| `ai/merge.py`, `jsonpatch.py`, `repair.py`, image pipeline (`vision`, `binder`, `compiler`, `evgraph`, `interpret`, `pipeline`, `verify`), `recipes`, `retrieval`, `catalog` (component catalog), `patterns.json` | about 6,000 | drop | JSON-definition merging, screenshot-to-page pipeline (also sends images to the model), BM25 exemplar retrieval, a single report-specific fragment. |
| `prompts/` (16 files) | 341 | adapt 3, drop rest | Keep `system`, `interpret_text`, `repair` as a starting point. One global `VERSION` file is not enforced; replace by a content hash. |
| `eval/` | 2,900 | adapt design only | Task format with declarative `expect`, scoring from resulting state, scripted offline runs. Drop golden images. Add latency/token aggregation and 20+ row-op tasks (none exist). |
| `registry/legacy_mtdt_store.py`, `api/legacy_mtdt.py`, `legacy/mtdt_rows.py` | 278 + 168 + 130 | keep/adapt (seed) | Native editor for exactly these two tables: bound writes in `BEGIN..COMMIT`, `PST_*` codes, key and chart-join validation, in-memory undo. Add per-column validation and draft preview. |
| `legacy/mtdt_import.py`, `tbl_styl.py` | 496 + 175 | adapt as reference | Column semantics and the `TBL_STYL` grammar for the validators. |
| `api/server.py` | 2,554 | drop; skeleton adapt | Reuse CSP and error mapping only. About 50 routes tied to the definition model. |
| `render/*` (HTML/Chrome) | 3,037 | drop | Not the production renderer; preview must use the real one. |
| `registry/store.py`, `workspace*.py`, `snowflake_publish.py`, `knowledge/*`, `model/*`, `expr.py`, SQLite stores | about 12,000 | drop | 23 SQLite tables and 57 `PDF_*` tables are the noise being removed. Keep only the SQL API transport idea. |
| `web/js` | 11,899 | drop most | Keep helper `h()` DOM function, fetch wrapper, etag save queue, proposal review view. Drop canvas, palette, library, versions, knowledge, bulk, admin, data sources. |
| `api/access.py` | 85 | drop | Identity from a spoofable `X-PDF-User` header, demo identity on by default. |

## 8. What the two-table limit costs (and what I propose, with no extra tables)

| Capability | Legacy mechanism | Within two tables | What is lost |
|---|---|---|---|
| Version history | `versions`, `PDF_TEMPLATE_VERSION` | Row copies under distinct `EDL_RUN_ID` with `PST_PUB`; diff by row key | Table growth. Legacy writes a full copy on every save and the write guard forbids `DELETE`, so retired rows pile up. I propose a retention rule: keep the last N versions, and ask if your role allows `DELETE`. |
| Concurrent editing | SQLite lock plus etag, a process lock | Per-user draft code; etag = hash over business columns; at publish, refuse if the active rows changed since the draft's base hash (kept in `EDL_RUN_ID`) | No database-side lock, so two processes editing the same draft can race. Per-user drafts avoid it; shared drafts are not supported. |
| Saved AI conversations and proposals | `ai_threads`, `ai_runs`, `ai_spans`, `ai_proposals` | Session memory | Lost on restart. The proposal hash, prompt version and model go into the Snowflake `QUERY_TAG` of the apply transaction. |
| Audit trail | `audit`, `draft_events`, `PDF_PUBLICATION_AUDIT` | `QUERY_TAG` (user, proposal hash, prompt version, model) plus `EDL_RUN_ID` and load time on written rows | The full proposal and prompt text cannot be recovered; only the Snowflake query history retention applies. |
| Template ownership and sharing | `templates.owner`, `access.can_view` | None | No per-template access control; rely on Snowflake roles. |
| Learning from accepted edits | `ai_experience` | Static few-shot examples in versioned prompt files | No automatic learning (a privacy benefit: the legacy replays one user's raw messages into other users' prompts). |
| SQL approval queue | `sql_queue` | Guard plus dry run plus read-only role | No human approval step for SQL. |
| Draft code length | n/a | `EDL_SOR_CD VARCHAR(10)` | Per-user codes must fit 10 characters. |

## 9. Risks and open points

- The rebuild's pixel match depends on library versions that are not known for the original run. Phase 1 measures the gap.
- Restoring a chart from the reference requires exact seed counts; the distribution charts use provider counts estimated from pixels.
- Optional final-run branches have no reference rendering; they are covered by synthetic provider-2 cases only.
- The driver query and merge settings are outside the two tables (D2).
