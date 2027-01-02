#!/usr/bin/env python3
"""What a born-digital PDF still holds as an image, and how those images sit.

`extract_figures.py` rasterises: every crop is a 300 dpi greyscale render of
the page at the marker's rect. For a scan that is the only record there is --
the page image *is* the figure. A born-digital issue is different in kind.
The publisher's own raster is still inside the PDF, with the placement
rectangle the page drew it at, so "render the page or copy the stream" is a
measurement rather than a preference, and this is the program that takes it.

Measured over the 63 files `docs/pdf-sources.tsv` classes `digital`
(2027-01-01), four things decide it:

* **Resolution.** Pixels across over the placement width in points. 60 of 62
  usable files come out under 300 dpi and 40 under 200, with a house median
  of **150** that does not drift across the run. So the present pipeline
  interpolates nearly every born-digital figure to twice its real size and
  then re-encodes a JPEG that was lossy already.
* **Colour.** Decoded, not read off the colourspace tag, because a grey
  picture in an RGB space is still grey. It is a *late-volume* property, not
  a born-digital one: a mean of 0.7 coloured images in ten for ONS_186-209
  and 4.2 for ONS_230-249.
* **Full-page placements.** A raster covering most of the sheet is a scanned
  page wearing a text layer, not a figure. Twenty files have none; seven have
  them on more than a quarter of their pages, and ONS_239 has more of them
  than it has pages.
* **How the placements relate.** This is the one that was not expected. A
  first pass counted any two placements within a point of each other as
  "tiling", on the guess that a touching pair meant one photograph cut into
  strips -- the thing that would force a stitcher. Looked at by hand, none of
  them is that. Three different relations were being counted as one, and
  `geometry` separates them:

      dup      the same rectangle drawn twice, to within `EPS`. One figure,
               and a naive extractor writes the crop twice.
      abut     a shared edge with no area in common: a coin's obverse and
               reverse set flush, or one figure resting on another. These
               want *grouping* into one figure -- the inverse of stitching.
      overlap  real partial overlap of two different rectangles, and the only
               case not recoverable rectangle by rectangle. 196 pairs in the
               whole set, in 20 files.

  Over the 61 workable files, 18,172 placements resolve to 10,884 figures
  once duplicates and abutting neighbours are merged.

Two files hold no figure to pull out at all, because the picture is the
arrangement and no single XObject is any part of it: **ONS_220**, 109,866
image references on 48 pages, and **ONS_230**, 40,551 placements resolving to
294 groups. `GLUT` is the guard that reports them instead of grinding through
them -- the first run of this spent nineteen minutes inside ONS_220 before it
was killed. Anything that walks these PDFs needs the same guard.

    probe_embedded_images.py read     <STEM>...   # images, dpi, colour, full-page
    probe_embedded_images.py geometry <STEM>...   # how the placements relate

Both print one JSON object per line. `read` decodes images and is slow --
about half an hour for the set; `geometry` is rectangles only and is not.
Needs PyMuPDF, Pillow and numpy, and reads PDFs from `$ONS_ARCHIVE_DIR`.
"""
import argparse
import io
import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import extract_figures as ef  # noqa: E402

COLOUR = 8.0        # mean per-pixel RGB spread above which a picture is coloured
FULL = 0.60         # share of the sheet a "full page" placement covers
SAMPLE = 10         # images decoded per file for the colour reading
GLUT = 4000         # image references above which the file is built from fragments
EPS = 0.5           # points, the slack two placements are compared with


# ---------------------------------------------------------------- pure parts

def dpi(px, x0, x1):
    """Effective resolution of a raster `px` pixels across, placed x0..x1 pt."""
    w = x1 - x0
    return px / w * 72 if w > 1 else None


def is_full(rect, page, frac=FULL):
    """Is this placement a scanned page rather than a figure?"""
    (x0, y0, x1, y1), (pw, ph) = rect, page
    return (x1 - x0) * (y1 - y0) > frac * pw * ph


def is_colour(spread, threshold=COLOUR):
    """Mean per-pixel RGB spread says coloured, not grey in an RGB space."""
    return spread > threshold


