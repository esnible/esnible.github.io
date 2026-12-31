#!/usr/bin/env python3
"""Articles the corpus holds that the Society's published index has no entry for.

`docs/index-diff.tsv` is one row per *published index entry*, measured against
the corpus.  This is the other direction, and #495 reserved the verdict
`NO-ENTRY` for it without being able to emit one: it needs an inventory of our
own saying which heading in the corpus is an article title, and heading level
does not say -- `IS_001` uses `#` for the article title, for the author's name
and for a section heading alike.

What makes the question answerable now is not a new rule but a repaired file.
#515 and #517 found the titles that were not headings, #501 set them as
headings, and the byline came with them: **a title printed with somebody's name
under it is an article, and a section head is not.**  That is the whole test
here, and it is the corpus's own typography rather than a guess.

Why a table of its own
----------------------
A `NO-ENTRY` has no index entry, so appended to `index-diff.tsv` its `line`,
`author`, `year` and `keyword` cells would all be empty -- one row per entry is
what that table is.  It does **not** reach `docs/articles.tsv` either: every row
there derives from a master entry, and an article the index does not know would
be the first with no master behind it.  (Ed's call, 2026-12-30, both ways.)

For the same reason no row here carries an article `id`. The slug an article
anchor is built from comes from the master's own descriptive phrase, because
the master is stable and an OCR'd heading is not (`docs/article-inventory.md`).
There is no master phrase for these, so there is nothing to derive, and writing
an id off the heading would be a citation that the next repair pass breaks.
A reader cites the page: `page_anchor` is the one #494 wrote.

`finding` -- why a candidate is not simply believed
---------------------------------------------------
The test above cannot tell an article the index missed from four other things
that reach it, so each row says which it thinks it has rather than dropping any
of them silently.  Only the first is a finding about the index:

    no-entry         a heading in title case, with a byline, ending where a
                     title ends, and the index has nothing for it
    unmatched-entry  the index *does* have an entry on that very page, by that
                     author, which the matching failed to pair with this
                     heading -- the entry is in `index_entry`.  Not a missing
                     entry but a missed match, which is #497's business, and
                     filed here because the heading is where the evidence is.
                     It was worth measuring: it accounts for over a quarter of
                     what the test first called a missing article
                     An entry whose phrase spells out the heading counts here
                     whatever page it is cited to, and that outranks the shape
                     test below -- `ONS_215`'s one-word `TĀRAM` is a title the
                     index names, not the fragment it looks like
    entry-elsewhere  the index has an unmatched entry by the same author in the
                     same volume but on another page.  It may be this article
                     mis-cited, or a second piece of theirs; the tables cannot
                     say, so the page settles it and not this screen
    fragment         it ends on a word no title ends on (`THE ... HOARD OF`),
                     or is a single word: a display title #501 could not join,
                     because no index entry corroborated the join
    legend           no Latin letters in it at all -- a coin legend set as a
                     heading in an English-language journal, which is
                     `transcribe-foreign-script`'s business, not an article
    prose            it opens lowercase: a sentence `pdfmd` marked as a
                     heading, which is `restore-headings`' business

The last three are findings about the file, and each names the skill that owns
it.  `index_entry` is filled in wherever one collides, whatever the finding:
`ONS_201` is both a fragment of a title and an entry the index spells
`Diskhashkho` for a hoard the article calls `Dikhashkho`, and a reader wants to
see both.

Usage
-----
    python3 -B tools/find_unindexed_articles.py              # counts only
    python3 -B tools/find_unindexed_articles.py --rows       # the table, to stdout
    python3 -B tools/find_unindexed_articles.py --write      # docs/no-entry.tsv

Read-only over `jons/`: it opens no PDF, writes nothing into the corpus, and
reads `docs/articles.tsv` for the lines an index entry already matched.
"""
import argparse
import collections
import csv
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, ".claude", "skills", "restore-headings",
                                "scripts"))

import build_articles as BA                      # noqa: E402
import detect_section_heads as SH                # noqa: E402

ARTICLES = os.path.join(HERE, "docs", "articles.tsv")
DIFF = os.path.join(HERE, "docs", "index-diff.tsv")
OUT = os.path.join(HERE, "docs", "no-entry.tsv")

HEADER = ("file", "folio", "page_anchor", "line", "level", "finding", "title",
          "byline", "section", "index_entry", "measured")

# A title does not end on these, so a heading that does is a line of one.
UNFINISHED = {"of", "and", "the", "in", "from", "to", "a", "an", "with", "on",
              "for", "by", "at", "as", "or", "its", "their", "under", "about"}
LATIN = re.compile(r"[A-Za-z\u00c0-\u024f]")
# A department heading the newsletters print above a group of pieces. A review
# prints the *reviewed book's* author under its title, so a candidate there is
# not an article of ours, and `docs/article-inventory.md` says the same about
# the index side.
REVIEW_SECTIONS = {"reviews", "book reviews", "new publications"}


def unmatched_entries(path):
    """{(file, folio): [(phrase, author), ...]} -- entries that matched nothing.

    Keyed by the folio the index cites, so a candidate can be checked against
    what the index says about its own page before it is called missing.
    """
    out = collections.defaultdict(list)
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["verdict"] == "NO-ARTICLE" and r["file"] and r["folio"]:
                out[r["file"]].append((r["folio"], r["phrase"], r["author"]))
    return out


