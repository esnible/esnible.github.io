#!/usr/bin/env python3
"""Where a Markdown emphasis run is open, for the two `fix` commands that cut
and wrap text without asking (#324, #226).

Both defects are the same question asked in two places, and neither script
could answer it:

- `detect_headings.py fix` splits a line at a fold point. A split inside
  `**...**` leaves the opening marker dangling on the head and orphans the
  closing one in the heading, which a reader then sees -- `## Bibliography**`.
  Measured over six files: 290 findings applied, and lines with an unbalanced
  `**` going from 6 to 141.
- `detect_italics.py fix` wraps a span in `*...*`. Its test for "already
  emphasised" required the markers to be exactly flush with the located span,
  and ABBYY's run boundary routinely differs from the Markdown's by one
  character of trailing punctuation -- so a correctly italic phrase read
  `MISSING` and `fix` wrote a second set of markers into it.

One predicate answers both: **is an emphasis run open immediately before this
offset?** For the split, a fold point with a run open across it must not be
cut. For the wrap, a span that begins inside a run is already emphasised
whatever its boundary looks like, and nothing needs writing.

## What this is and is not

A delimiter scan, not a Markdown parser. It walks the maximal runs of `*` and
`_`, toggling italic on a run of one, bold on two, both on three, and reports
what is still open. That is enough for the one question asked of it, and it is
deliberately conservative where it is unsure, because both callers use the
answer to *refuse* to write.

Three things it handles because this corpus produces them:

- **`\\*` escapes.** `pdfmd` escapes a printed asterisk, and the newsletter
  sets rows of them as an ornament rule (#313), so an unescaped parity count
  would see a run open across half the file.
- **Intraword `_`.** Markdown does not emphasise on an underscore inside a
  word, and this corpus has `snake_case` in filenames and OCR noise besides.
  A `_` flanked by alphanumerics on both sides is literal.
- **Inline code.** Backtick spans are skipped: `` `a*b` `` holds no delimiter.

What it does not do: reference definitions, HTML, link titles, or the
distinction between left- and right-flanking delimiters that CommonMark uses
to decide whether `*` can open a run at all. A line where those matter will
be reported as unsafe to write rather than written wrongly, which is the
answer both callers want.
"""
import sys

MARKS = "*_"


def runs(text):
    """Yield (offset, length, char) for each emphasis delimiter run in `text`.

    Escaped markers, intraword `_`, and anything inside a backtick span are
    not delimiters and are not yielded.
    """
    i, n, code = 0, len(text), None
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2                      # an escaped anything, marker included
            continue
        if ch == "`":
            j = i
            while j < n and text[j] == "`":
                j += 1
            fence = text[i:j]
            if code is None:
                code = fence            # a code span opens
            elif code == fence:
                code = None             # and closes on a fence of equal length
            i = j
            continue
        if code is not None or ch not in MARKS:
            i += 1
            continue
        j = i
        while j < n and text[j] == ch:
            j += 1
        if ch == "_":
            before = text[i - 1] if i else ""
            after = text[j] if j < n else ""
            if before.isalnum() and after.isalnum():
                i = j                   # intraword: literal, not a delimiter
                continue
        yield i, j - i, ch
        i = j


def state_at(text, offset):
    """(italic_open, bold_open) immediately before `offset`.

    A run of three toggles both, which is how `***both***` is written.
    """
    italic = bold = False
    for at, length, _ch in runs(text):
        if at >= offset:
            break
        if length % 2:                  # 1 or 3: the italic half
            italic = not italic
        if length >= 2:                 # 2 or 3: the bold half
            bold = not bold
    return italic, bold


def open_at(text, offset):
    """Is any emphasis run open immediately before `offset`?

    This is the test both callers want. `detect_headings.py` asks it of a fold
    point before splitting there; `detect_italics.py` asks it of a span's
    start before deciding the span needs markers.
    """
    italic, bold = state_at(text, offset)
    return italic or bold


CASES = [
    # (line, offset, expected open_at, what it is)
    ("the mint stayed open until 1341. **Shams al-Din Muhammad** struck no.",
     35, True, "#324: the fold point at the words of a bold run-in label"),
    ("the mint stayed open until 1341. **Shams al-Din Muhammad** struck no.",
     33, False, "the same line, cut cleanly before the markers"),
    ("Secretary General**:  Paul Stevens", 19, True,
     "a masthead label whose opening marker the fold already ate"),
    ("plain prose with no markers at all", 10, False, "nothing open"),
    ("a *single* italic run", 3, True, "inside `*...*`"),
    ("a *single* italic run", 10, False, "after it closes"),
    ("***both at once*** and after", 3, True, "a run of three opens both"),
    ("***both at once*** and after", 20, False, "and closes both"),
    ("an ornament rule \\*\\*\\*\\*\\*\\*\\*\\* then text", 30, False,
     "#313's escaped asterisks are not delimiters"),
    ("see detect_lost_boundaries.py for the rule", 30, False,
     "intraword `_` is literal"),
    ("a _real_ underscore run", 3, True, "a flanked `_` still emphasises"),
    ("code `a*b` then text", 15, False, "a backtick span holds no delimiter"),
    ("*Fig. 13* *Jara copper coin*", 11, True, "inside the second run"),
    ("*Fig. 13* *Jara copper coin*", 9, False, "in the gap between two runs"),
]


def selftest():
    bad = 0
    for line, offset, want, what in CASES:
        got = open_at(line, offset)
        if got != want:
            bad += 1
            print(f"FAIL  open_at(..., {offset}) = {got}, want {want}: {what}")
            print(f"      {line!r}")
    print(f"{len(CASES) - bad} of {len(CASES)} cases pass")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        sys.exit(selftest())
    sys.exit("usage: emphasis.py selftest")
