#!/usr/bin/env python3
"""Give every recorded page boundary an HTML anchor an outside link can reach (#494).

The corpus records 4,773 page boundaries as `<!-- page-start page=N -->`.  An
HTML comment compiles to an HTML comment, so none of them is addressable: the
smallest unit an external citation can reach is the file.  This writes, beside
each marker it can key, an empty inline element carrying an `id`:

    ... runs across the break <span id="page-7"></span> <!-- page-start page=28 folio=7 folio-src=printed -->

and records the folio in the marker, which is the corpus's own record of what a
pass established.

Why a span and not `<a name>`
-----------------------------
Both survive kramdown 2.4.0 with the GFM parser untouched -- verified by
building a throwaway site against this repo's own `Gemfile.lock`, in every
context the corpus uses: mid-paragraph, in a table cell, in a list item, in a
blockquote, inside emphasis.  `name` on `<a>` is obsolete in HTML5 (still
honoured by the fragment-navigation algorithm, but flagged by validators), so
`<span id>` is the form here.  Neither may go *inside a heading*: kramdown
derives the heading's auto id from the heading text, and an inline element
there poisons it (`## A head <span id="page-12"></span>` becomes
`id="a-head-"`).  Headings get an explicit id by a different route -- the block
IAL `{: #art-slug}` on the following line, which works even on the 33 headings
that carry a trailing comment.

Why the folio and not the PDF index
-----------------------------------
An external index cites the printed page.  `page=N` is the 0-based PDF index
(`docs/ocr-conventions.md`).  The relation between them is measured by
`tools/measure_folio_offset.py` into `docs/folio-offsets.tsv`; it is +1 for 143
of the 166 runs in the corpus, and it is **not** a constant:

* 17 files hold a second document -- a bound-in supplement whose pagination
  restarts -- so the same file carries two sequences at once.  ONS_165 prints
  folios 4-22 at PDF pages 3-21 and folios 7-42 at PDF pages 28-63.
* keyed on the folio alone, 14 of those files would emit 204 duplicate `id`s,
  which is invalid HTML and resolves silently to the first.  The second
  sequence is therefore namespaced `sup-page-N`, which is also how the
  Society's own index cites it (`165 sup.`).
* 155 files yield no measurement at all.  They get no folio and no anchor.
  **Silence is not +1** -- writing one would be the defect #484 is about.

`folio-src` says which:

    printed   the folio was read off that page's own text layer
    run       derived from the measured offset of the run the page falls in
    heading   the offset was never read off any page either: the index's
              entries were matched to this file's headings, and the boundary
              markers above them said which PDF page each sat on
    extent    the offset was never read off any page: it is the only one that
              puts every folio the Society's index cites on a page the PDF
              actually has (#502)

A page lying between two runs of *different* offset gets neither, because
which document it belongs to is exactly what is unknown there.

The last two values are carried from the `src` column of
`docs/folio-offsets.tsv` rather than derived here, and that column has to be
read. An extent- or heading-derived run spans the whole document, so every page
of it is "inside a run" -- and writing `printed` there would be a claim that
somebody read the page, which is exactly the defect #484 is about. These files
were chosen *because* no page in them prints a folio.

Usage
-----
    python3 tools/add_page_anchors.py --only ONS_165        # dry run, one file
    python3 tools/add_page_anchors.py                       # dry run, corpus
    python3 tools/add_page_anchors.py --write

Idempotent: a marker that already carries `folio=` is left alone, so the tool
can be re-run after new boundaries are recorded.
"""
import argparse
import collections
import csv
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OFFSETS = os.path.join(HERE, "docs", "folio-offsets.tsv")
MARKER = re.compile(r"<!--\s*page-start\s+page=(\d+)([^>]*?)-->")


def load_runs(path):
    runs, pages = collections.defaultdict(list), {}
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            runs[r["file"]].append(
                (int(r["first_index"]), int(r["last_index"]), int(r["offset"]),
                 r.get("src") or "text-layer"))
            pages[r["file"]] = int(r["pdf_pages"])
    return runs, pages


def sources(src):
    """-> (what a page inside the run gets, what one outside it gets).

    `text-layer` is the page-reading oracle: inside its run the folio was read
    off the page, outside it was derived. `extent` read no page at all, so both
    are `extent` -- see the header.
    """
    return ("printed", "run") if src == "text-layer" else (src, src)


