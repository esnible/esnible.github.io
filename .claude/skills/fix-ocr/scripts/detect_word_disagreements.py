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

Both tiers first veto the finding when *their* span is garble too, which is
the only thing the second encoding has to be right about for any of this to
work. Then:

ODD     our span carries something that is never part of an English word --
        `/`, `\`, `^`, `|`, `§`, a bracket, a digit theirs does not have, or
        the `Æ` theirs has and ours does not. The strongest shape there is,
        because no second opinion is really needed about *whether* ours is
        damaged; the second encoding is only supplying the word. 150 findings
        in ONS_171 and over nine in ten of them real.

        It overlaps `detect_confused_glyphs.py`'s PUNCT label by design.
        There the reading is guessed from a dictionary, here it is read off a
        second pass over the same pixels, and the two agreeing is worth a
        lot: both call ONS_171's `Khu/istan` `Khuzistan`.

SPELL   ours holds a word cspell does not know and every word on theirs is
        one it does. This is the ranked version of a scanned file's cspell
        list -- 255 in ONS_171 against the 713 unknowns cspell reports there,
        each with a reading beside it.

Everything else is reported only under `--all`, and most of it is noise: two
engines spelling the same hard name differently, a diacritic one of them saw,
a number one of them misread.

## The honest limits

Two of the defects that prompted this screen it still cannot tier.

- **A damaged word that spellchecks.** `onh` for `only` and `I he` for `The`
  are disagreements the second encoding gets right, but `onh` is a word
  cspell accepts and `I` and `he` are words outright, so neither can reach
  SPELL and neither carries an odd character. They sit in `--all`.
- **A region both encodings gave up on.** `m F-nglish` for `in English` and
  `4hom` for `Ahom` are each inside a bibliography entry where the two
  encodings have drifted apart for more than `MAX_RUN` tokens, so the opcode
  is dropped rather than guessed at. That guard is worth more than the two
  findings: a reading taken from a long divergent run is a guess about a
  region, not a word.

And one it tiers but can mislead about: where our side is a *plausible*
English misspelling -- `beseiged`, `quarelled`, `certainely`, `suceeded`,
`commited` in ONS_171 -- SPELL will offer the corrected form, because the
second engine's language model normalised what the typist actually wrote.
SKILL.md's "a spelling the engine normalised" is about exactly this. The page
is what settles it, and the answer is often `source-typo`.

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

`scan` exits non-zero when there is something to look at, and exits 0 with
`no second encoding` when there is nothing to compare against, so it is safe
in a pass over the whole corpus. Second encodings are looked for at
`$ONS_SECOND_DIR/<stem>/<stem>.ou.md`, with `ONS_SECOND_DIR` defaulting to
`~/personal/ocr-junk`.

A finding the scan shows is really printed is retired inline with the marker
the other fix-ocr screens use -- `<!-- glyph-ok Khwari reason=... -->` -- which
settles every occurrence of the tokens it names on its own line.
"""

import argparse
import bisect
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
SECOND_DIR = pathlib.Path(
    os.environ.get("ONS_SECOND_DIR", "~/personal/ocr-junk")).expanduser()

# The same word shape `detect_lost_boundaries.py` aligns on, so the two screens
# agree about what a token is.
WORD_RE = re.compile(r"[0-9A-Za-zÀ-ɏĀ-ſ'’]+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
TAG_RE = re.compile(r"</?[a-zA-Z][^<>]*>")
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
MAX_RUN = 6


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
    settled = set()
    for m in re.finditer(r"glyph-ok\s+([^\s][^\n]*?)(?=\s+reason=|\s*-->|$)", line):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part:
                settled.add(part.strip())
    return settled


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


def disagreements(ours, theirs):
    """(line, our span, their span, our words, their words) for each opcode."""
    ta, tb = tokenise(ours), tokenise(theirs)
    ka = [fold(w) for w, _, _ in ta]
    kb = [fold(w) for w, _, _ in tb]
    # autojunk would drop every token appearing in more than 1% of the file --
    # `the`, `of`, the commonest anchors there are. Same reason as the
    # boundaries screen.
    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    starts = line_index(ours)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        # Only `replace` carries a reading. `insert` is a word only they have
        # and `delete` a word only we have, and neither proposes anything for
        # the other side -- a word pdfmd invented is a real defect, but it is
        # not one a second encoding's silence can establish.
        if tag != "replace":
            continue
        if i2 - i1 > MAX_RUN or j2 - j1 > MAX_RUN:
            continue
        mine, pos = span_of(ours, ta, i1, i2)
        yours = span_of(theirs, tb, j1, j2)[0]
        if not mine or fold(mine) == fold(yours) or "\n" in mine:
            continue
        # Their span may run over a block boundary -- that is the finding
        # `detect_lost_boundaries.py` owns, not this one, so it is only
        # flattened for the report rather than acted on.
        yours = re.sub(r"\s+", " ", yours)
        out.append((bisect.bisect_right(starts, pos), mine, yours,
                    [w for w, _, _ in ta[i1:i2]], [w for w, _, _ in tb[j1:j2]]))
    return out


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
    if (any(fold(w) in unknown for w in our_words)
            and not any(fold(w) in unknown for w in their_words)):
        return "SPELL"
    return None


def scan(stem, second, show_all=False):
    ours_raw = (MD_DIR / f"{stem}.md").read_text(encoding="utf-8").split("\n")
    rows = disagreements(load(MD_DIR / f"{stem}.md"), load(second))

    # One cspell call for the file's whole vocabulary of disagreement.
    vocab = {w for _, _, _, ow, tw in rows for w in ow + tw}
    unknown = cspell_unknown(vocab)

    found = []
    for lineno, mine, yours, our_words, their_words in rows:
        tier = classify(mine, yours, their_words, unknown, our_words)
        if tier is None:
            if not show_all:
                continue
            tier = "OTHER"
        settled = glyph_ok(ours_raw[lineno - 1]) if lineno <= len(ours_raw) else set()
        if settled & ({mine} | set(our_words)) or tier in settled:
            continue
        found.append((tier, lineno, mine, yours))
    return found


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
        sys.exit(f"no such file: {MD_DIR / (stem + '.md')}")

    second = find_second(stem, args.second)
    if second is None:
        if args.cmd == "scan":
            print(f"{stem}: no second encoding "
                  f"(looked in {SECOND_DIR / stem})")
        return 0

    found = scan(stem, second, args.all)
    counts = {}
    for tier, lineno, mine, yours in found:
        counts[tier] = counts.get(tier, 0) + 1
        if args.cmd == "rows":
            print(f"{stem}\tline {lineno} {mine}\t-> {yours}")
        else:
            print(f"{stem}:{lineno}  {tier:6s} {mine[:40]:42s} -> {yours[:40]}")
    if args.cmd == "scan":
        summary = " ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "clean"
        print(f"\n{stem}: {summary}   (second encoding: {second})")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
