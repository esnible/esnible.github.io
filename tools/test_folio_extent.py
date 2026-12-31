#!/usr/bin/env python3
"""Checks the extent oracle and the `src` column it introduces (#502).

Two programs change together here and the join between them is the part that
can go wrong silently:

* `measure_folio_offset.py --extent` settles an offset from the Society's
  cited folios against the document's length, and must write **nothing** where
  the interval it derives is not a single point.
* `add_page_anchors.py` has to carry the row's `src` through to the marker. An
  extent-derived run spans the whole document, so every page of it is "inside
  a run" -- and the old code wrote `folio-src=printed` for a page inside a run,
  which on these files would claim somebody read a page that prints no folio
  at all. That is #484, and nothing in the corpus would show it.

Hermetic: no PDF is opened, no archive is needed, and every table is written
here by hand.

    python3 tools/test_folio_extent.py
"""
import importlib.util
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load("measure_folio_offset")
A = load("add_page_anchors")

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def main():
    print("the arithmetic: offset in [max(f)-(n-1), min(f)]")
    # 6 pages, folios 3..8: the citations span the document exactly, so +3 is
    # the only offset that fits. This is ONS_106's real shape, and the case a
    # blanket +1 gets wrong -- continuous pagination across a year's issues.
    ck("span == extent settles it",
       M.extent_offset(6, {3, 4, 8}, [])[:2], ("extent", 3))
    ck("17 of 18 resolve to +1",
       M.extent_offset(8, {1, 5, 8}, [])[:2], ("extent", 1))
    # Narrower citations leave a range, and a range is not a measurement.
    ck("short of the extent: narrow",
       M.extent_offset(10, {4, 6}, [])[:2], ("narrow", None))
    ck("narrow writes no offset", M.extent_offset(10, {4, 6}, [])[1], None)
    ck("the interval itself", M.extent_offset(10, {4, 6}, [])[3:], (-3, 4))
    # One scattered folio inside the interval chooses between its offsets. A
    # lone candidate is not a run of three, but the index has already ruled
    # out every offset but a handful.
    ck("one layer folio inside settles it",
       M.extent_offset(10, {4, 6}, [(3, 4)])[:3], ("extent+layer", 1, 1))
    ck("a layer folio OUTSIDE the interval is ignored",
       M.extent_offset(10, {4, 6}, [(3, 40)])[:2], ("narrow", None))
    ck("two layer folios disagreeing leave it narrow",
       M.extent_offset(10, {4, 6}, [(3, 4), (5, 5)])[:2], ("narrow", None))
    # ONS_107: an 8-page PDF cited at folios 4-8 and 31-48.
    ck("no offset puts them all on a page",
       M.extent_offset(8, {4, 8, 31, 47}, [])[:2], ("impossible", None))

    print("\nthe tables it reads")
    with tempfile.TemporaryDirectory() as tmp:
        diff = pathlib.Path(tmp) / "index-diff.tsv"
        diff.write_text(
            "line\tverdict\tfile\tfolio\tpages\n"
            "2\tMATCH\tONS_106\t3\t3-4\n"
            "3\tNO-ARTICLE\tONS_106\t8\t8\n"
            "4\tNO-ARTICLE\t\t5\t5\n"            # volume not held: no stem
            "5\tNO-ARTICLE\tONS_109\t\t\n",      # no folio cited
            encoding="utf-8")
        cited = M.cited_folios(str(diff))
        ck("folios gather by stem", cited["ONS_106"], {3, 8})
        ck("a row with no stem is dropped", "" in cited, False)
        ck("a row with no folio adds nothing", cited.get("ONS_109"), None)

        exc = pathlib.Path(tmp) / "exceptions.tsv"
        exc.write_text(
            "# a comment\n"
            "ONS_107\tfolio\tfile\tre:^.*$\tunfixable\tthe note\n"
            "ONS_164\tvariants\tfile\tKhan\tours\tnot this screen\n",
            encoding="utf-8")
        got = M.settled_impossible(str(exc))
        ck("the folio verdict is read back", got, {"ONS_107": "unfixable"})
        ck("missing table is not an error", M.settled_impossible(str(exc) + "x"), {})

    print("\nthe src column reaches the marker (#484)")
    runs = {"ONS_104": [(0, 7, 1, "extent")],
            "ONS_165": [(3, 21, 1, "text-layer")]}
    pages = {"ONS_104": 8, "ONS_165": 24}
    fmap = A.folio_map("ONS_104", runs, pages)
    ck("every page of an extent run is extent",
       sorted({src for _f, _s, src in fmap.values()}), ["extent"])
    ck("the folio is still the offset", fmap[0], (1, "", "extent"))
    ck("the run covers the document", len(fmap), 8)
    layer = A.folio_map("ONS_165", runs, pages)
    ck("a text-layer page inside its run is printed", layer[3][2], "printed")
    ck("one outside it is run", layer[0][2], "run")

    import collections
    tally = collections.Counter()
    out = A.process("text <!-- page-start page=0 -->\n", fmap, tally)
    ck("the marker carries folio-src=extent", "folio-src=extent" in out, True)
    ck("and the span is still written", '<span id="page-1"></span>' in out, True)
    ck("it is tallied as extent, not printed",
       (tally["extent"], tally["printed"]), (1, 0))

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
