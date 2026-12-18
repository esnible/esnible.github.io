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
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import confusions                              # noqa: E402
import detect_rare_clusters as RC              # noqa: E402
import propose_confusions as P                 # noqa: E402

APPLY = ROOT / ".claude/skills/fix-ocr/scripts/apply_edits.py"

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

    print("\nRoman numerals")
    for token in ("liii", "iiib"):
        ck(f"{token} is a numeral, in no population",
           P.population_of(token, {token}), None)
    for token in ("liis", "ciip", "istoiii"):
        ck(f"{token} is still SPELL", P.population_of(token, {token}),
           "SPELL")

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
    canon = {"kuruş": {"kuruş": 49}, "kurus": {"kurus": 41},
             "objects": {"objects": 100}, "july": {"July": 40},
             "journals": {"journals": 25, "Journals": 5}}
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
    # Canonicalising can move case anywhere in the token, not just the first
    # letter. Both of these are corpus findings, and both kept their initial.
    ck("AM1T -> Amit lowercases a capital", P.changes_case("AM1T", "Amit"),
       True)
    ck("aLi4 -> alia lowercases a capital", P.changes_case("aLi4", "alia"),
       True)
    ck("XXX1 -> XXXI does not: a digit has no case",
       P.changes_case("XXX1", "XXXI"), False)
    ck("foghrul -> Toghrul does", P.changes_case("foghrul", "Toghrul"), True)
    got = P.candidates_for("nght", [rule("ri", "n")],
                           {"right": 900}, {"right": {"right": 900}}, 20,
                           "SPELL")
    ck("the direction that fired is recorded", got["right"].edit, "n->ri")

    print("\nwhich spelling is written")
    # The page's case where the corpus prints it, the commonest only failing
    # that. The first version took the commonest first, and `westem` came
    # back `Western` in "the western Turks".
    western = {"western": {"Western": 300, "western": 120}}
    ck("the mechanical spelling, when the corpus prints it",
       P.surface_for("westem", "western", western), "western")
    early = {"early": {"early": 900, "Early": 80}}
    ck("a capital the OCR kept is kept",
       P.surface_for("Earh", "Early", early), "Early")
    roman = {"xxxi": {"XXXI": 40, "xxxi": 2}}
    ck("the token's own case shape next",
       P.surface_for("XXX1", "XXXi", roman), "XXXI")
    amit = {"amit": {"Amit": 30}}
    ck("the commonest spelling last, as a case change",
       (P.surface_for("AM1T", "AMiT", amit),
        P.changes_case("AM1T", P.surface_for("AM1T", "AMiT", amit))),
       ("Amit", True))
    ck("no spelling at all leaves the substitution",
       P.surface_for("abcd", "abce", {}), "abce")

    print("\nwhat the lexicon refuses")
    # `istoni` is frequent, cspell rejects it everywhere, and `n -> ri`
    # repairs it: damage, not a word. `kulah` is frequent and unknown too,
    # and no rule touches it.
    counts = collections.Counter({"istoni": 32, "istorii": 400, "kulah": 61,
                                  "smirnova": 144})
    canon = {w: {w: n} for w, n in counts.items()}
    lex = P.lexicon_of(counts, 20, known={"istorii", "smirnova"},
                       rules=[rule("ri", "n")], canon=canon)
    ck("frequent damage is not vocabulary", "istoni" in lex, False)
    ck("a frequent unknown no rule touches is", "kulah" in lex, True)
    ck("without the oracle nothing is refused",
       "istoni" in P.lexicon_of(counts, 20), True)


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
    canon = {"smirnova": {"Smirnova": 144}, "kuruş": {"kuruş": 49},
             "kurus": {"kurus": 41}, "vv": {"vv": 92}}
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
    ck("the edit names its direction",
       sorted({(f.token, f.edit) for f in found}),
       [("Smimova", "m->rn"), ("kuru5", "5->ş")])
    ck("a finding carries its columns",
       [f.offsets for f in found if f.token == "kuru5"], [(20,), (26,)])
    ck("the mark repair beats the letter repair",
       {f.candidate for f in found if f.token == "kuru5"}, {"kuruş"})
    ck("the marker settled its line",
       [f.line for f in found if f.token == "Smimova"], [1, 2])
    ck("vv is not proposed", [f for f in found if f.token == "vv"], [])
    ck("the code is not proposed", [f for f in found if f.token == "A5a"], [])
    ck("blind count", blind, 0)
    # Smimova x3 and kuru5 x2; the two-letter catalogue code is not a shape.
    ck("population count", total, 5)