def relate(p, q, eps=EPS):
    """How two placements sit: dup, overlap, abut, or None for apart.

    The order matters. An identical pair is a duplicate *before* it is an
    overlap, or every duplicate is counted as the hard case; and a pair that
    shares only an edge is an abutment, not an overlap, because there is no
    area in common to divide between them.
    """
    ox = min(p[2], q[2]) - max(p[0], q[0])
    oy = min(p[3], q[3]) - max(p[1], q[1])
    if ox < -eps or oy < -eps:
        return None
    if all(abs(p[k] - q[k]) <= eps for k in range(4)):
        return "dup"
    if ox > eps and oy > eps:
        return "overlap"
    return "abut"


def group(rects, eps=EPS):
    """Placements merged into figures: anything that touches is one picture.

    Returns (n_groups, counts) where counts tallies the relations found.
    """
    parent = list(range(len(rects)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    counts = {"dup": 0, "abut": 0, "overlap": 0}
    for a in range(len(rects)):
        for b in range(a + 1, len(rects)):
            kind = relate(rects[a], rects[b], eps)
            if kind is None:
                continue
            counts[kind] += 1
            parent[find(a)] = find(b)
    return len({find(a) for a in range(len(rects))}), counts


# ------------------------------------------------------------- the PDF parts

def placements(doc, page):
    """Every raster drawn on `page`, as (xref, pixel width, height, rect)."""
    out = []
    for x in doc[page].get_images(full=True):
        xref = x[0]
        try:
            info = doc.extract_image(xref)
        except Exception:
            continue
        for r in doc[page].get_image_rects(xref):
            out.append((xref, info["width"], info["height"],
                        (r.x0, r.y0, r.x1, r.y1), len(info["image"])))
    return out


def refs(doc):
    return sum(len(doc[i].get_images(full=True)) for i in range(doc.page_count))


def read(stem):
    from PIL import Image
    import numpy as np

    doc = ef.open_pdf(stem)
    n = refs(doc)
    if n > GLUT:
        return dict(stem=stem, pages=doc.page_count, refs=n, glut=True)

    per, dpis, full, nbytes, seen = [], [], 0, 0, set()
    for i in range(doc.page_count):
        pr = doc[i].rect
        for xref, w, h, rect, nb in placements(doc, i):
            per.append((i, xref, rect))
            d = dpi(w, rect[0], rect[2])
            if d:
                dpis.append(d)
            if is_full(rect, (pr.width, pr.height)):
                full += 1
            if xref not in seen:
                seen.add(xref)
                nbytes += nb
    if not per:
        return dict(stem=stem, pages=doc.page_count, images=0, placed=0)

    step = max(1, len(per) // SAMPLE)
    spreads = []
    for k in range(0, len(per), step):
        if len(spreads) >= SAMPLE:
            break
        try:
            raw = doc.extract_image(per[k][1])["image"]
            a = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype("int16")
            spreads.append(float((a.max(2) - a.min(2)).mean()))
        except Exception:
            pass
    return dict(stem=stem, pages=doc.page_count, images=len(seen), placed=len(per),
                dpi_med=round(statistics.median(dpis)) if dpis else None,
                dpi_min=round(min(dpis)) if dpis else None,
                dpi_max=round(max(dpis)) if dpis else None,
                kib=round(nbytes / 1024), fullpage=full,
                colour=sum(1 for s in spreads if is_colour(s)), sampled=len(spreads),
                spread_med=round(statistics.median(spreads), 1) if spreads else None)


def geometry(stem):
    doc = ef.open_pdf(stem)
    n = refs(doc)
    if n > GLUT:
        return dict(stem=stem, pages=doc.page_count, refs=n, glut=True)
    placed = groups = 0
    tot = {"dup": 0, "abut": 0, "overlap": 0}
    for i in range(doc.page_count):
        rs = [p[3] for p in placements(doc, i)]
        placed += len(rs)
        g, c = group(rs)
        groups += g
        for k in tot:
            tot[k] += c[k]
    return dict(stem=stem, pages=doc.page_count, placed=placed, groups=groups, **tot)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("read", "geometry"))
    ap.add_argument("stems", nargs="+")
    a = ap.parse_args()
    fn = read if a.mode == "read" else geometry
    bad = 0
    for stem in a.stems:
        try:
            row = fn(stem)
        except Exception as e:                      # a missing or broken PDF
            row, bad = dict(stem=stem, error=str(e)[:120]), bad + 1
        print(json.dumps(row), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
