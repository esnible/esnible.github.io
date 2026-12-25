#!/usr/bin/env python3
"""Checks for the eaten-decimal screen's anchor, verdicts and stdout (#478).

The screen's whole claim is that `\\d{1,3} \\d{1,3}` is unusable and the same
shape with a unit after it is not -- on ONS_167 that cut 90 candidates to 46
and every one of the 46 was the defect. Everything that claim rests on is a
decision a corpus count cannot show: which shapes the unit lookahead keeps
out, what is blanked before anything is matched, which witness a verdict is
drawn from, and that `rows` prints findings and nothing else.

Each is checked here against text written by hand, so no corpus, no PDF and
no spellchecker are needed:

    python3 tools/test_eaten_decimals.py

Deliberately not checked here: that the corpus-wide count is what it was
measured to be. That is a corpus question and the screen is its own cheap
proof -- it reads the whole of `jons/` in a couple of seconds.
"""
import io
import contextlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import detect_eaten_decimals as D              # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def sites(text):
    """`[(a, b)]` the screen reports, in file order."""
    return [(f[1], f[2]) for f in D.findings(text)]


def verdict(text):
    return [f[3] for f in D.findings(text)]


def captured(fn, *a, **k):
    """`(rc, stdout, stderr)` of one of the screen's commands."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(*a, **k)
    return rc, out.getvalue(), err.getvalue()


def main():
    print("the unit is the anchor -- what it keeps out")
    # The four shapes #478 measured on ONS_167, which a bare `\d \d` matches
    # and the defect never looks like. Each is the reason the unit is there.
    ck("a telephone number", sites("ring ++962 6 461 8165 for details"), [])
    ck("a postcode", sites("at HS8 5SJ in the Hebrides"), [])
    ck("an ISBN", sites("ISBN 0 9524144 2 2 (paperback)"), [])
    ck("a list of regnal years", sites("in years 452, 453 454 of the era"), [])
    # And what it keeps in, with each unit of the measured list.
    ck("grams", sites("weighed 2 52 grams"), [("2", "52")])
    ck("a bare g", sites("weigh 9 2, 9 3 and 10 2 g"),
       [("10", "2")])
    ck("mm", sites("measured 36 5 mm across"), [("36", "5")])
    ck("per cent", sites("of 11 5% silver"), [("11", "5")])
    ck("no space before the unit", sites("(15mm, 2 4g) was found"),
       [("2", "4")])
    ck("a comma between site and unit", sites("about 3 45, g of metal"),
       [("3", "45")])
    # `grains`, `cm` and `kg` are deliberately outside the anchor: the
    # population behind them was never read, and a widened anchor would be an
    # unmeasured rule wearing a measured one's precision.
    ck("grains is out of the anchor", sites("of 220 15 grains weight"), [])

    print()
    print("the lookbehind and lookahead keep a group whole")
    # A longer number's tail is not a first group, and a range is not a site.
    ck("not the tail of a longer number", sites("of 1234 56 g"), [])
    ck("not across a decimal point", sites("of 4.235 6 g"), [])
    # A range's far end is declined by the lookbehind, and that is a known
    # limit of the measured anchor rather than a decision taken here: in
    # `0 63-0 78 g` both weights have lost their point and only the first is
    # reportable at all, the second having a `-` where its witness would be.
    ck("the far end of a range", sites("of 0 63-0 78 g"), [])
    ck("not a four-digit second group", sites("of 2 9645 g"), [])

    print()
    print("what is not read at all")
    # A `<!-- OCR: ... -->` placeholder holds exactly the digits this screen
    # keys on, so a screen that read its own apparatus would report it.
    ck("an HTML comment", sites("ok <!-- OCR: weighed 2 52 g -->"), [])
    ck("a fenced block", sites("```\nweighed 2 52 g\n```\n"), [])
    # A ruled table's cells are already columns of digits.
    ck("a pipe-table row", sites("| no | 2 52 g | Delhi |"), [])
    ck("but not a line that merely holds a pipe",
       sites("the weight 2 52 g | see note"), [("2", "52")])
    # Blanking rather than deleting, so a line number stays true.
    ck("blanking keeps the line number",
       [f[0] for f in D.findings("<!-- OCR: x -->\n\nweighed 2 52 g\n")], [3])

    print()
    print("the witness each verdict is drawn from")
    ck("no sibling at all", verdict("weighed 2 52 grams"), ["OPEN"])
    ck("a sibling with a unit",
       verdict("the standard is 2.52 g, and this weighed 2 52 grams"),
       ["SIBLING"])
    ck("a sibling that is not a measurement",
       verdict("see type 2.52 below; it weighed 2 52 grams"), ["ECHO"])
    # A substring is not an occurrence: neither of these speaks for the site.
    ck("not inside a longer number",
       verdict("the canonical 2.5234 g and this 2 52 grams"), ["OPEN"])
    ck("not inside a type number",
       verdict("type 993.2.52 and this 2 52 grams"), ["OPEN"])

    print()
    print("the expression flag -- where a second mark is in play")
    expr = lambda t: [f[4] for f in D.findings(t)]           # noqa: E731
    ck("an equals in the clause",
       expr("a canonical dinar (4 235-6 = 0 706 g) during"), [True])
    ck("a division sign", expr("4.464 ÷ 6 makes 0 744 g here"), [True])
    ck("the word ratio", expr("the decreed ratio gives 2 1 g of it"), [True])
    # A hyphen between digits is a range four times in five, measured over
    # the corpus, so it is not a flag on its own.
    ck("a bare range is not an expression",
       expr("weights of 9 42 g across the 0 63-0 78 g range"), [False])
    ck("ordinary prose is not", expr("the coin weighed 2 52 grams"), [False])
    # The window is the site's neighbourhood, not the whole line: `pdfmd`
    # flattens a printed paragraph onto one line.
    far = "x = 1. " + "word " * 40 + "weighed 2 52 grams"
    ck("an equals a paragraph away is not", expr(far), [False])

    print()
    print("a verdict already read off the page")
    # `marker_vocab.arguments()` splits on whitespace, so a site's two groups
    # are two arguments and adjacency is the test.
    ck("a glyph-ok retires its own site",
       sites("in years 452 453 g <!-- glyph-ok 452 453 page=17 -->"), [])
    ck("but not a different site on the line",
       sites("452 453 g and 9 42 g <!-- glyph-ok 452 453 page=17 -->"),
       [("9", "42")])
    # A lone digit argument belongs to whichever screen wrote it (#446).
    ck("a lone digit argument settles nothing",
       sites("weighed 2 52 g <!-- glyph-ok 52 page=17 -->"), [("2", "52")])
    ck("a marker whose site has gone is stale",
       D.stale_markers("the hoard <!-- glyph-ok 452 453 page=17 -->", []),
       [(1, "452", "453")])
    ck("a marker still doing its job is not",
       D.stale_markers("452 453 g <!-- glyph-ok 452 453 page=17 -->", []), [])

    print()
    print("the stdout contract (#476, #300)")
    rc, out, err = captured(D.cmd_rows, "T", "weighed 2 52 grams\n")
    ck("rows exits 1 with findings", rc, 1)
    ck("rows prints one line a finding", len(out.rstrip("\n").split("\n")), 1)
    ck("rows prints crop_sheets' three fields", out.count("\t"), 2)
    rc, out, err = captured(D.cmd_rows, "T", "nothing to see here\n")
    ck("rows exits 0 clean", rc, 0)
    ck("rows says nothing when clean", out, "")
    rc, out, err = captured(D.cmd_rows, "T",
                            "the hoard <!-- glyph-ok 452 453 page=17 -->\n")
    ck("a STALE marker stays off stdout", out, "")
    ck("... and is said on stderr", "STALE" in err, True)
    # Exit 2 is *not measured* and must never be 0 or 1: `survey.py` reads
    # both as measurements and would stamp a fresh date on a file nobody
    # screened (#300).
    ck("a missing file exits 2",
       captured(D.main, ["x", "rows", "jons/NO_SUCH.md"])[0], 2)
    ck("an unknown command exits 2", captured(D.main, ["x", "wibble", "T"])[0], 2)
    ck("no command at all exits 2", captured(D.main, ["x"])[0], 2)
    rc, out, err = captured(D.main, ["x", "wibble", "T"])
    ck("the usage text is on stderr", out, "")
    ck("... and it is the docstring", "Usage:" in err, True)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