def finding(token, candidate, line, offsets, tier="PROPOSED",
            needs_render=False, stem="T"):
    return P.Finding(stem, line, token, candidate, rule("x", "y"), "x->y",
                     tier, needs_render, 0, 0, "", tuple(offsets))


def apply_batch(md, batch):
    """Run `apply_edits.py --write` on a copy; `(returncode, text)`."""
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text(md, encoding="utf-8")
    (tmp / "batch.txt").write_text("\n".join(batch) + "\n", encoding="utf-8")
    got = subprocess.run(
        [sys.executable, "-I", str(APPLY), str(tmp / "T.md"),
         str(tmp / "batch.txt"), "--write"],
        capture_output=True, text=True)
    return got.returncode, (tmp / "T.md").read_text(encoding="utf-8")


def test_diacritic_choice():
    print("\na diacritic choice is the page's")
    # The file spells `Munzen` -- the OCR dropped the dots there -- so the
    # same-file tiebreak would pick the wrong reading. It must not run.
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text("Miinzen des Kaukasus\nAltturkische Munzen\n",
                              encoding="utf-8")
    old_md, old_rc = P.MD_DIR, RC.MD_DIR
    P.MD_DIR = RC.MD_DIR = tmp
    RC._LINES.clear()
    counts = collections.Counter({"münzen": 88, "munzen": 96, "miinzen": 3})
    canon = {"münzen": {"Münzen": 88}, "munzen": {"Munzen": 96}}
    cached = ({"Munzen": 1}, {"Miinzen": 1})
    try:
        found, _b, _t = P.file_findings(
            "T", cached, P.lexicon_of(counts, 20), counts, canon,
            confusions.proposal_rules())
    finally:
        P.MD_DIR, RC.MD_DIR = old_md, old_rc
        RC._LINES.clear()
    ck("both readings are offered",
       sorted(f.candidate for f in found), ["Munzen", "Münzen"])
    ck("AMBIGUOUS, not settled by the file's own spelling",
       {f.tier for f in found}, {"AMBIGUOUS"})
    ck("and it needs a render", all(f.needs_render for f in found), True)

    # The marked reading alone still wants the page: `ii` is a plain `u`
    # often enough that the corpus's spelling cannot settle the mark.
    (tmp / "T.md").write_text("Ciineyt Olcer\n", encoding="utf-8")
    P.MD_DIR = RC.MD_DIR = tmp
    RC._LINES.clear()
    counts = collections.Counter({"cüneyt": 25, "ciineyt": 6})
    try:
        found, _b, _t = P.file_findings(
            "T", ({}, {"Ciineyt": 1}), P.lexicon_of(counts, 20), counts,
            {"cüneyt": {"Cüneyt": 25}}, confusions.proposal_rules())
    finally:
        P.MD_DIR, RC.MD_DIR = old_md, old_rc
        RC._LINES.clear()
    # A possessive is proposed for on its stem: cspell reports `Smimova's`
    # whole, and no lexicon holds `smirnova's`. A stem that is itself a corpus
    # word is left alone.
    (tmp / "T.md").write_text("In Smimova's catalogue\nsee Tabari's\n",
                              encoding="utf-8")
    P.MD_DIR = RC.MD_DIR = tmp
    RC._LINES.clear()
    counts2 = collections.Counter({"smirnova": 60, "tabari": 40,
                                   "taban": 1})
    try:
        poss, _b, _t = P.file_findings(
            "T", ({}, {"Smimova's": 1, "Tabari's": 1}),
            P.lexicon_of(counts2, 20), counts2,
            {"smirnova": {"Smirnova": 60}, "tabari": {"Tabari": 40}},
            confusions.proposal_rules())
    finally:
        P.MD_DIR, RC.MD_DIR = old_md, old_rc
        RC._LINES.clear()
    ck("a possessive is proposed on its stem",
       [(f.token, f.candidate, f.edit) for f in poss],
       [("Smimova's", "Smirnova's", "m->rn")])
    ck("a lone marked reading is proposed",
       [(f.candidate, f.tier) for f in found], [("Cüneyt", "PROPOSED")])
    ck("and needs a render too", [f.needs_render for f in found], [True])

    # A lone plain `ii -> u` keeps its no-render line read only where the
    # accent-matching cspell knows the plain reading and no `ü`/`ū` twin:
    # `useful` has no marked rival, `Turk` has `Türk`, and `kulah` is a
    # corpus word that no dictionary holds. cspell is stubbed.
    (tmp / "T.md").write_text("usefiil and Tiirk and kiilah\n",
                              encoding="utf-8")
    P.MD_DIR = RC.MD_DIR = tmp
    RC._LINES.clear()
    counts3 = collections.Counter({"useful": 50, "turk": 40, "kulah": 25})
    canon3 = {"useful": {"useful": 50}, "turk": {"Turk": 40},
              "kulah": {"kulah": 25}}
    asked = []
    old_strict = P.strict_known

    def stub(words):
        asked.append(set(words))
        return set(words) & {"useful", "Turk", "Türk"}
    P.strict_known = stub
    try:
        lone, _b, _t = P.file_findings(
            "T", ({}, {"usefiil": 1, "Tiirk": 1, "kiilah": 1}),
            P.lexicon_of(counts3, 20), counts3, canon3,
            confusions.proposal_rules())
    finally:
        P.MD_DIR, RC.MD_DIR = old_md, old_rc
        P.strict_known = old_strict
        RC._LINES.clear()
    ck("the lone ii -> u gate",
       sorted((f.candidate, f.tier, f.needs_render) for f in lone),
       [("Turk", "PROPOSED", True), ("kulah", "PROPOSED", True),
        ("useful", "PROPOSED", False)])
    ck("it asks about the marked twins, in one call",
       (len(asked), {"Türk", "Tūrk", "usefül", "kūlah"} <= asked[0]),
       (1, True))
    ck("the twins sit where the u was written",
       P.marked_twins("Tiirk", "Turk"), ["Türk", "Tūrk"])
    ck("and keep the letter's case",
       (P.marked_twins("Yiian", "Yuan"), P.marked_twins("TIIRK", "TURK")),
       (["Yüan", "Yūan"], ["TÜRK", "TŪRK"]))


