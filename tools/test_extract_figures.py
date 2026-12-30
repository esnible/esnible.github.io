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

Hermetic: builds its own Markdown in a temporary directory, opens no PDF and
needs no `ONS_ARCHIVE_DIR`.

    python3 tools/test_extract_figures.py
"""
import importlib.util
import pathlib
import sys
import tempfile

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
          "/assets/figures/ZZ_001/p05-04.jpg" in out, True)
    check("the described figure carries its description as alt text",
          "![five symbols](" in out, True)
    check("an undescribed figure has empty alt text", "![](" in out, True)
    # 420 - 100 = 320 pt, times 4/3
    check("the width is the printed width in CSS pixels",
          'p02-01.jpg){: .figure width="427"}' in out, True)

    print("running it twice")
    mod.cmd_link(type("A", (), {"stem": "ZZ_001"})())
    check("a second run changes nothing", md_path.read_text(), out)

    print("after a rect is re-measured")
    md_path.write_text(md_path.read_text().replace(
        "rect=100,477,420,518", "rect=100,477,260,518"))
    mod.cmd_link(type("A", (), {"stem": "ZZ_001"})())
    again = md_path.read_text()
    check("the stale width is replaced, not left behind",
          'p02-01.jpg){: .figure width="213"}' in again, True)
    check("re-linking does not duplicate the image", again.count("!["), 5)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
