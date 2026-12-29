#!/usr/bin/env python3
"""Checks for the verdict-marker grammar and the backfill's splice (#450).

Pure functions over strings: no corpus, no scan, no tesseract.

    python3 tools/test_verdict_rects.py

The properties here are the ways this was got wrong, or could be:

* a `reason=` is **prose**, and prose about a page may hold the word `page=`;
  reading keys out of it would move a marker to a page nobody meant;
* the three subject grammars really are three. `head-ok` names phrases
  separated by `|`, and splitting one on its spaces turns `centre square
  contains the word darb` into a hunt for the word `the`;
* a token may hold a comma of its own (`Depeartment,`), so the whole subject
  has to be offered before its comma-separated parts;
* the splice is by index with a proved slice, because these subjects hold
  kramdown escapes (`C\\*a`) -- `docs/running-a-pass.md`, *Splice by index*;
* the splice may not move the line count, which `apply_edits.py` and every
  skill's verification gate depend on, and may not change anything but the
  two keys -- which is checked by stripping them back out of both texts.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import verdict_rects as vr                                      # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def one(text, kinds=vr.VERDICT_KINDS):
    got = vr.markers(text, kinds)
    assert len(got) == 1, got
    return got[0]


def main():
    print("verdict_rects")

    # --- the grammar ------------------------------------------------------
    m = one("x <!-- glyph-ok Harrisons page=0 rect=42.5,643.8,107.5,658.4 "
            "reason=the page prints this -->")
    ck("subject", m.subject, "Harrisons")
    ck("page", m.page, 0)
    ck("rect", m.rect, (42.5, 643.8, 107.5, 658.4))

    m = one("x <!-- glyph-ok lasa reason=the page really prints `lasa` -->")
    ck("no page is None, not 0", m.page, None)
    ck("no rect is None", m.rect, None)
    ck("subject with no keys after it", m.subject, "lasa")

    # A reason is prose. Two of this corpus's own reasons discuss a page.
    m = one("x <!-- head-ok BACIA reason=a legend, already encoded at page=909 "
            "and rect=1,2,3,4 in the plate -->")
    ck("a key inside a reason is prose", (m.page, m.rect), (None, None))
    ck("subject stops at the first key", m.subject, "BACIA")

    # A 0-based page of 0 is a page, and the falsy one that a sloppy
    # `if marker.page:` would drop.
    m = one("x <!-- source-typo wlil page=0 reason=... -->")
    ck("page 0 survives", m.page, 0)

    ck("a rect of the wrong arity is no rect", vr.parse_rect("1,2,3"), None)
    ck("a rect of non-numbers is no rect", vr.parse_rect("a,b,c,d"), None)

    # --- the three subject grammars ---------------------------------------
    classes = {"WELD", "DIGIT", "quote-star"}

    def subj(text):
        return vr.subjects(one(text), classes)

    ck("a head is a phrase, not its words",
       subj("x <!-- head-ok centre square contains the word darb page=14 "
            "reason=... -->"),
       [("centre square contains the word darb", False)])
    ck("several heads split on the separator",
       subj("x <!-- head-ok Catalogue+Bibliography reason=... -->"),
       [("Catalogue", False), ("Bibliography", False)])
    # `+` since #503, where `|` was found to be a table delimiter that kramdown
    # printed on the site. A marker written the old way is still read, so no
    # verdict recorded before the change goes STALE.
    ck("a marker written before #503 is still read",
       subj("x <!-- head-ok Catalogue|Bibliography reason=... -->"),
       [("Catalogue", False), ("Bibliography", False)])
    ck("a boundary names the pair either side",
       subj("x <!-- boundary-ok sic+scheduled reason=... -->"),
       [("sic", False), ("scheduled", False)])
    # The whole and its parts are alternatives, whole first: `locate` takes the
    # first that is on the line, so a printed `Depeartment,` is not also looked
    # for as a bare `Depeartment` once the comma-bearing token has been found.
    ck("a token holding a comma is offered whole first",
       subj("x <!-- source-typo Depeartment, page=1 reason=... -->"),
       [("Depeartment,", False), ("Depeartment", False)])
    ck("a comma list is split, whole first",
       subj("x <!-- source-typo imnpossible,occured reason=... -->"),
       [("imnpossible,occured", False), ("imnpossible", False),
        ("occured", False)])
    ck("a class subject is flagged as one",
       subj("x <!-- glyph-ok WELD reason=... -->"), [("WELD", True)])
    ck("a mixed subject keeps both",
       subj("x <!-- glyph-ok WELD foo reason=... -->"),
       [("WELD foo", False), ("WELD", True), ("foo", False)])
    ck("an empty subject names nothing",
       vr.subjects(one("x <!-- glyph-ok  reason=... -->"), classes), [])

    # The vocabularies are read from the screens, not copied.
    names = vr.class_names()
    ck("the confused-glyph labels are classes", {"WELD", "PAREN"} <= names, True)
    ck("the traces.tsv names are classes", "quote-star" in names, True)
    ck("a word of the prose is not a class", "Harrisons" in names, False)

    # --- the splice -------------------------------------------------------
    text = ("one\ntwo <!-- glyph-ok Harrisons reason=the page prints this -->\n"
            "three\n")
    out = vr.splice(text, one(text), 0, (42.5, 643.8, 107.5, 658.4))
    ck("the splice writes both keys",
       out.split("\n")[1],
       "two <!-- glyph-ok Harrisons page=0 rect=42.5,643.8,107.5,658.4 "
       "reason=the page prints this -->")
    ck("the splice moves no line", out.count("\n"), text.count("\n"))
    ck("stripping the keys gives the text back",
       vr.strip_rect(out), vr.strip_rect(text))

    # An existing page is replaced, not doubled, and a disagreement with it is
    # the caller's to refuse -- the splice writes what it is given.
    text = "a <!-- head-ok BACIA page=20 reason=a legend -->\n"
    out = vr.splice(text, one(text), 20, (1.0, 2.0, 3.0, 4.0))
    ck("an existing page is replaced, not doubled", out.count("page="), 1)
    ck("the order is page then rect then reason",
       out, "a <!-- head-ok BACIA page=20 rect=1.0,2.0,3.0,4.0 "
            "reason=a legend -->\n")

    # The backslash case. The subject is never written as a literal: the
    # marker's own bytes are sliced out of the text by index.
    text = "p <!-- glyph-ok C\\*a reason=a true asterisk -->\n"
    out = vr.splice(text, one(text), 16, (1.0, 2.0, 3.0, 4.0))
    ck("a kramdown escape in the subject survives", "C\\*a" in out, True)
    ck("the escaped subject is not doubled or dropped",
       out.count("C\\*a"), 1)
    ck("stripping the keys gives the escaped text back",
       vr.strip_rect(out), vr.strip_rect(text))

    # A marker with no reason at all still gets its keys, and stays a comment.
    text = "p <!-- glyph-ok foo -->\n"
    out = vr.splice(text, one(text), 2, (1.0, 2.0, 3.0, 4.0))
    ck("a marker with no reason still closes",
       out, "p <!-- glyph-ok foo page=2 rect=1.0,2.0,3.0,4.0 -->\n")

    # --- which line a marker speaks for ------------------------------------
    text = "alpha\n<!-- head-ok Acknowledgements page=15 reason=... -->\nbeta\n"
    ck("a marker alone on its line speaks for the line before it",
       vr.content_line(text, 2), 1)
    text = "alpha <!-- glyph-ok x reason=... -->\nbeta\n"
    ck("an inline marker speaks for its own line",
       vr.content_line(text, 1), 1)
    text = "alpha\n\n<!-- head-ok X page=1 reason=... -->\nbeta\n"
    ck("a blank line is skipped on the way back",
       vr.content_line(text, 3), 1)

    # --- the screens read the same subject this does ----------------------
    # Four screens parse a `glyph-ok`/`source-typo` subject with a regex of
    # their own, and all four used to stop only at ` reason=`. Once a marker
    # carries coordinates that swallowed them: `glyph-ok JaGaDa,TiVaRa page=28
    # rect=43,657,74,666` settled the tokens `page=28`, `rect=43`, `657`, `74`
    # and `666` as well. None of the 672 such tokens the backfill would have
    # added collided with a word on its own line, so nothing was silently
    # excused -- but a coordinate is four numbers and this corpus's lines are
    # full of catalogue numbers, so the collision was a matter of time.
    sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))
    sys.path.insert(0, str(ROOT / ".claude/skills/transcribe-foreign-script"
                                  "/scripts"))
    import detect_confused_glyphs                               # noqa: E402
    import detect_rare_clusters                                 # noqa: E402
    import detect_script_garble                                 # noqa: E402
    import detect_word_disagreements                            # noqa: E402

    line = ("x <!-- glyph-ok JaGaDa,TiVaRa page=28 "
            "rect=43.0,657.0,74.0,666.0 reason=the page prints these -->")
    want = {"JaGaDa", "TiVaRa"}
    ck("detect_confused_glyphs stops at the first key",
       detect_confused_glyphs._glyph_ok(line), want)
    ck("detect_script_garble stops at the first key",
       detect_script_garble._glyph_ok(line), want)
    ck("detect_word_disagreements stops at the first key",
       detect_word_disagreements.glyph_ok(line), want)
    ck("detect_rare_clusters stops at the first key",
       {p for m in detect_rare_clusters.GLYPH_OK_RE.finditer(line)
        for p in m.group(1).split(",")}, want)
    # And a marker with no keys at all still yields its whole subject.
    bare = "x <!-- glyph-ok JaGaDa,TiVaRa reason=... -->"
    ck("a keyless marker is unaffected",
       detect_confused_glyphs._glyph_ok(bare), want)

    # --- markers() is not fooled by its own vocabulary ---------------------
    text = ("a <!-- script-ok page=3 rect=1,2,3,4 reason=... -->\n"
            "b <!-- glyph-ok x reason=... -->\n")
    ck("the verdict kinds exclude script-*",
       [m.kind for m in vr.markers(text, vr.VERDICT_KINDS)], ["glyph-ok"])
    ck("the rect kinds include script-*",
       [m.kind for m in vr.markers(text)], ["script-ok", "glyph-ok"])
    ck("the line is 1-based and counted from the file's start",
       [m.line for m in vr.markers(text)], [1, 2])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
