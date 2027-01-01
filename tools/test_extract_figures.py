#!/usr/bin/env python3
"""`extract_figures.py` reads and rewrites the markers without losing count.

The bug this exists for cost an afternoon and would have been published. The
marker pattern ended

    (?:\\s*--\\s*(.*?))?\\s*-->

to pick up a marker's trailing description. The description group is optional
and lazy, so on a marker with no description -- `<!-- figure page=4 rect=... -->`
-- the `--` matched the first two characters of that marker's own `-->`, the
`>` was left over, and the group then backtracked and ran on until it found a
`-->` somewhere later in the line. One match swallowed two markers and the
table cells between them. On IS_001 it found 77 markers where there are 131,
and because a figure's stored name is `p<page>-<its place on the page>`, every
file name after the first swallowed pair was silently wrong.

Nothing downstream could have caught it: 77 crops is a plausible number, each
one is a real piece of the page, and the contact sheet showed 77 pictures that
all looked like figures. The only witness is the count.

So the checks here are about counting and placing, not about pixels:

* a marker with no description does not swallow the next marker;
* several markers in one table row are counted separately, in order;
* a figure's name is its place among **all** the markers on its page, so that
  supplying a missing rect does not renumber the files beside it;
* `link` puts the image where the placeholder was, keeps the marker, and
  leaves the file alone when run a second time;
* `link` run after a rect has been re-measured updates the stored width
  instead of leaving one that describes the old crop.

Two later checks are about pixels after all, because two later changes are:

* `crop` takes its margin from the page where nothing is beside the figure
  and paints it white where a rule is, **per side** -- so a cell with a
  column separator down its left still gets real page above, below and right;
* what a figure is stored as is one `Store`, shared by `extract` and `sheet`,
  and recorded per file -- so the review is of the thing that is published.

Hermetic: builds its own Markdown in a temporary directory, draws its own
one-page PDF in memory, and needs no `ONS_ARCHIVE_DIR`.

    python3 tools/test_extract_figures.py
"""
import importlib.util
import pathlib
import sys
import tempfile

import fitz
import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
FAILED = []


def load():
    spec = importlib.util.spec_from_file_location(
        "extract_figures", HERE / "extract_figures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(name, got, want):
    if got == want:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name}\n         got  {got!r}\n         want {want!r}")
        FAILED.append(name)


# A row in the shape the catalogue tables use: six markers, two of them with a
# description, two with no rect, all on one line.
ROW = (
    "| 8 | c.459-411 | *[figure]* <!-- figure page=5 rect=273.1,103.5,300.5,131.6 --> "
    "| *[figure]* <!-- figure page=5 rect=306.5,102.2,334.5,134.7 --> "
    "| *[figure]* <!-- figure page=5 --> "
    "| *[figure]* <!-- figure page=5 rect=377.8,100.8,412.6,131.0 -- the bull --> "
    "| *[figure]* <!-- figure page=5 --> "
    "| several small marks |\n")
DOC = ("# Heading\n\n"
       "*[figure]* <!-- figure page=2 rect=100,477,420,518 -- five symbols -->\n\n"
       + ROW +
       "\n*[figure]* <!-- figure page=5 rect=10,10,20,20 -->\n")


# A page with one black square and a ruled line three points to the left of
# it. The square stands for a drawing whose strokes run past the rect; the
# line stands for a catalogue's column separator, near enough to land in the
# margin and far enough off not to be read as part of the drawing. (Closer
# than that and `rules()` loses it along the square's own rows, where the
# drift dilation welds the two together and the thinness test then throws
# both away -- which is the mask working, not a bug, and is why this page
# keeps them a clear three points apart.)
SQUARE = (200.0, 300.0, 260.0, 360.0)
RULE_X = 197.0


def one_page_pdf():
    doc = fitz.open()
    pg = doc.new_page(width=420, height=600)
    pg.draw_rect(fitz.Rect(*SQUARE), color=(0, 0, 0), fill=(0, 0, 0))
    pg.draw_line(fitz.Point(RULE_X, 250), fitz.Point(RULE_X, 420),
                 color=(0, 0, 0), width=1.0)
    return doc


def pixels(mod, tmp):
    """The margin: cut from the page, except on a side a rule runs down."""
    print("the crop margin")
    doc = one_page_pdf()
    scan = mod.Scan(doc)
    # The rect sits on the square's left edge and two points inside it on the
    # other three, so the drawing continues into three of the four rings and
    # the rule lies in the fourth.
    rect = (SQUARE[0] - 1, SQUARE[1] + 2, SQUARE[2] - 2, SQUARE[3] - 2)
    check("the rule is found on the left of the ring and nowhere else",
          mod.ruled_sides(scan, 0, rect, mod.MARGIN), {"left"})
    check("the square is ink, not a rule",
          bool(scan.rule(0)[int(330 * mod.SCALE), int(230 * mod.SCALE)]), False)
    check("no ring, no sides", mod.ruled_sides(scan, 0, rect, 0.0), set())
    check("no scan, no sides", mod.ruled_sides(None, 0, rect, mod.MARGIN), set())

    pad = round(mod.MARGIN * mod.SCALE)
    old = np.asarray(mod.crop(doc, 0, rect, mod.MARGIN))
    new = np.asarray(mod.crop(doc, 0, rect, mod.MARGIN, scan))
    check("the painted border is white on all four sides",
          [int(old[0, 0]), int(old[0, -1]), int(old[-1, 0]), int(old[-1, -1])],
          [255, 255, 255, 255])
    # MuPDF rounds a clip out to whole pixels, so cutting the widened rect
    # and padding the narrow one do not agree on a size by themselves -- here
    # two pixels apart. They have to: `link` writes a width per figure into
    # the Markdown from the rect, and the two must not drift.
    check("the cut keeps the size the painted border had, exactly",
          new.shape, old.shape)
    check("the ruled side is still painted white",
          int(new[:, :pad].min()), 255)
    check("the three clear sides carry the page's own ink",
          [int(new[pad:-pad, -pad:].min()), int(new[:pad, pad:-pad].min()),
           int(new[-pad:, pad:-pad].min())], [0, 0, 0])
    check("which the painted border had erased",
          [int(old[pad:-pad, -pad:].min()), int(old[:pad, pad:-pad].min())],
          [255, 255])
    # A rect in clear paper: nothing to paint, and the whole ring is page.
    check("a figure with no rule near it keeps no painted side",
          mod.ruled_sides(scan, 0, (40.0, 40.0, 100.0, 100.0), mod.MARGIN),
          set())


