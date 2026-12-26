#!/usr/bin/env python3
"""Detect bordered tables in scanned ONS PDFs and report which ones the
corresponding Markdown file is missing.

The `jons/` PDFs are scans: every page is one full-page image plus an OCR text
layer, with `drawings == 0`. Vector table finders (pdfplumber `lines`, Camelot
lattice, PyMuPDF `find_tables`) therefore report zero tables on every file in
this corpus. Rules here are found in pixels instead.

Usage:
    detect_tables.py screen IS_001 [IS_002 ...]   # Tier 0: what's missing
    detect_tables.py grids  IS_001                # Tier 1: grid geometry
    detect_tables.py cells  IS_001 --page 3       # Tier 2: cell text

Requires PyMuPDF and numpy (no cv2/pdfplumber/camelot).
"""
import argparse
import os
import pathlib
import re
import sys

try:
    import numpy as np
    try:
        import pymupdf as fitz  # PyMuPDF >= 1.24.3
    except ImportError:  # older PyMuPDF only exposes the legacy `fitz` name
        import fitz
except ImportError as exc:  # pragma: no cover
    sys.exit(f"missing dependency: {exc}. Needs PyMuPDF and numpy.")

# MuPDF writes a dead font, a broken cmap or a bad stream length to
# *stdout*, where `survey.py` counts it as one more finding (#316).
# Display off; the buffer is re-emitted on stderr, where it belongs.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
from mupdf_quiet import quiet            # noqa: E402 -- after the path insert
from mdpath import resolve as resolve_md  # noqa: E402 -- after the path insert
import line_verdicts as LV                # noqa: E402 -- after the path insert
quiet()

# ONS_ARCHIVE_DIR overrides the default checkout-relative path -- set it when
# the ons-website PDFs live somewhere else on this machine (they come from
# the private esnible/ons-website repo, not this one, so the path varies).
PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
).expanduser()
if not PDF_DIR.is_dir():
    print(f"warning: PDF archive {PDF_DIR} does not exist -- set ONS_ARCHIVE_DIR "
          "to the ons-website static/archive checkout", file=sys.stderr)
# `screen` and `rows` then exit 2 -- the code for "could not reach my inputs"
# (#300). 0 is a clean file and 1 is a file with findings; both are
# measurements, and a screen that never opened the scan is neither. Exiting 0
# with an empty stdout is what let `survey.py` write `0 tables` with the day's
# date for 260 of 265 files.

# --- tuned defaults -------------------------------------------------------
# THRESH: 185 is stable; 160 lets page-edge scan artifacts through.
# MIN_FRAC: fraction of the *page* a rule must span to be a candidate. Must stay
#   low -- a table often covers well under half its page, so a higher value can
#   make it impossible for that table's rules to ever qualify. Coherence is
#   enforced by the overlap test in find_tables(), not by this threshold.
THRESH, MIN_FRAC, EDGE, SMEAR, DPI = 185, 0.12, 0.02, 2, 110

# Left in a cell whose ink is not explained by OCR text, i.e. holds a figure.
# FIGURE_PLACEHOLDER renders, so a reader sees that artwork is missing; the
# accompanying HTML comment does not render and carries the source rect.
FIGURE_PLACEHOLDER = "*[figure]*"


def _longest_runs(binary):
    """Per row: (row_index, run_start, run_end) of the longest contiguous ink run."""
    out = []
    for i, row in enumerate(binary):
        if not row.any():
            continue
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
        starts, ends = edges[0::2], edges[1::2]
        k = int(np.argmax(ends - starts))
        out.append((i, int(starts[k]), int(ends[k])))
    return out


def _merge(runs, min_len, gap=6):
    """Keep runs >= min_len, then merge adjacent parallel ones into single rules."""
    runs = [r for r in runs if r[2] - r[1] >= min_len]
    if not runs:
        return []
    rules, cur = [], [runs[0]]
    for r in runs[1:]:
        if r[0] - cur[-1][0] <= gap:
            cur.append(r)
        else:
            rules.append(tuple(int(np.median([c[j] for c in cur])) for j in range(3)))
            cur = [r]
    rules.append(tuple(int(np.median([c[j] for c in cur])) for j in range(3)))
    return rules


def page_grid(page, dpi=DPI, thresh=THRESH, min_frac=MIN_FRAC, edge=EDGE):
    """Return (h_rules, v_rules, (H, W)) in raster pixels.

    h_rules are (y, x0, x1); v_rules are (x, y0, y1). Extents matter: they are
    what the overlap test in find_tables() uses to tell a real grid from
    unrelated rules elsewhere on the page.
    """
    pm = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    gray = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width)
    H, W = gray.shape
    ink = gray < thresh
    # OR-smear perpendicular to each axis so a slightly skewed scan still yields
    # one long contiguous run rather than many short ones.
    hs = np.zeros_like(ink)
    vs = np.zeros_like(ink)
    for k in range(-SMEAR, SMEAR + 1):
        hs |= np.roll(ink, k, axis=0)
        vs |= np.roll(ink, k, axis=1)
    h = _merge(_longest_runs(hs), min_frac * W)
    v = _merge(_longest_runs(vs.T), min_frac * H)
    h = [r for r in h if edge * H < r[0] < (1 - edge) * H]
    v = [r for r in v if edge * W < r[0] < (1 - edge) * W]
    return h, v, (H, W)


