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

The second oracle: the document's own extent (#502)
---------------------------------------------------
Rendering the band and running tesseract over it would not help, and that was
measured rather than assumed: the top and bottom 9% of a sample of these pages
at 400 dpi return body text and nothing else.  **These newsletters print no
page number.**  No oracle that reads the page, layer or ink, can answer here.

One that does not read the page can.  The Society's index says which folios
exist; the PDF says how many pages there are, and every cited folio `f` has to
land on a page that exists:

    0 <= f - offset <= n - 1   for every cited f
      =>  offset in [ max(f) - (n-1), min(f) ]

That interval is a single value exactly when `max(f) - min(f) == n - 1`, and
then no other offset is possible.  Where it is not a point, the scattered
folios the layer *does* hold can still settle it: a lone candidate on one page
is not a run of three, but inside a narrow interval it is evidence.  Where
neither settles it, **nothing is written** -- 73 files narrow to between 2 and
15 offsets, and narrowing is not measuring.  The midpoint, or `+1` because `+1`
is usually right, is #484 in a measurement's clothing.

`src=extent` is a third value and not folded into `text-layer`, because its
evidence is the Society's index -- the thing `docs/index-diff.tsv` exists to
*doubt* -- rather than the page.  A later reader has to be able to tell a folio
somebody read from one the document's extent forced.  `add_page_anchors.py`
carries the column through and writes `folio-src=extent` on every page of such
a run.

It finds the files the index and the document disagree about, too: `ONS_107` is
an 8-page PDF whose index cites folios 4-8 and 31-48, which no offset can
satisfy.  Those get no offset and a row in `docs/exceptions.tsv`, read back
here so the contradiction is reported as settled rather than re-derived.

Usage
-----
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py ONS_165
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --extent
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --extent --tsv > docs/folio-offsets.tsv

