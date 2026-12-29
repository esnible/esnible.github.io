#!/usr/bin/env python3
r"""Rejoin a word the extractor broke around its own diacritic: `B ā k ū ya`.

`clean-ocr-formatting`'s second artifact -- word-internal spaces -- is the one
that never had a detector, and step 5 of its SKILL.md sent the pass to cspell
instead. For this shape of the artifact cspell is structurally blind. A
spellchecker needs a *non-word* fragment to flag, and a break one letter wide
leaves none: `B ā k ū ya` leaves `B`, `ā`, `k`, `ū` -- single characters, which
cspell ignores -- and `ya`, which is a real word. Four of the nine mints in the
sentence that opened #429 got through a clean cspell run. `Lach ī n` was caught
only because `Lach` happens to be two letters and not a word.

So this screen keys on **the shape of the break**, never on a dictionary: a
token that is one diacritic letter, with exactly one space on each side, inside
a word. The diacritic is not the defect -- it is correct, and #392 is right that
diacritics are not worth hunting. The defect is the word boundary, which leaves
`Bākūya` unfindable by search, uncheckable by any spellchecker, and unreadable
as a word.

## The witness

`pdfmd` inserted those spaces; the publisher's text is whole and is still in
the PDF. So each join is checked against the PDF's own text layer before it is
written, and that costs no render:

    CONFIRMED    the join appears as a whole word in this file's own text
                 layer. Preferred at the longest extent that matches, which is
                 what distinguishes `al-N ā sir` -> `al-Nāsir` (one word) from
                 `Al ī ibn` -> `Alī` + `ibn` (two). Both are written.
    LEXICON      not in this file's text layer, but attested more than once
                 in the pooled text layers of every file carrying this defect.
                 The attestation floor is the guard: a word a single issue
                 shows once could be the same extraction bug reproduced.
    UNCONFIRMED  no witness. Reported, never written -- these are the page
                 reads, and they are about 7% of the findings.
    CMAP         the word is broken by a codepoint `pdfmd` could not decode
                 (`Gharn ā \x08 a`), so it stays broken whatever this screen
                 does -- #222 owns the glyph.
    WORD         the publisher set this diacritic as a word of its own, and
                 the text layer says so: a French `à`, a transliteration key.
                 Not a break. Born-digital files only -- see `stands_alone()`.
    ISOLATED     a lone diacritic with no word token on either side, so no
                 join exists: `# ë` alone on a line, or `the retroflex ' Ļ '`
                 where the letter is what the sentence is about. Counted, and
                 deliberately in neither `rows` nor `batch` -- where it is
                 damage at all it is another screen's (`eaten` for a dropped
                 glyph, `glyphs` for a mis-decoded one).
    MARKUP       the run touches emphasis or bracket markup
                 (`*Kit* ā *b*`). A blind join there corrupts the italics, so
                 it is counted and left alone: #429's second class, which is
                 not started in the same pass as the first.
    REFUSED      a join that cannot be written where it stands: inside a
                 fenced block. (Inside an HTML comment there is no finding at
                 all -- see `scan()`.)

**Do not build the witness from the corpus Markdown.** It was the obvious
second witness and it is wrong: the broken *prefix* is itself attested as a
whole token elsewhere in `jons/`, so a lexicon built that way truncates the
word instead of joining it -- `al-Nā sir`, `Mahā sena`, `Musā firids`,
`Atā beg`, 24 bad joins in the four files it was tried on. The pooled text
layers hold what the publisher set, which is the only vocabulary that can
answer this question.

## Verifying a pass

This repair only ever deletes spaces, so the file with all whitespace stripped
must come out byte-identical. That is exact, and it is one command:

    python3 -c "import re,sys;print(re.sub(r'\s+','',open(sys.argv[1]).read())==
                re.sub(r'\s+','',open(sys.argv[2]).read()))" old.md jons/ONS_190.md

`fix` prints the join count and the space count it removed; those must agree
with each other, and `scan` re-run must show the same findings gone and no
others moved. Verify with those counts, not with a diff dump
(`docs/running-a-pass.md`).

## Settling a finding

An UNCONFIRMED run read against the page and rejected -- a standalone sigil, a
word the Markdown has already been edited to carry -- is settled in the file,
inline, on a line that has text on it, keyed on the run's own tokens:

    <!-- split-ok by+ā+and reason=the glyph stands alone in the sentence -->

`scan` then leaves it out and says so, and `rows` counts it into
`# excepted N <stem>` so the verdict reaches `screens.tsv`. A marker whose key
matches no run anywhere in the file is reported `STALE`, in every mode, and
makes the exit status non-zero. The key is the run, not a line number, so it
survives a pass that moves lines; two identical runs in one file share one
verdict, which is the same claim made twice.

Usage:
    detect_split_words.py scan ONS_190          # report, change nothing
    detect_split_words.py scan ONS_190 -v       # list every class, not just the
                                                #   ones needing a page
    detect_split_words.py rows ONS_190          # what needs a page read
    detect_split_words.py batch ONS_190         # what the text layer settles
    detect_split_words.py fix  ONS_190          # write CONFIRMED and LEXICON
    detect_split_words.py scan --all            # every file carrying the defect

Requires PyMuPDF.
"""
import argparse
import collections
import importlib.util
import hashlib
import os
import pathlib
import re
import sys
import unicodedata

try:
    try:
        import pymupdf as fitz  # PyMuPDF >= 1.24.3
    except ImportError:  # older PyMuPDF only exposes the legacy `fitz` name
        import fitz
except ImportError as exc:  # pragma: no cover
    sys.exit(f"missing dependency: {exc}. Needs PyMuPDF.")

