#!/usr/bin/env python3
"""Find quotation marks `pdfmd` split into runs of two and three, and the
superscript ordinals and footnote markers it read as quote runs.

A typewritten double quote scans badly. On these pages pdfmd routinely reads
one printed `"` as two or three marks, so a book title comes out

    4.  '""Chopmarks" by F. M. Rose, Dallas 1987
           ^^^ the page prints `"Chopmarks"`

Eleven runs in ONS_111 alone were this, and the corpus holds 3,657 runs of
two or more marks across 127 files. **That census is not one defect**, which
is why a warning on every illogical quote combination is the wrong screen:
about a quarter of the runs are not quotes at all (see *Superscripts* below),
and plenty of the mixed ones are correct text -- in `("'Abd Allah ibn
Ibrahim")` the inner `'` is the ʿayn of the name.

## The pairing rule

Pair each opening mark with its closing mark and report the spans where the
two disagree. That is what makes `'""Chopmarks"` nonsense, and it is
decidable from the text alone -- a render is needed only to settle what the
page actually prints. To keep the output a worklist rather than a census:

  * **Scope is the paragraph.** Pairing across the whole file desynchronises:
    one unclosed ʿayn (`'Abd` occurs 578 times in opener position) throws off
    every pair after it, which turns 726 findings into 7,669. Inside a pipe
    table the scope is the cell, for the same reason.
  * **Apostrophes are not quotes.** An intra-word `'` (`Tabari's`, 22,975 of
    them) and a possessive after an `s` (`Mauryans'`, 3,762) are dropped.
    A trailing `'` after any other letter is kept, because it is usually a
    gloss closing (`'Gokul'`, `'pzwt'`): only 22% of the corpus's 17,418
    trailing apostrophes follow an `s`, and dropping them all left openers
    with no closer to pair against.
  * **A `'` at the inner edge of a run, before a transliterated name, is a
    ʿayn** (`("'Abd`, `"'Ali`) and is dropped from the run. The name list is
    built in below, derived from the corpus.
  * **A run right after a digit is a superscript**, not a quote. It has to
    leave the pairing or `the 13"'` mis-pairs with a real quote two clauses
    later; it is reported under its own verdict instead.
  * **Curly marks are normalised** before comparing, so a correct `“...”`
    pair balances (256 of them do).
  * **A nested quotation's two closers are correct text** (`the Name
    "Safi""`, `*yagbu* 'chief of a clan'"`) and are not reported, where the
    second mark demonstrably belongs to a quotation open at that point.
  * **A span over 300 characters is a desynchronised pairing**, not a
    defect, and is dropped: all 33 of them are an opener whose own closer
    the screen missed, running on to the next quotation.
  * **Single-vs-single disagreements are off by default.** `'A' ... "B"`
    nesting, ʿayn the name list misses and `'quoted phrase'` all live in that
    bucket, and turning it on adds 1,083 spans of much poorer precision.
    `--include-single` does that.

That leaves 664 spans across 99 files, against 24,188 pairs that balance --
a 3% defect rate; it read 726 before ONS_165's worklist was worked off.
A span whose surroundings are shot through with OCR
wreckage (`j ^ ' *\\J^* \\}• • •`) is reported as `WRECK` only under
`--include-wrecks`: the quote marks there are a symptom, and the line belongs
to `transcribe-foreign-script` or `restructure-flattened-md`.

## Two marks after a period are a closer and a footnote marker

One closing mark after a period is ordinary typography, and the corpus has
700 of them. Two or more is the scan folding the marker into the closer:

    Appa Sahib's reigns."'        ->  reigns."<sup>22</sup>
    which may be the royal mint,''  ->  mint,<sup>5</sup>
    begrenzte Auflage hinweist...''  ->  hinweist..."<sup>3</sup>

55 in the scanned files, and 53 of them sit outside every other verdict --
the pairing cannot see them because the closer itself is not in doubt.

Which of the two it is, is not decidable from the text either. ONS_166's
six were all markers; the first five found outside it -- across ONS_110,
ONS_117, ONS_119 and ONS_120 -- were all doubled closers, where the page
prints `reigns."` and the scan added a mark. Both readings come off the
page.

## A `?` can be a closing mark the scan misread

    a unique feature are the "modi"? records which have been
    the so-called "Oriental Cabinet"? of the Smithsonian

A `?` cannot end a sentence that runs on in lower case, so each of these is
a closing mark. Where a capital follows, an authorial question mark is
ordinary English -- `what is the meaning of 'money'? A special building` --
and 20 of the corpus's 23 are exactly that, so only the lower-case case is
reported. The pairing is blind to all of them: the quotation balances, and
the stray mark sits outside it.

## A `''` that closes nothing is often a question mark

Working ONS_165's worklist turned up a defect the pairing itself cannot see.
A printed `?` scans as `''` on these pages, so a rhetorical question ends up
looking like a stray quote run:

    Are we really meant to believe this''      ->  ... believe this?
    read the name ... as "Muhammad''",         ->  "Muhammad?",
    In AH 568 and 56(9 or 7'')                 ->  56(9 or 7?)

ONS_165 carried 15, one of them in a sentence that goes on to say *with
question-mark i.e. he was not sure*. The PDF's own text layer reads `''`
there too -- both OCR passes make the same mistake -- so only the page image
settles it, and `triage_percent.py`'s text-layer shortcut does not help.

The screen reports a `''` that **closes nothing** (the pairing consumed no
opener for it), sits right after a lowercase letter, and is followed by the
next sentence or the end of the line: 231 of them across 38 files. A `''`
that does close a quotation is a `QUOTES` span instead, and the two never
report the same run.

## Superscripts: a quarter of the runs are not quotes

993 runs sit immediately after a digit, and they are OCR'd superscript
ordinals and footnote markers:

    the 14'''  All-Russian Numismatic Conference   ->  14th
    30""  November                                 ->  30th
    the 33'"''  International Archaeometry Conf.   ->  33rd
    7'''  century Byzantine coins                  ->  7th

This is the `®` class of #209 in another costume, and it cuts both ways:

  * **A digit before the run does not prove an ordinal.** ONS_111 p5 prints
    `...perpetuate his sovereignty 828".` -- a plain closing quote after a
    year, verified on the render. `10 3/8" x 7 3/8''` is an inch mark, and
    `AH 40(7'' or 6'')` is a footnote marker on a date.
  * **What the marker stands for depends on where it sits.** `'''` is `th`
    after 14, `rd` after 33, and a footnote digit after a word.

So the script splits the class in two. A run is an **ordinal** when the word
after it says so -- a century word, a month, `c.`/`cent`, `year`, `regnal`,
`anniversary`, `edition`, `standard`, `International`, or a connector with a
century word just beyond it -- and the number is small enough to be one. 533
runs in 28 files qualify, and `ordinals` emits them as an `apply_edits.py`
batch:

    detect_quote_pairs.py ordinals ONS_162 > edits.txt
    python3 apply_edits.py jons/ONS_162.md edits.txt          # dry run
    python3 apply_edits.py jons/ONS_162.md edits.txt --write

The suffix comes from the number (14 -> th, 33 -> rd, 21 -> st, 11-13 -> th)
and the restoration is **plain `14th`**, which is how this corpus writes an
ordinal: 3,599 plain `Nth` forms against not one superscript `ᵗʰ`. Superscript
*digits* stay the convention for footnote markers, so a marker the screen
reports as `check` is restored as `<sup>6</sup>`, read off the render
like any other -- never from a blanket substitution.

The emitted batch is a candidate list, not evidence. Confirm a sample of each
page against the render before `--write`, the same rule `punct_candidates.py`
follows.

Usage:
    detect_quote_pairs.py scan ONS_111
    detect_quote_pairs.py scan jons/*.md
    detect_quote_pairs.py scan --include-single --include-wrecks ONS_165
    detect_quote_pairs.py ordinals ONS_162          # apply_edits.py batch

Exit status is 0 when nothing is found, 1 otherwise (sibling-skill convention).
"""

