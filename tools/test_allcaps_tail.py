#!/usr/bin/env python3
"""Checks for ALLCAPS, a final capital read as the lowercase it resembles (#413).

`pi. XVIl` is `pl. XVII`, `JNSl` is `JNSI`, `BENGAl` is `BENGAL`. Two screens
that should have it have never reported one: `CAPITAL` needs the capital to
come *after* a lowercase letter and here the lowercase letter is last, and
`VOWEL` needs the damaged letter in the second slot and here it is the last.

Two decisions carry this label, and almost every check below is one of them.

**The tail is a run.** A numeral whose every `I` was read as `l` arrives as
`XVIll` or `CXlll`, and a shape taking one trailing letter reports the
numerals damaged once while walking past the ones damaged three times.

**Who owns `[A-Z][A-Z][li]`.** The three-character shape holds this defect and
VOWEL's at once, and before this label nothing reported either. The test that
separates them is Roman-numeral *completion* -- put a capital `I` back in
every tail slot and ask whether the result is well formed. `VIl` completes to
`VII` and is this label's; `KUl` would complete to `KUI`, which is no numeral,
and is VOWEL's defect (`Kül`). The checks below pin **both** sides of that
split, because a test that only checked one would pass while a token fell
through both rules -- which is the status quo this label exists to end.

Completion is also checked against the *prefix* test #413 sketched, which
admits `IVl` and `IVi` on the strength of `IV`: one describes the shape of a
Sogdian letter and the other is the fraction `1 1/2`.

Hermetic: no corpus, no PDF, no spellchecker. The VOWEL checks here pass a
lexicon that attests nothing, so where a VOWEL finding is asserted it is the
shape talking and not an attestation.

    python3 tools/test_allcaps_tail.py

Deliberately not checked here: the corpus-wide count and the tier's precision,
which are corpus questions and are in the commit message.
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import detect_confused_glyphs as CG            # noqa: E402
import exceptions as EX                        # noqa: E402

FAILED = []

# A corpus attesting the readings VOWEL would need for the overlap checks, so
# that "VOWEL does not claim this token" is never true merely because the
# lexicon is empty.
LEX = {"kul": 85, "vill": 90, "xill": 90, "din": 2243}


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def caps(line, lexicon=None):
    lex = {} if lexicon is None else lexicon
    return [f[2] for f in CG.scan_text(line, lexicon=lex) if f[0] == "ALLCAPS"]


def detail(line):
    return [f[3] for f in CG.scan_text(line, lexicon={}) if f[0] == "ALLCAPS"]


def vowels(line, lexicon=None):
    lex = LEX if lexicon is None else lexicon
    return [f[2] for f in CG.scan_text(line, lexicon=lex) if f[0] == "VOWEL"]


def main():
    print("-- the defect, in its two sub-shapes")
    ck("a plate number", caps("(Vainberg 1977, 56, nos 320-350. pi. XVIl)"),
       ["XVIl"])
    ck("a volume number", caps("Spink Numismatic Circular Vol CVll, number 6"),
       ["CVll"])
    ck("a journal abbreviation", caps("Bivar A D H, in JNSl XVIII"), ["JNSl"])
    ck("a word set in capitals",
       caps("NABHA STATE in place of BENGAl and DEP"), ["BENGAl"])
    ck("a long word set in capitals",
       caps("Yasushi FUNAKOSHl on the Japanese Numismatic Society"),
       ["FUNAKOSHl"])
    ck("two on one line", caps("Istoriia monetnogo dela Srednei Azii XVll-XVIll"),
       ["XVll", "XVIll"])

    print()
    print("-- the tail is a run, not one letter")
    # Each of these is a real corpus token. A `[li]` shape reports none of
    # them, which is the measurement that settled `+` over a single letter.
    for tok, line in [("VIll", "Sternberg auction VIll 16-17 11 1978/375"),
                      ("XXll", "Mughal coins (IMC no. 2262, pi. XXll)"),
                      ("CXlll", "Spink Numismatic Circular, Volume CXlll"),
                      ("XXXVlll", "the Banu 'Iraq. *IRAN* XXXVlll, 2000"),
                      ("XXXVIIIii", "J. Numismatic Society of India XXXVIIIii")]:
        ck(f"a run of tail letters: {tok}", caps(line), [tok])

    print()
    print("-- the reading, which the shape can only narrow")
    ck("a numeral names the numeral",
       detail("nos 320-350. pi. XVIl"), ["numeral? XVII"])
    ck("a run of tail letters is filled throughout",
       detail("Volume CXlll, number I"), ["numeral? CXIII"])
    # In a word the last letter is as often `L` as `I`, so both are offered.
    # ONS_163's `CENl RAL BOARD` is `CENTRAL BOARD` and is neither, which is
    # why this is a lead and not a repair.
    ck("a word names both candidates",
       detail("in place of BENGAl and DEP"), ["final? BENGAI|BENGAL"])
    ck("and so does an abbreviation",
       detail("Bivar A D H, in JNSl XVIII"), ["final? JNSI|JNSL"])

    print()
    print("-- who owns `[A-Z][A-Z][li]`: completion, and both sides of it")
    ck("a two-capital numeral is this label's",
       caps("Hill 1922 pl VIl/16"), ["VIl"])
    ck("... and VOWEL does not also claim it",
       vowels("Hill 1922 pl VIl/16"), [])
    ck("a two-capital numeral with a run, likewise",
       caps("Sternberg auction VIll 16-17 11 1978/375"), ["VIll"])
    ck("... and VOWEL does not claim that either, with `Vill` attested",
       vowels("Sternberg auction VIll 16-17 11 1978/375"), [])
    ck("`XIll` the same way", caps("X - nachala XIll w"), ["XIll"])
    ck("... and not VOWEL's, with `Xill` attested",
       vowels("X - nachala XIll w"), [])

    # The other side. These complete to no numeral, so this label must leave
    # them alone -- they are VOWEL's defect, the damage being in the second
    # slot. VOWEL still refuses them too, on its own precision grounds (#470),
    # and that residue is named in the commit rather than quietly closed here.
    ck("`KUl` is not this label's", caps("5. *KUl Chor Bagha* 6."), [])
    ck("`LTi` is not either", caps("Patton Douglas *Badr al Dm LTi lu Atabeg*"),
       [])
    ck("`MTi` is not either", caps("eldest son of MTi Khan, took charge"), [])

    print()
    print("-- completion beats the prefix test #413 sketched")
    # `IV` is a numeral, so a prefix test admits both of these. Completion
    # refuses them, `IVI` being no numeral at all.
    ck("a Sogdian letter's shape, not a numeral",
       caps("shaped like a letter IVl and short-legged letter T"), [])
    ck("the fraction 1 1/2, not a numeral",
       caps("a fraction with four petals (= *IVi skar* or half tangka)"), [])
    ck("and `IVI` really is not well formed",
       CG._completes_as_numeral("IVl"), False)
    ck("while `VII` is", CG._completes_as_numeral("VIl"), True)
    ck("`KUI` is not", CG._completes_as_numeral("KUl"), False)

    print()
    print("-- below three capitals, a digit is not this label's")
    # `PPl`'s other corpus line is `(CH64, DVl PPl TU962343)`, and it is not
    # used here because `DVl` on it *does* complete as `DVI` and is reported.
    # That is a known false positive of the completion test -- a catalogue
    # code that happens to be well-formed -- and it is counted in the commit's
    # precision figure rather than papered over with a stop-list.
    for tok, line in [("WCl", "Burlington House, Piccadilly, London, WCl"),
                      ("YOl", "7 Clifford Street, York, UK, YOl 9RA"),
                      ("SWll", "9 Grandison Road, London SWll 6LS, UK"),
                      ("AHl", "*Machhilipatan, 'Alamgir II, AHl 17I/Ry. 4*"),
                      ("HFl", "HFl 25.00 beside FF 75.00 and £6.00"),
                      ("PPl", "confirmed by a similar specimen (PPl) from Petrov"),
                      ("UMll", "CS 659 N914 LMC 2084, PMC 1308, C 1072 UMll"),
                      ("BAl", "More complicated monograms using BA or BAl")]:
        ck(f"{tok} is a digit or a code, not a capital", caps(line), [])

    print()
    print("-- a verdict settles it")
    ck("a glyph-ok marker naming the token",
       caps("pi. XVIl <!-- glyph-ok XVIl reason=the page prints it -->"), [])
    ck("a glyph-ok marker naming the label",
       caps("DeuS NISi CuI <!-- glyph-ok ALLCAPS reason=a legend convention -->"),
       [])
    ck("a marker naming something else does not",
       caps("pi. XVIl <!-- glyph-ok JNSl reason=elsewhere -->"), ["XVIl"])

    ck("the tier's exceptions namespace is its own",
       (CG.EXCEPT_SCREEN.get("ALLCAPS"), CG.EXCEPT_SCREEN.get("ELISION"),
        CG.EXCEPT_SCREEN.get("VOWEL"),
        CG.EXCEPT_SCREEN.get("CAPITAL", CG.EXCEPT_DEFAULT)),
       ("allcaps", "elisions", "vowels", "glyphs"))

    finding = ("ALLCAPS", 1, "XVIl", "numeral? XVII", "pi. XVIl")
    routed = CG.EXCEPT_SCREEN.get(finding[0], CG.EXCEPT_DEFAULT)

    def left(filed_under):
        with tempfile.TemporaryDirectory() as d:
            table = pathlib.Path(d) / "exceptions.tsv"
            table.write_text(
                f"ONS_182\t{filed_under}\tfile\tXVIl\tours\tprinted\n",
                encoding="utf-8")
            out, _, _ = EX.settle([finding], lambda f: f[2],
                                  routed, "ONS_182", table=table)
            return len(out)

    ck("an `allcaps` row settles the finding", left("allcaps"), 0)
    ck("a `glyphs` row does not", left("glyphs"), 1)
    ck("a `vowels` row does not", left("vowels"), 1)

    print()
    print("-- the gate")
    ck("the label exists", "ALLCAPS" in CG.LABELS, True)
    ck("and is in the default gate", "ALLCAPS" in CG.DEFAULT_LABELS, True)
    # The `--skip` on the `glyphs` survey row, and the five registry places,
    # are checked in tools/test_elision_capitals.py, which asks it of every
    # label with a row of its own rather than of one by name.

    print()
    if FAILED:
        print(f"FAILED {len(FAILED)}: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