Exit 2 where the archive is not set or a named PDF is missing, as the screens
do.
"""
import argparse
import collections
import csv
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

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_DIFF = os.path.join(HERE, "docs", "index-diff.tsv")
EXCEPTIONS = os.path.join(HERE, "docs", "exceptions.tsv")
FOLIO_SCREEN = "folio"       # the `screen` an exceptions row uses for this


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


def scan(path):
    """-> (page_count, [(pdf_index, folio), ...]) for every unambiguous candidate.

    The points are kept rather than only the runs they form: a lone candidate
    is not a run of three, but `--extent` can still use it once the index has
    narrowed the interval it has to fall in.
    """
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
    return count, points


def runs_from(points):
    """-> [(offset, first_index, last_index, pages_agreeing), ...]"""
    runs = []
    for i, folio in points:
        offset = folio - i
        if runs and runs[-1][0] == offset and i - runs[-1][2] <= MAX_GAP:
            runs[-1][2] = i
            runs[-1][3] += 1
        else:
            runs.append([offset, i, i, 1])
    return [tuple(r) for r in runs if r[3] >= MIN_RUN]


def runs_for(path):
    """-> (page_count, [(offset, first_index, last_index, pages_agreeing), ...])"""
    count, points = scan(path)
    return count, runs_from(points)


def cited_folios(path=None):
    """stem -> {folio, ...}, the printed pages the Society's index cites.

    From the `folio` column of `docs/index-diff.tsv`, which is one row per
    published index entry and already carries the volume resolved to a stem.
    The `pages` range is deliberately *not* read: its ends are the master's own
    cell, Excel coercion and supplement sequences included, and six files are
    impossible against their PDF when it is believed.  The `folio` column is
    the vetted one, and it is what #502 measured over.
    """
    out = collections.defaultdict(set)
    path = path or INDEX_DIFF
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            stem, folio = row.get("file", ""), (row.get("folio") or "").strip()
            if stem and folio.isdigit():
                out[stem].add(int(folio))
    return out


def extent_offset(count, folios, points):
    """-> (status, offset, pages_agreeing, lo, hi).

    `status` is one of:

        extent        the interval is a point; no other offset is possible
        extent+layer  the interval is narrow and exactly one scattered folio
                      the text layer holds falls inside it
        narrow        2 or more offsets survive and nothing chooses between
                      them -- NOTHING is written for these
        impossible    no offset puts every cited folio on a page that exists
    """
    lo, hi = max(folios) - (count - 1), min(folios)
    if lo > hi:
        return "impossible", None, 0, lo, hi
    if lo == hi:
        agree = sum(1 for i, f in points if f - i == lo)
        return "extent", lo, agree, lo, hi
    inside = {f - i for i, f in points if lo <= f - i <= hi}
    if len(inside) == 1:
        off = inside.pop()
        agree = sum(1 for i, f in points if f - i == off)
        return "extent+layer", off, agree, lo, hi
    return "narrow", None, 0, lo, hi


def settled_impossible(path=None):
    """Stems `docs/exceptions.tsv` already carries a `folio` verdict for.

    The table is the corpus's record of a verdict somebody reached, and this is
    the one place that can read it back: a contradiction between the index and
    the PDF is not a finding any screen reports, so without this the row would
    be inert and the next pass would re-derive the arithmetic.
    """
    path = path or EXCEPTIONS
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) >= 5 and cells[1] == FOLIO_SCREEN:
                out[cells[0]] = cells[4]
    return out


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
    ap.add_argument("--extent", action="store_true",
                    help="also settle unmeasured files from the document's "
                         "extent against the folios the index cites (#502)")
    args = ap.parse_args()
    if not args.stems and not args.all:
        ap.error("name a stem, or pass --all")

    archive = os.environ.get("ONS_ARCHIVE_DIR")
    if not archive or not os.path.isdir(archive):
        sys.exit(2)
    quiet()

    cited = cited_folios() if args.extent else {}
    settled = settled_impossible() if args.extent else {}

    rows, unmeasured = [], []
    extent_rows, narrowed, impossible = [], [], []
    how = collections.Counter()
    for stem in stems(archive, args.stems):
        path = os.path.join(archive, stem + ".pdf")
        if not os.path.exists(path):
            sys.exit(2)
        try:
            count, points = scan(path)
            runs = runs_from(points)
        except Exception as exc:
            print(f"{stem}\tERROR\t{exc}", file=sys.stderr)
            continue
        if runs:
            # The page-reading oracle measured this file.  The extent can only
            # ever agree with it or be wrong about it, and it is the weaker
            # evidence of the two, so it never writes here.
            for offset, lo, hi, agree in runs:
                rows.append((stem, count, lo, hi, offset, agree, "text-layer"))
            continue
        unmeasured.append((stem, count))
        folios = cited.get(stem)
        if not args.extent or not folios:
            continue
        status, offset, agree, lo, hi = extent_offset(count, folios, points)
        if status in ("extent", "extent+layer"):
            extent_rows.append((stem, count, 0, count - 1, offset, agree, "extent"))
            how[status] += 1
        elif status == "narrow":
            narrowed.append((stem, count, lo, hi))
        else:
            impossible.append((stem, count, min(folios), max(folios)))

    if args.tsv:
        print("file\tpdf_pages\tfirst_index\tlast_index\toffset\tpages_agreeing\tsrc")
        for r in sorted(rows + extent_rows):
            print("\t".join(str(x) for x in r))
        for stem, count, flo, fhi in impossible:
            verdict = settled.get(stem)
            print(f"{stem}: {count}pp, index cites folios {flo}-{fhi} -- no offset "
                  + (f"puts them all on a page ({verdict}, docs/exceptions.tsv)"
                     if verdict else
                     "puts them all on a page; UNSETTLED, give it an "
                     "exceptions.tsv row"),
                  file=sys.stderr)
        return

    by_file = collections.defaultdict(list)
    for stem, _, lo, hi, offset, agree, _src in rows:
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

    if not args.extent:
        return

    print("\nextent (#502): the index's folios against the document's length")
    print(f"  settled         {len(extent_rows)} file(s)"
          f"  ({how['extent']} the extent alone -- the interval is a point;"
          f" {how['extent+layer']} narrowed, with exactly one"
          " scattered folio inside)")
    print("  offset of each:  "
          + ", ".join(f"{o:+d}x{n}" for o, n in
                      collections.Counter(r[4] for r in extent_rows).most_common()))
    print(f"  narrowed only   {len(narrowed)}  (2-{max((hi - lo + 1 for _, _, lo, hi in narrowed), default=0)}"
          " offsets survive; narrowing is not measuring, so nothing is written)")
    print(f"  impossible      {len(impossible)}")
    for stem, count, flo, fhi in impossible:
        verdict = settled.get(stem)
        print(f"    {stem:22} {count}pp, index cites folios {flo}-{fhi}  "
              + (f"[{verdict}, docs/exceptions.tsv]" if verdict
                 else "UNSETTLED -- give it an exceptions.tsv row"))


if __name__ == "__main__":
    main()
