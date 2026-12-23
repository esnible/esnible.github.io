#!/usr/bin/env python3
r"""Propose a reading for an OCR-damaged token from the confusion matrix.

The eye read is the budget. On `ONS_176` it spent itself on 374 plain letter
confusions drawn from a handful of families, each recurring dozens of times
(#391). The same families turned up independently on `ONS_175` and `ONS_178`,
read by agents that never saw each other's output. That repetition is what
makes a table rather than a hunch.

This screen turns that table into a worklist with a pre-filled answer. It names
a candidate only where the matrix licence is narrow enough to be checkable
without pixels:

    SPELL population   cspell rejects the whole token. The gates are the ones
                       #391 measured: the edit is a known confusion in the
                       table, exactly one candidate is in the corpus lexicon,
                       and the original is not a cspell word (it is in the
                       unknown list by construction). 355 distinct words /
                       1,370 occurrences / 82 files at the measurement.

    SHAPE population   cspell cannot see the damage because it splits on it
                       before lookup (#397): `kuru5`, `kuru$`, `kuru§`,
                       `c0in`, `m0dern`. (`f1g` is #397's example too, but a
                       two-letter stem is the catalogue-code shape and is
                       left out; see `shape_damaged`.) The gate is the token's shape, the
                       candidate's corpus attestation, and the original not
                       being attested above the lexicon floor. This is the
                       population the first design could not reach, and
                       `kuru5 -> kuruş` is its worked case.

`tifl -> till` and `karn -> kam` are expected to be wrong in the list. That is
not a defect in the screen: it is why the output is a worklist and not a
batch. A finding read and rejected retires through the vocabulary every other
screen uses -- a dictionary addition for a legitimate rare word, `source-typo`
or `glyph-ok` for a word the page really prints, `script-*` for a legend.
Those markers and `docs/exceptions.tsv` are read before a proposal is offered,
so a verdict already reached is not asked for twice.

**A marker naming no token of its line is reported STALE**, on stderr, in
every mode, under this screen's own `TOKEN_RE` rather than a shared notion of
a match -- #446, where the gap is set out, and `stale_markers` here. stderr
keeps it out of the worklist `survey.py` counts; the marker is reported and
never removed.

Nothing here writes a Markdown file. `edits` reads an adjudicated TSV and
emits an `apply_edits.py` batch; the judge still runs it.

    propose_confusions.py scan ONS_202
    propose_confusions.py rows ONS_202
    propose_confusions.py corpus --out proposals.tsv
    propose_confusions.py corpus ONS_202 --out proposals.tsv
    propose_confusions.py edits ONS_202 verdicts.tsv
    propose_confusions.py calibrate

The `rows` command is `survey.py`'s dialect and is also shaped for
`crop_sheets.py` (file, label, anchor). It is not a batch: a one-character
substitution between two dictionary words is not evidence, and a case change
needs a render (`fix-ocr`'s Hard constraints) even where the candidate is
right.
"""
import argparse
import collections
import csv
import os
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "shared"))

import confusions  # noqa: E402 -- after the path insert
import detect_rare_clusters as RC  # noqa: E402
import marker_vocab  # noqa: E402 -- after the path insert
try:
    import exceptions as exceptions_tsv  # noqa: E402
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None

MD_DIR = RC.MD_DIR
REPO = RC.REPO

# Born-digital files (`docs/pdf-sources.md`) were never OCR'd, so the
# publisher's own text layer is what the page prints. #391's pilot read every
# letter proposal on one: 0 right in 17 -- `Karnal` (the battle, 1739),
# `Heidernann` and `unde` as the authors typed them, `XXX1` as the publisher
# set it. A token the text layer prints verbatim is the page's spelling and is
# not offered. The `ii` damage in `ONS_203` and `ONS_210` stays, because the
# layer does not print `Mansiir`: those pages' Markdown did not come from it.
SOURCES = REPO / "docs" / "pdf-sources.tsv"
ARCHIVE = pathlib.Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
LAYER_CACHE = RC.CACHE / "layers"

# The token shape this screen reads. It is RC.WORD_RE plus the three marks
# #397 measured as standing for a letter in this corpus: `$`, `§` and `?`.
# A digit is already in RC.WORD_RE. The marks are what let `kuru5`, `kuru$`,
# `kuru§` and `kuru?` be read as one token at all; every other word screen
# splits them before cspell sees them.
TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ɏĀ-ſ'’$§?]+")

# The marks a SHAPE proposal may repair. `?` is deliberately here and its
# rule is marked weak in `confusions.tsv`: a real sentence-ending question
# mark has the same tail, and #397 measured that signature as mixed.
MARK_CHARS = set("$§?")
FENCE_RE = re.compile(r"```.*?```", re.S)
CODE_RE = re.compile(r"`[^`\n]*`")

# The lexicon floor. #391 measured 20: a token seen 20 times in this corpus is
# vocabulary, below it is a candidate for either damage or an undictionaried
# name. It is a floor on the *candidate*; the original has its own test below.
LEXICON_MIN = 20

# `rule` is the table row; `edit` is the direction that fired, written
# `from->to` as the OCR produced it and the candidate reads. A `letter` row is
# tried both ways, and the two directions are separate claims with separate
# precision: `n -> ri` (`nght` -> `right`) is the #391 family, while `ri -> n`
# on the same row turns `vari` into `van`. `offsets` are the columns of the
# token on its line -- `load_text` blanks without moving a column -- so
# `edits` can write the sites the screen reported and no others.
Finding = collections.namedtuple(
    "Finding", "file line token candidate rule edit tier needs_render "
               "orig_count cand_count context offsets")

# A candidate and the substitution that produced it.
Hit = collections.namedtuple("Hit", "rule edit")


def load_text(stem):
    """The file with markers, images, tags, code and attributes blanked.

    `RC.load` does the first four; code is ours and is never edited, so it is
    blanked here rather than in the shared helper. Blanking preserves newlines,
    so line numbers stay true.
    """
    text = RC.load(MD_DIR / f"{stem}.md")
    return CODE_RE.sub(RC.blank, FENCE_RE.sub(RC.blank, text))


def has_damage_char(token):
    """A token carrying a letter and a digit or one of the three marks."""
    return (any(c.isalpha() for c in token)
            and any(c.isdigit() or c in MARK_CHARS for c in token))


