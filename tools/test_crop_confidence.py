#!/usr/bin/env python3
"""Checks for the two halves of #438: the shared page lookup, and the share.

#429 dispatched 45 crop rows to reader subagents and 17 came back `?`. Eleven
of the pages behind those had been worked out by hand from the Markdown's
`<!-- page-start page=N -->` markers, and every one of the eleven was wrong --
so the issue asked for two things, and measuring them first moved which one
was the defect.

**The lookup is the defect.** The markers' units were never the problem: 153 of
154 of them name the 0-based PDF page index already, which is what
`detect_headings.py` documents and what `align()` computes. What is wrong is
that the markers do not cover every page -- `ONS_161`'s last 19 pages carry no
marker at all -- and `page_of()` answered for those lines anyway, by carrying
the last page it had seen forward over every line below it. `window()` was
right all along: it returns a *range*, open-ended past the last marker.

So the checks below are about refusing to answer:

* the markers answer when they pin a line to one page, and the line's own words
  confirm or overturn it when they do not;
* past the last marker the answer is "cannot say" **and not the last page
  seen**, which is the bug that was shipped;
* a line whose words are on no page at all -- a garbled line, or an undecoded
  font cmap (#222) -- gets a refusal from the text witness rather than a guess,
  and `how` never claims the text agreed when it was silent.

**The share is not the defect, so it is only data.** `locate()` computes how
much of an anchor it matched and throws it away; #438 asked for it back as a
confidence signal. Over 689 rows of three files the wrong-page rate by matched
share runs 5.6%, 7.7%, 0.0%, 3.1%, 6.1%, 7.9% from the lowest band to a perfect
match -- flat, and worst where the match is perfect, because those are the rows
where the anchor was found verbatim and it was the markers' window that was
wrong. The runner-up margin was >= 2 on all but 2 of 686 placed rows, so the
rival-page score discriminates nothing here either. What the checks pin down,
then, is that the number is *reported and not applied*: a weak placement is
still returned as a placement, and nothing in the module filters on it.

Pure functions over a made-up marker list, a stubbed page-text lookup and a
`Scan` built by hand, so no corpus, no archive and no PDF are needed:

    python3 tools/test_crop_confidence.py
"""
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

# Both modules import PyMuPDF at module scope, for the page reading that none
# of the fixtures here touch. A stub keeps the suite runnable on a plain
# interpreter, the way the Makefile's hermetic note intends, and keeps the test
# honest besides: anything below that reached for a real page would fail loudly
# rather than quietly open the archive.
sys.modules.setdefault("pymupdf", types.ModuleType("pymupdf"))

import crop_sheets as CS                        # noqa: E402
import page_markers as PM                       # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


# A file whose markers name pages 1, 2 and 4. Page 3's marker is missing in the
# middle of the run -- `place` skips a boundary it cannot put on a safe line,
# and `align` reports rather than guesses where the words do not line up -- and
# there is nothing at all below page 4, which is `ONS_161`'s shape.
STARTS = [(10, 40, 1), (20, 40, 2), (40, 40, 4)]


def pages(**where):
    """A stubbed text layer: `pages(p3="...")` puts that text on page 3."""
    out = [""] * 7
    for key, text in where.items():
        out[int(key[1:])] = text
    return out


# Long enough to clear PHRASE_MIN, and distinct between the two.
LINE_A = "the ruler struck his own name on the reverse of this issue"
LINE_B = "a second sentence entirely, printed over on another page here"


