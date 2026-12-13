#!/usr/bin/env python3
"""Checks that a comment in a Markdown line is not read as the page's text (#343).

`detect_headings.py` matches a line of the scan against a line of the Markdown,
fuzzily, because the two were OCR'd separately. An HTML comment left in the
Markdown line is therefore garble added to one side of that comparison -- and
a `head-ok`, the marker that records a finding read against the page and
rejected, is documented as something you may append to the line it excuses.
Appending it broke the match, so the finding the marker was written to settle
was *deleted* instead of settled, and the marker then reported `STALE` forever.

The invariant that failed is the first check here: **a `head-ok` naming a head
does not change the number of candidates**. It is invisible in the screen's own
summary unless you are watching the set-apart count, which is why it wants a
test rather than an eye.

Four shapes, all synthetic -- the scan side is a list of dicts, so no corpus,
no PDF and no render are needed. Run with the interpreter that has PyMuPDF and
numpy, which `detect_headings.py` imports:

    python3 tools/test_head_ok_placement.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/restore-headings/scripts"))

import detect_headings as dh                   # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def scan_line(text, **kw):
    """One line of the scan, as `visual_lines` + `mark_set_apart` leave it."""
    line = {"text": text, "page": 0, "y0": 0.0, "y1": 10.0, "x0": 72.0,
            "x1": 300.0, "underline": 0.0, "margin": 0.0, "bold": 0.0,
            "set_apart": False, "apart_by": "gap"}
    line.update(kw)
    return line


def verdicts(found):
    return [(f["verdict"], f.get("row")) for f in found]


# A head the typesetter set apart by point size alone: not underlined, not
# bold, not in capitals. The scan sets it apart, so it is a candidate; nothing
# marks it as a head, so the Markdown's `##` is reported OVERSET -- correctly,
# as far as the signals go, and wrongly as far as the page goes. That is the
# finding a reader settles with `head-ok`.
HEAD = "Lists Received and Auction News"
BODY_ABOVE = "The paragraph above the head runs to the full measure here."
BODY_BELOW = "The paragraph below the head also runs the full measure."
SIZE_ONLY = [scan_line(BODY_ABOVE, x1=500.0),
             scan_line(HEAD, set_apart=True),
             scan_line(BODY_BELOW, x1=500.0)]
MARKER = "<!-- head-ok Lists Received page=0 reason=set apart by size -->"


def run(md_lines, scan=SIZE_ONLY):
    """(verdicts, outstanding, settled, stale) for one Markdown, one scan."""
    found = dh.analyse(scan, md_lines)
    outstanding, settled, stale = dh.settle(found, "\n".join(md_lines),
                                            md_lines, "STEM")
    return verdicts(found), outstanding, settled, stale


def main():
    print("a head-ok does not change the number of candidates")
    base = [BODY_ABOVE, "", f"## {HEAD}", "", BODY_BELOW]
    plain, out, settled, stale = run(base)
    ck("the finding is there to settle", plain, [("OVERSET", 2)])
    ck("and nothing settles it yet", (len(out), len(settled)), (1, 0))

    for name, md_lines in (
            ("appended to the head's own line",
             base[:2] + [f"## {HEAD}  {MARKER}"] + base[3:]),
            ("on its own line above the head",
             base[:2] + [MARKER] + base[2:])):
        got, out, settled, stale = run(md_lines)
        # The count is what failed: the candidate vanished, rather than being
        # reported and excused, and the summary's set-apart column fell with
        # it. A verdict removes a finding from `outstanding`; it must never
        # remove it from `found`.
        ck(f"{name}: candidate count held",
           [v for v, _ in got], ["OVERSET"])
        ck(f"{name}: settled, not deleted",
           (len(out), [why.split(" at ")[0] for _, why in settled]),
           (0, ["head-ok"]))
        # The other half of the defect: a marker whose finding no longer
        # exists is reported STALE on stderr in every mode, `fix` included.
        # Deleting the finding therefore left a warning nobody could clear.
        ck(f"{name}: no STALE marker", stale, [])

    print("\na page marker on the line does not move the cut")
    # The same comparison, on the screen's other side: a head folded onto the
    # end of a paragraph, on a line that also carries a `page-start`. The
    # comment is blanked rather than removed, so the column the finding
    # carries still indexes the raw line that `apply` cuts.
    folded = [scan_line(BODY_ABOVE, x1=500.0),
              scan_line("BIBLIOGRAPHY", set_apart=True),
              scan_line(BODY_BELOW, x1=500.0)]
    for tail in ("", "  <!-- page-start page=3 -->"):
        md_lines = [f"{BODY_ABOVE} BIBLIOGRAPHY{tail}", "", BODY_BELOW]
        found = dh.analyse(folded, md_lines)
        ck(f"folded head found{' beside a page marker' if tail else ''}",
           verdicts(found), [("FOLDED", 0)])
        ck("the cut lands at the head",
           [f.get("col") for f in found], [len(BODY_ABOVE) + 1])
        new, applied = dh.apply(list(md_lines), found, "##", False)
        # The comment rides with the heading, which is where a `page-start`
        # belongs: the head is the page's first line.
        ck("the line is cut, and the comment kept",
           new[:3], [BODY_ABOVE, "", f"## BIBLIOGRAPHY{tail}"])

    print("\na comment is not an unclosed emphasis run")
    # `unmark` reads `**...**` as a marker only when the line ends in the
    # closing half. With a comment appended, it ended in `-->`, so a line that
    # is wholly a bold span came back OVERSET-EMPH -- which is in UNSAFE, so
    # the repair was refused rather than applied.
    long_head = "Lists Received and Auction News of the quarter"
    scan = [scan_line(BODY_ABOVE, x1=500.0),
            scan_line(long_head, set_apart=True),
            scan_line(BODY_BELOW, x1=500.0)]
    for tail in ("", " <!-- page-start page=3 -->"):
        md_lines = [BODY_ABOVE, "", f"**{long_head}**{tail}", "", BODY_BELOW]
        ck(f"bold span{' beside a page marker' if tail else ''} is OVERSET",
           verdicts(dh.analyse(scan, md_lines)), [("OVERSET", 2)])

    print("\nblanking preserves every column")
    line = f"{BODY_ABOVE} BIBLIOGRAPHY  {MARKER} and more"
    blanked = dh.blank_comments(line)
    ck("same length", len(blanked), len(line))
    ck("the comment is gone", "head-ok" in blanked, False)
    ck("what is outside it is not",
       blanked, line.replace(MARKER, " " * len(MARKER)))

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
