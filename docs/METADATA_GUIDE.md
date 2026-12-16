# How to add a report using only the two tables

Everything about a report's look lives in two tables in `<db>.CRCA_ANTM_STG` (names and columns exactly as in `sql/ddl.sql`):

| Table | Holds | One row is |
|---|---|---|
| `CRCA_DX_AUDT_PDF_MTDT_STG` | layout | one component (text, table, spacer, picture, ...) placed on a page |
| `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` | charts | the drawing settings of one chart, tied to an `image` row of the layout table by its position |

No other table, file or Python code describes layout. The data a report shows comes from the source tables, through the SQL kept in `QRY_TXT`.

## 1. Pick the names

* `PDF_SUB_AREA_NM`: one report part (for example a cover page, or the contract pages). Every row of the part carries the same value.
* `PAGE_SUB_AREA_NM`: a page group inside the part. Usually the same value as the sub-area.
* `EDL_SOR_CD`: `PST_ACTV` (published) or `NA` (also read). Anything else, such as a draft code of at most 10 characters, is ignored by the renderer. If a row exists under both `PST_ACTV` and `NA` for the same key, `PST_ACTV` wins.

A row's key is (`PDF_SUB_AREA_NM`, `PAGE_SUB_AREA_NM`, `PAGE_NMBR`, `FRM_NUM`, `ROW_ORDR`).

## 2. Page and document settings (first rows of the part)

These columns are read only from the rows noted; leave them empty elsewhere. Each holds a small JSON text (these are the columns' existing contents, not new ones).

| Column | Read from | Meaning |
|---|---|---|
| `REQ_FONTS` | first row of the part | font files the part needs, by file name |
| `PAGE_NUM_CNFG` | first row | the part numbers its own pages: format, font, size, colour, x/y, optional `bold_numbers`. Leave empty when the report footer numbers the pages |
| `PAGE_POS_CNFG` | first row of each page | `start_x`, `start_y`, `page_top_y` |
| `FRAME_CNFG` | first row of each frame | `frame_type` (`full`, `left`, `right`), `frame_width`, `gap`, border width, colour and sides |
| `HDR_TXT_CNFG` | any row | a header text: either a literal `text` or a `SELECT ... AS COL` query, plus font, size, colour, `x_pos`, `y_pos`, `align`, and optional `except_pages` (PAGE_NMBR values that leave it out; also allowed in `HDR_LINE_CNFG` and `HDR_LOGO_CNFG`) |
| `HDR_LINE_CNFG` | any row | a header line |
| `HDR_LOGO_CNFG` | any row, at most one | `header_image`, `x_pos`, `y_pos`, `width`, `height` |

## 3. Components (one row each)

Rows on a page are placed top to bottom by `FRM_NUM`, then `ROW_ORDR`. A `left` frame and a `right` frame that share a number sit side by side.

| `CMPNT_TYPE` | Reads | Columns used |
|---|---|---|
| `text` | first cell of the query result | `QRY_TXT`, `FNT_NM`, `FNT_SIZE`, `ALGNMNT` (empty means LEFT), `TXT_CLR` |
| `box_text` | first cell | the text columns plus `BX_BRDR_WDTH`, `BX_BRDR_CLR`, `BX_BG_CLR`, `BOX_PDDNG`, `LFT_PDDNG`, `RGHT_PDDNG`, `ELMNT_WDTH` |
| `table` | the whole result | `QRY_TXT`, `CLM_WDTH` (comma-separated widths), `TBL_STYL`, `HDR_LST`, `FNT_NM`, `FNT_SIZE`; `TBL_STYL_DYNMC` for rules that depend on the data |
| `empty_space` | nothing | `SPC_HGHT` |
| `static_image` | first cell (a file name) | `QRY_TXT`, `IMG_WDTH`, `IMG_HGHT`, `H_ALGN` |
| `image` | the chart rows | `IMG_TYP` (`bar_graph`, `area_graph`, `rect_graph`, `hrzntl_graph`), `IMG_WDTH_PX`, `IMG_HGHT_PX`, `IMG_CLMNS_PARAMS`, `QRY_TXT_SCNDRY` |

Add `_optnl` to any type (`table_optnl`) to make the row optional: its `QRY_TXT` is a gate, and the row is dropped when the gate returns no rows. A gate that fails with an error stops the render.

A row with an unknown type, a missing mandatory column, or text that cannot be parsed stops the render with a message naming the sub-area, page, frame, row and column.

## 4. Queries

* One statement, SELECT or WITH only. Anything else is refused before it reaches Snowflake.
* `{db_name}` is replaced by the configured database. It is the only substitution outside quotes.
* `'{temp_prov_tin}'` (quoted) becomes a bound value. Values available: `temp_prov_tin`, `temp_prov_nm`, `temp_cntrct_id`, `temp_cntrct_nm`, `msrmnt_prd_strt_dt`, `cntrct_seq_nbr`, `epsd_infrmtnl_ind`.
* A value inside a longer quoted text is also bound.

## 5. Charts

A chart is two rows: an `image` row in the layout table, and a row in `CRCA_DX_AUDT_PDF_GRPH_MTDT_STG` with the same `PDF_SUB_AREA_NM`, `PAGE_SUB_AREA_NM`, `PAGE_NMBR`, `FRM_NUM`, `ROW_ORDR`. The chart row has its query (`GRPH_QRY`), title, size, colours, bars and labels. Column names keep their original spelling (`TITTLE_PARAM`, `XLABLE_*`).

## 6. Add a report, step by step

1. Write the rows for one page. Start from the closest existing sub-area in `data/metadata/CRCA_DX_AUDT_PDF_MTDT_Load.txt`.
2. Put them in the sample file or insert them with `EDL_SOR_CD = 'PST_ACTV'` (or a draft code to keep them out of the report).
3. `pdfreport load-metadata` loads the sample files. It replaces only rows it owns.
4. Create the template in the web app (Templates > New template, then Details): title, `file_name`, `provider_sql` (one row per contract), the ordered parts (`sub_area`, `per` = `provider` or `contract`) and an optional footer. It is stored as rows `RPT_<NAME>` in the layout table (see `src/pdfreport/templates.py`).
5. `pdfreport render --report <name> --tin <9 digits>`, then look at the PDF. If you have a reference, `pdfreport compare`.

## 7. What is not in the metadata

Nothing report-specific. Part order, file names, footers, fonts (stage `Fonts/`) and pictures (stage `Images/`) are all in Snowflake. Nothing about spacing, colours, sizes or text is in Python.