def _cluster_vrules(v_rules, min_overlap=0.5):
    """Group vertical rules that share a y-extent, one group per table.

    A page may carry several stacked tables. Treating the page as one grid
    fails both ways: two tables whose spans happen to overlap merge into a
    single bogus column count, and two that do not cancel out entirely, because
    no rule covers half of the combined span. Clustering first avoids both.
    """
    clusters = []
    for r in sorted(v_rules, key=lambda r: r[1]):
        for c in clusters:
            cy0, cy1 = min(x[1] for x in c), max(x[2] for x in c)
            overlap = min(r[2], cy1) - max(r[1], cy0)
            if overlap > min_overlap * max(1, min(r[2] - r[1], cy1 - cy0)):
                c.append(r)
                break
        else:
            clusters.append([r])
    return clusters


def _recover_borders(vx, h_rules, min_frac=0.3):
    """Add the table's outer borders when they were not found as rules.

    A table's outermost verticals often fail vertical-rule detection -- on
    IS_003 pages 9-12 every page reported 4 columns against a true 6, because
    only the interior dividers were found. The horizontal rules span the whole
    table, so the median of their x-extents gives the missing edges.

    A border is only added when the space beyond the outermost detected rule is
    a plausible column, i.e. at least `min_frac` of the typical column width.
    That keeps a mere page margin from becoming a spurious column: where the
    borders *were* detected the gap is ~0 and nothing is added.
    """
    if len(vx) < 2 or not h_rules:
        return vx
    widths = [b - a for a, b in zip(vx, vx[1:])]
    typical = float(np.median(widths))
    if typical <= 0:
        return vx
    left = float(np.median([r[1] for r in h_rules]))
    right = float(np.median([r[2] for r in h_rules]))
    if vx[0] - left > min_frac * typical:
        vx = [int(left)] + vx
    if right - vx[-1] > min_frac * typical:
        vx = vx + [int(right)]
    return vx


def find_tables(h_rules, v_rules, min_overlap=0.5):
    """Find every table region on a page.

    Returns one dict per table, ordered top to bottom, with `cols` (reliable)
    and `rows_ruled` (NOT reliable -- interior horizontal rules are frequently
    absent, so rows must come from clustering word boxes; see
    cells_by_column()).
    """
    if len(h_rules) < 2 or len(v_rules) < 2:
        return []
    out = []
    for V in _cluster_vrules(v_rules, min_overlap):
        if len(V) < 3:
            continue
        y0, y1 = min(r[1] for r in V), max(r[2] for r in V)
        x0, x1 = min(r[0] for r in V), max(r[0] for r in V)
        pad = 0.02 * max(1, y1 - y0)
        # 0.35 rather than min_overlap: a header underline is often segmented by
        # sub-column dividers (IS_001 page 4's `OBVERSE MARKS` band) and fails a
        # half-width test despite being a genuine rule.
        H = [r for r in h_rules
             if y0 - pad <= r[0] <= y1 + pad
             and min(r[2], x1) - max(r[1], x0) > 0.35 * max(1, x1 - x0)]
        # One horizontal rule is enough. The vertical rules already bound the
        # table, and a table's bottom border is often lost at the page edge, so
        # demanding two drops real tables.
        if not H:
            continue
        # Sorted: _cluster_vrules() appends in y order, so these would otherwise
        # come back scrambled and every consumer that walks adjacent boundaries
        # to form cells would mis-assign columns.
        vx = sorted(v[0] for v in V)
        vx = _recover_borders(vx, H)
        out.append({
            "rows_ruled": max(0, len(H) - 1),
            "cols": len(vx) - 1,
            "bbox_px": (vx[0], min(y0, min(r[0] for r in H)),
                        vx[-1], max(y1, max(r[0] for r in H))),
            "v_px": vx,
            "h_px": sorted(r[0] for r in H),
        })
    return sorted(out, key=lambda t: t["bbox_px"][1])


def _rules_inside(h_rules, table, min_overlap=0.35):
    """Horizontal rules falling inside `table`.

    min_overlap defaults to the 0.35 that find_tables uses. rule_probe passes a
    lower value deliberately: it is asking whether horizontal ink was thrown away,
    not whether it forms a clean rule.
    """
    x0, y0, x1, y1 = table["bbox_px"]
    pad = 0.02 * max(1, y1 - y0)
    return sorted(r[0] for r in h_rules
                  if y0 - pad <= r[0] <= y1 + pad
                  and min(r[2], x1) - max(r[1], x0) > min_overlap * max(1, x1 - x0))


