#!/usr/bin/env python3
r"""Find an ATX heading with no word in it: a table or plate pdfmd promoted.

A rotated column header is read horizontally by the OCR, one glyph at a time,
and `pdfmd` meets the result as a short text block standing on its own -- so
it emits a Markdown heading:

    # \>\> C **«** *O* **g «** ***%*** **g**

That line is a table's first three column headers, set vertically on the page.
Nothing in the corpus reported it. The sibling screen `detect_headings.py` has
an `UNMATCHED` tier for a `#` heading whose text matches no line of the scan,
and it is real coverage -- but it is a Markdown-against-PDF comparison, so it
costs a page open, and it is blind by construction wherever `pdfmd` reused the
PDF's own OCR text layer: there the Markdown and the layer agree on the garble,
the match succeeds, and no verdict fires. That is exactly the band where this
damage concentrates (#380, #399).

## The discriminator is not the symbols

The tempting test is "weird characters", and it is the wrong one: a legend set
in Latin capitals, a row of plate references and a denominations table all
carry punctuation and no prose. What separates damage from page furniture is
that **there is no word on the line at all** -- four or more tokens, and not
one alphabetic run of three characters or more, once Markdown emphasis, the
`pdfmd` backslash escapes, HTML comments and image paths are stripped off.

This screen reads the Markdown and nothing else. No render, no PDF, no OCR, no
spellchecker: it opens one file and makes one pass over its heading lines. It
therefore calls no `quiet()` (`docs/running-a-pass.md`) -- it opens no scan to
have an opinion about.

## The two gates, and why they are not tuning knobs

#416 measured this population and earned both of these the expensive way: a
first cut without them put correct Arabic legend blocks and real catalogue ids
in the candidate set, and a page read retired every one. They are load-bearing.

`SCRIPT`  a line carrying two or more foreign-script codepoints is a legend
          that `transcribe-foreign-script` has usually already transcribed
          correctly. Its tokens are not Latin words and never will be, so the
          wordless test fires on a line that is *finished*.
`LABEL`   a real figure sub-label or catalogue id -- `# A.`, `# 3`,
          `# I-XXIX-A-29` -- is one or two tokens. The four-token floor is
          what excludes them, and it is why this screen counts tokens before
          it looks at any of them.

## The verdicts

`DEBRIS`    the line carries C0 control bytes. Those are raw font codes the
            cmap could not decode, not an OCR reading of anything, and #222
            owns them -- a reading recovered by decoding the font, not by
            looking at the page. Separated out because the repair is a
            different one, and because a screen that reported them together
            would send a reader to a page that cannot answer.
`WORDLESS`  everything else: a grid, a plate's label row, or a rotated header.

Findings are also grouped into **runs** -- consecutive wordless headings with
only blank lines between them -- because that is the unit the damage comes in.
One destroyed table emits a heading per cell, so a run of nine is one defect
and not nine, and a reader who opens the page settles all of it at once.

## What this screen does not claim

It says a heading has no word in it. It does not say what the page has there,
which of the three shapes above it is, or what the correct text reads -- all of
that still wants the page, or the PDF's own text layer where the file is
born-digital and the rotation is simply recorded in the text object's direction
vector (#399). The findings are a candidate list, ranked by nothing.

Registered in `survey.py` as `wordless` (#476). It was deliberately left out
when it was written, on the ground that a screen earns a row once its verdicts
have been settled on real files; #416's census is that settling -- it read the
population and retired every false positive, which is where both gates above
come from. What the row carries is still a candidate list and nothing more, so
all of it is `rows` and none of it is `batch`: no finding here can be written
without the page, and the screen has no opinion about what the page says.

    detect_wordless_heads.py screen <STEM>      # the count, and an exit code
    detect_wordless_heads.py scan <STEM>...     # the lines, with their runs
    detect_wordless_heads.py scan --all         # every file
    detect_wordless_heads.py rows <STEM>        # for survey.py: one run a line

`rows` counts **runs, not lines**, because a run is the defect: one destroyed
grid emits a heading per cell, and a reader who opens that page settles all of
it at once. `screen` prints a sentence whatever it finds -- including on a
clean file, where that sentence is a stdout line and so reads as one finding --
and `scan` prints a per-file header above its findings, which makes its count
one too many. Neither is countable; this is. (#476)
"""
import argparse
import os
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve()
REPO = HERE.parents[4]
MD_DIR = pathlib.Path(os.environ.get("ONS_MD_DIR", REPO / "jons"))

# An ATX heading, which is the only line shape this screen has an opinion
# about. `pdfmd` never indents one past three spaces, but Markdown allows it.
ATX = re.compile(r"\A\s{0,3}#{1,6}\s+")
COMMENT = re.compile(r"<!--.*?-->", re.S)
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# Emphasis delimiters and inline code ticks are Markdown, not text. They are
# removed rather than blanked: no finding here carries a column.
EMPH = re.compile(r"[*_`]+")
# `pdfmd` escapes a printed `*`, `>`, `[` and more. The backslash is its
# syntax and not the page's ink, so it comes off before anything is counted --
# `# \>\> C` is three tokens of page, not six characters of noise.
ESCAPE = re.compile(r"\\(.)")
# Three letters is a word's worth. Two is an initial, a roman numeral or a
# catalogue stub, and this corpus is full of all three.
WORD = re.compile(r"[A-Za-zÀ-ɏĀ-ſ]{3,}")
# C0 controls, tab excepted: these are font codes, not characters (#222).
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
# A marker that already speaks for this line. `script-*` is the one that
# matters -- a transcribed legend keeps its old reading in a comment, and the
# comment is not the page's text.
SETTLED = re.compile(r"\b(?:script-(?:ok|deferred|guess|unreadable|verified)"
                     r"|figure-unchecked|head-ok|table-ok)\b")