# ONS_ARCHIVE_DIR overrides the default checkout-relative path -- set it when
# the ons-website PDFs live somewhere else on this machine. Anchored to the
# script, not to the current directory, for the reason in `shared/mdpath.py`:
# a rehearsal of `fix` on a copy wants the real PDFs read against the copy.
PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
).expanduser()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
from mdpath import md_dir, resolve           # noqa: E402 -- after the path insert
# MuPDF writes its own diagnostics to *stdout*, where `survey.py` counts every
# non-blank line as a finding (#316). ONS_058 is that issue's worked example
# and it was this screen's too: a cold cache opens the PDFs, MuPDF said
# `FT_New_Memory_Face(*Tahoma-Bold-12379): unknown file format`, and the
# corpus run recorded a phantom row for a file that has no splits in it at
# all. `drain()` puts the messages on stderr, where they belong and cannot be
# miscounted.
from mupdf_quiet import drain, quiet         # noqa: E402 -- after the path insert

quiet()

# Markup a join must not cross. `*` and `_` carry emphasis, `[`/`]` a figure or
# footnote marker, a backtick code. #429's second class.
MARKUP = set("*_[]`<>|")
# Punctuation to ignore at either end when matching a candidate against the
# text layer: the PDF prints `Bākūya,` and the Markdown holds `ya,`.
STRIP = '.,;:()[]{}"\'!?*\u2217\u201c\u201d\u2018\u2019<>/\u2013\u2014'
# One diacritic letter is the thing that breaks the word, but the *list* of them
# is a property of the journal, not of the defect. Deriving it from Unicode
# keeps the screen usable on a corpus that romanises some other language:
# anything that decomposes to an ASCII letter plus combining marks counts.
_DIA_CACHE = {}
# How many tokens beyond the diacritic chain a candidate word may reach. 3 is
# what `Kharo ṣṭ h ī` needs; the witness, not this number, is what keeps a wide
# window honest.
WINDOW = 3

# Emphasis is the one markup this screen may rewrite, because the defect and
# the markup are the same accident: `pdfmd` closed the span at the diacritic
# and opened a new one after it. Every other marker belongs to somebody else.
OWNED = set("_[]`<>|")
STARS = re.compile(r"\*+")


def settle(line):
    """`merge_emphasis_runs.settle`, loaded from beside this script.

    The two screens repair one accident between them, so this one is held to
    the other's output rather than to a rule of its own restating it.
    """
    global _SETTLE
    if _SETTLE is None:
        spec = importlib.util.spec_from_file_location(
            "merge_emphasis_runs",
            pathlib.Path(__file__).resolve().parent / "merge_emphasis_runs.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SETTLE = mod.settle
    return _SETTLE(line)


_SETTLE = None


def demark(line):
    """The line with its emphasis delimiters gone, and a map back.

    `*Kit* ā *b Mu'jam al-Buld* ā *n*` reads as a broken word only once the
    asterisks are out of the way; with them in place `find_runs` sees
    `Kit*`, `*b` and no chain at all. `index[i]` is where character `i` of the
    stripped line came from, so an extent found here can be rewritten there.
    """
    out, index, i = [], [], 0
    for m in STARS.finditer(line):
        out.append(line[i:m.start()])
        index.extend(range(i, m.start()))
        i = m.end()
    out.append(line[i:])
    index.extend(range(i, len(line)))
    return "".join(out), index


def is_diacritic(ch):
    """A single letter carrying a combining mark -- `ā`, `ś`, `ṇ`, `é`."""
    hit = _DIA_CACHE.get(ch)
    if hit is None:
        parts = unicodedata.normalize("NFD", ch)
        hit = (len(parts) > 1
               and parts[0].isascii() and parts[0].isalpha()
               and all(unicodedata.combining(c) for c in parts[1:]))
        _DIA_CACHE[ch] = hit
    return hit


def is_lone_diacritic(tok):
    """The token is one diacritic letter and nothing else."""
    composed = unicodedata.normalize("NFC", tok)
    return len(composed) == 1 and is_diacritic(composed)


def norm(text):
    """Fold the differences between the two encodings' punctuation."""
    text = unicodedata.normalize("NFC", text)
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u02bc", "'"),
                 ("\u2010", "-"), ("\u2011", "-")):
        text = text.replace(a, b)
    return text


def key_of(candidate):
    """How a candidate is looked up, and how a `split-ok` key is written."""
    return norm(candidate).strip(STRIP)


# --- the witness ----------------------------------------------------------

# Where a file's own text layer comes from matters for one verdict below. On a
# born-digital issue it is what the publisher typed; on a scan it is ABBYY's
# reading of the same pixels our Markdown was read from, so the two agreeing
# proves nothing (`detect_word_disagreements.py` is the screen built on that
# distinction). `docs/pdf-sources.tsv` is the measured answer, per #429's own
# note that a class must not be guessed from a sample.
SOURCES = pathlib.Path(__file__).resolve().parents[4] / "docs" / "pdf-sources.tsv"


def source_class(stem):
    """`scan`, `digital`, `plate` -- or None where the table has no row."""
    if not SOURCES.is_file():
        return None
    for line in SOURCES.read_text().split("\n"):
        if line.startswith(stem + "\t"):
            return line.split("\t")[1]
    return None


def undecoded(tok):
    """A codepoint `pdfmd` could not decode: a C0 control, or a private-use
    character from a subsetted font's own cmap. #222's defect, and in the
    Markdown rather than only in the PDF: `Gharn ā \x08 a` for `Gharnāta`."""
    return any((not ch.isprintable()) or unicodedata.category(ch) == "Co"
               for ch in tok)


