# Designer UI rebuild: Phase 1 blueprint

Status: audit and plan only. No UI code has been written yet.

## 0. Two things to confirm first

1. **Which backend.** The brief names the legacy `pdfplatform` backend (JSON template documents, ETags, 50+ routes, SQLite and `PDF_*` tables).
   The rebuild has no such backend: the Designer talks to a 100-line API over exactly two tables (`CRCA_DX_AUDT_PDF_MTDT_STG`, `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG`),
   as the master prompt requires. **I plan to build the new UI on the rebuild's backend and use the legacy `web/` only as the reference for look and workflow.**
   If you actually want the new frontend on the legacy backend, say so: that is a different project (and outside `rebuild/`).
2. **What "canvas" can mean here.** The legacy canvas edits free-position components (`x, y, w, h` per component, in an HTML iframe).
   In the rebuild, a component's place is *page, frame, row order*; frames are stacked and rows flow top to bottom. Only a few things have coordinates (header text, logo, page number, header line).
   So the canvas can **select, reorder (drag), resize (heights, widths) and insert**, but not free-drag a row to any x/y: that would change how the PDF is built, not just the editor.

## 1. What the legacy UI does (audit of `legacy_project/web`: 13,361 lines, 31 ES modules, no build step)

| Area | Legacy modules | Backend it needs | In the rebuild |
|---|---|---|---|
| Shell, router, navigation (Templates, Designer, Data, Assets, Bulk, Knowledge, Versions, Publish, Admin) | `main.js`, `icons.js`, `resize.js` | status, identity header | **Adapt**: sub-area picker, Designer, Preview and Publish, Versions. |
| Template library and creation | `library.js` | `/api/templates`, starters | **Adapt**: list sub-areas by report with draft markers; "new sub-area from existing" is a later item. |
| Canvas (iframe HTML preview, selection, multi-select, drag, nudge, resize, snap, page strip, zoom) | `canvas.js` 1,820, `interact.js`, `quickprops.js` | HTML render of a JSON definition | **Rebuild on the PDF renderer**: page images plus an overlay of row rectangles (section 4). |
| Component palette, patterns, design kit | `palette.js`, `patterns.js`, `designkit.js` | `/api/components`, `/api/patterns` | **Adapt**: palette of the 6 real component types plus saved-row "recipes" taken from existing rows. Design kit: drop (HTML strips). |
| Inspector, field forms, table designer, section matching | `props.js` 1,647, `itemforms.js`, `tabledesigner.js`, `sections.js`, `fieldpicker.js`, `combobox.js` | JSON-pointer patch, field catalog | **Adapt**: schema-driven forms (already exist) grouped into Common / Style / Data / Advanced; table style editor with a column grid; field picker over the source tables' columns. |
| Show-when / formulas / colour rules | `props.js`, `datasrc.js` | expression service | **Adapt**: the real equivalents are `TBL_STYL_DYNMC` (cell, row and format rules) and optional rows. No free formulas exist in the renderer. |
| Commands and history (typed commands, Batch, undo/redo, etag save queue) | `commands.js`, `state.js` | `/commands`, `base_etag` | **Keep the idea**: operations already typed with undo/redo; add batch and a revision check. |
| AI dock (whole-proposal review) | `aidock.js` 1,141 | `/api/ai/*` | **Adapt**: already built as a small box; make it a docked panel with a diff view and status. |
| Preview and Publish (checks, progress, rollback), Versions (list, compare, restore, retire), read-only view | `previewpub.js`, `versions.js`, `vreadonly.js`, `diag.js` | `/api/versions`, publish API | **Adapt**: publish checks = validator; one rollback level (`PST_PREV`). Compare = draft against published, and previous against published. No version list (see section 6). |
| Data sources, datasets, parameters, sample values | `datasrc.js` 691 | dataset registry | **Replace** by a read-only catalog of source tables and columns (names and types only, no values), to feed the field picker. |
| Assets | `assets.js` | `/api/assets` | **Adapt, small**: list files in `assets/Images` and `assets/Fonts` for the pickers. No upload. |
| Bulk PDFs, Knowledge, Legacy metadata import, Admin (users, usage, audit, settings) | `bulk.js`, `knowledge.js`, `legacymtdt.js`, `admin.js` | many | **Drop**. They depend on extra tables, Glue, or the legacy registry. The master prompt forbids registry, audit and cache tables and AWS writes. |