def entry_for(entries, stem, folio, title, byline):
    """-> (how, "f<folio>: phrase | author") for an unmatched entry by this author.

    Matched on the surname, because the index inverts a name to `Rhodes, N` and
    the page prints `N.G.Rhodes`.  Requiring the author keeps a busy page's
    other entries from being paired with a heading they have nothing to do with.

    `how` grades the evidence, and the grading is the point: an entry the index
    cites to *this very page* is almost certainly this article, and saying the
    index has no entry for it would be wrong twice over -- the article is
    counted as missing and the entry as unmatched.  An entry by the same author
    elsewhere in the same volume is weaker: `ONS_215` prints an article of
    Paghava's on Ottoman coins in Kakheti whose page carries no entry, and the
    index has an unmatched Paghava entry nine pages later on the same subject.
    Whether that is this article mis-cited or a second, shorter note cannot be
    settled from the tables, so the row says so rather than guessing.
    """
    names, want = BA.norm(byline), BA.norm(title)
    elsewhere = ""
    for ef, phrase, author in entries.get(stem, ()):
        surname = BA.norm(author.split(",")[0])
        if not (surname and len(surname) > 2 and surname in names):
            continue
        cited = f"f{ef}: {phrase} | {author}"
        # The index's own phrase outranks the folio *and* the shape test: an
        # entry that spells out this heading is this article, wherever it is
        # cited. `ONS_215` prints `TĀRAM` as a heading of one word, which the
        # shape test reads as a fragment of a split title -- and the index has
        # an entry named `Tāram`, one page along. It is not a fragment; it is a
        # title, and the match is what failed.
        got = BA.norm(phrase)
        if got and want and (got.startswith(want) or want.startswith(got)):
            return "title", cited
        if ef == str(folio):
            return "page", cited
        elsewhere = elsewhere or cited
    return ("volume", elsewhere) if elsewhere else ("", "")


def shape_of(text):
    words = text.split()
    if not LATIN.search(text):
        return "legend"
    if words and words[0][:1].islower():
        return "prose"
    if len(words) < 2 or words[-1].strip(".,:;\u2019'\"").lower() in UNFINISHED:
        return "fragment"
    return "article"


def page_anchor(h):
    """The id #494 wrote for the page this heading falls on.

    A file carrying a bound-in supplement paginates twice, so the second
    sequence is namespaced -- which is also how the Society's index cites it
    (`165 sup.`).
    """
    return f"sup-page-{h['folio']}" if h["ns"] == "sup" else f"page-{h['folio']}"


def matched_lines(path):
    """{stem: {line, ...}} -- the headings an index entry already matched."""
    out = collections.defaultdict(set)
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["file"] and r["anchor_line"]:
                out[r["file"]].add(int(r["anchor_line"]))
    return out


def candidates(headings, matched, entries):
    """-> (rows, tally). One row per heading no index entry accounts for."""
    heads_ci = {h.lower() for h in SH.ARTICLE_HEADS}
    rows, tally = [], collections.Counter()
    for stem, (lines, hs) in sorted(headings.items()):
        # A run is accounted for as a whole: an entry matches one fragment of a
        # split title, and the others are the same title, not new articles.
        accounted = set(matched.get(stem, ()))
        for run in BA.heading_runs(lines, hs):
            if any(h["line"] in accounted for h in run):
                accounted.update(h["line"] for h in run)
        section = ""
        for h in hs:
            text = BA.bare(h["text"])
            low = text.lower().strip(":.")
            if low in BA.SECTION_LABELS:
                section = low
            if not text:
                tally["an empty heading"] += 1
                continue
            if BA.is_section_label(text):
                tally["a department label"] += 1
                continue
            if text in SH.ARTICLE_HEADS or low in heads_ci:
                tally["a section head inside an article"] += 1
                continue
            if BA.is_byline(h["text"]):
                tally["a byline, not a title"] += 1
                continue
            if h["folio"] is None:
                tally["no folio measured for its page"] += 1
                continue
            if h["line"] in accounted:
                tally["an index entry accounts for it"] += 1
                continue
            byline = (BA.byline_after(lines, h["line"], text)
                      or BA.byline_near(lines, h["line"]))
            if not byline:
                tally["no byline: nothing shows it is an article"] += 1
                continue
            if section in REVIEW_SECTIONS:
                tally["in a reviews or publications section"] += 1
                continue
            how, entry = entry_for(entries, stem, h["folio"], text, byline)
            shape = shape_of(text)
            finding = {"title": "unmatched-entry", "page": "unmatched-entry",
                       "volume": "entry-elsewhere", "": "no-entry"}[how]
            if shape != "article" and how != "title":
                finding = shape
            tally["CANDIDATE " + finding] += 1
            rows.append([stem, h["folio"], page_anchor(h), h["line"],
                         h["level"], finding, text, byline, section, entry])
    return rows, tally


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", action="store_true", help="print the table")
    ap.add_argument("--write", action="store_true", help="write docs/no-entry.tsv")
    args = ap.parse_args()

    if not os.path.exists(ARTICLES):
        sys.exit(f"missing {ARTICLES}: run tools/build_articles.py --write first")
    headings = BA.load_headings(BA.JONS)
    rows, tally = candidates(headings, matched_lines(ARTICLES),
                             unmatched_entries(DIFF))
    stamp = datetime.date.today().isoformat()

    if args.rows or args.write:
        out = sys.stdout if args.rows else open(OUT, "w", encoding="utf-8")
        try:
            print("\t".join(HEADER), file=out)
            for r in sorted(rows, key=lambda r: (r[0], int(r[3]))):
                print("\t".join(str(c) for c in r) + "\t" + stamp, file=out)
        finally:
            if out is not sys.stdout:
                out.close()
        if args.rows:
            return 0

    print(f"{'wrote' if args.write else 'would write'} {len(rows)} row(s) "
          f"in {len({r[0] for r in rows})} file(s)")
    for key in sorted(tally):
        print(f"  {key:44} {tally[key]}")
    if not (args.write or args.rows):
        print("  counts only: pass --rows to see them, --write for docs/no-entry.tsv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
