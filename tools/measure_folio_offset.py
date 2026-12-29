#!/usr/bin/env python3
"""Measure the offset between a PDF's page index and the folio printed on the page.

An external index cites a *printed page* -- "JONS 165 p. 7".  This corpus
records a *PDF page index*, 0-based (`docs/ocr-conventions.md`, "Pages are
counted from 0").  Issue #494 needs to emit an anchor an outside link can use,
so the two have to be related, and the relation has to be measured rather than
assumed: it is +1 for most files, but not all, and a file can hold more than
one pagination sequence at once.

What it does
------------
For each page, take every text block that is a bare integer sitting in the top
or bottom 8% of the page, and treat it as a candidate folio.  Where exactly one
candidate is found, the offset for that page is `folio - index`.  Consecutive
pages agreeing on an offset are grouped into a **run** (a gap of one page is
tolerated, since a plate or a full-page advertisement carries no folio).  Runs
under three pages are discarded as coincidence.

Why runs rather than one offset per file
----------------------------------------
Because a file can be two documents.  `ONS_165.pdf` is a 74-page scan holding a
newsletter at PDF pages 3-21 printed as folios 4-22 (offset +1), and a
supplement at PDF pages 28-63 printed as folios 7-42 (offset -21), its
pagination restarting from 1.  A single per-file offset reports -21 there --
the longer run wins -- and would mis-key every anchor in the newsletter half.
17 files in the corpus are like this, all of them in the ONS_155-ONS_183 era.

What it cannot do
-----------------
It reads the PDF text layer and rasterises nothing, so it is blind wherever
that layer is absent or the folio was not OCR'd as its own block.  154 files
report no run at all; 135 of those are under 20 pages (Information Sheets and
Occasional Papers, many of which print no folio), and two -- ONS_177 and
ONS_197 -- have no text layer whatsoever.  **Silence here means "not
measured", never "offset is +1".**  Writing a folio on an unmeasured file is
the defect #484 is about; the `src` column exists so that a later reader can
tell the two apart.

Usage
-----
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py ONS_165
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --tsv > docs/folio-offsets.tsv

Exit 2 where the archive is not set or a named PDF is missing, as the screens
do.
"""
import argparse
import collections
import glob
import os
import re
import sys

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    sys.exit("PyMuPDF (fitz) is required: pip install pymupdf")

BARE_INT = re.compile(r"^\s*(\d{1,4})\s*$")
EDGE = 0.08          # fraction of page height counted as header/footer
MIN_RUN = 3          # pages a run needs before it is believed
MAX_GAP = 2          # unnumbered pages a run may step over


def quiet():
    """Silence MuPDF's font chatter; several archive PDFs carry broken Tahoma."""
    try:
        fitz.TOOLS.mupdf_display_errors(False)
    except Exception:
        pass


def folio_candidates(page):
    """Bare integers in the page's top or bottom EDGE band."""
    height = page.rect.height
    out = []
    for block in page.get_text("blocks"):
        y0, y1, text = block[1], block[3], block[4]
        m = BARE_INT.match(text)
        if m and (y1 < height * EDGE or y0 > height * (1 - EDGE)):
            out.append(int(m.group(1)))
    return out


def runs_for(path):
    """-> (page_count, [(offset, first_index, last_index, pages_agreeing), ...])"""
    doc = fitz.open(path)
    try:
        points = []
        for i, page in enumerate(doc):
            cands = folio_candidates(page)
            if len(cands) == 1:              # two candidates cannot be told apart
                points.append((i, cands[0]))
        count = doc.page_count
    finally:
        doc.close()

    runs = []
    for i, folio in points:
        offset = folio - i
        if runs and runs[-1][0] == offset and i - runs[-1][2] <= MAX_GAP:
            runs[-1][2] = i
            runs[-1][3] += 1
        else:
            runs.append([offset, i, i, 1])
    return count, [tuple(r) for r in runs if r[3] >= MIN_RUN]


def stems(archive, named):
    if named:
        return named
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = []
    for md in sorted(glob.glob(os.path.join(here, "jons", "*.md"))):
        stem = os.path.basename(md)[:-3]
        if os.path.exists(os.path.join(archive, stem + ".pdf")):
            out.append(stem)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stems", nargs="*", help="file stems, e.g. ONS_165")
    ap.add_argument("--all", action="store_true", help="every stem with a PDF")
    ap.add_argument("--tsv", action="store_true", help="emit the table only")
    args = ap.parse_args()
    if not args.stems and not args.all:
        ap.error("name a stem, or pass --all")

    archive = os.environ.get("ONS_ARCHIVE_DIR")
    if not archive or not os.path.isdir(archive):
        sys.exit(2)
    quiet()

    rows, unmeasured = [], []
    for stem in stems(archive, args.stems):
        path = os.path.join(archive, stem + ".pdf")
        if not os.path.exists(path):
            sys.exit(2)
        try:
            count, runs = runs_for(path)
        except Exception as exc:
            print(f"{stem}\tERROR\t{exc}", file=sys.stderr)
            continue
        if not runs:
            unmeasured.append((stem, count))
            continue
        for offset, lo, hi, agree in runs:
            rows.append((stem, count, lo, hi, offset, agree))

    if args.tsv:
        print("file\tpdf_pages\tfirst_index\tlast_index\toffset\tpages_agreeing\tsrc")
        for r in rows:
            print("\t".join(str(x) for x in r) + "\ttext-layer")
        return

    by_file = collections.defaultdict(list)
    for stem, _, lo, hi, offset, agree in rows:
        by_file[stem].append((offset, lo, hi, agree))
    one = {f: v for f, v in by_file.items() if len({o for o, *_ in v}) == 1}
    many = {f: v for f, v in by_file.items() if len({o for o, *_ in v}) > 1}
    offsets = collections.Counter(o for v in by_file.values() for o, *_ in v)

    print(f"measured          {len(by_file)} file(s), {len(rows)} run(s)")
    print(f"  one offset      {len(one)}")
    print(f"  several         {len(many)}  -- a second document bound in, repaginating")
    print(f"  not measured    {len(unmeasured)}  (no run of {MIN_RUN}; silence is not +1)")
    print("  offset of every run: "
          + ", ".join(f"{o:+d}x{n}" for o, n in offsets.most_common()))
    if many:
        print("\nfiles carrying more than one pagination sequence:")
        for stem in sorted(many):
            spans = " ".join(f"pp{lo}-{hi}:{o:+d}" for o, lo, hi, _ in many[stem])
            print(f"  {stem:22} {spans}")


if __name__ == "__main__":
    main()