def shape_damaged(token):
    """A letter run where a digit or odd mark stands *inside* the word.

    The difference from `has_damage_char` is position, and it is the whole
    reason the first corpus run was unusable. `kuru5`, `c0in` and `m0dern`
    put the damage between letters, or at the end of a word long enough for
    the mark to be a substitution. `H4`, `4f`, `E5`, `1V`, `5c` and `B1a`
    are catalogue and coin codes: a one- or two-letter stem with a number
    attached. Counting those as damage proposed 154 repairs of `a -> 4` and
    142 of `i -> 1` on `IS_015`'s legends alone. They are not the population
    #391 measured, and a matrix that reads them is a batch, not a worklist.

    `kuruş` is not damaged: `ş` is a letter. A bare number has no letter and
    is not a word.
    """
    if not has_damage_char(token):
        return False
    letters = sum(c.isalpha() for c in token)
    # A two-letter stem with a number attached is the catalogue-code shape
    # (`B1a`, `H4`, `A5a`). The measured damage words are longer: `c0in` is
    # the shortest at three letters.
    if letters < 3:
        return False
    for i, c in enumerate(token):
        if not (c.isdigit() or c in MARK_CHARS):
            continue
        before = token[:i]
        after = token[i + 1:]
        if before and after and any(x.isalpha() for x in before) \
                and any(x.isalpha() for x in after):
            return True
        if not after and sum(x.isalpha() for x in before) >= 3:
            return True
    return False


def token_is_word(token):
    """Whether a token may be trusted as vocabulary in the lexicon.

    Any token carrying a digit or a mark is excluded, whatever its shape. A
    frequent damaged form is how `clean-dictionary`'s defect (#305) would
    arrive here: it would teach the lexicon its own spelling and then defend
    it. `vv` has no damage char, which is exactly why the Russian `вв.`
    survives.
    """
    return any(c.isalpha() for c in token) and not has_damage_char(token)


def latin_token(token):
    """Whether every letter in the token is Latin.

    The matrix is Latin glyphs. A token of Arabic or Greek letters is another
    skill's finding, and is counted blind here rather than guessed at.
    """
    for c in token:
        if c.isalpha() and "LATIN" not in unicodedata.name(c, ""):
            return False
    return True


# A lowercase Roman numeral, with the sub-letter a catalogue or a die study
# gives it: `liii` in "Wroth (1903), liii", `iiib` in "the altered die
# F(iiib)". Both `ii -> n` and `ii -> u` find attested words in them, and all
# eight such proposals at the #391 pilot were wrong. The `iii` is the
# signature -- no word in this corpus's languages has three -- so `liis` (his)
# and `ciip` (cup), which are numeral letters too and are damage, stay in.
# cspell reports a possessive whole -- `Smimova's` is its own unknown, 11 times
# in ONS_175 -- and the lexicon has no `smirnova's`, so the token would find no
# candidate. The stem is proposed for instead and the suffix put back.
POSSESSIVE_RE = re.compile(r"(.+?)(['’]s)")
ROMAN_RE = re.compile(r"[ivxlc]*iii[ivxlc]*[a-z]?")


class Unreachable(Exception):
    """A born-digital file whose PDF cannot be read, so it cannot be judged."""


_SOURCE_CLASS = {}


def source_class(stem):
    """`scan`, `digital` or `plate-only` from `docs/pdf-sources.tsv`, or None."""
    if not _SOURCE_CLASS:
        _SOURCE_CLASS[None] = None
        try:
            with open(SOURCES, encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter="\t"):
                    _SOURCE_CLASS[row["file"]] = row["class"]
        except FileNotFoundError:
            pass
    return _SOURCE_CLASS.get(stem)


def layer_tokens(stem):
    """Every token the PDF's own text layer prints, cached per PDF.

    Raises `Unreachable` when the PDF is not under `ONS_ARCHIVE_DIR` or cannot
    be opened: a born-digital file judged without its layer would report the
    findings this gate exists to remove, and a count from that run is wrong.
    """
    pdf = ARCHIVE / f"{stem}.pdf"
    if not pdf.is_file():
        raise Unreachable(f"{stem} is born-digital and {pdf} is missing; set "
                          f"ONS_ARCHIVE_DIR to read its text layer")
    st = pdf.stat()
    key = f"# pdf {st.st_size} {st.st_mtime_ns}"
    cache = LAYER_CACHE / f"{stem}.txt"
    try:
        lines = cache.read_text(encoding="utf-8").split("\n")
        if lines[0] == key:
            return set(lines[1:])
    except OSError:
        pass
    try:
        import pymupdf
        from mupdf_quiet import quiet   # noqa: PLC0415 -- optional dep
        quiet()
        with pymupdf.open(pdf) as doc:
            words = {m.group(0) for page in doc
                     for m in TOKEN_RE.finditer(
                         unicodedata.normalize("NFC", page.get_text()))}
    except Exception as e:  # ImportError, or a PDF pymupdf cannot open
        raise Unreachable(f"{stem}: cannot read the text layer of {pdf}: {e}")
    LAYER_CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text("\n".join([key] + sorted(words)), encoding="utf-8")
    return words


def population_of(token, unknown):
    """`SPELL`, `SHAPE` or None.

    SHAPE first, because cspell can pass `kuru5` (it sees `kuru`) and a token
    whose damage is a mark is not evidence for the SPELL gates. A Roman
    numeral is in neither: it is not a word and not damage.
    """
    if shape_damaged(token):
        return "SHAPE"
    if token in unknown and not ROMAN_RE.fullmatch(token):
        return "SPELL"
    return None


COUNT_CACHE = RC.CACHE / "proposal-counts.tsv"
# Bumped whenever the rows change shape, so an old cache is rebuilt rather
# than misread. 2: one row per surface spelling, with its known count.
COUNT_FORMAT = "2"


