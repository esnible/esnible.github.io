#!/usr/bin/env python3
"""Checks for the two rect checkers' pure parts (#450).

`tools/render_rect_overlay.py` and `tools/check_rect_band.py` both need a PDF,
a scan and -- for the second -- tesseract, none of which a `tools/test_*.py`
has. What can be checked without them is the arithmetic and the grading, and
that is where both could go quietly wrong:

* the overlay must offer **only** the markers that carry both a page and a
  rect, or it would draw a box from a marker that has none;
* the band's crop is the one place PDF points become pixels, and it must clamp
  to the page rather than ask Pillow for a crop off the edge;
* `grade` is what decides whether a disagreement is a finding. Its middle
  grade exists because tesseract misreads a letter of this corpus's type
  several times a file, and scoring those as `differs` would bury the box that
  is round the wrong words -- the fault this check exists to catch.

    python3 tools/test_rect_checks.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_rect_band as cb                                    # noqa: E402
import render_rect_overlay as ro                                # noqa: E402
import verdict_rects as vr                                      # noqa: E402

FAILED = []


class FakeImage:
    """Just enough of a Pillow image for `band` to clamp against."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.asked = None

    def crop(self, box):
        self.asked = box
        return box


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def main():
    print("rect checks")

    # --- which markers the overlay draws ----------------------------------
    text = ("a <!-- glyph-ok x page=2 rect=10,20,30,40 reason=... -->\n"
            "b <!-- glyph-ok y reason=no rect at all -->\n"
            "c <!-- glyph-ok z rect=1,2,3,4 reason=no page -->\n"
            "d <!-- script-ok leg page=2 rect=5,6,7,8 reason=... -->\n")
    got = ro.boxed(text)
    ck("only markers with both a page and a rect are drawn",
       sorted((p, m.subject) for p, ms in got.items() for m in ms),
       [(2, "leg"), (2, "x")])
    ck("they are grouped by page", list(got), [2])
    ck("a kind filter is honoured",
       [m.subject for m in ro.boxed(text, {"script-ok"})[2]], ["leg"])
    ck("every kind the corpus writes has a colour",
       [k for k in vr.RECT_KINDS if k not in ro.COLOURS], [])

    # --- the band's arithmetic --------------------------------------------
    # 2 pixels per point, image corner at the page's (0, 0).
    img = FakeImage(1000, 1000)
    cb.band(img, (100.0, 200.0, 200.0, 220.0), 2.0, 2.0, 0.0, 0.0)
    ck("points become pixels through sx, sy", img.asked, (188, 400, 412, 440))

    # A scanned page's image does not start at the page's origin: `native()`
    # hands back where its corner sits, and ignoring that puts every box out
    # by the margin.
    img = FakeImage(1000, 1000)
    cb.band(img, (100.0, 200.0, 200.0, 220.0), 2.0, 2.0, 50.0, 100.0)
    ck("the image's own corner is subtracted", img.asked, (88, 200, 312, 240))

    # Clamped, not negative: Pillow would happily crop off the page and hand
    # back black pixels, which tesseract reads as nothing and this would then
    # count as a blank band rather than a box off the page.
    img = FakeImage(1000, 1000)
    cb.band(img, (0.0, 0.0, 20.0, 10.0), 2.0, 2.0, 0.0, 0.0)
    ck("the crop is clamped to the page", img.asked[:2], (0, 0))
    img = FakeImage(100, 100)
    cb.band(img, (40.0, 40.0, 60.0, 50.0), 2.0, 2.0, 0.0, 0.0)
    ck("and to its far edge", img.asked[2:], (100, 100))

    # The band is the box's own height. A text-layer word box already stands
    # clear of the ink, and padding it vertically pulls in the neighbouring
    # lines -- measured, 0 of ONS_163's first six boxes read at 0.25.
    ck("no vertical padding", cb.PAD_Y, 0.0)
    img = FakeImage(1000, 1000)
    cb.band(img, (100.0, 200.0, 200.0, 220.0), 2.0, 2.0, 0.0, 0.0)
    ck("so the band's height is the box's", img.asked[3] - img.asked[1], 40)

    ck("a band too thin to read is refused",
       cb.band(FakeImage(1000, 1000), (10.0, 10.0, 11.0, 11.0), 1.0, 1.0,
               0.0, 0.0), None)

    # --- the grading ------------------------------------------------------
    ck("the subject inside the reading reads",
       cb.grade("harrisons", "harrisonsand"), "reads")
    ck("a letter wrong is tesseract's slip, not a finding",
       cb.grade("ildegiz", "nsaddinidegiz531571a"), "near")
    ck("and so is caravanbashi read as caravanbashd",
       cb.grade("caravanbashi", "thecaravanbashd"), "near")
    ck("other words are a finding",
       cb.grade("shadhurah", "seenontherupeesof"), "differs")
    ck("and so is a wholly different line",
       cb.grade("seorha", "sindhiamint"), "differs")
    ck("an empty reading cannot read a subject",
       cb.grade("seorha", ""), "differs")

    # The confidence floor is what keeps `differs` worth reading: a band this
    # corpus's type defeats disagrees with everything.
    ck("the kindest grade over a marker's sites wins",
       cb.best(["jagada", "tivara", "suga"], "jagada"), "reads")
    ck("and a marker whose every site differs still differs",
       cb.best(["jagada", "tivara"], "seenontherupeesof"), "differs")

    # A short subject is not scored: `fold` lowercases, which throws away the
    # very distinction a marker like `glyph-ok EI` is about.
    class FakeGt:
        @staticmethod
        def fold(s):
            return "".join(c for c in s.lower() if c.isalnum())

    class FakeMarker:
        kind, subject = "glyph-ok", "EI"

    ck("a short site is kept, to be graded by containment alone",
       cb.scorable(FakeMarker(), FakeGt(), set()), ["ei"])
    ck("a short site can corroborate", cb.best(["sj3"], "sj3"), "reads")
    ck("but it cannot fail a box", cb.best(["ei"], "el"), "unscorable")
    ck("a marker whose short site reads is not unscorable",
       cb.best(["shwshn", "shw", "shn"], "shn"), "reads")
    ck("a part-read band corroborates in part",
       cb.grade("sofar", "so"), "near")
    ck("and a part-read band that disagrees still differs",
       cb.grade("bothe", "xy"), "differs")
    FakeMarker.subject = "Harrisons"
    ck("a long one is", cb.scorable(FakeMarker(), FakeGt(), set()),
       ["harrisons"])
    FakeMarker.subject = "JaGaDa,TiVaRa"
    ck("every site of a multi-site marker is offered",
       cb.scorable(FakeMarker(), FakeGt(), set()),
       ["jagadativara", "jagada", "tivara"])

    ck("there is a confidence floor", cb.CONF_FLOOR > 0, True)
    ck("unread is a verdict of its own", "unread" in cb.VERDICTS, True)

    # --- the TSV reader ---------------------------------------------------
    tsv = ("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop"
           "\twidth\theight\tconf\ttext\n"
           "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90.0\tHarrisons\n"
           "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t80.0\tand\n"
           "5\t1\t1\t1\t1\t3\t0\t0\t10\t10\t-1\t \n")
    ck("the TSV's words are grouped by line",
       cb._tsv_lines(tsv), {("1", "1", "1"): [("Harrisons", 90.0),
                                              ("and", 80.0)]})
    ck("a blank word is not a word", cb._tsv_lines(tsv + "5\t1\t1\t1\t2\t1\t0"
       "\t0\t10\t10\t95.0\t   \n"), cb._tsv_lines(tsv))

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