def rule_probe(page, table, dims, fracs=(0.08, 0.06), dpi=DPI, probe_overlap=0.10):
    """Advisory: do looser thresholds reveal more interior rules in this grid?

    Interior horizontal rules are frequently under-detected -- IS_007 page 6 is
    a 12x10 character chart whose 25 rules come back as 21 at the default
    min_frac, silently merging four label/glyph band pairs into one band each.
    Nothing about the default's own output shows this; the count simply looks
    plausible.

    Rather than guess a rule is missing from band spacing (charts are legitimately
    bimodal -- that page alternates 22px label bands with 44px glyph bands, so any
    "outsized band" heuristic either misses the merge or flags every glyph row),
    this re-runs detection at looser thresholds and reports what appears INSIDE
    this grid, using a LOWER overlap than find_tables: it is asking whether
    horizontal ink was discarded, not whether a clean rule was found.

    That distinction is the whole point. On IS_007 page 6 the four missing rules
    are detected even at the default -- as 79-159px fragments, because handwritten
    glyphs cross and break them -- and find_tables then rejects them for spanning
    under 0.35 of a 765px table. So `--min-frac` alone does NOT recover them, and
    this note deliberately says "check the render" rather than naming a flag that
    would not help. Rules broken by cell content need their positions taken from
    the raw h_rules by hand, which is what IS_007 page 6 required.

    Lowering the threshold globally is not the fix -- it inflates column counts on
    real tables (IS_005 page 8's verified 7-column grid reads as 14 at 0.06) and
    manufactures grids from line artwork (IS_007 page 9's two coin sketches read
    as 3 columns at 0.08), which is why `screen` keeps the strict default.
    """
    found = len(table["h_px"])
    out = []
    for f in fracs:
        if f >= MIN_FRAC:
            continue
        h, _, d = page_grid(page, dpi=dpi, min_frac=f)
        if d != dims:
            continue
        n = len(_rules_inside(h, table, min_overlap=probe_overlap))
        if n > found:
            out.append((f, n))
    return out


def band_heights(h_px):
    """Gaps between consecutive horizontal rules, top to bottom."""
    return [b - a for a, b in zip(h_px, h_px[1:])]


def _word_count(page, table, dims):
    scale = page.rect.width / dims[1]
    x0, y0, x1, y1 = [c * scale for c in table["bbox_px"]]
    return sum(1 for w in page.get_text("words")
               if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1)


def _ink_fraction(page, table, dims, thresh=THRESH):
    """Share of the grid's area that is ink."""
    scale = page.rect.width / dims[1]
    r = fitz.Rect(*[c * scale for c in table["bbox_px"]])
    if r.is_empty or r.width <= 0 or r.height <= 0:
        return 0.0
    pm = page.get_pixmap(dpi=100, colorspace=fitz.csGRAY, clip=r)
    if pm.width == 0 or pm.height == 0:
        return 0.0
    g = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width)
    return float((g < thresh).mean())


def page_tables(page, max_ink=0.35, **kw):
    """Tables on a page, with photographs filtered out.

    A scanned photograph has strong rectangular edges and readily yields enough
    rules to look like a grid -- ONS_146 page 0 is two press photos that
    register as a 9-column table.

    The discriminator is ink density, not text. A halftone photo is dark almost
    everywhere (that page measures 73% ink) while a table is mostly white with
    thin rules (6.7% to 12.7% across this corpus). Judging by text instead looks
    reasonable until you meet a table whose figures OCR could not read: IS_005
    page 12 is a real 13-column table that yields 0.8 words per column, and a
    text-density test discards it -- silently hiding a real table, the same
    class of failure as a false PRESENT.
    """
    h, v, dims = page_grid(page, **kw)
    tables = [t for t in find_tables(h, v)
              if _ink_fraction(page, t, dims) <= max_ink]
    return tables, dims


HEADERISH = {"no", "date", "notes", "obverse", "reverse", "shape", "weight",
             "designation", "grains", "type", "types", "ref", "wt", "diam",
             "metal", "rarity", "comments", "mint"}


def caption_for(page, table, dims):
    """Nearest text above the grid, plus keywords and a confidence flag.

    Low confidence means the nearest text above the grid is the table's own
    header row rather than a caption -- such anchors match the Markdown
    unreliably and must be checked by hand.
    """
    H, W = dims
    scale = page.rect.width / W
    top = table["bbox_px"][1] * scale
    above = sorted([b for b in page.get_text("blocks") if b[3] < top], key=lambda b: b[3])

    def keys_of(blocks):
        text = " ".join(" ".join(b[4].split()) for b in blocks)[-60:]
        return text.strip(), re.findall(r"[A-Za-z]{4,}", text)[-3:]

    # Walk upward for the first candidate that is not just the table's own
    # header row. A grid whose nearest text is `REVERSE NOTES` often has a real
    # caption a line or two higher -- on IS_001 page 7 that is
    # `5 SEMI-AUTONOMOUS MAURYAN CITIES`, two blocks up.
    fallback = keys_of(above[-2:]) if above else ("", [])
    for depth in range(1, min(len(above), 6) + 1):
        text, words = keys_of(above[-depth - 1:len(above) - depth + 1] or above[-depth:])
        if words and not all(w.lower() in HEADERISH for w in words):
            return text, words, True
    return fallback[0], fallback[1], False


