#!/usr/bin/env python3
"""Checks for the confusion-matrix proposer (#391).

The proposer's claim is narrow and has to stay narrow: a matrix edit is offered
only where the damaged shape is the thing cspell cannot judge, the candidate is
the corpus's own spelling, and exactly one candidate survives. Almost all of
that is four decisions a reader cannot see in a corpus count: what counts as a
damaged shape, which rows may fire in which population, how a candidate is
written, and when a case change makes the edit a render question. Each is
checked here against hand-written profiles, so no corpus and no spellchecker
are needed:

    python3 tools/test_propose_confusions.py

The one integration check builds a tiny Markdown file in a temporary directory
and calls `file_findings()` with a stub cache. The marker test, the mark
tie-break, the same-file tiebreak and the damaged-token exclusion are real; the
corpus counts are the profile written here.

Deliberately not checked here: that the corpus-wide counts are what they were
measured to be. That is a corpus question, and `calibrate` is the cheap proof.
"""
import argparse
import collections
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import confusions                              # noqa: E402
import detect_rare_clusters as RC              # noqa: E402
import propose_confusions as P                 # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def rule(frm, to, where="any", min_len="3", kind="letter",
         scope="proposals", oneway=""):
    return confusions.Rule(frm, to, where, min_len, kind, scope, "test", "",
                           oneway)


def test_shapes():
    print("what counts as a damaged shape")
    for token in ("kuru5", "kuru$", "kuru§", "kuru?", "c0in", "m0dern"):
        ck(f"{token} is damage-shaped", P.shape_damaged(token), True)
    # Catalogue and coin codes: a one- or two-letter stem with a number
    # attached. Treating these as damage proposed 154 `a -> 4` repairs on one
    # issue's legends. They are not the population #391 measured.
    for token in ("H4", "4f", "E5", "1V", "5c", "B1a"):
        ck(f"{token} is a code, not damage", P.shape_damaged(token), False)
    ck("a two-letter stem is too short", P.shape_damaged("f1g"), False)
    ck("a letter with a diacritic is not damage", P.shape_damaged("kuruş"), False)
    ck("a year is not damage", P.shape_damaged("1984"), False)
    ck("a doubled letter is not damage", P.shape_damaged("vv"), False)

    print("\nwhat may be trusted as vocabulary")
    ck("a repaired word", P.token_is_word("kuruş"), True)
    ck("a damaged form", P.token_is_word("kuru5"), False)
    ck("a code", P.token_is_word("H4"), False)
    ck("the Russian abbreviation survives", P.token_is_word("vv"), True)

    print("\npopulation")
    ck("a mark shape is SHAPE", P.population_of("kuru5", {}), "SHAPE")
    ck("an unknown word is SPELL", P.population_of("Smimova", {"Smimova"}),
       "SPELL")
    ck("a known word is neither", P.population_of("Smirnova", {"Smimova"}),
       None)


def test_gates():
    print("\nwhich rows may fire")
    # Multi-character damage is allowed even when the damaged form is frequent:
    # Smimova occurs 219 times and is still damage.
    ck("rn -> m is allowed",
       P.rule_allowed(rule("rn", "m"), "rn", "m", "SPELL"), True)
    # The specific one-character families are what the proposer reads; the
    # generic legacy swaps are scope `words` in the table.
    ck("t -> f is allowed",
       P.rule_allowed(rule("t", "f"), "t", "f", "SPELL"), True)
    ck("a mark row cannot fire in SPELL",
       P.rule_allowed(rule("5", "ş", "end", kind="mark"), "5", "ş",
                      "SPELL"), False)
    ck("a digit row can fire in SHAPE",
       P.rule_allowed(rule("5", "ş", "end", kind="mark"), "5", "ş",
                      "SHAPE"), True)
    ck("a letter row cannot fire in SHAPE",
       P.rule_allowed(rule("s", "5"), "s", "5", "SHAPE"), False)


def test_candidates():
    print("\ncandidates and their spelling")
    lexicon = {"kuruş": 49, "kurus": 41, "objects": 100, "obiects": 30,
               "july": 40, "journals": 30}
    canon = {"kuruş": "kuruş", "kurus": "kurus", "objects": "objects",
             "july": "July", "journals": "journals"}
    got = P.candidates_for("kuru5", [rule("5", "ş", "end", kind="mark")],
                           lexicon, canon, 20, "SHAPE")
    ck("5 -> ş at the end", sorted(got), ["kuruş"])
    got = P.candidates_for("kuru5", [rule("s", "5")], lexicon, canon, 20,
                           "SHAPE")
    ck("s -> 5 reads the other way", sorted(got), ["kurus"])

    # A one-way row is the repair, not the normalisation. `obiects` is damage;
    # `objects` -> `obiects` would rewrite a page's transliteration.
    got = P.candidates_for("obiects", [rule("i", "j", oneway="1")],
                           lexicon, canon, 20, "SPELL")
    ck("i -> j repairs obiects", sorted(got), ["objects"])
    got = P.candidates_for("objects", [rule("i", "j", oneway="1")],
                           lexicon, canon, 20, "SPELL")
    ck("j -> i does not fire", got, {})

    # The lexicon is lowercased; the candidate is not. `luly` must come back
    # as `July`, not `july`.
    got = P.candidates_for("luly", [rule("l", "J", "start", "4", "case")],
                           lexicon, canon, 20, "SPELL")
    ck("the surface spelling wins", sorted(got), ["July"])
    got = P.candidates_for("lournals", [rule("l", "j", "start", "4")],
                           lexicon, canon, 20, "SPELL")
    ck("a lowercase surface stays lowercase", sorted(got), ["journals"])

    ck("luly -> July changes case", P.changes_case("luly", "July"), True)
    ck("lournals -> journals does not",
       P.changes_case("lournals", "journals"), False)
    ck("Smimova -> Smirnova does not",
       P.changes_case("Smimova", "Smirnova"), False)