import difflib
import re
import sys
from pathlib import Path

# `survey.py` runs a screen with `python -I`, which drops the script's own
# directory from `sys.path`, so the import has to name `shared/`.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
try:
    import exceptions as exceptions_tsv    # noqa: E402 -- after the path insert
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None

QUOTE_CHARS = "\"'‘’“”"
QRUN = re.compile(f"[{QUOTE_CHARS}]+")
WORDCH = re.compile(r"[A-Za-z0-9]")
ASCII_QUOTE = {"‘": "'", "’": "'", "“": '"', "”": '"'}

# Transliterated name elements that carry a word-initial ʿayn (or alif) in
# this corpus, so a `'` before one is part of the word and not a quote mark.
# Derived by counting every token that follows a `'` in opener position --
# after whitespace, `(`, or another quote mark -- and keeping the Arabic and
# Persian name elements. The English words in that same list (`'The` 508,
# `'All` 262, `'Coins` 74) are quoted phrases and must NOT be here, or a real
# `'"'The Gondopharid Countermark"'` stops being reported.
AYN_NAMES = (
    "Abbas", "Abbasid", "Abbasids", "Abd", "Abdallah", "Abdullah", "Abu",
    "Adan", "Adil", "Adl", "Adud", "Ain", "AIT", "Al", "Ala", "Alam", "Alamat",
    "abbasidischen", "AIT", "Ain", "Alamgir", "Alf", "Ali", "Alim", "All",
    "AlT", "Alun", "Am",
    "Amr", "Ayn", "Ayyar", "Ayyani", "Aziz", "Id", "Imad",
    "Iraq", "Isa", "Izz", "Ubaid", "Ubayd", "Umar", "Umayyad", "Umayyads",
    "Uthman",
)
AYN_RE = re.compile(r"(?:%s)\b" % "|".join(AYN_NAMES), re.IGNORECASE)

MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)
CENTURY_WORDS = ("century", "centuries", "cent", "cents")
# Nouns that make the number before them an ordinal. `part` is left out on
# purpose: `11/16"' part silver` reads as an ordinal fraction but the page may
# print `11/16 part`, so it stays a `check`.
ORDINAL_NOUNS = (
    "anniversary", "regnal", "year", "day", "edition", "standard",
    "international", "colloquium", "conference", "congress", "session",
    # measured from the runs the rule left as `check`: `3'" ed 1991`,
    # `5"'series vol VI`, `(15'" cycle, 51" year [or 1917 AD])`
    "ed", "series", "cycle",
)
# The scan garbles the proving word itself often enough to matter --
# `11"" cenmry`, `the 18''' centuiy*` -- and a token that close to `century`
# is nothing else.
CENTURY_FUZZ = 0.78
# Words that may stand between the run and its proving noun: `5"' western
# standard`, `4"" Members' Congress`.
ORDINAL_GAP = 2
CONNECTORS = ("and", "or", "to")
# Beyond this, a mismatched pair is a desynchronised pairing rather than a
# defect: the opener's real closer was missed, so the span runs on to the next
# quotation. Measured -- every one of the 33 spans over this length was a term
# gloss or an article title whose closer the screen had not recognised, while
# 88% of all findings are under 120 characters.
MAX_SPAN = 300
# Garble that travels with the marker and must be swallowed by the edit:
# `98''^ year`, `23'''^August`. `*` is excluded -- it closes an italic span
# (`*2"'^*`), and eating it would unbalance the emphasis.
MARKER_TAIL = "^\\"
# The same superscript, set as an escaped asterisk rather than as quote
# marks: `the early 6\\* century`, `around 30\\* November`, `11\\* century
# Syria`. ONS_175 has 68 of them and ONS_178 20, and no quote character is
# involved, so the pairing never sees them. 278 of them read as ordinals
# across 27 scanned files. The ones that do NOT read as an ordinal are left
# alone: a `\\*` after a digit is as often a footnote marker, and that class
# belongs with the `®` markers of #209, which the page settles one at a time.
STAR_SUP = re.compile(r"(?<=\d)\\\*")


def norm(run):
    return "".join(ASCII_QUOTE.get(c, c) for c in run)


def mask(text, pattern, flags=0):
    """Blank every match, keeping the file's offsets (and line numbers)."""
    return re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                  text, flags=flags)


def readable(path):
    """The file with HTML comments and fenced code blanked out.

    The OCR skills quote bad readings inside `<!-- ... -->` on purpose --
    `<!-- script-ok ... (OCR had €°3) -->` -- so a screen that reads them
    reports the evidence as the defect.
    """
    text = path.read_text(encoding="utf-8")
    text = mask(text, r"<!--.*?-->", re.S)
    return mask(text, r"(?ms)^```.*?^```")


def scopes(text):
    """(offset, text) for each pairing scope: a paragraph, or a table cell."""
    out = []
    pos = 0
    # The separator is captured rather than assumed two characters long: a
    # blank line carrying spaces, or a run of three, drifts the offsets
    # otherwise, and every finding after it reports the wrong line.
    for k, part in enumerate(re.split(r"(\n[ \t]*\n)", text)):
        if k % 2 == 0:
            if re.search(r"(?m)^\s*\|", part):
                # a pipe table: pair inside one cell, never across the row
                cell = pos
                for piece in re.split(r"([|\n])", part):
                    if piece not in ("|", "\n"):
                        out.append((cell, piece))
                    cell += len(piece)
            else:
                out.append((pos, part))
        pos += len(part)
    return out


