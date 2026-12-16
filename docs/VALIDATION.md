# Validating a PDF (`pdfreport validate`, the Validate page, the Studio's Validate button)

Checks that **what a PDF says is what Snowflake says**. It works for any report built from the two metadata tables,
with nothing to author: what to check, where it sits on the page and what it should say are all read from the
template's own metadata.

`compare` answers a different question (does the PDF *look* like the reference). `validate` answers "are the
values on the page the values the queries return".

## Three ways to run it

| Where | How |
|---|---|
| Command line | `pdfreport validate --template interim --tin <9-digit TIN>` |
| Designer | **Validate** in the left navigation: pick a published template and a provider |
| Studio | **Validate** in the toolbar: checks the page section you have open, **including edits you have not saved** |

All three use the same code (`validate/service.py`): they take what the renderer takes, a report and a metadata
repository. A Studio draft is simply the repository that serves the draft for its own section.

## How a template is checked

1. **Derive what to check** (`validate/derive.py`): the template's parts and their page sections give the areas, in
   drawing order, as provider-level (drawn once) or contract-level (once per contract). Each part's header config
   (`HDR_TXT_CNFG`) gives the running header texts its pages show. Sections that only hold pictures and spacers have
   no text to read and are left out.
2. **Draw the report** for the provider with the real renderer.
3. **Say what each area should read** (`validate/source.py`): the header texts, then every row's own query, bound to
   the contract the way the renderer binds it (a provider-level area to the first contract, a contract-level one to
   its own). A text row contributes its cells; a table row its header labels and cells, without any column whose width
   is 0 (a style-rule helper, never drawn) and with the same HTML cleanup the renderer applies.
4. **Find each area's pages** (`validate/extract/pages.py`): by walking the template in order, the way the renderer
   draws it. Provider areas take consecutive pages from page 1, then every contract in turn. A section whose optional
   rows return nothing for a contract has no page for it (the renderer drops it), so it takes none. Nothing is
   searched for: the contract's heading (`[<n>. <name>]`) is only a **check** on that walk. If a report uses that
   heading and a contract's pages do not carry it, the scan reports one error saying the layout is not what the
   template says, instead of comparing the wrong pages.
5. **Compare** (`validate/compare/`): the page text with the expected text, strictly first, then ignoring order (a
   table's cells are read column by column, which metadata cannot predict). A real difference lists the exact words
   missing from the page and the extra ones. Tables pymupdf can find *by their header labels* (paired by label, never
   by position) are also compared cell by cell.

## Statuses

| Status | Meaning |
|---|---|
| `MATCH` | the same after whitespace and case |
| `MATCHED_NORMALIZED` | the same after number/format folding (`93.70` = `93.7`, `$`, `,`, `%`, HTML) |
| `MATCHED_REORDERED` | the same words and numbers, in a different order or spacing |
| `MISMATCH` | different; the check says exactly what |
| `MISSING` | one side had content and the other had none |
| `NO_DATA` | nothing to compare (both sides empty, or a table the page tool cannot locate as a table: its values are then checked as text) |
| `SKIPPED` | the rule is switched off in a profile |
| `ERROR` | could not check; the message says why |

The scan passes when nothing is `MISMATCH`, `MISSING` or `ERROR`. Exit code `0` passes, `1` does not.

## Output

`out/validate/<scan id>/manifest.json` (every area and check, with the exact differences), `checks.csv` (one row per
check) and `<scan id>.jsonl` (the checkpoint: `--resume` skips finished checks). The Designer keeps its runs under the
system temp folder and shows the rendered PDF next to the result.

## Options

`--template NAME` (derive from the metadata) or `--profile NAME` (a hand-written profile, below), `--tin`, `--pdf`
(validate a PDF you already have instead of drawing one), `--only-area A,B`, `--resume`, `--workers N`, `--out`, `--env`.

## When the metadata is not enough: a hand-written profile

Rarely needed. `src/pdfreport/validate/profiles/<name>.toml` is typed TOML (unknown keys, bad regexes and missing
areas fail at load). It can set what cannot be derived: a different contract heading, extra cleanup rules, a
`header_y_threshold` or `ignore_bands` for a running header item that sits between body rows, `skip_indices`,
`row_filtering`, `value_filter`. `profiles/interim.toml` is the example. Run it with `--profile interim`.

## What it does not do, stated plainly

- It checks the page **against the same queries the report is drawn from**. It finds drawing, formatting, ordering,
  pagination and cleanup problems and any value that changes between query and page. It cannot tell you that a stored
  query itself is wrong; that needs an independently written expectation.
- Charts are pictures; their values are not read.
- Tables are compared cell by cell only where pymupdf recognizes them and they have header labels; one it cannot
  recognize (for example a table with a single data row) is checked as text instead, and the check says so.
- A report whose contract headings do not look like `[<n>. <name>]` needs a profile to say how to find a contract's pages.
- Provider- and contract-level areas are assumed to take one page each (`extra_pages` in a profile widens one).

## Baseline (verified live, provider 352528741; the informational report uses 123456789)

Every published report template validates with **no profile and no per-report tuning**:

| Template | Checks | Passed | Failed | Nothing to compare |
|---|---:|---:|---:|---:|
| `interim` | 39 | 25 | 0 | 14 |
| `interim_one` (single layout) | 39 | 25 | 0 | 14 |
| `interim_rebuilt` | 39 | 25 | 0 | 14 |
| `informational` | 38 | 23 | 0 | 15 |
| `my_interim` | 13 | 8 | 0 | 5 |
| `final_letter` | 3 | 3 | 0 | 0 |
| `thresholds` | 2 | 2 | 0 | 0 |

A scan takes 15 to 60 s, most of it drawing the report. The checks can fail: changing one value in the PDF
(`$136,807` to `$136,808`) fails exactly that cell; changing one word of a running header on one page
(`February` to `March`) fails exactly that section and names the swap. Both exit 1. Re-record this table whenever a
report or the data set changes.
