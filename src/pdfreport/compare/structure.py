"""Page count, page size, text, text spans and drawn lines/rectangles."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pymupdf

SPAN_TOLERANCE_PT = 1.0
SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")


@dataclass
class PageStructure:
    page: int
    size_equal: bool = True
    text_equal: bool = True
    span_problems: list[str] = field(default_factory=list)
    line_problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.size_equal and self.text_equal and not self.span_problems and not self.line_problems


def _spans(page) -> list[tuple]:
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                out.append((span["text"], SUBSET_PREFIX.sub("", span["font"]), span["size"], span["color"], span["bbox"]))
    return out


def _near(a, b) -> bool:
    return all(abs(x - y) <= SPAN_TOLERANCE_PT for x, y in zip(a, b))


def _compare_spans(cand, ref) -> list[str]:
    problems = []
    if len(cand) != len(ref):
        problems.append(f"{len(cand)} text spans, reference has {len(ref)}")
    for i, (c, r) in enumerate(zip(cand, ref)):
        if c[0] != r[0]:
            problems.append(f"span {i}: text {c[0]!r} vs {r[0]!r}")
        elif c[1] != r[1] or abs(c[2] - r[2]) > 0.01 or c[3] != r[3]:
            problems.append(f"span {i} {c[0]!r}: font/size/colour {c[1]} {c[2]:.2f} {c[3]:#x} vs {r[1]} {r[2]:.2f} {r[3]:#x}")
        elif not _near(c[4], r[4]):
            problems.append(f"span {i} {c[0]!r}: position {tuple(round(v, 1) for v in c[4])} vs {tuple(round(v, 1) for v in r[4])}")
        if len(problems) >= 8:
            break
    return problems


def _shapes(page) -> list[tuple]:
    """Each drawn line or rectangle as (kind, coordinates, stroke colour, fill colour, width)."""
    shapes = []
    for d in page.get_drawings():
        for item in d["items"]:
            kind = item[0]
            if kind == "l":
                coords = (item[1].x, item[1].y, item[2].x, item[2].y)
            elif kind == "re":
                coords = tuple(item[1])
            else:
                continue
            shapes.append((kind, coords, d.get("color"), d.get("fill"), d.get("width")))
    return shapes


def _compare_shapes(cand, ref) -> list[str]:
    problems = []
    if len(cand) != len(ref):
        problems.append(f"{len(cand)} lines/rectangles, reference has {len(ref)}")
    for i, (c, r) in enumerate(zip(cand, ref)):
        if c[0] != r[0] or not _near(c[1], r[1]):
            problems.append(f"shape {i}: {c[0]} {tuple(round(v, 1) for v in c[1])} vs {r[0]} {tuple(round(v, 1) for v in r[1])}")
        elif c[2] != r[2] or c[3] != r[3] or (c[4] or 0) != (r[4] or 0):
            problems.append(f"shape {i}: colour or width differs")
        if len(problems) >= 8:
            break
    return problems


def compare_structure(cand: pymupdf.Document, ref: pymupdf.Document) -> tuple[list[str], list[PageStructure]]:
    """Document-level problems (page count) and per-page results for the pages both files have."""
    document = []
    if len(cand) != len(ref):
        document.append(f"{len(cand)} pages, reference has {len(ref)}")
    pages = []
    for i in range(min(len(cand), len(ref))):
        c, r = cand[i], ref[i]
        result = PageStructure(i + 1, size_equal=(c.rect.width, c.rect.height) == (r.rect.width, r.rect.height),
                               text_equal=c.get_text() == r.get_text())
        result.span_problems = _compare_spans(_spans(c), _spans(r))
        result.line_problems = _compare_shapes(_shapes(c), _shapes(r))
        pages.append(result)
    return document, pages
