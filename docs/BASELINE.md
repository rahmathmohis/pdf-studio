# Phase 1 baseline: the untouched legacy renderer against the seeded database

Command (the legacy code is unmodified; `tools/baseline_legacy.py` only stubs pyspark, awsglue, boto3 and the connector, and serves fonts and images from a local folder):

    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe tools/baseline_legacy.py --tin 352528741 --out out/baseline
    .venv/Scripts/python.exe tools/quick_compare.py out/baseline/352528741.pdf "<reference pdf>"

## Measured result (reference provider, synthetic seed)

- 22 pages, same as the reference; every page's extracted words are identical to the reference (22 of 22).
- Pixel difference at 150 DPI (any gray step > 16): 0.00% on pages 1, 2, 7, 12, 17, 21, 22. Chart pages 3-6, 8-11, 13-16, 18-20 range 0.27%-1.75%.
- The residual differences are the chart-only values (provider bars, P0/P100, distribution shape) that the reference PDF does not state as numbers; they were estimated from the image. They are Phase 4 tuning, not a renderer difference. The 0.5% threshold is not yet met on the pages above 0.5%.

## Findings that shape the rebuild

1. **NULL versus empty string.** Legacy expects an empty cell to be `''`, not NULL (`xlabel_l.split(' ')` crashes on NULL). The loader now keeps empty text cells as `''` and turns empty numeric cells and the `NULL` token into NULL. The rebuild must handle NULL explicitly rather than rely on this.
2. **pandas 3 string dtype** turns NULL into `nan`, which is truthy, so legacy ran the query text `nan`. The harness sets `pd.options.future.infer_string = False`.
3. **Backslash escaping.** The sample metadata file escapes a backslash twice (`\\\\n`). Loaded as Snowflake `COPY` would, `\\` is one backslash, so the stored text is `\\n`, which the SQL literal turns into `\n` and legacy turns into a line break. The loader now applies that file escape.
4. **Assets.** Images were cut from the reference PDF (mapping inferred from page content); three are not in the reference (GREEN_avg_epsd_cost, No_Quality_Link_Shared_To_Gain, No_Data_Available_Cost_Band). `Helvetica.ttf` is deliberately absent: the reference uses the base-14 Helvetica, which matches legacy failing to register it.
5. `USE WAREHOUSE` statements in legacy are ignored by the harness.