def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or "~/.cache"
    path = pathlib.Path(base).expanduser() / "ons-split-words"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cached(name, key, build):
    """`build()`'s answer, kept on disk under `name` until `key` changes.

    `survey.py run --all` invokes this screen twice a file, in a fresh process
    each time, and the pooled witness costs 25 seconds to build -- which is
    four hours over the corpus, for one number per file. The cache makes it
    one build. The key is a digest of what the answer depends on, so a stale
    cache is not a thing that can happen: a changed PDF or a changed corpus
    listing is a different key and a different file.
    """
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    path = cache_dir() / f"{name}-{digest}.tsv"
    if path.exists():
        out = collections.Counter()
        for row in path.read_text().split("\n"):
            if row:
                word, _, count = row.rpartition("\t")
                out[word] = int(count)
        return out
    out = build()
    # The temporary name carries this process's pid. `survey.py` runs screens
    # in parallel, and a shared temporary meant two processes writing one file
    # while a third read it: ONS_058 was measured at 1 finding during the
    # corpus run and at 0 a few minutes later, because a truncated vocabulary
    # cannot confirm a join. The damage was confined to verdicts -- a short
    # vocabulary confirms less, never more, so no wrong join could come of it
    # -- but a measurement that cannot be reproduced is not a measurement.
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.tmp")
    tmp.write_text("".join(f"{w}\t{n}\n" for w, n in out.items()))
    tmp.replace(path)
    return out


def pdf_words(stem):
    """Every whole word in one PDF's text layer, or None if there is no PDF.

    Two foldings matter. A word the publisher hyphenated across a line is one
    word (`Nakhjaw-\\nān`), so the break is closed before tokenising -- that
    and the apostrophes in `norm()` took ONS_190 from 267 confirmations to
    342. And a text layer with no text at all (a scanned page, where the
    characters live in the image) answers nothing, which is why a file with no
    extractable text reports as having no witness rather than as clean.
    """
    path = PDF_DIR / f"{stem}.pdf"
    if not path.exists():
        return None

    def build():
        words = collections.Counter()
        with fitz.open(path) as doc:
            for page in doc:
                text = re.sub(r"-\n", "", page.get_text())
                for word in text.split():
                    word = key_of(word)
                    if word:
                        words[word] += 1
        return words

    info = path.stat()
    words = _cached(f"pdf-{stem}", f"{path}:{info.st_size}:{info.st_mtime_ns}",
                    build)
    return words or None


def affected_stems(directory):
    """Stems whose Markdown carries at least one lone-diacritic break.

    The pooled witness is built from these and no others: they are the files
    whose publishers set this vocabulary, and reading the whole archive to
    answer a question about 27 issues is cost for nothing.
    """
    paths = sorted(pathlib.Path(directory).glob("*.md"))
    # Keyed on the listing -- names, sizes, modification times -- so the scan
    # happens again when the corpus changes and not once a file. Repairing a
    # file changes its size, which is exactly when the affected set can shrink.
    key = "|".join(f"{p}:{p.stat().st_size}:{p.stat().st_mtime_ns}"
                   for p in paths)

    def build():
        found = collections.Counter()
        for path in paths:
            if any(find_runs(line) for line in path.read_text().split("\n")):
                found[path.stem] = 1
        return found

    return sorted(_cached("affected", key, build))


def corpus_dir():
    """Which `jons/` says *whose* text layers get pooled.

    Not `md_dir()`. The pooled vocabulary is part of the **witness**, like
    `PDF_DIR`, and `shared/mdpath.py` is explicit that only the Markdown side
    moves for a rehearsal: rehearsing `fix` on a one-file copy pooled that one
    file's text layer and turned 14 of ONS_190's LEXICON findings back into
    UNCONFIRMED, so the rehearsal disagreed with the `scan` it was rehearsing.
    The repo's own corpus answers it when there is one, and the working
    directory when this script is used somewhere else entirely.
    """
    anchored = pathlib.Path(__file__).resolve().parents[4] / "jons"
    return anchored if anchored.is_dir() else md_dir()


class Pooled:
    """The pooled text layers, built once and only if something needs them."""

    def __init__(self, directory=None):
        self.directory = directory or corpus_dir()
        self.words = None

    def count(self, candidate):
        return self._vocab()[candidate]

    def __contains__(self, candidate):
        return bool(self.count(candidate))

    def _vocab(self):
        if self.words is None:
            self.words = collections.Counter()
            for stem in affected_stems(self.directory):
                words = pdf_words(stem)
                if words:
                    self.words.update(words)
        return self.words


# --- finding the runs -----------------------------------------------------

TOKEN = re.compile(r"\S+")
FRAGMENT = re.compile(r"[^\W\d_]+[^\s\d]*", re.UNICODE)


