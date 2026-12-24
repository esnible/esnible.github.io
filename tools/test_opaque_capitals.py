#!/usr/bin/env python3
"""Checks for OPAQUE, `VOWEL`'s shape with no corpus reading (#413).

`KOshk` is `Kūshk` and the corpus never prints `Kushk`, so the attestation
test that makes `VOWEL` precise is unavailable by definition. What is left is
a shape, and the question this label had to answer before it could exist is
**what a shape alone is allowed to claim**.

The answer came off the scans. 28 hits were placed on crop sheets and read:
**28 of 28 were damage** -- the Markdown was wrong at every one -- but only
about three fifths were a marked vowel. The rest wore the same shape and were
something else entirely, and the tokens below are those read cases, kept here
as the record of it:

    LJmar      'Umar      the scan prints a capital U; the OCR split it
    OOh        11:00h     digit zeros in a die axis, colon dropped
    SJbham     @bham      an at-sign in an e-mail address
    AUah       Allah      a double l read as U
    KJiazar    Khazar     an h read as Ji
    KJiaau     Cyrillic   a Russian citation read into Latin lookalikes
    AJil       Arabic     a coin legend, no Latin reading at all
    AJimad     Ahmad      a mark read as a capital -- but a dot BELOW an h

So this label proposes nothing. It reports that a capital stands here which
the Markdown cannot settle, and that the page has to be opened -- a claim the
sample supports completely where `diacritic?` would have been confidently
wrong about eight tokens. The checks below assert that each of those eight is
still reported **and** that the detail names no reading.

A foreign-script guard was tried and is not here, because it cannot work: the
Markdown of those lines holds no non-Latin character anywhere. The Cyrillic
citation reads as plain Latin bibliography on our side and is Cyrillic only on
the paper.

Hermetic: no corpus, no PDF, no spellchecker. The lexicon is a dict, which is
what lets the partition below be tested at all -- the same token is `VOWEL`'s
or this label's depending on nothing but whether the corpus prints a reading.

    python3 tools/test_opaque_capitals.py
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

# A corpus that attests nothing: every hit of the shape is OPAQUE's.
NONE = {}


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def pick(line, label, lexicon=NONE):
    return [f[2] for f in CG.scan_text(line, lexicon=lexicon) if f[0] == label]


def opaque(line, lexicon=NONE):
    return pick(line, "OPAQUE", lexicon)


def detail(line, lexicon=NONE):
    return [f[3] for f in CG.scan_text(line, lexicon=lexicon)
            if f[0] == "OPAQUE"]


def main():
    print("-- the defect: the shape, with nothing attested")
    ck("the token the issue is named for", opaque("a coin of KOshk-i Nau"),
       ["KOshk"])
    ck("a short tail", opaque("Yahya Hamid al-DTn struck at Sana"), ["DTn"])
    ck("a German compound", opaque("printed at the MUnzstatte in 1974"),
       ["MUnzstatte"])

    print()
    print("-- it proposes nothing, and that is the finding")
    ck("the detail names no reading", detail("a coin of KOshk-i Nau"),
       ["needs-page"])
    ck("... for every hit alike",
       set(detail("the MUnzstatte at NTzak and KOshk")), {"needs-page"})

    print()
    print("-- the eight read cases that are NOT a marked vowel, and are")
    print("   reported anyway, because the claim is 'open the page'")
    for tok, line in [
            ("LJmar", "Zain al-Din LJmar Jaghry had the title"),
            ("OOh", "Diameter: 24 cm Die axis 11 OOh Coin 5"),
            ("SJbham", "write to j f haldon SJbham ac uk for offprints"),
            ("AUah", "al-Mustansir bi-AUah, an example of which"),
            ("KJiazar", "the KJiazar tribute lists name him"),
            ("KJiaau", "Pakhomov Ye The Com KJiaau of Azerbaijan"),
            ("AJil", "3 1 j UV kj AJil V -uiv"),
            ("AJimad", "waged war against his brother AJimad b. 'Ali")]:
        ck(f"{tok} is reported", opaque(line), [tok])

    print()
    print("-- the partition with VOWEL: exactly one of them, never both,")
    print("   never neither, and the lexicon is the only thing that decides")
    attested = {CG._vowel_fold("Kūshk").lower(): 44}
    ck("attested -> VOWEL", pick("a coin of KOshk-i Nau", "VOWEL", attested),
       ["KOshk"])
    ck("attested -> not OPAQUE", opaque("a coin of KOshk-i Nau", attested), [])
    ck("unattested -> OPAQUE", opaque("a coin of KOshk-i Nau", NONE),
       ["KOshk"])
    ck("unattested -> not VOWEL", pick("a coin of KOshk-i Nau", "VOWEL", NONE),
       [])
    # Below the attestation floor is the same as unattested, so the floor
    # cannot open a hole between the two labels either.
    ck("below the attestation floor -> OPAQUE",
       opaque("a coin of KOshk-i Nau", {"kushk": 3}), ["KOshk"])

    print()
    print("-- VOWEL's own gates still apply, so the partition is of the")
    print("   gated shape and not of the raw one")
    ck("a Roman numeral with a suffix is still stopped",
       opaque("type VIb of the hoard"), [])
    ck("a numeral-completing token is ALLCAPS', not this label's",
       opaque("Sternberg auction VIll 16-17 11 1978/375"), [])
    # `XIanFeng` is excluded because `nF` is a lowercase letter followed by a
    # capital, which is CAPITAL's shape. `XIanfeng` is NOT excluded and is
    # this shape's -- the two differ by one letter's case, which is why the
    # check names both.
    ck("CAPITAL's own shape is still excluded",
       opaque("the XIanFeng reign notes"), [])
    ck("... but a lowercase tail is not CAPITAL's and is reported",
       opaque("the XIanfeng notes of that year"), ["XIanfeng"])
    ck("an acronym plural is not the shape", opaque("dated by RYs"), [])
    ck("a heterogram is not either", opaque("the legend MLK'n MLK'"), [])

    print()
    print("-- NUMERIC's token is NUMERIC's")
    # `OOg` in `AE Pals 4 OOg` is `4.00g`, which NUMERIC reads outright, so
    # "nobody can read this without the page" is false about it.
    ck("an all-lookalike token is refused",
       opaque("private collection (bought in Amman) AE Pals 4 OOg"), [])
    ck("... and NUMERIC does claim it",
       pick("private collection (bought in Amman) AE Pals 4 OOg", "NUMERIC"),
       ["OOg"])
    # `OOh` is one letter away and is kept, because `h` is no digit's
    # lookalike, so the cut is the shape and not a list of tokens.
    ck("one letter away, and kept",
       opaque("Diameter: 24 cm Die axis 11 OOh Coin 5"), ["OOh"])

    print()
    print("-- a verdict settles it")
    ck("a glyph-ok marker naming the token",
       opaque("al-KOshk <!-- glyph-ok KOshk reason=the page prints it -->"),
       [])
    ck("a glyph-ok marker naming the label",
       opaque("al-KOshk <!-- glyph-ok OPAQUE reason=read on a crop sheet -->"),
       [])
    ck("a marker naming something else does not",
       opaque("al-KOshk <!-- glyph-ok DTn reason=elsewhere -->"), ["KOshk"])

    # Its namespace is its own, and `vowels` must not reach it: a verdict
    # there says the corpus attested a reading and the page refused it, and a
    # verdict here says only that somebody has now looked.
    ck("the tier's exceptions namespace is its own",
       (CG.EXCEPT_SCREEN.get("OPAQUE"), CG.EXCEPT_SCREEN.get("VOWEL")),
       ("opaque", "vowels"))

    finding = ("OPAQUE", 1, "KOshk", "needs-page", "a coin of KOshk-i Nau")
    routed = CG.EXCEPT_SCREEN.get(finding[0], CG.EXCEPT_DEFAULT)

    def left(filed_under):
        with tempfile.TemporaryDirectory() as d:
            table = pathlib.Path(d) / "exceptions.tsv"
            table.write_text(
                f"ONS_173\t{filed_under}\tfile\tKOshk\tours\tprinted\n",
                encoding="utf-8")
            out, _, _ = EX.settle([finding], lambda f: f[2],
                                  routed, "ONS_173", table=table)
            return len(out)

    ck("an `opaque` row settles the finding", left("opaque"), 0)
    ck("a `vowels` row does not", left("vowels"), 1)
    ck("a `glyphs` row does not", left("glyphs"), 1)

    print()
    print("-- a worklist, so it stays out of the gate")
    ck("the label exists", "OPAQUE" in CG.LABELS, True)
    ck("and is NOT in the default gate", "OPAQUE" in CG.DEFAULT_LABELS, False)
    ck("so its row asks for it by name",
       survey.SCREENS["opaque"]["rows"][-2:], ["--only", "OPAQUE"])
    # And it is scheduled with the renders rather than with the Markdown
    # work, which is the one thing about this row a pass has to know.
    ck("and the phase says a page is needed",
       "page" in survey.PHASE["opaque"], True)

    print()
    if FAILED:
        print(f"FAILED {len(FAILED)}: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
