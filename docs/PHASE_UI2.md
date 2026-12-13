# UI Phase 2: studio shell and canvas core

What changed
- The Designer page is now a modular ES-module app under `designer/static/{css,js}` (no build step, no dependencies). The old single-file `app.js`/`style.css` are gone.
- Canvas: the preview pages are drawn with a clickable box over every metadata row. Click selects (Shift/Ctrl adds), drag reorders (one undo step), handles resize spacers and pictures, arrow keys nudge or walk the outline, Alt+Up/Down reorders, Ctrl+Z/Y/S/D, Delete, `[` `]` `\` toggle panels, `+ - 0` zoom, `?` lists shortcuts.
- Backend: the renderer can record where each row was drawn (`layout/tracking.py`, off unless asked). `/api/preview` returns those rectangles. `/api/op` takes a `revision` (stale pages are refused) and `batch` (all-or-nothing, one undo step).
- Left out on purpose: free x/y dragging of flow rows (their place is page, frame, order), and header text/logo dragging (Phase 3).

Proof (commands run)
- `pytest`: 110 passed. `node --test tests/js/interact.test.mjs`: 8 passed. `node --check` on every module: ok.
- `tools/check_tracking.py`: 22/22 pages identical with and without recording; 420 rectangles for 420 rows.
- `pdfreport all --reference ...`: PASS, 22 of 22 pages.
- Browser run against PDF_REBUILD: opened PDF_OVERALL_PAGE_INTERIM_REPORT, clicked a row (box, outline and inspector all selected), Alt+Down reordered it, Ctrl+Z restored it. Nothing saved or published.

Not yet done: drag-resize and drag-reorder by mouse were not driven in the browser (only click and keyboard); Phase 3 inspector grouping, palette, publish checks, compare.