def quote_tokens(text):
    """[(offset, run, kind)] for the quote marks in one scope.

    kind is `O` (opener), `C` (closer), `SUP` (a run after a digit) or `?`.
    """
    toks = []
    for m in QRUN.finditer(text):
        run = norm(m.group(0))
        start, end = m.span()
        before = text[start - 1] if start else " "
        after = text[end] if end < len(text) else " "

        if len(run) == 1 and run == "'":
            if WORDCH.match(before) and WORDCH.match(after):
                continue                      # Tabari's
            if before in "sS" and not WORDCH.match(after):
                continue                      # Mauryans'
            # Any OTHER letter before a trailing `'` is kept, because it is
            # usually the closer of a gloss (`'Gokul'`, `'pzwt'`) and not a
            # possessive: only 22% of the corpus's 17,418 trailing
            # apostrophes follow an `s`. Dropping them all cost the pairing
            # its closers and left 87 spans running on into the next
            # quotation; 33 still do, and MAX_SPAN drops those.
        if len(run) >= 2 and before.isdigit():
            toks.append((start, run, "SUP"))
            continue
        if run[-1] in "'\"" and AYN_RE.match(text[end:]):
            # The scan sets the mark as `"` as readily as `'`: `"Abd Allah`,
            # `(sometimes "Adud) al-Daula`, `the Qarluq warlord, 'Ayyar Bek`.
            # 86 of these in the scanned files, and a sample of 16 was a name
            # in all 16; each one the screen took for an opener cost a false
            # span, as it did in ONS_163, ONS_166 and ONS_168. A quotation
            # that genuinely opens on such a name is the price, and is rarer.
            run = run[:-1]                    # ("'Abd -> opener `("`, then ʿayn
            if not run:
                continue
        opener = not WORDCH.match(before) and (WORDCH.match(after) or after in "([")
        closer = bool(WORDCH.match(before)) or before in ".,;:!?)]"
        toks.append((start, run, "O" if opener else ("C" if closer else "?")))
    return toks


def is_wreck(span):
    """True when the span sits in OCR wreckage rather than prose.

    ONS_161's `j ^ ' *\\J^* \\}• • • *'Q'" '^"*` pairs two marks that
    disagree, but the quotes are a symptom of the wreck, not a defect of
    their own.
    """
    if sum(span.count(c) for c in "^\\•}{~<>") >= 3:
        return True
    solid = [c for c in span if not c.isspace()]
    return bool(solid) and sum(c.isalpha() for c in solid) < 0.5 * len(solid)


def still_open(toks, i, mark):
    """True when `mark` opened a quotation before token i and never closed."""
    for k in range(i - 1, -1, -1):
        if toks[k][1] != mark:
            continue
        if toks[k][2] == "C":
            return False
        if toks[k][2] == "O":
            return True
    return False


def is_nested_close(toks, i, j, inner):
    """True when the closing run is two marks each doing their own job.

    Nesting puts two closers side by side, and the run that results is
    correct text, not a split mark:

        "A Coin Bearing the Name "Safi""          inner opened inside the span
        "the title *yagbu* 'chief of a clan'"     outer still open outside it

    Both need evidence. Without the first test `"...site report''"` would be
    excused too, and that one is a `"` the OCR split; without the second,
    every `"triratna"'` would be read as nesting.
    """
    opener, closer = toks[i][1], toks[j][1]
    if len(opener) != 1 or len(closer) != 2:
        return False
    if closer.endswith(opener):                 # inner opened inside the span
        return bool(re.search(f"{re.escape(closer[0])}(?=[A-Za-z0-9])", inner))
    if closer.startswith(opener):               # outer opened before the span
        return still_open(toks, i, closer[1])
    return False


def pairs_of(toks):
    """[(opener index, closer index)] left to right; unclosed openers pair with
    nothing, which is what keeps one stray mark from shifting everything after
    it."""
    out, i = [], 0
    while i < len(toks):
        if toks[i][2] != "O":
            i += 1
            continue
        j = next((k for k in range(i + 1, len(toks)) if toks[k][2] == "C"), None)
        if j is None:
            break
        out.append((i, j))
        i = j + 1
    return out


def quote_findings(text, include_single=False):
    """[(offset, opener, closer, span, wreck)] for mismatched quote spans."""
    found = []
    for base, scope in scopes(text):
        toks = quote_tokens(scope)
        for pair in pairs_of(toks):
            opener, closer = toks[pair[0]], toks[pair[1]]
            if opener[1] == closer[1] and (len(opener[1]) == 1 or opener[1] == '"'):
                continue                      # balanced
            if len(opener[1]) == 1 and len(closer[1]) == 1 and not include_single:
                continue
            span = scope[opener[0]:closer[0] + len(closer[1])]
            if len(span) > MAX_SPAN:
                continue
            if is_nested_close(toks, *pair,
                               span[len(opener[1]):-len(closer[1])]):
                continue
            found.append((base + opener[0], opener[1], closer[1], span,
                          is_wreck(scope[max(0, opener[0] - 20):
                                         closer[0] + len(closer[1]) + 20])))
    return found


# A `''` that closes nothing, right after a lowercase letter, with the next
# sentence starting after it. On these scans that is a question mark: ONS_165
# alone carried 15, among them `"Muhammad''"` in a sentence that goes on to
# say *with question-mark i.e. he was not sure*.
QUESTION_AT = re.compile(r"''(?=\s+[\"'(*A-Z]|\s*$)")


