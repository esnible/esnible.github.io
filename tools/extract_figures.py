#!/usr/bin/env python3
"""Cut each `<!-- figure -->` marker's illustration out of the scan and put it
back into the Markdown as an image.

`scripts/build.sh` ran `pdfmd` with no image handling at all -- the comment at
the top of it says "Markdown without images" -- so every drawing, plate and map
in the corpus survives only as a marker saying one was there. This turns the
markers back into pictures.

    tools/extract_figures.py measure  IS_001 [--windows F] # propose the missing rects
    tools/extract_figures.py refit    IS_001 [--bands F]   # pull the rects onto the ink
    tools/extract_figures.py rects    IS_001 --from F      # splice them into the markers
    tools/extract_figures.py extract  IS_001               # write the .jpg files
    tools/extract_figures.py sheet    IS_001 --out F.png   # one page to review them on
    tools/extract_figures.py link     IS_001               # put ![](...) in the Markdown

Run them in that order. `measure`, `refit` and `rects` are needed only while
a file's rects are still being settled; once they are, `extract`, `sheet` and
`link` are the whole job and none of them touches a rect.

`measure` and `refit` both write the `rects` input format, so either can be
edited down to the proposals that were reviewed and accepted.

## Why `refit` needs the row bands, in a catalogue

`refit` keeps a connected blob when enough of it already lies inside the
rect. That cannot pull a rect off the row beneath it: a rect already too deep
holds the intruder *whole*, so the share test counts it as part of the figure
and the rect never comes back. `--bands` supplies the one fact the pixels
cannot -- where each table row ends -- and the window is clipped to the band
the rect's middle falls in, so a figure may be as tall as its row and no
taller. Write the bands under `docs/figure-windows/<STEM>.bands.tsv`.

`--skip` is for a figure whose own drawing *is* a long thin frame: a map or a
bordered plate. The rule mask removes exactly that frame, and `refit` would
then crop the figure down to its contents.

## Why `refit` cuts a faint outer circle

`Scan.blob` dilates by 9 px -- about a point at 300 dpi -- which is enough to
join the separate strokes of one symbol and deliberately not enough to reach
the next cell. `cmd_refit` then keeps the anchor component and whatever
overlaps it. Between them those two rules discard an element that is drawn
separately, lightly, and more than a point clear of the rest: the pencilled
circle outside a coin's dotted border, a sketched frame, a shadow line. The
rect comes back a few points inside the drawing -- measured at 4.0 and 2.3
points on IS_002's two double rupees -- which is invisible on a contact sheet
and reads at full size as a flat chord cut across a curve.

The threshold is not the cause and is the wrong thing to reach for: on that
plate the masked page and the raw `< 160` page agree on every figure's extent
to a tenth of a point. The remedy is to measure the ink extent inside a
window bounded by the figure's own row and hand-set the rect in
`<STEM>.fixed.tsv`. Set it to the extent itself and add no air: `crop` already
lays MARGIN points of white round every cut.

## Why JPEG, and why 300 dpi

Every page of a scanned ONS PDF is one embedded JPEG, and in the files
measured so far it is at exactly 300 dpi -- `IS_001` page 0 is 2492 px across
a 598.08 pt page, which is 300.0 to the tenth. So `get_pixmap(dpi=300)` is a
pixel-exact cut, not a resample, and asking for more than 300 invents detail
the scan never had.

The output is greyscale JPEG because **the source is already lossy JPEG**.
PNG is the right format for synthetic line art -- flat white, hard edges, few
levels -- and these are not that: they are scans, carrying scanner noise and
the original encoder's ringing in every pixel. Measured on five figures from
`IS_001`, PNG came to about three times the size of JPEG q85 and preserved
nothing but those artifacts. The pages are stored as DeviceRGB even though
the content is grey, so the conversion is free size as well.

## Why a rect is not simply believed

A `rect=` in this corpus was recorded to say *a figure is here*, which is a
weaker claim than *this is where to cut*. `docs/ocr-conventions.md` puts it as
"a rect is not an oracle". Two kinds are mixed in the files: ones a script
measured from ink, which are tight, and ones a person estimated, which have
round numbers and tend to take in the top of the caption line below. Nothing
here can tell them apart, so `sheet` exists: it lays every crop out on one
page with its name on it, and a box round the wrong thing is obvious at a
glance. Review the sheet before `link`.
"""

