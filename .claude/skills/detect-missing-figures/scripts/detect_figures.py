#!/usr/bin/env python3
"""Find figures (maps, graphs, drawings, coin photos, plates) on a source-PDF
page that the `jons/` Markdown has no marker for.

The corpus PDFs are scans with an OCR text layer, so a figure leaves no
vector drawing for anything to find, and pdfmd either drops it silently
(OP_015's distribution map) or OCRs its labels into garbage text (OP_015's
graphs). Neither leaves a signal in the Markdown. This works from the page
image instead: it renders the page, erases every word box the text layer
knows about, and looks for large clusters of the ink that remains. A page
with such a cluster and no `figure` / `script-*` / `table-*` marker for that
page in the Markdown is reported as MISSING.

    detect_figures.py screen OP_015
    detect_figures.py screen ONS_146 ONS_147 -v    # -v: also list covered pages
    detect_figures.py screen --all                 # every jons/*.md with a PDF

Verdicts per page with figure-like ink:
    MISSING   no marker for this page -- render it and look
    FLAGGED   a `figure-unchecked` marker: somebody saw a figure here during
              another skill's pass and left a breadcrumb. It never suppresses
              MISSING, because a rect-less marker would cover the whole page
    COVERED   a figure / script-* / table-* marker names this page
    UNCOVERED a region of a COVERED page that no marker's `rect=` overlaps --
              only computed when every marker on the page carries one, and
              never counted into MISSING or the exit status
    RULED     unmarked, and the ink is mostly thin straight rules: a bordered
              table or frame, which detect-missing-tables owns -- not counted

The `rect=` is in PDF points, ready for `detect_script_garble.py render
--clip`. Exit status 1 when anything is MISSING.

A region read against a render and **rejected** -- typed text, display
numerals, an inked correction blob -- goes in `docs/exceptions.tsv` under the
`figures` screen, which `rows` reads (#521). The markers above all answer *is
there artwork on this page* and none of them retires a rejected MISSING, which
is what the `screens.tsv` row counts -- typed text the layer lost, display
numerals, an inked correction blob. `screen` deliberately does not read the
table: it reports region by region where `rows` reports page by page, so the
two have different subjects and a row written for one would not match the
other. Read `rows`, or `survey.py show --file <STEM>`, for what is settled.

Blind spots: a figure on a page that already has a marker with no `rect=`
counts as covered (a second, unmarked figure there is not detected); pale
photos can fall under the ink threshold; a page whose text layer is missing
entirely reads as all-figure.

UNCOVERED is a lead and deliberately not a verdict. The ink it reports is
unexplained, which on these scans means a figure *or* a line of text the OCR
layer missed, and the two are not separable here -- the text the OCR missed
has no word boxes either, so counting words inside a region does not tell
them apart. Corpus-wide: 61 regions on 27 pages across 18 files. Five were
rendered -- ONS_097 p3, ONS_109 p3 and ONS_109 p5 held real unmarked figures;
OP_014 p4 is a handwritten page and ONS_096 p3 a typed paragraph the OCR
layer skipped. About MISSING's own hit rate, so the page verdict stays as it
is and this rides alongside it.
"""
import argparse
import os
import pathlib
import re
import sys

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF only exposes the legacy `fitz` name
    try:
        import fitz
    except ImportError as exc:  # pragma: no cover
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF.")

# `survey.py` runs a screen with `python -I`, which drops the script's own
# directory from `sys.path`, so the import has to name `shared/`.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
try:
    import exceptions as exceptions_tsv    # noqa: E402 -- after the path insert
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None
try:
    import numpy as np
except ImportError as exc:  # pragma: no cover
    sys.exit(f"missing dependency: {exc}. Needs numpy.")

# MuPDF writes a dead font, a broken cmap or a bad stream length to
# *stdout*, where `survey.py` counts it as one more finding (#316).
# Display off; the buffer is re-emitted on stderr, where it belongs.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
from mupdf_quiet import quiet            # noqa: E402 -- after the path insert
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
# (#300). This screen reads the scan's own pixels and has no opinion at all
# without it; exiting 0 with an empty stdout told `survey.py` the file had no
# unmarked figures, which it recorded as a measurement with today's date.
REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
MD_DIR = REPO_ROOT / "jons"

MARKER_RE = re.compile(
    r"<!--\s*(figure|script-ok|script-guess|script-unchecked|script-deferred"
    r"|script-removed|table-ok|table-deferred)"
    r"\s+page=(\d+)(?:\s+rect=([0-9.,+-]+))?")
