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

Where a page offers no bare integer, the integer at one end of a *composite*
edge block is taken instead.  The journal's later issues set the folio inside
the running foot rather than beside it, so the block reads

    Journal of the Oriental Numismatic Society    248 Summer 2022    1

and a rule that only accepts a block which is nothing but a number sees no
folio on any page of the issue.  Bare integers are still preferred where a page
has one, because a page can carry both and the bare one is the folio; the
composite reading is a fallback, never a competitor.  A block numeric at
*both* ends offers both and so discards the page: `12  ONS Newsletter 116` is
a folio and an issue number, and nothing on the page says which is which.

It changes no offset already measured in the corpus.  It measures five files
outright (`ONS_232`, `ONS_238`, `ONS_248`, `ONS_249`, `OP_025`); it moves six
more off the extent and onto the page (`ONS_228`, `ONS_233`, `ONS_235`,
`ONS_240`-`ONS_242`), which is the same offset carried by better evidence; and
it finds four further runs inside files already measured, among them
`ONS_147` pp23-25 at -17, a supplement repaginating from 1.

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

The third oracle: the corpus's own headings against the index's folios
----------------------------------------------------------------------
The extent leaves 73 files narrowed to between 2 and 15 offsets and writes
nothing for them.  Something else in the corpus can choose between those
offsets without reading a page either.

A file that has never been measured still carries `<!-- page-start page=N -->`
markers: the boundaries are recorded, and it is only the *printed* number of
each page that is unknown.  The Society's index says an entry is printed on
folio `f`; `docs/index-diff.tsv` carries the heading in the corpus that entry's
phrase matches; and the marker above that heading says which PDF page it sits
on.  Each matched entry therefore votes for an offset `f - page`, and the votes
of a file have to agree.

This is weaker than reading a folio -- a heading can match the wrong entry, and
`pdfmd` sometimes sets a page-start marker a paragraph late -- so it is only
trusted under the extent's bound and a seconding vote:

* the offset must lie inside the interval `[max(f) - (n-1), min(f)]`;
* no other offset inside that interval may hold a vote;
* it must hold at least two.

Measured against the 113 files the page-reading oracle settles and the index
cites entries in, the rule fires on 79 and **agrees with the measured offset
on all 79**.  The other 34 it refuses: 18 split inside the interval, 10 have no
vote inside it, 6 hold a single vote.  Three files there have a raw plurality
that disagrees with what the page says (`ONS_187`, `ONS_204`, `ONS_207`), and
the rule refuses all three -- which is what the interval and the seconding
vote are for.  It settles 15 files the extent alone could not.

`src=heading` is a fourth value, not folded into `extent`: its evidence is the
corpus's own boundary markers joined to the index, so a later reader can tell
it from an offset the document's length forced on its own.

Usage
-----
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py ONS_165
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --extent
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --extent --headings
    ONS_ARCHIVE_DIR=... python3 tools/measure_folio_offset.py --all --extent --headings --tsv > docs/folio-offsets.tsv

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
EDGE_INT = re.compile(r"^\d{1,4}$")      # one end of a composite running head
PAGE_START = re.compile(r"<!-- page-start page=(\d+)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$")
MIN_VOTES = 2        # a heading vote needs a seconder before it is believed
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
    """Folios offered by the page's top or bottom EDGE band.

    A block that is nothing but an integer is the folio where there is one.
    Where no block in the band is, the integer at either end of a composite
    block is taken instead -- the running foot of the journal's later issues
    carries the folio inside it.  The two are not pooled: a page that prints a
    bare folio and also repeats the issue number in its running head would
    otherwise offer two candidates and be discarded as ambiguous, which is how
    nine already-measured files lose their run.
    """
    height = page.rect.height
    bare, composite = [], []
    for block in page.get_text("blocks"):
        y0, y1, text = block[1], block[3], block[4]
        if not (y1 < height * EDGE or y0 > height * (1 - EDGE)):
            continue
        m = BARE_INT.match(text)
        if m:
            bare.append(int(m.group(1)))
            continue
        tokens = text.split()
        ends = [t for t in {tokens[0], tokens[-1]} if EDGE_INT.match(t)] if tokens else []
        # Both ends numeric is ambiguous -- `12  ONS Newsletter 116` is a folio
        # and an issue number and nothing here can say which -- so both are
        # offered and the page is discarded as having more than one candidate.
        composite.extend(int(t) for t in ends)
    return bare or composite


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