import argparse
import bisect
import io
import os
import pathlib
import re
import sys

import fitz
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
MD_DIR = REPO_ROOT / "jons"
FIG_DIR = REPO_ROOT / "assets" / "figures"
PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR",
                   "~/personal/src/ons-website/static/archive")).expanduser()

DPI = 300
SCALE = DPI / 72.0
MAX_PX = 1600          # longest side of a stored figure
QUALITY = 85
MARGIN = 2.0           # points of white added around a cut figure

# The marker, and the placeholder that stands in the rendered page for it.
# Only `figure` is handled: `script-*` and `table-*` mark text and tables,
# which are somebody else's job, and `figure-unchecked` is a breadcrumb
# rather than a claim that a figure is at a known place.
# The `(?!>)` is load-bearing. Without it the optional description group
# backtracks past this marker's own `-->` and runs on to the next marker's,
# swallowing the cells between them: on IS_001 that found 77 markers where
# there are 131, and silently renumbered every page.
MARKER_RE = re.compile(
    r"<!--\s*figure\s+page=(\d+)(?:\s+rect=([0-9.,+-]+))?"
    r"(?:\s*--(?!>)\s*(.*?))?\s*-->")
PLACEHOLDER = "*[figure]*"
# What `link` writes, so that it can find its own work and redo it.
IMAGE_RE = re.compile(
    r"!\[[^\]]*\]\(/assets/figures/[^)]*\)\{:\s*\.figure[^}]*\}(?=\s*$)")
# A word box is erased from the ink mask only if it is typewriter-sized and
# spelled like a word, so that a word the OCR hallucinated over a drawing does
# not eat the drawing.
WORDISH = re.compile(r"^[A-Za-z0-9.,;:()\-'\"&/?]+$")
# ...and only if the ink inside the box is thin enough to be type. The OCR
# reads the coin symbols as words too -- on IS_001 page 6 the three bold ovals
# of coin 20 are recorded as `(JUU`, which is wordish and typewriter-high, and
# erasing it left the screen with no ink to measure. Over pages 5-7 of that
# file the misread drawings run from 0.29 ink upwards and ordinary type sits
# at 0.20 or below; the only real word above the line is a display heading,
# which no figure window contains.
INK_TEXT_MAX = 0.26


# --------------------------------------------------------------------------
# reading the Markdown

class Marker:
    __slots__ = ("page", "idx", "line", "cell", "rect", "desc", "start", "end")

    def __init__(self, page, idx, line, cell, rect, desc, start, end):
        self.page, self.idx, self.line, self.cell = page, idx, line, cell
        self.rect, self.desc = rect, desc
        self.start, self.end = start, end

    @property
    def name(self):
        """`p06-04`: the page the marker names, then the marker's place among
        the markers on that page, counting every one of them whether it has a
        rect or not. Counting only the ones that do would renumber a page's
        files the day a missing rect was supplied."""
        return f"p{self.page:02d}-{self.idx:02d}"

    @property
    def stored(self):
        return f"{self.name}.jpg"


def read_markers(stem):
    md = (MD_DIR / f"{stem}.md").read_text()
    offs, o = [], 0
    for ln in md.split("\n"):
        offs.append(o)
        o += len(ln) + 1
    lines = md.split("\n")
    marks, perpage = [], {}
    for m in MARKER_RE.finditer(md):
        page = int(m.group(1))
        idx = perpage.get(page, 0) + 1
        perpage[page] = idx
        li = bisect.bisect_right(offs, m.start()) - 1
        cell = lines[li][:m.start() - offs[li]].count("|")
        rect = tuple(float(v) for v in m.group(2).split(",")) if m.group(2) else None
        marks.append(Marker(page, idx, li, cell, rect,
                            (m.group(3) or "").strip(), m.start(), m.end()))
    return md, marks


def open_pdf(stem):
    path = PDF_DIR / f"{stem}.pdf"
    if not path.exists():
        sys.exit(f"no scan at {path} -- set ONS_ARCHIVE_DIR")
    return fitz.open(path)


# --------------------------------------------------------------------------
# finding ink

