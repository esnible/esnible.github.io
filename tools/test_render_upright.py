#!/usr/bin/env python3
"""Checks for `tools/render_upright.py`'s pure parts.

The tool needs a PDF and a scan, which a `tools/test_*.py` has not. What it can
check is everything that decides *what the reader is shown*, and each of these
has already been got wrong by hand on ONS_201 p30:

* a strip given back to front or three numbers long must be refused, not
  rendered as an empty clip that silently reads as blank page;
* the quarter turn has to be exact. If it ever becomes a resample the tool
  stops being a way of reading damage and becomes a way of inventing it, so
  the two turns are checked to be each other's 180;
* the enlargement is the whole reason the sheet is legible, and its floor of
  1 is what stops an already-tall strip being shrunk.

    python3 tools/test_render_upright.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import render_upright as ru                                     # noqa: E402

FAILED = []


class FakePix:
    """Just enough of a PyMuPDF greyscale pixmap for `turn` to read."""

    def __init__(self, width, height, samples=None):
        self.n, self.width, self.height = 1, width, height
        self.samples = samples or bytes(range(width * height))


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def raises(name, fn):
    try:
        fn()
    except ValueError:
        return
    FAILED.append(name)
    print(f"  FAIL {name}\n       no ValueError")


def main():
    print("render_upright checks")

    # --- a strip is four numbers, in order --------------------------------
    ck("a strip parses to points", ru.parse_strip("54,188,64,224"),
       (54.0, 188.0, 64.0, 224.0))
    ck("spaces in a strip are ignored", ru.parse_strip(" 1, 2 ,3,4 "),
       (1.0, 2.0, 3.0, 4.0))
    raises("three numbers is not a strip", lambda: ru.parse_strip("1,2,3"))
    raises("five numbers is not a strip", lambda: ru.parse_strip("1,2,3,4,5"))
    raises("a backwards strip is refused", lambda: ru.parse_strip("9,2,3,4"))
    raises("a flat strip is refused", lambda: ru.parse_strip("1,2,3,2"))
    raises("a strip of words is refused", lambda: ru.parse_strip("a,b,c,d"))

    # --- the quarter turn swaps the measurements --------------------------
    ck("upright swaps width and height", ru.upright(10, 40), (40, 10))

    # --- the enlargement --------------------------------------------------
    ck("a short line is enlarged", ru.enlargement(40, target=190), 4)
    ck("the enlargement is capped", ru.enlargement(2, target=190, cap=4), 4)
    ck("a line already tall enough is left alone", ru.enlargement(200, target=190), 1)
    ck("the factor never shrinks", ru.enlargement(1000, target=190), 1)
    ck("a zero-height strip does not divide by zero", ru.enlargement(0), 1)

    # --- the stack's geometry ---------------------------------------------
    w, h, tops = ru.sheet_size([(10, 4), (6, 8)], gap=2)
    ck("the sheet is as wide as its widest strip", w, 10)
    ck("the sheet is as tall as the strips plus one gap", h, 14)
    ck("each strip knows where it starts", tops, [0, 6])
    ck("an empty sheet has no size", ru.sheet_size([]), (0, 0, []))

    # --- the two turns are opposites, and both are exact ------------------
    ck("ccw and cw are a half turn apart",
       (ru.TURNS["ccw"] - ru.TURNS["cw"]) % 360, 180)
    pix = FakePix(6, 2)
    ccw, k = ru.turn(pix, ru.TURNS["ccw"], target=12)
    cw, _ = ru.turn(pix, ru.TURNS["cw"], target=12)
    ck("a turned strip is as tall as the clip was wide", ccw.size, (4, 12))
    ck("the enlargement is reported", k, 2)
    ck("turning the other way gives the same strip upside down",
       ccw.rotate(180).tobytes(), cw.tobytes())
    ck("the turn itself loses no pixel",
       sorted(ru.turn(pix, 90, target=1)[0].tobytes()), sorted(pix.samples))

    # --- the sheet is built, numbered and the right size ------------------
    sheet = ru.stack([ccw, cw], gap=2)
    ck("the sheet holds both strips", sheet.size, (4, 26))

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
