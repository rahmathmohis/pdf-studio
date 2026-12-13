"""Pixel comparison at 150 DPI and the side-by-side / diff images."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

DPI = 150
PIXEL_STEP = 16          # a pixel differs when any colour channel differs by more than this (of 255)


def _render(page) -> np.ndarray:
    pix = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csRGB)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)


def compare_page(cand_page, ref_page, number: int, out_dir: Path, exclusions: list[tuple[float, float, float, float]]) -> float:
    """Fraction of differing pixels outside the exclusion boxes (points); writes the two images for the page."""
    a, b = _render(cand_page), _render(ref_page)
    if a.shape != b.shape:
        return 1.0
    differs = (np.abs(a.astype(int) - b.astype(int)).max(axis=2) > PIXEL_STEP)
    keep = np.ones(differs.shape, dtype=bool)
    scale = DPI / 72
    for x0, y0, x1, y1 in exclusions:
        keep[int(y0 * scale):int(y1 * scale) + 1, int(x0 * scale):int(x1 * scale) + 1] = False
    differs &= keep
    out_dir.mkdir(parents=True, exist_ok=True)
    side = np.concatenate([b, np.full((b.shape[0], 8, 3), 128, np.uint8), a], axis=1)
    Image.fromarray(side).save(out_dir / f"page_{number:02d}_side_by_side.png")
    overlay = (a.astype(float) * 0.35 + 255 * 0.65).astype(np.uint8)
    overlay[differs] = (255, 0, 0)
    Image.fromarray(overlay).save(out_dir / f"page_{number:02d}_diff.png")
    return float(differs.sum()) / float(keep.sum())
