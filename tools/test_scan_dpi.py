#!/usr/bin/env python3
"""Checks for how `triage` reads the scan's own resolution (#357).

The `dpi` column of `docs/pdf-sources.tsv` carries three different answers in
one field, and the whole value of the column is in keeping them apart: a
number is the resolution the page was scanned at, a `0` is a file with no
covering raster at all -- born-digital, nothing to out-resolve -- and an empty
field is a file nobody has measured. Collapse the second or third into "low"
and the band filters answer a question about scan quality with files that have
no scan; collapse them into each other and an unmeasured file reads as
measured.

Pure functions of a table row, so no corpus and no PDF are needed:

    python3 tools/test_scan_dpi.py

Deliberately not checked here: that resolution stays *out* of the ranking
score. That is not a property of a function -- it is the absence of a term --
and the argument for it is in `triage-corpus/SKILL.md`, "Resolution is
reported, not weighted".
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def main():
    print("three answers, not two")
    rows = {"ONS_171": {"file": "ONS_171", "dpi": "150"},
            "ONS_190": {"file": "ONS_190", "dpi": "0"},
            "ONS_old": {"file": "ONS_old", "dpi": ""},
            "ONS_junk": {"file": "ONS_junk", "dpi": "about 150"}}
    ck("a measured resolution", survey.scan_dpi(rows, "ONS_171"), 150)
    # `0` is a measurement -- no page carried a covering raster -- and must
    # not read as "unmeasured", which would send somebody to `sources --all`.
    ck("no raster page: measured 0", survey.scan_dpi(rows, "ONS_190"), 0)
    # And the inverse: a row written before the column existed says nothing,
    # which is not the same as having said 0 (#300, one table over).
    ck("empty column: no answer", survey.scan_dpi(rows, "ONS_old"), None)
    ck("no row at all: no answer", survey.scan_dpi(rows, "ONS_404"), None)
    ck("unparseable column: no answer", survey.scan_dpi(rows, "ONS_junk"), None)
    ck("empty table: no answer", survey.scan_dpi({}, "ONS_171"), None)

    print("\nthe band leaves out what has no resolution")
    ck("inside both bounds", survey.in_dpi_band(150, 96, 150), True)
    ck("above the ceiling", survey.in_dpi_band(300, None, 150), False)
    ck("below the floor", survey.in_dpi_band(96, 200, None), False)
    ck("no bounds: everything measured is in", survey.in_dpi_band(72), True)
    # The two that are not low resolutions. A file with no scan is not a bad
    # scan, and an unmeasured file is not a 72dpi one.
    ck("no raster page is not low-dpi", survey.in_dpi_band(0, None, 150), False)
    ck("no raster page is not high-dpi", survey.in_dpi_band(0, 200, None),
       False)
    ck("unmeasured is not low-dpi", survey.in_dpi_band(None, None, 150), False)
    ck("unmeasured is not high-dpi", survey.in_dpi_band(None, 200, None), False)
    # An empty band matches nothing rather than everything; `triage` rejects
    # it at the flag, and the predicate does not depend on that check.
    ck("inverted band matches nothing", survey.in_dpi_band(150, 300, 150),
       False)

    print("\nthe threshold is a resolution, not a count")
    # It is read from the column, so it has to be comparable with one.
    ck("DPI_WEAK is an int", isinstance(survey.DPI_WEAK, int), True)
    ck("a weak scan is at or under it",
       survey.in_dpi_band(survey.DPI_WEAK, None, survey.DPI_WEAK), True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
