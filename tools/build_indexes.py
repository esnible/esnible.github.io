#!/usr/bin/env python3
"""Write this site's own author and title indexes, pointing at its HTML (#495).

    python3 -B tools/build_indexes.py            # dry run: counts only
    python3 -B tools/build_indexes.py --write    # write the two pages

Reads `docs/index-diff.tsv` and `docs/page-anchors.tsv`, both written by
`tools/build_articles.py`, and writes `jons/author-index.md` and
`jons/title-index.md`.  It opens no PDF and reads no `jons/` Markdown, so it
costs a second and can be re-run after any pass that records new boundaries --
rebuild the tables first, then these.

What these are, and what they are not
-------------------------------------
They are the **Society's own index, repointed**.  Every entry, every subject
keyword and every author attribution is theirs; nothing here is a title this
repository invented, and nothing is dropped.  What changes is where an entry
sends a reader:

    their page   [14](/archive/ONS_164.pdf#page=14)       a PDF, at a guessed page
    this page    [14](/jons/ONS_164.html#page-14)         the text, at a measured one

`#page=N` in their links is a 1-based viewer page standing in for the printed
folio, and the two coincide only where the volume's offset makes them.  For a
supplement bound into a volume they do not coincide at all: their generator
strips `sup.` and links the main volume, so those entries land tens of pages
from the article.  `docs/page-anchors.tsv` holds the measured relation, and
these pages use it.

Three link states, and the page says which
------------------------------------------
* **anchored** -- the page number is a link.  To the article's own anchor
  where `tools/add_article_anchors.py` wrote one, which lands on the piece
  rather than on the top of its first page and needs no measured boundary at
  all; otherwise to the measured page boundary.
* **file only** -- we hold the volume but no boundary is recorded for that
  page, so the volume is a link and the page number is not.  Saying `#page-14`
  here would be inventing a boundary nobody measured (#484).
* **unlinked** -- we do not hold the volume.  Plain text, like their own
  `/jons/unavailable/`, but without the dead link.

Sorting
-------
The title index sorts the way `titleindex.py` does -- hamza stripped, a lone
hyphen read as an en dash, case folded -- so that an entry sits in the same
place on both sites.  The author index sorts on the `Author` cell as filed.
"""
import argparse
import csv
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_articles import resolve_volume, undate     # noqa: E402

DOCS = Path("docs")
JONS = Path("jons")

DIFF = DOCS / "index-diff.tsv"
ANCHORS = DOCS / "page-anchors.tsv"

LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]