Domain nuances to keep visible in the UI: EOC interim, overall, care-category, cost-history, quality, distribution and Rx pages are just sub-areas here; the sub-area list should be grouped by report
(`config/reports/*.json`) and flag sub-areas used by no report (informational). Non-PHI rule: the UI shows layout, SQL text and column names only; the preview uses synthetic data.

## 2. Gaps in the current Designer (what you saw)

- No visual page: the preview is a separate drawer; you cannot click a component on the page.
- Forms only; no grouping into common and advanced properties, no table column editor, no field picker.
- No batch operations, no multi-select, no keyboard shortcuts, no dirty indicator beyond a disabled button, no diff before publish, no empty/loading/error states.
- Styling is minimal: no tokens, no hierarchy, no `tabular-nums`, and panels crowd each other below 1250 px.
- State is scattered (`state` object plus DOM reads); every edit re-renders everything.

## 3. Proposed structure (static ES modules served by the existing Python server; no bundler, no npm, no dependencies)

```
src/pdfreport/designer/static/
  index.html                shell markup only
  css/tokens.css            design tokens (section 5)
  css/shell.css  canvas.css  inspector.css  dock.css  components.css
  js/main.js                boot, router (#/sub-area, #/publish, #/compare)
  js/core/store.js          one state object, subscribe(), selectors; no DOM
  js/core/api.js            fetch wrapper, revision header, error mapping
  js/core/commands.js       typed commands -> /api/op, batch, undo/redo, dirty and conflict state
  js/core/keys.js           keyboard map, one place
  js/ui/dom.js              h() element helper (textContent only, never innerHTML)
  js/ui/shell.js  toolbar.js  statusbar.js  toast.js  dialog.js  icons.js
  js/canvas/page.js         page image, zoom, page strip
  js/canvas/overlay.js      row rectangles, hover, selection box, resize handles, snap guides
  js/canvas/interact.js     pointer routing, drag-to-reorder, resize, nudge (pure geometry, unit-tested)
  js/panels/outline.js      grouped page / frame / row tree with problem badges
  js/panels/palette.js      add component, recipes
  js/panels/inspector.js    Common / Style / Data / Advanced groups for the selected row
  js/panels/forms/*.js      field kinds: object, list, rules, table style, dynamic rules, chart cells, queries
  js/panels/assistant.js    AI dock: request, proposal diff, approve/reject, status
  js/panels/publish.js      checks, diff, publish, roll back
  js/panels/problems.js     bottom drawer: validator messages, click to select the row
```

No file over 400 lines. Same `h()` rule as legacy: no `innerHTML` with server strings.

## 4. State and command layer

- **Store** holds: sub-area, rows, selection (ids, multi), mode (select / insert), zoom, page, panel visibility, `revision`, `dirty`, `busy`, `problems`, `proposal`, `preview`.
  Components subscribe to slices; DOM is never the source of truth.
- **Commands** are plain objects `{type, args}` with the four existing row operations plus `batch` (new: a list applied as one undo step, server side `Draft.batch` already exists).
  Every command goes through one `dispatch()` that: sends, receives the new view, updates the store, and reports failure with the row and column named.
