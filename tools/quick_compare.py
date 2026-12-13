"""Phase 1 helper: page count, text equality and pixel difference between two PDFs."""
import sys
import fitz

a, b = fitz.open(sys.argv[1]), fitz.open(sys.argv[2])
print("pages", len(a), len(b))
for i in range(min(len(a), len(b))):
    ta, tb = a[i].get_text().split(), b[i].get_text().split()
    pa = a[i].get_pixmap(dpi=150, colorspace=fitz.csGRAY)
    pb = b[i].get_pixmap(dpi=150, colorspace=fitz.csGRAY)
    if (pa.width, pa.height) != (pb.width, pb.height):
        print(i + 1, "size differs"); continue
    d = sum(1 for x, y in zip(pa.samples, pb.samples) if abs(x - y) > 16) / len(pa.samples)
    print(f"p{i+1:2d} text_equal={ta == tb} words={len(ta)}/{len(tb)} pixel_diff={d*100:.2f}%")
