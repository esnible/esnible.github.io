#!/usr/bin/env python3
"""Checks the two oracles that close the folio gap left by #502.

The extent writes nothing for a file it only narrows, and 51 files of the
corpus end there.  Two readings get past that, and both can be wrong in a way
no table would show -- a folio written from a bad offset looks exactly like one
read off the page:

* **the composite running head.**  `folio_candidates` used to accept only a
  block that is nothing but an integer.  The journal's later issues set the
  folio inside the running foot (`Journal of the Oriental Numismatic Society
  248 Summer 2022  1`), so the whole issue reads as unnumbered.  The fallback
  must not become a competitor: a page that prints a bare folio *and* repeats
  the issue number in its head has to keep answering with the bare one, or it
  offers two candidates, is discarded as ambiguous, and nine already-measured
  files silently lose their run.

* **the file's own headings.**  The index says an entry sits on folio `f`;
  the corpus's heading for it sits under a `page-start` marker naming a PDF
  page; each match votes for `f - page`.  A heading can match the wrong entry
  and `pdfmd` can set a marker a paragraph late, so a vote is believed only
  inside the extent's interval, alone there, and seconded.  Those three gates
  are the whole safety of `src=heading` and each is checked here.

Hermetic: no PDF is opened and no archive is needed.  The page objects are
stubs that answer `get_text("blocks")`, which is all `folio_candidates` asks.

    python3 tools/test_folio_headings.py
"""
import collections
import importlib.util
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load("measure_folio_offset")
A = load("add_page_anchors")

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


class Rect:
    height = 1000.0


class Page:
    """Just enough of a PyMuPDF page for `folio_candidates`.

    `blocks` are `(text, y)`; a y of 10 is the header band, 990 the footer,
    500 the body.
    """

    rect = Rect()

    def __init__(self, blocks):
        self.blocks = blocks

    def get_text(self, _what):
        return [(0.0, y, 0.0, y + 4.0, text) for text, y in self.blocks]