def test_born_digital():
    print("\na born-digital file's text layer is the page")
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "T.md").write_text("the battle of Karnal in 1739\n"
                              "Abii Mansiir Muhammad\n", encoding="utf-8")
    counts = collections.Counter({"kamal": 50, "abu": 300, "mansur": 120})
    canon = {"kamal": {"Kamal": 50}, "abu": {"Abu": 300},
             "mansur": {"Mansur": 120}}
    cached = ({}, {"Karnal": 1, "Abii": 1, "Mansiir": 1})
    old = (P.MD_DIR, RC.MD_DIR, P.source_class, P.layer_tokens, P.ARCHIVE)

    def run(cls, layer):
        P.MD_DIR = RC.MD_DIR = tmp
        RC._LINES.clear()
        P.source_class = lambda stem: cls
        P.layer_tokens = layer
        try:
            found, _b, _t = P.file_findings(
                "T", cached, P.lexicon_of(counts, 20), counts, canon,
                confusions.proposal_rules())
            return sorted(f.token for f in found)
        finally:
            P.MD_DIR, RC.MD_DIR, P.source_class, P.layer_tokens, \
                P.ARCHIVE = old
            RC._LINES.clear()

    def layer(stem):
        return {"the", "battle", "of", "Karnal", "Muhammad"}
    ck("a scan is judged on its letters",
       run("scan", layer), ["Abii", "Karnal", "Mansiir"])
    ck("a token the publisher's layer prints is not offered",
       run("digital", layer), ["Abii", "Mansiir"])

    def missing(stem):
        raise P.Unreachable("no PDF")
    try:
        run("digital", missing)
        raised = False
    except P.Unreachable:
        raised = True
    ck("a born-digital file with no PDF is not judged at all", raised, True)
    ck("and a scan does not need the PDF", run("scan", missing),
       ["Abii", "Karnal", "Mansiir"])