# `figure-unchecked` is deliberately NOT in MARKER_RE. A marker with no
# `rect=` covers its whole page (see `marked_pages`), so routing this one
# through there would silence the screen on exactly the page somebody has
# just said needs looking at. It is a breadcrumb, not a claim: a figure seen
# on a render during some other skill's pass, with none of this screen's work
# done on it. It is reported per page and never suppresses MISSING.
UNCHECKED_RE = re.compile(r"<!--\s*figure-unchecked\s+page=(\d+)"
                          r"(?:[^>]*?--\s*(.*?))?\s*-->")

DPI = 50            # 1 px ~ 1.4 pt: plenty for finding blobs, fast
INK = 110           # gray level below which a pixel is ink
WORD_PAD = 2        # px of padding around each erased word box
MARGIN = 0.04       # fraction of each edge ignored (scan borders, punch holes)
CELL = 6            # px per grid cell when clustering leftover ink
CELL_INK = 0.04     # a cell with more than this ink fraction is "inked"
MIN_SIDE = 0.05     # a region's width and height must each be >= this fraction of the page
MIN_CELLS = 8       # ...and it must hold at least this many inked cells
PAGE_CELLS = 40     # a page is figure-like when its FIGURE regions hold this many cells in all
RULED = 0.70        # fraction of a region's ink in long straight runs => RULED
RUN = 25            # px length of a run that counts as a rule


