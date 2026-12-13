# Phase 4: the rebuilt renderer

`pdfreport render --tin 352528741` renders the reference provider's interim report (cover, overall page, four contracts) and
`pdfreport compare` judges it against the reference PDF.

## Measured result (`pdfreport compare`, reference provider, synthetic seed)

PASS on all 22 pages: same page count and size; identical extracted text on every page; every text span within 1 pt with the
same font, size and colour; every drawn line and rectangle within 1 pt with the same colour and width; at most 0.5% differing
pixels at 150 DPI (a pixel differs when any channel differs by more than 16 of 255). No exclusions are used.

Differing pixels per page: p1-3 0.00%, p4 0.04%, p5 0.14%, **p6 0.45%**, p7 0.00%, p8 0.02%, **p9 0.37%**, p10 0.05%, p11 0.27%,
p12-13 0.00%, p14 0.03%, p15 0.20%, p16 0.15%, p17-22 0.00%. Page 6 (0.45%) is closest to the limit.
Side-by-side and diff images are in `out/compare/`. The edge provider (900000001) also renders (no reference exists for it).

## What made the match possible

- **matplotlib 3.10.7, not 3.11.** 3.11 lays text out with libraqm (ligatures such as "ti", different line spacing). The reference
  charts have neither. Versions 3.7.5, 3.8.4, 3.9.4 and 3.10.7 draw identical charts for this report, so 3.10.7 is pinned
  (it has Python 3.14 wheels). Measured on the chart pictures of contract 1: rect chart 9.3% -> 0.9% differing pixels, histogram 8.4% -> 0.4%.
- The remaining differences are the provider-bar chart (reference bar heights are read from pixels) and anti-aliasing.
- The rebuilt pages were also compared with the unmodified legacy renderer (Phase 1) while matplotlib 3.11 was installed: 22 of 22
  pages were pixel-identical.

## Layers (one-way: config -> metadata -> data -> components -> charts -> layout -> writer)

| Layer | Modules |
|---|---|
| metadata | `rows.py` (typed row, fails with sub-area/page/frame/row/column), `settings.py` (header, footer, page and frame settings), `repository.py` (reads `PST_ACTV` and `NA`, `PST_ACTV` wins), `parse.py` |
| data | `template.py` (placeholders -> bind markers), `guard.py` (one read-only SELECT), `access.py` (the only place SQL runs) |
| components | `registry.py` plus `text`, `table` (+`table_style`, `table_dynamic`), `box_text`, `images` (image, static_image), `spacer` |
| charts | `registry.py` plus `bar`, `area`, `rect`, `horizontal`; shared `text`, `params`, `fonts` |
| layout | `frames.py` (positions), `frames_draw.py` (borders, header), `part.py` (templates and story) |
| writer | `build.py` (one document, footer), `numbers.py` (a part's own page numbers) |
| other | `report.py` (report definition in `config/reports/*.json`, `render`), `compare/` (structure, raster, run), `assets.py` |

Largest file: 304 lines (`charts/bar.py`).

## Deliberate differences from the legacy renderer

1. SQL is bound, not formatted: a quoted placeholder is one bind marker; a placeholder inside a longer literal is split into a concatenation; `$$...$$` text is accepted as a literal; a stored query that is not one SELECT is refused.
2. A header text query, an optional-row gate or a chart query that fails is an error (legacy drew the SQL text, dropped the row, or skipped the chart).
3. Only components that read a query result run `QRY_TXT` (text, table, box_text, static_image). Legacy also ran it for image and spacer rows.
4. Unknown component or chart type, a frame without `FRAME_CNFG`, a missing image file and a left/right pair that needs a new page are errors that name the row. `text_with_vline`, `horizontal_line` and `vertical_line` are not ported (unused in the metadata; `text_with_vline` cannot work as written).
5. One ReportLab document for the whole report; the "Page n of N" footer is stamped when the page count is known (skip pages from the report definition). A part with its own `PAGE_NUM_CNFG` numbers its own pages; `bold_numbers` replaces the hard-coded bold of the thresholds report.
6. Empty `ALGNMNT` means left (legacy crashed on it). `S3_FLDR_PTH`, `S3_FILE_NM` and `FF_QF_NM` are not read: the output name comes from the report definition.
7. No Glue, S3, e-mail, batching or threads.
8. `\uXXXX` text in chart labels is converted (legacy's attempt raised and was swallowed). Chart metadata errors name the row and column.

## Other families (rendered, not compared: no reference PDFs exist)

- `thresholds` renders one page, but the table bodies are empty because the seed has no threshold data (Phase 5 seed work).
- `final_letter` renders three pages.
- Informational: the report definition is not written; the seed has no informational contracts.
- Four pictures are missing from the reference and replaced by labelled placeholders made by `tools/make_placeholder_images.py`:
  `GREEN_avg_epsd_cost.png`, `No_Data_Available_Cost_Band.png`, `No_Quality_Link_Shared_To_Gain.png`, `Wellpoint_Logo.jpg`.

## Commands

    pdfreport assets                                  # copy Calibri, Arial, DejaVu into assets/Fonts
    pdfreport render --tin 352528741 [--report interim|final_letter|thresholds]
    pdfreport compare --candidate out/render/<file>.pdf --reference <reference.pdf>

Dev tools: `tools/chart_vs_reference.py` (one contract's charts against the pictures embedded in the reference),
`tools/diff_regions.py` (where a page's differing pixels are), `tools/check_charts.py` (legacy against new charts, pixel by pixel).
