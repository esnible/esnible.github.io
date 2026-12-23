#!/usr/bin/env python3
"""Checks for the cluster screen's scoring, tiers and verdicts (#363).

The screen's claim is that a token's rarest letter cluster separates damage
from vocabulary nobody has dictionaried, and almost all of that rests on four
decisions a reader cannot see in a count: what is folded before scoring, what
is not scored at all, which tier a score lands in, and which marker settles a
finding. Each is checked here against a profile written by hand, so no corpus,
no cache and no spellchecker are needed:

    python3 tools/test_rare_clusters.py

The scan-level checks build a tiny Markdown file in a temporary directory and
point the module's `MD_DIR` and cache at it, so they exercise the real
`scan()` -- markers, address exclusion and the blind accounting included --
without touching `jons/`. cspell is stubbed: which tokens are unknown is that
tool's answer and not this screen's, and stubbing it is what keeps these
checks independent of the word lists.

Deliberately not checked here: that the corpus-wide counts are what they were
measured to be. That is a corpus question, and the table is the cheap proof --
`survey.py run --all --screens clusters --refresh` and read the row.
"""
import collections
import pathlib
import re
import sys
import tempfile
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import detect_rare_clusters as C               # noqa: E402
import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def tiers(found):
    """`(tier, token)` pairs, which is what a reader acts on."""
    return sorted((f[0], f[2]) for f in found)


def fake_scan(body, profile, unknown):
    """`scan()` over one made-up file, with the spellchecker stubbed.

    Everything the screen decides for itself is left real: the tokenising, the
    blanking of comments, the shape filter, the address test, the marker
    tests and the blind accounting.
    """
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text(body, encoding="utf-8")
    md_dir, cache, asked = C.MD_DIR, C.CACHE, C.cspell_unknown
    C.MD_DIR, C.CACHE = tmp, tmp / "cache"
    C.cspell_unknown = lambda words: {w.lower() for w in words
                                      if w.lower() in unknown}
    C._LINES.clear()
    try:
        return C.scan("T", collections.Counter(profile), "oracle")
    finally:
        C.MD_DIR, C.CACHE, C.cspell_unknown = md_dir, cache, asked
        C._LINES.clear()


def book(*tokens):
    """`{token: "K"|"U"}` as `ensure_cached` files them, cspell modelled.

    The stub goes under `cspell_unknown` rather than over it, because what
    that function asks is half of what is being checked here. It imitates what
    cspell does to the words it is handed: strips the quotes at a word's edge,
    splits at an internal case change, and reports every fragment its
    vocabulary does not hold -- under the fragment's own name, which is how a
    rejected fragment hid the token it came from. Its floor is the real one: a
    fragment under `MIN_LEN` draws no opinion either way.
    """
    vocabulary = {"azim", "ordinary"}

    def run(cmd, input="", **kw):
        out = set()
        for w in input.split():
            for part in re.split(r"(?<=[a-z])(?=[A-Z])", w.strip(C.QUOTES)):
                if len(part) >= C.MIN_LEN and part.lower() not in vocabulary:
                    out.add(part)
        return types.SimpleNamespace(stdout="\n".join(sorted(out)))

    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text(" ".join(tokens) + "\n", encoding="utf-8")
    md_dir, cache, proc = C.MD_DIR, C.CACHE, C.subprocess
    C.MD_DIR, C.CACHE = tmp, tmp / "cache"
    C.subprocess = types.SimpleNamespace(run=run)
    C._LINES.clear()
    try:
        known, unknown = C.ensure_cached(["T"], "oracle")["T"]
    finally:
        C.MD_DIR, C.CACHE, C.subprocess = md_dir, cache, proc
        C._LINES.clear()
    return {t: ("U" if t in unknown else "K") for t in tokens}


