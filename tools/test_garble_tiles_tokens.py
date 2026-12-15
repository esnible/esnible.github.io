#!/usr/bin/env python3
"""Checks that `garble_tiles.py` does not read our own Markdown as page text (#383).

`md_tokens` is the tokenizer the tile screen aligns against the scan. It hid
HTML comments and the `[Original PDF]` header -- "not page text" -- and not
kramdown's block attribute lists, so a line reading

    {: start="27"}

contributed the token `start="27"}` to the words the screen has an opinion
about. The scan has no such word, so it landed in a skip bucket or printed a
tile, and the skip buckets are the numerator and denominator of the `blind`
share the `tiles` row publishes. Noise in a published measurement.

The fix is a *line* test, not a token test, because a block attribute list is
a whole line by definition. That distinction is the thing these checks exist
to pin, and it is why the unanchored `\\{:?[^{}\\n]*\\}` that two of the word
screens share was not reused here: a brace the page actually printed -- an
OCR'd bracket closing a translated legend -- matches that form too, and
blanking one would hide a run of real words from the only screen that compares
them against the scan. So both directions are checked: an attribute line
contributes nothing, and a brace in ordinary prose still contributes.

The other invariant is the offsets. The tile cutter maps a token back to a box
on the page, so hiding a span must not move any token that survives it; and
`md_tokens` walks the hidden spans with a single forward pointer, so they must
arrive sorted and merged -- which the corpus demands anyway, since an
attribute list and a `page-start` comment share a line in places.

No `jons/` file, no PDF, no text layer, no tesseract, no second encoding; the
fixtures are string literals. PyMuPDF is optional at import there, so a plain
interpreter runs this:

    python3 tools/test_garble_tiles_tokens.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import garble_tiles as gt                          # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def words(text):
    return [t for _, _, t, _ in gt.md_tokens(text)]


def spans(text):
    """(token, start, line) for each token, which is what the cutter needs."""
    return [(t, s, ln) for s, _, t, ln in gt.md_tokens(text)]


def main():
    # --- an attribute line is apparatus ------------------------------------
    ck("a `start=` attribute line contributes no tokens",
       words('A paragraph.\n\n{: start="27"}\n\n1. an item\n'),
       ["A", "paragraph.", "1.", "an", "item"])
    ck("nor does a `.labelled` one",
       words("A paragraph.\n\n{: .labelled}\n\n- an item\n"),
       ["A", "paragraph.", "an", "item"])
    ck("nor an indented one, which kramdown still reads as a block attribute",
       words('  {: start="3"}\nprose\n'), ["prose"])
    ck("nor one sharing its line with a page-start comment",
       words('{: start="3"} <!-- page-start page=4 line=+2 -->\nprose\n'),
       ["prose"])
    ck("and the token it used to contribute is named nowhere",
       [w for w in words('{: start="27"}\nprose\n') if "start=" in w], [])

    # --- a brace the page printed is page text -----------------------------
    #
    # The counter-case, and the reason the shared unanchored regex is not what
    # is used here. These spans are in the corpus: a translated legend whose
    # closing bracket the OCR read as a brace. Blanking one hides a run of real
    # words from the screen.
    legend = "the reverse reads {In the name of Allah was struck this} below\n"
    ck("a brace opened mid-line is prose and keeps every word",
       words(legend),
       ["the", "reverse", "reads", "{In", "the", "name", "of", "Allah",
        "was", "struck", "this}", "below"])
    ck("a line opening with a brace but no colon is prose too",
       words("{tamka; with a small circle} and three more\n"),
       ["{tamka;", "with", "a", "small", "circle}", "and", "three", "more"])
    # An unterminated `{:` is not a block attribute list, so the line is prose.
    # The bare `{:` is absent from both sides of this check: it has no letter
    # or digit in it, so `plain` dropped it before #383 and drops it still.
    ck("an unterminated `{:` does not swallow the rest of its line",
       words("{: start= and then more words\n"),
       ["start=", "and", "then", "more", "words"])

    # --- the offsets, which the tile cutter maps back to a box -------------
    text = 'first line\n\n{: start="5"}\n\n1. second\n'
    ck("a token after an attribute line keeps its own offset",
       spans(text)[-1], ("second", text.index("second"), 5))
    ck("and the line count walks over the hidden span, not around it",
       [ln for _, _, ln in spans(text)], [1, 1, 5, 5])

    # --- the span list `md_tokens` walks with one forward pointer ----------
    mixed = '{: start="3"}\n\nprose\n\n<!-- c -->\n'
    ck("a comment later in the file does not displace an earlier attribute line",
       gt._hidden_spans(mixed),
       [(0, 13), (mixed.index("<!--"), mixed.index("-->") + 3)])
    ck("an attribute line after a comment is still hidden",
       words('<!-- c -->\n\n{: start="3"}\n\nprose\n'), ["prose"])
    ck("a comment touching an attribute line merges into one span",
       len(gt._hidden_spans('{: start="3"}<!-- c -->\n')), 1)
    ck("and two spans with prose between them stay two",
       len(gt._hidden_spans('{: start="3"}\nprose\n<!-- c -->\n')), 2)

    # --- what was already hidden, still hidden -----------------------------
    ck("an HTML comment is still not page text",
       words("prose <!-- figure page=3 -- a map --> more\n"), ["prose", "more"])
    ck("a multi-line comment still is not either",
       words("prose <!-- a\nb\nc --> more\n"), ["prose", "more"])
    ck("the `[Original PDF]` header is still dropped",
       words("[Original PDF](x.pdf)\n\nprose\n"), ["prose"])
    ck("a figure marker is still not a word",
       words("*[figure]* prose\n"), ["prose"])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