def anchor_match(lines, keys, max_span=60):
    """Best Markdown line for `keys`, or None.

    Keyword-anywhere matching is not enough: a long prose paragraph can contain
    every keyword by coincidence and outrank the real caption. On IS_001 the
    keys MAGADHAN/EMPIRE/CONTINUED match a prose line 63 lines before the
    actual `## MAGADHAN EMPIRE continued.` heading.

    So a candidate must contain the keywords within a compact span, and
    heading-like lines are preferred over body text.
    """
    if not keys:
        return None
    best = None
    for n, line in enumerate(lines):
        low = line.lower()
        pos = [low.find(k.lower()) for k in keys]
        if any(p < 0 for p in pos):
            continue
        span = max(p + len(k) for p, k in zip(pos, keys)) - min(pos)
        if span > max_span:
            continue                       # keywords scattered: coincidence
        score = (0 if line.lstrip().startswith("#") else 1, span, len(line))
        if best is None or score < best[0]:
            best = (score, n)
    return None if best is None else best[1]


def figure_mark(text, bbox, page_no, cell_words):
    """Annotate a cell that holds artwork.

    Emits a rendered placeholder so a reader can see something is missing, plus
    an HTML comment recording where the artwork lives in the source PDF, so it
    never has to be located again:

        *[figure]* <!-- figure page=3 rect=436.7,331.0,489.2,372.4 -->

    The rect is in PDF points and page-relative, so it stays valid at any DPI:

        fitz.open(pdf)[page].get_pixmap(dpi=300, clip=fitz.Rect(*rect))

    The placeholder goes before or after the caption to match the page: artwork
    usually sits above its caption, but not always.
    """
    rect = ",".join(f"{c:.1f}" for c in (bbox.x0, bbox.y0, bbox.x1, bbox.y1))
    mark = f"{FIGURE_PLACEHOLDER} <!-- figure page={page_no} rect={rect} -->"
    if not text:
        return mark
    above = cell_words and bbox.y1 <= min(w[1] for w in cell_words)
    return f"{mark} {text}" if above else f"{text} {mark}"


def _trim(mask, axis, rel=0.02):
    """First/last index along `axis` holding a non-trivial amount of ink.

    Trims scanner speckle so the reported rect hugs the artwork instead of the
    whole cell.
    """
    proj = mask.sum(axis=axis)
    if not proj.any():
        return None
    keep = np.flatnonzero(proj >= max(1, rel * proj.max()))
    return int(keep[0]), int(keep[-1])


def _figure_ink(page, dims, rect, words, thresh=THRESH, inset=3.0, pad=1.5):
    """Ink in a cell that no OCR word accounts for, with its bounding box.

    The page is one flat scan, so a figure is not an embedded image object --
    get_images() returns just the page scan. A figure is ink left over once
    every recognised word box is masked out. The rect is inset first so the
    cell's own ruling lines do not count as figure ink.

    Returns (fraction, pixel_count, bbox) where bbox is a fitz.Rect in PDF
    points, or None. Points are used deliberately: they are DPI-independent, so
    a stored rect stays valid however the page is later rendered.
    """
    r = fitz.Rect(rect.x0 + inset, rect.y0 + inset, rect.x1 - inset, rect.y1 - inset)
    if r.is_empty or r.width <= 0 or r.height <= 0:
        return 0.0, 0, None
    scale = dims[1] / page.rect.width
    pm = page.get_pixmap(dpi=int(72 * scale), colorspace=fitz.csGRAY, clip=r)
    if pm.width == 0 or pm.height == 0:
        return 0.0, 0, None
    g = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width)
    ink = g < thresh
    px = pm.width / r.width
    for w in words:
        wr = fitz.Rect(w[:4]) & r
        if wr.is_empty:
            continue
        x0 = max(0, int((wr.x0 - r.x0 - pad) * px))
        x1 = min(pm.width, int((wr.x1 - r.x0 + pad) * px))
        y0 = max(0, int((wr.y0 - r.y0 - pad) * px))
        y1 = min(pm.height, int((wr.y1 - r.y0 + pad) * px))
        ink[y0:y1, x0:x1] = False
    count = int(ink.sum())
    if not count:
        return 0.0, 0, None
    xs, ys = _trim(ink, 0), _trim(ink, 1)
    bbox = None
    if xs and ys:
        bbox = fitz.Rect(r.x0 + xs[0] / px, r.y0 + ys[0] / px,
                         r.x0 + (xs[1] + 1) / px, r.y0 + (ys[1] + 1) / px)
    return float(count) / ink.size, count, bbox