def main():
    print("the markers, where they pin a line")
    a = PM.page_at(STARTS, 15)
    ck("a line between two markers is its own page", (a.page, a.how), (1, "markers"))
    ck("... and says so as a candidate too", a.pages, (1,))
    ck("a line above the first marker is the page before it",
       PM.page_at(STARTS, 5).page, 0)
    ck("a pinned line reports no text witness it did not consult",
       "text" in (PM.page_at(STARTS, 15).how or ""), False)

    print("\npast the last marker: cannot say, never the last page seen")
    b = PM.page_at(STARTS, 99)
    ck("the page is not answered", b.page, None)
    ck("and in particular is not 4", b.page == 4, False)
    ck("no witness is claimed", b.how, None)
    ck("the candidates are unbounded without a page count", b.pages, ())
    ck("the refusal names the carry-forward it is refusing",
       "carry" in b.why and "4" in b.why, True)
    c = PM.page_at(STARTS, 99, npages=7)
    ck("a page count closes the open end", c.pages, (4, 5, 6))
    ck("... and still does not pick one of them", c.page, None)

    print("\na marker missing mid-run")
    d = PM.page_at(STARTS, 25)
    ck("the answer is the range, not the lower end", (d.page, d.pages), (None, (2, 3)))
    e = PM.page_at(STARTS, 25, phrase=LINE_A, page_text=pages(p3=LINE_A))
    ck("the line's own words close the gap", (e.page, e.how), (3, "markers+text"))
    ck("a hit outside the range is taken, and named as the markers' fault",
       PM.page_at(STARTS, 25, phrase=LINE_A,
                  page_text=pages(p6=LINE_A)).how, "text")
    ck("... with the page it found", PM.page_at(STARTS, 25, phrase=LINE_A,
                                                page_text=pages(p6=LINE_A)).page, 6)
    f = PM.page_at(STARTS, 25, phrase=LINE_A,
                   page_text=pages(p2=LINE_A, p3=LINE_A))
    ck("two hits inside the range settle nothing", (f.page, f.pages), (None, (2, 3)))
    g = PM.page_at(STARTS, 25, phrase=LINE_A,
                   page_text=pages(p3=LINE_A, p6=LINE_A))
    ck("a running head is narrowed by the range", (g.page, g.how), (3, "markers+text"))

    print("\na line whose words are on no page (a garbled line, or #222)")
    h = PM.page_at(STARTS, 25, phrase=LINE_A, page_text=pages(p3=LINE_B))
    ck("the text witness declines rather than guessing", (h.page, h.how), (None, None))
    ck("... and hands over the markers' candidates", h.pages, (2, 3))
    ck("it says the words were looked for and not found",
       "no page's text layer" in h.why, True)
    i = PM.page_at(STARTS, 15, phrase=LINE_A, page_text=pages(p3=LINE_B))
    ck("a pinned line still answers, on the markers alone", (i.page, i.how),
       (1, "markers"))
    ck("a line too short to be a witness is not searched",
       "too short" in PM.page_at(STARTS, 25, phrase="of the",
                                 page_text=pages(p3=LINE_A)).why, True)

    print("\nwithout markers at all")
    j = PM.page_at([], 25)
    ck("no markers, no phrase: nothing to go on", (j.page, j.pages), (None, ()))
    k = PM.page_at([], 25, phrase=LINE_A, page_text=pages(p5=LINE_A))
    ck("no markers but one text hit is an answer", (k.page, k.how), (5, "text"))

    print("\nthe phrase normaliser")
    ck("diacritics, spaces and case go", PM.squash("Bu\u0304khara\u0304 Mint"),
       "bukharamint")
    ck("a composed diacritic goes too", PM.squash("B\u016bkh\u0101r\u0101"),
       "bukhara")
    ck("a hyphen the printed line broke at goes",
       PM.squash("Samar-\nqand"), "samarqand")
    ck("digits go, as in the recipe that was measured",
       PM.squash("page 13 of 1341"), "pageof")
    ck("a marker in the line is not part of the line",
       PM.page_at(STARTS, 25, phrase=LINE_A + " <!-- page-start page=9 -->",
                  page_text=pages(p3=LINE_A)).page, 3)

    print("\nwhat was retired")
    # The carry-forward lived in `page_of()`, which was advertised in the module
    # docstring as what importers should use and had no caller in the repo.
    ck("page_of is gone, not merely unused", hasattr(PM, "page_of"), False)
    ck("window() still answers in ranges", PM.window(STARTS, 25), (2, 3))
    ck("... and still leaves the end open", PM.window(STARTS, 99), (4, None))

    print("\nthe matched share, as data")
    page = "the ruler struck his own name on the reverse".split()
    other = "a second sentence entirely printed over on another".split()
    scan = fake_scan([other, page])
    p = scan.locate(CS.anchor_words("struck his own name on the reverse"))
    ck("a verbatim anchor is placed", p.page, 1)
    ck("... with the whole of it matched", p.share, 1.0)
    ck("a placement is three fields now", len(p), 3)

    garbled = fake_scan([other, "the ruler struck hls 0wn name on the reverse".split()])
    q = garbled.locate(CS.anchor_words("struck his own name on the reverse"))
    ck("a garbled anchor still places", q.page, 1)
    ck("... and reports less than all of it", q.share < 1.0, True)
    # The point of the whole exercise: 0.0-0.9 is not a worse page than 1.00,
    # so nothing here may act on the number.
    ck("a weak share is not grounds for refusing the row", q.found != [], True)

    r = scan.locate(CS.anchor_words("none of these words are on any page here"))
    ck("an unplaced row has no share to report", (r.page, r.share), (None, None))
    ck("... and gives the reason in `found`",
       "no page matches" in str(r.found), True)

    twice = fake_scan([page, page])
    s = twice.locate(CS.anchor_words("struck his own name on the reverse"))
    ck("a tie places nothing", s.page, None)
    ck("... but still says how well the winning window read", s.share, 1.0)

    short = scan.locate(["two"])
    ck("too short to anchor: no share either", (short.page, short.share),
       (None, None))

    print("\nthe share is reported, not applied")
    src = (ROOT / ".claude/skills/shared/crop_sheets.py").read_text(encoding="utf-8")
    # A threshold would read as `share <`, `share >`, `< share` or `>= share`.
    # `_score`'s own acceptance cut-off is on `hit`, which predates this and is
    # not what #438 asked about.
    ck("no comparison against a share anywhere in the module",
       any(f"share {op}" in src or f"{op} share" in src
           for op in ("<", ">", "<=", ">=")), False)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


def fake_scan(pages):
    """A `Scan` over made-up pages, each a list of words. Opens no PDF.

    `Scan.__init__` is the only part of that class that needs a document; the
    placement reads `folded`, `index` and `words`, which are built here exactly
    as it builds them.
    """
    scan = CS.Scan.__new__(CS.Scan)
    scan.words = [[(0.0, 0.0, 1.0, 1.0, w) for w in pw] for pw in pages]
    scan.folded = [[CS.fold(w) for w in pw] for pw in pages]
    scan.index = []
    for toks in scan.folded:
        where = {}
        for k, tok in enumerate(toks):
            if tok:
                where.setdefault(tok, []).append(k)
        scan.index.append(where)
    scan._seen, scan._crops = {}, {}
    return scan


if __name__ == "__main__":
    sys.exit(main())
