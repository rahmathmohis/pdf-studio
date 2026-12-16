"""Text normalization for the comparators: a ported subset of comparison.py.

`basic` is pass-1 (lowercase + collapsed whitespace). `deep` is pass-2 semantic
cleaning minus the OCR-heuristic bits: nan/none/n-a become empty, HTML tags are
stripped, dash variants count as empty while that stays configurable, a trailing `%`
is removed and numeric precision is folded (93.70 == 93.7). Nothing here guesses at
"truth" — the two passes let a check report MATCH vs MATCHED_NORMALIZED.
"""
from __future__ import annotations

import re

_WS = re.compile(r"\s+")
_TAG = re.compile(r"<[^>]+>")
_BR = re.compile(r"<br\s*/?>", re.IGNORECASE)
_DASH_VARIANTS = {"-", "\u2013", "\u2014"}


def basic(text) -> str:
    """Pass-1: lowercase and collapse whitespace only. No semantic stripping."""
    if text is None:
        return ""
    text = str(text).lower().strip()
    return _WS.sub(" ", text)


def deep(text, *, dash_as_empty: bool = True) -> str:
    """Pass-2: semantic cleaning, applied only when the basic pass differs."""
    if text is None:
        return ""
    text = str(text).strip()
    if text.lower() in ("nan", "none", "n/a", "na"):
        return ""
    text = _BR.sub(" ", text)          # <br> becomes a space, then tags go
    text = _TAG.sub("", text)
    text = text.lower()
    text = _WS.sub(" ", text).strip()
    if dash_as_empty and text in _DASH_VARIANTS:
        return ""                    # a lone dash fills an empty cell on the PDF side
    had_percent = text.endswith("%")
    stripped = text.rstrip("%").strip()
    try:
        value = float(stripped)        # 93.70 -> 93.7, "1,234" keeps its comma and stays as-is
        text = str(value) if ("." in stripped or had_percent or _looks_numeric(stripped)) else text
    except ValueError:
        text = stripped if had_percent else text
    return text


def _looks_numeric(s: str) -> bool:
    """True when the string is a plain number that float() accepted (we already know)."""
    return bool(s) and all(ch.isdigit() or ch in ".+-eE" for ch in s)


def token(raw: str) -> str:
    """One whitespace-separated word, canonical: lower case; a number loses the dollar sign, commas, percent sign, parentheses and trailing zeros (93.70 == 93.7)."""
    word = str(raw).strip().lower()
    bare = word.replace("$", "").replace(",", "").replace("%", "").strip("()")
    try:
        from decimal import Decimal
        return format(Decimal(bare).normalize(), "f")
    except Exception:
        return word


def token_counts(text) -> dict[str, int]:
    """Word -> how often it occurs, after 	oken; HTML line breaks count as spaces."""
    counts: dict[str, int] = {}
    for word in _TAG.sub(" ", _BR.sub(" ", str(text or ""))).split():
        key = token(word)
        counts[key] = counts.get(key, 0) + 1
    return counts