def question_findings(text):
    """[(offset, word, context)] for a `''` the page may print as `?`."""
    found = []
    for base, scope in scopes(text):
        toks = quote_tokens(scope)
        used = {k for pair in pairs_of(toks) for k in pair}
        for k, (off, run, _kind) in enumerate(toks):
            if k in used or run != "''" or not off or not scope[off - 1].islower():
                continue
            if not QUESTION_AT.match(scope, off):
                continue
            word = re.search(r"[A-Za-z-]+$", scope[:off])
            found.append((base + off, word.group(0) if word else "",
                          scope[max(0, off - 60):off + 16]))
    return found


# One closing mark after a period is ordinary typography (`...Rajputana."`,
# 700 of them in the scans). Two or more is not: the extra marks are the
# footnote marker the OCR folded into the closer -- `reigns."\'`, `royal
# mint,\'\'`, `hinweist...\'\'`. 55 in the scanned files, 53 of which no other
# verdict sees.
MARKER_AT = re.compile(r"[.,!]([\'\"]{2,4})(?=\s|$)")
# `the "modi"? records`: a `?` cannot end a sentence that runs on in lower
# case, so that one is a closing mark the scan read as a question mark.
# Where a capital follows, an authorial question mark is ordinary English --
# 20 of the corpus\'s 23 are exactly that -- so those are left alone.
QMARK_AT = re.compile(r"([\'\"])[^\'\"\n]{2,60}\1\?(?=\s+[a-z])")


def marker_findings(text):
    """[(offset, run, context)] for a closer with its footnote marker in it."""
    found = []
    for base, scope in scopes(text):
        for m in MARKER_AT.finditer(scope):
            found.append((base + m.start(1), m.group(1),
                          scope[max(0, m.start() - 60):m.end() + 16]))
    return found


def qmark_findings(text):
    """[(offset, quoted, context)] for a closing mark the scan read as `?`."""
    found = []
    for base, scope in scopes(text):
        for m in QMARK_AT.finditer(scope):
            found.append((base + m.start(), m.group(0),
                          scope[max(0, m.start() - 40):m.end() + 24]))
    return found


def suffix(n):
    if n % 100 in (11, 12, 13):
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def century_like(tok):
    low = tok.lower()
    if low in CENTURY_WORDS:
        return True
    return len(low) >= 5 and any(
        difflib.SequenceMatcher(None, low, w).ratio() >= CENTURY_FUZZ
        for w in ("century", "centuries"))


def ordinal_reading(text, start, end):
    """(number, suffix, old, new) when the run at [start:end) is an ordinal.

    The decision is the word after the run, never the digit alone -- see the
    module docstring on `828".` and `7 3/8''`.

    `old` and `new` carry that word with them (`16''' century` ->
    `16th century`), because the edit must fire only where the evidence is.
    A bare `16'''` sweeps every other run with the same shape in the file,
    and 30 of those across 13 files are footnote markers, not ordinals.
    """
    digits = re.search(r"(\d+)$", text[:start])
    if not digits:
        return None
    n = int(digits.group(1))
    tail = end
    while tail < len(text) and text[tail] in MARKER_TAIL:
        tail += 1
    rest = text[tail:tail + 80]

    # A month BEFORE the number proves it as surely as a noun after it, and
    # the page sets the day as an ordinal: `May 31" sanctioned 15,000`.
    lead = re.search(r"\b(%s)\s+$" % "|".join(MONTHS), text[:digits.start(1)])
    if lead and n <= 31:
        old = text[lead.start(1):tail]
        if "\n" in old:
            return None
        return n, suffix(n), old, f"{lead.group(1)} {n}{suffix(n)}"

    # The proving noun is not always the next word: `5"' western standard`,
    # `4"" Members' Congress`. Step over at most ORDINAL_GAP plain words.
    ordinal, stop, at = False, None, 0
    for step in range(ORDINAL_GAP + 1):
        word = re.match(r"\s*([A-Za-z]+|[-–])", rest[at:])
        if not word:
            break
        tok = word.group(1)
        low = tok.lower()
        beyond = rest[at + word.end():]
        if century_like(tok) or (low == "c" and not beyond.startswith("/")):
            ordinal = n <= 21                 # no 24th century in this corpus
        elif tok in MONTHS:
            ordinal = n <= 31
        elif low in ORDINAL_NOUNS or tok in ("C", "International", "All-Russian"):
            ordinal = n <= 99
        elif step == 0 and (low in CONNECTORS or tok in ("-", "–")):
            # `6"' and 8"' century`, `8'''-10"' c. AD`: the century word is
            # just beyond the connector. Without it, `AH 1147/1734'' to 1164`
            # is a footnote marker on a date, not an ordinal.
            ordinal = n <= 21 and bool(
                re.search(r"\b(?:%s)\b|\bc[./\s]" % "|".join(CENTURY_WORDS),
                          beyond[:40], re.IGNORECASE))
        if ordinal:
            stop = tail + at + word.end()
            break
        at += word.end()
        if beyond[:1] == "'":                 # `Members' Congress`
            at += 1
    if not ordinal:
        return None
    old, carry = text[digits.start(1):stop], text[tail:stop]
    # `25'''February` has no space in the Markdown; the page prints one.
    new = f"{n}{suffix(n)}" + (" " if carry[:1].isalnum() else "") + carry
    if "\n" in old:
        return None                           # the evidence is on the next line
    return n, suffix(n), old, new


