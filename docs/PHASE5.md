# Phase 5: harden

## Done
- `pdfreport all --reference <pdf>`: init -> load-metadata -> seed -> assets -> render -> compare, stopping at the first failure (`src/pdfreport/pipeline.py`).
  Run against the live database: init, load-metadata (357 + 14 rows match), seed, assets and render all succeeded; the compare step
  there crashed on a wrong reference path I typed, so `compare` now reports a missing file and returns failure instead of a traceback.
  The compare was then run on the same render separately: PASS on 22 pages (same numbers as PHASE4.md).
- Seed: the threshold table `VB_DX_ACPTBL_CMNDL_THRSHLDS_ANL` gets one wave-1 row per contract from the existing specs
  (acceptable, commendable and gain-sharing limit). The thresholds report now shows 8 contract rows (Waves 2-9 stay empty: no data).
- README.md and docs/METADATA_GUIDE.md (how to add a report with only the two tables).
- Tests: 62 pass offline (new: pipeline stops at the first failure, threshold seed rows, missing-file compare).

## Not done / open
- A real clean-checkout run (fresh clone, new venv, `.env` only) has not been done; only the pipeline on this checkout.
- `all` needs a reference PDF; without one use `render`.
- The informational family still has no report definition or seed. Reference PDFs for it exist next to the project
  (`EpisodeTestingGroup_123456789_InformationalReport_CY2024_TNAUG26.pdf` and others) but are different reports (other contracts, other providers).
- Metadata sample for thresholds has no `bold_numbers` key, so its page number is not bold.
- Back/Neck 403-slot count is still unconfirmed; ARCHITECTURE.md is still the Phase 0 proposal.
- README says Python 3.11+ should work: only 3.14 was run.