def test_edits():
    print("\nthe adjudicated batch")
    head = ("file", "token", "candidate", "needs_render", "verdict")

    def rows(*rs, header=head):
        return [dict(zip(header, r)) for r in rs]

    def refused(stem, rs, found, data):
        try:
            P.edits_batch(stem, rs, found, data)
        except P.Refused as e:
            return str(e)
        return None

    data = "kuru5 kuru5 kuru4 Smimova\n"
    found = [finding("kuru5", "kuruş", 1, [0, 6]),
             finding("kuru5", "kurus", 1, [0, 6]),
             finding("Smimova", "Smirnova", 1, [18], needs_render=True)]

    out, _ = P.edits_batch("T", rows(("T", "kuru5", "kuruş", "0", "accept")),
                           found, data)
    ck("accept a letters-only edit", out, ["kuru5 => kuruş => 2"])
    ck("refuse accept where a render is needed", bool(refused(
        "T", rows(("T", "Smimova", "Smirnova", "1", "accept")), found, data)),
       True)
    ck("refuse accept where the screen now says render, the TSV not", bool(
        refused("T", rows(("T", "Smimova", "Smirnova", "0", "accept")),
                found, data)), True)
    out, _ = P.edits_batch(
        "T", rows(("T", "Smimova", "Smirnova", "1", "rendered")), found, data)
    ck("accept a rendered case edit", out, ["Smimova => Smirnova => 1"])
    ck("missing needs_render is conservative", bool(refused(
        "T", rows(("T", "kuru5", "kuruş", "accept"),
                  header=("file", "token", "candidate", "verdict")),
        found, data)), True)
    out, _ = P.edits_batch("T", rows(("T", "kuru5", "kuruş", "0", "reject")),
                           found, data)
    ck("reject writes nothing", out, [])
    out, _ = P.edits_batch("T", rows(("T", "kuru5", "kuruş", "0", "accept"),
                                     ("T", "kuru5", "kurus", "0", "reject")),
                           found, data)
    ck("one accepted and one rejected candidate resolves an ambiguity", out,
       ["kuru5 => kuruş => 2"])
    ck("two accepted candidates are refused", bool(refused(
        "T", rows(("T", "kuru5", "kuruş", "0", "accept"),
                  ("T", "kuru5", "kurus", "0", "accept")), found, data)), True)
    ck("a row that is no longer a finding is refused", bool(refused(
        "T", rows(("T", "kuru4", "kuruş", "0", "accept")), found, data)), True)
    weak = [finding("kuru?", "kuruş", 1, [4], tier="WEAK")]
    ck("a weak `?` finding needs a render", bool(refused(
        "T", rows(("T", "kuru?", "kuruş", "0", "accept")), weak,
        "400 kuru? as tribute\n")), True)

    # The count is the screen's, not the raw file's. `100kuru§` is the
    # ONS_202 case: a fourth raw occurrence nobody adjudicated.
    data = ("the kuru§ dropped\nthe large 6 kuru§ from\n"
            "values of 20 and 100kuru§.\n")
    found = [finding("kuru§", "kuruş", 1, [4]),
             finding("kuru§", "kuruş", 2, [12])]
    out, _ = P.edits_batch("T", rows(("T", "kuru§", "kuruş", "0", "accept")),
                           found, data)
    ck("a substring the screen did not report gets anchored edits", out,
       ["the kuru§ dropped => the kuruş dropped => 1",
        "6 kuru§ from => 6 kuruş from => 1"])
    rc, text = apply_batch(data, out)
    ck("apply_edits.py accepts the anchored batch", rc, 0)
    ck("the reported sites are repaired", text.count("kuruş"), 2)
    ck("the unreported site is left alone", "100kuru§." in text, True)

    # A marker on a settled line holds the token too.
    data = ("Smimova wrote.\nSmimova <!-- glyph-ok Smimova --> wrote.\n"
            "Smimova again.\n")
    found = [finding("Smimova", "Smirnova", 1, [0]),
             finding("Smimova", "Smirnova", 3, [0])]
    out, _ = P.edits_batch(
        "T", rows(("T", "Smimova", "Smirnova", "0", "accept")), found, data)
    rc, text = apply_batch(data, out)
    ck("a settled line and its marker are not rewritten",
       (rc, text.split("\n")[1]),
       (0, "Smimova <!-- glyph-ok Smimova --> wrote."))
    ck("the two reported lines are", text.count("Smirnova"), 2)

    data = "Smimova wrote.\nSmimova wrote.\nSmimova <!-- glyph-ok Smimova -->\n"
    found = [finding("Smimova", "Smirnova", 1, [0]),
             finding("Smimova", "Smirnova", 2, [0])]
    ck("a repeated line has no anchor and is refused", bool(refused(
        "T", rows(("T", "Smimova", "Smirnova", "0", "accept")), found, data)),
       True)
    # A verdict holds for its own line. `llisch` is `Ilisch` where the page
    # shows the capital and unreadable where the italic strokes are the same.
    head_l = ("file", "line", "token", "candidate", "needs_render", "verdict")
    data = "Lutz llisch, Wolfgang\nby llisch (2001)\nsee llisch 2002\n"
    found = [finding("llisch", "Ilisch", n, [o], needs_render=True)
             for n, o in ((1, 5), (2, 3), (3, 4))]
    out, _ = P.edits_batch("T", rows(
        ("T", "1", "llisch", "Ilisch", "1", "defer"),
        ("T", "2", "llisch", "Ilisch", "1", "rendered"),
        ("T", "3", "llisch", "Ilisch", "1", "rendered"), header=head_l),
        found, data)
    rc, text = apply_batch(data, out)
    ck("only the rendered lines are written",
       (rc, text.count("Ilisch"), text.split("\n")[0]),
       (0, 2, "Lutz llisch, Wolfgang"))
    ck("two verdicts on one line are refused", bool(refused("T", rows(
        ("T", "2", "llisch", "Ilisch", "1", "rendered"),
        ("T", "2", "llisch", "Ilisch", "1", "defer"), header=head_l),
        found, data)), True)
    ck("a line-less verdict that contradicts a line's is refused", bool(
        refused("T", rows(("T", "", "llisch", "Ilisch", "1", "rendered"),
                          ("T", "1", "llisch", "Ilisch", "1", "defer"),
                          header=head_l), found, data)), True)
    ck("a verdict on a line with no finding is refused", bool(refused(
        "T", rows(("T", "4", "llisch", "Ilisch", "1", "rendered"),
                  header=head_l), found, data)), True)
    # A diacritic choice: accept the marked reading, reject the plain one.
    data = "Miinzen des Kaukasus\n"
    found = [finding("Miinzen", "Münzen", 1, [0], tier="AMBIGUOUS",
                     needs_render=True),
             finding("Miinzen", "Munzen", 1, [0], tier="AMBIGUOUS",
                     needs_render=True)]
    out, _ = P.edits_batch("T", rows(
        ("T", "1", "Miinzen", "Münzen", "1", "rendered"),
        ("T", "1", "Miinzen", "Munzen", "1", "reject"), header=head_l),
        found, data)
    ck("a rendered diacritic choice is one count edit", out,
       ["Miinzen => Münzen => 1"])
    ck("a site that moved is refused", bool(refused(
        "T", rows(("T", "kuru5", "kuruş", "0", "accept")),
        [finding("kuru5", "kuruş", 1, [3])], "kuru5 and more\n")), True)


