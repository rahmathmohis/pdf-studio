# UI Phase 3: inspectors, data tools and publish workflow

- Inspector is grouped (Row, Data, Style, Table, Page/frame/header settings); open sections persist across redraws.
- TBL_STYL is a list of style rules (command, cell range, value, colour picker), not text.
- Field picker: "Show query columns" lists a row's query columns with their numbers (dry run, no rows read). New `/api/columns`.
- Add palette (Spacer, Text, Table) inserts after the selected row; new rows join the page part of their neighbours.
- Publish drawer: validator result, optional "Check queries" (dry run of every query, `/api/check`), changes versus Live or Previous (`/api/compare`, rows matched by page/frame/order), Publish and Roll back.
- Backend: `designer/review.py`, `Store.load_previous`.
- Still open: dragging header text/logo on the canvas; chart image recipe in the palette; Phase 4 polish.

Browser walk-through (live DB, then restored with `load-metadata`): edit a style rule, query columns, check queries 5/5, add spacer (auto-preview showed it), publish, compare with Previous, roll back.
