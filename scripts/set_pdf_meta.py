"""Set PDF document metadata in BOTH places where readers look for it.

Usage:
    python scripts/set_pdf_meta.py <in.pdf> <out.pdf> [--title=...] [--author=...]
                                   [--subject=...] [--keywords=...] [--creator=...]

Why this exists alongside pdftk: `pdftk update_info_utf8` rewrites only the
document Info dictionary, and PyMuPDF's `set_metadata` does the same. If the PDF
carries an XMP stream (/Metadata), its dc:title takes precedence and readers
keep showing the old value. The XMP packet therefore has to be patched too.
"""
import re
import sys

import pymupdf

sys.stdout.reconfigure(encoding="utf-8")

FIELDS = ("title", "author", "subject", "keywords", "creator")


def patch_xmp(xmp: str, opts: dict) -> str:
    """Replace the text of the first <rdf:li> inside <dc:title>/<dc:creator>."""
    def sub_block(text, block, value):
        pat = re.compile(r"(<%s\b.*?</%s>)" % (re.escape(block), re.escape(block)), re.S)
        m = pat.search(text)
        if not m:
            return text
        inner = m.group(1)
        new_inner = re.sub(r"(<rdf:li[^>]*>).*?(</rdf:li>)",
                           lambda mm: mm.group(1) + value + mm.group(2),
                           inner, count=1, flags=re.S)
        return text.replace(inner, new_inner, 1)

    if "title" in opts:
        xmp = sub_block(xmp, "dc:title", opts["title"])
    if "author" in opts:
        # XMP allows several creators; keep it simple and write one.
        xmp = sub_block(xmp, "dc:creator", opts["author"])
    return xmp


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {}
    for a in sys.argv[1:]:
        if a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            opts[k] = v
    if len(args) != 2:
        print(__doc__)
        return 2
    src, dst = args
    missing = [k for k in opts if k not in FIELDS]
    if missing:
        print("неизвестные поля: %s" % ", ".join(missing), file=sys.stderr)
        return 2

    doc = pymupdf.open(src)
    meta = dict(doc.metadata or {})
    for f in FIELDS:
        if f in opts:
            meta[f] = opts[f]
    doc.set_metadata(meta)

    xmp = doc.get_xml_metadata()
    if xmp:
        new_xmp = patch_xmp(xmp, opts)
        if new_xmp != xmp:
            doc.set_xml_metadata(new_xmp)
            print("XMP: пакет обновлён")
        else:
            print("XMP: менять нечего (поля уже верны или блоков нет)")
    else:
        print("XMP: потока /Metadata нет, достаточно Info")

    doc.save(dst, garbage=3, deflate=True)
    n = len(doc.get_toc())
    pages = doc.page_count
    doc.close()

    out = pymupdf.open(dst)
    got = out.metadata
    xmp_after = out.get_xml_metadata() or ""
    toc = len(out.get_toc())
    out.close()
    print("страниц: %d, закладок: %d -> %d" % (pages, n, toc))
    for f in FIELDS:
        print("  Info %-9s = %s" % (f, got.get(f)))
    m = re.search(r"<dc:title>.*?<rdf:li[^>]*>(.*?)</rdf:li>", xmp_after, re.S)
    print("  XMP  dc:title = %s" % (m.group(1) if m else "нет блока"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