def load_tsv(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def sort_key(title):
    """`titleindex.py`'s `library_sort_key`, so both sites file an entry alike."""
    if title.startswith("\u2018"):
        title = title[1:]
    if title.count("-") == 1 and title.count("\u2013") == 0:
        title = title.replace("-", "\u2013", 1)
    return title.upper()


def bucket(key):
    """The letter heading an entry files under; `#` for everything else."""
    for ch in key:
        if ch.isalpha():
            return ch.upper() if ch.upper() in LETTERS else "#"
        if ch.isdigit():
            return "#"
    return "#"


def esc(text):
    """Markdown that must survive inside a table cell."""
    return text.replace("|", "\\|").replace("[", "\\[").replace("]", "\\]")


def untrail(cell):
    """Strip a trailing `; ` left by a blank continuation row.

    `load_delimited_file` merges a continuation into the entry above with
    `"; "` joins, and some of the master's continuation rows are entirely
    blank, so four cells of the entry above each one end in a separator with
    nothing after it.  It carries no information and it is published as-is on
    their site; it is dropped here.  Nothing else about a cell is touched.
    """
    return re.sub(r"[;,]\s*$", "", cell.strip())


# `load_delimited_file`'s own two substitutions, so an attribution reads the
# same on both sites.
def author_text(cell):
    cell = untrail(cell)
    return "Unknown" if cell in ("", "?") else cell


def volume_cell(row, held):
    """The volume, each number we hold linked to its text.

    `held` is the set of stems in `jons/`, not the files that carry anchors:
    a volume whose page boundaries have never been measured is still a volume
    we hold, and its text is still worth reaching.
    """
    out = []
    for token in [t.strip() for t in row["volume"].replace(";", ",").split(",")]:
        if not token:
            continue
        stem, _ns, _why = resolve_volume(token, held)
        out.append(f"[{esc(token)}](/jons/{stem}.html)" if stem else esc(token))
    return ", ".join(out)


def pages_cell(row):
    """The pages, the first one linked to the article, or failing that the page.

    The article anchor is the better target of the two and it is preferred
    wherever the corpus carries one: it lands on the piece rather than on the
    top of the page it starts on, and it is right even where no page boundary
    was ever measured.  The page anchor is the fallback, not the first choice
    (#494).
    """
    pages = untrail(undate(row["pages"]))
    stem, folio = row["file"], row["folio"]
    anchor = row.get("anchor") or row["page_anchor"]
    if not (folio and anchor and stem):
        return esc(pages)
    # The cell may be a range, a list, or Excel's date coercion; `folio` is
    # already the repaired first page, so splice on its printed form.
    head = str(folio)
    rest = pages
    m = re.match(r"\s*(?:[A-Z][a-z]{2}|\d+)\s*(.*)$", pages)
    if m:
        rest = m.group(1)
    return f"[{head}](/jons/{stem}.html#{anchor}){esc(rest)}"


def supplied(row):
    """True where this repository supplies the entry, not the Society."""
    return row.get("origin", "society") != "society"


def article_cell(row):
    keyword, phrase = row["keyword"], row["phrase"]
    text = esc(f"{keyword} \u2013 {phrase}" if keyword else phrase)
    # The asterisk is the provenance mark, and the note under the intro says
    # what it means.  Appended after `esc`, so it is never escaped away.
    return f"{text} \\*" if supplied(row) else text


def table(rows, columns, held):
    out = ["| " + " | ".join(h for h, _ in columns) + " |",
           "|" + "|".join(" --- " for _ in columns) + "|"]
    for row in rows:
        out.append("| " + " | ".join(f(row, held) for _, f in columns) + " |")
    return out


def page(title, intro, rows, columns, keyfn, held):
    letters = sorted({bucket(keyfn(r)) for r in rows})
    out = [
        "---",
        "layout: page",
        f"title: {title}",
        "---",
        "",
        f"# {title}",
        "",
    ] + intro + [
        "",
        " · ".join(f"[{ch}](#{ch.lower() if ch != '#' else 'other'})"
                   for ch in letters),
        "",
    ]
    rows = sorted(rows, key=lambda r: (bucket(keyfn(r)), keyfn(r)))
    current = None
    for row in rows:
        letter = bucket(keyfn(row))
        if letter != current:
            current = letter
            out += ["", f"## {letter if letter != '#' else 'Other'}",
                    "{: #" + (letter.lower() if letter != "#" else "other") + "}",
                    ""]
            out += table([], columns, held)
        out.append("| " + " | ".join(f(row, held) for _, f in columns) + " |")
    out.append("")
    return "\n".join(out) + "\n"


INTRO = [
    "Two sets of entries, and the table says which is which.",
    "",
    "Entries **without** an asterisk are the Society's own, repointed at the",
    "text on this site: the entry, its subject keyword and its author",
    "attribution are theirs, from",
    "[the title index](https://www.orientalnumismaticsociety.org/jons/title-index/)",
    "and",
    "[the author index](https://www.orientalnumismaticsociety.org/jons/author-index/).",
    "None of them is dropped here.",
    "",
    "An entry marked **\\*** is supplied by this repository and appears in no",
    "index of the Society's. These are the Information Sheets and the",
    "Occasional Papers, which the Society's master index does not cover --",
    "its volume numbers are newsletter numbers only, so there was no entry to",
    "repoint. Each title, author and year is read from the volume's own",
    "printed masthead, and the subject keyword is left empty rather than",
    "invented. Where a masthead prints no date or carries no byline, the cell",
    "is empty and nothing is guessed. See `docs/monographs.tsv` for the",
    "reading behind each one.",
    "",
    "A **page number is a link** where this site holds that volume and can",
    "reach the piece: to the article itself where the text carries its own",
    "anchor, and otherwise to the printed page, where that page's boundary has",
    "been measured. Where only the volume is a link, we hold the text but have",
    "located neither. Plain text means the volume is not here yet.",
    "",
    "Generated by `tools/build_indexes.py` from `docs/index-diff.tsv`; see",
    "`docs/article-inventory.md`.",
]

TITLE_COLUMNS = [
    ("Article", lambda r, h: article_cell(r)),
    ("Author", lambda r, h: esc(author_text(r["author"]))),
    ("Volume", volume_cell),
    ("Page(s)", lambda r, h: pages_cell(r)),
    ("Year", lambda r, h: esc(untrail(r["year"]))),
]

AUTHOR_COLUMNS = [
    ("Author", lambda r, h: esc(author_text(r["author"]))),
    ("Article", lambda r, h: article_cell(r)),
    ("Volume", volume_cell),
    ("Page(s)", lambda r, h: pages_cell(r)),
    ("Year", lambda r, h: esc(untrail(r["year"]))),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write the two pages")
    args = ap.parse_args()

    for path in (DIFF, ANCHORS):
        if not path.exists():
            sys.exit(f"{path} is missing -- run tools/build_articles.py --write")
    if not JONS.is_dir():
        sys.exit(f"no {JONS}/ here -- run from the repository root")
    rows = load_tsv(DIFF)
    held = {p.stem for p in JONS.glob("*.md")}

    def linked(row):
        return bool(row["folio"] and row["file"]
                    and (row.get("anchor") or row["page_anchor"]))

    to_article = sum(1 for r in rows if linked(r) and r.get("anchor"))
    to_page = sum(1 for r in rows if linked(r) and not r.get("anchor"))
    anchored = to_article + to_page
    file_only = sum(1 for r in rows if not linked(r) and r["file"])
    unlinked = len(rows) - anchored - file_only

    pages = {
        JONS / "title-index.md": page(
            "Title Index", INTRO, rows, TITLE_COLUMNS,
            lambda r: sort_key(article_cell(r)), held),
        JONS / "author-index.md": page(
            "Author Index", INTRO, rows, AUTHOR_COLUMNS,
            lambda r: sort_key(author_text(r["author"])), held),
    }
    for path, text in pages.items():
        print(f"{path}\t{len(text.splitlines())} lines\t{len(text)} bytes")
        if args.write:
            path.write_text(text, encoding="utf-8")
    print(f"entries\t{len(rows)}")
    print(f"  the Society's, repointed\t{sum(1 for r in rows if not supplied(r))}")
    print(f"  supplied here, marked *\t{sum(1 for r in rows if supplied(r))}")
    print(f"page is a link\t{anchored}")
    print(f"  to the article\t{to_article}")
    print(f"  to the printed page\t{to_page}")
    print(f"volume only is a link\t{file_only}")
    print(f"not linked at all\t{unlinked}")
    print(f"generated\t{datetime.date.today().isoformat()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