- **Undo/redo** stays server side (session). The UI shows what Undo will do (label of the last operation).
- **Revision**: the server returns a `revision` number with every view; a request carrying a stale revision is refused with a clear "changed elsewhere" message (this replaces the legacy ETag; it also protects against two browser tabs).
- **Dirty**: draft differs from the last saved draft; shown in the toolbar and the title, and on leaving the page.
- **Canvas geometry** comes from the renderer, not from guesses: the layout step records, for each row, the page number and rectangle it was drawn in (wrap each built flowable with a recorder at `layout/part.py::_content`).
  New API `GET /api/layout` returns `[{row_id, page, x, y, w, h}]` for the draft preview; `GET /preview/<n>.png` already serves pages (raise to 2x for zoom).
  The overlay draws those rectangles over the page image; click selects the row, drag reorders (`move_row`), handles change height or width (`SPC_HGHT`, `IMG_HGHT`, `CLM_WDTH`, `ELMNT_WDTH` as applicable), arrows nudge spacers and header positions.

## 5. Design system (CSS custom properties, light studio theme)

- Surfaces: `--surface-0` (app), `--surface-1` (panels), `--surface-2` (cards and menus), `--surface-canvas` (grey pasteboard); elevation `--shadow-1/2/3`; hairline `--line` 1 px.
- Spacing scale `--s-1..--s-8` (2, 4, 8, 12, 16, 24, 32, 48); radius 4 and 8; one type scale (12, 13, 14, 16, 20); `font-variant-numeric: tabular-nums` on every number cell, token `.num`.
- Semantic status tokens: `--ok`, `--warn`, `--bad`, `--info`, each with `-bg` and `-text` for contrast; band tokens for report quality and cost bands (acceptable, commendable, below) used in the preview legend and table-rule swatches.
- Focus ring on everything keyboard reachable; targets at least 28 px; contrast checked (4.5:1 text).
- Layout: top toolbar; left rail (outline and palette, collapsible); centre canvas; right inspector (collapsible); bottom problems drawer; assistant and publish as right-hand drawers, so the canvas stays the widest element. Panel sizes persist in `localStorage` (layout only, no data).

## 6. Where the two-table rule limits the UI

- **Versions**: only the live version and one previous (`PST_PREV`); the Versions screen becomes "Live / Previous / Draft" compare and restore, not a history list.
- **Roles, users, audit**: no identity tables; the page binds to 127.0.0.1 and uses the `.env` role. Audit is the Snowflake `QUERY_TAG` and `EDL_RUN_ID`.
- **Assets and bulk runs** are files and CLI, not screens.

## 7. Backend assumptions to verify in Phase 2

1. A flowable recorder can capture each row's page and rectangle without changing the PDF bytes (checked with the existing `compare`: 22 of 22 pages must still pass).
2. Multi-page rows (tables that split) report one rectangle per page; the overlay handles several rectangles per row.
3. Rows built from a failing query have no rectangle: the overlay shows them in the outline with the error.
4. The in-browser module loading works with the current static server (it serves any file under `static/`; MIME types for `.js` and `.css` come from `mimetypes`: to be checked on Windows).
5. A source-column catalog from `INFORMATION_SCHEMA.COLUMNS` (names and types only) is available to the Designer's role.

## 8. Phases

| Phase | Delivers | How it is checked |
|---|---|---|
| 2 Shell and canvas core | tokens and shell, store, API client, command layer with batch and revision, geometry API, page canvas with selection, reorder, resize, nudge, keyboard map | Python tests for the new API and the recorder (compare stays 22/22); `node --check` on every module and node unit tests for `interact.js` and `store.js`; browser run against the live database |
| 3 Inspectors and workflows | grouped inspector, table style and dynamic-rule editors, field picker, palette and recipes, assistant dock with diff, publish checks and compare, problems drawer | same, plus a browser walk-through of: edit, undo, assistant proposal, publish, roll back |
| 4 Verify and polish | contrast, overflow, empty/loading/error states, narrow-screen behaviour, dirty-leave guard, docs | screenshots at 1280 and 1920 widths, console clean, all tests |

## 9. Decisions I need from you

1. Confirm: build on the rebuild's two-table backend (section 0, item 1).
2. Confirm the canvas scope (item 2): select, reorder, resize, insert; header and logo positions draggable; no free x/y for flow rows.
3. Which legacy screens do you still expect? My default drops Bulk, Knowledge, Admin and the dataset registry (section 1).
