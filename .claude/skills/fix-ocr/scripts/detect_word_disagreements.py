#!/usr/bin/env python3
r"""Find the words `pdfmd` got wrong, by asking a second encoding of the same PDF.

`detect_lost_boundaries.py` already aligns our encoding against a second OCR of
the same scan, and says in as many words that it is *not* trusting that second
encoding about words -- only about layout. This is the other half: trust it
about words, in the one direction where the disagreement is informative.

The direction matters. The second encoding is wrong about plenty, and a bare
diff is useless -- ONS_171 yields 3,211 token disagreements, because two OCR
engines reading a page of Russian bibliography and Kharoshthi transliteration
disagree constantly and neither is right. What is informative is a disagreement
where *our* side carries the mark of damage and theirs does not. That is a
shape test, not a vote, and it is what the tiers below are.

## What it finds that nothing else can

The letter-level confusions whose evidence is not in the Markdown at all.
`detect_confused_glyphs.py`'s PUNCT label catches the ones that leave an odd
character behind -- a `/` where a `z` was. The rest leave nothing but a
plausible-looking word:

    Pconomically                -> Economically          (E read as P)
    The thii d (Qunghi at) pei lod  -> The third (Qunghrat) period   (r as i)
    I he second wave            -> The second wave        (T as I)
    168 (m F-nglish)            -> 168 (in English)       (in as m, E as F-)
    LIST Of Tl Ih RULERS        -> LIST OF THE RULERS      (THE as Tl Ih)
    Coins of 4hom kingdom       -> Coins of Ahom Kingdom   (A as 4)
    a l969Chnstiesale^          -> a 1969 Christie sale    (1 as l, ri as n)
    albumf§sonic net            -> album@sonic.net         (@ as f§)
    pieces cut \\ as the same   -> pieces cut was the same (w as \\)
    35. *IE* / 36. /E / 37. *K.*  -> Æ                     (the ligature)

cspell does report some of those -- `Pconomically`, `thii`, `nglish` and
`Chnstiesale` are all in the 713 unknowns it finds in ONS_171. They are not
invisible there, they are unranked: six needles in 713, and an eye read down
that list writes them off as more transliteration. This screen's SPELL tier is
the same six with the right reading beside them.

## Confidence tiers

Every tier first vetoes the finding when *their* span is garble too, which is
the only thing the second encoding has to be right about for any of this to
work. Then:

ODD     our span carries something that is never part of an English word --
        `/`, `\`, `^`, `|`, `§`, a bracket, a digit theirs does not have, or
        the `Æ` theirs has and ours does not. The strongest shape there is,
        because no second opinion is really needed about *whether* ours is
        damaged; the second encoding is only supplying the word. 153 findings
        in ONS_171 and over nine in ten of them real.

        It overlaps `detect_confused_glyphs.py`'s PUNCT label by design.
        There the reading is guessed from a dictionary, here it is read off a
        second pass over the same pixels, and the two agreeing is worth a
        lot: both call ONS_171's `Khu/istan` `Khuzistan`.

SPELL   ours holds a word cspell does not know and every word on theirs is
        one it does. This is the ranked version of a scanned file's cspell
        list -- 227 in ONS_171 against the 713 unknowns cspell reports there,
        each with a reading beside it.

SHAPE   neither of those asked what the two spans *are*. They asked whether
        ours holds a character, or a word, that some list has an opinion
        about -- and the damage that outlives every screen in this repo is
        the damage no list has an opinion about. `m` for `in`, `I he` for
        `The`, `onh` for `only`, `ot` for `of`, `bv` for `by`, `ihe` for
        `the`, `F scaping` for `Escaping`, `pei lod` for `period`: every one
        of them spellchecks clean on both sides and carries no odd character.

        What they do carry is a *shape*. Our span differs from theirs by one
        substitution out of `CONFUSIONS` -- the glyph pairs OCR actually
        confuses, each one either in SKILL.md's "Common OCR error patterns"
        or measured on a file here. Two substitutions are allowed when the
        two sides have different token counts, because an English word does
        not divide in two and the split is evidence of its own: that is how
        `Tl Ih` reaches `THE`.

        Only substitutions count. A free insertion or deletion does not, and
        that restraint is the tier: it keeps `tanga`/`tang` and every other
        one-letter difference between two plausible readings out, while
        `m`/`in` comes in. 3,871 findings across the 19 files with a second
        encoding, 166 of them in ONS_171, and roughly six in seven real.

GLUE    the two encodings agree on the words and not on what is between
        them. A token-aligned screen cannot see this at all, and it is where
        the shattered `Æ` of a coin catalogue lands: ONS_171's
        `38..E of Azilises` tokenises to `38` and `E`, exactly as their
        `38) E` does, so there is no word disagreement to tier and the mark
        the page really prints -- `38. Æ` -- leaves no trace in any token.
        284 findings over the 19 files, and the narrowest tier here: a
        separator is only reported when ours holds a character that is never
        punctuation, or two sentence marks in a row, and theirs does not.
        Markdown's own escapes and the `|` of a table are excluded, or every
        restored table in the corpus is a finding.

CAPS    theirs is a word printed in capitals and ours is not. Nothing about
        the letters has to be wrong for this to be damage -- `Tl Ih` for
        `THE`, `BiLudd.` for `BILLARD.`, `OlAEAHNH` for a Greek legend's
        `ΦIAEΛHNH` -- and case is the one thing both encodings read off the
        same ink and neither normalises. 58 findings over the 19 files, every
        one of the five in ONS_171 a defect.

Everything else is reported only under `--all`, and most of it is noise: two
engines spelling the same hard name differently, a diacritic one of them saw,
a number one of them misread.

## Keeping the evidence the alignment used to throw away

Three structural losses, all of them in `disagreements()` rather than in any
tier, and each one measured on ONS_171:

- **A run too wide to use whole was dropped.** Where the two encodings
  ordered a book list differently, difflib aligns twenty of our tokens
  against their one `Ahom` -- and our `4hom` is the last of the twenty.
- **A run crossing a block boundary was dropped.** `Ya/id onh` and `I he`
  fall in one replace run across a blank line, so all three went.
- **A short agreement ended the region.** Two encodings that disagree either
  side of one surviving `pp.` came out as a delete and an insert, and
  `insert`/`delete` carry no reading, so nothing was looked at.

`refine()` answers all three the same way: the region is kept, and the pairs
inside it are proposed one at a time -- but only pairs the shape test
matches. The guard the width limit existed for still holds, because a pair
that passes that test is evidence on its own and does not depend on the
run's alignment being right.

## The honest limits

- **A passage their encoding put somewhere else.** ONS_171's
  `168 (m F-nglish)` sits in a publications list our encoding and theirs
  order differently: their reading of that entry is 60 lines away in their
  file, so the region holds 316 of our tokens against 10 of theirs and the
  words to compare are not in it at all. This is a document-level alignment
  problem and no tier can reach it. cspell does report the `nglish`, and
  SKILL.md's standalone-`m` grep now reaches the `(m `.
- **cspell has a four-character floor.** It does not know `onh`, `Tl`, `bv`
  or `ot` -- it never looked at them. So neither the SPELL tier nor the
  direction veto can speak for a short token, and SHAPE reports it with no
  direction test at all: ONS_171's `Pir` comes back as their `Prr` five
  times, and ours is right every time.
- **A plausible English misspelling of ours.** `beseiged`, `quarelled`,
  `certainely`, `suceeded`, `commited` in ONS_171 -- SPELL offers the
  corrected form, because the second engine's language model normalised what
  the typist actually wrote. SKILL.md's "a spelling the engine normalised" is
  about exactly this. The page is what settles it, and the answer is often
  `source-typo`.

## What it costs to be wrong

Nothing is written. Every finding is a word to look at on the page, and the
page is the only thing that settles it: where the two encodings disagree, at
least one is wrong, and *both* being wrong is ordinary. A reading corroborated
by the second encoding is still a candidate, not evidence.

## Running it

    detect_word_disagreements.py scan ONS_171
    detect_word_disagreements.py scan ONS_171 --all
    detect_word_disagreements.py scan ONS_171 --second path/to/other.md
    detect_word_disagreements.py rows ONS_171      # file<TAB>line+span<TAB>context

`rows` is for counting and for the `words` row of `docs/screens.tsv`, **not**
for `crop_sheets.py`: its third field is a line in the Markdown, not a page of
the scan. This screen never opens the PDF. Find the page from the nearest
`<!-- page-start -->` above the reported line.

`scan` exits non-zero when there is something to look at, and **2** with
`no second encoding` when there is nothing to compare against -- not 0, which
is a measurement meaning clean (#300). Both modes also report how much of the
file the second encoding was in a position to speak for at all: `scan` says it
in prose under the tier summary, `rows` as a `# blind N of M` line that
`survey.py` reads into the `blind` column (#362). Second encodings are looked for at
`$ONS_SECOND_DIR/<stem>/<stem>.ou.md`, with `ONS_SECOND_DIR` defaulting to
`~/personal/ocr-junk`.

A finding the scan shows is really printed is retired inline with the marker
the other fix-ocr screens use -- `<!-- glyph-ok Khwari reason=... -->` -- which
settles every occurrence of the tokens it names on its own line. Two limits on
that, both measured:

* A quote mark at a token's edge is punctuation, and `WORD_RE` cuts the token
  for `'Farshi'` with the quotes attached, so `glyph-ok Farshi` did not match
  its own finding. `edgeless()` strips the edges and never the inside, where
  this corpus needs the mark (`al-Mada'in`).
* **A marker naming a word does not settle a `GLUE` finding.** That tier is
  the case where both encodings agree on the words and differ only on what
  lies between them, so a verdict about a word cannot be a verdict about the
  separator. ONS_171's line 656 carries `glyph-ok 'Bull` from a different
  finding on the line and was retiring `Elephant/ Bull`; nine real defects
  across two files were being closed this way, among them `eight~hundned` for
  `eight-hundred` and `tanga=44` for `tanga--44`.

A marker is reported `STALE` on stderr, in every mode, when **no token of its
line answers to it** -- the generalisation of that first limit, and #446's
subject. `edgeless()` was written because one marker was noticed by eye to be
failing its own finding; every other marker in the corpus failing the same way
was invisible, because this screen read the mismatch and said nothing, and a
later pass editing the token a marker names is the ordinary outcome of a
letters pass. stderr keeps the report out of the worklist `survey.py` counts,
so no `docs/screens.tsv` count moves, and the marker is reported and never
removed: a verdict that cost a page read, naming a token that has moved to the
next line, is recoverable information. `stale_markers` has the test and what
holds this screen back from the three other readers of `glyph-ok`.

A verdict about a *class* of findings goes in `docs/exceptions.tsv` under the
`words` screen instead, because a marker is line-scoped and some classes run
the length of a file: ONS_169's bibliography labels are 71 findings of one
fact -- the second encoding reads section I's Roman numeral as the digit 1 --
and 71 markers recording it would be worse than the row that does. The count
here stays as measured either way; the excepted findings are reported beside
it and never subtracted. See `shared/exceptions.py`.
"""