def main():
    print("the folio inside a composite running head")
    foot = "Journal of the Oriental Numismatic Society    248 Summer 2022  1"
    ck("a bare integer in the footer is the folio",
       M.folio_candidates(Page([("7", 990)])), [7])
    ck("the trailing integer of a running foot is read",
       M.folio_candidates(Page([(foot, 990)])), [1])
    ck("a leading integer is read where the other end is not a number",
       M.folio_candidates(Page([("12  ONS Newsletter, Spring", 10)])), [12])
    ck("both ends numeric is ambiguous, not a guess",
       len(M.folio_candidates(Page([("12  ONS Newsletter 116", 10)]))), 2)
    ck("nothing in the body band is read",
       M.folio_candidates(Page([(foot, 500), ("7", 500)])), [])
    ck("a running head with no number offers nothing",
       M.folio_candidates(Page([("Journal of the ONS", 10)])), [])
    # The precedence that protects the nine files: bare wins outright, and the
    # composite reading is never pooled with it.
    ck("a bare folio beats a numbered running head",
       M.folio_candidates(Page([("ONS Newsletter 116", 10), ("12", 990)])), [12])
    ck("two bare candidates stay ambiguous",
       sorted(M.folio_candidates(Page([("12", 10), ("13", 990)]))), [12, 13])
    ck("two composite candidates stay ambiguous",
       len(M.folio_candidates(Page([("ONS 116", 10), (foot, 990)]))), 2)

    print("\nreading the page out of a Markdown file")
    with tempfile.TemporaryDirectory() as tmp:
        md = pathlib.Path(tmp) / "ONS_000.md"
        md.write_text(
            "# Before any boundary\n"
            "prose <!-- page-start page=4 -->\n"
            "## A Hoard of Abhira and Gupta Lead Coins\n"
            "more prose <!-- page-start page=5 word=12 -->\n"
            "### Coins of the Sultanate of Sambak\n",
            encoding="utf-8",
        )
        heads = M.md_headings(md)
    ck("a heading above the first marker has no page", heads[0][0], None)
    ck("a marker with no folio= is still read", heads[1][0], 4)
    ck("the nearest marker above wins", heads[2][0], 5)
    ck("the heading text comes through",
       heads[2][1], "Coins of the Sultanate of Sambak")

    print("\nthe vote")
    heads = [(None, "Before any boundary"),
             (4, "A Hoard of Abhira and Gupta Lead Coins"),
             (9, "Coins of the Sultanate of Sambak")]
    entries = [(5, "A hoard of Abhira and Gupta lead coins"),
               (10, "Coins of the Sultanate of Sambak"),
               (3, "Nothing in this file is about this")]
    votes = M.heading_votes(entries, heads)
    ck("each matched entry votes folio - page", dict(votes), {1: 2})
    ck("an entry matching nothing does not vote", sum(votes.values()), 2)
    ck("a heading above the first boundary cannot vote",
       M.heading_votes([(1, "Before any boundary")], heads), collections.Counter())

    print("\nthe three gates on a vote")
    ck("two votes inside the interval settle it",
       M.heading_offset(0, 2, collections.Counter({1: 2}))[0], 1)
    ck("a single vote is not enough",
       M.heading_offset(0, 2, collections.Counter({1: 1}))[0], None)
    ck("two offsets inside the interval refuse it",
       M.heading_offset(0, 2, collections.Counter({1: 5, 2: 4}))[0], None)
    ck("a vote outside the interval is not evidence against the one inside",
       M.heading_offset(0, 2, collections.Counter({1: 2, 11: 9}))[0], 1)
    ck("no vote inside the interval writes nothing",
       M.heading_offset(0, 2, collections.Counter({11: 9}))[0], None)
    ck("the floor is the module's, not this test's",
       M.heading_offset(0, 2, collections.Counter({1: M.MIN_VOTES}))[0], 1)

    print("\nwhat the marker is allowed to claim")
    # ONS_187, ONS_204 and ONS_207 are the three corpus files whose raw
    # plurality disagrees with the offset the page itself gives; all three are
    # refused above.  What is written must never say a page was read.
    runs = {"ONS_000": [(0, 7, 1, "heading")]}
    fmap = A.folio_map("ONS_000", runs, {"ONS_000": 8})
    ck("every page of a heading run is heading",
       sorted({src for _f, _s, src in fmap.values()}), ["heading"])
    ck("not one of them claims a page was read",
       any(src == "printed" for _f, _s, src in fmap.values()), False)
    # ONS_248 and ONS_249: a -1 run that starts at PDF page 2, so the page
    # before it extrapolates to folio 0. There is no page 0 -- the marker
    # would hand the index an anchor pointing at nothing.
    short = A.folio_map("ONS_000", {"ONS_000": [(2, 5, -1, "text-layer")]},
                        {"ONS_000": 7})
    ck("no marker is written below folio 1",
       min(f for f, _s, _src in short.values()), 1)
    ck("the page that would have been folio 0 gets nothing", 1 in short, False)
    ck("and the rest of the file is still keyed", sorted(short), [2, 3, 4, 5, 6])

    tally = collections.Counter()
    out = A.process("text <!-- page-start page=0 -->\n", fmap, tally)
    ck("the marker carries folio-src=heading", "folio-src=heading" in out, True)
    ck("it is tallied as heading, not printed",
       (tally["heading"], tally["printed"]), (1, 0))

    print("\npage 0, whose boundary the marker scheme records nowhere")
    opener = "[Original PDF](https://example.org/archive/ONS_000.pdf)"
    tally = collections.Counter()
    out = A.process(opener + "\n\nprose <!-- page-start page=1 -->\n",
                    fmap, tally)
    first = out.split("\n")[0]
    ck("the marker goes on the opening link line",
       "<!-- page-start page=0 " in first, True)
    ck("page 0 begins *after* the link, so the link text is untouched",
       first.startswith(opener + " "), True)
    ck("and it is anchored", '<span id="page-1"></span>' in first, True)
    ck("it is counted as written, not found", tally["page-zero"], 1)
    ck("no line is added", len(out.split("\n")), 4)
    again = A.process(out, fmap, collections.Counter())
    ck("a second run writes nothing more", again, out)
    # ONS_231 and ONS_232 carry their page 1 marker on that same line.
    taken = opener + " <!-- page-start page=1 -->"
    tally = collections.Counter()
    out = A.process(taken + "\n", fmap, tally)
    ck("an occupied opening line is left to its occupant",
       "page-start page=0" in out, False)
    ck("and it is reported rather than passed over",
       tally["opener-occupied"], 1)

    print("\nre-keying, for when a re-measurement moves an offset")
    # ONS_147's last two markers were extrapolated from its main run as folios
    # 24 and 25; the supplement run it gained prints them as 6 and 7.
    stale = ('done <span id="page-24"></span> '
             "<!-- page-start page=3 folio=24 folio-src=run -->\n")
    ck("without --rekey a keyed marker is left alone",
       A.process(stale, fmap, collections.Counter()), stale)
    fresh = A.process(stale, fmap, collections.Counter(), rekey=True)
    ck("with it the folio is rebuilt from the table",
       "folio=4 folio-src=heading" in fresh, True)
    ck("the stale span goes with it", "page-24" in fresh, False)
    ck("exactly one span is left", fresh.count("<span"), 1)
    ck("re-keying twice changes nothing",
       A.process(fresh, fmap, collections.Counter(), rekey=True), fresh)
    orphan = ("done <span id=\"page-99\"></span> "
              "<!-- page-start page=40 folio=99 folio-src=run -->\n")
    out = A.process(orphan, fmap, collections.Counter(), rekey=True)
    ck("a page no offset supports loses its folio", "folio=" in out, False)
    ck("and loses its span too", "<span" in out, False)
    ck("but keeps its boundary", "<!-- page-start page=40 -->" in out, True)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
