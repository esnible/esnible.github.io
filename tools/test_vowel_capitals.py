#!/usr/bin/env python3
"""Checks for VOWEL, the marked-vowel-read-as-a-capital tier (#413).

`Dīn` scanned as `DTn` is damage no oracle in this repo rejects. The glyphs
screen's CAPITAL rule needs a lowercase letter *before* the capital and this
shape has none; cspell splits the token at the case change and books the
halves, so `DTn` is *known* in all 16 files that print it (#439); the clusters
screen ranks cspell's unknowns and so never sees it; and the proposals matrix
has no `O` -> `ū` row. The tier exists because of that four-way blindness, so
what has to be checked is not that it fires -- it is **what it refuses**.

Half of its raw population is legitimate, and the measurement's claim is that
the four classes fall out by shape rather than by a list of names. Each is
checked below with a case written by hand, because a stop-list that happens to
name today's corpus would pass a corpus test and still be wrong tomorrow.

Hermetic: no corpus, no PDF, no spellchecker. The attestation oracle is a dict
of three words, which is the whole reason `vowel_candidates` takes a mapping
instead of calling `corpus_lexicon()` itself:

    python3 tools/test_vowel_capitals.py

Deliberately not checked here: the corpus-wide count, and the precision of the
tier on real text. Both are corpus questions, and the screen re-measures them
in seconds -- it is the one screen in the skill that opens no PDF.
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

# A corpus that prints exactly these, folded and lowercased as the lexicon is.
LEX = {"din": 2243, "yusuf": 541, "kushk": 44, "musa": 138, "mitchiner's": 55,
       "tubingen": 604, "vol": 2695, "ian": 36, "xianfeng": 30}


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def vowels(line, lexicon=None):
    """The VOWEL tokens reported on one line."""
    lex = LEX if lexicon is None else lexicon
    return [f[2] for f in CG.scan_text(line, lexicon=lex) if f[0] == "VOWEL"]


def labels(line, lexicon=None):
    lex = LEX if lexicon is None else lexicon
    return sorted({f[0] for f in CG.scan_text(line, lexicon=lex)})


def main():
    print("-- the damage is reachable")
    # The three tokens #413 is written around. `DTn` is the point of the `+`
    # tail: the issue's own sketch asked for two or more lowercase letters and
    # would have missed its own headline token, which is the commonest in the
    # class by a factor of three.
    ck("DTn", vowels("Yahya Hamid al-DTn struck at Sana"), ["DTn"])
    ck("YQsuf", vowels("one of SeljQq's grandsons, YQsuf b Musa"), ["YQsuf"])
    ck("KOshk", vowels("a coin of KOshk-i Nau"), ["KOshk"])
    # Three capitals in front, and the damaged letter still second.
    ck("a longer tail", vowels("printed at TUbingen in 1974"), ["TUbingen"])
    ck("a possessive tail", vowels("40 years after MItchiner's"),
       ["MItchiner's"])

    print()
    print("-- the candidate test is the gate")
    # The same token, two corpora. This is what separates the tier from the
    # one #413 leaves out: a shape whose reading nothing attests needs a page
    # read, and is nobody's finding until somebody opens the page.
    ck("fires where the corpus attests the reading",
       vowels("a coin of KOshk-i Nau", {"kushk": 44}), ["KOshk"])
    ck("quiet where it does not",
       vowels("a coin of KOshk-i Nau", {"kushk": 3}), [])
    ck("quiet against a corpus that attests nothing",
       vowels("Yahya Hamid al-DTn struck at Sana", {}), [])
    # Folded: the corpus prints `Dīn`, the substitution makes `Din`, and the
    # two have to meet. Without the fold the tier finds nothing at all, every
    # reading it looks for being a marked one.
    ck("the lookup folds the mark away",
       vowels("al-DTn", {CG._vowel_fold("Dīn").lower(): 2243}), ["DTn"])
    # The candidate is a lead, not a verdict: `IIn` is `In`, and `Ian` is what
    # the corpus happens to attest. The finding is still right.
    ck("a wrong candidate still reports", vowels("-IIn centre, impressed"),
       ["IIn"])

    print()
    print("-- the four legitimate classes, one case each")
    # Written out by hand rather than taken from the corpus, and each refused
    # by shape: the second slot is not one of OQTIJU, or is not a letter.
    ck("acronym plural", vowels("dated by RYs and regnal years"), [])
    ck("acronym possessive", vowels("the BM's own cabinet"), [])
    ck("Roman numeral with a series suffix", vowels("type VIb of the hoard"),
       [])
    ck("Roman numeral with an ordinal suffix",
       vowels("in the XIth century"), [])
    ck("French elision", vowels("D'Ottone, Revue de L'Islam"), [])
    ck("Cyrillic", vowels("published СПб 1904"), [])
    ck("Greek legend", vowels("reading ΒΑϹΙΛΕωϹ around the bust"), [])

    print()
    print("-- transliteration conventions this corpus uses on purpose")
    # Pahlavi and Sogdian mark Aramaic heterograms with capitals. None has a
    # marked vowel's capital in the second slot, which is why the tier can be
    # narrow enough to leave them alone without naming them.
    ck("heterogram MLK'n", vowels("the legend MLK'n MLK'"), [])
    ck("heterogram MR'Yn", vowels("reads MR'Yn in Sogdian"), [])
    ck("heterogram BYSh", vowels("the BYSh mint signature"), [])

    print()
    print("-- the Roman stop fires on both halves or not at all")
    # `DI` is a valid numeral (501) and `MI` is 1001, so a numeral prefix on
    # its own would swallow two of the commonest damage tokens. The suffix has
    # to be a real ordinal or series letter too.
    ck("DIn is not a Roman numeral", vowels("Nasir al-DIn Mahmud"), ["DIn"])
    ck("MItchiner's is not either", vowels("after MItchiner's catalogue"),
       ["MItchiner's"])
    ck("XIan-Qin is not either", vowels("the XIanfeng notes"), ["XIanfeng"])

    print()
    print("-- a bare l or i tail is refused, and it costs real findings")
    # Refused on precision, not on principle: that shape is what a line of
    # Arabic-script garble throws off, and the corpus attests a reading for
    # the noise as readily as for the damage. Both checks below are the cut
    # working, and the second is what it costs -- `KUl` really is `Kül`.
    ck("VIl, which is `pl. VII` and #413's fourth class",
       vowels("Hill 1922 pl VIl/16"), [])
    ck("KUl, which is `Kül` and would have been ours",
       vowels("KUl Chor Bagha", {"kul": 85}), [])
    # And the reason a Roman-numeral prefix test is not the answer: it would
    # separate `VIl` alone and leave the garble, none of it a numeral.
    ck("JJl, which is Arabic-script noise",
       vowels("legend JJl iJI ji", {"jul": 39}), [])

    print()
    print("-- the label is its own, and the CAPITAL overlap is cut here")
    ck("the finding is VOWEL, not CAPITAL",
       labels("Yahya Hamid al-DTn struck at Sana"), ["VOWEL"])
    # A lowercase letter followed by a capital is already CAPITAL's finding.
    # #413 asks for the overlap to be cut in the new rule, because cutting it
    # in the old one would move the `glyphs` row for most of the corpus.
    ck("a token CAPITAL already has is left to it",
       labels("the XIanFeng reign"), ["CAPITAL"])
    ck("CAPITAL still reports its own", labels("BaldvMns and ofArslan"),
       ["CAPITAL"])

    print()
    print("-- a verdict settles it")
    ck("a glyph-ok marker naming the token",
       vowels("al-DTn <!-- glyph-ok DTn reason=the page prints it -->"), [])
    ck("a glyph-ok marker naming the label",
       vowels("al-DTn <!-- glyph-ok VOWEL reason=a capitals convention -->"),
       [])
    ck("a marker naming something else does not",
       vowels("al-DTn <!-- glyph-ok YQsuf reason=elsewhere -->"), ["DTn"])

    # An exceptions row, under this tier's own namespace and no other. The
    # comment on EXCEPT_SCREEN is the claim being checked: a verdict about a
    # name spelled two ways says nothing about a glyph the OCR confused, so
    # `glyphs` and `variants` rows must not reach this row's findings.
    ck("the tier's exceptions namespace is its own",
       (CG.EXCEPT_SCREEN.get("VOWEL"), CG.EXCEPT_SCREEN.get("VARIANT"),
        CG.EXCEPT_SCREEN.get("CAPITAL", CG.EXCEPT_DEFAULT)),
       ("vowels", "variants", "glyphs"))

    # The namespace is not passed in by hand -- that would check nothing. The
    # screen derives it from the finding's own label, exactly as `main` does,
    # and the question is whether a row filed elsewhere can reach the finding.
    finding = ("VOWEL", 1, "DTn", "Din:2243", "al-DTn")
    routed = CG.EXCEPT_SCREEN.get(finding[0], CG.EXCEPT_DEFAULT)

    def left(filed_under):
        """Findings outstanding when the only row is `filed_under`'s."""
        with tempfile.TemporaryDirectory() as d:
            table = pathlib.Path(d) / "exceptions.tsv"
            table.write_text(
                f"ONS_173\t{filed_under}\tfile\tDTn\tours\tprinted\n",
                encoding="utf-8")
            out, _, _ = EX.settle([finding], lambda f: f[2],
                                  routed, "ONS_173", table=table)
            return len(out)

    ck("a `vowels` row settles the finding", left("vowels"), 0)
    ck("a `glyphs` row does not", left("glyphs"), 1)
    ck("a `variants` row does not", left("variants"), 1)

    print()
    print("-- the label is in the default gate, so a file can screen clean")
    ck("VOWEL is a label", "VOWEL" in CG.LABELS, True)
    ck("VOWEL is on by default", "VOWEL" in CG.DEFAULT_LABELS, True)
    ck("VARIANT still is not", "VARIANT" in CG.DEFAULT_LABELS, False)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