def _fragmentish(tok):
    """A token that can be part of a broken word: letters, apostrophe, hyphen."""
    return bool(re.fullmatch(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*['\u2019-]?", tok,
                             re.UNICODE))


def find_runs(line):
    """Every broken-word run in one line.

    A run is an **alternating chain** -- fragment, diacritic, fragment -- with
    at most one further token on each outer end. The first version of this
    extended greedily over any single-space gap and swallowed a whole clause
    (`The decisive battle between the Khazars and Sa' ī d al-Harash ī took
    place...`), because in running prose every gap is a single space. The
    chain is what bounds it: the run stops where the diacritics stop.
    """
    toks = [(m.group(), m.start(), m.end()) for m in TOKEN.finditer(line)]
    runs, n, j = [], len(toks), 0
    gap = lambda i: line[toks[i][2]:toks[i + 1][1]] == " "   # noqa: E731
    while j < n:
        if not is_lone_diacritic(toks[j][0]):
            j += 1
            continue
        core_lo = core_hi = j
        while (core_hi + 2 < n and gap(core_hi) and gap(core_hi + 1)
               and is_lone_diacritic(toks[core_hi + 2][0])
               and _fragmentish(toks[core_hi + 1][0])):
            core_hi += 2
        while (core_lo - 2 >= 0 and gap(core_lo - 1) and gap(core_lo - 2)
               and is_lone_diacritic(toks[core_lo - 2][0])
               and _fragmentish(toks[core_lo - 1][0])):
            core_lo -= 2
        # The window: up to WINDOW further tokens each side, every gap a single
        # space. The chain alone is too narrow -- `Kharo ṣṭ h ī` carries its
        # first two diacritics in one token, so the chain starts at `ī` and the
        # word begins three tokens to its left. Widening is safe *because* the
        # witness arbitrates: a candidate is only ever written when the
        # publisher's own text layer has it as a whole word, so a window that
        # reaches too far proposes a string no PDF contains and is discarded.
        lo, hi = core_lo, core_hi
        # A token that is *only* a word-joining punctuation mark is part of
        # the word, not a boundary: `Tabātabā ' ī`, `al-T ā ' ī ' li-llāh`,
        # `Ism ā ' ī l ī`. Refusing to cross it stopped the window one token
        # short of the name in a third of the residue -- 126 findings that
        # looked like page reads and were not.
        joiner = re.compile(r"^['\u2019\u2018-]+$")
        for _ in range(WINDOW):
            if lo > 0 and gap(lo - 1) and (re.search(
                    r"[^\W\d_]['\u2019-]?$", toks[lo - 1][0], re.UNICODE)
                    or joiner.match(toks[lo - 1][0])):
                lo -= 1
        for _ in range(WINDOW):
            # `'At ā -Malik` is one word: the token after the break opens
            # with the hyphen that joins it. Refusing such a token left
            # `'Atā-Malik` unmatchable, because the text layer holds the whole
            # compound and never the half of it.
            if hi < n - 1 and gap(hi) and (re.match(
                    r"^['\u2019-]?[^\W\d_]", toks[hi + 1][0], re.UNICODE)
                    or joiner.match(toks[hi + 1][0])):
                hi += 1
        runs.append({
            "toks": toks, "lo": lo, "hi": hi,
            "core_lo": core_lo, "core_hi": core_hi,
            "cores": [i for i in range(core_lo, core_hi + 1)
                      if is_lone_diacritic(toks[i][0])],
            "start": toks[core_lo][1], "end": toks[core_hi][2],
            "text": line[toks[lo][1]:toks[hi][2]],
        })
        j = core_hi + 1
    return runs


def touches_markup(run, line):
    """#429's second class: the *break itself* sits in emphasis or brackets.

    Read on the chain and its immediate neighbours, not on the whole window.
    Keyed on the window it deferred nine runs in ONS_190 whose own break is
    plain prose and whose only sin was standing three tokens from an italic
    title -- those are repairable, and `candidates()` is where a join is kept
    from crossing a marker.
    """
    toks = run["toks"]
    lo, hi = run["core_lo"], run["core_hi"]
    chain = "".join(t[0] for t in toks[lo:hi + 1])
    if any(ch in MARKUP for ch in chain):
        return True
    before = toks[lo - 1][0] if lo > 0 and line[toks[lo - 1][2]:toks[lo][1]] == " " else ""
    after = toks[hi + 1][0] if hi < len(toks) - 1 and line[toks[hi][2]:toks[hi + 1][1]] == " " else ""
    return any(ch in MARKUP for ch in before + after)


def candidates(run):
    """Every extent in the window that repairs at least one break, longest first.

    An extent has to contain a *lone diacritic* token, or joining it would not
    be repairing this defect at all -- it would be merging two words the page
    sets apart.
    """
    toks, cores = run["toks"], set(run["cores"])
    out = []
    for l in range(run["lo"], run["hi"] + 1):
        for h in range(l + 1, run["hi"] + 1):
            if not any(l <= c <= h for c in cores):
                continue
            # A join has to bring **two letter-bearing fragments** together.
            # Gluing a letter to its own punctuation is not this defect, and
            # `key_of` strips that punctuation before the lookup, so such a
            # candidate is confirmed by the bare letter standing somewhere in
            # the text layer: `the retroflex ' Ļ ' for normal 'L'` scored
            # CONFIRMED for `'Ļ'` on the strength of a lone `Ļ`. Counting
            # letter tokens rather than guarding the extent's edges is what
            # keeps `al-T ā ' ī '` -> `al-Tā'ī'` whole: the hamza the title
            # ends on is inside the word, and an edge guard would have left it
            # stranded as `al-Tā'ī ' li-llāh`.
            if sum(1 for t in toks[l:h + 1]
                   if re.search(r"[^\W\d_]", t[0], re.UNICODE)) < 2:
                continue
            cand = "".join(t[0] for t in toks[l:h + 1])
            # A join never crosses markup, whatever the text layer says: the
            # emphasis is the page's and the Markdown is the only record of it.
            if any(ch in MARKUP for ch in cand):
                continue
            out.append((l, h, cand))
    out.sort(key=lambda c: (c[1] - c[0], -c[0]), reverse=True)
    return out


# A heading the page sets in capitals is the same word as the text layer's
# `Muḥammadiyya`, so the lookup folds case -- and nothing else. Folding the
# *diacritics* too was tried and measured: it matches short fragments to
# unrelated words (`mī` to `mi`, `Bā` to `ba`) and bought 3 real confirmations
# against 18 wrong ones. See `references/split-words.md`.
CASE_FLOOR = 4


def vocabulary_has(vocabulary, word, floor):
    """Is `word` attested, and often enough? `floor` is 1 for the file's own
    text layer -- one appearance there is the publisher's own word -- and 2 for
    the pooled one, where a single appearance across 27 issues could be the
    same extraction bug reproduced somewhere else."""
    if floor <= 1:
        if word in vocabulary:
            return True
        return (len(word) >= CASE_FLOOR
                and any(word.lower() == w.lower() for w in vocabulary))
    return vocabulary.count(word) >= floor


def stands_alone(run, own, stem):
    """Did the publisher set this diacritic as a word of its own?

    The witness is the same text layer, asked the opposite question: not "is
    the join a word" but "is the fragment one". French and Spanish
    bibliography titles are most of it -- `trouvé à Umm-Hajarah`, `marca de
    sello ó de estampilla` -- along with transliteration keys, where `the long
    a and e vowels are represented by ā and ē` is a sentence about letters.
    101 findings, settled with no page and no marker.

    **Only on a born-digital file.** On a scan the text layer is another OCR
    of the pixels ours was read from, so the two agreeing is not evidence:
    `General M. ü Chemiaev` is `M. G. Cherniaev` and `Constans ö (641-668)` is
    `Constans II`, and both encodings make the same mistake. Those 12 stay
    UNCONFIRMED, where a page settles them.
    """
    if source_class(stem) != "digital":
        return False
    cores = [key_of(run["toks"][i][0]) for i in run["cores"]]
    return all(own.get(c, 0) for c in cores)


def overlaps(run, joins, claimed):
    """Does any of these joins touch characters another join already took?

    `claimed` is every character span written on this line so far, and it is
    appended to here rather than by the caller so that the test and the record
    cannot drift apart.
    """
    toks = run["toks"]
    spans = [(toks[j["lo"]][1], toks[j["hi"]][2]) for j in joins]
    if any(a < b2 and a2 < b for a, b in spans for a2, b2 in claimed):
        return True
    claimed.extend(spans)
    return False


def cover(run, vocabulary, floor=1):
    """The non-overlapping confirmed joins that between them repair the run.

    One run is not always one word. `'Al ā al-d ī n` is two -- `Alā` and
    `al-dīn` -- and no single extent can be both, so the first version of this
    reported the whole chain UNCONFIRMED and left eleven real repairs on the
    floor in `ONS_190` alone. Longest extent first, each accepted only if the
    text layer has it whole and it overlaps nothing already accepted.

    Returns (joins, covered) -- and the caller writes nothing unless `covered`
    accounts for **every** break in the run. A run half-rejoined is worse than
    an untouched one: the survivors stop looking systematic, which is #429's
    own closing rule applied to the word rather than to the file.
    """
    joins, taken = [], set()
    for l, h, cand in candidates(run):
        if taken & set(range(l, h + 1)):
            continue
        if vocabulary_has(vocabulary, key_of(cand), floor):
            joins.append({"lo": l, "hi": h, "word": cand})
            taken |= set(range(l, h + 1))
    covered = all(c in taken for c in run["cores"])
    return sorted(joins, key=lambda j: j["lo"]), covered


# --- markers --------------------------------------------------------------

MARKER = re.compile(r"<!--\s*split-ok\s+(?P<key>\S+)(?P<rest>[^>]*?)-->")
SEP = "+"
SEP_RE = re.compile(r"[+|]")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def run_key(run):
    """The `split-ok` key for a run: its tokens, separated by `+`.

    It was `|` until #503, which is a table delimiter: a marker carrying one
    at the end of a one-line paragraph was cut in half by kramdown and printed
    on the site.  A marker still written the old way is read (`SEP_RE`), so no
    verdict goes `STALE` on the change; only the writer moved.
    """
    toks = run["toks"]
    return SEP.join(key_of(t[0]) or t[0]
                    for t in toks[run["lo"]:run["hi"] + 1])


def norm_key(key):
    """A marker's key under the current separator, whichever one it was written with."""
    return SEP_RE.sub(SEP, key)


def read_markers(text):
    out = []
    for line_no, line in enumerate(text.split("\n"), 1):
        for m in MARKER.finditer(line):
            out.append({"key": norm_key(m.group("key")), "line": line_no,
                        "text": m.group(0)[:90]})
    return out


# --- the screen -----------------------------------------------------------

SPAN_RE = re.compile(r"(?<![\\*])(\*{1,3})(?!\*)([^*\n]*)\1(?!\*)")


def span_plan(line, own, pooled, stem):
    """#429's second class: the break itself sits inside emphasis.

    `*Al-K* ā *mil f* ī *at-T* ā *r* ī *kh*` is one italic title that `pdfmd`
    closed at each diacritic and reopened after it, and
    `merge_emphasis_runs.py` cannot merge those spans because its rule is that
    nothing but whitespace may stand between them -- the diacritic is exactly
    what stands there. The two defects are one accident.

    So the unit of repair is not the word, it is the **group**: every span the
    breaks run through, plus the words that cross their edges. Joining word by
    word and leaving the delimiters where they fell would give
    `*Al-Kāmil fī *at-Tārīkh*,`, which renders worse than what we started
    with. The group is rewritten whole, as one span around the mended phrase.

    The witness is the same witness: the line is read again with its asterisks
    taken out, which is the only way `find_runs` sees a chain at all (with them
    in place the tokens are `Al-K*` and `*mil`), and what comes back is mapped
    to where it sits in the real line.
    """
    dline, index = demark(line)
    claimed, joins, verdicts = [], [], {}
    for run in find_runs(dline):
        verdict, js = witness_verdict(run, own, pooled, stem, claimed)
        for c in run["cores"]:
            verdicts[index[run["toks"][c][1]]] = verdict
        for j in js:
            joins.append((index[run["toks"][j["lo"]][1]],
                          index[run["toks"][j["hi"]][2] - 1] + 1))
    if not joins:
        return [], verdicts

    spans = [(m.start(), m.end(), len(m.group(1)))
             for m in SPAN_RE.finditer(line)]
    pieces = [(a, b) for a, b, _n in spans] + joins
    comps = []
    for lo, hi in joins:
        grew = True
        while grew:
            grew = False
            for a, b in pieces:
                if a < hi and lo < b and (a < lo or b > hi):
                    lo, hi, grew = min(lo, a), max(hi, b), True
        comps.append((lo, hi))
    merged = []
    for lo, hi in sorted(comps):
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))

    out = []
    for lo, hi in merged:
        text = line[lo:hi]
        inside = [(a, b, n) for a, b, n in spans if a >= lo and b <= hi]
        if not inside:
            _mark(verdicts, line, lo, hi, "MARKUP")
            continue
        if any(ch in OWNED for ch in text):
            # A bracket, a pipe or a backtick inside the phrase is somebody
            # else's structure -- a link, a table cell, code -- and rewriting
            # across it would be editing that instead of this.
            _mark(verdicts, line, lo, hi, "MARKUP")
            continue
        if len({n for _a, _b, n in inside}) > 1:
            # `*` against `**`: the span this rewrite closes would not be the
            # span it opened. Two runs over the whole corpus.
            _mark(verdicts, line, lo, hi, "MARKUP")
            continue
        outside = list(range(lo, inside[0][0])) + list(range(inside[-1][1], hi))
        if any(line[i] == " " and not any(a <= i < b for a, b in joins)
               for i in outside):
            # Outside the outermost span the group may reach only as far as
            # the rest of a word the breaks run through -- `*Isl* ā *m* ī` is
            # `Islāmī`, and the `ī` is italic because the word is. A space out
            # there means the group is reaching past the word into prose the
            # page sets in roman, and wrapping that would invent emphasis.
            _mark(verdicts, line, lo, hi, "MARKUP")
            continue
        if any(is_lone_diacritic(t.group()) and lo <= t.start() and t.end() <= hi
               and not any(a <= t.start() and t.end() <= b for a, b in joins)
               for t in TOKEN.finditer(line)):
            # A diacritic inside the group that no join covers -- #222's
            # undecoded glyph, usually. Merging the spans around it would
            # leave half a repair inside one span, which is worse to read than
            # the break: the reader can no longer see where the damage is.
            _mark(verdicts, line, lo, hi, "MARKUP")
            continue
        n = inside[0][2]
        # A token carries its punctuation -- `n*,` -- so a group that reaches
        # the end of one reaches past the word. Letters out there are the rest
        # of the word and belong inside the mended span; the comma after a
        # title does not, and wrapping it gave `*Kitāb Mu'jam al-Buldān,*`.
        cut = hi
        while cut > inside[-1][1] and not line[cut - 1].isalpha():
            cut -= 1
        body = "".join(ch for i, ch in enumerate(line[lo:cut], lo)
                       if ch != "*" and not
                       (ch == " " and any(a <= i < b for a, b in joins)))
        out.append({"start": lo, "end": hi,
                    "text": "*" * n + body + "*" * n + line[cut:hi]})
        _mark(verdicts, line, lo, hi, "SPAN")
    return out, verdicts


