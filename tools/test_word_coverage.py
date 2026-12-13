#!/usr/bin/env python3
"""Checks for the coverage the `words` screen reports about itself (#362).

The defect #362 describes is not that the screen declines to read a region it
cannot align -- that restraint is correct -- but that declining left no trace,
so a region nobody screened was indistinguishable from a region both encodings
agreed on. What is checked here is therefore the distinction itself: that a
token with no counterpart is counted, that a token a tier *did* look at is not,
and that "nobody asked" never reads as zero.

Pure functions of two strings and of one table row, so no corpus and no second
encoding are needed:

    python3 tools/test_word_coverage.py

Related and deliberately not checked here: that adding the measurement did not
change which findings the screen reports. That is a corpus question and the
cheap proof is the table -- re-measure `words` and check columns 1-5 of
`docs/screens.tsv` are unchanged, which is how the change was verified.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import detect_word_disagreements as D          # noqa: E402
import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def coverage(ours, theirs):
    return D.disagreements(ours, theirs)[1]


def main():
    print("agreement is not blindness")
    # The case the whole issue is about: a screen must not report the same
    # thing here as it does for a passage their encoding never had.
    same = "The dirham was struck at Balkh in the year of the flood.\n"
    cov = coverage(same, same)
    ck("identical texts: nothing blind", cov.blind, 0)
    ck("identical texts: tokens counted", cov.tokens, 12)

    print("\na verdict is not blindness")
    # One token differs and their side has a counterpart for it. Whatever the
    # tiers make of it, a tier was offered it, so it is not blind.
    ours = "The dirham was struck at Balkh in the year of the flood.\n"
    theirs = "The dirham was struck at Balhk in the year of the flood.\n"
    ck("one substitution: nothing blind", coverage(ours, theirs).blind, 0)

    print("\na passage their encoding has not got")
    # Their side keeps the opening and drops the rest. `refine()` pairs at most
    # two of ours per one of theirs and never reuses a token, so our tokens
    # beyond that bound provably had nothing to be compared against.
    body = " ".join(f"word{i}" for i in range(60))
    ours = f"Opening line here.\n\n{body}\n"
    theirs = "Opening line here.\n"
    cov = coverage(ours, theirs)
    ck("dropped passage: counted as gone", cov.gone > 0, True)
    ck("dropped passage: none counted as wide", cov.wide, 0)
    ck("dropped passage: blind is gone plus wide", cov.blind, cov.gone + cov.wide)
    ck("dropped passage: bounded by the whole file", cov.blind <= cov.tokens, True)
    # The bound is `n - 2m` over the region, so it can never exceed the number
    # of our tokens that have no counterpart, and is a lower bound on it.
    ck("dropped passage: at most the dropped words", cov.blind <= 60, True)

    print("\nthe share a reader is shown")
    ck("gone and wide sum to blind", D.Coverage(10, 7, 4, 3).blind, 7)

    print("\nan unasked question is not a zero")
    # `survey.py`'s side of it. An empty column must not read as "the oracle
    # covered everything", which is the strongest claim the screen can make.
    ck("empty column: no answer", survey.blind_share({"blind": ""}), None)
    ck("absent column: no answer", survey.blind_share({}), None)
    ck("measured zero: an answer", survey.blind_share({"blind": "0/500"}),
       (0, 500, 0.0))
    ck("measured share", survey.blind_share({"blind": "50/500"}), (50, 500, 0.1))
    # A row for any other screen carries no coverage and must not acquire one.
    ck("another screen's row", survey.blind_share(
        {"file": "X", "screen": "glyphs", "rows": "3", "blind": ""}), None)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
