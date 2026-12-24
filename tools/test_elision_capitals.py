#!/usr/bin/env python3
"""Checks for ELISION, the French `l'` read as a capital `I` (#413).

`Monnaies de I'Islam` is `Monnaies de l'Islam`. The glyphs screen's CAPITAL
rule cannot see it -- the apostrophe breaks the `[a-z][A-Z]` adjacency it
needs -- and neither can cspell, which splits the token at the apostrophe and
books `Islam` as the word it is. So the shape is the whole oracle, and that
makes this the one label in the screen whose finding carries its own reading.

A shape that is the whole oracle has to refuse by shape too, which is what
most of these checks are about. Three things wear this one and are not it:

- **a digit.** `I'A` is a fraction, `I'E` a longitude, `I'S` a footnote
  number; in each the `I` is a `1`. They are refused by length, because a
  French article elides before a word and not before a letter.
- **a machine address.** `I'Sisan.rr.com` is an e-mail whose `@` was read as
  `I'` -- a real confusion, and a different one. Refused by the domain
  running straight on from the token.
- **an apostrophe that is a real `ayn`.** `I'timad` and `I'jaz` are correctly
  printed. Refused by the capital, which is why the lowercase tail is out of
  the class altogether.

Two findings here are *not* French and are findings all the same, so they are
checked: `Dhu I'Majdayn` is `Dhu'l-Majdayn` and `I'Hzb zydf` is an Aksumite
Ge'ez legend. In both the letter is `l` and in neither is the substitution the
whole repair -- which is the standing rule for this screen, not an exception
to it.

Hermetic: no corpus, no PDF, no spellchecker. ELISION asks nothing outside the
line it is reading, so unlike the VOWEL checks beside it there is not even a
lexicon to stand in for one.

    python3 tools/test_elision_capitals.py

Deliberately not checked here: the corpus-wide count and the tier's precision
on real text. Both are corpus questions, and the screen re-measures them in
seconds -- it opens no PDF and shells out to nothing.
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import detect_confused_glyphs as CG            # noqa: E402
import exceptions as EX                        # noqa: E402
import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def elisions(line):
    """The ELISION tokens reported on one line."""
    return [f[2] for f in CG.scan_text(line, lexicon={}) if f[0] == "ELISION"]


def detail(line):
    return [f[3] for f in CG.scan_text(line, lexicon={}) if f[0] == "ELISION"]


def labels(line):
    return sorted({f[0] for f in CG.scan_text(line, lexicon={})})


def main():
    print("-- the defect")
    ck("a French title", elisions("Monnaies de I'Islam et du Proche-Orient"),
       ["I'Islam"])
    ck("several on one line",
       elisions("the exhibition 'De I'Indus a I'Oxus - Archeologie de I'Asie"),
       ["I'Indus", "I'Oxus", "I'Asie"])
    ck("the reading is the detail",
       detail("Contremarques et surfrappes dans I'Antiquite grecque"),
       ["l'Antiquite"])

    # The token that settled the tail. An ASCII tail cannot match this at
    # all: `\b` after `Acad` is not a boundary, because `é` is a word
    # character, and the match fails outright rather than matching short.
    print()
    print("-- accents are the normal case in a French bibliography")
    ck("an accented tail", elisions("public par I'Académie Imperiale"),
       ["I'Académie"])
    ck("an accented tail mid-word",
       elisions("Histoire et Cultes de I'Asie Centralepréislamique"),
       ["I'Asie"])
    ck("an accented capital after the apostrophe",
       elisions("publie par I'École des Chartes"), ["I'École"])
    ck("and its reading keeps the accent",
       detail("publie par I'École des Chartes"), ["l'École"])

    print()
    print("-- not French, and findings all the same")
    ck("an Arabic genitive", elisions("'al-Ma'mun, Dhu I'Majdayn' above"),
       ["I'Majdayn"])
    ck("an Aksumite Ge'ez legend",
       elisions("the legend reads from behind the neck *I'Hzb zydf*"),
       ["I'Hzb"])

    print()
    print("-- a digit, refused by length")
    ck("a fraction", elisions("they equate roughly to the *I'A* piastre"), [])
    ck("a longitude", elisions("Banavasi (14\" 33'N 75\" I'E) is a small town"),
       [])
    ck("a footnote number", elisions("*Ibid 81 85* I'S Meanwhile the Georgian"),
       [])

    print()
    print("-- a machine address, refused by the domain")
    ck("an e-mail whose @ was read as I'",
       elisions("fax ++I 9441; scordry I'Sisan.rr.com) catalogue 122"), [])
    # The lookahead is a dot with no space after it, so ordinary sentence
    # punctuation is untouched. This is the check that says the domain gate
    # did not cost the class its sentence-final members.
    ck("an elision ending a sentence still reports",
       elisions("ancien carrefour entre I'Est. The exhibition closed"),
       ["I'Est"])

    print()
    print("-- English, and an apostrophe that is a real ayn")
    for line, why in [("I've seen the coin", "I've"),
                      ("I'm told it is a forgery", "I'm"),
                      ("I'll publish it in due course", "I'll"),
                      ("in all the years I's been collecting", "I's"),
                      ("the tomb of I'timad al-Dawla", "I'timad"),
                      ("the doctrine of I'jaz al-Qur'an", "I'jaz")]:
        ck(why, elisions(line), [])
    ck("a correctly printed capital L",
       elisions("L'Islam et L'Aomos bactrien"), [])

    print()
    print("-- the other labels do not also claim it")
    # CAPITAL needs `[a-z][A-Z]` adjacency and the apostrophe breaks it;
    # VOWEL needs the damaged letter in the second slot and here it is the
    # first. If either starts matching, two rows are counting one token and
    # neither can be measured against the other -- #413's whole reason for a
    # row per class.
    ck("I'Oxus is ELISION and nothing else",
       labels("De I'Indus a I'Oxus"), ["ELISION"])
    ck("I'Académie is ELISION and nothing else",
       labels("public par I'Académie Imperiale"), ["ELISION"])

    print()
    print("-- a verdict settles it")
    ck("a glyph-ok marker naming the token",
       elisions("de I'Islam <!-- glyph-ok I'Islam reason=the page prints it -->"),
       [])
    ck("a glyph-ok marker naming the label",
       elisions("de I'Islam <!-- glyph-ok ELISION reason=a house convention -->"),
       [])
    ck("a marker naming something else does not",
       elisions("de I'Islam <!-- glyph-ok I'Oxus reason=elsewhere -->"),
       ["I'Islam"])

    # The tier's exceptions namespace is its own, for the reason given on
    # EXCEPT_SCREEN: a verdict that `DTn` is really printed says nothing
    # about a French article, and vice versa.
    ck("the tier's exceptions namespace is its own",
       (CG.EXCEPT_SCREEN.get("ELISION"), CG.EXCEPT_SCREEN.get("VOWEL"),
        CG.EXCEPT_SCREEN.get("CAPITAL", CG.EXCEPT_DEFAULT)),
       ("elisions", "vowels", "glyphs"))

    finding = ("ELISION", 1, "I'Islam", "l'Islam", "Monnaies de I'Islam")
    routed = CG.EXCEPT_SCREEN.get(finding[0], CG.EXCEPT_DEFAULT)

    def left(filed_under):
        """Findings outstanding when the only row is `filed_under`'s."""
        with tempfile.TemporaryDirectory() as d:
            table = pathlib.Path(d) / "exceptions.tsv"
            table.write_text(
                f"ONS_122\t{filed_under}\tfile\tI'Islam\tours\tprinted\n",
                encoding="utf-8")
            out, _, _ = EX.settle([finding], lambda f: f[2],
                                  routed, "ONS_122", table=table)
            return len(out)

    ck("an `elisions` row settles the finding", left("elisions"), 0)
    ck("a `glyphs` row does not", left("glyphs"), 1)
    ck("a `vowels` row does not", left("vowels"), 1)

    print()
    print("-- the gate, and the trap that comes with being in it")
    ck("the label exists", "ELISION" in CG.LABELS, True)
    ck("and is in the default gate", "ELISION" in CG.DEFAULT_LABELS, True)

    # #470's bug, in general form. A label in the default gate is reported by
    # any invocation that passes no `--only`, and the `glyphs` survey row is
    # exactly such an invocation -- so a new tier is absorbed into a row that
    # already counts orders of magnitude more, silently, and the separate row
    # it was given stops meaning anything. That happened once, to VOWEL, and
    # it was found by diffing the table rather than by reading the code.
    #
    # Written against the registry rather than against a list of names, so
    # the next label to earn a row of its own is covered by it before anyone
    # thinks to come back here.
    cmd = survey.SCREENS["glyphs"]["rows"]
    skipped = {cmd[i + 1] for i, a in enumerate(cmd)
               if a == "--skip" and i + 1 < len(cmd)}
    gated_own_row = {lab for lab in CG.DEFAULT_LABELS
                     if lab in CG.EXCEPT_SCREEN}
    ck("every default label with a row of its own is skipped on `glyphs`",
       sorted(gated_own_row - skipped), [])

    # The converse, which matters once a label has a row but is *not* in the
    # gate: it must NOT be skipped on `glyphs`, because `glyphs` never asked
    # for it and a `--skip` there would be a claim that it did. `VARIANT` and
    # `OPAQUE` are both of that kind.
    ungated = {lab for lab in CG.EXCEPT_SCREEN
               if lab not in CG.DEFAULT_LABELS}
    ck("a label outside the gate is not skipped on `glyphs` either",
       sorted(ungated & skipped), [])

    # ... and the row has to exist, in all five places, whether or not the
    # label is in the gate. A label skipped on `glyphs` and registered
    # nowhere else is counted by nothing at all, which is worse than the bug
    # above; a label *outside* the gate with no row is counted by nothing
    # either, and nothing would notice.
    for lab in sorted(CG.EXCEPT_SCREEN):
        row = CG.EXCEPT_SCREEN[lab]
        ck(f"`{row}` is registered everywhere a row has to be",
           (row in survey.SCREENS, row in survey.READS, row in survey.ORDER,
            row in survey.PHASE, row in survey.TIER),
           (True, True, True, True, True))
        ck(f"`{row}` asks the screen for its own label alone",
           survey.SCREENS[row]["rows"][-2:], ["--only", lab])

    print()
    if FAILED:
        print(f"FAILED {len(FAILED)}: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