def _read_counts(oracle):
    """The cached `(surfaces, known)`, or None when the oracle or corpus moved."""
    if not COUNT_CACHE.is_file():
        return None
    lines = COUNT_CACHE.read_text(encoding="utf-8").splitlines()
    meta = {}
    for line in lines:
        if not line.startswith("#"):
            break
        parts = line[1:].split()
        if len(parts) == 2:
            meta[parts[0]] = parts[1]
    # The header first: a cache in an older format is rebuilt, not misread.
    if (meta.get("format") != COUNT_FORMAT
            or meta.get("oracle") != oracle
            or meta.get("corpus") != RC.corpus_hash(RC.stems())):
        return None
    surfaces, known = collections.Counter(), collections.Counter()
    try:
        for line in lines:
            if line.startswith("#"):
                continue
            surface, n, k = line.split("\t")
            surfaces[surface] = int(n)
            if int(k):
                known[surface] = int(k)
    except ValueError:
        return None
    return surfaces, known


def _write_counts(oracle, surfaces, known):
    COUNT_CACHE.parent.mkdir(parents=True, exist_ok=True)
    rows = [f"# format {COUNT_FORMAT}", f"# oracle {oracle}",
            f"# corpus {RC.corpus_hash(RC.stems())}"]
    rows += [f"{s}\t{n}\t{known.get(s, 0)}" for s, n in sorted(surfaces.items())]
    COUNT_CACHE.write_text("\n".join(rows) + "\n", encoding="utf-8")


def corpus_counts(oracle, want=None):
    """`(counts, canon, known, cached)` for the corpus.

    `counts` is lowercased and includes damaged forms, because the SHAPE gate
    needs to know that `kuru5` occurs once while `kuruş` occurs 49 times.
    `canon` maps each lowercased word to `{surface: occurrences}`, every
    spelling the corpus prints, so a candidate can be written the way the
    page writes it (`surface_for`). `known` is the lowercased words cspell
    accepted somewhere in the corpus; the rest of the lexicon is words only
    the corpus vouches for, which is where damage can hide (`lexicon_of`).

    The aggregate is cached because `survey.py` invokes the screen once per
    file. Rebuilding it from 267 cache files on every invocation cost ten
    seconds a row; the corpus hash is what makes the one-file cache safe.
    """
    want = RC.stems() if want is None else list(want)
    cached = RC.ensure_cached(want, oracle)
    got = _read_counts(oracle)
    if got is None:
        everything = (cached if want == RC.stems()
                      else RC.ensure_cached(RC.stems(), oracle))
        surfaces, known_surfaces = collections.Counter(), collections.Counter()
        for known_part, unknown_part in everything.values():
            for token, n in known_part.items():
                surfaces[token] += n
                known_surfaces[token] += n
            for token, n in unknown_part.items():
                surfaces[token] += n
        _write_counts(oracle, surfaces, known_surfaces)
    else:
        surfaces, known_surfaces = got
    counts = collections.Counter()
    canon = collections.defaultdict(dict)
    for token, n in surfaces.items():
        counts[token.lower()] += n
        canon[token.lower()][token] = n
    known = {token.lower() for token in known_surfaces}
    return counts, dict(canon), known, cached


def case_shape(word):
    """`upper`, `title`, `lower` or `mixed`, read off the letters alone."""
    letters = [c for c in word if c.isalpha()]
    if not letters:
        return "none"
    if all(c.islower() for c in letters):
        return "lower"
    if len(letters) > 1 and all(c.isupper() for c in letters):
        return "upper"
    if letters[0].isupper() and all(c.islower() for c in letters[1:]):
        return "title"
    return "mixed"


def surface_for(token, mechanical, canon):
    """The spelling to write: the corpus's own, in the token's own case.

    The lexicon is lowercased, so a hit says only that the word exists. Which
    of its spellings to write is a second question, answered in this order:

      1. the mechanical substitution, if the corpus prints exactly that --
         `Earh` under `h -> ly` is `Early`, the title the line is;
      2. the commonest spelling with the token's own case shape -- `XXX1` is
         `XXXI` and `kuru5` is `kuruş`, where the substituted letter came
         from a lowercase table row;
      3. the corpus's commonest spelling, whatever its case -- `luly` under
         `l -> J` is `July`, and `AM1T` is `Amit`, which `changes_case` then
         flags for a render.

    Taking the commonest spelling first, as the first version did, rewrote
    the case the OCR had kept: `westem` came back `Western` in "the western
    Turks", and `Atter` came back `after` at the start of a sentence -- each
    flagged for a render the page did not need, with the wrong candidate on
    it.
    """
    forms = canon.get(mechanical.lower())
    if not forms:
        return mechanical
    if mechanical in forms:
        return mechanical
    shape = case_shape(token)
    same = [s for s in forms if case_shape(s) == shape]
    pool = same or list(forms)
    return max(pool, key=lambda s: (forms[s], s))


def lexicon_of(counts, min_count=LEXICON_MIN, known=None, rules=None,
               canon=None):
    """The words a candidate may be validated against.

    A word occurring `min_count` times is vocabulary, with one exception when
    `known` and `rules` are given: a word cspell rejects in every file, and
    that the matrix would itself repair, is damage that happens to be
    frequent, not a word. `istoni` occurs 32 times and is `istorii` under
    `n -> ri`; left in, it was offered as the reading of `istoiii`, a second
    damaged form for the first. A frequent word that only the corpus vouches
    for and that no rule touches -- `kulah`, `Klady`, `Tiurgesh` -- stays.
    """
    lexicon = {word: n for word, n in counts.items()
               if n >= min_count and token_is_word(word)}
    if known is None or rules is None:
        return lexicon
    damaged = {word for word in lexicon if word not in known
               and candidates_for(word, rules, lexicon, canon or {},
                                  min_count, "SPELL")}
    return {w: n for w, n in lexicon.items() if w not in damaged}


def rule_is_weak(rule):
    """`?` is the one mark whose tail a real sentence also has (#397)."""
    return rule.frm == "?" or "weak" in rule.source.lower()


def rule_allowed(rule, frm, to, population):
    """Whether a rule may fire in this population at this direction.

    The one-character rules the proposer still reads are the specific #391
    families (`v -> y`, `t -> f`, `i -> j`, initial `l -> I/J/j`), not the
    generic legacy swaps (`i -> l`, `n -> r`, `h -> b`), which are `scope`
    `words` in the table. That is why there is no length filter here: the
    table, not a frequency guess, is what keeps the noisy one-character rules
    out. `obiects -> objects` is a one-character repair and is exactly what
    the issue asked for.
    """
    if population == "SPELL":
        return rule.kind != "mark"
    # SHAPE: the substituted characters have to be the damage cspell missed.
    return any(c.isdigit() or c in MARK_CHARS for c in frm)


