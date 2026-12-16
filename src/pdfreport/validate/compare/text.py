"""compare_text: whole-string comparison with an explicit first_diff.

Legacy comparison.py compare_text used MD5 phases; the rebuild reports *where* text
differs. Equality is tested twice: the basic pass (whitespace/case) then the deep pass
(semantic cleaning). Both-empty is NO_DATA, exactly-one-empty is MISSING, and a real
difference produces MISMATCH with a first_diff {pdf_snippet, sf_snippet, offset}.
"""
from __future__ import annotations

from pdfreport.validate.compare.normalize import basic, deep, token_counts
from pdfreport.validate.model import MATCH, MATCHED_NORMALIZED, MATCHED_REORDERED, MISMATCH, MISSING, NO_DATA

_SNIPPET = 24


def _strip_html(text: str) -> str:
    import re
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("\n", " ")


def first_diff(pdf: str, sf: str) -> dict | None:
    """First position where the raw strings differ, with a small snippet of each."""
    if pdf == sf:
        return None
    n = min(len(pdf), len(sf))
    for i in range(n):
        if pdf[i] != sf[i]:
            return {"pdf_snippet": pdf[max(0, i - _SNIPPET):i + _SNIPPET],
                    "sf_snippet": sf[max(0, i - _SNIPPET):i + _SNIPPET], "offset": i}
    return {"pdf_snippet": pdf[max(0, n - _SNIPPET):], "sf_snippet": sf[max(0, n - _SNIPPET):], "offset": n}


def token_diff(pdf: str, sf: str, limit: int = 25) -> dict:
    """Words the page lacks (missing: expected but not drawn) and words it has extra (extra), as multisets."""
    have, want = token_counts(pdf), token_counts(sf)
    missing = [w for w, n in want.items() for _ in range(max(0, n - have.get(w, 0)))]
    extra = [w for w, n in have.items() for _ in range(max(0, n - want.get(w, 0)))]
    same_characters = bool(missing or extra) and sorted("".join(missing)) == sorted("".join(extra))
    return {"missing": missing[:limit], "extra": extra[:limit], "missing_total": len(missing), "extra_total": len(extra),
            "same_characters": same_characters}


def compare_text(pdf: str, sf: str, *, dash_as_empty: bool = True, allow_reorder: bool = False) -> dict:
    """Compare two text strings. Returns a dict shaped like the legacy result:
    {status, matched, pdf_len, sf_len, first_diff}. `kind` stays a caller concern."""
    pdf_val = str(pdf or "").strip()
    sf_val = str(sf or "").strip()

    if not pdf_val and not sf_val:
        return {"status": NO_DATA, "matched": False, "pdf_len": 0, "sf_len": 0, "first_diff": None}

    pdf_clean = basic(_strip_html(pdf_val))
    sf_clean = basic(_strip_html(sf_val))
    if pdf_clean == sf_clean:
        return {"status": MATCH, "matched": True, "pdf_len": len(pdf_val), "sf_len": len(sf_val), "first_diff": None}
    if deep(pdf_val, dash_as_empty=dash_as_empty) == deep(sf_val, dash_as_empty=dash_as_empty):
        return {"status": MATCHED_NORMALIZED, "matched": True, "pdf_len": len(pdf_val), "sf_len": len(sf_val),
                "first_diff": None}
    if not pdf_val or not sf_val:
        return {"status": MISSING, "matched": False, "pdf_len": len(pdf_val), "sf_len": len(sf_val),
                "first_diff": first_diff(pdf_val, sf_val)}
    diff = first_diff(pdf_val, sf_val)
    tokens = token_diff(pdf_val, sf_val)
    if allow_reorder and ((not tokens["missing_total"] and not tokens["extra_total"]) or tokens["same_characters"]):
        return {"status": MATCHED_REORDERED, "matched": True, "pdf_len": len(pdf_val), "sf_len": len(sf_val), "first_diff": None}
    if diff is not None:
        diff["tokens"] = tokens
    return {"status": MISMATCH, "matched": False, "pdf_len": len(pdf_val), "sf_len": len(sf_val), "first_diff": diff}
