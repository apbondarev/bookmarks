"""Assemble a pdftk `update_info_utf8` file from a dump and bookmark blocks.

Usage:
    python scripts/build_info.py <dump.txt> <bookmarks.txt> <out-info.txt>

<dump.txt> is `pdftk <pdf> dump_data_utf8 output ...`; it carries the document
metadata, NumberOfPages, PageMedia* and PageLabel* sections. The Bookmark*
blocks from <bookmarks.txt> replace any bookmarks already present in the dump
and are inserted right after NumberOfPages, which is where pdftk expects the
bookmark section.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

SKIP_PREFIXES = ("BookmarkBegin", "BookmarkTitle:", "BookmarkLevel:",
                 "BookmarkPageNumber:")


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    dump_path, marks_path, out_path = sys.argv[1:4]

    with open(dump_path, encoding="utf-8") as f:
        dump_lines = f.read().splitlines()
    with open(marks_path, encoding="utf-8") as f:
        marks = [l.rstrip("\r\n") for l in f if l.strip()]
    marks = [l for l in marks if not l.startswith("#")]
    if not marks:
        print("no bookmark lines in %s" % marks_path, file=sys.stderr)
        return 1
    for line in marks:
        key, _, value = line.partition(":")
        if not value.strip() and key.strip() != "BookmarkBegin":
            print("пустое значение: %r" % line, file=sys.stderr)
            return 1

    # Drop the dump's own (possibly stale/empty) bookmark section; each bookmark
    # in <bookmarks.txt> already carries its own BookmarkBegin.
    kept = [l for l in dump_lines if not l.strip().startswith(SKIP_PREFIXES)]

    out, inserted = [], False
    for line in kept:
        out.append(line)
        if not inserted and line.strip().startswith("NumberOfPages:"):
            out.extend(marks)
            inserted = True
    if not inserted:
        print("в дампе нет строки NumberOfPages", file=sys.stderr)
        return 1

    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    n = sum(1 for l in marks if l.startswith("BookmarkTitle:"))
    print("записей закладок: %d -> %s" % (n, out_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