def cell_has_figure(page, dims, rect, words, min_frac=0.012, min_px=150):
    """(found, fraction, pixel_count, bbox_in_points) for one cell."""
    frac, count, bbox = _figure_ink(page, dims, rect, words)
    return (frac >= min_frac and count >= min_px and bbox is not None,
            frac, count, bbox)


def cells_by_column(page, table, dims, row_gap=1.6, mark_figures=True):
    """Assign OCR words to columns via the vertical rules, then cluster into rows.

    Columns are read off the ruling lines and are dependable. Rows are not: this
    groups words into text lines, then splits those lines into rows at interior
    horizontal rules where they exist and at outsized line gaps where they do
    not. Cells spanning several columns still smear across them and need manual
    repair.
    """
    H, W = dims
    scale = page.rect.width / W
    x0, y0, x1, y1 = [c * scale for c in table["bbox_px"]]
    v = [x * scale for x in table["v_px"]]
    interior = [y * scale for y in table["h_px"][1:-1]]
    words = [w for w in page.get_text("words")
             if y0 <= w[1] and w[3] <= y1 and x0 <= w[0] <= x1]
    if not words:
        return []
    line_h = float(np.median([w[3] - w[1] for w in words])) or 10.0

    # 1. group words into text lines by y-centre
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if lines and yc - lines[-1]["yc"] <= 0.6 * line_h:
            lines[-1]["ws"].append(w)
            lines[-1]["yc"] = float(np.mean([(x[1] + x[3]) / 2 for x in lines[-1]["ws"]]))
        else:
            lines.append({"yc": yc, "ws": [w]})

    # 2. split lines into rows: at an interior rule, or at an outsized gap
    gaps = [lines[i + 1]["yc"] - lines[i]["yc"] for i in range(len(lines) - 1)]
    typical = float(np.median(gaps)) if gaps else line_h
    bands, cur = [], [lines[0]] if lines else []
    for prev, nxt in zip(lines, lines[1:]):
        crossed = any(prev["yc"] < r < nxt["yc"] for r in interior)
        if crossed or (nxt["yc"] - prev["yc"]) > row_gap * typical:
            bands.append(cur)
            cur = []
        cur.append(nxt)
    if cur:
        bands.append(cur)

    out = []
    for band in bands:
        band_words = [w for ln in band for w in ln["ws"]]
        top = min(w[1] for w in band_words)
        bot = max(w[3] for w in band_words)
        cells = [""] * (len(v) - 1)
        for i in range(len(v) - 1):
            inside = [w for w in band_words if v[i] <= (w[0] + w[2]) / 2 < v[i + 1]]
            inside.sort(key=lambda w: (round(w[1] / max(1.0, line_h * 0.6)), w[0]))
            cells[i] = " ".join(w[4] for w in inside).strip()
            if mark_figures:
                rect = fitz.Rect(v[i], top, v[i + 1], bot)
                # every word overlapping the cell rect, not just this band's --
                # a figure often sits between two rows' text lines
                near = [w for w in page.get_text("words")
                        if fitz.Rect(w[:4]).intersects(rect)]
                found, _, _, bbox = cell_has_figure(page, dims, rect, near)
                if found:
                    cells[i] = figure_mark(cells[i], bbox, page.number, inside)
        if any(cells):
            out.append(cells)
    return out


def md_pipe_lines(md_path):
    lines = md_path.read_text(encoding="utf-8").splitlines()
    return lines, [bool(re.match(r"\s*\|", ln)) for ln in lines]


# Markers a human writes into the Markdown to retire a finding the screen
# cannot settle on its own. Both take a page and a reason; the reason is the
# point, since it is what the next reader has to trust.
#
#   <!-- table-ok page=10 reason=continuation of the page-9 table -->
#   <!-- table-deferred page=14 reason=dense catalogue, not transcribed -->
#
# `ok` means reviewed and nothing to do. `deferred` means work is possible but
# has been declined. They are counted separately so a file that is genuinely
# finished cannot be confused with one that has simply been parked.
MARKER_RE = re.compile(
    r"<!--\s*table-(ok|deferred)\s+page=(\d+)\s*(?:reason=([^>]*?))?\s*-->", re.I)