def test_file_findings():
    print("\none file, end to end")
    tmp = pathlib.Path(tempfile.mkdtemp())
    body = (
        "Smimova wrote about kuru5 and kuruş; the kurus spelling also appears.\n"
        "Smimova wrote again about kuru5.\n"
        "Smimova <!-- glyph-ok Smimova --> wrote.\n"
        "vv. is the Russian abbreviation.\n"
        "A5a and H4 are catalogue codes.\n"
    )
    (tmp / "T.md").write_text(body, encoding="utf-8")
    old_md, old_rc = P.MD_DIR, RC.MD_DIR
    P.MD_DIR = RC.MD_DIR = tmp
    RC._LINES.clear()
    counts = collections.Counter({
        "smimova": 219, "smirnova": 144, "kuruş": 49, "kurus": 41,
        "vv": 92, "a5a": 10, "h4": 5, "kuru5": 1})
    lexicon = P.lexicon_of(counts, 20)
    canon = {"smirnova": "Smirnova", "kuruş": "kuruş", "kurus": "kurus",
             "vv": "vv"}
    cached = ({"kuruş": 49, "kurus": 41, "vv": 92, "a5a": 10, "h4": 5},
              {"Smimova": 219, "kuru5": 1})
    try:
        found, blind, total = P.file_findings(
            "T", cached, lexicon, counts, canon, confusions.proposal_rules())
    finally:
        P.MD_DIR, RC.MD_DIR = old_md, old_rc
        RC._LINES.clear()
    pairs = sorted((f.token, f.candidate, f.line, f.tier) for f in found)
    ck("the findings", pairs, [
        ("Smimova", "Smirnova", 1, "PROPOSED"),
        ("Smimova", "Smirnova", 2, "PROPOSED"),
        ("kuru5", "kuruş", 1, "PROPOSED"),
        ("kuru5", "kuruş", 2, "PROPOSED"),
    ])
    ck("the mark repair beats the letter repair",
       {f.candidate for f in found if f.token == "kuru5"}, {"kuruş"})
    ck("the marker settled its line",
       [f.line for f in found if f.token == "Smimova"], [1, 2])
    ck("vv is not proposed", [f for f in found if f.token == "vv"], [])
    ck("the code is not proposed", [f for f in found if f.token == "A5a"], [])
    ck("blind count", blind, 0)
    # Smimova x3 and kuru5 x2; the two-letter catalogue code is not a shape.
    ck("population count", total, 5)


def test_edits():
    print("\nthe adjudicated batch")
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text("kuru5 kuru5 kuru4 Smimova\n", encoding="utf-8")
    old_md = P.MD_DIR
    P.MD_DIR = tmp
    try:
        def verdicts(rows, header="file\ttoken\tcandidate\tneeds_render\tverdict\n"):
            path = tmp / "verdicts.tsv"
            path.write_text(header + "".join(
                "\t".join(r) + "\n" for r in rows), encoding="utf-8")
            return path

        path = verdicts([("T", "kuru5", "kuruş", "0", "accept")])
        ck("accept a letters-only edit",
           P.cmd_edits(argparse.Namespace(stem="T", verdicts=str(path))), 0)

        path = verdicts([("T", "Smimova", "Smirnova", "1", "accept")])
        ck("refuse accept where a render is needed",
           P.cmd_edits(argparse.Namespace(stem="T", verdicts=str(path))), 2)

        path = verdicts([("T", "Smimova", "Smirnova", "1", "rendered")])
        ck("accept a rendered case edit",
           P.cmd_edits(argparse.Namespace(stem="T", verdicts=str(path))), 0)

        path = verdicts([("T", "kuru5", "kuruş", "", "accept")])
        ck("missing needs_render is conservative",
           P.cmd_edits(argparse.Namespace(stem="T", verdicts=str(path))), 2)

        path = verdicts([("T", "kuru5", "kuruş", "0", "reject")])
        ck("reject writes nothing",
           P.cmd_edits(argparse.Namespace(stem="T", verdicts=str(path))), 0)
    finally:
        P.MD_DIR = old_md


def test_table():
    print("\nthe table the screens share")
    rules = confusions.load()
    ck("the table loads", len(rules), 46)
    ck("the words screen's count is unchanged",
       len(confusions.word_subs(rules)), 70)
    ck("the proposer sees fewer rows",
       len(confusions.proposal_rules(rules)), 33)
    proposal_pairs = {(r.frm, r.to) for r in confusions.proposal_rules(rules)}
    ck("generic i -> l is words-only", ("i", "l") in proposal_pairs, False)
    ck("the obiects family is proposed", ("i", "j") in proposal_pairs, True)
    review_pairs = set(confusions.letter_pairs(rules))
    ck("review-only c -> e reaches the flagWords tool",
       ("c", "e") in review_pairs, True)
    ck("review-only c -> e is not proposed",
       ("c", "e") in proposal_pairs, False)
    oneway = {(r.frm, r.to) for r in rules if r.oneway}
    ck("the one-way rows", sorted(oneway), [
        ("i", "j"), ("ij", "m"), ("l", "I"), ("l", "J"), ("l", "j"),
        ("lj", "m"), ("nm", "m"), ("tl", "fl")])


def main():
    test_shapes()
    test_gates()
    test_candidates()
    test_file_findings()
    test_edits()
    test_table()
    if FAILED:
        print(f"\n{len(FAILED)} FAILED")
        return 1
    print("\nall checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