def storing(mod, tmp):
    """`Store`: what a figure is written as, and where that is written down."""
    print("what a figure is stored as")
    grey = Image.fromarray(np.array([[0, 100, 170, 255]], np.uint8))
    check("grey is the crop untouched",
          list(np.asarray(mod.Store().render(grey))[0]), [0, 100, 170, 255])
    check("bilevel cuts at its threshold",
          list(np.asarray(mod.Store("bilevel", 160).render(grey))[0]),
          [0, 0, 255, 255])
    check("four levels keep a faint element as a grey",
          list(np.asarray(mod.Store("levels", 4).render(grey))[0]),
          [0, 85, 170, 255])
    check("the default is named in the summary `extract` prints",
          str(mod.Store()), f"WebP lossy q{mod.QUALITY}")

    tsv = tmp / "figure-render.tsv"
    check("a file with no row gets the default",
          mod.read_stores(tsv).get("ZZ_001"), None)
    mod.write_store("ZZ_001", mod.Store("bilevel", 190), tsv)
    mod.write_store("ZZ_002", mod.Store("levels", 4), tsv)
    back = mod.read_stores(tsv)
    check("a recorded choice comes back as it went in",
          [str(back["ZZ_001"]), str(back["ZZ_002"])],
          ["WebP lossless, bilevel at 190",
           "WebP lossless, 4 grey levels"])
    mod.write_store("ZZ_001", mod.Store(), tsv)
    check("recording again replaces the row rather than adding one",
          len(mod.read_stores(tsv)), 2)
    check("and the replacement is what is read back",
          str(mod.read_stores(tsv)["ZZ_001"]), f"WebP lossy q{mod.QUALITY}")


def main():
    mod = load()
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "jons").mkdir()
    mod.MD_DIR = tmp / "jons"
    mod.FIG_DIR = tmp / "assets" / "figures"
    md_path = mod.MD_DIR / "ZZ_001.md"
    md_path.write_text(DOC)

    print("counting and placing")
    _, marks = mod.read_markers("ZZ_001")
    check("every marker is found", len(marks), 7)
    check("the undescribed marker does not swallow its neighbour",
          [m.page for m in marks], [2, 5, 5, 5, 5, 5, 5])
    check("a row's markers are numbered in order",
          [m.name for m in marks],
          ["p02-01", "p05-01", "p05-02", "p05-03",
           "p05-04", "p05-05", "p05-06"])
    check("a rectless marker still takes its number",
          [m.name for m in marks if m.rect is None], ["p05-03", "p05-05"])
    check("a description is read, and only its own",
          [m.desc for m in marks if m.desc],
          ["five symbols", "the bull"])
    check("the markers in one row are in one line",
          len({m.line for m in marks[1:6]}), 1)

    print("linking")
    mod.cmd_link(type("A", (), {"stem": "ZZ_001"})())
    out = md_path.read_text()
    check("every marker with a rect got an image", out.count("!["), 5)
    check("the two without a rect kept their placeholder",
          out.count(mod.PLACEHOLDER), 2)
    check("the markers survive", out.count("<!-- figure page="), 7)
    check("the image is named for its marker",
          f"/assets/figures/ZZ_001/p05-04{mod.STORED_EXT}" in out, True)
    check("the described figure carries its description as alt text",
          "![five symbols](" in out, True)
    check("an undescribed figure has empty alt text", "![](" in out, True)
    # 420 - 100 = 320 pt, times 4/3
    check("the width is the printed width in CSS pixels",
          f'p02-01{mod.STORED_EXT}){{: .figure width="427"}}' in out, True)

    print("running it twice")
    mod.cmd_link(type("A", (), {"stem": "ZZ_001"})())
    check("a second run changes nothing", md_path.read_text(), out)

    print("after a rect is re-measured")
    md_path.write_text(md_path.read_text().replace(
        "rect=100,477,420,518", "rect=100,477,260,518"))
    mod.cmd_link(type("A", (), {"stem": "ZZ_001"})())
    again = md_path.read_text()
    check("the stale width is replaced, not left behind",
          f'p02-01{mod.STORED_EXT}){{: .figure width="213"}}' in again, True)
    check("re-linking does not duplicate the image", again.count("!["), 5)

    pixels(mod, tmp)
    storing(mod, tmp)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
