"""Set or check PDF document metadata in BOTH places where readers look for it.

Usage:
    python scripts/set_pdf_meta.py <pdf> --check
    python scripts/set_pdf_meta.py <in.pdf> <out.pdf> [--title=...] [--author=...]
                                   [--subject=...] [--keywords=...] [--creator=...]

Why this exists alongside pdftk: `pdftk update_info_utf8` rewrites only the
document Info dictionary, and PyMuPDF's `set_metadata` does the same. If the PDF
carries an XMP stream (/Metadata), its dc:title takes precedence and readers
keep showing the old value. The XMP packet therefore has to be patched too.

--check prints Info title, XMP dc:title and the file name, and exits 1 when they
disagree or when a value looks like a typesetting source name rather than a book
title. Never fix a title without showing this to the user and asking first.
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


SOURCE_NAME_RE = re.compile(r"\.(fm|dvi|tex|ltx|lyx|ps|doc|wpd|book|in)$", re.I)
# Имена частей склейки у Кудрявцева: Glava3o9.fm, 2002890o8.fm, 2002900-1-3.pdf
PART_NAME_RE = re.compile(r"^(glava\d+|2002\d+)", re.I)


def diagnose(value: str):
    """Return why a title value is not a book title, or None if it looks fine."""
    v = (value or "").strip()
    if not v:
        return "пусто"
    if SOURCE_NAME_RE.search(v):
        return "имя исходника вёрстки"
    if PART_NAME_RE.search(v):
        return "имя части склейки"
    if all(ord(c) < 128 for c in v) and not re.search(r"[А-Яа-я]", v) \
            and not re.search(r"[A-Za-z]{5}", v):
        return "служебная строка"
    return None


def do_check(pdf: str) -> int:
    import os

    doc = pymupdf.open(pdf)
    info = (doc.metadata or {}).get("title") or ""
    xmp = doc.get_xml_metadata() or ""
    doc.close()
    m = re.search(r"<dc:title>.*?<rdf:li[^>]*>(.*?)</rdf:li>", xmp, re.S)
    xtitle = (m.group(1).strip() if m else "")
    stem = os.path.splitext(os.path.basename(pdf))[0]

    print("файл       : %s" % stem)
    print("Info title : %s" % (info or "нет"))
    print("XMP dc:title: %s" % (xtitle or ("нет блока XMP" if xmp else "нет XMP")))

    problems = []
    if xmp and info.strip() != xtitle.strip():
        problems.append("Info и XMP расходятся")
    for label, value in (("Info", info), ("XMP", xtitle)):
        why = diagnose(value)
        if why and not (label == "XMP" and not xmp):
            problems.append("%s: %s (%r)" % (label, why, value[:40]))
    if problems:
        print("ПРОБЛЕМА:")
        for p in problems:
            print("  - " + p)
        print("Показать эти значения пользователю и спросить, исправлять ли.")
        return 1
    print("Заголовок согласован в обоих местах.")
    return 0


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {}
    for a in sys.argv[1:]:
        if a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            opts[k] = v
    if "--check" in sys.argv[1:]:
        if len(args) != 1:
            print(__doc__)
            return 2
        return do_check(args[0])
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