def superscript_findings(text):
    """[(offset, run, reading, context)] for every superscript run after a digit.

    Quote runs whether or not they read as an ordinal, and `\\*` runs only
    when they do -- see STAR_SUP.
    """
    found = []
    for base, scope in scopes(text):
        for off, run, kind in quote_tokens(scope):
            if kind != "SUP":
                continue
            end = off + len(run)
            reading = ordinal_reading(scope, off, end)
            ctx = scope[max(0, off - 28):end + 32]
            found.append((base + off, run, reading, ctx))
        for m in STAR_SUP.finditer(scope):
            reading = ordinal_reading(scope, m.start(), m.end())
            if reading:
                found.append((base + m.start(), m.group(0), reading,
                              scope[max(0, m.start() - 28):m.end() + 32]))
    found.sort(key=lambda row: row[0])
    return found


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def one_line(s):
    return re.sub(r"\s+", " ", s).strip()


def resolve(arg):
    p = Path(arg)
    if not p.exists() and "/" not in arg and not arg.endswith(".md"):
        p = Path("jons") / f"{arg}.md"
    return p


def scan(path, include_single=False, include_wrecks=False, quiet_clean=False):
    text = readable(path)
    quotes = quote_findings(text, include_single)
    sups = superscript_findings(text)
    questions = question_findings(text)
    markers = marker_findings(text)
    qmarks = qmark_findings(text)
    shown = [q for q in quotes if include_wrecks or not q[4]]
    wrecks = len(quotes) - len(shown)
    ordinals = sum(1 for s in sups if s[2])

    if not shown and not sups and not questions and not markers and not qmarks:
        if not quiet_clean:
            print(f"{path}: clean")
        return 0

    rows = [(off, "q", rest) for off, *rest in shown]
    rows += [(off, "s", rest) for off, *rest in sups]
    rows += [(off, "?", rest) for off, *rest in questions]
    rows += [(off, "m", rest) for off, *rest in markers]
    rows += [(off, "!", rest) for off, *rest in qmarks]
    for off, kind, f in sorted(rows, key=lambda r: r[0]):
        n = line_of(text, off)
        if kind == "q":
            opener, closer, span, wreck = f
            tag = "QUOTES-WRECK" if wreck else "QUOTES"
            print(f"{path}:{n}: {tag}  opener `{opener}` vs closer `{closer}`")
            print(f"    {one_line(span)[:150]}")
        elif kind == "m":
            run, ctx = f
            print(f"{path}:{n}: MARKER  `{run}` after a period -- more marks "
                  f"than the page prints: a footnote marker folded into the "
                  f"closer, or a doubled closer; render it")
            print(f"    {one_line(ctx)[:150]}")
        elif kind == "!":
            quoted, ctx = f
            print(f"{path}:{n}: QMARK  `{one_line(quoted)[:60]}` -- a `?` "
                  f"cannot end a sentence that runs on in lower case; the "
                  f"page prints a closing mark")
            print(f"    {one_line(ctx)[:150]}")
        elif kind == "?":
            word, ctx = f
            print(f"{path}:{n}: QUESTION  `''` closing nothing after "
                  f"`{word}` -- the page may print `?`; render it")
            print(f"    {one_line(ctx)[:150]}")
        else:
            run, reading, ctx = f
            if reading:
                _, _, old, new = reading
                print(f"{path}:{n}: SUPERSCRIPT  ordinal  `{old}` -> `{new}`")
            else:
                print(f"{path}:{n}: SUPERSCRIPT  check  `{run}` -- render the page: "
                      f"ordinal, footnote marker or a real quote?")
            print(f"    {one_line(ctx)[:150]}")

    note = (f"-- {len(shown)} mismatched span(s), {len(sups)} superscript "
            f"run(s), {len(questions)} unclosed `''`, {len(markers)} folded "
            f"marker(s), {len(qmarks)} `?` for a closing mark")
    if ordinals:
        note += f" ({ordinals} readable as ordinals: `ordinals` emits the batch)"
    if wrecks:
        note += (f"; {wrecks} span(s) in OCR wreckage suppressed "
                 f"(--include-wrecks) -- those lines belong to "
                 f"transcribe-foreign-script")
    print(note)
    return 1


