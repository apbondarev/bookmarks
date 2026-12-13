"""Build a labelled contact sheet of PDF pages, for locating a section by eye
or with a single vision-model call.

Usage:
    python scripts/contact_sheet.py <pdf> <out.png> <first> <last> [dpi] [cols]

Each tile is one PDF page rendered at `dpi` (default 120) and labelled with its
1-based PDF index in the top-left corner.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> int:
    if len(sys.argv) < 5:
        print(__doc__)
        return 2
    pdf, out = sys.argv[1], sys.argv[2]
    first, last = int(sys.argv[3]), int(sys.argv[4])
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 120
    cols = int(sys.argv[6]) if len(sys.argv) > 6 else 6

    with tempfile.TemporaryDirectory() as td:
        prefix = Path(td) / "p"
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(first),
                        "-l", str(last), "-png", pdf, str(prefix)], check=True)
        paths = sorted(Path(td).glob("p-*.png"))
        if not paths:
            print("pdftoppm не выдал файлов", file=sys.stderr)
            return 1
        thumbs = []
        for p in paths:
            im = Image.open(p).convert("RGB")
            im.thumbnail((420, 600))
            thumbs.append((p, im))
        w = max(im.width for _, im in thumbs)
        h = max(im.height for _, im in thumbs)
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (w + 8) + 8, rows * (h + 8) + 8), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (p, im) in enumerate(thumbs):
            r, c = divmod(i, cols)
            x = 8 + c * (w + 8)
            y = 8 + r * (h + 8)
            sheet.paste(im, (x, y))
            num = int(Path(p).stem.split("-")[-1])
            draw.rectangle([x + 2, y + 2, x + 92, y + 26], fill="black")
            draw.text((x + 6, y + 6), "PDF %d" % num, fill="white")
        sheet.save(out)
        print(out, sheet.size, "tiles:", len(thumbs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