MIN_TOKENS = 4          # the LABEL gate
MAX_DIGIT_SHARE = 0.5   # a data row is digits, and it is not damage
MIN_LATIN_SHARE = 0.5   # the SCRIPT gate's other half
MAX_FOREIGN = 1         # two foreign-script codepoints is a legend


def visible(line):
    """The page's own characters: Markdown and apparatus removed."""
    text = COMMENT.sub(" ", line)
    text = IMAGE.sub(" ", text)
    text = ATX.sub("", text)
    text = EMPH.sub(" ", text)
    return ESCAPE.sub(r"\1", text).strip()


def _foreign(text):
    """Codepoints in a script this corpus prints as a legend, not as prose."""
    n = 0
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if name and not name.startswith(("LATIN", "GREEK", "CYRILLIC")):
            n += 1
    return n


def _digit_share(text):
    vis = [c for c in text if not c.isspace()]
    return sum(c.isdigit() for c in vis) / len(vis) if vis else 0.0


def _latin_share(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 1.0
    return sum(unicodedata.name(c, "").startswith("LATIN")
               for c in letters) / len(letters)


def _no_word(line, previous=""):
    """`text` when this heading carries no word at all, token count aside.

    Every gate but the `LABEL` floor. Split out from `wordless` because the
    floor decides what is *reported* and this decides what a run is made of:
    see `scan`.
    """
    if not ATX.match(line):
        return None
    if SETTLED.search(line) or SETTLED.search(previous):
        return None
    text = visible(line)
    if not text:
        return None
    if WORD.search(text):                 # there is a word on the line
        return None
    if _foreign(text) > MAX_FOREIGN:      # SCRIPT
        return None
    if _latin_share(text) < MIN_LATIN_SHARE:
        return None
    if _digit_share(text) >= MAX_DIGIT_SHARE:
        return None
    return text


def wordless(line, previous=""):
    """`(verdict, text)` when this line is a heading with no word in it.

    `previous` is the line above, because a marker settling a heading is
    written either on the heading itself or on its own line above it (#343).
    """
    text = _no_word(line, previous)
    if text is None or len(text.split()) < MIN_TOKENS:   # LABEL
        return None
    return ("DEBRIS" if CONTROL.search(line) else "WORDLESS"), text


def scan(stem):
    """`[(verdict, lineno, text, run)]` for one file, `run` numbered from 1.

    One destroyed grid emits a heading per cell, so the run is the defect and
    the lines are its extent. A run is therefore broken by *content* -- a
    paragraph, a table row, a real heading -- and not by a heading that is
    wordless too but falls under the `LABEL` floor. Counting the floor as a
    break split one grid into three, which is the opposite of what a run is
    for: the two-token cell between two reported ones is the same damage, and
    a reader opening that page settles all of it at once.
    """
    path = MD_DIR / f"{stem}.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    joins = [i for i, line in enumerate(lines)
             if _no_word(line, lines[i - 1] if i else "") is not None]
    found, run, last = [], 0, None
    for i, line in enumerate(lines):
        hit = wordless(line, lines[i - 1] if i else "")
        if hit is None:
            continue
        verdict, text = hit
        # Same run when everything between this heading and the previous one
        # is blank or is itself a wordless heading.
        between = [j for j in range(last or 0, i)
                   if lines[j].strip() and j not in joins]
        if last is None or between:
            run += 1
        found.append((verdict, i + 1, text, run))
        last = i + 1
    return found


def stems():
    return sorted(p.stem for p in MD_DIR.glob("*.md"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("screen", "scan", "rows"):
        p = sub.add_parser(name)
        p.add_argument("stems", nargs="*")
        p.add_argument("--all", action="store_true",
                       help="every file in the corpus")
    args = parser.parse_args()

    if not MD_DIR.is_dir():
        print(f"no Markdown at {MD_DIR} -- set ONS_MD_DIR", file=sys.stderr)
        raise SystemExit(2)
    want = stems() if args.all else args.stems
    if not want:
        print("name a stem, or pass --all", file=sys.stderr)
        raise SystemExit(2)

    total = 0
    for stem in want:
        if not (MD_DIR / f"{stem}.md").is_file():
            print(f"{stem}: no Markdown in {MD_DIR}", file=sys.stderr)
            raise SystemExit(2)
        found = scan(stem)
        total += len(found)
        if args.cmd == "rows":
            # One line a run, nothing else on stdout: `survey.py` counts the
            # lines, and the run is the unit a reader settles. #476.
            for run in sorted({f[3] for f in found}):
                lines = sorted(f[1] for f in found if f[3] == run)
                verdicts = sorted({f[0] for f in found if f[3] == run})
                print(f"{stem}: run {run} L{lines[0]}"
                      + (f"-{lines[-1]}" if len(lines) > 1 else "")
                      + f"  {'/'.join(verdicts)}"
                      f"  {len(lines)} wordless heading(s)")
            continue
        if args.cmd == "screen":
            if found or not args.all:
                runs = len({f[3] for f in found})
                debris = sum(f[0] == "DEBRIS" for f in found)
                print(f"{stem}: {len(found)} wordless heading(s) in "
                      f"{runs} run(s)"
                      + (f", {debris} of them font debris (#222)"
                         if debris else ""))
        elif found:
            print(f"{stem}: {len(found)} wordless heading(s) in "
                  f"{len({f[3] for f in found})} run(s)")
            for verdict, lineno, text, run in found:
                shown = text if len(text) <= 72 else text[:69] + "..."
                print(f"  {verdict:<9} run {run:<3} L{lineno:<6} {shown!r}")
    raise SystemExit(1 if total else 0)


if __name__ == "__main__":
    main()