# How much of an anchor's tail a `docs/exceptions.tsv` pattern is matched
# against. See `settle`: the whole anchor reaches back past a block boundary
# and into another finding's lead-in, so one literal would settle a finding
# nobody read.
SUBJECT_TAIL = 40


def settle(path, include_single=False, include_wrecks=False):
    """Every finding of this screen, settled once. `(rows, ordinals, exc, stale)`.

    **One call for both halves, which is the whole reason this is a function.**
    This screen drives two columns of one `screens.tsv` row: `rows` reports
    the findings a render has to settle, `ordinals` the batch that writes.
    They are disjoint populations under one screen name, so settling each
    where it is printed made every mode report the other mode's rows `STALE`
    -- a row live in one half and orphaned in the other, which is not a thing
    a verdict can be. `settle()` is given the union and splits it afterwards.

    The subject is the **tail of the anchor**: the mark itself and the words
    immediately before it. The anchor the rows mode prints in its third field
    is 160 characters, for `crop_sheets.py` to find the words on the page
    with, and a literal matched against all of it reaches back past a block
    boundary into some *other* finding's lead-in and settles a finding nobody
    read -- on a file where a quote run and an ordinal sit in one paragraph,
    a verdict about the first retires the second. `SUBJECT_TAIL` is how much,
    and 40 characters is the window every report in this toolchain quotes.

    This screen reads the Markdown alone and so has no page to offer, so a row
    scoped `page:N` matches nothing here and says so as STALE rather than
    quietly widening to the file.

    A finding is `(kind, off, length, payload)`: `kind` is `"row"` or
    `"ordinal"`, `off` and `length` locate the anchor, and `payload` is
    whatever the printing half needs.
    """
    text = readable(path)
    raw = path.read_text(encoding="utf-8")
    found = []

    def add(kind, off, length, payload):
        found.append((kind, off, length, payload))

    def row(off, verdict, length):
        add("row", off, length, f"{verdict} line {line_of(text, off)}")

    for off, _opener, _closer, span, wreck in quote_findings(text, include_single):
        if wreck and not include_wrecks:
            continue
        row(off, "QUOTES", min(len(span), 40))
    for off, run, reading, _ctx in superscript_findings(text):
        if reading:
            add("ordinal", off, len(run), reading)
        else:
            row(off, "SUPERSCRIPT", len(run))
    for off, _word, _ctx in question_findings(text):
        row(off, "QUESTION", 2)
    for off, run, _ctx in marker_findings(text):
        row(off, "MARKER", len(run))
    for off, quoted, _ctx in qmark_findings(text):
        row(off, "QMARK", len(quoted))

    def anchor_of(f):
        """The 160-character anchor `rows` prints, for `crop_sheets.py`."""
        _kind, off, length, _payload = f
        return " ".join(raw[max(0, off - 160):off + length].split())

    excepted, stale = [], []
    if exceptions_tsv is not None:
        found, excepted, stale = exceptions_tsv.settle(
            found, lambda f: anchor_of(f)[-SUBJECT_TAIL:], "quotes", path.stem)
    rows = [(f[3], anchor_of(f)) for f in found if f[0] == "row"]
    ordinals = [f for f in found if f[0] == "ordinal"]
    return rows, ordinals, excepted, stale


def emit_rows(path, include_single=False, include_wrecks=False):
    """`file<TAB>label<TAB>anchor` for the findings a render has to settle.

    The same rows `quote_crops.py --stack` builds its own sheets from, in the
    form `shared/crop_sheets.py` takes from any screen -- so a quote run and
    a heading or a figure on the same page can share one band instead of
    costing two. The ordinals are left out: the batch writes those, and a
    sample settles them.

    This screen reads the Markdown alone and so has no page to offer; the
    words before the mark are the anchor, as they are for the sheets.

    A finding read against the page and **rejected** goes in
    `docs/exceptions.tsv` under the `quotes` screen (#521), read by `settle()`
    above for both halves of the screen at once. The shape that reaches that
    verdict is a transliterated legend whose outer marks are a typewriter's
    straight double quote and whose inner mark is its apostrophe key struck
    high on the line -- the page prints exactly what the screen objects to. A
    pass that hit this wall wrote a `quote-ok` on the line, which nothing in
    the repository matches: this screen honours no marker, and a new one was
    declined with #521's option 2.
    """
    rows, _ordinals, excepted, stale = settle(
        path, include_single, include_wrecks)
    excepted = [e for e in excepted if e[0][0] == "row"]
    rows.sort(key=lambda r: int(r[0].split("line ")[1]))
    for label, anchor in rows:                  # not `"\n".join`, which prints
        print(f"{path.stem}\t{label}\t{anchor}")   # a blank line for no rows
    if excepted:
        # A `#` line: `survey.py` reads it into the `excepted` column and
        # `crop_sheets.py` drops it, so the worklist stays a worklist and the
        # count keeps its exceptions on the record.
        print(f"# excepted {len(excepted)} {path.stem}")
    if stale:
        exceptions_tsv.report_stale(stale)
    return 1 if (rows or stale) else 0