def page_ink(page):
    """Boolean ink mask with every text-layer word box erased."""
    pix = page.get_pixmap(dpi=DPI, colorspace=fitz.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
    ink = img < INK
    s = DPI / 72
    for x0, y0, x1, y1, *_ in page.get_text("words"):
        ink[max(0, int(y0 * s) - WORD_PAD):int(y1 * s) + WORD_PAD + 1,
            max(0, int(x0 * s) - WORD_PAD):int(x1 * s) + WORD_PAD + 1] = False
    h, w = ink.shape
    my, mx = int(h * MARGIN), int(w * MARGIN)
    ink[:my], ink[h - my:], ink[:, :mx], ink[:, w - mx:] = False, False, False, False
    return ink


def long_runs(mask):
    """Pixels lying on a thin horizontal or vertical run of >= RUN ink pixels.

    Thin: a horizontal run's pixels must not have ink both 2 px above and
    2 px below (likewise left/right for vertical), so the interior of a solid
    dark photo does not count as ruling."""
    out = np.zeros_like(mask)
    pad = np.pad(mask, 2)
    thin_h = mask & ~(pad[:-4, 2:-2] & pad[4:, 2:-2])
    thin_v = mask & ~(pad[2:-2, :-4] & pad[2:-2, 4:])
    for m, o in ((thin_h, out), (thin_v.T, out.T)):
        for r in range(m.shape[0]):
            row = m[r]
            if row.sum() < RUN:
                continue
            d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
            for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
                if b - a >= RUN:
                    o[r, a:b] = True
    return out


def regions(ink):
    """Bounding boxes (px) of clusters of inked grid cells, with cell counts."""
    h, w = ink.shape
    gh, gw = h // CELL, w // CELL
    cells = ink[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).mean(axis=(1, 3)) > CELL_INK
    # close small gaps so a drawing's separate strokes join into one region
    grown = cells.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            grown |= np.roll(np.roll(cells, dy, 0), dx, 1)
    seen = np.zeros_like(grown)
    out = []
    for y, x in zip(*np.nonzero(grown)):
        if seen[y, x]:
            continue
        stack, pts = [(y, x)], []
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            pts.append((cy, cx))
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < gh and 0 <= nx < gw and grown[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        ys, xs = zip(*pts)
        n = int(sum(cells[p] for p in pts))
        out.append(((min(xs) * CELL, min(ys) * CELL, (max(xs) + 1) * CELL, (max(ys) + 1) * CELL), n))
    return out


def figure_regions(page, pno=None):
    """[(rect_pt, kind, cells)] for figure-like regions on the page; kind
    FIGURE or RULED. On the cover (pno 0) a small region in the top fifth --
    the society's logo in the masthead -- is skipped."""
    ink = page_ink(page)
    h, w = ink.shape
    runs = None
    found = []
    for (x0, y0, x1, y1), n in regions(ink):
        if n < MIN_CELLS or (x1 - x0) < MIN_SIDE * w or (y1 - y0) < MIN_SIDE * h:
            continue
        if pno == 0 and y1 < 0.22 * h and (x1 - x0) < 0.35 * w:
            continue
        if runs is None:
            runs = long_runs(ink)
        sub = ink[y0:y1, x0:x1]
        ruled = runs[y0:y1, x0:x1].sum() / max(1, sub.sum())
        s = 72 / DPI
        found.append(((x0 * s, y0 * s, x1 * s, y1 * s), "RULED" if ruled >= RULED else "FIGURE", n))
    return found


def figure_ink(regs):
    """FIGURE regions, if together they are big enough to call the page figure-like."""
    figs = [r for r in regs if r[1] == "FIGURE"]
    return figs if sum(r[2] for r in figs) >= PAGE_CELLS else []


def ruled_ink(regs):
    return [r for r in regs if r[1] == "RULED" and r[2] >= PAGE_CELLS]


def marked_pages(md_text):
    """page -> list of marker rects, `None` for a marker that gives none.

    A page holding any `None` is covered whole, as it always was; only a page
    whose markers all carry a `rect=` can say which of its regions are spoken
    for."""
    out = {}
    for m in MARKER_RE.finditer(md_text):
        rect = None
        if m.group(3):
            try:
                v = [float(x) for x in m.group(3).split(",")]
            except ValueError:
                v = []
            if len(v) == 4:
                rect = tuple(v)
        out.setdefault(int(m.group(2)), []).append(rect)
    return out


def uncovered(figs, rects):
    """FIGURE regions no marker rect overlaps, or [] if any marker gave none."""
    if not rects or any(r is None for r in rects):
        return []
    return [f for f in figs
            if not any(not (f[0][2] <= r[0] or r[2] <= f[0][0]
                            or f[0][3] <= r[1] or r[3] <= f[0][1])
                       for r in rects)]


def screen(stem, verbose, md_override=None):
    pdf_path = PDF_DIR / f"{stem}.pdf"
    md_path = pathlib.Path(md_override) if md_override else MD_DIR / f"{stem}.md"
    # `None`, not `False`: the caller has to tell "I did not run" from "I ran
    # and found nothing unmarked", and `False` is the second. See #300.
    if not pdf_path.exists():
        print(f"{stem}: no PDF at {pdf_path}")
        return None
    if not md_path.exists():
        print(f"{stem}: no Markdown at {md_path}")
        return None
    md_text = md_path.read_text(encoding="utf-8")
    marked = marked_pages(md_text)
    flagged = {}
    for m in UNCHECKED_RE.finditer(md_text):
        flagged.setdefault(int(m.group(1)), (m.group(2) or "").strip())
    doc = fitz.open(pdf_path)
    rows, counts = [], {"MISSING": 0, "COVERED": 0, "UNCOVERED": 0, "RULED": 0}
    for pno in range(len(doc)):
        regs = figure_regions(doc[pno], pno)
        figs, ruled = figure_ink(regs), ruled_ink(regs)
        loose = []
        if (figs or ruled) and pno in marked:
            verdict, show = "COVERED", figs + ruled
            loose = uncovered(figs, marked[pno])
        elif figs:
            verdict, show = "MISSING", figs
        elif ruled:
            verdict, show = "RULED", ruled
        else:
            continue
        counts[verdict] += 1
        counts["UNCOVERED"] += len(loose)
        if verdict == "MISSING" or verbose:
            for (x0, y0, x1, y1), _, n in show:
                rows.append(f"  {verdict:9} p{pno}  rect={x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}  cells={n}")
        for (x0, y0, x1, y1), _, n in loose:
            rows.append(f"  {'UNCOVERED':9} p{pno}  rect={x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}  cells={n}"
                        "  -- no marker rect covers this; render it")
    for pno, why in sorted(flagged.items()):
        rows.append(f"  {'FLAGGED':9} p{pno}  -- "
                    f"{why or 'figure seen on a render, not worked'}")
    if counts["MISSING"]:
        status = f"{counts['MISSING']} page(s) to review"
    elif flagged:
        status = f"{len(flagged)} page(s) flagged for a look"
    elif counts["UNCOVERED"]:
        status = f"{counts['UNCOVERED']} region(s) to look at"
    else:
        status = "nothing outstanding"
    print(f"{stem}: {len(doc)} page(s) | MISSING {counts['MISSING']}  COVERED {counts['COVERED']}  "
          f"UNCOVERED {counts['UNCOVERED']}  RULED {counts['RULED']}"
          + (f"  FLAGGED {len(flagged)}" if flagged else "") + f" -- {status}")
    for r in rows:
        print(r)
    return counts["MISSING"] > 0


def rows(stem, md_override=None):
    """`file<TAB>label<TAB>page<TAB>@rect` for the regions a render has to settle.

    This screen measures its own regions, so the rows carry the rect rather
    than an anchor to search for -- `shared/crop_sheets.py` crops it as it
    stands. MISSING is a page whose figure ink the Markdown marks nowhere;
    UNCOVERED is a region on a marked page that no marker rect covers.
    RULED and COVERED are left out: the first is a table's business, the
    second is already accounted for.

    `docs/exceptions.tsv` is read here, under the `figures` screen, and it is
    the one route this screen did not already have (#521). The `script-*`,
    `table-ok` and `figure-unchecked` markers it honours all answer *is there
    artwork on this page*; none of them retires a **rejected** MISSING or
    UNCOVERED region, which is what this row counts. The shapes that reach
    that verdict and are not artwork are ordinary type the layer lost, a
    masthead's display numerals, and an inked correction blob -- each read off
    a render, and none of them recordable until now. The subject is the row's
    own label (`MISSING 2 regions`, `UNCOVERED 5 cells`) and the page is its
    page, so a row can be scoped to the page it was read on.

    Returns `(rows, excepted, stale)`.
    """
    pdf_path = PDF_DIR / f"{stem}.pdf"
    md_path = pathlib.Path(md_override) if md_override else MD_DIR / f"{stem}.md"
    if not pdf_path.exists() or not md_path.exists():
        # `None`, not `[]`, for the same reason `screen` returns `None`; and
        # no `#` prefix, which was a stdout convention for comment lines and
        # on stderr only made the message look accounted for.
        missing = f"no PDF at {pdf_path}" if not pdf_path.exists() \
            else f"no Markdown at {md_path}"
        print(f"{stem}: {missing}", file=sys.stderr)
        return None, [], []
    marked = marked_pages(md_path.read_text(encoding="utf-8"))
    doc = fitz.open(pdf_path)
    out = []
    for pno in range(len(doc)):
        figs = figure_ink(figure_regions(doc[pno], pno))
        if not figs:
            continue
        if pno in marked:
            # The page is marked, so the question is which region the markers
            # miss -- one row each, because the answer is region by region.
            for (x0, y0, x1, y1), _kind, cells in uncovered(figs, marked[pno]):
                out.append((f"UNCOVERED {cells} cells", pno,
                            f"@{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}"))
            continue
        # Nothing on the page is marked, and the unit of work is the page:
        # a plate of seven coin photographs is seven regions and one job.
        # ONS_141 reports 44 regions over 7 pages that way, and every one of
        # them is a coin beside its own paragraph.
        x0 = min(r[0][0] for r in figs)
        y0 = min(r[0][1] for r in figs)
        x1 = max(r[0][2] for r in figs)
        y1 = max(r[0][3] for r in figs)
        n = len(figs)
        out.append((f"MISSING {n} region{'s' if n > 1 else ''}", pno,
                    f"@{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}"))
    excepted, stale = [], []
    if exceptions_tsv is not None:
        out, excepted, stale = exceptions_tsv.settle(
            out, lambda r: r[0], "figures", stem, page=lambda r: r[1])
    return ([f"{stem}\t{label}\t{pno}\t{rect}" for label, pno, rect in out],
            excepted, stale)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("screen", help="report pages with unmarked figure-like ink")
    p.add_argument("stems", nargs="*", help="e.g. OP_015 ONS_146")
    r = sub.add_parser("rows", help="crop_sheets.py rows for the regions to look at")
    r.add_argument("stems", nargs="+", help="e.g. OP_015 ONS_146")
    r.add_argument("--md", help="read markers from this Markdown file instead")
    p.add_argument("--all", action="store_true", help="every jons/*.md that has a PDF")
    p.add_argument("-v", "--verbose", action="store_true", help="also list COVERED and RULED pages")
    p.add_argument("--md", help="read markers from this Markdown file instead of jons/<STEM>.md (one stem only)")
    args = ap.parse_args()
    stems = args.stems
    if args.cmd == "rows":
        args.all = False
        args.verbose = False
    if args.all:
        stems = sorted(f.stem for f in MD_DIR.glob("*.md") if (PDF_DIR / f"{f.stem}.pdf").exists())
    if not stems:
        ap.error("give one or more stems, or --all")
    if args.md and len(stems) != 1:
        ap.error("--md takes exactly one stem")
    # 2 before 1 in both modes: a run that could not reach one of its files
    # has not measured what it was asked about, whatever it found in the rest.
    if args.cmd == "rows":
        found, unreachable, orphaned = [], 0, False
        for stem in stems:
            got, excepted, stale = rows(stem, args.md)
            if got is None:
                unreachable += 1
                continue
            found.extend(got)
            if excepted:
                # A `#` line: `survey.py` reads it into the `excepted` column
                # and `crop_sheets.py` drops it, so the worklist stays a
                # worklist and the count keeps its exceptions on the record.
                print(f"# excepted {len(excepted)} {stem}")
            if stale:
                exceptions_tsv.report_stale(stale)
                orphaned = True
        print("\n".join(found))
        # A STALE row counts like a finding -- it is work: re-read the page
        # and either rewrite the row or take it out -- and a file that
        # screened clean with one standing would be the table silently rotting.
        sys.exit(2 if unreachable else (1 if found or orphaned else 0))
    missing, unreachable = False, 0
    for stem in stems:
        got = screen(stem, args.verbose, args.md)
        if got is None:
            unreachable += 1
            continue
        missing |= got
    sys.exit(2 if unreachable else (1 if missing else 0))


if __name__ == "__main__":
    main()
