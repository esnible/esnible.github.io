#!/usr/bin/env python3
"""Checks for what makes a `docs/screens.tsv` row stale (#365).

A count is worth what neither the file **nor the screen's other inputs** have
done since. `survey.py` used to ask git one question -- when did
`jons/<STEM>.md` last change? -- so a word added to a dictionary, a row added
to `docs/exceptions.tsv` or an edit to a screen's own source left every count
drawn from it wrong, under a date that invited nobody to re-measure.

Three properties are checked here, each of which was a way to get this wrong:

* the two kinds of staleness are told apart, and a row outrun by both reports
  the stronger one;
* `stale_rows()` hands the ranking only the file-stale rows by default, since
  excluding a row because somebody added a dictionary word would empty the
  ranking on the day the corpus is being worked hardest;
* a screen's inputs are *derived* -- its own source, the repo-local modules it
  imports, and the data files `READS` names -- so a screen that grows a
  dependency does not quietly keep reporting fresh rows.

Pure functions over a table and a stubbed `git log`, so no corpus, no scan and
no second encoding are needed:

    python3 tools/test_staleness.py
"""
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def row(stem, screen, measured):
    return {"file": stem, "screen": screen, "rows": "1", "batch": "0",
            "excepted": "0", "blind": "", "measured": measured}


def with_stubs(edited, inputs, fn):
    """Run `fn` with `last_edited()` and `input_edited()` answering canned
    dates. Both are one `git log` in real life and neither is what is under
    test here -- the classification over their answers is."""
    real = survey.last_edited, survey.input_edited
    survey.last_edited = lambda: edited
    survey.input_edited = lambda: inputs
    try:
        return fn()
    finally:
        survey.last_edited, survey.input_edited = real


