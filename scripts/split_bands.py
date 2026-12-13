"""Split a rendered page PNG into overlapping horizontal bands, upscaled.

Small print (TOC sub-items, formulas) is easier to read for an OCR/VL model
when the page is cut into a few tall strips and enlarged.

Usage:
    python scripts/split_bands.py <src.png> <dst-prefix> [nbands] [scale]

Writes <dst-prefix>-<i>.png for i in 0..nbands-1.
"""
import sys
from pathlib import Path

from PIL import Image


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    src = Path(sys.argv[1])
    prefix = Path(sys.argv[2])
    nb = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    scale = float(sys.argv[4]) if len(sys.argv) > 4 else 1.5

    im = Image.open(src).convert("L")
    w, h = im.size
    overlap = h // 20
    step = (h + overlap) / nb
    for i in range(nb):
        top = max(0, int(i * step - overlap))
        bottom = min(h, int((i + 1) * step))
        crop = im.crop((0, top, w, bottom))
        if scale != 1.0:
            crop = crop.resize((int(crop.width * scale), int(crop.height * scale)),
                               Image.LANCZOS)
        dst = Path("%s-%d.png" % (prefix, i))
        crop.save(dst)
        print(dst, crop.size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