def test_table():
    print("\nthe table the screens share")
    rules = confusions.load()
    ck("the table loads", len(rules), 48)
    ck("the words screen's count is unchanged",
       len(confusions.word_subs(rules)), 70)
    ck("the proposer sees fewer rows",
       len(confusions.proposal_rules(rules)), 32)
    # Retired from the proposer by measurement (#391's pilot), still read by
    # the words screen, which compares both spellings and proposes nothing.
    words_only = {(r.frm, r.to) for r in rules if r.scope == "words"}
    for pair in (("nm", "m"), ("ij", "m"), ("lj", "m")):
        ck(f"{pair[0]} -> {pair[1]} is words-only", pair in words_only, True)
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
        ("h", "ly"), ("i", "j"), ("ii", "ü"), ("ii", "ū"), ("ij", "m"),
        ("l", "I"), ("l", "J"), ("l", "j"), ("lj", "m"), ("ll", "fl"),
        ("m", "ru"), ("n", "ri"), ("nm", "m"), ("tl", "fl"), ("v", "y")])
    # A one-way row proposes only the direction its pilot measured.
    by_pair = {(r.frm, r.to): r for r in rules}
    ck("n -> ri proposes, ri -> n does not",
       list(confusions.substitutions(by_pair[("n", "ri")])), [("n", "ri")])
    ck("and the words screen still reads both",
       {("n", "ri"), ("ri", "n")} <= set(confusions.word_subs(rules)), True)


def main():
    test_shapes()
    test_gates()
    test_candidates()
    test_file_findings()
    test_diacritic_choice()
    test_born_digital()
    test_edits()
    test_table()
    if FAILED:
        print(f"\n{len(FAILED)} FAILED")
        return 1
    print("\nall checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