def flattened_lines(lines):
    """Line numbers whose text carries the fingerprint of a flattened table.

    `pdfmd` escapes pipe characters when it renders a bordered table as running
    prose, so `\\|` in a non-table line is a direct signature of the failure this
    skill exists to find -- and one the grid screen structurally cannot see, since
    it asks whether a table is near an anchor, never whether the surrounding prose
    is intelligible.

    Measured on IS_003, whose pages 13-16 were 263 lines of interleaved two-up
    catalogue: 55 hits inside that region and 0 in the entire rest of the file.
    It also finds residue in files the grid screen calls clean -- IS_001 kept 2
    such lines and IS_005 kept 11 after every missing table in them was restored.

    Lines that are themselves pipe-table rows are excluded: cells_by_column()
    escapes pipes inside cell text, so a correctly rebuilt table legitimately
    contains them.

    **A settled line is not returned, and `settled_pipe_lines` is what counts
    them.** Until #461 this was a pure text test consulting no marker and no
    exceptions row -- `md_markers()` reads `table-ok`, but it is keyed by page
    and was never shown to this function -- so a `\\|` that is not a flattened
    table had no answer anywhere and came back on every pass forever. Two
    verdicts answer it now, and they are different claims: `double-bar-ok`
    says the escaped double bar is the divider `docs/ocr-conventions.md`
    defines, and a `line-ok`/`line-deferred` naming `tables` says a reader
    settled this line's pipe some other way -- ONS_167 md 713, where the
    author is describing a countermark that is literally a bar and an arrow.
    """
    return [n for n, ln in enumerate(lines) if _is_flat(ln) and not _settled(ln)]


def _is_flat(ln):
    return "\\|" in ln and not ln.lstrip().startswith("|")


def _settled(ln):
    """A verdict covering this line's escaped pipe, honourable, or None.

    `double-bar-ok` only answers for a *double* bar, which is the whole of
    its claim; a single stray pipe it says nothing about and the finding
    stands.
    """
    return LV.double_bar(ln) or LV.settles(ln, "tables")


def settled_pipe_lines(lines):
    """`(line number from 0, Verdict)` for the flat-looking lines a marker settles.

    Counted into `# excepted N` rather than dropped silently: a count that
    fell because somebody read the page and a count that fell because the
    text was repaired are different facts, and the `excepted` column is where
    the table keeps them apart.
    """
    return [(n, _settled(ln)) for n, ln in enumerate(lines)
            if _is_flat(ln) and _settled(ln)]


def md_markers(lines):
    out = {}
    for ln in lines:
        for kind, page, reason in MARKER_RE.findall(ln):
            out[int(page)] = (kind.lower(), (reason or "").strip())
    return out


def paths(arg):
    """(PDF, Markdown) for an argument, each resolved by its own rule.

    The Markdown side goes through `mdpath.resolve`, so an explicit path is
    honoured and a bare stem reads `jons/<stem>.md` against the current
    directory -- the shared rule that lets a fix be rehearsed on a copy
    (#279). This screen only reads, but its documented loop is "edit the
    anchor, re-run `screen`, the finding should flip", and a screen that
    always reads the repo's file cannot verify that edit before it is applied
    (#342). The PDF stays anchored to the archive (#279's rule): it is found
    by the resolved Markdown file's stem.
    """
    md = resolve_md(arg)
    return PDF_DIR / f"{md.stem}.pdf", md


def classify(doc, lines, ispipe, markers, args):
    """Every bordered grid in the file, with its verdict and its page scale.

    Yields `(page, table, keys, md_line, verdict, why, caption, scale)`.
    `screen` reports from it and `rows` crops from it, so the two cannot
    drift apart.
    """
    for pno, page in enumerate(doc):
        tables, dims = page_tables(page, dpi=args.dpi)
        scale = page.rect.width / dims[1]
        for t in tables:
            if t["cols"] < args.min_cols:
                continue
            if pno in markers:
                kind, reason = markers[pno]
                yield (pno, t, [], None,
                       "RESOLVED" if kind == "ok" else "DEFERRED",
                       reason or "(no reason given)", "", scale)
                continue
            text, keys, confident = caption_for(page, t, dims)
            hit = anchor_match(lines, keys) if confident else None
            if hit is None:
                verdict, why = "UNKNOWN", ("no usable caption above grid" if not keys
                                           else "weak anchor (looks like a header row)"
                                           if not confident else "anchor not found in md")
            else:
                # Widest pipe row near the anchor. Presence alone is not
                # enough: pdfmd often leaves a mangled 2-3 column fragment
                # where a wide table belongs, and treating that as the table
                # yields a false PRESENT -- the one error that silently ends
                # the investigation.
                near = [lines[n].count("|") - 1
                        for n in range(hit, min(len(lines), hit + args.window))
                        if ispipe[n]]
                md_cols = max(near) if near else 0
                if not md_cols:
                    verdict, why = "MISSING", f"no pipe table within {args.window} lines"
                elif md_cols < args.col_ratio * t["cols"]:
                    verdict, why = ("MISSING",
                                    f"nearby table has {md_cols} cols, PDF grid has "
                                    f"{t['cols']} -- looks like a fragment")
                else:
                    verdict, why = "PRESENT", f"{md_cols}-col table within {args.window} lines"
            yield pno, t, keys, hit, verdict, why, text, scale