def candidates_for(token, rules, lexicon, canon, min_count, population):
    """`{candidate: Hit(rule, edit)}` for one token, before the uniqueness test.

    The candidate is written in a spelling the corpus prints, chosen by
    `surface_for`, not the bare mechanical substitution: `luly` under
    `l -> J` is `July`, `lournals` under `l -> j` is `journals`, and `Earh`
    under `h -> ly` is `Early`; the lexicon alone, being lowercased, would
    offer `july`, `journals` and `early`. Two rules reaching one word are one
    candidate. `edit` is the direction of the row that fired, which is what
    precision is measured by.
    """
    out, seen = {}, set()
    for rule in rules:
        if len(token) < int(rule.min_len):
            continue
        for frm, to in confusions.substitutions(rule):
            if not rule_allowed(rule, frm, to, population):
                continue
            start = 0
            while True:
                i = token.find(frm, start)
                if i < 0:
                    break
                if rule.where == "start" and i != 0:
                    start = i + 1
                    continue
                if rule.where == "end" and i + len(frm) != len(token):
                    start = i + 1
                    continue
                mechanical = token[:i] + to + token[i + len(frm):]
                candidate = surface_for(token, mechanical, canon)
                if (candidate != token
                        and candidate.lower() not in seen
                        and not has_damage_char(candidate)
                        and lexicon.get(candidate.lower(), 0) >= min_count):
                    seen.add(candidate.lower())
                    out[candidate] = Hit(rule, f"{frm}->{to}")
                start = i + 1
    return out


def changes_case(token, candidate):
    """Whether the repair changes the case of any letter in the token.

    `fix-ocr`'s Hard constraints make a case change a render question. The
    matrix may *propose* `luly -> July`, but the edit is not appliable without
    the page image, so the finding carries `needs_render`.

    Every letter counts, not just the first. Where the corpus prints no
    spelling in the token's own case, the candidate is its commonest one
    (`surface_for`), and that can move case anywhere in the token: `AM1T`
    under `1 -> i` is `Amit`, and `aLi4` under `4 -> a` is `alia`. Both keep their first letter and both would have lowercased a
    capital the page prints, unflagged. The edit's own span is compared as a
    span (`l -> J` changes case; `1 -> I` does not, because a digit has none),
    and the letters either side of it must match exactly.
    """
    n = min(len(token), len(candidate))
    p = 0
    while p < n and token[p].lower() == candidate[p].lower():
        p += 1
    s = 0
    while (s < n - p and token[-1 - s].lower() == candidate[-1 - s].lower()):
        s += 1
    for a, b in zip(token[:p] + token[len(token) - s:],
                    candidate[:p] + candidate[len(candidate) - s:]):
        if a != b:
            return True
    was = {c.isupper() for c in token[p:len(token) - s] if c.isalpha()}
    now = {c.isupper() for c in candidate[p:len(candidate) - s]
           if c.isalpha()}
    return bool(was and now and was != now)


def stale_markers(raw, text):
    """`[(line, argument)]` for the markers this screen can see no subject for.

    #446, and the same report `RC.stale_markers` makes, under this screen's
    own notion of a match rather than a shared one -- `TOKEN_RE`, which admits
    the three marks #397 measured as standing for a letter here, so `glyph-ok
    kuru5` is a token argument to this screen where it is `detect_confused_
    glyphs.py`'s subject to the cluster screen. Keeping the two separate is
    why the report lives in each screen (and why unifying the vocabulary is
    #445's job, not this one's).

    Same two gates as there, minus the `scorable` one: a digit or a `$`, `§`
    or `?` inside the argument is this screen's own business.
    """
    foreign = marker_vocab.class_names()
    out = []
    for lineno, (rawline, line) in enumerate(zip(raw, text), 1):
        args = [a for a in marker_vocab.arguments(rawline, RC.MARKER_NAMES)
                if a not in foreign]
        if not args:
            continue
        forms = set()
        for m in TOKEN_RE.finditer(line):
            token = m.group(0)
            forms |= {token, token.strip(RC.QUOTES), RC.bare(token)}
        out.extend((lineno, a) for a in args
                   if not ({a, a.strip(RC.QUOTES), RC.bare(a)} & forms))
    return out


