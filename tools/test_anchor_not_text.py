#!/usr/bin/env python3
"""An anchor this toolchain wrote is not text the page printed (#494).

Four screens read a `jons/` file word by word, and each of them had to be told
that an id is not a word.  Measured on two files when the article anchors went
in, and every one of these was a real finding before the screen was changed:

* `variants` (`detect_confused_glyphs`) reported **17** extra rows on ONS_202,
  one per word of the slugs -- `maymun`, `aydoghdi`, `atabek` -- each of them
  a spelling this repository wrote rather than one the page prints.
* `marker-pages`/`marker-mismatch` (`detect_script_garble`) score a marker by
  how many distinctive words near it are on the page the marker names.  A
  slug's seven words are on no page at all, so they dilute the score of every
  marker within four lines of one.
* `tiles` (`garble_tiles`) already hid a block attribute list, and so did
  `clusters` and `words`; `page_markers.md_words`, which the marker alignment
  runs on, did not.
* `headings` (`detect_headings`) looks for `**` at the head of a line to find a
  run-in the scan sets as a head.  An anchor in front of it hid one: ONS_174's
  `**Dating King Menander Relative to Eukratides I**` dropped off the screen,
  and that screen is the worklist for promoting those run-ins to headings --
  the next piece of this work.

Two more were found when #502 gave 27 more files a page anchor, and both had
been wrong since the anchors went in rather than because of that write:

* `severed` (`detect_severed_paragraphs`) reads the *width* of the line above a
  break for its `margin-cut` rule, and estimates the column width as the mode
  of the widths around it.  An unstripped anchor is 25-40 characters the page
  never printed, so it both inflated the line it sat on and dragged the
  estimate: over the corpus, 48 findings were hidden and 44 reported that are
  not there.
* `tiles` (`garble_tiles`) hid a block attribute list and a comment but not an
  anchor, which arrives as the two tokens `<span` and `id="page-7"></span>` --
  on no page, in a stream whose whole job is to align against the PDF's own
  tokens.  ONS_165 and ONS_202 each carry over a thousand findings keyed to
  that alignment.

The check both of those really have to pass is **invariance**: the same file,
with and without the anchors, must give the same findings.  Measured on
ONS_137 for each of the two screens -- identical, finding for finding, after
the fix and different before it.

The regexes are deliberately line-anchored, which is `garble_tiles.ATTR_RE`'s
own reasoning: a block attribute list *is* a whole line, while an unanchored
`{...}` also matches a brace the page printed, and this corpus prints them --
an OCR'd bracket closing a translated legend.  Blanking one of those would
hide real words from the screens that compare them against the scan.

    python3 -B tools/test_anchor_not_text.py
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILLS = HERE.parent / ".claude" / "skills"
for extra in ("shared", "fix-ocr/scripts", "transcribe-foreign-script/scripts",
              "restore-headings/scripts", "clean-ocr-formatting/scripts"):
    sys.path.insert(0, str(SKILLS / extra))

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


IAL = "{: #art-a-dinar-of-hisam-al-din-aydoghdi-atabek-of-khuzestan}"
LIST_IAL = '{: start="27"}'
PRINTED_BRACE = "a legend closing with a brace {Allah} the page really prints"
ANCHOR = '<span id="page-7"></span>'
MARKER = "<!-- page-start page=6 folio=7 folio-src=extent -->"


def main():
    print("the marker alignment (page_markers.md_words)")
    import page_markers as PM
    words = PM.md_words(f"A line of prose.\n{IAL}\nMore prose.\n")
    ck("the slug is not in the stream",
       [w for w, _ in words if w in ("aydoghdi", "atabek", "art")], [])
    ck("the prose still is",
       [w for w, _ in words], ["a", "line", "of", "prose", "more", "prose"])
    ck("a list's IAL is out too", PM.md_words(LIST_IAL + "\n"), [])
    ck("a brace the page printed is kept",
       "allah" in [w for w, _ in PM.md_words(PRINTED_BRACE + "\n")], True)

    print("\nthe variants screen (detect_confused_glyphs)")
    import detect_confused_glyphs as CG
    ck("the IAL line is blanked", CG._strip_comments(IAL).strip(), "")
    ck("a comment still is",
       CG._strip_comments("word <!-- glyph-ok JaGaDa -->").strip(), "word")
    ck("prose is not", CG._strip_comments("ordinary prose"), "ordinary prose")
    ck("a brace the page printed is kept",
       CG._strip_comments(PRINTED_BRACE), PRINTED_BRACE)
    ck("the line survives the whole-text form, so line numbers do not shift",
       len(CG.ATTR_LINE_RE.sub("", f"a\n{IAL}\nb\n").split("\n")), 4)

    print("\nthe marker page score (detect_script_garble)")
    import detect_script_garble as SG
    lines = ["Nadir Shah struck these at Mashhad.", IAL, "another prose line"]
    ck("the slug is not a probe word",
       sorted(w for w in SG._distinctive_words(lines, 1)
              if w in ("aydoghdi", "atabek", "khuzestan", "hisam")), [])
    ck("the prose around it still is",
       "mashhad" in SG._distinctive_words(lines, 1), True)

    print("\nthe heading screen (detect_headings)")
    import detect_headings as DH
    ck("an anchor in front of a run-in does not hide it",
       bool(DH.MARKER_RE.match(DH.ANCHOR_LEAD_RE.sub(
           "", '<span id="art-dating-king-menander"></span> **Dating King '
               'Menander Relative to Eukratides I**'))), True)
    ck("two anchors in front of it, likewise",
       DH.ANCHOR_LEAD_RE.sub(
           "", '<span id="page-7"></span> <span id="art-x"></span> **A Title**'),
       "**A Title**")
    ck("a span with content is not stripped: it is not an anchor",
       DH.ANCHOR_LEAD_RE.sub("", '<span id="art-x">**A Title**</span>'),
       '<span id="art-x">**A Title**</span>')
    ck("a plain run-in is untouched",
       DH.ANCHOR_LEAD_RE.sub("", "**A Title**"), "**A Title**")

    print("\nthe column margin (detect_severed_paragraphs)")
    import detect_severed_paragraphs as SP
    prose = "The sentence the page printed and ended at the column margin"
    ck("an anchor does not widen the line",
       SP.printed_width(f"{prose} {ANCHOR} {MARKER}"), SP.printed_width(prose))
    ck("the marker alone did not either",
       SP.printed_width(f"{prose} {MARKER}"), SP.printed_width(prose))
    ck("prose is still measured", SP.printed_width(prose), len(prose))
    # `running_prose` gates the rule on word count, and the anchor's own
    # `<span` would be one of them.
    ck("the anchor is not one of the line's words",
       SP.running_prose(f"two words {ANCHOR}"), False)
    ck("a full line of prose still is",
       SP.running_prose(prose), True)
    ck("an anchor does not make a short line long enough to count",
       SP.running_prose(f"only four words here {ANCHOR} {ANCHOR} {ANCHOR}"), False)

    print("\nthe tile stream (garble_tiles)")
    import garble_tiles as GT
    toks = [t for _s, _e, t, _l in GT.md_tokens(f"the end of it {ANCHOR} {MARKER}\n")]
    ck("neither token of the anchor reaches the stream",
       toks, ["the", "end", "of", "it"])
    ck("a span with content is page text and stays",
       [t for _s, _e, t, _l in GT.md_tokens('<span id="x">kept</span>\n')],
       ['<span', 'id="x">kept</span>'])
    ck("the prose on a line of its own is untouched",
       [t for _s, _e, t, _l in GT.md_tokens("plain prose\n")], ["plain", "prose"])

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
