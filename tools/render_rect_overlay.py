#!/usr/bin/env python3
"""Draw every marker's `rect=` on the page it names, so a box can be looked at.

Until this existed **no rect in this corpus was checkable by eye at all**, and
that is how 493 verdicts came to rest on coordinates nobody had seen. A rect is
four numbers in a comment; a box drawn round the wrong word is obvious in a
second.

    ONS_ARCHIVE_DIR=... tools/render_rect_overlay.py ONS_163 --page 0
    ONS_ARCHIVE_DIR=... tools/render_rect_overlay.py ONS_163 --all
    ONS_ARCHIVE_DIR=... tools/render_rect_overlay.py ONS_171 --page 3 --kind glyph-ok

It writes a PNG per page and prints a key -- box number, marker kind, subject,
Markdown line -- so the picture and the file can be read against each other
without opening the Markdown.

## Why it draws on the page rather than on the page's own pixels

`garble_tiles.Scan.native()` cuts a scanned page's embedded image and hands
back the mapping from PDF points to its pixels. Cropping that is the right
thing for a tile, and the wrong thing here: the mapping is where a fault can
hide. `page.draw_rect` puts the box in PDF coordinates on the page itself, and
`get_pixmap` then renders page and box through the same transform, so a box
that sits a printed line above its word **shows that way** instead of being
quietly corrected. That is the whole point: #448 was a cutter whose crops were a
line low and whose own output looked fine, and #417 measures nine drifted boxes
in seventy-one. An overlay that compensated for drift could not report drift.

Nothing is written back to the PDF. The document is opened, drawn on in memory
and closed.

## What it cannot tell you

That a box is round the right *word* -- only that it is round a word. The
subject in the key is the marker's own claim, and reading it off the picture is
a human's job, or `tools/check_rect_band.py`'s. A rect whose marker names a
class rather than a token (`glyph-ok WELD`) carries no box at all and so does
not appear; `tools/verdict_rects.py scan` is what counts those.
"""
import argparse
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import verdict_rects as vr                                      # noqa: E402

EXIT_FINDINGS = 1
EXIT_CANNOT = 2

# A colour per kind, so a page carrying several kinds reads at a glance.
# RGB in PyMuPDF's 0..1 floats.
COLOURS = {
    "glyph-ok": (0.85, 0.10, 0.10),
    "source-typo": (0.90, 0.45, 0.00),
    "head-ok": (0.10, 0.35, 0.85),
    "boundary-ok": (0.55, 0.10, 0.70),
    "script-ok": (0.00, 0.55, 0.25),
    "script-guess": (0.30, 0.65, 0.10),
    "script-unchecked": (0.45, 0.45, 0.45),
    "script-deferred": (0.45, 0.45, 0.45),
    "script-removed": (0.10, 0.10, 0.10),
    "figure": (0.20, 0.60, 0.70),
    "table": (0.20, 0.60, 0.70),
}
DEFAULT = (0.0, 0.0, 0.0)
PAD = 1.0               # points of air round the box, so the ink is not hidden
WIDTH = 0.8             # the box's stroke, in points
LABEL_PT = 7            # the box number's type size


def boxed(text, kinds=None):
    """Every marker carrying both a page and a rect, grouped by page."""
    out = {}
    for mk in vr.markers(text):
        if mk.rect is None or mk.page is None:
            continue
        if kinds and mk.kind not in kinds:
            continue
        out.setdefault(mk.page, []).append(mk)
    return out


def draw(doc, page_no, marks, dpi):
    """A rendered page with each mark's box and number on it."""
    import pymupdf
    page = doc[page_no]
    for n, mk in enumerate(marks, 1):
        x0, y0, x1, y1 = mk.rect
        colour = COLOURS.get(mk.kind, DEFAULT)
        page.draw_rect(pymupdf.Rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD),
                       color=colour, width=WIDTH)
        # Above the box where there is room, below it at the top of the page.
        at = pymupdf.Point(x0 - PAD, y0 - PAD - 1.5)
        if at.y < LABEL_PT:
            at = pymupdf.Point(x0 - PAD, y1 + PAD + LABEL_PT)
        page.insert_text(at, str(n), fontsize=LABEL_PT, color=colour)
    return page.get_pixmap(dpi=dpi)


def key(page_no, marks):
    yield f"p{page_no}: {len(marks)} box(es)"
    for n, mk in enumerate(marks, 1):
        rect = ",".join(f"{v:.0f}" for v in mk.rect)
        yield f"  {n:>3} {mk.kind:<16} md {mk.line:<5} {rect:<22} {mk.subject}"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", help="a corpus stem, e.g. ONS_163")
    ap.add_argument("--page", type=int, action="append", dest="pages",
                    help="a 0-based page; repeat for several")
    ap.add_argument("--all", action="store_true", help="every page with a box")
    ap.add_argument("--kind", action="append", dest="kinds",
                    help="only this marker kind; repeat for several")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--out-dir", default=None,
                    help="where the PNGs go (default a directory in the "
                         "system temp, named)")
    args = ap.parse_args(argv)
    if not args.pages and not args.all:
        ap.error("name a --page, or pass --all")

    import mdpath
    import garble_tiles as gt
    import pymupdf

    stem = pathlib.Path(args.stem).stem
    path = mdpath.resolve(stem)
    if not path.is_file():
        print(f"no Markdown at {path}", file=sys.stderr)
        return EXIT_CANNOT
    pdf = gt.PDF_DIR / f"{stem}.pdf"
    if not pdf.is_file():
        print(f"no scan for {stem}: {pdf}; set ONS_ARCHIVE_DIR", file=sys.stderr)
        return EXIT_CANNOT

    by_page = boxed(path.read_text(encoding="utf-8"), args.kinds)
    if not by_page:
        print(f"{stem}: no marker carries both a page and a rect")
        return 0
    want = sorted(by_page) if args.all else sorted(set(args.pages))
    out_dir = pathlib.Path(args.out_dir or
                           pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
                           / "ons-rect-overlay")
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(pdf)
    try:
        for page_no in want:
            marks = by_page.get(page_no, [])
            if not marks:
                print(f"p{page_no}: no box", file=sys.stderr)
                continue
            if page_no >= doc.page_count:
                print(f"p{page_no}: past the end of a {doc.page_count}-page "
                      f"PDF", file=sys.stderr)
                return EXIT_FINDINGS
            pix = draw(doc, page_no, marks, args.dpi)
            png = out_dir / f"{stem}-p{page_no}.png"
            pix.save(png)
            for row in key(page_no, marks):
                print(row)
            print(f"  -> {png}")
    finally:
        doc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