def _mark(verdicts, line, lo, hi, verdict):
    """Give every break inside this group the group's verdict.

    A refused group overrides only the verdicts that would otherwise read as
    writable: a break this screen will not repair must not go on reporting
    CONFIRMED, which says a repair is waiting to be written. What stood in the
    way of a break in its own right -- #222's glyph, a diacritic that is its
    own word -- is the more useful answer and survives.
    """
    for t in TOKEN.finditer(line):
        if lo <= t.start() and t.end() <= hi and is_lone_diacritic(t.group()):
            if verdict == "SPAN" or verdicts.get(t.start()) in (
                    "CONFIRMED", "LEXICON", None):
                verdicts[t.start()] = verdict


def witness_verdict(run, own, pooled, stem, claimed):
    """What stands in the way of joining this run, and the joins if nothing does.

    Shared by the plain class and the emphasis class: the second runs this
    same chain over a line whose asterisks have been taken out, so the two
    cannot drift apart in what counts as a witness.
    """
    toks = run["toks"]
    near = [toks[i][0] for i in
            range(max(0, run["lo"] - 1),
                  min(len(toks), run["hi"] + 2))]
    if any(undecoded(t) for t in near):
        # The word is broken by a glyph nobody has decoded yet, so a
        # join here repairs half of it and leaves the half that
        # matters: `\x01 abar ī` is `Ṭabarī`, and joining `abarī`
        # would say the word was `abarī`. #222 owns the glyph; this
        # screen waits for it.
        return "CMAP", []
    if run["lo"] == run["core_lo"] and run["hi"] == run["core_hi"] \
            and len(run["cores"]) == len(run["toks"][run["lo"]:run["hi"] + 1]):
        # Nothing to join: a diacritic with no word token on either
        # side. `# ë` alone on a line, `the retroflex ' Ļ ' for normal
        # 'L'` where the letter is the subject of the sentence, and
        # ONS_198's `'  ā  ī *b qir* ā *n* '` where the double spaces
        # are glyphs `pdfmd` dropped (`eaten`, not this screen). 72 of
        # them were reported UNCONFIRMED, which put files on a
        # page-read worklist for a repair that does not exist.
        return "ISOLATED", []
    joins, covered = cover(run, own) if own else ([], False)
    if covered and overlaps(run, joins, claimed):
        # Two runs on one line can reach the same tokens, because the
        # window is three tokens wide on each side. Applying both
        # edits text rather than whitespace -- `Ab ū 'lQ ā sim
        # Sharmazan` came out `Abū'lQāsimrmazan`, three letters gone.
        # The second claim loses; it is reported, not written.
        return "REFUSED", []
    if covered:
        return "CONFIRMED", joins
    else:
        # The pooled witness runs the same extent search, against a
        # vocabulary that has to attest the word more than once. Keyed
        # on the chain alone it was worse than useless: a run whose
        # chain is a single `ā` matched the bare `ā` that some issue's
        # text layer holds, scored LEXICON, and then "joined" one
        # token -- a no-op write that reported as a repair and came
        # back on the next scan. ONS_190 had 16 of them.
        joins, covered = cover(run, pooled, floor=2)
        if covered and overlaps(run, joins, claimed):
            return "REFUSED", []
            return "REFUSED", []
        if covered:
            return "LEXICON", joins
        elif stands_alone(run, own, stem):
            return "WORD", []
        else:
            return "UNCONFIRMED", []