def file_findings(stem, cached_entry, lexicon, counts, canon, rules,
                  min_count=LEXICON_MIN, with_weak=False):
    """`(findings, blind, total)` for one file.

    A finding is one `(line, token, candidate)`. `total` is the SPELL+SHAPE
    population; `blind` is the part of it the screen could not judge because
    it sits in an address or carries a non-Latin letter.
    """
    _known, unknown = cached_entry
    raw = RC.md_lines(stem)
    text = load_text(stem).split("\n")

    # The file's own spellings, used to settle an ambiguity the corpus cannot:
    # `kuru5` has two corpus-valid candidates, but ONS_202 spells it `kuruş`
    # 49 times and `kurus` never. That is the check SKILL.md already mandates
    # for a proper noun, applied to a candidate list.
    file_counts = collections.Counter()
    for line in text:
        for m in TOKEN_RE.finditer(line):
            file_counts[m.group(0).lower()] += 1

    # On stderr, and from here, so it fires once per file in every mode this
    # screen has -- `scan`, `rows`, `corpus` and `edits` all come through
    # here. stderr is what keeps it out of the worklist `survey.py` counts.
    for lineno, arg in stale_markers(raw, text):
        print(f"  STALE   marker  {stem}:{lineno} names {arg!r}, which is "
              f"not a token of its line", file=sys.stderr)

    printed = (layer_tokens(stem) if source_class(stem) == "digital"
               else None)
    findings, blind, total = [], 0, 0
    for lineno, (rawline, line) in enumerate(zip(raw, text), 1):
        settled = RC.settled(rawline)
        script_marked = bool(RC.SCRIPT_OK_RE.search(rawline))
        per_line = collections.OrderedDict()
        for m in TOKEN_RE.finditer(line):
            token = m.group(0)
            if not any(c.isalpha() for c in token):
                continue
            population = population_of(token, unknown)
            if population is None:
                continue
            total += 1
            if RC.in_address(line, m.start()) or not latin_token(token):
                blind += 1
                continue
            # A marker is a verdict already reached. `source-typo` is the one
            # that matters most here: it says the page prints the typo and the
            # matrix's plausible repair is wrong.
            if (token in settled or token.strip(RC.QUOTES) in settled
                    or RC.bare(token) in settled):
                continue
            # The publisher's text layer is a verdict too, on a born-digital
            # file: what it prints, the page prints.
            if printed is not None and (token in printed
                                        or token.strip(RC.QUOTES) in printed):
                continue
            if script_marked and (token.isupper() or not token.isascii()):
                continue
            # A SHAPE original attested above the floor is vocabulary, not a
            # damaged form (`vv` is the measured case). It is skipped here,
            # not proposed and then rejected.
            if population == "SHAPE" and counts.get(token.lower(), 0) >= min_count:
                continue
            candidates = candidates_for(
                token, rules, lexicon, canon, min_count, population)
            possessive = POSSESSIVE_RE.fullmatch(token)
            if (not candidates and possessive
                    and lexicon.get(possessive.group(1).lower(), 0)
                    < min_count):
                stem_word, tail = possessive.groups()
                candidates = {
                    c + tail: h for c, h in candidates_for(
                        stem_word, rules, lexicon, canon, min_count,
                        population).items()}
            if len(candidates) > 1:
                # A mark repair is more specific than a letter repair: `kuru5`
                # is `kuruş`, not `kurus`, and the file's own `kuruş` count
                # says so. If several letter repairs remain, the file's own
                # spelling is the next tiebreak.
                marked = {c: h for c, h in candidates.items()
                          if h.rule.kind == "mark"}
                if len(marked) == 1:
                    candidates = marked
            # Candidates that differ only by a diacritic -- `Munzen` /
            # `Münzen`, `Abu` / `Abū` -- are a question about the page, and the
            # file's own spelling is no tiebreak: the OCR that read `ü` as `ii`
            # also drops the dots outright, so ONS_183 prints `Munzen` where
            # the page has `Münzen`. They stay AMBIGUOUS and need a render.
            diacritic = (len(candidates) > 1
                         and len({RC.fold(c).lower() for c in candidates}) == 1)
            if len(candidates) > 1 and not diacritic:
                in_file = [c for c in candidates
                           if file_counts.get(c.lower(), 0)]
                if len(in_file) == 1:
                    candidates = {in_file[0]: candidates[in_file[0]]}
            for candidate, hit in candidates.items():
                key = (token, candidate)
                if key not in per_line:
                    per_line[key] = [hit, len(candidates), [], diacritic]
                per_line[key][2].append(m.start())

        for (token, candidate), (hit, n_candidates, offsets,
                                 diacritic) in per_line.items():
            if n_candidates > 1:
                tier = "AMBIGUOUS"
            elif rule_is_weak(hit.rule):
                tier = "WEAK"
            else:
                tier = "PROPOSED"
            if tier == "WEAK" and not with_weak:
                continue
            # A letter row that writes a diacritic (`ii -> ü`) is a reading of
            # a mark, and `ii` was a plain `u` at 5 of the pilot's 13 sites: it
            # needs the page even where it is the only candidate. A `mark` row
            # is different -- the `5` in `kuru5` is itself the damaged `ş`, and
            # the page confirmed all ten at the pilot.
            writes_mark = (hit.rule.kind == "letter"
                           and not hit.edit.split("->", 1)[1].isascii())
            findings.append(Finding(
                stem, lineno, token, candidate, hit.rule, hit.edit, tier,
                changes_case(token, candidate) or diacritic or writes_mark,
                counts.get(token.lower(), 0),
                lexicon.get(candidate.lower(), 0),
                context_around(rawline, token), tuple(offsets)))
    return lone_u_gate(findings), blind, total


# The lone `ii -> u` (#391, after the pilot). Read to the end at 73 sites, it
# was right 55 times. Fifteen of the 18 wrong were a mark the page prints and
# the corpus spells plain -- `Türk`, `Nümismatik`, `Kül`, `yüan`,
# `Münstersche`, `daūla`, seven `mānūs` -- and it was the one weak case that
# asked for no render. cspell cannot say which spelling a typist used: a
# typescript may genuinely lack the umlaut (docs/ocr-conventions.md,
# "Diacritics cut both ways"), so "only one spelling is a word" decides
# nothing about the page. It can say whether there is a choice to make. The
# finding keeps its no-render line read only where cspell, matching case and
# accents, knows the plain candidate and knows no `ü` or `ū` at the same
# position. Measured on the same 73: 45 right and 3 wrong stay line reads
# (`yuan`, a Wade-Giles `yüan` no dictionary holds; `Chu` for the page's
# `Chji`; `cup` inside Arabic-script noise), and 15 of the 18 go to the page.
STRICT_OVERLAY = "caseSensitive: true\nminWordLength: 2\n"
_STRICT = {}


def strict_known(words):
    """The subset of `words` cspell knows when it matches case and accents.

    The repo's config folds both, as cspell does by default, so `Abü` and
    `Harün` pass it for `Abū` and `Hārūn`. It also skips words under four
    letters, so `für` is never looked up. One call per batch of new words,
    with an overlay config that imports the repo's, so the dictionaries are
    the same ones every other screen uses. Tests replace this function.
    """
    import subprocess
    import tempfile
    ask = sorted(w for w in words if w not in _STRICT)
    if ask:
        with tempfile.NamedTemporaryFile(
                "w", suffix=".yaml", delete=False, encoding="utf-8") as cfg:
            cfg.write(f'version: "0.2"\nimport:\n  - {RC.CONFIG}\n'
                      + STRICT_OVERLAY)
        try:
            out = subprocess.run(
                ["cspell", "--config", cfg.name, "--no-progress",
                 "--no-summary", "--words-only", "--unique", "stdin"],
                input="\n".join(ask), capture_output=True, text=True,
                cwd=REPO).stdout
        except FileNotFoundError:
            print("cspell is not on PATH", file=sys.stderr)
            raise SystemExit(2)
        finally:
            os.unlink(cfg.name)
        unknown = set(out.split())
        for w in ask:
            _STRICT[w] = w not in unknown
    return {w for w in words if _STRICT.get(w)}


