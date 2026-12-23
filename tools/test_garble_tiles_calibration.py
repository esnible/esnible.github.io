#!/usr/bin/env python3
"""Checks the per-page vertical calibration that keeps tile tops on the ink.

`calibrate_vertical` fits the layer's line centres to the image's own ink
profile, which costs no eye and no OCR. The fit is deliberately conservative:
identity is the default, a candidate must beat it by CAL_GAIN, and an offset
large compared with the line pitch must beat the best near-zero offset by
CAL_ALIAS as well. A wrong calibration is worse than the drift it corrects,
on every page of a file that was registered all along -- which is exactly what
#448 turned out to be.

**What this file used to say, and why it was wrong.** It opened by attributing
#389 to the `ONS_172`-`ONS_185` band's text layer having been reused rather
than made against the scan, drifting from the pixels by up to a line. #389 as
filed is a *row-packing* bug -- tiles overwritten by the row above because the
sheet's row pitch was set from something other than the tallest tile placed in
it -- and says so. Measured against an OCR oracle over 507 tiles on the three
files it names (#448), the fit was putting 30%, 22% and 38% of their tiles on
the wrong printed line, and plain identity beat it on all three. The fit is
kept, guarded, for a file that genuinely needs it; nothing yet shows that
ONS_175, ONS_176 or ONS_178 is one.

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


def page(ink_of, noise=0, tops=TOPS, height=HEIGHT, band=None):
    """Row profile with a band of ink at `ink_of(top)`, plus flat noise.

    The band is a share of the line spacing, not a fixed five rows, because
    that is what a printed line is: about 18 rows of a 45 px pitch at 300 dpi.
    A five-row band under a window sized to the pitch left the objective flat
    -- every candidate within a few pixels scored the same -- and a fixture
    that flat cannot tell a sharp fit from a plateau.
    """
    dark = [noise] * height
    pitch = (tops[1] - tops[0]) if len(tops) > 1 else 10
    half = max(2, int(0.2 * pitch)) if band is None else band
    for top in tops:
        q = int(round(ink_of(top)))
        for y in range(q - half, q + half + 1):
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
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: 1.02 * t + 5), HEIGHT, SPACING)
    ck("a page drifted by a gain of 1.02 is calibrated",
       abs(a - 1.02) <= 0.005, True)
    ck("and by its offset of 5 px", abs(b - 5) <= 2, True)
    ck("every line top lands within its ink band",
       sum(abs(round(a * t + b) - round(1.02 * t + 5)) <= 2 for t in TOPS),
       len(TOPS))

    # The other two files' measurements, in the same direction and magnitude.
    # No pitch, so unguarded -- and the ink band is sized to the five-row window
    # such a call still uses, or every offset within the band scores alike.
    a, b = gt.calibrate_vertical(TOPS, page(lambda t: 0.99 * t + 11, band=2), HEIGHT)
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
            big_tops, page(lambda t: t + drift, tops=big_tops, height=big_h,
                           band=2), big_h)
        ck(f"a full-size page drifted by {drift:+d} px is calibrated",
           abs(b - drift) <= 2, True)

    ck("the largest gain searched exceeds one part in a hundred",
       gt.CAL_STEP > 0.01, True)

    # --- the alias guard (#448) -------------------------------------------
    #
    # A comb of text lines matched against a comb of ink bands scores nearly as
    # well one whole line out as it does in register, so on ONS_163 -- a file
    # whose layer sits on its ink -- the fit came back +23 to +39 px against a
    # 45 px pitch on sixteen pages, and 401 of its 517 measurable tiles were
    # cut on the wrong line. The guard takes effect only when a pitch is given,
    # so a caller that cannot measure one gets the old behaviour.
    aliased = page(lambda t: t)          # ink exactly where the layer says
    a, b = gt.calibrate_vertical(TOPS, aliased, HEIGHT, SPACING)
    ck("a registered page is still identity when a pitch is given", (a, b), (1.0, 0.0))

    # An offset of nearly a whole pitch, on a page whose ink is a plain comb:
    # the near-zero fit scores as well, so the guard refuses the far one.
    comb = page(lambda t: t, tops=list(range(20, 380, SPACING)))
    a, b = gt.calibrate_vertical(
        [t - SPACING + 4 for t in TOPS], comb, HEIGHT, SPACING)
    ck("a near-whole-pitch offset on a comb is not believed", abs(b) <= 0.3 * SPACING, True)

    # A shift of nearly a whole pitch is refused even when the ink really is
    # there, because on a plain comb that reading and the near-zero one fit the
    # evidence equally well and only one of them can be told from a bias in the
    # model. This is the guard choosing the cheaper mistake: being a quarter of
    # a line out costs a few pixels off a tile's top, which `_snap` recovers;
    # being a whole line out costs the reader the word.
    big_h, big_tops = 1200, list(range(40, 1160, 40))
    a, b = gt.calibrate_vertical(
        big_tops, page(lambda t: t + 30, tops=big_tops, height=big_h), big_h, 40)
    ck("a +30 px shift against a 40 px pitch is refused as an alias",
       abs(b) <= 0.3 * 40, True)

    # What the guard does not touch: a drift carried by the scale term, which
    # is #389's own case -- in register at the top of the page and a line out at
    # the bottom -- and a small offset, which is not near a pitch multiple.
    a, b = gt.calibrate_vertical(
        big_tops, page(lambda t: 1.02 * t, tops=big_tops, height=big_h), big_h, 40)
    ck("a drift carried entirely by the scale term survives the guard",
       abs(a - 1.02) <= 0.005, True)
    a, b = gt.calibrate_vertical(
        big_tops, page(lambda t: t + 8, tops=big_tops, height=big_h), big_h, 40)
    ck("and so does an offset small against the pitch", abs(b - 8) <= 2, True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