def scan(md, stem, pooled):
    """Classify every run in the file. Returns findings, settled, stale."""
    text = md.read_text()
    own = pdf_words(stem)
    findings = []
    fenced = False
    for line_no, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        comments = [(m.start(), m.end()) for m in COMMENT.finditer(line)]
        claimed = []
        plan = rewrites = None                 # computed if a break is in markup
        taken = set()                          # groups already reported once
        for run in find_runs(line):
            f = {"line": line_no, "key": run_key(run), "run": run,
                 "context": line[max(0, run["start"] - 34):run["end"] + 34]}
            if any(a < run["end"] and run["start"] < b for a, b in comments):
                # Not a finding at all. A comment is apparatus, not prose, and
                # this screen's own markers quote the phrase they are judging
                # -- `reason=French prose: "servaient enfin à faire"` -- so
                # reporting inside comments made every verdict written here
                # produce a fresh finding of its own, ten of them in ONS_064.
                continue
            if fenced:
                f["verdict"], f["joins"] = "REFUSED", []
                findings.append(f)
                continue
            if touches_markup(run, line):
                if plan is None:
                    rewrites, plan = span_plan(line, own, pooled, stem)
                anchor = run["toks"][run["core_lo"]][1]
                verdict = plan.get(anchor, "MARKUP")
                group = next((r for r in rewrites
                              if r["start"] <= anchor < r["end"]), None)
                if group is not None and id(group) in taken:
                    # One mended phrase is one repair, however many breaks the
                    # asterisks cut it into. `*M* ā *wl* ā *y*` is reported by
                    # `find_runs` as two runs because the markers break the
                    # chain; it is one word, `Māwlāy`, and counting it twice
                    # would say the corpus holds more damage than it does.
                    continue
                f["verdict"] = verdict
                f["joins"] = [group] if group is not None else []
                if group is not None:
                    taken.add(id(group))
                findings.append(f)
                continue
            f["verdict"], f["joins"] = witness_verdict(
                run, own, pooled, stem, claimed)
            findings.append(f)

    markers = read_markers(text)
    keyed = {f["key"] for f in findings}
    stale = [m for m in markers if m["key"] not in keyed]
    settled_keys = {m["key"] for m in markers} & keyed
    settled = [f for f in findings if f["key"] in settled_keys]
    findings = [f for f in findings if f["key"] not in settled_keys]
    return findings, settled, stale, own is not None