def cited_entries(path=None):
    """stem -> [(folio, phrase), ...], the index's entries with a folio.

    The same rows `cited_folios` reads, keeping the indexer's phrase beside the
    folio so a heading can be matched to it.
    """
    out = collections.defaultdict(list)
    path = path or INDEX_DIFF
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            stem, folio = row.get("file", ""), (row.get("folio") or "").strip()
            phrase = (row.get("phrase") or "").strip()
            if stem and phrase and folio.isdigit():
                out[stem].append((int(folio), phrase))
    return out


def md_headings(md_path):
    """[(pdf_page, heading text), ...] for a Markdown file, in file order.

    The page is the one the nearest `page-start` marker above the heading
    names, and None before the first marker.  Unlike `build_articles`'
    `load_headings` this does not require the marker to carry a `folio=`: the
    whole point here is the files that have none.
    """
    out, page = [], None
    with open(md_path, encoding="utf-8") as fh:
        for line in fh:
            for m in PAGE_START.finditer(line):
                page = int(m.group(1))
            h = HEADING.match(line.rstrip("\n"))
            if h:
                out.append((page, h.group(1)))
    return out


def heading_votes(entries, headings):
    """Counter of `folio - pdf_page` over the index entries a heading matches.

    Imported from `build_articles` so that the match is the same one
    `docs/index-diff.tsv` was built with, rather than a second opinion.
    """
    from build_articles import match_heading

    cands = [{"text": text, "page": page}
             for page, text in headings if page is not None]
    votes = collections.Counter()
    for folio, phrase in entries:
        hit = match_heading(phrase, cands)
        if hit:
            votes[folio - hit[0]["page"]] += 1
    return votes


def heading_offset(lo, hi, votes, min_votes=MIN_VOTES):
    """-> (offset, votes) where the headings settle the extent's interval.

    Returns `(None, ...)` unless exactly one offset inside `[lo, hi]` holds a
    vote and it holds at least `min_votes` of them.  A vote outside the
    interval is not evidence against the one inside: it is a heading matched to
    the wrong entry, and the interval is what says so.
    """
    inside = {off: n for off, n in votes.items() if lo <= off <= hi}
    if len(inside) != 1:
        return None, inside
    off, n = next(iter(inside.items()))
    return (off if n >= min_votes else None), inside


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
    ap.add_argument("--headings", action="store_true",
                    help="where the extent only narrows, let the file's own "
                         "matched headings choose inside the interval")
    args = ap.parse_args()
    if args.headings and not args.extent:
        ap.error("--headings needs --extent: it chooses inside its interval")
    if not args.stems and not args.all:
        ap.error("name a stem, or pass --all")

    archive = os.environ.get("ONS_ARCHIVE_DIR")
    if not archive or not os.path.isdir(archive):
        sys.exit(2)
    quiet()

    cited = cited_folios() if args.extent else {}
    entries = cited_entries() if args.headings else {}
    settled = settled_impossible() if args.extent else {}
    md_dir = os.path.join(HERE, "jons")

    rows, unmeasured = [], []
    extent_rows, narrowed, impossible = [], [], []
    heading_rows = []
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
            md = os.path.join(md_dir, stem + ".md")
            chosen, inside = None, {}
            if args.headings and os.path.exists(md):
                chosen, inside = heading_offset(
                    lo, hi, heading_votes(entries.get(stem, []), md_headings(md))
                )
            if chosen is None:
                narrowed.append((stem, count, lo, hi))
            else:
                heading_rows.append(
                    (stem, count, 0, count - 1, chosen, inside[chosen], "heading")
                )
        else:
            impossible.append((stem, count, min(folios), max(folios)))

    if args.tsv:
        print("file\tpdf_pages\tfirst_index\tlast_index\toffset\tpages_agreeing\tsrc")
        for r in sorted(rows + extent_rows + heading_rows):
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

    if args.headings:
        print("\nheadings (#502 follow-up): the index's entries against the "
              "file's own page-start markers")
        print(f"  settled         {len(heading_rows)} file(s) the extent only narrowed")
        for stem, count, _lo, _hi, off, votes, _src in sorted(heading_rows):
            print(f"    {stem:22} {off:+d}  ({votes} matched heading(s) agree)")


if __name__ == "__main__":
    main()
