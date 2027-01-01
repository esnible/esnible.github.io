#!/usr/bin/env python3
"""Every `folio=` in the corpus must be the one `docs/folio-offsets.tsv` gives.

`add_page_anchors.py` is idempotent: a marker that already carries a folio is
left alone, so the tool can be re-run after new boundaries are recorded without
rewriting the corpus. That is right for adding and wrong for *correcting*, and
nothing said so until the two drifted:

* a re-measurement moved six files from `src=extent` to `src=text-layer` -- the
  same offset, read off the page rather than forced by the document's length --
  and 211 markers went on claiming the weaker provenance. `folio-src` exists
  precisely so a reader can tell those apart (#484), so a marker that misstates
  it is the defect the column was added to prevent.
* `ONS_147` gained a second run at -17, a supplement repaginating from 1. Its
  last two markers had been extrapolated from the main run as folios 24 and 25,
  where the supplement prints 6 and 7. Those two were simply **wrong**, and an
  outside link keyed to them lands 18 pages away.
* `ONS_048` lost its offset when a page-0 marker gave one more heading a vote
  and the file stopped having a single candidate. Four markers were left
  asserting a folio the table no longer supports.

None of that is visible in a diff, in a count, or to any screen: a wrong folio
looks exactly like a right one. So it is checked, over the real corpus, and
`add_page_anchors.py --rekey` is the repair.

This test reads `jons/` and `docs/folio-offsets.tsv` and opens no PDF.

    python3 tools/test_marker_folio_agreement.py
"""
import collections
import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = load("add_page_anchors")

KEYED = re.compile(
    r"<!--\s*page-start\s+page=(?P<page>\d+)[^>]*?"
    r"folio=(?P<folio>\d+)\s+folio-src=(?P<src>\w+)\s*-->"
)
SPAN = re.compile(r'<span id="(?P<id>(?:sup-)?page-\d+)"></span>\s*(?=<!--\s*page-start\s)')


def main():
    offsets = pathlib.Path(A.OFFSETS)
    if not offsets.exists():
        print(f"  SKIP  no {offsets}: nothing to agree with")
        print("all checks passed")
        return
    runs, pages = A.load_runs(offsets)

    wrong_folio, wrong_src, unsupported, wrong_span = [], [], [], []
    markers = 0
    for md in sorted((ROOT / "jons").glob("*.md")):
        stem = md.stem
        fmap = A.folio_map(stem, runs, pages)
        text = md.read_text(encoding="utf-8")
        for m in KEYED.finditer(text):
            markers += 1
            page, folio, src = int(m["page"]), int(m["folio"]), m["src"]
            entry = fmap.get(page)
            where = f"{stem} page={page}"
            if entry is None:
                unsupported.append(where)
                continue
            if entry[0] != folio:
                wrong_folio.append(f"{where}: marker {folio}, table {entry[0]}")
            if entry[2] != src:
                wrong_src.append(f"{where}: marker {src}, table {entry[2]}")
        # The span is the anchor an outside link reaches, and its id is built
        # from the folio: a span left over from an older key points a citation
        # at a page the file no longer says it is.
        for line in text.split("\n"):
            for span in SPAN.finditer(line):
                after = KEYED.search(line[span.end():])
                if not after:
                    continue
                want = A.anchor_id(int(after["folio"]),
                                   "sup" if span["id"].startswith("sup-") else "")
                if span["id"] != want:
                    wrong_span.append(f"{stem}: span {span['id']}, marker {want}")

    print(f"  {markers} keyed marker(s) read from jons/, against "
          f"{len(runs)} measured file(s)")
    failures = 0
    for name, found in (("a folio the table does not give", wrong_folio),
                        ("a provenance the table does not give", wrong_src),
                        ("a folio no offset supports at all", unsupported),
                        ("a span whose id is not its marker's folio", wrong_span)):
        if found:
            failures += 1
            print(f"  FAIL  {len(found)} marker(s) carry {name}:")
            for line in found[:10]:
                print(f"          {line}")
            if len(found) > 10:
                print(f"          ... and {len(found) - 10} more")
        else:
            print(f"  PASS  none carries {name}")
    if failures:
        print("\nrepair: python3 tools/add_page_anchors.py --rekey --write")
        print(f"{failures} check(s) failed")
        raise SystemExit(1)
    print("\nall checks passed")


if __name__ == "__main__":
    main()