def folio_map(stem, runs, pages):
    """pdf index -> (folio, seq, src); seq is '' for the main sequence, 'sup' else."""
    rs = sorted(runs.get(stem, []))
    if not rs:
        return {}
    total, first_off = pages[stem], rs[0][2]
    offsets = {o for _, _, o, _ in rs}
    out = {}
    for lo, hi, off, src in rs:                 # inside a run
        seq = "" if off == first_off else "sup"
        inside, _ = sources(src)
        for i in range(lo, hi + 1):
            out.setdefault(i, (i + off, seq, inside))
    if len(offsets) == 1:                       # one sequence governs the whole file
        off, src = first_off, rs[0][3]
        _, outside = sources(src)
        for i in range(total):
            out.setdefault(i, (i + off, "", outside))
    else:                                       # several: extend outward, never across a boundary
        lo0, _, off0, src0 = rs[0]
        _, out0 = sources(src0)
        for i in range(lo0):
            out.setdefault(i, (i + off0, "", out0))
        _, hiL, offL, srcL = rs[-1]
        seqL = "" if offL == first_off else "sup"
        _, outL = sources(srcL)
        for i in range(hiL + 1, total):
            out.setdefault(i, (i + offL, seqL, outL))
        for (_, b, oa, sa), (c, _, ob, _sb) in zip(rs, rs[1:]):
            if oa == ob:                        # a gap inside one sequence is safe
                seq = "" if oa == first_off else "sup"
                _, oute = sources(sa)
                for i in range(b + 1, c):
                    out.setdefault(i, (i + oa, seq, oute))
    # Extrapolating backwards off the front of a document can reach a folio no
    # printed page can have. ONS_248 and ONS_249 measure at -1 from the folio
    # in their running foot, and the inside front cover, which carries no foot
    # at all, then derives `folio=0`. There is no page 0: the extrapolation has
    # simply run out of document, and a marker claiming it would give the
    # index an anchor that points at nothing.
    return {i: v for i, v in out.items() if v[0] >= 1}


def anchor_id(folio, seq):
    return f"{seq}-page-{folio}" if seq else f"page-{folio}"


INDENTED = re.compile(r"^[ \t]{4,}\S")


def process(text, fmap, tally):
    """-> new text. Rewrites each keyable marker and puts a span before it.

    A marker on a line indented four spaces or more gets its folio but **no
    span**: kramdown reads such a line as an indented code block, so the
    element would ship to the reader as literal `&lt;span id=...&gt;` text
    rather than as an anchor.  Seven markers in the corpus are like this, and
    the indented paragraphs around them render as monospace on the live site
    today -- a pre-existing defect this tool must not make louder.
    """
    lines = text.split("\n")
    out = []
    for line in lines:
        blocked = bool(INDENTED.match(line))

        def repl(m):
            index, rest = int(m.group(1)), m.group(2)
            if "folio=" in rest:
                tally["already"] += 1
                return m.group(0)
            entry = fmap.get(index)
            if entry is None:
                tally["unkeyed"] += 1
                return m.group(0)
            folio, seq, src = entry
            marker = f"<!-- page-start page={index}{rest.rstrip()} folio={folio} folio-src={src} -->"
            if blocked:
                tally["indented"] += 1
                return marker
            tally[src] += 1
            return f'<span id="{anchor_id(folio, seq)}"></span> {marker}'

        out.append(MARKER.sub(repl, line))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", action="append", default=[], metavar="STEM")
    ap.add_argument("--write", action="store_true", help="apply; otherwise dry run")
    args = ap.parse_args()

    if not os.path.exists(OFFSETS):
        sys.exit(f"missing {OFFSETS}: run tools/measure_folio_offset.py --all --tsv first")
    runs, pages = load_runs(OFFSETS)

    files = ([os.path.join(HERE, "jons", s + ".md") for s in args.only]
             if args.only else sorted(glob.glob(os.path.join(HERE, "jons", "*.md"))))
    tally, touched = collections.Counter(), 0
    for path in files:
        stem = os.path.basename(path)[:-3]
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        new = process(text, folio_map(stem, runs, pages), tally)
        if new != text:
            touched += 1
            if args.write:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(new)

    total = sum(tally[k] for k in
                ("printed", "run", "extent", "unkeyed", "already", "indented"))
    print(f"{'wrote' if args.write else 'would write'} anchors in {touched} file(s)")
    print(f"  markers seen        {total}")
    print(f"    folio-src=printed {tally['printed']}")
    print(f"    folio-src=run     {tally['run']}")
    print(f"    folio-src=extent  {tally['extent']}   (#502: no page was read)")
    print(f"    folio-src=heading {tally['heading']}   (the index's entries "
          "against this file's own boundaries; no page was read)")
    print(f"    no measurement    {tally['unkeyed']}   (left untouched)")
    print(f"    folio but no span {tally['indented']}   (indented: kramdown would make it a code block)")
    print(f"    already keyed     {tally['already']}")
    if not args.write:
        print("  dry run: pass --write to apply")


if __name__ == "__main__":
    main()
