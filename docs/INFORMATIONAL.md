# Informational report seed

`data/seed/informational.toml` seeds provider **123456789 "Episodes Testing Group"** (payer Wellpoint, report month
February 2026, measurement period 01/01/2025 - 09/30/2025) so that the Informational Report renders from Snowflake the
way `EpisodeTestingGroup_123456789_InformationalReport_CY2024_TNAUG26.pdf` shows it. All rows are synthetic and carry
`EDL_RUN_ID = 'SEED'`; `pdfreport seed` replaces only those.

## What changed in the seed package

| File | Change |
|---|---|
| `seed/spec.py` | `Contract.informational`, `adj_cost`, `base_adj_cost`, `base_rsk_fctr`; thresholds, band, gate and history are optional for informational contracts (still required for the others, with the same error) |
| `seed/population.py` | `EPSD_INFRMTNL_IND` follows the contract; informational contracts get no thresholds, band, gate, gain/risk share; risk-adjusted and unadjusted spend and risk factors are separate (peers get a risk-factor line that reproduces both the printed base total spend and the printed average factor) |
| `seed/care_flex.py` | care-category rows for small provider bases: a peer may have several rows for one episode (one per rendering provider), so the base percentages (7 % ... 100 %) are reachable with a 38-episode base |
| `seed/solve.py` | `closest_counts`: exhaustive episode split over a few free providers |
| `seed/build.py` | no history rows and no threshold rows for informational contracts |

Existing specs are unaffected (every new field defaults to the old behaviour).

## What is seeded

Five informational contracts (`INFO_1_CABG` ... `INFO_5_PCI`; ids sort in episode order because the provider query
orders by contract id). Page 2 values are exact: valid episodes 1 / 9 / 3 / 54 / 1 and average risk-adjusted cost
$58,471 / $22,877 / $58,810 / $975 / $8,965.

Episode 1 (Coronary Artery Bypass Graft) is complete:

* 2 episodes, 1 included (spend $59,594, risk factor 1.02, risk-adjusted $58,471), 1 excluded.
* Provider base 38 included episodes, total spend $1,272,859, average $33,496, average risk factor 0.93, average
  risk-adjusted $36,157; 16 peers, 17 provider averages in total.
* Quartile band $29,106 / $39,378 / $46,004 (the 5th, 9th and 13th of the 17 provider averages).
* Five quality metrics (all `Informational`): you 100.0 / 0.0 / 100.0 / 0.0 / 100.0 %, base 71.1 / 10.5 / 36.8 / 1.9 /
  100.0 %, quartile labels as printed.
* Top-5 drugs, $20 each, in the printed order.
* Nine care categories: episodes with claims 1 1 0 1 0 1 1 1 0, you $67 / $216 / $0 / $36 / $0 / $9,014 / $48,723 / $415 / $0,
  base $389 / $135 / $740 / $25 / $54 / $5,503 / $29,395 / $507 / $3,359, base share 89 / 92 / 21 / 39 / 15 / 100 / 100 / 68 / 7 %,
  quartile labels as printed.

Episodes 2-5 carry only the summary row, a small provider base and episode rows, so their contract pages render (headline
numbers, "no quality metrics", blank cost page) and the footer says "of 21" as in the reference.

## Chart-only values (estimated)

| Value | How |
|---|---|
| 17 provider bars of the distribution chart | measured from the embedded chart image (about $250 per pixel); the 5th, 9th and 13th set to the printed quartile labels |
| P0 / P100 of the care-category charts | fitted so the "you" and "base" bars end where the printed bars end (a small grid search over the renderer's bar-length rule) |
| P0 / P100 of the quality charts | `P0 = 100` for the three 100 % metrics (no bar, as printed); `P0 = -0.14` and `-0.01` for the two 0.0 % metrics so a short bar is drawn as in the reference |

The reference quality and spend charts are not exactly reproducible with the printed labels: the printed bars do not follow the
quartile labels (for example "base $25" sits further right than its quartiles allow, and the "you 100.0 %" bar ends at 37 %).
The seed keeps the printed labels exact and fits P0/P100 for the bars.

## How it was verified

* `tests/test_seed_informational.py` (offline): every printed number is recomputed from the built rows.
* `python tools/check_informational.py` runs every query of the three informational sub-areas against Snowflake and
  compares with the printed values (62 checks, 0 differences).
* Render and compare (see below).

## Render and remaining differences

See the final report of the task for the compare numbers. Known differences that do not come from the seed data:

1. The reference pages are 612 x 828 pt; the renderer writes US letter (612 x 792).
2. Cover page: the reference has a file-path line ("\\\\WP000086381\\E$\\ClientOutput\\...") at the bottom that no layout row produces;
   cover rows 17 and 19 use `helvetica` 12 in the layout but the reference shows Calibri 14.
3. Overall page: the reference box shows "Vanderbilt Medical Group / 352528741"; the layout query returns the provider's own name
   and TIN (here "Episodes Testing Group / 123456789").
4. Episode summary page: the layout writes the star as a DejaVu text glyph (word "★" in the text layer), the reference uses an
   image; the two chart legends "You" and "Tennessee Providers" are text in the reference; the cost histogram labels in the
   reference ("Below $23376 ... Above $56467") cannot come from the same 17 provider averages as the distribution bars (its minimum
   and maximum would be 16,758 and 63,084, but the bars reach 81,017); the seed follows the bars.
5. Footnotes on the summary and cost pages read "* If a pharmacy ..." in the reference and "*If a pharmacy ..." in the layout rows.
6. Quality page: the metric descriptions wrap at "post-" / "trigger" in the reference.