def marked_twins(token, candidate):
    """`ü` and `ū` at the position where `ii -> u` wrote the candidate's `u`."""
    p = 0
    while p < min(len(token), len(candidate)) and (
            token[p].lower() == candidate[p].lower()):
        p += 1
    if p >= len(candidate) or candidate[p] not in "uU":
        return []
    marks = "üū" if candidate[p] == "u" else "ÜŪ"
    return [candidate[:p] + m + candidate[p + 1:] for m in marks]


def lone_u_gate(findings):
    """Send a lone `ii -> u` to the page unless its plain reading is the only
    word cspell knows at that position (see the comment above)."""
    lone = [i for i, f in enumerate(findings)
            if f.edit == "ii->u" and f.tier == "PROPOSED"
            and not f.needs_render]
    if not lone:
        return findings
    twins = {i: marked_twins(findings[i].token, findings[i].candidate)
             for i in lone}
    known = strict_known({findings[i].candidate for i in lone}
                         | {t for ts in twins.values() for t in ts})
    out = list(findings)
    for i in lone:
        f = out[i]
        if f.candidate not in known or any(t in known for t in twins[i]):
            out[i] = f._replace(needs_render=True)
    return out


def all_findings(oracle, min_count=LEXICON_MIN, with_weak=False, stems=None):
    """`(findings, lexicon, counts, blind, total)` over the corpus, or over
    `stems` judged against the whole corpus's lexicon."""
    counts, canon, known, cached = corpus_counts(oracle)
    rules = confusions.proposal_rules()
    lexicon = lexicon_of(counts, min_count, known, rules, canon)
    findings, blind, total, unreachable = [], 0, 0, []
    for stem in (RC.stems() if stems is None else stems):
        try:
            got, b, t = file_findings(stem, cached[stem], lexicon, counts,
                                      canon, rules, min_count, with_weak)
        except Unreachable as e:
            unreachable.append(stem)
            print(f"# not judged: {e}", file=sys.stderr)
            continue
        findings.extend(got)
        blind += b
        total += t
    if unreachable:
        print(f"# {len(unreachable)} born-digital file(s) not judged, so "
              f"every count below leaves them out", file=sys.stderr)
    return findings, lexicon, counts, blind, total


def settle(findings, stem):
    """`(outstanding, excepted, stale)` against `docs/exceptions.tsv`."""
    if exceptions_tsv is None:
        return findings, [], []
    return exceptions_tsv.settle(
        findings, lambda f: f.token, "proposals", stem)


def context_around(line, token, width=60):
    """The line trimmed around `token` for a crop anchor."""
    i = line.find(token)
    if i < 0:
        return line.strip()[:width]
    start = max(0, i - width)
    end = min(len(line), i + len(token) + width)
    return ("..." if start else "") + line[start:end].strip() \
        + ("..." if end < len(line) else "")


def show(finding):
    flag = " NEEDS-RENDER" if finding.needs_render else ""
    return (f"{finding.file}:{finding.line}  {finding.token} => "
            f"{finding.candidate}  [{finding.edit}]  orig {finding.orig_count}, "
            f"cand {finding.cand_count}  {finding.tier}{flag}")


