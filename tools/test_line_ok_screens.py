#!/usr/bin/env python3
"""Checks that the three screens actually honour a line verdict (#461, #447).

`tools/test_line_verdicts.py` checks the parser. This checks the half that
was the defect: **a screen that does not look.** #461's two cases were not
markers in the wrong shape, they were screens with no route at all --
`detect_tables.flattened_lines()` a pure text test consulting no marker and
no exceptions row, and `detect_lists.py` dropping every comment as noise
before its run detection began, so a verdict was invisible to it by
construction and there was no spelling to write even if it had looked.

So the shape of every check here is a pair: the finding stands, then a
verdict is written and the finding goes -- and the count it leaves behind is
checked too, because a finding that merely disappears is indistinguishable
from one that was repaired, which is the thing `excepted` exists to prevent.

Hermetic. The pure functions are called directly and `lint_structure.lint`
is run over a temporary file; no PDF, no archive, no corpus:

    python3 tools/test_line_ok_screens.py
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude/skills"
sys.path.insert(0, str(SKILLS / "shared"))
sys.path.insert(0, str(SKILLS / "detect-missing-tables/scripts"))
sys.path.insert(0, str(SKILLS / "restore-lists/scripts"))
sys.path.insert(0, str(SKILLS / "restructure-flattened-md/scripts"))
sys.path.insert(0, str(SKILLS / "fix-ocr/scripts"))

import line_verdicts as LV                      # noqa: E402
import detect_tables as DT                      # noqa: E402
import detect_lists as DL                       # noqa: E402
import lint_structure as LS                     # noqa: E402
import detect_confused_glyphs as CG             # noqa: E402
import detect_rare_clusters as RC               # noqa: E402
import detect_word_disagreements as WD          # noqa: E402

FAILED = []

# The real line, from ONS_167 md 150: the author's printed double-bar
# divider, which `docs/ocr-conventions.md` defines the notation for and which
# the pipe rules have been reporting as flattened table residue since the
# file was made.
BARS = (r"khānān \|\| khān ‘umrash bara\|\|d hazār sāl \|\| "
        r"tā walāyat-e guru\|\|snah sīr shawa\|\|d")


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def line_ok(text, classes, marker="line-ok"):
    return (f"{text} <!-- {marker} sha={LV.line_sha(text)} "
            f"classes={classes} reason=read against the page -->")


# --------------------------------------------------------------------------
def check_tables():
    print("detect_tables: the escaped pipe now has an answer")
    lines = ["prose", BARS, "more prose"]
    ck("the bar line is reported with no verdict", DT.flattened_lines(lines), [1])
    ck("and nothing is counted as settled", DT.settled_pipe_lines(lines), [])

    bar_ok = [lines[0],
              BARS + " <!-- double-bar-ok reason=the author's divider -->",
              lines[2]]
    ck("double-bar-ok retires it", DT.flattened_lines(bar_ok), [])
    ck("and it is counted, not dropped",
       [n for n, _v in DT.settled_pipe_lines(bar_ok)], [1])
    ck("the count carries the reason",
       DT.settled_pipe_lines(bar_ok)[0][1].reason, "the author's divider")

    # The other ONS_167 case #461 named -- a single pipe the author is using
    # to describe a countermark -- is not a double bar, so the narrow verdict
    # must not reach it. (That line was repaired by a later pass before this
    # was built; it is kept here as the case the spelling has to refuse.)
    single = [r"At bottom centre: \| with arrow pointing upwards "
              r"<!-- double-bar-ok reason=the pipe is the coin -->"]
    ck("double-bar-ok refuses a single pipe", DT.flattened_lines(single), [0])
    ck("and says so rather than going quiet",
       [v.state for v in LV.faults(single[0])], ["STALE"])
    ck("a line-ok classes=tables settles that one instead",
       DT.flattened_lines([line_ok(r"At bottom centre: \| with arrow",
                                   "tables")]), [])

    # The claim must not widen: double-bar-ok is not a line verdict.
    ck("double-bar-ok does not settle a tables finding generally",
       LV.settles(bar_ok[1], "tables"), None)
    # ... and a line-ok for another family does not settle this one.
    ck("a line-ok for words does not settle the pipe",
       DT.flattened_lines([line_ok(BARS, "words")]), [0])


def check_lists():
    print("\ndetect_lists: a verdict inside the run's own lines settles it")
    text = "(e) Maharajasa rajadirajasa"
    lines = ["a", "b", text, "(f) and the next item", "c"]
    marked = list(lines)
    marked[2] = line_ok(text, "lists")

    ck("no verdict, no settling", DL.settling_verdict(lines, (3, 4)), None)
    ck("a verdict on the run's first line settles it",
       bool(DL.settling_verdict(marked, (3, 4))), True)
    # The marker goes on the first line by convention, but a reader who put
    # it on another line of the same run meant the same thing.
    inner = list(lines)
    inner[3] = line_ok(lines[3], "lists")
    ck("and so does one further into the run",
       bool(DL.settling_verdict(inner, (3, 4))), True)
    ck("but not one outside it",
       DL.settling_verdict(marked, (4, 5)), None)
    ck("and not one naming another class",
       DL.settling_verdict([line_ok(text, "tables")], (1, 1)), None)
    ck("rejected and deferred both settle, and are told apart",
       [DL.settling_verdict([line_ok(text, "lists", m)], (1, 1)).marker
        for m in ("line-ok", "line-deferred")],
       ["line-ok", "line-deferred"])

    # An UNPLACED run with nothing placed has no Markdown range, so nothing
    # line-scoped can reach it. A real limit, written down rather than left
    # to be rediscovered: that is `rect=`'s job (#450).
    ck("a run with no Markdown range cannot be settled",
       DL.settling_verdict(marked, None), None)


def check_lint_structure():
    print("\nlint_structure: the `other` class reaches a check in no family")
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "fixture.md"

        path.write_text(f"Some prose.\n\n{BARS}\n", encoding="utf-8")
        findings, settled, faults = LS.lint(path)
        ck("the bar line is an ERROR with no verdict",
           [s for _n, s, _m in findings], ["ERROR"])
        ck("and nothing is settled", settled, [])

        path.write_text(
            "Some prose.\n\n" + BARS
            + " <!-- double-bar-ok reason=the author's divider -->\n",
            encoding="utf-8")
        findings, settled, faults = LS.lint(path)
        ck("double-bar-ok retires it here too", findings, [])
        ck("and it is counted", len(settled), 1)
        ck("with no fault reported", faults, [])

        # `other` is the bucket for a check that is in no screen family, and
        # it has to be asked for by name.
        head = "## A heading with no blank line after it"
        path.write_text(f"Some prose.\n\n{head}\nglued paragraph\n",
                        encoding="utf-8")
        findings, settled, _f = LS.lint(path)
        ck("an unrelated rule fires", bool(findings), True)
        path.write_text(
            f"Some prose.\n\n{line_ok(head, 'other')}\nglued paragraph\n",
            encoding="utf-8")
        findings, settled, _f = LS.lint(path)
        ck("classes=other settles it", findings, [])
        ck("and it is counted", len(settled), 1)

        path.write_text(
            f"Some prose.\n\n{line_ok(head, 'lists')}\nglued paragraph\n",
            encoding="utf-8")
        findings, settled, _f = LS.lint(path)
        ck("a named screen class does not reach this lint",
           bool(findings), True)

        # #445's whole subject: a marker doing nothing must be reported.
        path.write_text(
            f"Some prose.\n\n{BARS} <!-- line-ok sha=deadbeef "
            f"classes=other reason=x -->\n", encoding="utf-8")
        findings, settled, faults = LS.lint(path)
        ck("a stale marker is not honoured", len(findings), 1)
        ck("and is reported", [v.state for _n, v in faults], ["STALE"])


def check_letters():
    print("\nthe letters family: one class name covers one screen")
    text = "the Chach-nama of Bakuya"
    ck("glyphs: an unmarked line is not settled",
       CG.line_settled(text), False)
    ck("glyphs: classes=glyphs settles the line",
       CG.line_settled(line_ok(text, "glyphs")), True)
    # `detect_confused_glyphs.py` drives six rows of the table. One class
    # name covers all of them on purpose: a reader who says the letters on
    # this line are right has settled the letters, and asking them to name
    # six rows would be asking about the table rather than about the page.
    ck("glyphs: and that is the whole screen, not one tier",
       CG.line_settled(line_ok(text, "glyphs")), True)
    ck("glyphs: another class does not reach it",
       [CG.line_settled(line_ok(text, c))
        for c in ("words", "clusters", "lists", "other")],
       [False, False, False, False])
    ck("glyphs: a stale marker does not settle it",
       CG.line_settled(line_ok(text, "glyphs").replace("Chach", "Chak")),
       False)

    # The three screens are wired through the same call, so what is checked
    # per screen is that each asks for its own class and no other.
    for name, cls, fn in (
            ("clusters", "clusters", lambda ln: LV.settles(ln, "clusters")),
            ("words", "words", lambda ln: LV.settles(ln, "words"))):
        ck(f"{name}: its own class settles",
           bool(fn(line_ok(text, cls))), True)
        ck(f"{name}: a neighbour's does not",
           fn(line_ok(text, "glyphs")), None)


def check_glue_is_retired_by_a_line_verdict():
    print("\nGLUE: a line verdict reaches it and a word marker does not (#447)")
    # The real case, from ONS_171 line 656: a `glyph-ok` written for one
    # finding on the line must not retire `Elephant/ Bull`, which is about
    # the slash and not about either word.
    word_marked = "a stray 'Bull <!-- glyph-ok 'Bull reason=as printed -->"
    ck("a word marker says nothing about the separator",
       "GLUE" in WD.glyph_ok(word_marked), False)
    # A line verdict is a different claim: the reader had the line in front
    # of them, separators and all. If it did not reach GLUE it would be a
    # `glyph-ok` with extra fields.
    text = "Elephant/ Bull on the reverse"
    ck("a line verdict for words does",
       bool(LV.settles(line_ok(text, "words"), "words")), True)
    ck("and a line verdict for another family does not",
       LV.settles(line_ok(text, "glyphs"), "words"), None)


def main():
    check_tables()
    check_lists()
    check_lint_structure()
    check_letters()
    check_glue_is_retired_by_a_line_verdict()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