def apply(md, findings):
    """Delete the spaces inside every written join, bottom line up.

    Only spaces are ever deleted, which is what makes the pass checkable: the
    file with all whitespace stripped has to come out identical.
    """
    lines = md.read_text().split("\n")
    applied, refused, spaces = [], [], 0
    by_line = collections.defaultdict(list)
    for f in findings:
        by_line[f["line"]].append(f)
    for line_no, group in by_line.items():
        line = lines[line_no - 1]
        edits, spans = [], False
        for f in group:
            for j in f["joins"]:
                if "start" in j:                       # an emphasis join
                    edits.append((j["start"], j["end"], j["text"]))
                    spans = True
                else:
                    toks = f["run"]["toks"]
                    edits.append((toks[j["lo"]][1], toks[j["hi"]][2],
                                  "".join(t[0] for t in
                                          toks[j["lo"]:j["hi"] + 1])))
        removed = 0
        for start, end, joined in sorted(edits, key=lambda e: -e[0]):
            removed += (end - start) - len(joined)
            line = line[:start] + joined + line[end:]
        # The invariant, enforced where it can still be acted on rather than
        # checked afterwards: this pass deletes spaces and does nothing else.
        # A line that fails it is left exactly as it was. An emphasis join
        # deletes the delimiters it closes over as well, so on those lines the
        # invariant is read with the asterisks out of both sides -- which is
        # the whole claim being made, that nothing but spacing and a span
        # boundary moved.
        if spans:
            # Mending the word leaves the two spans it was cut into separated
            # by nothing but a space, and merging those is
            # `merge_emphasis_runs`' job, not this screen's. It cannot be left
            # for a later pass: `*Islāmī* *Sikkeler Kataloğu*` is a line this
            # screen has half-repaired, and the half is only legible as damage
            # while the diacritic is still sitting in the gap. So the other
            # screen is run over the line here, and its answer is the output.
            #
            # That is honest only where it had nothing to say before: if the
            # line already held merges of its own, this pass would be writing
            # somebody else's repair under #429's name. Run that screen over
            # the file first; this one steps aside.
            before = lines[line_no - 1]
            if settle(before) != before:
                refused.append(line_no)
                continue
            line = settle(line)
            removed = len(before) - len(line)
        strip = r"[\s*]" if spans else r"\s"
        if re.sub(strip, "", line) != re.sub(strip, "", lines[line_no - 1]):
            refused.append(line_no)
            continue
        applied.extend(group)
        spaces += removed
        lines[line_no - 1] = line
    md.write_text("\n".join(lines))
    return applied, spaces, refused


