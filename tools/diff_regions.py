"""Dev tool: where do the differing pixels of a page sit? Counts them inside every image on the page."""
import sys

import numpy as np
import pymupdf

cand, ref, page = pymupdf.open(sys.argv[1]), pymupdf.open(sys.argv[2]), int(sys.argv[3]) - 1
render = lambda p: np.frombuffer((x := p.get_pixmap(dpi=150, colorspace=pymupdf.csRGB)).samples, np.uint8).reshape(x.height, x.width, 3)
a, b = render(cand[page]), render(ref[page])
d = np.abs(a.astype(int) - b.astype(int)).max(axis=2) > 16
total = d.sum()
print(f"page {page + 1}: {total} differing pixels ({total / d.size * 100:.2f}%)")
inside = np.zeros_like(d)
for info in cand[page].get_image_info():
    x0, y0, x1, y1 = (int(v * 150 / 72) for v in info["bbox"])
    n = d[y0:y1 + 1, x0:x1 + 1].sum()
    inside[y0:y1 + 1, x0:x1 + 1] = True
    print(f"  image {info['width']}x{info['height']} at ({x0},{y0})-({x1},{y1}): {n} differ ({n / max(1, (x1 - x0) * (y1 - y0)) * 100:.1f}% of its area)")
print(f"  outside images: {d[~inside].sum()}")
