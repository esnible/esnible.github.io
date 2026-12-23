#!/usr/bin/env python3
"""Checks for the Latinised-transliteration screen (#456).

`tools/latin_twins.py` needs no PDF and no scan -- it compares one Markdown
file with itself -- so the whole of it can be checked here, and the whole of
it should be. It makes a strong claim about a word (the file holds this same
word twice, and one copy is damaged), which is worth only as much as the four
things it has to get right:

* a marker's text is not part of the line it is a verdict about. A `script-ok`
  whose reason quotes the garble it replaced would otherwise keep that garble
  in the vocabulary and re-report it for ever -- the same fault that let
  `page=`/`rect=` leak into four screens' settled sets (#450), and that made
  `lint_structure.py` stop seeing a duplicate it had been reporting;
* an Aramaic ideogram is Latin capitals on purpose and must never be a hit;
* a token somebody began to repair and did not finish must be reported, and
  reported apart from the rest: it is a different defect needing a smaller
  reading, and `docs/running-a-pass.md` treats a half-done class as its own
  kind of damage;
* a token of many Greek letters must not be expanded, because the count is
  exponential.

    python3 tools/test_latin_twins.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import latin_twins as lt                                        # noqa: E402

G, B, SH, D, C = "\u03b3", "\u03b2", "\u0161", "\u03b4", "\u010d"

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def main():
    print("latin_twins checks")

    # --- the mapping ------------------------------------------------------
    ck("gamma expands to both its lookalikes and to itself",
       sorted(lt.latinise(G + "w")), sorted(["Yw", "yw", G + "w"]))
    ck("the undamaged spelling is among the expansions",
       G + "w" + B in set(lt.latinise(G + "w" + B)), True)
    ck("a token with no Greek expands to itself alone",
       list(lt.latinise("pny")), ["pny"])
    ck("two Greek letters give the product of both",
       len(list(lt.latinise(G + B))), len(lt.LOOK[G]) * len(lt.LOOK[B]))
    big = G * (lt.MAX_GREEK + 1)
    ck("a token past MAX_GREEK is not expanded at all",
       list(lt.latinise(big)), [])
    ck("a token at MAX_GREEK still is",
       len(list(lt.latinise(G * lt.MAX_GREEK))), len(lt.LOOK[G]) ** lt.MAX_GREEK)

    # --- what counts as a word --------------------------------------------
    vocab = lt.vocabulary("the legend **ywP**, *Lord.*\n")
    ck("emphasis and punctuation are stripped from a token",
       sorted(vocab), sorted(["the", "legend", "ywP", "Lord"]))
    ck("a word carries the lines it appears on", vocab["ywP"], {1})

    # A marker quoting the garble it replaced is the regression this guards.
    text = (f"the legend {G}w{B} here "
            f"<!-- script-ok page=4 rect=1,2,3,4 reason=`ywP` -> `{G}w{B}` -->\n")
    vocab = lt.vocabulary(text)
    ck("a marker's quoted garble is not a word of the line",
       "ywP" in vocab, False)
    ck("the line's own text still is", G + "w" + B in vocab, True)
    _v, _seed, own, part, _lent = lt.scan(text)
    ck("so a repaired line with its marker reports nothing",
       (dict(own), dict(part)), ({}, {}))

    # --- survivors --------------------------------------------------------
    vocab = lt.vocabulary(f"{G}w{B} {B}{G}y ab pny {G}y\n")
    ck("a survivor needs a Greek letter and MIN_LEN characters",
       lt.survivors(vocab), {G + "w" + B, B + G + "y"})

    # --- the hit itself ---------------------------------------------------
    text = (f"Reverse: {G}w{B} pn{C}y, and elsewhere the same legend ywP "
            f"pncy on another coin.\n")
    _v, _seed, own, _part, _lent = lt.scan(text)
    ck("a Latinised twin of a survivor is a hit",
       {k: sorted(v) for k, v in own.items()},
       {"ywP": [G + "w" + B], "pncy": ["pn" + C + "y"]})

    # --- what is never a hit ----------------------------------------------
    _v, _seed, own, part, _lent = lt.scan(f"{G}w{B} MLK' M{G}'Y MY'R\n")
    ck("an all-capital ideogram is never a hit", (dict(own), dict(part)), ({}, {}))

    # Half-repaired: the caron survived the pass, the beta did not.
    _v, _seed, own, part, _lent = lt.scan(f"k{SH}{B}'n'k and k{SH}p'n'k\n")
    ck("a part-repaired token is reported, and apart from the whole ones",
       (dict(own), {k: sorted(v) for k, v in part.items()}),
       ({}, {f"k{SH}p'n'k": [f"k{SH}{B}'n'k"]}))

    _v, _seed, own, _part, _lent = lt.scan(f"{D}w{B} Sup SwB\n")
    ck("a hit may name two survivors when the page decides which",
       sorted(own.get("SwB", ())), [D + "w" + B])

    text = f"twk'sp{D}'k here, twk'sp5'k and twk'spS'k there\n"
    _v, _seed, own, _part, _lent = lt.scan(text)
    ck("delta's digit and letter lookalikes are both found",
       sorted(own), ["twk'sp5'k", "twk'spS'k"])

    # --- a lent seed ------------------------------------------------------
    lent = lt.survivors(lt.vocabulary(f"{G}w{B}w and {G}w{B}\n"))
    _v, _seed, own, _part, borrowed = lt.scan("the legend ywpw on this coin\n", lent)
    ck("a file with no survivor of its own finds nothing alone",
       dict(own), {})
    ck("but a lent seed finds it",
       {k: sorted(v) for k, v in borrowed.items()}, {"ywpw": [G + "w" + B + "w"]})

    text = f"{G}w{B} here and ywP there\n"
    _v, _seed, own, _part, borrowed = lt.scan(text, lent)
    ck("a self-matched hit is not repeated from the lent seed",
       (sorted(own), dict(borrowed)), (["ywP"], {}))

    # --- the printed rows -------------------------------------------------
    vocab = {"ywP": {9, 3}, "pncy": {5}}
    ck("rows come out in the order a reader meets them",
       [r[1] for r in sorted(lt.rows(vocab, {"ywP": {"a"}, "pncy": {"b"}}))],
       ["ywP", "pncy"])
    ck("a row carries every line, sorted",
       sorted(lt.rows(vocab, {"ywP": {"a"}}))[0][3], [3, 9])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
