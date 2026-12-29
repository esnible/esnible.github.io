#!/usr/bin/env python3
"""Checks for the screen that finds markers kramdown would print (#503).

Both verdicts rest on something a corpus count cannot show, and the second
rests on a model of kramdown that was wrong twice before it was right:

* a `|` leaks only when its paragraph is **one line**, so the screen reports
  every pipe in a marker body rather than only today's leaks -- a paragraph
  gains and loses lines on every pass, and a marker that compiles this week is
  not safe next week;
* four spaces is a code block only where nothing else claims the indentation.
  Keyed on the marker's own line, the screen reported 17 indented markers and
  the built site escaped **one**. After a list item, four spaces is that item's
  content: this corpus hangs indented tables, indented sub-lists and wrapped
  continuation paragraphs off numbered items, and a wrapped item ends on a line
  that is not itself a label, which is why the test is "a list item anywhere in
  the preceding block" and not "the line before it".

Each case is written out by hand here, so no corpus and no Jekyll are needed:

    python3 -B tools/test_marker_render.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_marker_render as C            # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


def verdicts(text):
    return sorted({v for v, _n, _b in C.findings(text)})


def main():
    print("a pipe in a marker body")
    ck("trailing a paragraph",
       verdicts("*Fig. 1* <!-- boundary-ok 1|Fig. reason=x -->\n"), ["PIPE"])
    ck("reported even where the paragraph is several lines, which compiles",
       verdicts("prose\n*Fig. 1* <!-- split-ok a|b reason=x -->\nmore prose\n"),
       ["PIPE"])
    ck("the new separator is clean",
       verdicts("*Fig. 1* <!-- boundary-ok 1+Fig. reason=x -->\n"), [])
    ck("a pipe in the body's prose is still a pipe",
       verdicts("x <!-- coin obverse | reverse -->\n"), ["PIPE"])
    ck("a pipe in the text beside a marker is not the marker's",
       verdicts("| a | b |\n<!-- table-ok page=3 reason=x -->\n"), [])
    ck("a real table is not a finding",
       verdicts("| a | b |\n|---|---|\n| c | d |\n"), [])

    print("\nfour spaces: code, or something else's content")
    ck("a code block",
       verdicts("prose.\n\n    indented prose <!-- page-start page=3 -->\n"),
       ["INDENT"])
    ck("the whole block, not only the marker's line",
       verdicts("prose.\n\n    first line\n    second <!-- page-start page=3 -->\n"),
       ["INDENT"])
    ck("after a numbered item it is that item's content",
       verdicts("2.  in respect of Chinese cash:\n\n"
                "    These coins differ <!-- page-start page=6 -->\n"),
       [])
    ck("after a bulleted item likewise",
       verdicts("- a list item\n\n    more of it <!-- page-start page=6 -->\n"),
       [])
    ck("after an item that wrapped onto a line which is not a label",
       verdicts('{: start="2"}\n2. ARMINIYYA 82H, of note is the omission\n'
                "written as Annoy).\n\n"
                "    *[figure]* <!-- figure page=5 rect=1,2,3,4 -- x -->\n"),
       [])
    ck("an indented list is not code",
       verdicts("prose.\n\n    - i. Ali - History\n"
                "    - ii. Pieris <!-- glyph-ok AD320 page=3 reason=x -->\n"),
       [])
    ck("a run of indented blocks is traced back to its start",
       verdicts("prose.\n\n    para one\n\n    para two <!-- page-start page=3 -->\n"),
       ["INDENT"])
    ck("a run of indented blocks under an item is all continuation",
       verdicts("1. an item\n\n    para one\n\n"
                "    para two <!-- page-start page=3 -->\n"),
       [])
    ck("three spaces is not code",
       verdicts("prose.\n\n   indented prose <!-- page-start page=3 -->\n"), [])
    ck("an unindented marker is fine",
       verdicts("prose.\n\n<!-- page-start page=3 -->\n"), [])

    print("\nboth at once")
    ck("a pipe inside a code block",
       verdicts("prose.\n\n    x <!-- split-ok a|b reason=y -->\n"),
       ["INDENT", "PIPE"])

    print("\nwhat the screen counts")
    got = C.findings("prose.\n\n    x <!-- split-ok a|b reason=y -->\n")
    ck("one marker, two verdicts", len(got), 2)
    ck("the line is the marker's own", {n for _v, n, _b in got}, {3})

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
