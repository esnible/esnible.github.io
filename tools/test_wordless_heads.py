#!/usr/bin/env python3
"""Checks for the wordless-heading screen's gates, verdicts and runs (#399).

The screen's claim is that "there is no word on this line" separates a table
or plate `pdfmd` promoted to a heading from the page furniture that legitimately
has no prose in it. Everything that claim rests on is a decision a count cannot
show: which lines are even looked at, what is stripped before anything is
counted, the two gates #416 earned with a page read, and what makes two
findings one defect.

Each is checked here against text written by hand, so no corpus, no PDF and no
spellchecker are needed:

    python3 tools/test_wordless_heads.py

Deliberately not checked here: that the corpus-wide count is what it was
measured to be. That is a corpus question, and the screen is its own cheap
proof -- `detect_wordless_heads.py screen --all` reads the whole corpus in a
fraction of a second.
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/restore-headings/scripts"))

import detect_wordless_heads as W              # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def fires(line, previous=""):
    """The verdict this line draws, or None."""
    hit = W.wordless(line, previous)
    return hit[0] if hit else None


def runs(body):
    """`[(verdict, lineno, run)]` from `scan` over one made-up file."""
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text(body, encoding="utf-8")
    md_dir = W.MD_DIR
    W.MD_DIR = tmp
    try:
        return [(f[0], f[1], f[3]) for f in W.scan("T")]
    finally:
        W.MD_DIR = md_dir


def main():
    print("the lines this screen looks at")
    ck("an ATX heading", fires("# \\>\\> C **«** *O* **g «** ***%***"),
       "WORDLESS")
    # Only a heading. The same characters in a paragraph are a legend, a
    # caption or a row of plate references, and none of those is this defect.
    ck("not a paragraph", fires("\\>\\> C **«** *O* **g «** ***%***"), None)
    ck("not a table row", fires("| C | « | O | g | % |"), None)

    print("\nwhat comes off before anything is counted")
    # `pdfmd`'s backslash is its own syntax, not the page's ink: counted raw,
    # the escapes are what make the line look like noise in the first place.
    ck("escapes", W.visible("# \\>\\> C **g**"), ">> C  g")
    ck("emphasis", W.visible("# ® e **® e** ***©***"), "® e  ® e   ©")
    # A marker quotes the bad reading on purpose, so its text is not the
    # page's and must not be counted as words -- nor as noise (#241, #343).
    ck("a comment", W.visible("# ^ i ^ ^ <!-- note: this reads ABCDEF -->"),
       "^ i ^ ^")
    ck("an image path", W.visible("# ^ i ^ ^ ![x](img/ONS_001_p7_fig1.png)"),
       "^ i ^ ^")

    print("\nthe two gates #416 earned the expensive way")
    # LABEL: a real figure sub-label or catalogue id is one or two tokens.
    ck("a sub-label is not damage", fires("# A."), None)
    ck("a catalogue id is not damage", fires("# I-XXIX-A-29"), None)
    ck("a bare number is not damage", fires("# 3"), None)
    ck("the floor is four tokens", W.MIN_TOKENS, 4)
    # SCRIPT: a transcribed legend is finished work. Its tokens are not Latin
    # words and never will be, so the wordless test fires on a correct line.
    ck("a transcribed legend", fires("# \u0627\u0644\u0633\u0644\u0637\u0627"
                                     "\u0646 \u0627\u0644\u0645\u0644\u0643"
                                     " \u0627\u0644\u0639\u0627\u062f\u0644"
                                     " \u0627\u0628\u0648"), None)
    ck("and a marker settling one", fires(
        "# ^ i ^ ^ <!-- script-guess reason=illegible at 150 dpi -->"), None)
    ck("a marker on the line above", fires(
        "# ^ i ^ ^", "<!-- script-ok reason=transcribed -->"), None)

    print("\nwhat else is not damage")
    # A heading with prose in it is a heading, however badly the OCR read it.
    ck("a real title", fires("# SIKH COINS OF THE LAHORE MINT"), None)
    ck("one word is enough", fires("# ^ ® Enlargements ^ ®"), None)
    ck("two letters are not a word", fires("# ^ No ^ ® ^"), "WORDLESS")
    # A denominations table's row is data, and data is not prose.
    ck("a row of figures", fires("# 104 281 732 895 1,250"), None)

    print("\nthe verdicts")
    ck("stroke and symbol noise", fires("# ^ i ^ ***^ ^***"), "WORDLESS")
    # Raw font codes the cmap could not decode are not an OCR reading of
    # anything, and the repair is #222's, not a page read.
    ck("raw font codes", fires("## \x07\x08 \x04 \x08 \x0e \x08 \x0f\x10"),
       "DEBRIS")

    print("\nwhat makes two findings one defect")
    # One destroyed grid emits a heading per cell.
    ck("blank-separated headings are one run",
       runs("# ^ ^ S ^\n\n# & w @ ®\n\n# T, / ^ )\n"),
       [("WORDLESS", 1, 1), ("WORDLESS", 3, 1), ("WORDLESS", 5, 1)])
    # Content between them is a different grid, or no grid at all.
    ck("a paragraph breaks the run",
       runs("# ^ ^ S ^\n\nThe hoard was found in 1962.\n\n# & w @ ®\n"),
       [("WORDLESS", 1, 1), ("WORDLESS", 5, 2)])
    # But a cell under the LABEL floor is the same damage, not a break: the
    # floor decides what is reported, never what a run is made of.
    ck("a sub-floor cell does not",
       runs("# ^ ^ S ^\n\n# @ ®\n\n# T, / ^ )\n"),
       [("WORDLESS", 1, 1), ("WORDLESS", 5, 1)])
    # A real heading between two grids is content, and it ends the run.
    ck("a real heading does",
       runs("# ^ ^ S ^\n\n## Hoard contents\n\n# & w @ ®\n"),
       [("WORDLESS", 1, 1), ("WORDLESS", 5, 2)])

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