def main():
    print("folding, and what a trigram is")
    # A macron is typography, not a cluster: the accented and unaccented forms
    # of a word must score identically or every properly accented word in a
    # transliterating corpus is a finding.
    ck("diacritics fold away", C.trigrams("Nêmawand"), C.trigrams("Nemawand"))
    ck("case folds away", C.trigrams("WORD"), C.trigrams("word"))
    # The padding is the point: a word-initial cluster is a different fact
    # from the same letters mid-word.
    ck("padded at both ends", C.trigrams("abcd"),
       ["^ab", "abc", "bcd", "cd$"])

    print("\nwhat is not scored at all")
    ck("long enough and letters only", C.scorable("Rcjoim"), True)
    ck("under the floor", C.scorable("ric"), False)
    ck("a digit inside is the glyph screen's", C.scorable("K6ln"), False)
    ck("a mark inside is the glyph screen's", C.scorable("sei/ed"), False)
    ck("an accented word is still scorable", C.scorable("Nêmawand"), True)
    # The floor is the spellchecker's own, so it is a constant and not a guess.
    ck("the floor is four", C.MIN_LEN, 4)

    print("\nthe word a token's letters make")
    # A possessive is ordinary English, not a mark, and a name is quoted in the
    # possessive as often as not: leaving the `'s` on made a garbled name's
    # possessive unscorable in the same file where the bare name was a finding.
    ck("a possessive comes off", C.bare("Pndmore's"), "Pndmore")
    ck("a curly possessive too", C.bare("Pndmore\u2019s"), "Pndmore")
    ck("edge quotes come off", C.bare("'Farshi'"), "Farshi")
    # What stays excluded is the apostrophe this corpus needs inside a word,
    # which no letter confusion explains.
    ck("an inside apostrophe stays", C.bare("al-Mada'in"), "al-Mada'in")
    ck("a possessive is scorable", C.scorable("Pndmore's"), True)
    ck("an inside apostrophe is not", C.scorable("Mada'in"), False)
    # Both sides of the comparison are bared, or the profile and the token
    # being scored are not asking about the same shape.
    ck("scored as the bare word", C.trigrams("Pndmore's"),
       C.trigrams("Pndmore"))
    ck("and the tier reads the bare word's case",
       C.tier_of("Pndmore's", 0, 2), "ZERO-NAME")

    print("\nthe form the oracle was asked about")
    # cspell answers about a word, not about the punctuation around it or the
    # case changes inside it, and `ensure_cached` books by its answer. Both
    # halves of that mismatch filed garble as vocabulary, where it was never
    # scored and -- being "accepted" -- taught the profile its own clusters.
    booked = book("'juliis", "jSLkii", "'Azim", "ordinary")
    ck("a quote-edged token is booked by its bare form (#408)",
       booked["'juliis"], "U")
    ck("an internal case change is booked by its folded form (#439)",
       booked["jSLkii"], "U")
    # The fix must not move a token cspell has no complaint about: most
    # quote-edged tokens in this corpus are an ayn or hamza on real vocabulary.
    ck("a quote on a word the oracle knows stays known",
       booked["'Azim"], "K")
    ck("and an ordinary token is untouched", booked["ordinary"], "K")

    print("\nthe tiers: count first, then capitalisation")
    ck("zero, lowercase", C.tier_of("daikncss", 0, 20), "ZERO-WORD")
    ck("zero, capitalised", C.tier_of("Rcjoim", 0, 20), "ZERO-NAME")
    ck("zero, capitals throughout", C.tier_of("BAZXIAEQS", 0, 20),
       "ZERO-LEGEND")
    ck("rare at the threshold", C.tier_of("Coim", 2, 2), "RARE-NAME")
    ck("ordinary above it", C.tier_of("Jangaon", 3, 2), None)
    # An accented capital is still a capital: folding happens before the case
    # test, or a name with a diacritic lands in the lowercase tier.
    ck("accented initial is capitalised", C.tier_of("Êmawand", 0, 20),
       "ZERO-NAME")

    print("\nthe markers a line carries")
    ck("a marker settles the possessive too", "Pndmore" in C.settled(
        "x <!-- glyph-ok Pndmore's reason=printed thus -->"), True)
    ck("a word the page prints", "inscnption" in C.settled(
        "x <!-- glyph-ok inscnption reason=printed thus -->"), True)
    ck("a source typo counts too", "represnted" in C.settled(
        "x <!-- source-typo represnted reason=the author's -->"), True)
    ck("several words to one marker", C.settled(
        "x <!-- glyph-ok one two reason=r -->") >= {"one", "two"}, True)
    ck("quotes at the edge are not the word", "Farshi" in C.settled(
        "x <!-- glyph-ok 'Farshi' reason=r -->"), True)
    ck("a bare line settles nothing", C.settled("ordinary prose"), set())

    print("\nthe path of a web address")
    line = "See http //tinyurl com/ydpkqwd for more."
    ck("inside the path", C.in_address(line, line.index("ydpkqwd")), True)
    ck("beside it, not in it", C.in_address(line, line.index("more")), False)
    # The local part of an e-mail address is somebody's name and is damaged
    # like any other word, so an `@` must not exclude it.
    mail = "dlbum@ sonic net) lists 249"
    ck("an e-mail name is not excluded",
       C.in_address(mail, mail.index("dlbum")), False)
    ck("no address on the line", C.in_address("plain prose here", 2), False)

    print("\nthe screen end to end")
    # `knc` and `rcj` appear in no profile entry; `maw` does, well clear of
    # the RARE ceiling. One unknown carries a digit, so it is the glyph
    # screen's finding and counts blind rather than scoring.
    prof = {t: 50 for t in C.trigrams("Nemawand")}
    body = ("The daikncss of Rcjoim at Nêmawand, K6ln.\n"
            "A BAZXIAEQS legend.\n")
    unknown = {"daikncss", "rcjoim", "nemawand", "nêmawand", "k6ln",
               "bazxiaeqs"}
    found, blind, total, _ = fake_scan(body, prof, unknown)
    ck("the two zero tiers and the legend", tiers(found),
       [("ZERO-LEGEND", "BAZXIAEQS"), ("ZERO-NAME", "Rcjoim"),
        ("ZERO-WORD", "daikncss")])
    ck("a witnessed cluster is no finding",
       any(f[2] == "Nêmawand" for f in found), False)
    ck("the marked token is blind", blind, 1)
    ck("the denominator is the unknown list", total, 5)

    print("\nwhat a verdict on the line does")
    marked = ("The daikncss of Rcjoim at Nêmawand. "
              "<!-- glyph-ok daikncss reason=printed thus -->\n")
    found, _, _, _ = fake_scan(marked, prof, unknown)
    ck("glyph-ok settles its own token", tiers(found),
       [("ZERO-NAME", "Rcjoim")])
    # A comment is a verdict, not the page's text (#343): its `reason=` prose
    # must not be scored, or every marker is a fresh finding.
    odd = ("Ordinary prose. "
           "<!-- glyph-ok x reason=the scan prints daikncss here -->\n")
    ck("a marker's own prose is not text",
       fake_scan(odd, prof, unknown)[0], [])

    print("\nthe legend verdict reaches the legend tier only")
    legend = "A BAZXIAEQS legend. <!-- script-ok reason=read on the page -->\n"
    ck("script-ok settles a legend", fake_scan(legend, prof, unknown)[0], [])
    word = ("The daikncss of it. "
            "<!-- script-ok reason=read on the page -->\n")
    ck("script-ok does not settle a word",
       tiers(fake_scan(word, prof, unknown)[0]), [("ZERO-WORD", "daikncss")])

    print("\nthe file's own vocabulary does not vouch for its own clusters")
    # Default is to subtract the file's accepted tokens from the profile, so a
    # cluster witnessed only here stops defending the unknown beside it.
    body = "Nemawand is accepted. The unknown Nemawanx is not.\n"
    prof = {t: 1 for t in C.trigrams("Nemawand")}
    kept = fake_scan(body, prof, {"nemawanx"})[0]
    ck("excluded: the lone witness does not defend", len(kept), 1)

    print("\nthe null RARE's ceiling is read off")
    # A profile where one accepted token is the only witness of its clusters.
    # Scored against the whole profile it can never be rare, which is the
    # error `populations()` exists to avoid -- a null built that way reports
    # that legitimate words are never rare at all.
    prof = collections.Counter()
    for t in C.trigrams("Peddabunkur"):
        prof[t] += 1
    ck("its own witness is removed",
       C.rarest(prof, "Peddabunkur", 1)[0], 0)
    ck("and left in, it looks ordinary",
       C.rarest(prof, "Peddabunkur", 0)[0], 1)
    # The aggregation the null depends on: a word occurring once in each of
    # many files is not a hapax, and counting it per file puts the commonest
    # vocabulary into a null meant to hold the rarest.
    cached = {"A": (collections.Counter({"Peddabunkur": 1, "Jangaon": 1}),
                    collections.Counter()),
              "B": (collections.Counter({"Peddabunkur": 1}),
                    collections.Counter({"Rcjoim": 1}))}
    null, rejected = C.populations(prof, cached)
    ck("the twice-seen type is not in the null",
       sum(len(v) for v in null.values()), 1)
    ck("the unknown is scored, not nulled",
       [t for _, _, t in rejected], [1])
    # A ceiling past the knee is the defect the derivation exists to prevent,
    # so the shipped default has to be a small number: if it grows, the
    # derivation has been bypassed.
    ck("the shipped ceiling is near the knee", C.RARE_MAX <= 5, True)

    print("\na tag never spans a line (#407)")
    # ONS_172:195: garble leaves `<iJ` before a letter, and a `>` eight lines
    # down closed it, so `al-fuliis` between them was in no screen's text.
    tmp = pathlib.Path(tempfile.mkdtemp()) / "T.md"
    tmp.write_text("<iJ = *...Ijfat allah bi*\n\nthe alif of al-fuliis here\n\n"
                   "*^j^* >\n\nlegend.<br>Central and a<sup>6</sup> mark\n",
                   encoding="utf-8")
    text = C.load(tmp)
    ck("prose under a garbled `<` is kept", "al-fuliis" in text, True)
    ck("offsets are kept", len(text), len(tmp.read_text(encoding="utf-8")))
    ck("a real tag is still blanked", "<br>" in text or "<sup>" in text, False)
    ck("and its content is kept", "Central" in text and "6" in text, True)

    print("\nsurvey.py's side of the column")
    ck("a cluster row's share", survey.blind_share({"blind": "16/1353"}),
       (16, 1353, 16 / 1353))
    ck("empty is not zero", survey.blind_share({"blind": ""}), None)
    # One column, two populations: the sentence a reader is shown has to say
    # which, or a share on one row reads as the same claim as a share on the
    # other.
    ck("the screen has its own wording", "clusters" in survey.BLIND_SAID, True)
    ck("and it is not the second encoding's",
       "second encoding" in survey.BLIND_SAID["clusters"][1], False)
    ck("the screen is rowed", "clusters" in survey.SCREENS, True)
    ck("and placed in the order", "clusters" in survey.ORDER, True)
    ck("and its phase is named", "clusters" in survey.PHASE, True)
    # It asks the spellchecker, so a word list edit moves its count with no
    # edit to any Markdown (#365).
    ck("the word lists are declared inputs",
       set(survey.CSPELL) <= set(survey.READS["clusters"]), True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