def report(stem, findings, settled, stale, verbose, out=sys.stdout):
    tally = collections.Counter(f["verdict"] for f in findings)
    shown = [f for f in findings
             if verbose or f["verdict"] in ("UNCONFIRMED", "REFUSED")]
    for f in shown:
        print(f"  {f['verdict']:<11} L{f['line']:<5} {f['key']:<28} "
              f"...{f['context']}...", file=out)
    for m in stale:
        print(f"  STALE       L{m['line']:<5} marker names no run in the file:"
              f" {m['text']}", file=out)
    counts = "  ".join(f"{v} {tally[v]}" for v in
                       ("CONFIRMED", "LEXICON", "SPAN", "UNCONFIRMED",
                        "MARKUP", "ISOLATED", "REFUSED") if tally[v])
    print(f"{stem}: {sum(tally.values())} split word(s)"
          + (f" -- {counts}" if counts else "")
          + (f"  [{len(settled)} settled by split-ok]" if settled else "")
          + (f"  [{len(stale)} STALE marker(s)]" if stale else ""),
          file=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("mode", choices=("scan", "rows", "batch", "fix"))
    parser.add_argument("stem", nargs="*")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="list every class, not only the ones needing a page")
    parser.add_argument("--all", action="store_true",
                        help="every file in jons/ that carries the defect")
    parser.add_argument("--pool-dir", default=None,
                        help="corpus whose text layers form the LEXICON "
                             "witness (default: this repo's jons/)")
    args = parser.parse_args()

    if not PDF_DIR.is_dir():
        print(f"warning: PDF archive {PDF_DIR} does not exist -- set "
              "ONS_ARCHIVE_DIR to the ons-website static/archive checkout",
              file=sys.stderr)
    stems = list(args.stem)
    if args.all:
        if args.mode == "fix":
            # `fix --all` is the one command here that could rewrite the whole
            # corpus from a single typo, and #429's own closing rule is that a
            # file is either finished or untouched. One file at a time.
            sys.exit("fix --all is not offered: work one file at a time")
        stems += affected_stems(md_dir())
    if not stems:
        sys.exit("name a file, or pass --all")

    pooled = Pooled(args.pool_dir)
    status = 0
    try:
        return _main(args, stems, pooled)
    finally:
        drain()


def _main(args, stems, pooled):
    status = 0
    for stem_arg in stems:
        md = resolve(stem_arg)
        stem = md.stem
        if not md.exists():
            print(f"{stem}: no Markdown at {md}", file=sys.stderr)
            status = max(status, 2)
            continue
        findings, settled, stale, has_pdf = scan(md, stem, pooled)
        if not has_pdf:
            # Exit 2, in every mode, as `boundaries` and `words` do (#300):
            # with no text layer this screen has no witness, so the run
            # measured nothing and a `0` here would be a lie. A scanned file
            # whose characters live in the image reads the same way.
            # stderr in every machine-readable mode, not just `rows`. A
            # diagnostic on stdout is a row to anything that counts lines --
            # #316's lesson, and this line walked into it: `batch --all | cut
            # -f1` put "ONS_177: no PDF text layer" into a list of stems.
            print(f"{stem}: no PDF text layer (looked in {PDF_DIR})",
                  file=sys.stdout if args.mode == "scan" else sys.stderr)
            status = max(status, 2)
            continue

        if args.mode == "fix":
            writable = [f for f in findings
                        if f["verdict"] in ("CONFIRMED", "LEXICON", "SPAN")]
            applied, spaces, refused = apply(md, writable)
            for line_no in refused:
                print(f"  REFUSED     L{line_no:<5} the joins on this line "
                      f"would have changed more than whitespace; line left "
                      f"untouched")
            tally = collections.Counter(f["verdict"] for f in applied)
            print(f"{stem}: {len(applied)} word(s) rejoined "
                  f"({tally['CONFIRMED']} CONFIRMED, {tally['LEXICON']} "
                  f"LEXICON, {tally['SPAN']} SPAN), {spaces} character(s) "
                  f"deleted"
                  + (f"\n  {sum(1 for f in findings if f['verdict'] == 'UNCONFIRMED')}"
                     " UNCONFIRMED left for a page read, "
                     f"{sum(1 for f in findings if f['verdict'] == 'MARKUP')}"
                     " MARKUP left for #429's second class"
                     if len(applied) < len(findings) else "")
                  + (f"\n  {len(settled)} settled by split-ok, not rejoined"
                     if settled else ""))
            for m in stale:
                print(f"  STALE       L{m['line']:<5} marker names no run in "
                      f"the file: {m['text']}")
            status = max(status, 1 if stale else 0)
        elif args.mode in ("rows", "batch"):
            # The same split `sections` makes, and for the same reason: `rows`
            # is what somebody has to read a page for -- the breaks with no
            # witness, and #429's markup class -- while `batch` is what the
            # text layer already settled and `fix` writes unattended. One
            # number cannot carry both, because the second falls to zero on a
            # pass that costs nothing and the first does not.
            wanted = (("UNCONFIRMED", "MARKUP", "REFUSED") if args.mode == "rows"
                      else ("CONFIRMED", "LEXICON", "SPAN"))
            # ISOLATED, CMAP and WORD are in neither column. Each is a
            # verdict rather than an outstanding job: nothing to join, a glyph
            # #222 owes us, or the publisher's own spacing. `rows` is what
            # somebody has to open a page for, and a count nobody can act on
            # -- or that is already settled -- does not belong in a worklist.
            rows = [f for f in findings if f["verdict"] in wanted]
            if settled and args.mode == "rows":
                print(f"# excepted {len(settled)} {stem}")
            for f in rows:
                print(f"{stem}\t{f['verdict']}\t{f['line']}\t{f['key']}")
            status = max(status, 1 if rows or stale else 0)
        else:
            report(stem, findings, settled, stale, args.verbose)
            status = max(status, 1 if findings or stale else 0)
    return status


if __name__ == "__main__":
    sys.exit(main())
