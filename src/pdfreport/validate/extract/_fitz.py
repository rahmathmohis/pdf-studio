"""Shared MuPDF guard: every find_tables/extract/get_text in this package serialises
on the same lock (legacy `_fitz_find_tables_lock`, see pdf_text_extraction_handler.py).
"""
from __future__ import annotations

import threading

FIND_TABLES_LOCK = threading.Lock()