def cmd_rows(args):
    """`file<TAB>label<TAB>page<TAB>@rect` for the grids a render has to settle.

    MISSING is a bordered grid with no pipe table near its caption; UNKNOWN
    is one whose caption could not be anchored, so the screen has no opinion
    and a person must look. PRESENT, RESOLVED and DEFERRED need no crop. The
    rect is the grid's own bounding box, in points.
    """
    out, unreachable = [], 0
    for stem in args.stems:
        pdf_path, md_path = paths(stem)
        if not pdf_path.exists() or not md_path.exists():
            # No `#` prefix: this is stderr, and the prefix was a stdout
            # convention (`crop_sheets.py` and `survey.py` drop comment lines)
            # that only made the message look as if it had been accounted for.
            missing = "no PDF at " + str(pdf_path) if not pdf_path.exists() \
                else "no Markdown at " + str(md_path)
            print(f"{stem}: {missing}", file=sys.stderr)
            unreachable += 1
            continue
        lines, ispipe = md_pipe_lines(md_path)
        doc = fitz.open(pdf_path)
        for pno, t, _k, _h, verdict, _w, _text, scale in classify(
                doc, lines, ispipe, md_markers(lines), args):
            if verdict not in ("MISSING", "UNKNOWN"):
                continue
            x0, y0, x1, y1 = [c * scale for c in t["bbox_px"]]
            out.append(f"{stem}\t{verdict} {t['cols']} cols\t{pno}\t"
                       f"@{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}")
    print("\n".join(out))
    # 2 before 1: a run that could not reach one of its files has not measured
    # what it was asked about, whatever it found in the rest.
    if unreachable:
        return 2
    return 1 if out else 0


def cmd_screen(args):
    """Classify each detected grid as PRESENT / MISSING / UNKNOWN.

    UNKNOWN is not a soft MISSING. It means the anchor could not be located, so
    the screen has no opinion -- the table may well be there. Only MISSING is a
    positive finding.
    """
    needs_attention, unreachable = False, 0
    for stem in args.stems:
        pdf_path, md_path = paths(stem)
        if not pdf_path.exists():
            print(f"{stem}: no PDF at {pdf_path}")
            unreachable += 1
            continue
        if not md_path.exists():
            print(f"{stem}: no Markdown at {md_path}")
            unreachable += 1
            continue
        lines, ispipe = md_pipe_lines(md_path)
        markers = md_markers(lines)
        doc = fitz.open(pdf_path)
        findings = [f[:7] for f in classify(doc, lines, ispipe, markers, args)]

        counts = {v: sum(1 for f in findings if f[4] == v)
                  for v in ("MISSING", "UNKNOWN", "PRESENT", "RESOLVED", "DEFERRED")}
        flat = [] if args.no_flat else flattened_lines(lines)
        settled = [] if args.no_flat else settled_pipe_lines(lines)
        open_items = counts["MISSING"] + counts["UNKNOWN"] + (1 if flat else 0)
        if open_items:
            needs_attention = True
        tail = ""
        if counts["RESOLVED"] or counts["DEFERRED"]:
            tail = f" | RESOLVED {counts['RESOLVED']}  DEFERRED {counts['DEFERRED']}"
        if flat:
            tail += f" | FLATTENED {len(flat)} line(s)"
        if settled:
            tail += f" | SETTLED {len(settled)} line(s)"
        status = "nothing outstanding" if not open_items else f"{open_items} to review"
        print(f"{stem}: {len(findings)} bordered table(s) >= {args.min_cols} cols | "
              f"MISSING {counts['MISSING']}  UNKNOWN {counts['UNKNOWN']}  "
              f"PRESENT {counts['PRESENT']}{tail}  -- {status}")
        if flat:
            shown = flat if args.verbose else flat[:3]
            print(f"  FLATTENED {len(flat)} non-table line(s) carry an escaped pipe "
                  f"-- prose left behind by a table pdfmd did not convert:")
            for n in shown:
                print(f"      md line {n + 1}: {lines[n].strip()[:88]!r}")
            if len(flat) > len(shown):
                print(f"      ... {len(flat) - len(shown)} more (-v to list)")
        if settled and args.verbose:
            print(f"  SETTLED {len(settled)} escaped pipe(s) carry a verdict:")
            for n, v in settled:
                print(f"      md line {n + 1}: {v.marker} -- {v.reason}")
        # A marker nobody reports is a marker nobody can fix, which is the
        # whole of #445. Printed in every mode and not behind -v: a reader who
        # wrote a verdict that does nothing has to be told while they are
        # still the person who remembers writing it.
        for n, v in LV.file_faults(lines):
            print(f"  md line {n}: {v.says()}")
        for pno, t, keys, hit, verdict, why, text in findings:
            if verdict in ("PRESENT", "RESOLVED", "DEFERRED") and not args.verbose:
                continue
            loc = f"md line {hit + 1}" if hit is not None else "-"
            if verdict in ("RESOLVED", "DEFERRED"):
                print(f"  {verdict:8} page {pno}: {t['cols']} cols | {why}")
                continue
            print(f"  {verdict:8} page {pno}: {t['cols']} cols | anchor {keys} "
                  f"-> {loc} | {why}")
            if args.verbose:
                print(f"      caption text: {text!r}")
    if unreachable:
        return 2
    return 1 if needs_attention else 0