RULE_LEN = 50.0        # points: shorter than this is not a ruled line
RULE_THICK = 10        # pixels: wider than this is a drawing, not a rule
                       # (counted after the drift dilation widens the run)


def rules(a):
    """The ruled lines in an ink mask: long, thin, straight runs.

    A table rule has to go, because the blob finder treats it as ink. One
    column separator welds every cell of a window into a single component,
    and a rule a point outside a cell's drawing lands in the rect and then
    in the published figure as a black bar down its edge.

    Two earlier tests were not enough. Masking any column dark over 45% of
    the **page** catches the frame of a full-page plate and little else: a
    rule between two catalogue cells spans one band of the table, nowhere
    near half the sheet. Probing for a long run straight down one column
    then missed them too, and for a reason particular to scans -- a ruled
    line on a scanned page is not axis-aligned. It drifts a pixel or two
    sideways over its length and breaks where the threshold clips it, so a
    rule 104 points long held no vertical run even 50 points long.

    So the run is allowed to wander: close the small vertical breaks, widen
    by a pixel or two to let a drifting line answer as one column, and only
    then ask for a run of `RULE_LEN`. What comes back is intersected with
    the real ink, so only pixels that were actually dark are masked. The
    thinness test rejects anything wider than a rule -- a drawn stroke in
    this corpus is not both this long and this thin."""
    out = np.zeros(a.shape, bool)
    n = int(RULE_LEN * SCALE)
    for along, across in ((0, 1), (1, 0)):
        gap = [1, 1]; gap[along] = 7            # close breaks along the run
        drift = [1, 1]; drift[across] = 3       # let it wander across
        run = [1, 1]; run[along] = n
        wide = [1, 1]; wide[across] = RULE_THICK
        work = ndimage.binary_closing(a, np.ones(gap, bool))
        work = ndimage.binary_dilation(work, np.ones(drift, bool))
        long_ = ndimage.binary_opening(work, np.ones(run, bool))
        if not long_.any():
            continue
        thick = ndimage.binary_opening(long_, np.ones(wide, bool))
        out |= (long_ & ~thick) & a
    return out


class Scan:
    """The pages of one PDF as ink masks, with the text and the rules removed.

    Both are what a plain threshold mistakes for a drawing. The words come
    from the PDF's own OCR text layer, which carries a box per word. The rules
    go as whole dark columns and rows: left in, one column separator welds
    every cell in a window into a single connected component, and the blob
    finder then returns the whole window."""

    def __init__(self, doc):
        self.doc = doc
        self._cache = {}

    def ink(self, page):
        if page in self._cache:
            return self._cache[page]
        pg = self.doc[page]
        pix = pg.get_pixmap(dpi=DPI, colorspace=fitz.csGRAY)
        a = (np.frombuffer(pix.samples, np.uint8)
             .reshape(pix.height, pix.width) < 160).copy()
        for x0, y0, x1, y1, word, *_ in pg.get_text("words"):
            if not (7.0 <= (y1 - y0) <= 20.0 and WORDISH.match(word)):
                continue
            box = (slice(max(0, int(y0 * SCALE)), int(y1 * SCALE) + 1),
                   slice(max(0, int(x0 * SCALE)), int(x1 * SCALE) + 1))
            if a[box].size and a[box].mean() < INK_TEXT_MAX:
                a[box] = False
        a &= ~rules(a)
        self._cache[page] = a
        return a

    def blob(self, page, window, whole=False, min_px=40):
        """The drawing inside `window` (PDF points), as a tight rect.

        `whole=False` returns the component with the most ink plus whatever
        touches it -- the right answer when the window is a guess, because a
        cell often holds the word "bold" beside its drawing and a window
        stretched to a tall neighbour reaches into the next row. `whole=True`
        unions every component, which is what a hand-drawn window wants: the
        person drawing it has already said what is inside."""
        x0, y0, x1, y1 = window
        a = self.ink(page)
        px0, py0 = max(0, int(x0 * SCALE)), max(0, int(y0 * SCALE))
        px1 = min(a.shape[1], int(x1 * SCALE))
        py1 = min(a.shape[0], int(y1 * SCALE))
        if px1 <= px0 or py1 <= py0:
            return None
        sub = a[py0:py1, px0:px1]
        if not sub.any():
            return None
        # 9 px at 300 dpi is about a point: enough to join the separate
        # strokes of one symbol, not enough to reach the next cell.
        grown = ndimage.binary_dilation(sub, np.ones((9, 9), bool))
        lab, n = ndimage.label(grown)
        if not n:
            return None
        cand = [s for s in ndimage.find_objects(lab)
                if s is not None and sub[s].sum() >= min_px]
        if not cand:
            return None
        if whole:
            r0 = min(s[0].start for s in cand)
            r1 = max(s[0].stop for s in cand)
            c0 = min(s[1].start for s in cand)
            c1 = max(s[1].stop for s in cand)
        else:
            best = max(cand, key=lambda s: sub[s].sum())
            r0, r1 = best[0].start, best[0].stop
            c0, c1 = best[1].start, best[1].stop
            for s in cand:
                if (s[0].start < r1 and s[0].stop > r0
                        and s[1].start < c1 and s[1].stop > c0):
                    r0, r1 = min(r0, s[0].start), max(r1, s[0].stop)
                    c0, c1 = min(c0, s[1].start), max(c1, s[1].stop)
        # undo the dilation's 4 px halo, back to the ink's own extent
        r0, r1, c0, c1 = r0 + 4, r1 - 4, c0 + 4, c1 - 4
        return ((px0 + c0) / SCALE, (py0 + r0) / SCALE,
                (px0 + c1) / SCALE, (py0 + r1) / SCALE)


