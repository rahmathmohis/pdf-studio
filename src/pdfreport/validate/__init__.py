"""`pdfreport validate`: config-driven PDF vs Snowflake validation scans.

Phases 0-3 of the validator design: typed TOML profiles, pure pymupdf extraction
(text/table/pages), structured comparison (text/table) and a resumable orchestrator
with a JSON manifest. OCR/stars/bargraph and LLM re-validation are optional extras and
live behind `[validate-ocr]` / `[validate-llm]` — nothing here imports them.
"""
from pdfreport.validate import compare, extract, profile, report, run, source

__all__ = ["compare", "extract", "profile", "report", "run", "source"]
