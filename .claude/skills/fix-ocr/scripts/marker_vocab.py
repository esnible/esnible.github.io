#!/usr/bin/env python3
"""Which `glyph-ok` arguments name a *class* rather than a token, and whose.

`glyph-ok` is written by five screens in this skill and read by all of them.
Unlike `head-ok`, whose `page=` says which of two screens a marker belongs to
(`detect_headings.py`'s design note), this vocabulary carries no owner mark --
so a screen asking "did any marker of mine settle something here?" cannot tell
one of its own from one of its neighbours'.

For the token arguments that is unavoidable, and #446's STALE report is
narrowed at the point of report instead: a screen speaks only about a line
where it still has a finding open. But two sub-vocabularies *are* owned, and
owned outright:

* a **finding label** -- `DIGIT`, `WELD`, `PAREN` -- is `detect_confused_glyphs.py`'s
  (`_glyph_ok`'s docstring: "Tokens **and labels**"). No other screen has a
  notion of it. Reported by a token screen it is a guaranteed false STALE:
  `WELD` is not a word of the line and never was meant to be.
* a **trace name** -- `caret`, `quote-star` -- is `detect_marker_noise.py`'s,
  and `traces.tsv` is where the names are declared. Same story.
* a **tier name** -- `GLUE`, `SPELL` -- is `detect_word_disagreements.py`'s
  (`scan`: `or tier in settled`). Same story again.

Measured on the corpus at the time #446 was worked: a report without this
exclusion called 8 label arguments STALE on files somebody had already read,
across three screens that cannot see a label at all.

All three lists are read from the screens themselves rather than copied here,
so a label, a trace or a tier added there needs no edit in this file. Nothing
here matches a marker against a line -- making the five matchers agree is
#445's job, not this module's. What is here besides the three lists is
`arguments`, which only *parses*: it says which words of a marker comment are
its arguments, a question all five answer the same way and none of them
answered safely before #446.
"""
import functools
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
TRACES_TSV = HERE.parent / "traces.tsv"


# What a marker's arguments are. Anchored on the comment that opens it, and
# refusing one that carries no argument at all, for two failures measured on
# the corpus while #446 was worked:
#
# * The five screens each match their marker **unanchored**, so that a verdict
#   is honoured wherever on the line it sits. The same looseness fires inside a
#   `reason=` that quotes the word `glyph-ok`, which a thorough reason often
#   does, and the "argument" is then a run of somebody's prose. Honouring a
#   phantom costs nothing -- it settles a finding that was going to be
#   reported anyway. *Reporting* one is a STALE line naming a word out of a
#   sentence, and 146 of the corpus's first 160 came from exactly that.
# * `<!-- source-typo reason=... -->`, a verdict about the whole line with no
#   argument, is a real shape here. The screens' own lookahead wants a space in
#   front of `reason=` and there is none to leave, so the whole reason reads as
#   the argument. The negative lookahead declines the marker instead.
#
# A marker this declines is simply not reported, which is the safe direction:
# the screens go on honouring it exactly as they did.
@functools.lru_cache(maxsize=None)
def _marker_re(names):
    return re.compile(r"<!--\s*(?:" + "|".join(names) + r")\s+"
                      r"(?!(?:page|rect|reason)=)([^\s][^\n]*?)"
                      r"(?=\s+(?:page|rect|reason)=|\s*-->|$)")


def arguments(line, names=("glyph-ok", "source-typo")):
    """The marker arguments on one line, as the file writes them, in order.

    One entry per *argument*, not per comment: 49 marker comments in this
    corpus name more than one token, and two of them can go stale while the
    third still holds.

    `names` is the screen's own marker vocabulary, because the screens do not
    share one -- `detect_marker_noise.py` reads `glyph-deferred` and no
    `source-typo`, `detect_confused_glyphs.py` reads `glyph-ok` alone. A
    screen must only be asked about markers it reads; one it does not read is
    not its to call stale.
    """
    out = []
    for m in _marker_re(tuple(names)).finditer(line):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part.strip():
                out.append(part.strip())
    return out


def labels():
    """`detect_confused_glyphs.py`'s finding labels.

    Imported inside the call, not at module scope: every screen that needs
    this module is one `detect_confused_glyphs.py` may itself want to read
    one day, and an import cycle would take the whole skill down with it.
    """
    try:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import detect_confused_glyphs as dcg
        # `VARIANT` is in `LABELS` already; it is listed in the docstring
        # there as the tier that is off by default, not as a separate name.
        return set(dcg.LABELS)
    except Exception:       # pragma: no cover -- a screen must still run
        return set()


def tiers():
    """`detect_word_disagreements.py`'s tier names, imported as `labels` is."""
    try:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import detect_word_disagreements as dwd
        return set(dwd.TIERS)
    except Exception:       # pragma: no cover -- a screen must still run
        return set()


def traces(path=None):
    """The trace names `traces.tsv` declares, which a marker may name."""
    path = pathlib.Path(path or TRACES_TSV)
    out = set()
    if not path.is_file():  # pragma: no cover -- a screen must still run
        return out
    for row in path.read_text(encoding="utf-8").split("\n"):
        if row.startswith("#") or "\t" not in row:
            continue
        cols = row.split("\t")
        if len(cols) > 1 and cols[1].strip():
            out.add(cols[1].strip())
    return out


@functools.lru_cache(maxsize=None)
def class_names():
    """Every argument that names a class rather than a token.

    No screen reports one of these STALE, its owner included. A presence test
    is the wrong question to ask about a class -- `WELD` is not a word of the
    line and was never meant to be -- so the owning screen excludes it for the
    same reason the other four do, and the four that cannot even see it are
    kept from asserting a verdict over a vocabulary they do not read.

    What this costs: a label or trace marker whose finding a later pass really
    did repair stays silent. That is #445's to take further if it is worth
    taking; a false STALE on a file somebody has already read is the worse
    failure, and before this gate existed there were 8 of them.
    """
    return frozenset(labels() | traces() | tiers())