def crop(doc, page, rect, margin=0.0):
    """The rect's pixels at 300 dpi, inside a white border of `margin` points.

    The border is **added**, not cut from the page. Taking it off the scan
    instead looks like the same thing and is not: a rect is measured to the
    ink, and in a catalogue table the nearest thing a few points outside it
    is the ruled line between two cells. Cutting wide puts that rule in the
    picture -- a black bar down the edge of a coin symbol, in dozens of
    cells at once. Padding gives the figure the same room and can bring in
    nothing that was not already in the rect.

    `extract` and `sheet` pass the same margin, so what is reviewed is what
    is stored."""
    pix = doc[page].get_pixmap(dpi=DPI, clip=fitz.Rect(*rect),
                               colorspace=fitz.csGRAY)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    if margin:
        img = ImageOps.expand(img, border=round(margin * SCALE), fill=255)
    return img


# --------------------------------------------------------------------------
# refit

def load_bands(path):
    """Per-page row bands: `page<TAB>y0,y1`, one line per table row.

    A catalogue row is the bound a rect must not cross, and the page cannot
    be asked for it. Projecting the ink and cutting at the blank lines works
    on a ruled table and not on this one: IS_001's author did not keep to a
    strict grid, and on page 6 the drawings of coins 16, 17 and 18 touch, so
    the projection returns the three of them as one band 128 points deep.
    The row numbers printed down the left would settle it, but the OCR read
    only eight of the eighteen in the file.

    So the bands are read off the page by eye, once per page, and written
    here. Ten lines for page 6 bound every figure in it."""
    out = {}
    if not path:
        return out
    for ln in pathlib.Path(path).read_text().split("\n"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        page, nums = ln.split("\t")
        y0, y1 = (float(v) for v in nums.split(","))
        out.setdefault(int(page), []).append((y0, y1))
    return out


def band_of(bands, page, rect):
    """The row band holding this rect's middle, if any."""
    mid = (rect[1] + rect[3]) / 2
    for y0, y1 in bands.get(page, ()):
        if y0 <= mid <= y1:
            return y0, y1
    return None


def cmd_refit(args):
    """Pull every rect back onto its own drawing.

    Two faults show up on a contact sheet and neither is visible in the
    numbers. A rect can **cut** its drawing -- IS_001's coin 6 carries two
    marks whose rects stop three points above the bottom of the symbol -- and
    a rect can **reach** past it into the row beneath, so a catalogue cell
    shows its own mark with a slice of the next one under it.

    The same test settles both. Look in the rect grown by `--pad`, take the
    ink components there, and keep the ones that are mostly inside the rect
    as it stands. A drawing the rect cuts is still mostly inside, so it is
    kept and the rect grows to hold all of it. The top of the symbol below is
    mostly outside, so it is dropped and the rect shrinks off it. Neither
    judgement needs to know which fault it is looking at.

    What it cannot do is find something the rect never had: the numerals and
    leader lines around a coin sketch sit clear of the drawing, and a rect
    drawn tight around the sketch leaves them wholly outside, where this
    reads them as a neighbour. Those want a hand window, same as before."""
    stem = args.stem
    _, marks = read_markers(stem)
    scan = Scan(open_pdf(stem))
    bands = load_bands(args.bands)
    skip = set(filter(None, (args.skip or "").split(",")))
    print("# name\tpage\tline\trect\tsource")
    grew = shrank = still = 0
    for mk in marks:
        if not mk.rect or mk.name in skip:
            continue
        x0, y0, x1, y1 = mk.rect
        band = band_of(bands, mk.page, mk.rect)
        p = args.pad
        a = scan.ink(mk.page)
        wx0, wy0 = max(0, int((x0 - p) * SCALE)), max(0, int((y0 - p) * SCALE))
        wx1 = min(a.shape[1], int((x1 + p) * SCALE))
        wy1 = min(a.shape[0], int((y1 + p) * SCALE))
        if band:
            # A figure may be as tall as its row and no taller. Clamping the
            # window is what stops a rect that is already too deep from
            # keeping the top of the drawing below it: that intruder sits
            # wholly inside such a rect, so the share test calls it part of
            # the figure and the rect never comes back.
            wy0 = max(wy0, int(band[0] * SCALE))
            wy1 = min(wy1, int(band[1] * SCALE))
            if wy1 <= wy0:
                continue
        sub = a[wy0:wy1, wx0:wx1]
        if not sub.any():
            continue
        # the original rect, in this window's pixels
        ir0, ir1 = int(y0 * SCALE) - wy0, int(y1 * SCALE) - wy0
        ic0, ic1 = int(x0 * SCALE) - wx0, int(x1 * SCALE) - wx0
        inside = np.zeros(sub.shape, bool)
        inside[max(0, ir0):ir1, max(0, ic0):ic1] = True
        lab, n = ndimage.label(ndimage.binary_dilation(sub, np.ones((9, 9), bool)))
        cand = []
        for s_ in ndimage.find_objects(lab):
            if s_ is None:
                continue
            tot = sub[s_].sum()
            if tot < 40:
                continue
            cand.append((s_, tot, (sub[s_] & inside[s_]).sum()))
        if not cand:
            continue
        # Always keep the component holding most of the ink that is already
        # inside the rect. Without an anchor a figure can come back as a
        # sliver: the pad lets a dense table's neighbours merge into one
        # component that is then mostly outside and dropped, and whatever
        # scrap is left decides the rect. IS_001's coin 14 mark 5 collapsed
        # to five per cent of itself that way.
        anchor = max(cand, key=lambda c: c[2])
        if not anchor[2]:
            continue
        keep = [anchor[0]] + [c[0] for c in cand
                              if c is not anchor and c[2] >= args.share * c[1]]
        # undo the dilation's 4 px halo, back to the ink's own extent
        r0 = min(s_[0].start for s_ in keep) + 4
        r1 = max(s_[0].stop for s_ in keep) - 4
        c0 = min(s_[1].start for s_ in keep) + 4
        c1 = max(s_[1].stop for s_ in keep) - 4
        new = ((wx0 + c0) / SCALE, (wy0 + r0) / SCALE,
               (wx0 + c1) / SCALE, (wy0 + r1) / SCALE)
        delta = max(abs(a - b) for a, b in zip(new, mk.rect))
        if delta < args.tol:
            still += 1
            continue
        area = ((new[2] - new[0]) * (new[3] - new[1])
                / max(1e-6, (x1 - x0) * (y1 - y0)))
        if area < args.floor:
            # Too big a loss to take on an automatic reading. These are the
            # cells holding several separate marks, where which of them
            # belong to this marker is a question about the catalogue and
            # not about ink. Reported, not proposed.
            print(f"# {mk.name}\tline {mk.line + 1}: would shrink to "
                  f"{area:.0%} of its area -- look at it", file=sys.stderr)
            continue
        bigger = (new[0] < x0 or new[1] < y0 or new[2] > x1 or new[3] > y1)
        smaller = (new[0] > x0 or new[1] > y0 or new[2] < x1 or new[3] < y1)
        how = ("cut and reaching" if bigger and smaller
               else "cut" if bigger else "reaching")
        grew += bigger and not smaller
        shrank += smaller and not bigger
        nums = ",".join(f"{v:.1f}" for v in new)
        print(f"{mk.name}\t{mk.page}\t{mk.line + 1}\t{nums}\t{how} by "
              f"{delta:.1f}pt")
    print(f"# {still} rect(s) already fit within {args.tol}pt; "
          f"{grew} only cut, {shrank} only reaching, rest both",
          file=sys.stderr)


# --------------------------------------------------------------------------
# measure

def load_windows(path):
    out = {}
    if not path:
        return out
    for ln in pathlib.Path(path).read_text().split("\n"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        name, nums = ln.split("\t")
        out[name.strip()] = tuple(float(v) for v in nums.split(","))
    return out


def cmd_measure(args):
    stem = args.stem
    _, marks = read_markers(stem)
    scan = Scan(open_pdf(stem))
    windows = load_windows(args.windows)
    PAD_X = PAD_Y = 3.0

    # a column's x-range, from every row of the same table that has a rect there
    cols = {}
    for mk in marks:
        if mk.rect:
            cols.setdefault((mk.page, mk.cell), []).append((mk.rect[0], mk.rect[2]))
    by_line = {}
    for mk in marks:
        by_line.setdefault(mk.line, []).append(mk)

    print("# name\tpage\tline\trect\tsource")
    for mk in marks:
        # A marker that already has a rect is re-measured only when a window
        # is given for it by hand. That is the repair path for the rects a
        # person estimated: `sheet` shows one taking in the caption line below
        # its drawing, or the table rule beside it, and a window says where to
        # look instead. Without a window an existing rect is left exactly as
        # it is -- this never quietly moves a measurement somebody made.
        if mk.rect and mk.name not in windows:
            continue
        if mk.name in windows:
            rect, how = scan.blob(mk.page, windows[mk.name], whole=True), "hand window"
        else:
            sibs = [s for s in by_line[mk.line] if s.rect]
            if not sibs:
                print(f"# {mk.name}\tline {mk.line + 1}: no sibling with a rect on "
                      f"this line -- give it a window by hand", file=sys.stderr)
                continue
            ry0 = min(s.rect[1] for s in sibs) - PAD_Y
            ry1 = max(s.rect[3] for s in sibs) + PAD_Y
            span = cols.get((mk.page, mk.cell))
            if span:
                cx0 = min(a for a, _ in span) - PAD_X
                cx1 = max(b for _, b in span) + PAD_X
                how = f"column {mk.cell} over {len(span)} row(s)"
            else:
                prev = [s for s in sibs if s.cell < mk.cell]
                nxt = [s for s in sibs if s.cell > mk.cell]
                page_rect = scan.doc[mk.page].rect
                cx0 = max(s.rect[2] for s in prev) + 2 if prev else page_rect.x0
                cx1 = min(s.rect[0] for s in nxt) - 2 if nxt else page_rect.x1
                how = "between row neighbours"
            rect = scan.blob(mk.page, (cx0, ry0, cx1, ry1))
        if rect is None:
            print(f"# {mk.name}\tline {mk.line + 1}: no ink found -- give it a "
                  f"window by hand", file=sys.stderr)
            continue
        nums = ",".join(f"{v:.1f}" for v in rect)
        print(f"{mk.name}\t{mk.page}\t{mk.line + 1}\t{nums}\t{how}")


# --------------------------------------------------------------------------
# rects -- splice the measured values into the markers

def cmd_rects(args):
    stem = args.stem
    md, marks = read_markers(stem)
    want = {}
    for ln in pathlib.Path(getattr(args, "from")).read_text().split("\n"):
        if not ln.strip() or ln.startswith("#"):
            continue
        name, _page, _line, nums, *_ = ln.split("\t")
        want[name] = nums
    # Splice from the end, by offset, so earlier offsets stay valid and no
    # literal from the file is ever matched against -- a span can carry a
    # backslash, and re.sub would read it as a group reference.
    hits = [mk for mk in marks if mk.name in want]
    added = sum(1 for mk in hits if mk.rect is None)
    for mk in sorted(hits, key=lambda m: m.start, reverse=True):
        old = md[mk.start:mk.end]
        if mk.rect is None:
            new = old.replace(f"page={mk.page}",
                              f"page={mk.page} rect={want[mk.name]}", 1)
        else:
            new, n = re.subn(r"rect=[0-9.,+-]+", f"rect={want[mk.name]}", old, count=1)
            if not n:
                sys.exit(f"{mk.name}: has a rect but no rect= to replace")
        md = md[:mk.start] + new + md[mk.end:]
    (MD_DIR / f"{stem}.md").write_text(md)
    missing = [mk.name for mk in marks if mk.rect is None and mk.name not in want]
    print(f"{stem}: {added} rect(s) added, {len(hits) - added} re-measured"
          + (f", {len(missing)} marker(s) still without one: "
             + " ".join(missing) if missing else ""))


# --------------------------------------------------------------------------
# extract

def cmd_extract(args):
    stem = args.stem
    _, marks = read_markers(stem)
    doc = open_pdf(stem)
    out = FIG_DIR / stem
    out.mkdir(parents=True, exist_ok=True)
    kept, total, skipped = 0, 0, []
    for mk in marks:
        if not mk.rect:
            skipped.append(mk.name)
            continue
        # A rect is measured to the ink, so cutting on it exactly puts the
        # outermost stroke in the boundary pixel and the figure reads as
        # cropped even when it is whole. The margin is taken here rather
        # than added to the rect: the rect is the shared record of where
        # the figure is, and the screens read it.
        img = crop(doc, mk.page, mk.rect, args.margin)
        if max(img.size) > args.max_px:
            img.thumbnail((args.max_px, args.max_px), Image.LANCZOS)
        path = out / mk.stored
        img.save(path, "JPEG", quality=args.quality, optimize=True,
                 progressive=True)
        total += path.stat().st_size
        kept += 1
    # Anything left in the directory that no marker names is from an older
    # run -- a figure split into several, or one whose page gained a marker
    # before it and so renumbered the rest. Left behind they are served,
    # linked from nothing, and indistinguishable from current work.
    want = {mk.stored for mk in marks if mk.rect}
    stale = sorted(f for f in out.glob("*.jpg") if f.name not in want)
    for f in stale:
        f.unlink()
    print(f"{stem}: {kept} figure(s) -> {out.relative_to(REPO_ROOT)}, "
          f"{total / 1024:.0f} KiB, mean {total / kept / 1024:.1f} KiB"
          if kept else f"{stem}: nothing to extract")
    if stale:
        print(f"  {len(stale)} stale file(s) removed: "
              + " ".join(f.name for f in stale))
    if skipped:
        print(f"  {len(skipped)} marker(s) have no rect and were skipped: "
              + " ".join(skipped))


# --------------------------------------------------------------------------
# sheet

def cmd_sheet(args):
    stem = args.stem
    _, marks = read_markers(stem)
    doc = open_pdf(stem)
    have = [mk for mk in marks if mk.rect]
    if not have:
        sys.exit(f"{stem}: no marker carries a rect")
    cell, cols = args.cell, args.cols
    rows = (len(have) + cols - 1) // cols
    sheet = Image.new("L", (cols * cell, rows * cell), 255)
    draw = ImageDraw.Draw(sheet)
    for i, mk in enumerate(have):
        img = crop(doc, mk.page, mk.rect, args.margin)
        img.thumbnail((cell - 8, cell - 22), Image.LANCZOS)
        ox, oy = (i % cols) * cell, (i // cols) * cell
        sheet.paste(img, (ox + (cell - img.width) // 2,
                          oy + 18 + (cell - 22 - img.height) // 2))
        draw.text((ox + 5, oy + 4), mk.name, fill=0)
        draw.rectangle([ox, oy, ox + cell - 1, oy + cell - 1], outline=205)
    sheet.save(args.out)
    print(f"{stem}: {len(have)} crop(s) -> {args.out}")


# --------------------------------------------------------------------------
# link

def cmd_link(args):
    stem = args.stem
    md, marks = read_markers(stem)
    done, already, norect = 0, 0, 0
    for mk in sorted(marks, key=lambda m: m.start, reverse=True):
        if not mk.rect:
            norect += 1
            continue
        # The placeholder sits immediately before the marker. Find it by
        # offset rather than by matching its text anywhere in the line.
        head = md[:mk.start]
        at = head.rfind(PLACEHOLDER)
        if at >= 0 and not head[at + len(PLACEHOLDER):].strip():
            end = at + len(PLACEHOLDER)
        else:
            # Already linked. Rewrite it rather than leave it: a rect
            # re-measured after the first `link` leaves the stored width
            # describing the old crop, and the figure then renders at the
            # wrong size. Re-running this command is how that is repaired,
            # so it has to be safe to run twice.
            m = IMAGE_RE.search(head[-900:] if len(head) > 900 else head)
            if not m:
                already += 1
                continue
            base = len(head) - min(len(head), 900)
            at, end = base + m.start(), base + m.end()
            if head[end:].strip():
                already += 1
                continue
        src = f"/assets/figures/{stem}/{mk.stored}"
        # The marker's own description is the only alt text anybody has
        # written for this figure. Where there is none -- the table-cell
        # symbols, which is most of them -- the alt stays empty rather than
        # being invented here.
        alt = mk.desc.replace("]", "").replace("[", "") if mk.desc else ""
        # Shown at the size it is printed at. The crop is 300 dpi, so left to
        # itself the browser would lay out a 30 pt coin symbol four times too
        # wide and burst the catalogue's eleven columns. A CSS point is 1/72
        # in and a CSS pixel 1/96, so the printed width in pixels is the
        # rect's width in points times 4/3 -- and the extra pixels the file
        # still carries are what make it sharp on a high-density screen.
        width = max(1, round((mk.rect[2] - mk.rect[0]) * 4 / 3))
        md = (md[:at]
              + f'![{alt}]({src}){{: .figure width="{width}"}}'
              + md[end:])
        done += 1
    (MD_DIR / f"{stem}.md").write_text(md)
    print(f"{stem}: {done} placeholder(s) linked"
          + (f", {already} already linked" if already else "")
          + (f", {norect} skipped for want of a rect" if norect else ""))


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("measure", help="propose a rect for every marker without one")
    p.add_argument("stem")
    p.add_argument("--windows", help="TSV of hand-read search windows")
    p.set_defaults(fn=cmd_measure)

    p = sub.add_parser("refit", help="pull every rect back onto its drawing")
    p.add_argument("stem")
    p.add_argument("--pad", type=float, default=4.0,
                   help="points to look beyond the rect (default 4)")
    p.add_argument("--share", type=float, default=0.55,
                   help="fraction of a component that must already be inside "
                        "the rect for it to count as part of the figure")
    p.add_argument("--floor", type=float, default=0.6,
                   help="report rather than propose a shrink past this "
                        "fraction of the rect's area (default 0.6)")
    p.add_argument("--tol", type=float, default=1.5,
                   help="points of difference worth reporting (default 1.5)")
    p.add_argument("--bands", help="TSV of per-page table row bands")
    p.add_argument("--skip", help="comma-separated figure names to leave "
                                  "alone -- for a figure whose own drawing "
                                  "is a long thin frame, which the rule mask "
                                  "removes and this would then crop away")
    p.set_defaults(fn=cmd_refit)

    p = sub.add_parser("rects", help="splice measured rects into the markers")
    p.add_argument("stem")
    p.add_argument("--from", required=True, dest="from", help="output of `measure`")
    p.set_defaults(fn=cmd_rects)

    p = sub.add_parser("extract", help="write the .jpg files")
    p.add_argument("stem")
    p.add_argument("--max-px", type=int, default=MAX_PX, dest="max_px")
    p.add_argument("--margin", type=float, default=MARGIN,
                   help="points of white to leave around the rect (default 2)")
    p.add_argument("--quality", type=int, default=QUALITY)
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser("sheet", help="one page showing every crop")
    p.add_argument("stem")
    p.add_argument("--out", required=True)
    p.add_argument("--cols", type=int, default=10)
    p.add_argument("--cell", type=int, default=160)
    p.add_argument("--margin", type=float, default=MARGIN)
    p.set_defaults(fn=cmd_sheet)

    p = sub.add_parser("link", help="replace the placeholders with images")
    p.add_argument("stem")
    p.set_defaults(fn=cmd_link)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
