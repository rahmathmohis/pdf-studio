# Phase 0 audit: legacy PDF report platform

Status: Phase 0 (discovery). No rebuild code exists yet. Every statement below was either measured by a
command run in this session or read from the cited file and line. Items marked **UNSURE** are not verified.
Legacy source paths are relative to `legacy_project/`. Raw agent notes behind this audit are in
`_scratch/audit_*.md` (not part of the repo).

## 0. Decisions I need from you (everything else I decided and recorded)

| # | Question | Recommendation |
|---|---|---|
| D1 | Snowflake account, user, auth method, role, warehouse, database. Not yet provided. | Needed before Phase 2. Nothing runs against Snowflake until you approve the target DB and schemas. |
| D2 | Report run settings (merge order, "Page n of N" footer, output file name) live in `CRCA_DX_EOC_INTRM_MERGE_PDF_SHEETS.json`, and the contract list query (driver) is hard-coded in the legacy runner. Neither fits the two tables (section 8). | Keep one report run config JSON in `config/`, holding the merge settings plus the driver query as SQL text. It is not layout, so rule 1 holds. Alternative: put them in existing JSON/text columns of a pseudo sub-area, which needs your approval. |
| D3 | Draft preview. The production renderer reads only `PST_ACTV` and `NA` (rule 3). | The repository has two sources: Snowflake (ACTV/NA only) and in-memory rows. Designer preview feeds draft rows in memory through the same renderer. The DB read path never sees draft codes. |
| D4 | `PST_ACTV` and `NA` rows for the same key. Legacy takes whichever row comes first for charts, and loads both for layout. | Validator rejects duplicate keys within one active set; at read time `PST_ACTV` wins over `NA` for the same key. |
| D5 | Source rows need `EDL_CLNT_ID`, `EDL_TNNT_ID`, `EDL_LOAD_DTM`, `EDL_INCRMNTL_LOAD_DTM` (NOT NULL, no default). The load files have no EDL columns. | Values come from config (`EDL_CLNT_ID`, `EDL_TNNT_ID`); the load timestamps are set at load time. Seed data uses the same ids so the SMRY to CNFG join works. |
| D6 | May the reference PDF be copied into `rebuild/reference/`? `compare` needs it. A clean checkout cannot pass `compare` without it. | Keep it outside git; `compare --reference <path>` takes the path. `.gitignore` already excludes `reference/`. |
| D7 | Provider org name and TIN (Vanderbilt University Medical Center, 352528741) are on every page. Rule 5 covers members only. | Keep them: exact text matching needs them. Tell me if you want them synthesized too. |
| D8 | You asked for all the other PDF files too (informational report, final letterhead report, thresholds). The samples contain their metadata (section 8b), but I have only the interim reference PDF and only the interim merge JSON. Without a reference PDF I cannot show "match exactly" for them. | Send, per family, the reference PDF and its merge JSON if you have them. If not, I will render them from the same code, check them against their metadata and look at every page, and report them as "renders, unverified against a reference" and not as matching. |
| D9 | The thresholds PDF draws page-number digits in bold. Legacy does this with a hard-coded check on the sub-area name (`PDFGenericFramework.py` L534-581). That cannot stay in code, and `PAGE_NUM_CNFG` has no key for it. | Add one optional key (`bold_numbers`) to the existing `PAGE_NUM_CNFG` column. Editing the sample value for that one row is a change to legacy data, so I need your approval. Alternative: leave the numbers regular, and the page will not match. |
| D10 | "No raw JSON": I will not accept JSON text in any edit path (Designer forms, API, AI operations). See `ARCHITECTURE.md` section 3. The two legacy load files do contain JSON cells, and `load-metadata` must read them as they are. The run config (merge settings, driver query) stays a file in the legacy format, validated on load. | Confirm that reading the existing load files and the run config file is acceptable under this rule. |

Assumptions already recorded (change them if you disagree):
- Tokens `NULL` and `null` (any case) and empty cells in the load files mean SQL NULL. The files hold 4,669 `NULL`, 1,683 `null` and 6,956 empty cells in the layout file.
- Calibri comes from the Windows fonts folder (you approved). Version 6.27. I verified its advance widths against the PDF: 1,293 of 1,293 text spans match. The 36 spans differing by more than 0.15 pt are numbered-list items such as "1. Asthma…" with a constant 3.5 pt offset, which is a leading character or spacing quirk, not a font difference (to be confirmed in Phase 4).
- Static images are cut from the reference PDF where needed (you approved). Chart images are not cut. They are drawn from data.
- The merge JSON was added by you and is at `assets/config/CRCA_DX_EOC_INTRM_MERGE_PDF_SHEETS.json`.
- The Glue helper modules (`ReduceReuseRecycle`, etc.) are skipped (you approved).

## 1. What was found

