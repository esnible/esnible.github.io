#!/usr/bin/env python3
"""Checks for `tools/probe_embedded_images.py`'s pure parts.

The tool needs a PDF, which a `tools/test_*.py` has not. What it can check is
the arithmetic and the geometry, and each of these settled something in the
reading of the 63 born-digital files:

* **the relations must stay apart.** A first pass called any two placements
  within a point of each other "tiling", on the guess that a touching pair
  meant one photograph cut into strips. Three different things were being
  counted as one, and the conclusion -- whether a stitcher was needed --
  turned on separating them. An identical pair is a *duplicate* before it is
  an overlap, or every duplicate inflates the hard case; a pair sharing only
  an edge is an *abutment*, because there is no area in common to divide;
* **grouping must be transitive.** A row of three figures set flush is one
  group, not two pairs. Over the set this is the difference between 18,172
  placements and 10,884 figures;
* **the full-page test is what keeps a scanned page out of the figures.**
  Seven files carry page-sized rasters, ONS_239 more of them than it has
  pages;
* **dpi is pixels over the *placement*, not over the image.** The same raster
  drawn at half the size is twice the resolution, and the whole argument for
  copying the stream rather than rendering rests on this number.

    python3 tools/test_probe_embedded_images.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import probe_embedded_images as pr

FAILED = []


def ck(name, got, want):
    ok = got == want
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  got {got!r}, want {want!r}"))
    if not ok:
        FAILED.append(name)


def main():
    print("relate: the three relations stay apart")
    a = (10.0, 10.0, 50.0, 50.0)
    ck("apart is None", pr.relate(a, (60.0, 60.0, 90.0, 90.0)), None)
    ck("the same rect twice is a duplicate", pr.relate(a, (10.0, 10.0, 50.0, 50.0)), "dup")
    ck("and within EPS it is still a duplicate",
       pr.relate(a, (10.3, 9.7, 50.2, 50.1)), "dup")
    ck("a shared vertical edge is an abutment", pr.relate(a, (50.0, 10.0, 90.0, 50.0)), "abut")
    ck("a shared horizontal edge too", pr.relate(a, (10.0, 50.0, 50.0, 90.0)), "abut")
    ck("a coin's two faces, flush and unequal in height, abut",
       pr.relate((89.0, 295.6, 172.5, 374.1), (172.4, 297.8, 251.0, 374.1)), "abut")
    ck("real area in common is an overlap", pr.relate(a, (30.0, 30.0, 90.0, 90.0)), "overlap")
    ck("a big rect containing a small one is an overlap, not a duplicate",
       pr.relate(a, (20.0, 20.0, 30.0, 30.0)), "overlap")

    print("\ngroup: touching makes one figure, and it is transitive")
    ck("three apart are three figures",
       pr.group([(0, 0, 10, 10), (20, 0, 30, 10), (40, 0, 50, 10)])[0], 3)
    ck("three in a flush row are one",
       pr.group([(0, 0, 10, 10), (10, 0, 20, 10), (20, 0, 30, 10)])[0], 1)
    ck("and that row is counted as two abutments, not three",
       pr.group([(0, 0, 10, 10), (10, 0, 20, 10), (20, 0, 30, 10)])[1]["abut"], 2)
    ck("a duplicate does not add a figure",
       pr.group([(0, 0, 10, 10), (0, 0, 10, 10)])[0], 1)
    ck("and is tallied as a duplicate, not an overlap",
       pr.group([(0, 0, 10, 10), (0, 0, 10, 10)])[1], {"dup": 1, "abut": 0, "overlap": 0})
    ck("nothing on the page is no figures", pr.group([])[0], 0)
    ck("ONS_238's shape: every placement its own figure",
       pr.group([(0, 0, 10, 10), (20, 20, 30, 30), (40, 40, 50, 50)])[1],
       {"dup": 0, "abut": 0, "overlap": 0})

    print("\nis_full: a scanned page is not a figure")
    page = (595.0, 842.0)
    ck("a page-sized raster is full", pr.is_full((0, 0, 595, 842), page), True)
    ck("a half-page plate is not", pr.is_full((50, 50, 545, 400), page), False)
    ck("a coin is not", pr.is_full((100, 100, 200, 180), page), False)

    print("\ndpi: pixels over the placement, not over the image")
    ck("438 px across 209.6 pt is 150 dpi", round(pr.dpi(438, 61.0, 270.6)), 150)
    ck("the same raster drawn half as wide is twice the dpi",
       round(pr.dpi(438, 61.0, 165.8)), 301)
    ck("a zero-width placement has no dpi", pr.dpi(438, 61.0, 61.0), None)

    print("\nthe thresholds the readings were taken at")
    ck("colour is a mean RGB spread over 8", (pr.is_colour(8.1), pr.is_colour(7.9)), (True, False))
    ck("a file over 4000 image refs is fragment-built", pr.GLUT, 4000)
    ck("full-page means over 60% of the sheet", pr.FULL, 0.60)
    ck("placements are compared with half a point of slack", pr.EPS, 0.5)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
