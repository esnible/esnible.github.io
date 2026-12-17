#!/usr/bin/env python3
"""Checks the per-page vertical calibration that keeps tile tops on the ink (#389).

On the `ONS_172`-`ONS_185` band the PDF text layer was reused rather than made
against the scan (`docs/pdf-sources.md`), and on three files its line boxes
drift from the pixels -- up to a line down a page. A tile cut on those boxes
shows the line above and a sliver of the word it meant, which readers on
ONS_175, ONS_176 and ONS_178 reported as the row above overwriting the tile.

`calibrate_vertical` fits the layer's line tops to the image's own ink profile,
which costs no eye and no OCR. The fit is deliberately conservative: identity
is the default and a candidate must beat it by CAL_GAIN, because a wrong
calibration would be worse than the drift it corrects on every page of a file
that was registered all along.

The fixtures here are synthetic: a `dark` row profile with bands of ink where
the lines are, and `lines` holding the text layer's tops. No PDF, no scan, no
tesseract. A plain interpreter runs this:

    python3 tools/test_garble_tiles_calibration.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import garble_tiles as gt                          # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


HEIGHT = 400
SPACING = 30
TOPS = list(range(20, 380, SPACING))     # text-layer line tops, 12 of them


def page(ink_of, noise=0, tops=TOPS, height=HEIGHT):
    """Row profile with a 5-row band of ink at `ink_of(top)`, plus flat noise."""
    dark = [noise] * height
    for top in tops:
        q = int(round(ink_of(top)))
        for y in range(q - 2, q + 3):       # the window the scorer reads
            if 0 <= y < height:
                dark[y] += 1
    return dark


def main():
    # --- a page whose layer is registered keeps identity -------------------
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: t), HEIGHT)
    ck("an aligned page is not moved", (a, b), (1.0, 0.0))
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: t, noise=1), HEIGHT)
    ck("nor is one with flat background noise, which adds no evidence",
       (a, b), (1.0, 0.0))

    # --- a drifted page is recovered --------------------------------------
    #
    # ONS_176 p8 measured a=1.010, b=6; the fixtures use a coarser drift so a
    # wrong answer cannot pass by rounding. The tolerance is two pixels in the
    # offset and a thousandth in the gain: the snap that follows the fit moves
    # the crop onto the band, so neither needs to be exact.
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: 1.02 * t + 5), HEIGHT)
    ck("a page drifted by a gain of 1.02 is calibrated",
       abs(a - 1.02) <= 0.005, True)
    ck("and by its offset of 5 px", abs(b - 5) <= 2, True)
    ck("every line top lands within its ink band",
       sum(abs(round(a * t + b) - round(1.02 * t + 5)) <= 2 for t in TOPS),
       len(TOPS))

    # The other two files' measurements, in the same direction and magnitude.
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: 0.99 * t + 11), HEIGHT)
    ck("a downward drift is fitted too",
       (abs(a - 0.99) <= 0.005, abs(b - 11) <= 2), (True, True))

    # --- what is not evidence is not acted on -----------------------------
    ck("fewer than three lines is not enough to fit",
       gt.calibrate_vertical(TOPS[:2], page(lambda t: 1.02 * t + 5), HEIGHT),
       (1.0, 0.0))
    ck("nor is a page with no ink anywhere",
       gt.calibrate_vertical(TOPS, [0] * HEIGHT, HEIGHT), (1.0, 0.0))
    ck("nor a degenerate height",
       gt.calibrate_vertical(TOPS, page(lambda t: t), 0), (1.0, 0.0))

    # --- a drift at real page scale is still in reach ---------------------
    #
    # ONS_175 p16 needed b=-20 at native resolution and a line pitch there is
    # tens of pixels. A search window too narrow would return identity on the
    # very pages the fit exists for, and identity looks like a clean page.
    big_h, big_tops = 1200, list(range(40, 1160, 40))
    for drift in (30, -30):
        a, b = gt.calibrate_vertical(
            big_tops, page(lambda t: t + drift, tops=big_tops, height=big_h),
            big_h)
        ck(f"a full-size page drifted by {drift:+d} px is calibrated",
           abs(b - drift) <= 2, True)

    ck("the largest gain searched exceeds one part in a hundred",
       gt.CAL_STEP > 0.01, True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