def emit_ordinals(path):
    """Print an `apply_edits.py` batch for the runs that read as ordinals.

    `docs/exceptions.tsv` reaches this mode too, through `settle()` above, and
    that is not symmetry for its own sake. This is the screen's *other half*:
    the `batch` column of the same `screens.tsv` row, and the one that writes.
    A verdict honoured in `rows` alone would clear the worklist while this
    went on proposing the very edit the reader rejected -- which is the shape
    of defect #521 is about, one mode further in.
    """
    text = readable(path)
    _rows, found, excepted, stale = settle(path)
    if stale:
        exceptions_tsv.report_stale(stale)
    excepted = [e for e in excepted if e[0][0] == "ordinal"]
    if excepted:
        print(f"# {path}: {len(excepted)} ordinal(s) already settled in "
              f"docs/exceptions.tsv{exceptions_tsv.summary(excepted)}")
    edits = {}
    for _kind, _off, _length, reading in found:
        _, _, old, new = reading
        edits.setdefault(old, new)
    if not edits:
        print(f"# {path}: no ordinal superscripts found")
        return 0
    raw = path.read_text(encoding="utf-8")
    print(f"# {path}: {len(edits)} ordinal superscript(s) read as `N` + suffix")
    print(f"# Confirm a sample against the page render before --write.")
    for old, new in edits.items():
        count = raw.count(old)
        if count != text.count(old):
            # `apply_edits.py` replaces plain text, and the OCR skills quote
            # bad readings inside `<!-- ... -->` on purpose. Hand-edit this
            # one rather than sweeping the file.
            # ` => ` in a comment is read as an edit by `apply_edits.py`,
            # on purpose (a heading fix starts with `#` too), so a skip note
            # must not carry the separator.
            print(f"# SKIPPED `{old}` -> `{new}`: also occurs inside an "
                  f"HTML comment; edit the prose occurrence by hand")
            continue
        # `8"\' century` is a substring of `18"\' century`, and a plain-text
        # replacement inside the longer one writes the shorter number\'s
        # suffix: harmless for 8 in 18, silently wrong for 2 in 12 (`12nd
        # century`). Carry the character before the number so the edit can
        # only fire where the number ends.
        # The edit must fire only where the number and the proving word both
        # end: `8"\' century` sits inside `18"\' century`, and `4\\* c` inside
        # `4\\* century`. Carry the character on whichever side collides.
        for side in ("before", "after"):
            spots = [m for m in re.finditer(re.escape(old), raw)]
            if side == "before":
                seen = {raw[m.start() - 1] for m in spots if m.start()}
            else:
                seen = {raw[m.end()] for m in spots if m.end() < len(raw)}
            if not any(c.isalnum() for c in seen):
                continue
            if len(seen) > 1:
                print(f"# SKIPPED `{old}` -> `{new}`: also occurs inside a "
                      f"longer word or number, and the text {side} it "
                      f"varies; edit this one by hand")
                old = None
                break
            guard = seen.pop()
            old, new = ((guard + old, guard + new) if side == "before"
                        else (old + guard, new + guard))
        if old is None:
            continue
        count = raw.count(old)
        print(f"{old} => {new}" + (f" => {count}" if count != 1 else ""))
    return 1


def main(argv):
    flags = {a for a in argv[1:] if a.startswith("-")}
    args = [a for a in argv[1:] if not a.startswith("-")]
    unknown = flags - {"--include-single", "--include-wrecks"}
    if len(args) < 2 or args[0] not in ("scan", "ordinals", "rows") or unknown:
        print(__doc__)
        return 2

    rc = 0
    for arg in args[1:]:
        path = resolve(arg)
        if not path.exists():
            print(f"no such file: {path}")
            rc = max(rc, 2)
            continue
        if args[0] == "rows":
            rc = max(rc, emit_rows(path, "--include-single" in flags,
                                   "--include-wrecks" in flags))
        elif args[0] == "ordinals":
            rc = max(rc, emit_ordinals(path))
        else:
            rc = max(rc, scan(path,
                              include_single="--include-single" in flags,
                              include_wrecks="--include-wrecks" in flags,
                              quiet_clean=len(args) > 2))
    return rc


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except BrokenPipeError:          # piped into `head`, which is expected
        sys.exit(1)
