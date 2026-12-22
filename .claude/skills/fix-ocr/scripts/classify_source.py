#!/usr/bin/env python3
"""Say whether a file's source PDF is a scan, born-digital, or has no text layer.

Most of the corpus is scanned paper: a full-page image with an OCR text layer
behind it, where every mark in the Markdown is a guess the renders can settle.
A born-digital issue is different in kind -- its text is the publisher's own,
so the quote and superscript screens are reading typography that was never
OCR'd, and repairing it from page renders is the wrong tool. A third case
reads as a scan but carries no text layer at all, which no script that
locates words on the page can work with.

    classify_source.py scan ONS_192 ONS_117
    classify_source.py scan jons/*.md
    classify_source.py scan ONS_206 --measure   # ignore the table, reopen it

    jons/ONS_192.md: BORN-DIGITAL  42 of 44 page(s) the publisher's own, 2
                                   plate(s), 0 scanned [docs/pdf-sources.tsv]
    jons/ONS_117.md: SCAN  8 of 8 page(s) scanned, 0 plate(s) [measured]

Exit 0 when every file is a scan, 1 when any is not, 2 on usage.

**Every page, and never a sample.** This script used to decide from the first
three pages and the mean image cover over them, and that is wrong for a
born-digital issue whose early pages carry image-only plates: measured page by
page, ONS_188, ONS_205, ONS_206, ONS_207, ONS_226 and ONS_232 have *zero*
scanned pages between them -- ONS_207 is 30 pages of the publisher's own text
and 18 plates -- and all six came back `SCAN` from a three-page sample. Two
callers act on the verdict (`garble_tiles.py` refuses to tile a born-digital
file, `quote_crops.py` reads it for which typography it is looking at), so the
sample was sending both at the wrong half of those files.

**And no single page decides.** The obvious repair -- a file with any scanned
page is a scan -- fails the other way round, on the same corpus: ONS_237 and
ONS_239 are born-digital issues carrying one full-page Spink advert each, a
raster with text over it, 1 page in 28. The verdict is whichever kind of text
page there are more of, which is `survey.py`'s `classify()`, the same rule
over the same thresholds.

The classification already lives in `docs/pdf-sources.tsv`, written by
`survey.py sources --all`, and this reads it when it is there: one answer in
the repo rather than two that can drift, and instant rather than a second and
a half a file. PDFs are immutable source material, so a row cannot go stale
the way a screen count does. `--measure` forces a fresh reading anyway.
"""
import csv
import os
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError as exc:                                   # pragma: no cover
    sys.exit(f"missing dependency: {exc}. Needs PyMuPDF "
             f"(see .claude/skills/requirements.txt).")

# MuPDF writes a dead font, a broken cmap or a bad stream length to
# *stdout*, ahead of whatever this prints, and `survey.py` counts a
# screen's non-blank stdout lines as findings (#316). Nothing counts this script's stdout today, but promoting it to a
# screen would import that bug, and the guard is three lines.
# `quiet()` turns the display off; its atexit `drain()` re-emits the
# buffer on stderr, where a diagnostic belongs (#437).
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from mupdf_quiet import quiet  # noqa: E402 -- after the path insert
quiet()

PDF_DIR = Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
REPO_ROOT = Path(__file__).resolve().parents[4]
SOURCES = REPO_ROOT / "docs" / "pdf-sources.tsv"
TEXT_FLOOR = 200    # characters on a page below which it has no usable layer
IMAGE_FLOOR = 0.6   # share of the page an image covers, above which: paper

# `survey.py`'s `class` column, in this script's older vocabulary. Both names
# are kept because two callers compare against the strings below.
VERDICT = {"scan": "SCAN", "digital": "BORN-DIGITAL",
           "plate-only": "NO-TEXT-LAYER"}


def tally(pdf):
    """`(scanned, digital, plate)` page counts for one PDF, every page read.

    A page is **scanned** when an image covers most of it and there is text on
    top: paper, photographed, with an OCR layer. A page with text and no such
    image is the publisher's own. A page with almost no text is a **plate** --
    artwork, which says nothing either way about how the issue was made, and
    so must not be allowed to vote.
    """
    doc = pymupdf.open(pdf)
    scanned = digital = plate = 0
    for page in doc:
        area = abs(page.rect) or 1.0
        cover = 0.0
        for image in page.get_images(full=True):
            for rect in page.get_image_rects(image[0]):
                cover = max(cover, abs(rect) / area)
        if len(page.get_text().strip()) <= TEXT_FLOOR:
            plate += 1
        elif cover > IMAGE_FLOOR:
            scanned += 1
        else:
            digital += 1
    doc.close()
    return scanned, digital, plate


def verdict_for(scanned, digital, plate):
    """Whichever kind of text page there are more of; `plate-only` with none."""
    if not scanned and not digital:
        return "plate-only"
    return "scan" if scanned > digital else "digital"


def from_table(stem):
    """`(scanned, digital, plate)` from `docs/pdf-sources.tsv`, or `None`."""
    if not SOURCES.exists():
        return None
    with SOURCES.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("file") == stem:
                try:
                    return (int(row["scanned"]), int(row["digital"]),
                            int(row["plate"]))
                except (KeyError, ValueError):
                    return None
    return None


def classify(pdf, measure=False):
    """(verdict, note). BORN-DIGITAL and NO-TEXT-LAYER are both findings."""
    pdf = Path(pdf)
    counts = None if measure else from_table(pdf.stem)
    where = f"{SOURCES.parent.name}/{SOURCES.name}"
    if counts is None:
        counts = tally(pdf)
        where = "measured"
    scanned, digital, plate = counts
    kind = verdict_for(scanned, digital, plate)
    pages = scanned + digital + plate
    if kind == "scan":
        body = f"{scanned} of {pages} page(s) scanned, {plate} plate(s)"
    elif kind == "digital":
        body = (f"{digital} of {pages} page(s) the publisher's own, "
                f"{plate} plate(s), {scanned} scanned")
    else:
        body = (f"{plate} of {pages} page(s) carry no text layer -- nothing "
                f"to locate words against")
    if kind == "digital" and scanned:
        # The Spink-advert shape. Said out loud, because a minority of
        # scanned pages in a born-digital issue is a real thing to know
        # about a page you are about to open, even though it loses the vote.
        body += " (a raster page with text over it is usually a full-page advert)"
    return VERDICT[kind], f"{body} [{where}]"


def resolve(arg):
    p = Path(arg)
    if not p.exists() and "/" not in arg and not arg.endswith(".md"):
        p = REPO_ROOT / "jons" / f"{arg}.md"
    return p


def main(argv):
    measure = "--measure" in argv
    argv = [a for a in argv if a != "--measure"]
    if len(argv) < 2 or argv[0] != "scan":
        print(__doc__)
        return 2
    findings = 0
    for arg in argv[1:]:
        path = resolve(arg)
        pdf = PDF_DIR / f"{path.stem}.pdf"
        if not pdf.exists():
            print(f"{path}: NO-SCAN  no {pdf.name} in {PDF_DIR}")
            findings += 1
            continue
        verdict, note = classify(pdf, measure=measure)
        print(f"{path}: {verdict}  {note}")
        findings += verdict != "SCAN"
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
