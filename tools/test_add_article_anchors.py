#!/usr/bin/env python3
"""Checks for the writer that puts an article's id in the Markdown (#494).

What is worth checking here is what the file looks like afterwards, because
every one of these mistakes is silent -- the page still renders, and the
damage is a citation that reaches the wrong thing or a screen that stops
reporting:

* that a heading's id goes on the **line after** it, as a block IAL, and never
  inside the heading.  kramdown derives a heading's auto id from its text, so
  an element written inside poisons it, and an inline `{#id}` renders as
  heading text wherever a trailing comment follows -- which 30 of this
  corpus's headings carry.
* that a run-in's id goes **before** the bold run and not around it.  Wrapping
  welds the tag onto the title's first and last word, and `garble_tiles`
  tokenises on whitespace: five wrapped run-ins took ONS_174's `tiles` row
  from 50 to 59, nine tile requests for words that are not on the page.
* that two anchors in one file both land, which is the bottom-up rule.  Every
  line number in the plan was taken before any insertion, so writing the top
  one first moves every line below it and the second lands a line late.
* that running it twice changes nothing.

    python3 -B tools/test_add_article_anchors.py
"""
import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import add_article_anchors as A                # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


def run(lines, jobs):
    tally = collections.Counter()
    return A.apply_file(list(lines), jobs, tally), tally


def main():
    print("a heading takes a block IAL on the line after it")
    out, tally = run(
        ["## THE ACCESSION OF HARUN AL-RASHID", "", "body"],
        [(0, "art-the-accession", "heading", "THE ACCESSION OF HARUN AL-RASHID")],
    )
    ck("the heading is untouched", out[0], "## THE ACCESSION OF HARUN AL-RASHID")
    ck("the IAL follows it", out[1], "{: #art-the-accession}")
    ck("and nothing else moved", out[2:], ["", "body"])
    ck("counted", tally["IAL written (heading)"], 1)

    print("\neven where the heading ends in a comment, which is why it is a block IAL")
    out, _ = run(
        ["## A TITLE <!-- page-start page=7 folio=4 folio-src=printed -->"],
        [(0, "art-a-title", "heading", "A TITLE")],
    )
    ck("the comment stays where the page put it",
       out[0], "## A TITLE <!-- page-start page=7 folio=4 folio-src=printed -->")
    ck("the id is on its own line", out[1], "{: #art-a-title}")

    print("\na run-in takes an empty span before the bold run, never around it")
    line = '**The Coinage of "Ibn Malik"** by A S. DeShazo'
    out, tally = run([line], [(0, "art-ibn-malik", "runin",
                              'The Coinage of "Ibn Malik"')])
    ck("the span precedes the run",
       out[0], '<span id="art-ibn-malik"></span> ' + line)
    ck("no line was inserted", len(out), 1)
    ck("counted", tally["span written"], 1)

    print("\nand it goes after an anchor already at the head of the line")
    line = ('<span id="page-7"></span> <!-- page-start page=6 folio=7 '
            'folio-src=printed --> **Lists Received** by the Editor')
    out, _ = run([line], [(0, "art-lists-received", "runin", "Lists Received")])
    ck("the page anchor keeps its place",
       out[0].startswith('<span id="page-7"></span> <!-- page-start'), True)
    ck("the article anchor sits against the title",
       '<span id="art-lists-received"></span> **Lists Received**' in out[0], True)

    print("\ntwo in one file, written bottom-up so neither lands a line late")
    out, _ = run(
        ["## FIRST", "", "body", "", "## SECOND", "", "more"],
        [(0, "art-first", "heading", "FIRST"),
         (4, "art-second", "heading", "SECOND")],
    )
    ck("the first", out[1], "{: #art-first}")
    # The first insertion pushed `## SECOND` from 4 to 5, so its own IAL is 6;
    # writing top-down instead would have put it at 5, under `body`.
    ck("the second", out[6], "{: #art-second}")
    ck("under its own heading", out[5], "## SECOND")
    ck("two lines added", len(out), 9)

    print("\nrunning it twice changes nothing")
    jobs = [(0, "art-a-title", "heading", "A TITLE")]
    once, _ = run(["## A TITLE", "", "body"], jobs)
    twice, tally = run(once, jobs)
    ck("the file is unchanged", twice, once)
    ck("and it says why", tally["IAL already there"], 1)
    jobs = [(0, "art-ibn-malik", "runin", "Ibn Malik")]
    once, _ = run(["**Ibn Malik** by A S. DeShazo"], jobs)
    twice, tally = run(once, jobs)
    ck("the span too", twice, once)
    ck("and it says why", tally["span already there"], 1)

    print("\nnothing is written where the match no longer is")
    _, tally = run(["body text, no heading here"],
                   [(0, "art-a-title", "heading", "A TITLE")])
    ck("a heading that moved", tally["heading moved"], 1)
    _, tally = run(["**Some Other Title** by somebody"],
                   [(0, "art-ibn-malik", "runin", "Ibn Malik")])
    ck("a run-in that moved", tally["run-in text moved"], 1)
    _, tally = run(["only one line"], [(9, "art-a-title", "heading", "A TITLE")])
    ck("a line past the end", tally["line out of range"], 1)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
