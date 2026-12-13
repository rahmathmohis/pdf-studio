# Phase 6: the Designer

`pdfreport designer [--port 8765]` opens a local web page (127.0.0.1 only). It reads and writes only
`CRCA_DX_AUDT_PDF_MTDT_STG` and `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG`.

## Audit of the legacy `web/` and `pdfplatform/` (44,000 lines)

| Legacy part | Decision | Why |
|---|---|---|
| `api/server.py` on the standard library (`ThreadingHTTPServer`) | keep the idea | no web framework needed; new server is 80 lines |
| `web/js/itemforms.js`, `props.js` (one form per component) | keep the idea | new forms come from one schema (`designer/schema.py`) |
| `model/commands.py` (typed commands, undo) | keep the idea | `designer/draft.py`: set_field, move_row, add_row, delete_row, duplicate_row, undo, redo |
| `registry/` (store, workspace, versions, publish, SQLite) | drop | needs tables and files beyond the two; draft and version live in `EDL_SOR_CD` |
| `render/html.py` (second, HTML renderer) | drop | preview uses the real PDF renderer, so what you see is what is published |
| `canvas.js`, `interact.js`, `resize.js` (drag on a page) | drop | positions are numbers in the rows; forms are enough for this phase |
| `ai/`, `aidock.js`, `knowledge/` | postponed | Phase 7 |
| `themes`, `thumbs`, `admin`, `glue_local`, `legacy_mtdt`, `library`, `bulk`, `patterns` | drop | not needed to edit and publish two tables |

## How it works

- **Draft**: opening a sub-area loads your saved draft (rows with `EDL_SOR_CD = DR_MAIN`) or, if there is none, a copy of the published rows.
  Edits happen in memory, through typed operations only, with undo and redo in the session. **Save draft** writes the rows with the draft code in one transaction.
  The renderer ignores them, because it reads only `PST_ACTV` and `NA`.
- **Preview**: renders the sub-area's report part through the real renderer, using the in-memory draft instead of the tables (nothing is written), and shows the pages.
- **Validation**: one validator for every edit. It parses each row the way the renderer does (typed row, component known, settings, table style), compiles each query and
  applies the read-only guard, checks every `image` row has chart settings with a known chart type, and checks keys are unique. Publish is refused while any problem remains.
- **Publish**: one transaction: rows that are `PST_PREV` are deleted, the live rows (`PST_ACTV`, `NA`) become `PST_PREV`, and the draft rows become `PST_ACTV`.
  **Roll back** swaps `PST_ACTV` and `PST_PREV` in one transaction. So the last publish can always be undone, with no extra table.
- **No JSON typing**: header text, frame, page position, logo, page number, font list, table headers, table style rules, data-driven rules, chart cells and extra
  queries are forms (`designer/codecs.py`). Keys the form does not know are kept and written back unchanged. SQL is typed as SQL.
- The page only calls the server with a custom header, so other web pages cannot post to it.

## Measured

- Round trip: all 190 stored JSON/list/style values in the sample metadata decode to form values and encode back to the same content (test `test_every_stored_json_value_survives_decode_then_encode`).
- Every one of the 8 published sample sub-areas passes the validator with 0 problems (test `test_published_sample_rows_have_no_problems`).
- Against the live database (PDF_REBUILD), thresholds sub-area: changed a table style rule (font 11 -> 13) in a draft; the renderer still produced size 11.0 after **Save draft**,
  13.0 after **Publish**, and 11.0 again after **Roll back**. A query changed to `DROP TABLE x` was flagged and publishing was refused; undo cleared it.
  I then deleted my test rows and re-ran `load-metadata`, so the database is back to the sample state.
- In the browser pane: opened the thresholds sub-area, edited the header size from 14 to 22 in the form, and the preview showed the larger title with nothing saved.
- 82 offline tests pass (20 new: codecs, draft operations, validator, server routes and header check, publish transaction and rollback on failure, draft-name rules, preview overlay).

## Where the two-table limit costs something

- **History**: only one earlier version (`PST_PREV`) is kept, and the next publish overwrites it. Who changed what and when is not recorded (`EDL_RUN_ID = DESIGNER` only says a Designer wrote it).
- **Concurrent editing**: one draft name per sub-area (`DR_MAIN`). Two people editing the same sub-area would overwrite each other's saved draft. Other draft names (up to 10 characters) work through the API but the page uses the default. There is no lock.
- **Publishing a sub-area while someone renders** is safe (one transaction), but a report that uses several sub-areas is published one sub-area at a time, not as a whole.
- **`load-metadata`** adds `NA` rows again; a row you deleted in a draft and published will come back under `NA` when it runs, because a published row only hides an `NA` row with the same key.
- **Saved AI conversations** (Phase 7) have nowhere to live; they will stay in the browser session.

## Not done

- No drag-on-page editing, no side-by-side diff of draft against published, and no page-by-page thumbnails: the preview shows the pages and the outline marks rows with problems.
- No login: anyone who can reach 127.0.0.1 on the machine can use the page. It uses the `.env` role (ACCOUNTADMIN here); a least-privilege role is still open.
- Chart rows are edited as plain fields (every column of the chart table), not yet with per-chart-type forms.
- The informational sub-areas can be edited but not previewed: no report definition uses them.
- Inserting a row of another component type copies nothing: new rows start as an `empty_space` and you change the type in the form.
