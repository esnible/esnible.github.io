#!/usr/bin/env python3
"""Checks for `tools/measure_rect_overhang.py`'s pure parts.

The tool needs a scan, which a `tools/test_*.py` has not. What it can check is
how it reads a ring of pixels, and every one of these decided a verdict on
#534:

* the two faults pull in opposite directions and must not be confused. Ink
  that runs on from the figure's own strokes is an **undershoot** -- the rect
  is short of its own drawing -- and ink with no connection to it is an
  **intrusion**, a piece of a neighbour. `IS_001/p02-11` was written up as an
  intrusion, a "dot from the next cell"; it was the hanging weight of a
  steelyard, connected to the beam, and the repair was the opposite of the
  one the issue asked for;
* so the stray count must follow the connection and not the distance. A
  stroke may run a long way past the rect and still be the figure's own;
* a declined finding is still counted. An exceptions list that lowered the
  number would buy a clean exit by hiding the evidence.

    python3 tools/test_measure_rect_overhang.py
"""
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import measure_rect_overhang as mo                              # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def blank(h=40, w=40):
    return np.full((h, w), 255, dtype=np.uint8)


def main():
    print(__file__.split("/")[-1])
    pad = 4

    # --- a clean crop is neither fault ------------------------------------
    a = blank()
    a[12:28, 12:28] = 0                       # the drawing, well inside
    ck("blank margins are not dark", max(float((s < mo.INK).mean()) for _, s in mo.sides(a, pad)), 0.0)
    ck("and hold no stray ink", mo.stray_ink(a, pad), 0)

    # --- undershoot: the drawing runs out through one side ----------------
    a = blank()
    a[12:28, 12:28] = 0
    a[28:40, 16:24] = 0                       # a stroke carrying on downward
    bottom = dict(mo.sides(a, pad))["bottom"]
    ck("the side the drawing leaves is dark",
       round(float((bottom < mo.INK).mean()), 2), 0.2)
    ck("a stroke connected to the figure is not stray", mo.stray_ink(a, pad), 0)

    # --- intrusion: a neighbour's ink, touching nothing -------------------
    a = blank()
    a[12:28, 12:28] = 0
    a[0:3, 30:36] = 0                         # a detached blob in the ring
    ck("a detached blob in the ring is stray", mo.stray_ink(a, pad), 18)

    # --- the two together, counted apart ----------------------------------
    a = blank()
    a[12:28, 12:28] = 0
    a[28:40, 16:24] = 0
    a[0:3, 30:36] = 0
    ck("a crop can be both, and the stray count ignores the overhang",
       mo.stray_ink(a, pad), 18)

    # --- the four sides are the four sides --------------------------------
    ck("every side is read", sorted(n for n, _ in mo.sides(blank(), pad)),
       ["bottom", "left", "right", "top"])
    a = blank()
    a[0:pad, :] = 0
    got = {n: round(float((s < mo.INK).mean()), 2) for n, s in mo.sides(a, pad)}
    ck("ink along the top darkens the top strip and not the bottom",
       (got["top"], got["bottom"]), (1.0, 0.0))

    # --- the thresholds are the ones the rects were measured at -----------
    ck("the ink threshold is the rects' own", mo.INK, 160)
    ck("a side is an undershoot past a quarter ink", mo.DARK_SIDE, 0.25)

    # --- declined rows are read, and do not lower the count ---------------
    seen = mo.declined("IS_001")
    ck("IS_001's declined figure is read", "p05-02" in seen, True)
    ck("and it carries the kind it was declined as", seen["p05-02"][0], "intrusion")
    ck("a file with no table declines nothing", mo.declined("ONS_042"), {})

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
