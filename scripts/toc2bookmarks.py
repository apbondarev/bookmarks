"""Convert a verbatim OCR/VL transcription of a Russian textbook table of
contents into pdftk Bookmark* blocks.

Usage:
    python scripts/toc2bookmarks.py <toc-text-file> [--offset=N] > bookmarks.txt

Expected input: plain text of the ОГЛАВЛЕНИЕ pages, one printed line per
output line, wrapped lines left wrapped and dot leaders kept — the shape
produced by `bl vision describe` on a 300 dpi page render:

    ГЛАВА III
    ЛИНЕЙНЫЕ И ДРУГИЕ ПРОСТЕЙШИЕ ПРЕОБРАЗОВАНИЯ
    § 1. Линейная функция . . . . . . . . . . . . . 108
    1. Целая линейная функция (108). 2. Функция w = 1/z (109). ...
    Упражнения к гл. III . . . . . . . . . . . . . . 141

Emitted entries (the small-print enumerations of points inside a paragraph
are dropped on purpose):
    level 1 — Предисловие / Введение / Глава N / Указатель / Приложение
    level 2 — § N and "Упражнения к гл. N"

A chapter heading carries no page of its own in a Russian TOC, so its page is
taken from the first entry below it that does have one.

--offset=N adds N to every printed page number; use it when the scan's printed
folios differ from PDF page indices (verify by rendering the page the TOC
claims a section starts on and reading its folio).
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

CHAPTER_RE = re.compile(r"^Г\s*Л\s*А\s*В\s*А\s+(?P<num>[IVXL]+|\d+)\b", re.IGNORECASE)
SECTION_RE = re.compile(r"^§\s*\d+")
# У Кудрявцева пункты имеют собственную строку-адрес и свою страницу
# ("30.1. Определение ряда ... 5"), поэтому идут отдельным уровнем 3; у
# Привалова такие же номера были мелким шрифтом внутри абзаца без страницы.
SUBSEC_RE = re.compile(r"^\d+\.\d+\*?\s*[.:]")
EXERCISES_RE = re.compile(r"^Упражнения\s+к\s+гл\.", re.IGNORECASE)
SUBITEM_RE = re.compile(r"^\d+\.\s")
# Stems, not full words: a Russian TOC prints these inflected ("Предисловия",
# "Приложения"), so \b-anchored full words silently drop real entries.
# "Из предисловия к ..." and "Литература к главе ..." are separate TOC entry
# kinds that some editions (Лаврентьев—Шабат) list with their own page.
FRONT_RE = re.compile(
    r"^(Предислови|Из\s+предислови|Введени|(Предметный|Предметно|Именной|Алфавитный)[-\s]"
    r"|Указател|Приложени|Послеслови|Литература)", re.IGNORECASE)
TOC_HEAD_RE = re.compile(r"^\d*\s*ОГЛАВЛENSION?\s*\d*$|^ОГЛАВЛЕНИЕ\s*\d*$|^\d+\s*ОГЛАВЛЕНИЕ$",
                         re.IGNORECASE)
LEADER_PAGE_RE = re.compile(r"[.\s·]{3,}(\d{1,4})\s*$")
TRAIL_PAGE_RE = re.compile(r"(\d{1,4})\s*$")

# Words that stay capitalised when a printed ALL-CAPS chapter title is folded
# to sentence case.
PROPER = {
    "Коши", "Римана", "Абеля", "Вейерштрасса", "Лобачевского", "Тейлора",
    "Лорана", "Морера", "Лиувилля", "Пикара", "Якоби", "Шварца", "Пуассона",
    "Руше", "Иенсена", "Блоха", "Ландау", "Шоттки", "Кебе", "Гёльдера",
    "Липшица", "Миттаг-Леффлера", "Эйлера", "Гаусса", "Адамара", "Грина",
    "Дирихле", "Остроградского", "Жордана", "Больцано", "Гейне", "Бореля",
    "Римана-Шварца", "Миттага", "Леффлера", "Вейерштрасса", "Шварца",
}


def split_page(line: str):
    """Split one logical entry into (title, page-number-or-None)."""
    m = LEADER_PAGE_RE.search(line)
    if m:
        return line[: m.start()].strip(" .·"), m.group(1)
    # Some lines carry the page number without leaders ("... ими 135").
    stripped = line.strip()
    if (SECTION_RE.match(stripped) or EXERCISES_RE.match(stripped)
            or SUBSEC_RE.match(stripped) or FRONT_RE.match(stripped)):
        m = TRAIL_PAGE_RE.search(stripped)
        if m:
            head = stripped[: m.start()].strip(" .·")
            if head and head[-1] not in "№(=":
                return head, m.group(1)
    return stripped.strip(" .·"), None


def sentence_case(title: str) -> str:
    """Fold a printed ALL-CAPS chapter title to readable sentence case."""
    if not title.isupper():
        return title
    out = []
    for word in title.split():
        core = word.strip(",;:.-")
        trailing = word[len(core):]
        if core.title() in PROPER:
            # Emit the canonical form, keep the printed punctuation: the book
            # sets these in caps too and returning `word` would leak caps.
            out.append(core.title() + trailing)
        else:
            out.append(word.lower())
    folded = " ".join(out)
    # Capitalise the start of the title and of every sentence inside it:
    # "теорема коши. интеграл коши" -> "Теорема Коши. Интеграл Коши".
    folded = folded[:1].upper() + folded[1:]
    return re.sub(r"([.:;!?]\s+)(\w)",
                  lambda m: m.group(1) + m.group(2).upper(), folded)


# TOC lines are written in the genitive case ("Предисловия", "Приложения");
# a bookmark label should read as a heading. Map the printed form to the label
# explicitly — appending the leftover ending to a canonical form produced
# "Предисловиея".
FRONT_LABELS = {
    "предисловия": "Предисловие",
    "предисловие": "Предисловие",
    "введение": "Введение",
    "введений": "Введение",
    "послесловие": "Послесловие",
}


def front_label(title: str) -> str:
    # Only fold the bare heading word; a qualified one ("Предисловие к пятому
    # изданию") keeps its printed wording.
    return FRONT_LABELS.get(title.lower().strip(" .·"), title)


def logical_entries(text: str):
    """Yield logical TOC lines, re-joining lines broken by hyphenation."""
    buf = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("=== ") or line.startswith("!!! "):
            # Block separators emitted by vl_describe.py; feeding its output
            # directly must not glue a filename onto a title.
            buf = None
            continue
        if not line or TOC_HEAD_RE.match(line) or line.upper().startswith("ОГЛАВЛЕНИЕ"):
            continue
        if re.fullmatch(r"\d{1,4}", line):
            continue            # колонтитул-фолио самой страницы оглавления
        starts = bool(CHAPTER_RE.match(line) or SECTION_RE.match(line)
                     or SUBSEC_RE.match(line)
                     or EXERCISES_RE.match(line) or SUBITEM_RE.match(line)
                     or FRONT_RE.match(line))
        if starts and buf is not None:
            yield buf
            buf = None
        if buf is None:
            buf = line
        elif buf.endswith("-"):
            buf = buf[:-1] + line          # undo the line-break hyphenation
        else:
            buf = buf + " " + line
        if buf is not None and LEADER_PAGE_RE.search(buf):
            yield buf
            buf = None
    if buf is not None:
        yield buf


def build(text: str, offset: int):
    """Yield (level, title, page) from a TOC transcription."""
    pending_chapter = None      # (roman, title)
    pending_page = None
    for entry in logical_entries(text):
        title, page = split_page(entry)
        if not title:
            continue
        m = CHAPTER_RE.match(title)
        if m:
            if pending_chapter and pending_page is not None:
                yield 1, pending_chapter, pending_page
            # "Глава I. Основные понятия": the separator dot is already in the
            # printed line, so strip it or the label reads "Глава I. . Основные".
            rest = title[m.end():].lstrip().lstrip(".:—-").strip()
            pending_chapter = "Глава %s. %s" % (
                m.group(1).upper(), sentence_case(rest)) if rest else "Глава %s" % m.group(1).upper()
            # Editions differ: Привалов prints "ГЛАВА III" with no page (the
            # chapter takes the page of its first §), Лаврентьев—Шабат print
            # "Глава I. Основные понятия . . . 9" with the page on the same
            # line. Use the printed page when it is there.
            pending_page = int(page) + offset if page else None
            if pending_page is not None:
                yield 1, pending_chapter, pending_page
                pending_chapter, pending_page = None, None
            continue
        if page is None:
            continue            # wrapped sub-item text, stray fragment
        page_num = int(page) + offset
        if SUBITEM_RE.match(title):
            continue
        if pending_chapter and pending_page is None:
            pending_page = page_num
            yield 1, pending_chapter, pending_page
            pending_chapter = None
        if EXERCISES_RE.match(title):
            yield 2, title, page_num
        elif SECTION_RE.match(title):
            yield 2, title, page_num
        elif SUBSEC_RE.match(title):
            yield 3, title, page_num
        elif FRONT_RE.match(title):
            # "Литература к главе N" lives inside a chapter, unlike a preface.
            level = 2 if re.match(r"^Литература", title, re.IGNORECASE) else 1
            yield level, front_label(title), page_num
    if pending_chapter and pending_page is not None:
        yield 1, pending_chapter, pending_page


def main() -> int:
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    offset = 0
    for a in sys.argv[1:]:
        if a.startswith("--offset="):
            offset = int(a.split("=", 1)[1])
    if not files:
        print(__doc__)
        return 2

    text = "\n".join(open(p, encoding="utf-8").read() for p in files)
    n = 0
    prev = 0
    problems = []
    for level, title, page in build(text, offset):
        if page < prev:
            problems.append("порядок нарушен: %s (%d) < %d" % (title, page, prev))
        prev = page
        n += 1
        # pdftk starts a new bookmark only at BookmarkBegin; without it every
        # following triple is treated as a duplicate of the first one.
        print("BookmarkBegin")
        print("BookmarkTitle: %s" % title)
        print("BookmarkLevel: %d" % level)
        print("BookmarkPageNumber: %d" % page)
        print()
    print("# записей: %d" % n, file=sys.stderr)
    for p in problems:
        print("# " + p, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