| Input | Found | Notes |
|---|---|---|
| Reference PDF | yes | 22 pages, Letter 612x792, PDF 1.5. Producer `PyPDF2`. No Creator or ReportLab string survives the merge. |
| `ALL_DDL.sql` | yes | PART 2 = 12 source tables + 2 metadata tables (lines 1418-2077). Everything is hard-coded to `D01_CRCA`. Every table ends with `WITH ROW ACCESS POLICY D01_IAM.IAM_RSTRCTD_POLICY.RP_TNNT_ACCESS ON (EDL_TNNT_ID, EDL_OFSHR_ACSBL_IND)`. |
| `legacy_project/` | split from `all_files.txt` | 411 files, matching the 411 headers. Read-only. |
| Metadata samples | yes | Layout: 357 data rows x 47 columns. Charts: 14 rows x 84 columns (earlier "358/15" counts included blank lines). |
| Framework files | yes | `PDFGenericFramework.py` 5,358 lines, `PDFGraphFramework.py` 2,323 lines. |
| Fonts | partial | Windows has `calibri.ttf`, `calibrib.ttf`, `calibrii.ttf`, `calibriz.ttf`, `calibril.ttf`, `calibrili.ttf`. Helvetica is the PDF base-14 font (ReportLab built in, no file). `DejaVuSans` ships with matplotlib. `Helvetica.ttf` and `arial.ttf` appear in `REQ_FONTS` but are only needed if the data uses them (see section 6). |
| Logo, watermark, status images | no files | Cut from the reference PDF. The embedded static images are: 559x559 (cover logo), 64x112, 321x33, 328x31, 467x35, 471x235 (see section 9). The 13 legacy file names in the metadata are in section 9. |
| Merge config JSON | yes (added by you) | Keys: `ORDER`, `PAGE_SKIP`, `PAGE_FOOTER_TEXT`, `X_POS`, `Y_POS`, `FONT_SZ`, `FONT_CLR`, `FONT_NM`, `FILE_NAME`, `ADITIONAL_PAGE_COUNT` and S3 paths. |
| Glue helper modules | no | Skipped by decision. They are used for logging, site-packages and the Snowflake connection only. |