def cmd_grids(args):
    pdf_path, _ = paths(args.stem)
    doc = fitz.open(pdf_path)
    pages = [args.page] if args.page is not None else range(doc.page_count)
    for pno in pages:
        page = doc[pno]
        h, v, dims = page_grid(page, dpi=args.dpi, min_frac=args.min_frac)
        tables = find_tables(h, v)
        print(f"page {pno}: raw h={len(h)} v={len(v)} raster={dims[1]}x{dims[0]}"
              f" -> {len(tables)} table(s)  [min_frac={args.min_frac}]")
        for t in tables:
            print(f"   cols={t['cols']}  rows_ruled={t['rows_ruled']}"
                  f" (rows_ruled is unreliable; cluster text for real rows)")
            print(f"   bbox_px={t['bbox_px']}  v_px={t['v_px']}")
            print(f"   h_px={t['h_px']}")
            print(f"   bands={band_heights(t['h_px'])}")
            probe = rule_probe(page, t, dims, dpi=args.dpi)
            if probe:
                f, n = probe[0]
                print(f"   NOTE  {n} horizontal ink runs sit inside this grid but "
                      f"only {len(t['h_px'])} became rules: interior rules are "
                      f"under-detected, so `bands` above is wrong.")
                print(f"         Rules broken by cell content stay rejected at any "
                      f"--min-frac; check the render and read positions off "
                      f"`page_grid(page, min_frac={f})` by hand.")
    return 0


def cmd_cells(args):
    pdf_path, _ = paths(args.stem)
    page = fitz.open(pdf_path)[args.page]
    tables, dims = page_tables(page, dpi=args.dpi, min_frac=args.min_frac)
    if not tables:
        print(f"no bordered table found on page {args.page}")
        return 1
    for t in tables:
        grid = cells_by_column(page, t, dims)
        print(f"page {args.page}: {t['cols']} cols x {len(grid)} clustered row(s)")
        probe = rule_probe(page, t, dims, dpi=args.dpi)
        if probe:
            print(f"# NOTE  {probe[0][1]} horizontal ink runs sit inside this grid "
                  f"but only {len(t['h_px'])} became rules: rows that should split "
                  f"at an interior rule may be merged. Check the render.")
        for r in grid:
            print("| " + " | ".join(c.replace("|", r"\|") or " " for c in r) + " |")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("screen", help="Tier 0: bordered tables the Markdown lacks")
    s.add_argument("stems", nargs="+")
    s.add_argument("--window", type=int, default=15,
                   help="lines after the anchor to search for a pipe table")
    s.add_argument("--col-ratio", type=float, default=0.6,
                   help="a nearby Markdown table must have at least this "
                        "fraction of the PDF grid's columns to count as PRESENT")
    s.add_argument("--min-cols", type=int, default=3,
                   help="ignore grids narrower than this; 2 admits genuine "
                        "2-column tables but also multi-column page layouts")
    s.add_argument("--dpi", type=int, default=DPI)
    s.add_argument("-v", "--verbose", action="store_true",
                   help="also list tables that ARE present")
    s.add_argument("--no-flat", action="store_true",
                   help="skip the flattened-prose check (escaped pipes in "
                        "non-table lines) and judge on grid findings alone")
    s.set_defaults(func=cmd_screen)

    r = sub.add_parser("rows", help="crop_sheets.py rows for the grids to look at")
    r.add_argument("stems", nargs="+", metavar="ONS_181")
    r.add_argument("--dpi", type=int, default=DPI)
    r.add_argument("--min-cols", type=int, default=3)
    r.add_argument("--window", type=int, default=15)
    r.add_argument("--col-ratio", type=float, default=0.6)
    r.set_defaults(func=cmd_rows)

    g = sub.add_parser("grids", help="Tier 1: grid geometry per page")
    g.add_argument("stem")
    g.add_argument("--page", type=int, default=None, help="0-based PDF page index (not the printed folio)")
    g.add_argument("--dpi", type=int, default=DPI)
    g.add_argument("--min-frac", type=float, default=MIN_FRAC,
                   help="ink-run length a ruling line must reach, as a fraction of page width/height. Lower finds faint or short interior rules, but also splits real columns and turns line artwork into grids -- tune it per page here, never for `screen`.")
    g.set_defaults(func=cmd_grids)

    c = sub.add_parser("cells", help="Tier 2: column-bucketed OCR text")
    c.add_argument("stem")
    c.add_argument("--page", type=int, required=True, help="0-based PDF page index (not the printed folio)")
    c.add_argument("--dpi", type=int, default=DPI)
    c.add_argument("--min-frac", type=float, default=MIN_FRAC,
                   help="ink-run length a ruling line must reach, as a fraction of page width/height. Lower finds faint or short interior rules, but also splits real columns and turns line artwork into grids -- tune it per page here, never for `screen`.")
    c.set_defaults(func=cmd_cells)

    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
