#!/usr/bin/env python3
"""Checks for the corrigendum family's entry into `ARTICLE_HEADS` (#464).

`detect_section_heads.py` keeps two vocabularies. The standing newsletter heads
are matched on head-casing alone; the *article* heads are ordinary English words
that turn up in running prose, so each is admitted only when the match **is** a
complete emphasis run with the delimiters its own. `Corrigendum`, `Corrigenda`,
`Erratum` and `Errata` joined the second list, where `Addendum` and `Postscript`
already were.

Everything that admission rests on is a decision a corpus count cannot show:
that each of the four is reachable at all, that the longer of a shared-prefix
pair is not shadowed by the shorter, that a mention in prose is still refused,
and that the verdicts the repair reads are the ones the run's position earns.
Each is checked here against text written by hand, so no corpus, no PDF and no
spellchecker are needed:

    python3 tools/test_article_heads.py

Deliberately not checked here: that the corpus holds exactly the nine glued
heads the issue measured. That is a corpus question and the screen is its own
cheap proof -- `detect_section_heads.py scan --all` reads every file in a
fraction of a second and opens no PDF.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/restore-headings/scripts"))

import detect_section_heads as S              # noqa: E402

FAMILY = ("Corrigendum", "Corrigenda", "Erratum", "Errata")

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def heads(line):
    """The article-head text this line offers up, in order."""
    return [m.group(0) for m in S.article_head_matches(line)]


def verdicts(line):
    return [v for v, _m, _c, _n in S.classify_line(line)]


def main():
    print("the four words are in the vocabulary, and only that list")
    for w in FAMILY:
        ck(f"{w} in ARTICLE_HEADS", w in S.ARTICLE_HEADS, True)
        # The standing-head list is matched on casing alone, with no run
        # required. A corrigendum head must not reach that door: `Corrigenda`
        # is ordinary enough to be written in a sentence.
        ck(f"{w} not in SECTION_HEADS", w in S.SECTION_HEADS, False)

    print("\na lone emphasis run is the head, at any depth and in any case")
    ck("*Corrigenda*", heads("Steve Album *Corrigenda*"), ["Corrigenda"])
    ck("**Corrigendum**", heads("...convenient. **Corrigendum** Paul Murphy"),
       ["Corrigendum"])
    ck("***Errata***", heads("...tome. ***Errata*** Towards the end"), ["Errata"])
    ck("_Erratum_", heads("...page 6. _Erratum_ In Indian Miscellany"), ["Erratum"])
    # ONS_141 sets it in capitals; the vocabulary match is IGNORECASE and the
    # match returned is the page's own spelling, not the tuple's.
    ck("**ERRATUM** keeps its own case",
       heads("...on page 6 **ERRATUM** There is a small correction"), ["ERRATUM"])
    # A typesetter's colon or stop belongs to the head and comes off with it.
    ck("**Corrigenda:**", heads("...dynastically. **Corrigenda:** In the report"),
       ["Corrigenda"])
    ck("*Errata.*", heads("...publications. *Errata.* Towards the end"), ["Errata"])

    print("\nthe longer of a shared-prefix pair is not shadowed by the shorter")
    # `Corrigenda` is a prefix of `Corrigendum` only up to its ninth letter, so
    # the alternation must fall through rather than match ten characters of
    # eleven and leave a stray `m` outside the head. Same for Errat-a/-um.
    ck("Corrigendum matches whole", heads("x. **Corrigendum** y"), ["Corrigendum"])
    ck("Erratum matches whole", heads("x. **Erratum** y"), ["Erratum"])

    print("\na mention is still refused, which is why these need the run")
    ck("bare word, no run", heads("See the Corrigenda on page 3 for details."), [])
    ck("run shared with other words",
       heads("...1962. *Corrigenda and Addenda* to the catalogue"), [])
    ck("run is a longer phrase",
       heads("...1962. *Corrigendum to the Fedorov article* follows"), [])
    # The trailing guard refuses a hyphen that continues the word.
    ck("hyphen continues the word", heads("...1962. *Corrigendum-style* note"), [])
    ck("word continues after", heads("...1962. *Corrigendas* were issued"), [])

    print("\nthe verdict follows the run's position, as the repair reads it")
    # Appended to a paragraph that closes a sentence: one cut, no doubt.
    ck("appended after a full stop",
       verdicts("...more convenient. **Errata**"), ["GLUED-END"])
    # Appended where the prose does not close: cutting there may sever a
    # sentence, so it is a review and never a fix.
    ck("appended after an open clause",
       verdicts("...find It more appropriate or more convenient Steve Album "
                "*Corrigenda*"), ["GLUED-END-OPEN"])
    # Opening the line with prose running on after it.
    ck("opens the line",
       verdicts("**Corrigenda** This relates to Gilbert Tan's article."),
       ["GLUED-RUNIN"])
    # Prose both sides, set off in a run of its own.
    ck("prose both sides",
       verdicts("...Mint Location: Samarkand. **Corrigendum** For the article "
                "'Fifth Century Sasanian Coins'"),
       ["GLUED-BOTH"])
    # A line that is already a heading does not offer a second head here: the
    # family is article-scoped and arrives glued to prose, not beside a `#`.
    ck("already a heading", verdicts("## Corrigenda"), [])

    print("\nthe fix/review split the repair depends on")
    ck("GLUED-END is fixable", "GLUED-END" in S.FIXABLE, True)
    ck("GLUED-RUNIN is fixable", "GLUED-RUNIN" in S.FIXABLE, True)
    ck("GLUED-END-OPEN is review only", "GLUED-END-OPEN" in S.REVIEW, True)
    ck("GLUED-BOTH-OPEN is review only", "GLUED-BOTH-OPEN" in S.REVIEW, True)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
