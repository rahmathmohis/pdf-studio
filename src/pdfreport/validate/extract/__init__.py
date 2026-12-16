"""Pure PDF extraction for the validator: text with header/body y-threshold split,
tables with header-set matching and cross-page merge, and contract page slicing.

Extractors are stateless functions over `(pdf bytes, page range, rule)` — the
orchestrator is the only place that touches I/O and parallelism. MuPDF's C-level
state is not thread-safe across concurrent `find_tables`/`extract`/`get_text` calls
even on separately-opened documents (the legacy validator proved this), so all
pymupdf access inside this package takes the shared `FIND_TABLES_LOCK` in `_fitz`.
"""
from pdfreport.validate.extract.pages import AreaPageRange, resolve_layout, resolve_pages
from pdfreport.validate.extract.table import extract_tables
from pdfreport.validate.extract.text import extract_text

__all__ = ["AreaPageRange", "resolve_pages", "extract_tables", "extract_text"]