import argparse
import bisect
import collections
import difflib
import os
import pathlib
import re
import subprocess
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
MD_DIR = REPO / "jons"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "shared"))
try:
    import exceptions as exceptions_tsv
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None
import marker_vocab  # noqa: E402 -- after the path insert
import line_verdicts as LV  # noqa: E402 -- after the path insert

# The tiers this screen reports, and the second thing a `glyph-ok` here may
# name instead of a token: `glyph-ok GLUE` settles the separator finding on
# its line and says nothing about the words either side of it (`scan`). Listed
# so that `marker_vocab` can keep the *other* four readers of `glyph-ok` from
# calling one of them a missing token -- the collision `head-ok` avoids with
# `page=` and this vocabulary has no owner mark for. Keep it in step with
# `classify` and the `GLUE` tier `pairs` emits.
TIERS = ("GLUE", "ODD", "SPELL", "SHAPE", "CAPS", "OTHER")
SECOND_DIR = pathlib.Path(
    os.environ.get("ONS_SECOND_DIR", "~/personal/ocr-junk")).expanduser()

# The same word shape `detect_lost_boundaries.py` aligns on, so the two screens
# agree about what a token is.
WORD_RE = re.compile(r"[0-9A-Za-zÀ-ɏĀ-ſ'’]+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# Line-bounded: a `<` in OCR garble must not blank everything down to the next
# `>` (#407; see detect_rare_clusters.TAG_RE).
TAG_RE = re.compile(r"</?[a-zA-Z][^<>\n]*>")
# kramdown's own attribute blocks: `{: .labelled}`, `{start="3"}`. Ours, not
# the OCR's, and left in they become a disagreement on every list in the file.
ATTR_RE = re.compile(r"\{:?[^{}\n]*\}")

# Characters that are never part of an English word. `*`, `_` and `` ` `` are
# deliberately absent: they are our own emphasis markup, and counting them made
# every italic bibliography title an ODD finding.
ODD = set("/\\^|§~<>+=#$%&@[]{}")

# A span of ours whose own odd character is printed, measured over the corpus:
# a URL, an e-mail address, a fraction, a date range `1153/1740-1`, and the
# `b/w` of `14 b/w plates`.
PRINTED = re.compile(
    r"https?://|www\.|@[a-z]|\bb/w\b|\d/\d|^\d+(?:-\d+)?/|/\d{3,4}", re.I)

# An opcode wider than this is not a word confusion. Two encodings that have
# drifted apart over a table or a plate caption produce long replace runs, and
# a reading taken off one of those is a guess about a region, not a word.
# A separator no printed page sets: a character that is never punctuation, two
# sentence marks in a row (but not an ellipsis, which is printed), or a mark
# the OCR doubled around a letter it could not place. `*`, `_` and `` ` `` stay
# out for the same reason they stay out of ODD -- they are our own markup.
GLUE_ODD = re.compile(r"[/\\^§~+=#$%&@{}]|(?<!\.)\.\.(?!\.)|[,;:][.,;:]")

CAPS = re.compile(r"[A-Z]{3,}")

MAX_RUN = 6

# A divergent region wider than this is not refined at all, and a short run
# of agreement inside one does not end it: the publications lists where the
# two encodings order the entries differently come out as a delete and an
# insert either side of one surviving `pp.`, and the garble is in between.
MAX_PAIRS, EQ_BRIDGE = 20000, 2

# What `disagreements()` reports about itself: how much of our file the oracle
# was in a position to speak for at all. `blind` is our tokens that left the
# alignment without any tier having been offered them -- `gone` where their
# side of a region is too small to have held a counterpart, `wide` where
# `refine()` declined the region whole. Both are counted in our tokens, and
# `gone` is a lower bound by construction: see `disagreements()`.
Coverage = collections.namedtuple("Coverage", "tokens blind gone wide")


# The shapes one glyph is read as when its ink survives and its letterhood
# does not. The table is shared with `propose_confusions.py` and the
# `flagWords` review tool, and lives in `fix-ocr/confusions.tsv` so a rule
# added for one of them is not a second copy in the other two. `word_subs()`
# is the legacy slice this screen has always matched: `where=any`, `kind`
# letter, `scope` words/both. Widening the table for the proposer therefore
# does not move the `words` row until that widening is separately measured.
sys.path.insert(0, str(HERE))
from confusions import word_subs  # noqa: E402 -- after the path insert

SUBS = word_subs()
# A split or a merge is evidence in itself -- English words do not divide in
# two -- so a pair whose token counts differ is allowed a second substitution.
MAX_OPS, MAX_OPS_SPLIT = 1, 2


def wordkey(span):
    """A span reduced to its letters and digits, folded.

    What two readings have to differ in to count as two readings: `only` and
    `only.` are one.
    """
    return "".join(c for c in fold(span) if c.isalnum())


def shape_ops(a, b, limit):
    """How many table substitutions turn `a` into `b`, or None if none do.

    Only substitutions count. A free insertion or deletion does not, and that
    is the whole restraint of the tier: it is what keeps `tanga`/`tang`,
    `yambs`/`yamb's` and every other one-letter difference between two
    plausible readings out of it, while `m`/`in` and `onh`/`only` come in.
    """
    inf = limit + 1
    n, m = len(a), len(b)
    dp = [[inf] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            cost = dp[i][j]
            if cost > limit:
                continue
            if i < n and j < m and a[i] == b[j] and cost < dp[i + 1][j + 1]:
                dp[i + 1][j + 1] = cost
            for x, y in SUBS:
                if a.startswith(x, i) and b.startswith(y, j):
                    ni, nj = i + len(x), j + len(y)
                    if cost + 1 < dp[ni][nj]:
                        dp[ni][nj] = cost + 1
    return dp[n][m] if dp[n][m] <= limit else None


def shape_match(our_words, their_words):
    """The table substitutions between the two sides, or None.

    The sides are joined without their spaces, so a lost space is free: that
    is how `I he` reaches `the` and `Tl Ih` reaches `THE`.
    """
    a = "".join(fold(w) for w in our_words)
    b = "".join(fold(w) for w in their_words)
    if not a or not b or a == b:
        return None
    split = len(our_words) != len(their_words)
    limit = MAX_OPS_SPLIT if split else MAX_OPS
    # Every pair in the table changes the length by at most one, so this is
    # necessary before the matrix is worth building -- and `refine` asks the
    # question hundreds of thousands of times over a corpus.
    if abs(len(a) - len(b)) > limit:
        return None
    ops = shape_ops(a, b, limit)
    return ops if ops else None


def blank(match):
    """Spaces of the same length, newlines kept, so line numbers stay true."""
    return re.sub(r"[^\n]", " ", match.group(0))


def load(path):
    text = pathlib.Path(path).read_text(encoding="utf-8")
    for pattern in (COMMENT_RE, IMAGE_RE, TAG_RE, ATTR_RE):
        text = pattern.sub(blank, text)
    return text


def fold(word):
    """Lowercased and stripped of diacritics.

    Folding is what keeps this screen off `detect_confused_glyphs.py`'s
    VARIANT backlog: the second encoding prints `Qunghrāt` where we print
    `Qunghrat`, and that is a disagreement about marks, not about letters.
    """
    d = unicodedata.normalize("NFKD", word.lower())
    return "".join(c for c in d if not unicodedata.combining(c))


QUOTE_KIND = str.maketrans({c: '"' for c in "'\u2019\u2018\"\u201c\u201d"})


def unquoted(word):
    """`word` with every kind of quote mark reduced to one.

    Which mark an encoding picked for a quote is not a disagreement about the
    letters, and `detect_quote_pairs.py` owns the mark itself. Ours prints
    `"withdrawers"` where theirs prints `'withdrawers'`, and `Mu'awiya`
    where theirs prints `Mu\u2019awiya`: spans that differ by nothing a reader
    of this screen could act on, and the second of those shapes is all over a
    corpus of transliterated Arabic. The *kind* is normalised and the
    *presence* is not, so a dropped `ayn -- ours `Mut'` against their `Mut`
    -- still reports.
    """
    return word.translate(QUOTE_KIND)


def edgeless(word):
    """`word` without the quote marks at either end.

    `WORD_RE` admits `'` because this corpus's transliterations need it
    inside a word (`al-Mada'in`, `Mut'`). At a token's edge the same
    character is a quotation mark, so the token cut from `'Farshi'` is
    `'Farshi'` with the quotes on it -- and `glyph-ok Farshi`, written from a
    span that had none, then failed to settle its own finding. Only the
    edges are touched, so a word's own apostrophe survives.
    """
    return word.strip("'\u2019\u2018\"\u201c\u201d")


def tokenise(text):
    return [(m.group(0), m.start(), m.end()) for m in WORD_RE.finditer(text)]


def line_index(text):
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


def span_of(text, toks, i, j):
    """Raw text of tokens i..j-1, grown over whatever is glued to either end.

    The growth is the point. The damage is often *in* the glue -- `38..E` for
    `38. Æ`, `albumf§sonic` for `album@sonic` -- so a span cut at the token
    boundaries would hand back `E` and `sonic` and lose the evidence.
    """
    s, e = toks[i][1], toks[j - 1][2]
    while s > 0 and not text[s - 1].isspace():
        s -= 1
    while e < len(text) and not text[e].isspace():
        e += 1
    return text[s:e].strip().strip("*_`"), s


def glyph_ok(line):
    """The tokens a marker on this line has already settled.

    `source-typo` counts alongside `glyph-ok`: it says the page prints the
    word as we have it and the author is the one who misspelled it, which is
    exactly the verdict this screen's SPELL tier otherwise keeps proposing to
    overturn. ONS_171 carries `represnted` and `Tabrari` under that marker and
    reported both until this read it.
    """
    settled = set()
    for m in re.finditer(r"(?:glyph-ok|source-typo)\s+([^\s][^\n]*?)"
                         r"(?=\s+(?:page|rect|reason)=|\s*-->|$)", line):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part:
                settled.add(part.strip())
    return settled


# The marker names this screen reads. `glyph-deferred` is absent because
# `glyph_ok` above does not read it, and a marker a screen cannot honour is
# not that screen's to call stale.
MARKER_NAMES = ("glyph-ok", "source-typo")


def stale_markers(raw, text):
    """`[(line, argument)]` for the markers this screen can see no subject for.

    #446. Five screens in this skill read `glyph-ok` / `source-typo`, match it
    against the line it sits on, and until now failed that match in silence. A
    later pass edits the token a marker names -- the normal outcome of a
    letters pass, the token being the thing repaired -- so the verdict stops
    matching, the finding comes back looking like one nobody ever read, and it
    buys a second page read. This screen's own `glyph-ok Farshi`, which failed
    against a finding of `'Farshi'` and was found by eye, is the class.

    The test is **this screen's own matcher**, run with no finding required:
    no token of the line answers to the argument under the two forms `scan`
    compares (raw, and `edgeless`). Not "the marker suppressed no finding this
    run": `scan` consults a marker only on a line where the two encodings
    disagree, which is a small minority of the lines markers sit on, so nearly
    every marker in the corpus is "unused" here and almost none of them stale.

    `marker_vocab.class_names()` is the gate on what this screen may speak
    about: an argument naming a class rather than a token -- this screen's own
    tier names among them, since `glyph-ok GLUE` settles the separator finding
    and not a word -- is nobody's to call a missing token. `glyph-ok` has four
    readers in this skill and, unlike `head-ok`, no `page=` to tell them
    apart.

    `text` is the blanked text, not `raw`: a marker's own argument must not
    count as a token of the line it is a verdict about (#343).
    """
    foreign = marker_vocab.class_names()
    out = []
    for lineno, (rawline, line) in enumerate(zip(raw, text), 1):
        args = [a for a in marker_vocab.arguments(rawline, MARKER_NAMES)
                if a not in foreign]
        if not args:
            continue
        forms = set()
        for m in WORD_RE.finditer(line):
            token = m.group(0)
            forms |= {token, edgeless(token)}
        out.extend((lineno, a) for a in args
                   if not ({a, edgeless(a)} & forms))
    return out


def cspell_unknown(words):
    """The subset of `words` cspell does not know, lowercased.

    Chunked because cspell caps one input at 10,000 reported problems and
    truncates the rest silently -- a truncated answer here reads as "every
    one of those spells correctly", which would empty the SPELL tier.
    """
    unknown = set()
    words = sorted(words)
    for i in range(0, len(words), 9000):
        try:
            out = subprocess.run(
                ["cspell", "--config", str(REPO / "cspell.config.yaml"),
                 "--no-progress", "--no-summary", "--words-only", "--unique",
                 "stdin"],
                input="\n".join(words[i:i + 9000]),
                capture_output=True, text=True, cwd=REPO).stdout
        except FileNotFoundError:
            sys.exit("cspell is not on PATH")
        unknown.update(w.lower() for w in out.split())
    return unknown


def find_second(stem, override=None):
    if override:
        path = pathlib.Path(override).expanduser()
        return path if path.is_file() else None
    path = SECOND_DIR / stem / f"{stem}.ou.md"
    return path if path.is_file() else None


def refine(ta, tb, ka, kb, i1, i2, j1, j2):
    """Sub-pairs of a replace run that cannot be used whole.

    Three reasons a run is unusable whole, all of them in this module's
    docstring under "Keeping the evidence the alignment used to throw away":
    it is wider than `MAX_RUN`, our span crosses a block boundary, or the
    region came out as a `delete` and an `insert` either side of a short
    agreement, where neither opcode proposes anything for the other side.

    The guard the width limit exists for still holds: a reading taken out of a
    divergent region is a guess about the region. So nothing is emitted here
    unless the pair passes the shape test, which is evidence of its own and
    does not depend on the run's alignment being right.
    """
    n, m = i2 - i1, j2 - j1
    if n * m > MAX_PAIRS:
        return []
    cands = []
    for p in range(i1, i2):
        for q in range(j1, j2):
            offset = abs((p - i1) - (q - j1))
            for di, dj in ((1, 1), (2, 1), (1, 2)):
                if p + di > i2 or q + dj > j2:
                    continue
                ops = shape_match(ka[p:p + di], kb[q:q + dj])
                if ops:
                    cands.append((ops, offset, p, p + di, q, q + dj))
    out, used_a, used_b = [], set(), set()
    # Cheapest first, and among equals the pair that sits in the same place in
    # both -- a region two encodings ordered differently will offer the same
    # reading from several distances, and the nearest is the one to believe.
    for ops, offset, a1, a2, b1, b2 in sorted(cands):
        if used_a & set(range(a1, a2)) or used_b & set(range(b1, b2)):
            continue
        used_a |= set(range(a1, a2))
        used_b |= set(range(b1, b2))
        out.append((a1, a2, b1, b2))
    return sorted(out)


def glue_pairs(ours, theirs, ta, tb, sm):
    """Where the two encodings agree on the words and not on what is between.

    A token-aligned screen cannot see this at all, and it is where the `Æ`
    shatter lands: ONS_171's `38..E of Azilises` tokenises to `38` and `E`,
    exactly as their `38) E` does, so there is no word disagreement to tier
    and the mark that is really printed -- `38. Æ` -- leaves no trace in any
    token. Only the separator carries it.
    """
    # Which of their tokens sits where ours does. Inside an `equal` block
    # that is every token; across a `replace` it is the two ends, which is
    # what carries the separator beside a word that *did* change -- ONS_171's
    # `pieces cut \\ as the same` agrees on `cut`, disagrees on `as`/`was`,
    # and the `w` is standing in the gap between them.
    mates = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                mates[i1 + k] = j1 + k
        elif tag == "replace":
            mates[i1], mates[i2 - 1] = j1, j2 - 1

    out = []
    for p in sorted(mates):
        q, nq = mates[p], mates.get(p + 1)
        if nq != q + 1 or p + 1 >= len(ta) or q + 1 >= len(tb):
            continue
        mine = ours[ta[p][2]:ta[p + 1][1]]
        yours = theirs[tb[q][2]:tb[q + 1][1]]
        if "\n" in mine or "\n" in yours or mine == yours:
            continue
        # `\[`, `\]`, `\_`, `\*`, `\(`: a Markdown escape of ours, not a
        # mark on the page. `\\` is deliberately not in that list -- it is a
        # valid escape and still never printed between two words, and it is
        # what `pieces cut \\ as the same` has where the page has a `w`.
        # SKILL.md's rule is the other half of this: a backslash before a
        # *letter* is never a valid escape and always garble.
        bare = re.sub(r"\\[\[\]_*|{}()#]", "", mine)
        if GLUE_ODD.search(bare) and not GLUE_ODD.search(yours):
            if PRINTED.search(ours[ta[p][1]:ta[p + 1][2]]):
                continue
            out.append((p, p + 2, q, q + 2, "GLUE"))
    return out


def disagreements(ours, theirs):
    """`(rows, Coverage)`: a row per opcode, and what was never looked at.

    A row is `(line, our span, their span, our words, their words, kind)`.

    `Coverage` is the screen's own blind spot, and it exists because nothing
    else in the repo could tell it from a clean file. Where their encoding has
    no counterpart for a region of ours, every tier below reports nothing --
    and nothing is also what they report for a region both encodings agree on.
    The two were indistinguishable in the footer, in `docs/screens.tsv` and to
    `triage-corpus`, so a `words` count read as "this many findings, and the
    rest of the file is screened". #362.

    Two structural reasons our tokens leave here without a tier having been
    offered them, and both are counted:

    * `gone` -- their side of the region is too small to supply a counterpart
      for each of ours. `refine()` pairs greedily and never reuses a token on
      either side, and its widest shape is two of ours to one of theirs, so
      `m` of their tokens can account for at most `2 * m` of ours; every one
      beyond that provably had nothing to be compared against. Their encoding
      dropped the passage: ONS_202 lines 295-302 are 317 of our tokens
      against one of theirs, which is its page 7 footnote apparatus present
      in ours and absent from theirs.
    * `wide` -- the region is wider than `refine()` will consider at all
      (`n * m > MAX_PAIRS`), so it declines the whole of it and every one of
      our tokens in it is unexamined. That restraint is right -- "a reading
      taken off one of those is a guess about a region, not a word" -- and it
      is still a region nobody looked at.

    `gone` is therefore a **lower bound** and is meant to be: it counts only
    the tokens whose want of a counterpart follows from the pairing
    arithmetic. Our token that was compared against their one surviving
    `year` and rejected is not counted, though it was no better served.

    What is deliberately not counted as blind: a token in an `equal` run, and
    a token `refine()` had a counterpart for and the shape test rejected.
    Those are verdicts, and a verdict is what this screen is for.
    """
    ta, tb = tokenise(ours), tokenise(theirs)
    ka = [fold(w) for w, _, _ in ta]
    kb = [fold(w) for w, _, _ in tb]
    # autojunk would drop every token appearing in more than 1% of the file --
    # `the`, `of`, the commonest anchors there are. Same reason as the
    # boundaries screen.
    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    starts = line_index(ours)
    runs, region = [], None
    blind = collections.Counter()

    def close(bounds):
        """Refine a region, and record the tokens refinement cannot reach."""
        i1, i2, j1, j2 = bounds
        n, m = i2 - i1, j2 - j1
        if n * m > MAX_PAIRS:
            blind["wide"] += n
        else:
            blind["gone"] += max(0, n - 2 * m)
        runs.extend(r + (None,) for r in refine(ta, tb, ka, kb, i1, i2, j1, j2))

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            # A short agreement does not end a divergent region. Two
            # encodings that ordered a book list differently agree on the
            # `pp.` in the middle of it and on nothing either side.
            if region is not None and i2 - i1 <= EQ_BRIDGE:
                continue
            if region is not None:
                close(region)
            region = None
            continue
        # A `replace` narrow enough to use whole is the case every tier was
        # written for, and it is used whole whether or not a region is open --
        # the region is refined around it.
        usable = (tag == "replace" and i2 - i1 <= MAX_RUN and j2 - j1 <= MAX_RUN
                  and "\n" not in span_of(ours, ta, i1, i2)[0])
        if usable:
            runs.append((i1, i2, j1, j2, None))
        if region is None:
            region = [i1, i2, j1, j2]
        else:
            # Extending to this opcode's end swallows the bridged agreement
            # between the two along with it.
            region[1], region[3] = max(region[1], i2), max(region[3], j2)
    if region is not None:
        close(region)

    runs.extend(glue_pairs(ours, theirs, ta, tb, sm))

    out = []
    for i1, i2, j1, j2, kind in sorted(set(runs), key=lambda r: r[:4]):
        mine, pos = span_of(ours, ta, i1, i2)
        yours = span_of(theirs, tb, j1, j2)[0]
        if (not mine or "\n" in mine
                or fold(mine) == fold(yours)
                or unquoted(fold(mine)) == unquoted(fold(yours))):
            continue
        # Their span may run over a block boundary -- that is the finding
        # `detect_lost_boundaries.py` owns, not this one, so it is only
        # flattened for the report rather than acted on.
        yours = re.sub(r"\s+", " ", yours)
        out.append((bisect.bisect_right(starts, pos), mine, yours,
                    [w for w, _, _ in ta[i1:i2]], [w for w, _, _ in tb[j1:j2]],
                    kind))
    return out, Coverage(len(ta), blind["gone"] + blind["wide"],
                         blind["gone"], blind["wide"])


def classify(mine, yours, their_words, unknown, our_words):
    # The gate is on *their* side, and it is a veto rather than a whitelist:
    # their span is useless when it is garble too, and trustworthy otherwise.
    # Demanding letters alone there was tried first and silently threw away the
    # best findings in the file -- their reading of our `l969Chnstiesale^` is
    # `1969 Christie sale`, which has digits and spaces, and of `albumf§sonic`
    # is `album@sonic.net`, which has an `@`.
    if not yours:
        return None
    if any(c in ODD for c in yours) and not PRINTED.search(yours):
        return None
    if any(c in ODD for c in mine) and not PRINTED.search(mine):
        return "ODD"
    # A digit on our side and none on theirs. `detect_confused_glyphs.py`'s
    # DIGIT label will not touch a *leading* digit, because `6DD` and `0X14`
    # in a postcode and `B578` in a catalogue swamp `4ydin` for `Aydın`. With
    # a second encoding saying `Ahom` where we say `4hom`, the slot is settled
    # and the measurement that forbade it no longer applies.
    if (any(c.isdigit() for c in mine) and not any(c.isdigit() for c in yours)
            and not PRINTED.search(mine)):
        return "ODD"
    # The metal abbreviation. `Æ` is copper throughout this corpus and it has
    # no single letter to land on, so pdfmd shatters it: ONS_171's coin
    # catalogue has `35. *IE*`, `36. /E`, `37. *K.*`, `38..E`, `39..-t` and
    # `*JE*` for six consecutive entries of the same word. Our side is letters
    # and punctuation either way, so no tier above can see it; what identifies
    # it is that theirs is the ligature and ours is not.
    if re.search(r"[ÆŒæœ]", yours) and not re.search(r"[ÆŒæœ]", mine):
        return "ODD"
    # Lowercased, not folded: cspell was asked about the word as written, so
    # `fold` here asked about a different word. It left `Gházr`, `Samā` and
    # `Srr` -- their encoding's own garble -- looking like words cspell knew,
    # and the tier blind to an accented word of ours that cspell did flag.
    if (any(w.lower() in unknown for w in our_words)
            and not any(w.lower() in unknown for w in their_words)):
        return "SPELL"
    # Neither of those asked what the two spans *are*; they asked whether ours
    # holds a character or a word some list knows about. A disagreement can be
    # informative with no odd character and no unknown word in it, and in this
    # corpus it usually is: ours differs from theirs by one substitution out of
    # `CONFUSIONS`, the shapes OCR actually confuses. `m`/`in`, `I he`/`The`,
    # `onh`/`only`, `Tl Ih`/`THE` -- every one of them spellchecks clean on
    # both sides, which is why they outlived every other screen in the repo.
    # Shape similarity is symmetric and the tier has to supply the direction
    # itself, or it reports every word *their* encoding damaged: ONS_171's
    # `al-Din` -> `al-Dim`, `nisbah` -> `nishah`, `Spalahores` ->
    # `Spalabores`, each the same confusion read the other way round. Ours
    # being a word cspell knows and theirs not is the direction, and it is the
    # mirror of the SPELL tier above.
    if (any(w.lower() in unknown for w in their_words)
            and not any(w.lower() in unknown for w in our_words)):
        return None
    if shape_match(our_words, their_words):
        return "SHAPE"
    # A word printed in capitals, and ours is not in capitals. Nothing about
    # the letters has to be wrong for this to be damage: `Tl Ih` for `THE`,
    # `BiLudd.` for `BILLARD.`, `OlAEAHNH` for a Greek legend's `ΦIAEΛHNH`.
    # Case is the one thing both encodings read off the same ink and neither
    # normalises, and the tier is tiny -- five findings in ONS_171, every one
    # of them a defect.
    if (all(CAPS.fullmatch(w) for w in their_words)
            and not all(w.isupper() for w in our_words)):
        return "CAPS"
    return None


def scan(stem, second, show_all=False):
    """`(findings, Coverage, stale)` -- the findings, how much was screenable,
    and the markers naming no token of their line (#446)."""
    ours_raw = (MD_DIR / f"{stem}.md").read_text(encoding="utf-8").split("\n")
    ours = load(MD_DIR / f"{stem}.md")
    rows, coverage = disagreements(ours, load(second))
    marker_stale = stale_markers(ours_raw, ours.split("\n"))

    # One cspell call for the file's whole vocabulary of disagreement.
    vocab = {w for _, _, _, ow, tw, _ in rows for w in ow + tw}
    unknown = cspell_unknown(vocab)

    found = []
    for lineno, mine, yours, our_words, their_words, kind in rows:
        tier = kind or classify(mine, yours, their_words, unknown, our_words)
        if tier is None:
            if not show_all:
                continue
            tier = "OTHER"
        raw = ours_raw[lineno - 1] if lineno <= len(ours_raw) else ""
        # **A line verdict retires a `GLUE` finding and a word marker does
        # not**, which #447 asked to have said out loud rather than left to
        # fall out of the implementation. The reason the word marker does not
        # is directly below: it names a word, and `GLUE` is about the
        # separator beside it. A line verdict is not about a word. The reader
        # had the line in front of them, separators and all, and that is the
        # whole of what distinguishes this scope from the token one -- if it
        # did not reach `GLUE` it would be a `glyph-ok` with extra fields.
        if LV.settles(raw, "words") is not None:
            continue
        settled = glyph_ok(raw)
        # A `GLUE` finding is about the separator between two words both
        # encodings agree on, so a marker naming one of those words says
        # nothing about it. ONS_171's line 656 carries `glyph-ok 'Bull`
        # from a different finding on the line, and it must not retire
        # `Elephant/ Bull` -> `Elephant Bull`, which is about the slash.
        keys = {mine} if tier == "GLUE" else {mine} | set(our_words)
        keys |= {edgeless(k) for k in keys}
        if keys & (settled | {edgeless(s) for s in settled}) or tier in settled:
            continue
        found.append((tier, lineno, mine, yours))

    # A separator beside a word another tier already reported is that finding
    # twice -- ONS_171's `onl\\ resumes` arrives as ODD `onl\\` -> `only` as
    # well. The word tiers name the word, so they win; a separator nothing
    # else spoke for stays, which is the whole point of the tier.
    spoken = {}
    for tier, lineno, mine, _ in found:
        if tier != "GLUE" and len(mine) >= 3:
            spoken.setdefault(lineno, []).append(mine)
    found = [f for f in found if f[0] != "GLUE"
             or not any(m in f[2] for m in spoken.get(f[1], ()))]

    # A token their encoding reads two different ways across the file is a
    # token their encoding is guessing at. ONS_171's `AH` -- the Hijri era,
    # correct every time in ours -- comes back as `Ali`, `An` and `Alī`, and
    # one shape pair away from each; nothing about our side is wrong. One
    # reading throughout is the opposite signal, so only the tier that lives
    # on shape alone is held to it.
    readings = {}
    for tier, _, mine, yours in found:
        if tier == "SHAPE":
            readings.setdefault(wordkey(mine), set()).add(wordkey(yours))
    return ([f for f in found
             if f[0] != "SHAPE" or len(readings[wordkey(f[2])]) == 1],
            coverage, marker_stale)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["scan", "rows"])
    ap.add_argument("stem")
    ap.add_argument("--second", help="path to the second encoding")
    ap.add_argument("--all", action="store_true",
                    help="include the OTHER tier, which is mostly two engines "
                         "disagreeing about a hard name")
    args = ap.parse_args()

    stem = args.stem
    if stem.endswith(".md"):
        stem = pathlib.Path(stem).stem
    if not (MD_DIR / f"{stem}.md").is_file():
        # Exit 2, not `sys.exit(str)`'s 1: "could not reach my inputs" is a
        # third thing beside "clean" (0) and "has findings" (1). #300.
        print(f"no such file: {MD_DIR / (stem + '.md')}", file=sys.stderr)
        return 2

    second = find_second(stem, args.second)
    if second is None:
        # Exit 2, and said in every mode. The second encoding is this
        # screen's only oracle: with none there is nothing to diff, so the run
        # measured nothing. It used to exit 0 printing nothing in `rows` mode,
        # which reads exactly like a file whose words all agree -- `survey.py`
        # recorded `0` for both, which is why a 0 in the `words` row had to be
        # read twice. #300.
        print(f"{stem}: no second encoding "
              f"(looked in {SECOND_DIR / stem})",
              file=sys.stderr if args.cmd == "rows" else sys.stdout)
        return 2

    found, coverage, marker_stale = scan(stem, second, args.all)
    # In both modes, and on stderr: this is the one failure the marker
    # mechanism can have, and stderr keeps it out of the worklist `survey.py`
    # counts, so no `screens.tsv` number moves. The marker is reported and
    # never removed -- a verdict that cost a page read, naming a token that
    # has moved to the next line, is recoverable information (#446).
    for lineno, arg in marker_stale:
        print(f"  STALE   marker  L{lineno:<5} names {arg!r}, which is not a "
              f"token of its line", file=sys.stderr)
    # A class already settled in `docs/exceptions.tsv` is reported, not
    # re-asked: the row's whole purpose is to stop the next pass re-rendering
    # a page to re-reach the same verdict. Nothing is subtracted from the
    # count -- `excepted` is printed beside it, because a number that hid its
    # own exceptions would buy a clean exit with the evidence for it.
    excepted, stale = [], []
    if exceptions_tsv is not None:
        found, excepted, stale = exceptions_tsv.settle(
            found, lambda f: f[2], "words", stem)

    counts = {}
    for tier, lineno, mine, yours in found:
        counts[tier] = counts.get(tier, 0) + 1
        if args.cmd == "rows":
            print(f"{stem}\tline {lineno} {mine}\t-> {yours}")
        else:
            print(f"{stem}:{lineno}  {tier:6s} {mine[:40]:42s} -> {yours[:40]}")
    # Printed in both modes: a row matching nothing is an exception granted to
    # text that is no longer there, and wants re-reading against the page.
    if args.cmd == "rows" and excepted:
        # A `#` line: `crop_sheets.py` and `survey.py` both drop these, so the
        # worklist stays valid and the count still has its exceptions on the
        # record rather than silently missing from it.
        print(f"# excepted {len(excepted)} {stem}")
    if args.cmd == "rows":
        # Unconditional, and on stdout as a `#` line for the same reason: the
        # blind share is what tells a `0` in the `words` row from a file this
        # oracle never saw, so a run that omitted it would be the gap all over
        # again -- a number read as a measurement that nobody made. #362.
        print(f"# blind {coverage.blind} of {coverage.tokens} {stem}")
    if stale and exceptions_tsv is not None:
        exceptions_tsv.report_stale(stale)
    if args.cmd == "scan":
        summary = " ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "clean"
        print(f"\n{stem}: {summary}"
              + (exceptions_tsv.summary(excepted) if exceptions_tsv else "")
              + f"   (second encoding: {second})")
        # Said whichever way the count went, and said in the same breath as
        # the count, because it is the count's own qualification: `clean`
        # above means clean *of the part the oracle could see*.
        share = 100.0 * coverage.blind / coverage.tokens if coverage.tokens else 0.0
        print(f"{stem}: {coverage.blind} of {coverage.tokens} of our tokens "
              f"({share:.1f}%) unscreened -- {coverage.gone} where their "
              f"encoding has no counterpart, {coverage.wide} in a region too "
              f"wide to refine. Unscreened is not clean.")
    return 1 if found or stale else 0


if __name__ == "__main__":
    sys.exit(main())
