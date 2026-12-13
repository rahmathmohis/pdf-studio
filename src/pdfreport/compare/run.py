"""`pdfreport compare`: judge a rendered PDF against the reference and write images to out/compare/."""
from __future__ import annotations

from pathlib import Path

import pymupdf

from pdfreport.compare.raster import compare_page
from pdfreport.compare.structure import compare_structure

MAX_DIFFERING_PIXELS = 0.005       # 0.5% of the page


def compare(candidate: Path, reference: Path, out_dir: Path, exclusions: dict[int, list[tuple]] | None = None) -> bool:
    """Print one line per page and the verdict; True only when every criterion passes on every page."""
    exclusions = exclusions or {}
    for label, path in (("candidate", candidate), ("reference", reference)):
        if not Path(path).is_file():
            print(f"FIX    {label} PDF not found: {path}")
            return False
    cand, ref = pymupdf.open(candidate), pymupdf.open(reference)
    document, pages = compare_structure(cand, ref)
    ok = not document
    for problem in document:
        print(f"FAIL   document: {problem}")
    for page in pages:
        pixels = compare_page(cand[page.page - 1], ref[page.page - 1], page.page, out_dir, exclusions.get(page.page, []))
        passed = page.ok and pixels <= MAX_DIFFERING_PIXELS
        ok &= passed
        print(f"{'ok  ' if passed else 'FAIL'}   page {page.page:2d}: size {'=' if page.size_equal else '!='}  "
              f"text {'=' if page.text_equal else '!='}  spans {len(page.span_problems)} problems  "
              f"lines {len(page.line_problems)} problems  pixels {pixels * 100:.2f}% differ")
        for problem in (page.span_problems + page.line_problems)[:3]:
            print(f"         {problem}")
    print(f"{'PASS' if ok else 'FAIL'}   {len(pages)} pages compared; images in {out_dir}")
    return ok