def main():
    print("two kinds of staleness, told apart")
    table = {
        # the file moved after the row was measured
        ("ONS_001", "glyphs"): row("ONS_001", "glyphs", "2026-01-01"),
        # the file held still; the dictionary behind the count did not
        ("ONS_002", "glyphs"): row("ONS_002", "glyphs", "2026-01-01"),
        # measured after everything that feeds it
        ("ONS_003", "glyphs"): row("ONS_003", "glyphs", "2026-03-01"),
        # outrun by both at once
        ("ONS_004", "glyphs"): row("ONS_004", "glyphs", "2026-01-01"),
        # a screen with no shared inputs at all, on a file nobody edited
        ("ONS_002", "markers"): row("ONS_002", "markers", "2026-01-01"),
    }
    edited = {"ONS_001": "2026-02-01", "ONS_004": "2026-02-01"}
    inputs = {"glyphs": ("dictionaries", "2026-02-01")}
    marks = with_stubs(edited, inputs, lambda: survey.staleness(table))

    ck("its own text moved", marks[("ONS_001", "glyphs")][0], "file")
    ck("the text that moved is named",
       marks[("ONS_001", "glyphs")][1], "jons/ONS_001.md")
    ck("an input moved under it", marks[("ONS_002", "glyphs")][0], "input")
    ck("the input that moved is named",
       marks[("ONS_002", "glyphs")][1], "dictionaries")
    ck("newer than both: not stale", ("ONS_003", "glyphs") in marks, False)
    # The stronger claim wins: a file edit leaves the count unbounded, so
    # reporting the dictionary instead would understate it.
    ck("outrun by both reports the file", marks[("ONS_004", "glyphs")][0],
       "file")
    ck("no inputs, no edit: not stale", ("ONS_002", "markers") in marks, False)

    print("\na measurement on the same day as the edit is not stale")
    # `%cs` is a date, not a timestamp, so same-day is the common case after a
    # pass that edits a file and re-measures it. Treating it as stale would
    # make every pass end on a table that reports itself out of date.
    same = {("ONS_005", "glyphs"): row("ONS_005", "glyphs", "2026-02-01")}
    ck("same-day file edit", with_stubs({"ONS_005": "2026-02-01"}, {},
                                        lambda: survey.staleness(same)), {})
    ck("same-day input edit",
       with_stubs({}, {"glyphs": ("dictionaries", "2026-02-01")},
                  lambda: survey.staleness(same)), {})

    print("\nthe ranking is handed the file-stale rows, and not the others")
    # `rank()` and `free_wins()` take the default. The reasoning is in
    # `stale_rows()`'s docstring: a file edit leaves a count unbounded, a
    # dictionary word moves it by what the change was worth.
    kinds = lambda ks: with_stubs(                            # noqa: E731
        edited, inputs, lambda: {(r["file"], r["screen"])
                                 for r in survey.stale_rows(table, ks)})
    ck("default is the file edits alone", kinds(("file",)),
       {("ONS_001", "glyphs"), ("ONS_004", "glyphs")})
    ck("both kinds when both are asked for", kinds(("file", "input")),
       {("ONS_001", "glyphs"), ("ONS_002", "glyphs"), ("ONS_004", "glyphs")})
    ck("asking for neither gets nothing", kinds(()), set())

    print("\nthe newest commit per input, from one `git log`")
    # `--name-only` prints a date line and then the files that commit touched,
    # newest first. A declared input may be a directory, so a file underneath
    # it counts as touching it -- and the first sighting wins, since a later
    # commit in the log is an older one in time.
    log = ("2026-02-01\n"
           "dictionaries/some-words.txt\n"
           "\n"
           "2026-01-15\n"
           "cspell.config.yaml\n"
           "dictionaries/some-words.txt\n"
           "\n"
           "2026-01-02\n"
           "docs/exceptions.tsv\n")
    real = survey.subprocess
    survey.subprocess = types.SimpleNamespace(
        run=lambda *a, **k: types.SimpleNamespace(stdout=log))
    try:
        got = survey.git_dates(["dictionaries", "cspell.config.yaml",
                               "docs/exceptions.tsv", "docs/never-committed"])
    finally:
        survey.subprocess = real
    ck("a directory is touched by a file under it",
       got.get("dictionaries"), "2026-02-01")
    ck("an exact path", got.get("cspell.config.yaml"), "2026-01-15")
    ck("an older commit does not overwrite a newer",
       got.get("docs/exceptions.tsv"), "2026-01-02")
    # Absent, not old: a path git has never seen has no date to be newer than
    # anything, and reading it as 1970 would mark every row stale forever.
    ck("a path git never saw gets no date",
       "docs/never-committed" in got, False)
    ck("nothing asked, nothing run", survey.git_dates([]), {})

    print("\na screen's inputs are derived, not declared")
    glyphs = survey.script_inputs("glyphs")
    ck("its own source is an input",
       any(p.endswith("detect_confused_glyphs.py") for p in glyphs), True)
    # Read out of the imports: a screen that grows a dependency on a shared
    # module must not keep reporting fresh rows across an edit to it.
    ck("a repo-local module it imports is an input",
       any(p.endswith("shared/exceptions.py") for p in glyphs), True)
    ck("what READS names is an input",
       set(survey.READS["glyphs"]) <= set(glyphs), True)
    # Every screen's `rows` command, at least, has to be found.
    ck("every screen has at least its own source",
       all(survey.script_inputs(sc) for sc in survey.SCREENS), True)
    # survey.py counts the lines a screen prints, so an edit to it can move a
    # number -- but every row in the table would then be stale on every edit
    # to the tool that reports staleness, which is a signal nobody can act on.
    ck("the survey tool itself is not an input",
       any(p.endswith("shared/survey.py")
           for sc in survey.SCREENS for p in survey.script_inputs(sc)), False)
    # The stdlib is not on disk here, so an `import re` must not be hunted
    # down as a sibling module.
    ck("only repo paths, no stdlib modules",
       all((ROOT / p).exists() for p in glyphs), True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