def cmd_scan_or_rows(args, oracle):
    stem = pathlib.Path(args.stem).stem
    if not (MD_DIR / f"{stem}.md").is_file():
        print(f"no such file: {MD_DIR / (stem + '.md')}", file=sys.stderr)
        return 2
    counts, canon, known, cached = corpus_counts(oracle, want=[stem])
    rules = confusions.proposal_rules()
    lexicon = lexicon_of(counts, args.min_count, known, rules, canon)
    try:
        found, blind, total = file_findings(
            stem, cached[stem], lexicon, counts, canon, rules,
            args.min_count, args.weak)
    except Unreachable as e:
        # Exit 2 is "could not reach its inputs": survey.py leaves the row
        # alone rather than stamping a count this run did not measure.
        print(e, file=sys.stderr)
        return 2
    found, excepted, stale = settle(found, stem)

    if args.cmd == "rows":
        for f in found:
            label = f"line {f.line} {f.token} => {f.candidate} [{f.edit}]"
            print(f"{f.file}\t{label}\t{f.context.replace(chr(9), ' ')}")
        if excepted:
            print(f"# excepted {len(excepted)} {stem}")
        print(f"# blind {blind} of {total} {stem}")
    else:
        for f in found:
            print(show(f))
        summary = collections.Counter(f.tier for f in found)
        print(f"\n{stem}: "
              + (" ".join(f"{k} {v}" for k, v in sorted(summary.items()))
                 or "clean")
              + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
        print(f"{stem}: {blind} of {total} population tokens were not judged "
              f"(an address or a non-Latin token). A token with no candidate "
              f"is the `clusters` screen's worklist, not a blind spot.")
    if stale and exceptions_tsv is not None:
        exceptions_tsv.report_stale(stale)
    return 1 if found else 0


def settle_all(findings):
    """`(outstanding, excepted)` over many files, each against its own rows.

    `excepted` is `[(finding, row)]`, as `exceptions.settle` returns it."""
    by_file = collections.defaultdict(list)
    for f in findings:
        by_file[f.file].append(f)
    outstanding, excepted = [], []
    for stem, got in by_file.items():
        kept, gone, _stale = settle(got, stem)
        outstanding.extend(kept)
        excepted.extend(gone)
    return outstanding, excepted


CORPUS_FIELDS = ["file", "line", "token", "candidate", "rule", "edit", "tier",
                 "needs_render", "occurrences", "orig_count", "cand_count",
                 "context"]


def cmd_corpus(args, oracle):
    """The adjudication TSV: what `rows` would report, for every file or one.

    Settled against `docs/exceptions.tsv` exactly as `scan` and `rows` are, so
    a verdict already reached is not handed back for a second read, and the
    row total is the `proposals` total in `screens.tsv`. The lexicon is always
    the whole corpus's; a stem only narrows which files' findings are written.
    """
    stems = None
    if args.stem:
        stem = pathlib.Path(args.stem).stem
        if not (MD_DIR / f"{stem}.md").is_file():
            print(f"no such file: {MD_DIR / (stem + '.md')}", file=sys.stderr)
            return 2
        stems = [stem]
    findings, lexicon, counts, blind, total = all_findings(
        oracle, args.min_count, args.weak, stems)
    findings, excepted = settle_all(findings)
    out = open(args.out, "w", encoding="utf-8", newline="") if args.out else sys.stdout
    try:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(CORPUS_FIELDS)
        for f in findings:
            writer.writerow([f.file, f.line, f.token, f.candidate,
                             f"{f.rule.frm}->{f.rule.to}", f.edit, f.tier,
                             int(f.needs_render), len(f.offsets),
                             f.orig_count, f.cand_count,
                             f.context.replace("\t", " ")])
    finally:
        if args.out:
            out.close()
    print(f"# lexicon {len(lexicon)} words at >={args.min_count}; "
          f"{len(findings)} findings, {len(excepted)} excepted; {blind} of "
          f"{total} population tokens blind", file=sys.stderr)
    return 1 if findings else 0


def cmd_calibrate(args, oracle):
    findings, lexicon, counts, blind, total = all_findings(
        oracle, args.min_count, with_weak=True)
    outstanding, excepted = settle_all(findings)
    by_tier = collections.Counter(f.tier for f in findings)
    by_edit = collections.Counter(
        (f"{f.rule.frm}->{f.rule.to}", f.edit) for f in findings)
    files = len({f.file for f in findings})
    print(f"corpus lexicon   {len(lexicon)} words at >={args.min_count}")
    print(f"population       {total} tokens ({blind} blind)")
    print(f"proposals        {len(findings)} findings in {files} files")
    print("by tier          " + "  ".join(
        f"{k} {v}" for k, v in sorted(by_tier.items())))
    print(f"excepted         {len(excepted)} (docs/exceptions.tsv); "
          f"{len(outstanding)} outstanding, weak included")
    print("by row, and the direction that fired")
    for (rule, edit), n in by_edit.most_common():
        print(f"  {rule:8s} {edit:8s} {n}")
    return 0


def read_verdicts(path):
    """Rows of an adjudication TSV, keyed by (file, token, candidate)."""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        wanted = {"file", "token", "candidate", "verdict"}
        if not wanted <= set(reader.fieldnames or []):
            raise SystemExit(f"{path}: needs columns {sorted(wanted)}")
        for n, row in enumerate(reader, 2):
            verdict = (row.get("verdict") or "").strip().lower()
            if verdict not in ("accept", "reject", "defer", "rendered", ""):
                raise SystemExit(
                    f"{path}:{n}: verdict must be accept, reject, defer or "
                    f"rendered; got {verdict!r}")
            rows.append(row)
    return rows


WRITE = ("accept", "rendered")


def anchor_edit(data, line, offsets_by_token):
    """`(old, new)`: a span of one line, unique in the file, with every
    reported site in it repaired and nothing else touched.

    `offsets_by_token` is `{(token, candidate): [column, ...]}` for this line.
    The span starts as the whitespace-delimited run around the sites and grows
    a word at a time on each side until it occurs exactly once in `data`; None
    if the whole line is not unique (a repeated line has no safe anchor).
    """
    sites = sorted((o, token, candidate)
                   for (token, candidate), offs in offsets_by_token.items()
                   for o in offs)
    lo = sites[0][0]
    hi = max(o + len(token) for o, token, _ in sites)
    while lo > 0 and not line[lo - 1].isspace():
        lo -= 1
    while hi < len(line) and not line[hi].isspace():
        hi += 1
    while True:
        old = line[lo:hi]
        if data.count(old) == 1:
            break
        if lo == 0 and hi == len(line):
            return None
        # One more word each side: skip the gap, then the word.
        while lo > 0 and line[lo - 1].isspace():
            lo -= 1
        while lo > 0 and not line[lo - 1].isspace():
            lo -= 1
        while hi < len(line) and line[hi].isspace():
            hi += 1
        while hi < len(line) and not line[hi].isspace():
            hi += 1
    new = old
    for o, token, candidate in reversed(sites):
        i = o - lo
        new = new[:i] + candidate + new[i + len(token):]
    return old, new


class Refused(Exception):
    """`edits` will not write a batch; the message says why."""


def edits_batch(stem, rows, found, data):
    """`(batch_lines, summary)` for one file's adjudicated rows.

    Pure: `rows` are the verdict rows for `stem`, `found` the screen's
    current, settled findings for it (weak tier included), `data` the raw
    Markdown. Raises `Refused`.

    A verdict holds for the line its row names; a row with no `line` holds for
    every line. So `llisch -> Ilisch` can be `rendered` on the two lines where
    the page shows the capital and `defer` on the one where the italic `I` and
    `l` are the same strokes, and only the first two are written. Two verdicts
    on one site, or two accepted readings of one token on one line, are
    refused.

    The expected count on each batch line is the screen's own occurrence
    count, re-measured now, never a count of the raw file. The two are what
    `apply_edits.py` compares, so taking both from the same file would make
    its check unable to fail: `kuru§` occurs four times in `ONS_202` and the
    screen reports three, because the fourth is `100kuru§`, a token nobody
    adjudicated. Where every reported site is accepted and the raw count and
    the screen agree, the batch line is `token => candidate => n`. Otherwise
    -- the token is also inside a longer word, a marker or a settled line, or
    only some of its lines were accepted -- each accepted line gets its own
    anchored edit, unique in the file, and nothing else is touched.
    """
    current = collections.defaultdict(list)
    for f in found:
        current[(f.token, f.candidate)].append(f)

    def line_of(r):
        value = str(r.get("line") or "").strip()
        return int(value) if value.isdigit() else None

    verdicts = collections.defaultdict(set)
    for r in rows:
        verdict = (r["verdict"] or "").strip().lower()
        if not verdict:
            continue
        key = (r["token"], r["candidate"])
        line = line_of(r)
        verdicts[key + (line,)].add(verdict)
        if verdict not in WRITE:
            continue
        # Conservative default when the column is absent: a hand-made
        # verdicts file that does not say `needs_render=0` is treated as a
        # case proposal, and `accept` is refused. The screen's own answer is
        # asked too, so a TSV written before a gate changed cannot slip a case
        # change through; and a `WEAK` finding is a `?` the page may really
        # print, which the Hard constraints make a render question.
        sites = [f for f in current.get(key, ())
                 if line is None or f.line == line]
        needs_render = (str(r.get("needs_render", "1")).strip() != "0"
                        or any(f.needs_render or f.tier == "WEAK"
                               for f in sites))
        if needs_render and verdict != "rendered":
            raise Refused(f"{r['token']} => {r['candidate']}: needs a render; "
                          f"record `rendered`, not `accept`")
    for (token, candidate, line), vs in verdicts.items():
        clash = set(vs)
        if line is None:
            for (t, c, other), more in verdicts.items():
                if (t, c) == (token, candidate) and other is not None:
                    clash |= more
        if len(clash) > 1:
            where = "" if line is None else f" on line {line}"
            raise Refused(f"{token} => {candidate}{where}: conflicting verdicts "
                          f"{sorted(clash)}; one site takes one verdict")

    accepted = collections.defaultdict(set)
    for (token, candidate, line), vs in verdicts.items():
        if not vs & set(WRITE):
            continue
        reported = {f.line for f in current.get((token, candidate), ())}
        if not reported or (line is not None and line not in reported):
            where = "" if line is None else f" at line {line}"
            raise Refused(f"{token} => {candidate}: not a current finding in "
                          f"{stem}{where} (repaired, settled or excepted "
                          f"since the TSV was written)")
        accepted[(token, candidate)] |= reported if line is None else {line}
    # One accepted and one rejected candidate is how an AMBIGUOUS finding is
    # resolved. Two accepted on one line is two readings of one site.
    readings = collections.defaultdict(set)
    for (token, candidate), lines in accepted.items():
        for line in lines:
            readings[(token, line)].add(candidate)
    clash = sorted(f"{t} (line {n})" for (t, n), cs in readings.items()
                   if len(cs) > 1)
    if clash:
        raise Refused(f"more than one candidate accepted for "
                      f"{', '.join(clash)}; accept one and reject the rest")

    lines = data.split("\n")
    written = collections.Counter(token for token, _ in accepted)
    by_count, by_line = [], collections.defaultdict(dict)
    for token, candidate in sorted(accepted):
        every = current[(token, candidate)]
        sites = [f for f in every if f.line in accepted[(token, candidate)]]
        for f in sites:
            for o in f.offsets:
                if lines[f.line - 1][o:o + len(token)] != token:
                    raise Refused(f"{stem}:{f.line}: {token} is not at column "
                                  f"{o}; the file moved under the screen")
        n = sum(len(f.offsets) for f in sites)
        if (len(sites) == len(every) and written[token] == 1
                and data.count(token) == n):
            by_count.append((token, candidate, n))
        else:
            for f in sites:
                by_line[f.line][(token, candidate)] = list(f.offsets)

    # Anchored edits first: a count edit leaves an anchor's other words alone
    # only if it runs after the anchor has matched.
    out = []
    for lineno in sorted(by_line):
        got = anchor_edit(data, lines[lineno - 1], by_line[lineno])
        if got is None:
            names = ", ".join(t for t, _ in by_line[lineno])
            raise Refused(f"{stem}:{lineno}: no unique anchor for {names}; the "
                          f"line repeats in the file -- write that site by "
                          f"hand")
        out.append(f"{got[0]} => {got[1]} => 1")
    anchored = len(out)
    for token, candidate, n in by_count:
        out.append(f"{token} => {candidate} => {n}")
    if not out:
        return out, f"# no accepted rows for {stem}"
    sites = sum(n for *_, n in by_count) + sum(
        len(o) for d in by_line.values() for o in d.values())
    return out, (f"# {stem}: {len(by_count)} count edit(s), {anchored} "
                 f"anchored; {sites} site(s), the screen's own count")


def cmd_edits(args, oracle):
    """Print `edits_batch` for one file, measured against the corpus now."""
    stem = pathlib.Path(args.stem).stem
    path = MD_DIR / f"{stem}.md"
    if not path.is_file():
        print(f"no such file: {path}", file=sys.stderr)
        return 2
    rows = [r for r in read_verdicts(args.verdicts)
            if pathlib.Path(r.get("file", "")).stem == stem]
    counts, canon, known, cached = corpus_counts(oracle, want=[stem])
    rules = confusions.proposal_rules()
    lexicon = lexicon_of(counts, args.min_count, known, rules, canon)
    try:
        found, _blind, _total = file_findings(
            stem, cached[stem], lexicon, counts, canon, rules,
            args.min_count, with_weak=True)
        found, _excepted, _stale = settle(found, stem)
        out, summary = edits_batch(stem, rows, found,
                                   path.read_text(encoding="utf-8"))
    except (Refused, Unreachable) as e:
        print(e, file=sys.stderr)
        return 2
    for line in out:
        print(line)
    print(summary, file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd",
                    choices=("scan", "rows", "corpus", "edits", "calibrate"))
    ap.add_argument("stem", nargs="?",
                    help="the file; optional for corpus, where it narrows the "
                         "findings written and not the lexicon")
    ap.add_argument("verdicts", nargs="?")
    ap.add_argument("--min-count", type=int, default=LEXICON_MIN,
                    help=f"corpus occurrences a candidate needs (default "
                         f"{LEXICON_MIN})")
    ap.add_argument("--weak", action="store_true",
                    help="include the `?`-mark tier: 5 of 5 right at #391's "
                         "pilot, all one word in one file, and always a "
                         "render")
    ap.add_argument("--out", help="corpus: write the TSV here")
    args = ap.parse_args()

    if args.cmd == "edits":
        if not args.stem or not args.verdicts:
            print("edits needs a stem and a verdicts TSV", file=sys.stderr)
            return 2
        return cmd_edits(args, RC.oracle_hash())
    if args.cmd == "calibrate":
        return cmd_calibrate(args, RC.oracle_hash())
    if args.cmd == "corpus":
        return cmd_corpus(args, RC.oracle_hash())
    if not args.stem:
        print(f"{args.cmd} needs a stem", file=sys.stderr)
        return 2
    return cmd_scan_or_rows(args, RC.oracle_hash())


if __name__ == "__main__":
    sys.exit(main())
