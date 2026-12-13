# Seed data

`pdfreport seed` writes deterministic synthetic rows into the source tables (schema `CRCA_ANTM_DX`).
It builds every spec in `data/seed/*.toml`, deletes the rows it wrote before (`EDL_RUN_ID = 'SEED'`) and
inserts the new ones in one transaction. Re-running gives the same rows. `--dry-run` prints row counts only.

| Spec | What it is |
|---|---|
| `data/seed/reference.toml` | The reference report (provider 352528741, 4 contracts, 22 pages). |
| `data/seed/edge.toml` | A second synthetic provider (TIN 900000001) with its own contract ids: gain sharing with a limit, quality not met, risk sharing, no data, a provider name over 50 characters. |
| `data/seed/provider_avg_*.csv` | Average cost of every provider in a contract, one value per bar of the "distribution of provider avg. episode cost" chart (zeros are providers with no valid episodes). |

## Where each number comes from

| Kind | Source | Certainty |
|---|---|---|
| Table values on pages 2-22 (counts, totals, averages, thresholds, shares, metric rates, drug spend) | Text of the reference PDF | Exact: the real report queries return them (checked by `tools/run_queries.py`) |
| Provider base totals (episodes, cost) | Page text | Exact |
| Cost histogram counts and bin edges | Page text and chart labels | Exact (the query returns the printed labels and counts) |
| Quartile labels on the quality and cost charts | Chart images | Exact to the printed rounding (`tools/check_seed.py`) |
| Provider bars of the distribution chart | Measured from the chart image pixels | About one pixel (a few dollars); tune against `compare` in Phase 4 |
| Quartile ends P0 and P100, where no label shows them | Estimated | Tune in Phase 4 from bar lengths |
| Episode ids, per-episode costs, peer provider ids and names, which episodes used which category | Generated (seeded random numbers) | Synthetic by design |

No member-level value exists in any spec or row: the member identifier columns are never written.
Provider and organisation names are the ones printed on the report; peers are `Synthetic Provider <id>`.

## How the numbers are made to add up

- Provider base: peers get episode counts and costs chosen so that the contract's non-excluded episodes
  and total spend equal the printed provider base exactly, while each peer's average equals its bar.
- Cost histogram: the lowest and highest peer averages define seven equal bins; bin edges are fitted so
  their rounded values are the printed labels, and the reporting provider's episode costs fill each bin.
- Care categories: the reporting provider plus peers (12 by default, 32 for Back/Neck) form 4L+1 provider
  averages, so the percentile functions land exactly on the labelled quartiles. Utilisation counts are
  chosen so the base percentage rounds to the printed value, and one peer's average is solved so the
  base average matches.

## Checks

- `pytest tests/test_seed.py` recomputes base totals, bin counts, base percentages and quartiles from the built rows.
- `python tools/run_queries.py` runs every interim layout query against Snowflake (`SPEC=data/seed/edge.toml` for the edge provider).
- `python tools/check_seed.py` runs the chart queries and compares them with the spec.