Engine confirmation: the reference fonts are TrueType subsets with the prefix `AAAAAA+` (ReportLab's subset naming), the
Producer is PyPDF2, and charts are embedded as raster images. The venv pins ReportLab 5.1.3, matplotlib 3.11.2,
PyPDF2 3.0.1, pandas 3.1.2, Python 3.14.7. The legacy versions are unknown, so chart pixels may differ slightly: Phase 1 measures this.

## 2. What the legacy actually does

Pipeline of the vendored job (read in full; line numbers from `PDFGenericFramework.py` unless noted):

1. For each provider TIN and contract, a driver query joins `VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY` with `VB_DX_EOC_CNFG_QTRLY` (L4744-4756; hard-coded SQL in Python).
2. Layout rows are read with `SELECT * FROM <db>.<stg>.CRCA_DX_AUDT_PDF_MTDT_STG WHERE pdf_sub_area_nm = '<x>' AND EDL_SOR_CD IN ('PST_ACTV','NA') ORDER BY page_nmbr, frm_num, row_ordr` (L4165-4170 and L4811). Chart rows use the same predicate keyed by (pdf, page_sub_area, page, frame, row) (`PDFGraphFramework.py` L582, 1239, 1715, 2109).
3. Per PDF sub-area, the file-level config comes from the first row; per page `PAGE_POS_CNFG` from the page's first row; per frame `FRAME_CNFG` from the first non-null row. Header text, line and logo configs come from all rows.
4. Each row's `QRY_TXT` is formatted with `str.format` and run. A first pass builds the flowables to measure each frame height; a second pass builds them again for output (queries and charts run twice).
5. Frames are positioned from measured heights (`full`, `left`, `right` types), then `doc.build`.
6. A separate merge job joins the cover, overall page and contract PDFs with PyPDF2 and stamps "Page n of N" from the merge JSON.

Run unit: one PDF per (TIN, contract) for `EOC_PDF_INTERIM_CNTRCT_LVL_PAGE` (5 pages), one cover and one overall PDF per TIN.

## 3. Noise to remove

| Area | Legacy lines | Why it goes |
|---|---|---|
| AWS Glue, Spark, boto3, S3 download of fonts and images, dual-bucket upload | 30, 36-39, 77-90, 306-458, 997-1060, 4082-4143 | No AWS (rule 6). Fonts and images are local files. |
| Email on failure | 2965-3129, 5299-5320 | No email (rule 6). The legacy even ends "successfully" after failures; the rebuild fails loudly. |
| Threads, Spark executor mode, pickle, psutil, retry | 41-75, 244-262, 4308-4627, 4962-5241 | Single-process local run. |
| Two-pass build with query and chart caches | 195-214, 1230-1308, 2229-2370, 3283-3311 | Exists only because each query and chart runs twice (height pass, then build). Rebuild builds each flowable once and measures it. |
| `etl_sfn_parms`, `resolve_param`, header SQL fallback, unused margins, overflow templates `_1` to `_19`, debug file path, `include_headers` | 306-332, 792-814, 3254-3257, 3957-4028, 1964-1980 | Unreachable or unused. |
| Hard-coded report logic: bold page numbers for `PDF_ACPTBL_CMNDL_THRSHLDS_ANL`, skip rule for `PDF_FNL_LETTER_HEAD_PAGE` in month 8, calibri family name | 534-581, 3318-3325, 4460, 5157, 1063-1075, 1931 | Violates "report-agnostic core". Moves to config or metadata. |
| Component types never in the data: `horizontal_line`, `vertical_line`, `text_with_vline`, alias `spacer` | 2531-2643 | Not present in the 357 sample rows. `text_with_vline` is broken in legacy (its `QRY_TXT` is both executed as SQL and used as display text). Dropped under "no legacy fallbacks the data does not use". |
| Layout columns never read or never populated | `V_ALGN`, `IMG_PTH`, `ELMNT_LNGTH`, `LINE_CLR`, `LINE_THCKNSS` | No value in any sample row; the first three are never read by code. Columns stay in the DDL (rule 2) but have no behavior. |
| Chart columns never read | `GRPH_TBL_NM`, `GRPH_QRY`, `SORT_ORDR` | Chart SQL comes from the layout row. `GRPH_QRY` holds the dummy text `SELECT FROM TABLE` on most rows. |
| Dead chart features | `PDFGraphFramework.py` 458-468, 536-537, 719-722 | The bar chart forces `discm_ind`, `img_desc_ind`, `thrshld_ln_ind` and `thrshld_ln_val` to 0 after reading them. Area chart `fill_between` is commented out; `FILL_AREA_IND` is dead. |

Silent failures to turn into errors: unknown `CMPNT_TYPE` is ignored (L3771-3802); the header text falls back to printing raw SQL (L4074, 4077); an `_optnl` row that errors is dropped as if it were empty (L4291-4302); content-query errors fail the whole PDF but the job still reports success.

## 4. Component types (layout `CMPNT_TYPE`)

Counts are from the 357-row sample. `_optnl` is only a suffix stripped at dispatch (L2884, 3729, 3856): the row is dropped before rendering when its `QRY_TXT` returns no rows or raises (`_filter_optional_rows`, L4274-4305); an `_optnl` row without `QRY_TXT` is kept.

| Type | Rows | Columns that change output | Legacy function | Keep? |
|---|---|---|---|---|
| `text` | 105 (+14 optnl) | `QRY_TXT` (first cell of first row, `Paragraph` markup), `FNT_SIZE`, `FNT_NM`, `ALGNMNT` (CENTER, else LEFT), `LFT_PDDNG`, `RGHT_PDDNG`, `TXT_CLR` is populated but not read by legacy | `process_text_frame` L1097 | yes |
| `table` | 42 (+20) | `QRY_TXT` (all rows), `HDR_LST`, `CLM_WDTH`, `ELMNT_HGHT`, `TBL_STYL`, `TBL_STYL_DYNMC`, `IMG_CLMNS_PARAMS`, `H_ALGN` | `process_table_frame` L1579 | yes, split into 4 modules |
| `image` | 5 (+2) | `IMG_TYP` (`bar_graph`, `area_graph`, `rect_graph`), `QRY_TXT`, `QRY_TXT_SCNDRY`, `IMG_WDTH_PX`, `IMG_HGHT_PX`, `H_ALGN` | `process_image_frame` L2206 | yes |
| `static_image` | 8 (+3) | `QRY_TXT` returns the file name; `IMG_WDTH`, `IMG_HGHT` (points, aspect not kept), `H_ALGN` | `process_static_image_frame` L2385 | yes (local file) |
| `empty_space` | 148 (+7) | `SPC_HGHT` (`QRY_TXT` is sometimes present only as an existence gate) | L2428 | yes |
| `box_text` | 3 | `QRY_TXT`, `FNT_SIZE`, `FNT_NM`, `ALGNMNT`, `BOX_PDDNG`, `BX_BRDR_WDTH`, `BX_BRDR_CLR`, `BX_BG_CLR`, `TXT_CLR`, `SPC_HGHT` (space before and after), `ELMNT_WDTH` (left margin), `ELMNT_HGHT` (box width) | L2441 | yes |
| `*_optnl` | 46 total | same as base type plus the existence gate | filter L4274 | yes (registered, same module) |

Columns repurposed in `box_text` (`ELMNT_WDTH` is a margin, `ELMNT_HGHT` is a width) are kept as the legacy defines them, because the data depends on them; the dataclass names the real meaning.

## 5. Chart types (graph metadata)

All four renderers are in `PDFGraphFramework.py`. Charts are drawn with matplotlib at 85 dpi to PNG, re-encoded as JPEG quality 75, and placed with both `width` and `height` given, so the bitmap is stretched (not aspect-preserving). That behavior is part of the reference image and is kept.

| Chart type | Dispatch | Metadata source | In the sample / reference |
|---|---|---|---|
| `bar_graph` | `IMG_TYP` | graph row + layout `QRY_TXT`/`QRY_TXT_SCNDRY` | 4 rows; histogram and provider distribution on page A |
| `area_graph` | `IMG_TYP` | graph row | 1 row; cost trend on the contract page |
| `rect_graph` | `IMG_TYP` | graph row (`COLORS`, `ZONE_LABELS`, `CHRT_CNTRLS`) | 2 rows; cost-band arrow |
| `hrzntl_graph` | table cell, via `IMG_CLMNS_PARAMS` | graph row | 6 rows; quality and cost-category percentile bars |

Graph rows in the sample: 8 interim and 6 informational (14 total). Interim keys: P1 F2 R3 (area), P2 F3 R3 (rect), P2 F5 R14 and R16 (bar), P3 F2 R11 and R14, P4 F2 R4 and R5 (horizontal). The chart row key is (PDF sub-area, page sub-area, page, frame, row), and `IMG_CLMNS_PARAMS.row_ordr` refers to the **graph** row key, not the layout row number (layout F2R9 uses graph row 11).

Per-column coverage of all 84 graph columns and the grammar of every parameter string are in the raw notes
(`_scratch/audit_graph.md`, section 1.1 to 1.6). Summary of what is effectively used:
- Used by the bar chart: all `BAR_*`, `COLOR_IND`/`COLORS`, label and tick params, `SUBPLOT_*`, `BAR_NUM_*`, `THRSHLD_SYMBL*`/`SPCFD_BAR_POS`, `CHRT_CNTRLS` keys `prfx, sufx, conversion, y_tick_mode, y_top_ratio, num_format, y_axis_font`.
- Used by the area chart: `COLORS` (3 zones), `ZONE_LABELS`, `AREA_LN_PARAMS`, `TEXT_BOX_TITLE`, `THRSHLD_VAL_LBL_PARAMS`, `THRSHLD_LN_*`, `SUBPLOT_*`, `YLABEL_B`/`YLABLE_PARAM_B`, `TICK_LABL_SIZE`, `*_LN` and `*_LN_WIDTH`.
- Used by the rect chart: `COLORS`, `ZONE_LABELS`, `CHRT_CNTRLS` keys `label_font_size, value_font_size, figure_width, diamond_size, star_size` (`border_width` is present in data but not read).
- Used by the horizontal chart: `COLORS` (4 roles), `IMG_WIDTH/HEIGHT`, `BAR_WIDTH`, `GRD_LN_*`, `VRTCL_LN_PARAM`, `HRZNTL_BAR_Y_AXIS`, `BAR_NUM_PARAM` (single number here), `XLABLE_PARAM_L` (a `va` flag, not a param list), `TIC_LEN`, `PADING_X`, `CHRT_CNTRLS` keys `vrtcl_ln_indicators, bar_indctr, show_bar_labels, show_axis_labels, show_symbols, prfx, sufx, decimal_places, axis_lbl_ha, val_lbl_gap`.
- Columns with no effect in any chart: `GRPH_TBL_NM`, `GRPH_QRY`, `SORT_ORDR`; for bar: `DISCM_*`, `IMG_DESC_IND`, `THRSHLD_LN_*`, `THRSHLD_XMIN/XMAX`; for area: `TITLE`, `TITTLE_PARAM`, `FILL_AREA_IND`, `PADING_Y`, `TIC_LEN`.

Legacy bugs that touch pixels and must be reproduced or consciously fixed after measuring: bold/italic family names `calibrib`/`calibrii`/`calibriz` are file names, so matplotlib probably falls back to DejaVu Sans for `<b>` and `<i>` chart text (the reference embeds `DejaVuSans`, which supports this; **UNSURE** until Phase 1 runs). `_unescape_unicode` is a silent no-op because of a missing import. The area chart's `subplots_adjust` is a no-op (**UNSURE**).

## 6. Layout metadata columns (47) and what encodes where

File-level (first row of a sub-area): `S3_FLDR_PTH`, `S3_FILE_NM` (file name template), `FF_QF_NM` (JSON: `FF_NM`, `QTR_NM`), `REQ_FONTS` (JSON list), `PAGE_NUM_CNFG` (JSON). Page-level: `PAGE_POS_CNFG`. Frame-level: `FRAME_CNFG`. Header: `HDR_TXT_CNFG`, `HDR_LINE_CNFG`, `HDR_LOGO_CNFG`. Row-level: the remaining 36.

| Column | Encoding | Keys or grammar read by legacy |
|---|---|---|
| `FRAME_CNFG` | JSON | `frame_type` (full/left/right), `frame_width`, `gap`, `frame_height`, `frame_border_width`, `frame_border_color`, `frame_border_sides` |
| `PAGE_POS_CNFG` | JSON | `start_x`, `start_y`, `page_top_y` |
| `HDR_TXT_CNFG` | JSON | `text` (SQL), `font_name`, `font_size`, `text_color`, `y_pos` (from top), `x_pos`, `align` |
| `HDR_LINE_CNFG` | JSON | `color`, `thickness`, `y_pos` (from top), `x_start`, `x_end` |
| `HDR_LOGO_CNFG` | JSON | `header_image`, `x_pos`, `y_pos`, `width`, `height`. Only one logo works. |
| `PAGE_NUM_CNFG` | JSON | `format`, `font_name`, `font_size`, `text_color`, `y_pos` (from bottom), `x_pos`. `{}` in every interim row. |
| `FF_QF_NM` | JSON | `FF_NM`, `QTR_NM`, only used as the file-name placeholder |
| `REQ_FONTS` | JSON list | font file names (`calibri.ttf` etc.), registered under the file base name |
| `CLM_WDTH` | comma list | numbers and `*` (equal share of the remainder) |
| `TBL_STYL` | `~`-separated commands | `CMD,sc,sr,ec,er[,value[,color[,dash or cap]]]`; line commands take a dash list `[0,10,14,100000]`; `FONTNAME/FONTSIZE/ALIGN/TEXTCOLOR` are applied to the cell paragraphs; last matching rule wins |
| `TBL_STYL_DYNMC` | Python literal or JSON, three different parsers | row rules (`rules` or `row_rules`, `ast.literal_eval`), cell conditions (`columns`/`column`, `conditions`, JSON), display format (`column`, `format`, JSON) |
| `IMG_CLMNS_PARAMS` | Python-literal dict keyed by column index | `img_cell_width`, `img_cell_height`, `IMG_QUERY`, `IMG_SECONDARY_QUERY`, `page_nmbr`, `frame_no`, `row_ordr`, `lbl_min_pct`, `lbl_out_gap`, `lbl_in_gap` |
| `HDR_LST` | Python-literal list | table header row |
| `S3_FILE_NM` | template | `{temp_prov_nm} {temp_prov_tin} {ff_or_qf_nm} {cntrct_seq_nbr} {temp_cntrct_nm} {file_qtrly_dt} {rpt_mnth_yr} {prev_year}` |

Renderer-side string tokens inside metadata text: `|||SPLIT|||` splits a table cell in two paragraphs (right-aligned part, then left-aligned part); the two-character sequence `\n` becomes `<br/>` in table cells.

Columns never read: `V_ALGN`, `IMG_PTH`, `ELMNT_LNGTH`. Columns with no value in any sample row: those three plus `LINE_CLR` and `LINE_THCKNSS`. Columns used by non-sample types only: `LINE_CLR`, `LINE_THCKNSS`.

Gaps the two tables cannot express (see D2):
- Merge order, "Page n of N" footer settings and the output file name prefix (`CVBCEXG_...`).
- The driver query that lists contracts per TIN, and the report date context (`EOC_AUDT_DT_QTRLY`).
- Image asset locations (`IMG_PTH` is never populated; legacy hard-codes the S3 folder).

## 7. Query placeholders in use

Substitution is `str.format` plus f-string interpolation with no bind variables. Only the provider name has its apostrophes doubled (L4790); `temp_cntrct_nm` is not escaped, and `pdf_sub_area_nm`, `epsd_infrmtnl_ind` and the identifiers are interpolated unvalidated (L4167, 4753, 4811). The same placeholder set differs by call site (8 names for content queries, 7 for header text, 6 for rect_graph validation and chart queries), so a query using `{cntrct_seq_nbr}` silently disappears from a rect chart.

Measured in the samples (context counted by scanning each placeholder):

| Placeholder | Where | Context in SQL | Rebuild treatment |
|---|---|---|---|
| `{db_name}` | 251 uses, all as `{db_name}.CRCA_ANTM_DX.<table>` prefix | identifier | validated identifier substitution (`^[A-Za-z][A-Za-z0-9_]*$`) |
| `{temp_prov_tin}` | 146 quoted literals alone, 7 file-name uses | `'...'` | bind variable |
| `{temp_cntrct_id}` | 136 quoted alone | `'...'` | bind variable |
| `{msrmnt_prd_strt_dt}` | 180 quoted alone | `'...'` | bind variable (date) |
| `{clm_data_1}` | 18 quoted alone | `'...'` | bind variable |
| `{temp_prov_nm}` | 10 quoted alone, 1 inside a longer literal (`'Dear {temp_prov_nm}:'`), 7 file-name | `'...'` or text | bind variable; longer literals are split at placeholders and rewritten as `'Dear ' \|\| ? \|\| ':'` |
| `{cntrct_seq_nbr}`, `{temp_cntrct_nm}` | 8 inside longer literals (`'[{cntrct_seq_nbr}. {temp_cntrct_nm}] ...'`), 4 file-name | text | same concatenation rewrite |
| `{temp_prov_nm}` etc. in `HDR_TXT_CNFG` | 10 rows | header text SQL | same |
| `{epsd_infrmtnl_ind}` | job param, default `N`; not present in the samples as a placeholder | none | not carried over |
| `{current}`, `{total}` | `PAGE_NUM_CNFG.format` | page text | stays a format string, not SQL |
| `{ff_or_qf_nm}`, `{file_qtrly_dt}`, `{rpt_mnth_yr}`, `{prev_year}` | `S3_FILE_NM` | file name | file name template only |

Rule for the query layer: a single read-only `SELECT` or `WITH`; identifiers validated; values bound; no `;`, no `$$`, no comments that hide statements. The templates contain the literal `'` and `$` characters (for example `CONCAT('$', ...)`), so the guard works on tokens, not substrings.

## 8. Reference PDF mapped to metadata

22 pages, all Letter. Verified against the PDF with PyMuPDF (page text) and the metadata files (page map by `PDF_SUB_AREA_NM` / `PAGE_SUB_AREA_NM`).

| PDF pages | Content | `PDF_SUB_AREA_NM` / `PAGE_SUB_AREA_NM` (page no.) | Layout rows |
|---|---|---|---|
| 1 | Cover | `PDF_LOGO_PAGE` / `FIRST_LOGO_PAGE` (1) | 23 |
| 2 | Overall interim summary | `PDF_OVERALL_PAGE_INTERIM_REPORT` / `OVERALL_INTERIM_PERFORMANCE_SUMMARY` (1) | 5 |
| 3, 8, 13, 18 | Contract summary | `EOC_PDF_INTERIM_CNTRCT_LVL_PAGE` / `PROVIDER_ORG_SUMMARY_PAGE` (1) | 9 |
| 4, 9, 14, 19 | A. Episode Summary | same / `INTRM_EPSD_SMMRY_PAGE` (2) | 59 |
| 5, 10, 15, 20 | B. Quality metrics | same / `QUALITY_METRICS_SECTION` (3) | 14 |
| 6, 11, 16, 21 | C. Episode cost details | same / `EPSD_COST_DTLS` (4) | 12 |
| 7, 12, 17, 22 | E. List of episodes | same / `INTRM_LIST_OF_EPSD_PAGE` (5) | 19 |

Contract pages follow `CNTRCT_SQNC_NBR`: 1 Asthma acute exacerbation, 2 Back/Neck Pain, 3 Perinatal, 4 Total Joint Replacement. The footer "Page n of 21" appears on pages 2-22 (page 1 skipped): `PAGE_SKIP: [0]` in the merge JSON; `PAGE_NUM_CNFG` is `{}` in every interim row.

Sample metadata not used by this reference: `PDF_FNL_LETTER_HEAD_PAGE` (3 pages), `PDF_ACPTBL_CMNDL_THRSHLDS_ANL` (1 page), and the whole informational report (`EOC_PDF_INFRMTNL_*`, `PDF_LOGO_PAGE_INFORMATIONAL_REPORT`, `PDF_OVERALL_PAGE_INFORMATIONAL_REPORT`; 6 chart rows). Per your request the rebuild renders these too (section 8b), but this reference does not test them. The merge ORDER (`Header_Page_CNTRCT`, `Overall Interim Performance Summary_CNTRCT`, `CNTRCT_1..`) matches the 1 + 1 + 4x5 structure.

Missing sample metadata, by page: none of the 22 pages lacks a layout family. These are not in either table: footer stamp, merge order, final file name, image binaries, and the optional branches that the reference never triggers (final-run text in `MONTH(LOAD_DTM)=8 AND MONTH(RUN_PRD_END_DT)=12`, gain-sharing "Commendable" branch, low-volume note, overall `F3R1`/`F4R1`, `No_Data_Available_Cost_Band`). They are specified by SQL only. Phase 3 edge cases exercise the ones that fit in the provider-2 synthetic set.

### What drives the values (full detail in `_scratch/audit_datamap.md`)

- 9 of the 12 source tables feed the interim pages: `VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY`, `VB_DX_PROV_ORG_EOC_SMRY_QTRLY`, `VB_DX_PROV_CNTCT_RSK_ADJSTD_CST_HIST_QTRLY`, `VB_DX_MBR_EPSD_LVL_DTL_QTRLY`, `VB_DX_MBR_EPSD_CARE_CTGRY_DTL_QTRLY`, `VB_DX_EOC_CARE_CTGRY_MTDTA_QTRLY`, `VB_DX_EOC_PROV_MSR_DTL_QTRLY`, `VB_DX_EOC_QLTY_MTRCS_MTDTA_QTRLY`, `VB_DX_EOC_RX_SPND_QTRLY`. The runner also reads `VB_DX_EOC_CNFG_QTRLY` (eligibility) and `EOC_AUDT_DT_QTRLY` (report date, file name `FEB26`). `VB_DX_ACPTBL_CMNDL_THRSHLDS_ANL` is not used by the interim report.
- No interim query filters source tables on `EDL_SOR_CD`. `QLTY_GATE_IND` is never in a WHERE clause. `RUN_PRD_END_DT` is never a predicate, so the seed needs exactly one interim run per contract or pages duplicate rows.
- Reference values (from the PDF): episodes 134 / 123 / 63 / 0; average cost $1,021 / $855 / $8,087 / $0; gate Not Met / Met / Met / N/A; Back/Neck risk share ($17,566); stop loss and final share $0 (`STOP_LOSS_AMT` is 0 or NULL: **UNSURE** which, both print `$0`). `docs/REPORT_DATA_MAP.md` gives different numbers (141/280/826/2, total ($30,891)): it describes another load. Do not seed from it.
- Aggregates the SQL does not recompute (stored on the SMRY row, so seeds must make them consistent): `QLTY_GATE_IND`, `COST_BAND_RATNG_TXT`, `CMNDBL_THRSHLD_AMT`, `ACPTBL_THRSHLD_AMT`, `SHR_SVNGS_*`, `AVG_VLD_*`, `TOTL_*`. The SQL does recompute episode-level averages and counts for the provider base, histogram, care-category and quality-percentile charts from the episode-level and measure tables.

### PII

Member identifier columns exist only in `VB_DX_MBR_EPSD_LVL_DTL_QTRLY` (`MCID`, `PRMRY_MBR_ID`, `FRST_NM`, `LAST_NM`, `BRTH_DT`, `SSN`, `MDCD_NBR`, `HC_ID`, and others). No interim query reads any of them (all `QRY_TXT`, `QRY_TXT_SCNDRY`, `IMG_CLMNS_PARAMS`, `HDR_TXT_CNFG` scanned). No page of the reference shows a member-level value (pages 7/12/17/22 only mention "Patient identifier" as a bullet describing an Excel file). The `compare` exclusion list is therefore empty. Seed rows leave all member identifier columns NULL.

## 8b. The other report families (also in scope)

All of them use the same component types and page machinery as the interim report, so the core needs no new
component type. Counts are from the layout sample (357 rows). Anything marked "needs" is extra work I found.

| Family (`PDF_SUB_AREA_NM`) | Rows and pages | What it needs beyond the interim report |
|---|---|---|
| `PDF_LOGO_PAGE_INFORMATIONAL_REPORT` (cover) | 27 rows: 13 text, 13 spacers, 1 static image; 1 page | Text uses markup such as `<font color="#00008B">`. Seed rows with `EPSD_INFRMTNL_IND='Y'`. Output folder `Informational_Report`, `FF_NM` = `InformationalReport`. |
| `PDF_OVERALL_PAGE_INFORMATIONAL_REPORT` | 7 rows: 2 tables, 2 text, 3 spacers; 1 page | Title uses `<u>`. Same seed as above. |
| `EOC_PDF_INFRMTNL_CNTRCT_LVL_PAGE` (contract file) | 75 rows over 4 pages: episode summary (36), quality (8), cost details (12), episode list (19); 3 chart rows | `INFO_EPSD_SMMRY_PAGE`, `QUALITY_METRICS_INFRMTNL_SECTION`, `EPSD_COST_DTLS_INFRMTNL`, `INFO_LIST_OF_EPSD_PAGE`. Chart rows (by key page/frame/row): P1 F3 R3 (cost-band rect chart), P1 F4 R8 and R10 (two bar charts, 13.5 x 6.5 in and 12 x 6.34 in), P2 F2 R7 (quality horizontal chart, 9.34 x 1.54 in), P3 F2 R4 and R5 (cost-category horizontal charts, 8 x 2.76 in and 16 x 3.13 in). The informational quality page has only one chart key where the interim page has two (R11 and R14), so the sample is missing the second one (**UNSURE**; checked in Phase 4). |
| `PDF_FNL_LETTER_HEAD_PAGE` (final report letter) | 89 rows over 3 pages: 48 text, 38 spacers, 3 static images (`Wellpoint_Logo.jpg`, one per page) | Needs the `Wellpoint_Logo.jpg` file (not cut from this reference: it does not appear there). Contains a hard-coded skip rule in legacy (month 8, non-calendar-year file; L4460, L5157) that has to become run-config data. Text such as `Dear {temp_prov_nm}:` and "August <report year>" comes from the date table. Merge JSON key `ADITIONAL_PAGE_COUNT: 3` is presumably this letter (UNSURE). |
| `PDF_ACPTBL_CMNDL_THRSHLDS_ANL` (annual thresholds) | 18 rows: 9 tables, 9 spacers; 1 page | Reads `VB_DX_ACPTBL_CMNDL_THRSHLDS_ANL`. Fixed file name with `{prev_year}`. Header logo (`HDR_LOGO_CNFG`, `Wellpoint_Logo.jpg`). Page number in 11 pt at x=492, y=52, with bold digits (legacy hard-code; D9). Output folder `Annual_PDF_files`. |

Consequences:
- `render --report <name>` takes a report name from the run config. Each report lists its parts in order (for example informational: cover, overall, contracts), so one command produces any file.
- I need a run config per report (D8). The interim one exists. For the others I will draft one from the legacy file name patterns, show it to you, and not treat it as verified.
- The seed (Phase 3) must also cover: informational rows (`EPSD_INFRMTNL_IND='Y'`), a final-run set (`LOAD_DTM` in August, `RUN_PRD_END_DT` in December) for the letter and the "final" text variants, and a thresholds table. Values for these are synthetic and plausible because no reference exists.
- For each family, "done" means: it renders without error from seeded data, extracted text equals what the metadata queries produce on that data (checked by running the same queries independently), and every page was opened and looked at. It does not mean "matches a reference" unless D8 gets answered.

## 9. Static images in the reference

Embedded images by size (PyMuPDF, 108 placements): the chart/cell images (808x140, 1360x266, 680x234, 1039x293, 1088x510, 1079x510, 1393x195, 708x34) are generated from data. The static ones to cut out:

| Reference image | Placed on | Likely legacy name |
|---|---|---|
| 559x559 | page 1 | `Header_page_logo.png` (cover logo) |
| 64x112 | pages 4, 9, 14, 19 | `Legend.png` (`INTRM_EPSD_SMMRY_PAGE` F5 R18, the only `Legend.png` row; size match not yet checked) |
| 467x35 | pages 4, 9, 14, 19 | `GREY_avg_epsd_cost.png` / `GREEN` / `RED` banners |
| 321x33, 328x31 | pages 4, 9, 14 | quality banners (`GREEN`/`RED_avg_epsd_quality.png`) |
| 471x235 | page 19 | `No_Data_Available_Graph.png` |

`Wellpoint_Logo.jpg` is referenced only by the thresholds page (`HDR_LOGO_CNFG`) and the letterhead pages (`static_image`), neither of which is in this reference, so it is not needed. Which metadata file name each embedded image corresponds to is not yet proven (I matched by size and metadata only). Phase 4 matches each image to its row by page and position. Names whose branch the reference does not trigger cannot be cut from it: `GREEN_avg_epsd_cost.png` (needs a Commendable contract; the reference has Acceptable, Not Acceptable, Acceptable and no-data), `No_Quality_Link_Shared_To_Gain.png` and `No_Data_Available_Cost_Band.png` (their gates are false on all four contracts). For those I will ask you for the files rather than invent them, or leave the branch untested and say so.

## 10. Source table DDL changes (rule 4)

Every change from `ALL_DDL.sql` PART 2 to the deployable DDL:
1. Replace the hard-coded database `D01_CRCA` with `{db_name}`, filled from config and validated.
2. Remove `WITH ROW ACCESS POLICY D01_IAM.IAM_RSTRCTD_POLICY.RP_TNNT_ACCESS ON (EDL_TNNT_ID, EDL_OFSHR_ACSBL_IND)` from all 14 tables.
3. Add `CREATE SCHEMA IF NOT EXISTS {db_name}.CRCA_ANTM_DX` and `CRCA_ANTM_STG`.
No column, type, collation or default changes. `CREATE TABLE IF NOT EXISTS` is already used, so nothing is dropped or replaced.

## 11. Legacy AI and Designer (for Phases 6 and 7)

Full analysis and the keep/drop table are in `docs/ARCHITECTURE.md`. Headlines:
- The legacy AI never touches the two metadata tables. It edits a JSON definition kept in SQLite or `PDF_WS_*` tables. About 12,976 lines in `pdfplatform/ai` are DROP; the ideas and the model interface are ADAPT.
- A native row editor already exists (`registry/legacy_mtdt_store.py`, `api/legacy_mtdt.py`, `legacy/mtdt_rows.py`): bound inserts, one `BEGIN..COMMIT`, `PST_DRAFT`/`PST_PUB`/`PST_ACTV`/`PST_RETRD` codes, in-memory undo. That is the seed for the Designer.
- Legacy preview is an HTML/Chrome re-implementation, not the production renderer.
- Real gaps in the legacy: SQL guard misses comma joins, stages and `$$` literals; no authentication; PAT written to disk in clear text; `ai_experience` replays one user's raw messages into other users' prompts.

## 12. Corrections to claims I relied on

- The agent audits said the chart sample had "7 interim rows" and that the sample contains `U+FFFD` replacement characters. I checked: it has 8 interim chart rows (plus 6 informational), and the character is `U+2020` (†), no `U+FFFD` exists in the file (0 of 240,537 bytes).
- One audit described `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` as a "third table". It is the second of the two metadata tables.
- Earlier I stated 358 layout rows and 15 chart rows. The files hold 357 and 14 data rows (blank trailing lines inflated `wc -l`).
- `docs/REPORT_DATA_MAP.md` and `docs/agent-notes/eoc-templates.md` disagree with this reference PDF on every headline number; `docs/ARCHITECTURE.md` is stale on Python version, STG writes, body limit and PAT handling. Details in the raw notes.

## 13. Proposed design (summary; details in `docs/ARCHITECTURE.md`)

One-way flow `config -> metadata repository -> data access -> components -> charts -> layout -> PDF writer`, as specified.

```
rebuild/
  config/           report run config (merge/footer/driver), per-environment settings
  sql/              DDL with {db_name}, load + seed scripts
  src/pdfreport/
    config.py       .env + config JSON, validation
    metadata/       typed row dataclasses (layout, chart), codecs/ (one typed form per encoded column, no raw JSON),
                    repository (Snowflake ACTV/NA | in-memory)
    data/           connection, query template compiler, read-only guard, bound execution
    components/     text, table (4 modules), image, static_image, box_text, empty_space + registry
    charts/         bar, area, rect, horizontal + shared text helpers + registry
    layout/         frames, pages, header/footer, optional-row gate
    writer/         ReportLab build, PyPDF2 merge and footer stamp
    cli.py          render, load-metadata, seed, compare, (designer later)
    glue.py         thin wrapper over the same entry
  compare/          page count, text, spans, raster diff; output in out/compare/
```

Key decisions:
1. Typed dataclasses parse each row and raise `RowError(sub_area, page, frame, row, column, reason)`. Unknown `CMPNT_TYPE` or a malformed JSON/literal column is a hard error.
2. Query templates are compiled once: `{db_name}` identifier substitution, quoted placeholders become bind variables, longer literals become concatenations. Allow one `SELECT`/`WITH` statement, no `$$`.
3. Each flowable is built once, measured with `wrap()`, and reused (no second pass). Chart queries and images are rendered once per placement.
4. Each contract part is its own PDF; cover, overall and contract parts are merged with PyPDF2 and footer-stamped from the run config. This reproduces the reference producer string and page numbering.
5. Parameters for `render`: TIN list, measurement start, run end. The driver query comes from the run config (D2).
6. No file over about 400 lines; the table component is split into `table.py`, `table_style.py`, `table_dynamic.py`, `table_cells.py`.
7. A thin Glue wrapper calls the same `render` function. No AWS code in the core.

Risks:
- Pixel match at 0.5% needs the same ReportLab and matplotlib behavior as the original run. Versions are unknown. Phase 1 renders the legacy code locally and compares against the reference to quantify the version gap before I build anything.
- Charts depend on exact seed data (histogram bins, percentiles, provider counts ~86/46/90/20 estimated from pixels). Phase 3 reconstructs them; some counts are estimates and are flagged **UNSURE**.
- The optional final-run branches are only specified by SQL; they are tested only through the provider-2 edge cases.

## 14. Phase gates

- Phase 1 baseline: stub `awsglue`, `pyspark`, `boto3`, `ReduceReuseRecycle`, `snowflake.connector` and run the vendored framework against seeded data (the legacy `scripts/glue_legacy_local_run.py` is a model for the stubs). Needs Phase 2/3 data, so it will run after seeds exist; if running it first on a local fake cursor is cheaper, I will do that instead and say so.
- Phase 2 and 3 need D1 (credentials) and your approval of the target DB and schemas before any DDL or DML.

## 15. Decisions after Phase 0 review

The user delegated the open decisions ("use your best decision"). Recorded here; `PROGRESS.md` has the same list.

- D1-D10 above are accepted as proposed. D9 (`bold_numbers` in `PAGE_NUM_CNFG`) is an approved addition to existing JSON text.
- Snowflake: new database `PDF_REBUILD`, warehouse `PDF_STUDIO_WH`. `D01_CRCA` is not used because 8 of its 11 source tables differ from the DDL.
- No separate merge step: one document is built with the footer drawn in the same pass.
- JSON may be used for AI edit proposals; user-facing forms and the API use typed fields.
- Row counts after `load-metadata`: layout 357, chart 14 (equal to the files, repeatable).
