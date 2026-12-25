#!/usr/bin/env python3
r"""Rank a spellchecker's unknown words by their rarest letter cluster.

Every other word-level screen in this repo decides by looking a token *up*:
cspell against the dictionaries, or a second encoding of the same scan against
ours. Neither can speak for a token that is unknown because nobody has
dictionaried it -- a scholar's name, a place name, a romanised Russian title --
and a corpus of specialist scholarship is full of those. That is why a raw
cspell list is not a worklist: most of it is vocabulary, not damage, and the
damage in it is unranked.

A reader does not look `Rcjoim` up. `rcj` is simply not a cluster English or
any of this corpus's transliteration systems produces, while `Qarakhanidskikh`
and `Peddabunkur` are unknown to every dictionary here too and neither looks
wrong for a second. **The discriminator is the cluster, not the token.** So
this screen scores a cspell-unknown token by the rarest character trigram in
it, measured against a profile of the corpus's *own accepted vocabulary*.

    detect_rare_clusters.py profile [--rebuild]
    detect_rare_clusters.py calibrate            # where RARE's ceiling belongs
    detect_rare_clusters.py scan <STEM> [--rare] [--only TIER]
    detect_rare_clusters.py rows <STEM>          # survey.py's `clusters` row

## It needs no new reference data

Tokenise the corpus, subtract every token cspell rejects, and what is left is
the vocabulary the dictionaries (plus the language packs the config loads)
already vouch for -- English, Arabic, Russian, French, and every proper noun
anyone has added. Pad each with `^`/`$`, count its trigrams weighted by how
often the token actually occurs, and that is the profile: what this corpus's
vocabulary looks like, measured rather than declared. Score a rejected token by
the rarest trigram in it.

Weighting by occurrence rather than by type is deliberate: the question the
profile answers is "how often does a reader of this corpus meet this cluster",
not "how many headwords contain it". It changes no `ZERO` finding -- a cluster
nothing witnesses has count 0 either way -- and it is what keeps the `RARE`
threshold meaning something.

Diacritics are folded first (NFD, combining marks dropped). Without that a
macron scores as garble on its own two clusters, and a macron is typography,
not a cluster. Tokens under `MIN_LEN` characters are left out because the
spellchecker never looked at them either (it has a four-character floor), and
tokens carrying digits or odd marks are left out because they belong to
`detect_confused_glyphs.py`, which reads the mark itself. A quote mark at a
token's edge and a trailing possessive come off first, though: a possessive is
ordinary English rather than a mark, and leaving it on made a garbled name's
possessive unscorable in the same file where the bare name was a finding.

## The tiers

The head of the tier is the cluster count, and it is the finding:

`ZERO`  a cluster the accepted vocabulary never produces. This is the tier to
        work; it is what a reader's eye is doing.
`RARE`  rarest cluster at or under `--rare-max`, off by default, and the
        ceiling is derived rather than chosen -- `calibrate` prints the
        derivation and is meant to be re-run rather than believed. It has no
        row in `docs/screens.tsv`, because a threshold that moves with the
        corpus would put a number in that table whose changes nobody could
        read.

The tail is the capitalisation, and it is the cheapest discriminator in the
set, because **a proper noun is capitalised, so a lowercase unknown has no
"it's a name" defence**:

`-WORD`   lowercase-initial, and the tier two samples were read against their
          lines to size. A clear majority are real damage -- the first read,
          of a plainer version of this test, put it near three in five and a
          read of this one higher. Most of that is squarely this skill's:
          `cenmry` for century, `diflcrcnt` for different, `pcrsianiscd` for
          persianised, `descnption`, `smkers` (whose own line says
          "die-sinkers" four words later). Some of it is real damage belonging
          to somebody else -- a page of mojibake from a dead font cmap, a
          marker trace in a table cell -- so read the tier before routing it.
          The genuine misses are rare words nobody dictionaried, and two
          classes of them are worth knowing in advance because they are
          *supposed* to look like garble: a consonantal skeleton quoted off a
          legend (`nwb'nt`, `rwdh`), and an archaic spelling the corpus quotes
          from its source -- `clean-dictionary`'s own list of entries to keep
          names `stuyver` and `rijcxdaler`, and this screen scores both as
          `ZERO`. Check that skill's keep-tests before calling a lowercase
          oddity damage.
`-NAME`   capitalised. Around two in five, so the capitalisation test about
          doubles precision for nothing.
`-LEGEND` capitals throughout. Mostly not this skill's work at all: a coin
          legend in another script that the OCR read as its Latin lookalikes,
          or a page of mojibake from a dead font cmap. Reported rather than
          dropped -- some are a garbled English heading -- but route it to the
          script skills before reading it as a word.

## Why the misses are tolerable

Two discriminators that were measured and rejected make the point. **Unknown
density** -- three or more unknowns within sixty characters -- reads as mostly
other skills' defects or none at all: a Latin inscription, a verse table, a
Russian bibliography, mojibake. **Bare unpronounceability** was already
rejected in `detect_script_garble.py`'s own comments, at a rate that put most
of it on somebody else's desk.

This test's *misses are a different kind*: mostly legitimate rare words rather
than another skill's worklist, and where they are another skill's they are at
least real damage. A reader who looks and finds a real word has learned
something about the dictionaries; a reader who looks and finds a legend has
learned they were sent to the wrong screen. Neither read is wasted, which is
what makes the tier rankable.

## What it costs to be wrong, and where the verdict goes

Nothing is written. A finding is a token to read on its own line, and often
the line settles it without a render at all -- a productive confusion repeats,
and the correct reading is usually a few words away in the same sentence.

A finding read and rejected retires three ways, and which one depends on what
the reading turned out to be:

* a **legitimate rare word** is a dictionary question, and a dictionary
  addition retires it at the spellcheck step with no marker at all -- the
  token stops being unknown and is never scored again. This is the common
  case and the right one. (The dictionary bar is the other skill's: a word
  admitted to cover garble masks it everywhere, #305.)
* a **word the page really prints** gets `glyph-ok` or `source-typo` naming
  the token, like the other word screens in this skill. Line-scoped.
* a **legend already read** is settled by the `script-*` marker on its line,
  and only in the `-LEGEND` tier: that is the one tier whose findings are
  legends, and a verdict about a legend says nothing about a word.

A verdict about a *class* goes in `docs/exceptions.tsv` under the `clusters`
screen. Nothing is subtracted from the count -- excepted findings are reported
beside it. See `shared/exceptions.py`.

**A marker naming no token of its own line is reported STALE**, on stderr, in
every mode -- the same thing `detect_headings.py` does for `head-ok` and
`shared/exceptions.py` for a `.tsv` row, and until #446 the one thing no
screen in this skill did. The failure it reports is the ordinary outcome of a
letters pass: the token a marker names is usually the token being repaired, so
the repair kills the verdict, the finding comes back looking like one nobody
ever read, and it buys a second page crop. stderr is what keeps it out of the
worklist `survey.py` counts, so no `screens.tsv` number moves. The marker is
never removed -- a verdict that cost a page read, naming a token that has
moved to the next line, is recoverable information. `stale_markers` has what
the test is and the two gates that keep this screen from adjudicating the
three other readers of `glyph-ok`.

## The profile is cached, and says when it was built

Asking the spellchecker about the whole corpus costs the best part of a
minute, which is far too much to pay per file, so the profile is cached
(`ONS_CLUSTER_CACHE`, else a directory under the system temp). The cache is
keyed on two fingerprints and refreshes itself when either moves:

* **the oracle** -- the spellchecker's config and the word lists it loads. A
  word added for one file's pass is a word the oracle knows corpus-wide from
  then on, so it changes what every file's unknowns are. Same input
  `survey.py`'s `READS` declares for the other cspell screens.
* **the corpus** -- each file's own bytes. A file whose text has moved is
  re-asked; the rest are read from the cache, so an ordinary refresh costs one
  file's spellcheck and not the corpus's.

`profile` prints both, with the date the profile was built. `--rebuild`
recomputes the counts from those per-file entries; it is the fingerprints, not
the flag, that decide when the oracle is asked again.

## Two blind spots, and a third that is somebody's else's

* **A token the dictionaries vouch for is never scored.** This screen ranks
  the unknown list; it has no opinion about a known word, including garble
  that was admitted to a dictionary (#305). That is not counted as blind
  below, because a lookup did speak for it -- weakly, and `clean-dictionary`
  owns the weakness.
* **An unknown the shape filter could not score** -- one carrying a digit or
  an odd mark -- *is* counted, and reported as `# blind N of M` (#362). The
  denominator is **this file's unknown occurrences**, not its tokens, because
  the unknown list is what this screen screens: counting every token would
  park a constant forty-odd per cent in the column (the file's short function
  words, which the spellchecker never looked at either), and a share that is
  the same everywhere distinguishes nothing.
* **A shape-clean token is invisible here by construction.** Where a footnote
  reads `Post Rcjoim Umanad Coim`, this screen reports the `Rcjoim` and says
  nothing about the `Umanad` beside it, which only the page or a second
  encoding can convict. That is acceptable, because the finding is really the
  *span*: one token is enough to send a reader to the line, and the line is
  what they read.

Because it needs no PDF and no second encoding, it can be asked of every file
and never exits 2 for want of an oracle.

## Where RARE's ceiling comes from

`calibrate` answers the question the threshold was opened with, and the answer
is a method rather than a number. A cluster count is evidence only in so far as
the unknown list is **enriched** in that count against vocabulary that is known
not to be damage -- so build a null from the corpus's own accepted types that
occur once, scored without their own witness (`populations()` says why both
corrections are needed), and read the enrichment per band. Where it stops
falling, the count has stopped being evidence, and that is the ceiling.

Measured here, it falls from 2.2x at a count of 0 to 1.9x at 1-2 and then
flattens for two orders of magnitude. Hence `RARE_MAX`.

It also answers the second half of the question, which was whether the tier
should be a frequency rank rather than a raw count. A rank is the right
*shape* -- the median rarest cluster of a legitimate word falls by a factor of
six between a four-letter token and a sixteen-letter one, so one raw ceiling
is not one standard -- but at the percentile that matters the two coincide:
the length-matched 5th percentile lands within a count or two of the flat
ceiling at every length the corpus has enough null to cut on, and selects
almost exactly the same tokens. `calibrate` prints both, so a corpus where
they diverge will say so.

## Open questions

* The profile excludes the scanned file's own accepted tokens by default
  (`--keep-self` to include them), because a file whose garble the oracle
  happens to accept otherwise teaches the profile its own clusters. Measured,
  that exclusion adds a small fraction of findings corpus-wide, and a read of
  a sample of them found roughly three in four real -- better than the tier
  they join. The cost is the opposite case: a legitimate rare word witnessed
  only by the file it sits in no longer defends its own clusters.
"""

import argparse
import collections
import datetime
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
MD_DIR = REPO / "jons"
CONFIG = REPO / "cspell.config.yaml"
DICTS = REPO / "dictionaries"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "shared"))
try:
    import exceptions as exceptions_tsv
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None
import marker_vocab  # noqa: E402 -- after the path insert
import line_verdicts as LV  # noqa: E402 -- after the path insert

CACHE = pathlib.Path(os.environ.get(
    "ONS_CLUSTER_CACHE", pathlib.Path(tempfile.gettempdir()) / "ons-clusters"))

# The same token shape the other word screens align on, so all of them agree
# about what a token is.
WORD_RE = re.compile(r"[0-9A-Za-zÀ-ɏĀ-ſ'’]+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# No inline tag in the corpus spans a line, and a tag allowed to was a hiding
# place: OCR garble that leaves `<` before a letter (`<iJ = *...Ijfat allah*`)
# opened a "tag" that ran to the next `>` anywhere below it and blanked all of
# it -- 20 spans, 35,064 words in 12 files, 700 lines of ONS_173 (#407).
TAG_RE = re.compile(r"</?[a-zA-Z][^<>\n]*>")
ATTR_RE = re.compile(r"\{:?[^{}\n]*\}")

# A marker is a verdict, not the page's text (#343), and an image path is not
# prose: both are blanked before anything is scored. Scoring a marker's own
# `reason=` text made every verdict a fresh finding.
BLANKED = (COMMENT_RE, IMAGE_RE, TAG_RE, ATTR_RE)

# Shorter than this and the oracle never looked either -- cspell has a
# four-character floor -- so a score would be measured against a token no part
# of the pipeline has an opinion about.
MIN_LEN = 4
# RARE's ceiling, and it is read off the corpus rather than picked: see
# `calibrate()`, which is how to re-derive it on any corpus. The unknown list
# is enriched 2.2x over legitimate vocabulary at a cluster count of 0 and 1.9x
# at 1-2, and then the curve flattens -- 1.4 to 1.5 from 3 all the way to 20,
# 1.1 by 100. So the evidence is in the first two counts and a ceiling past
# them buys findings at no better than chance-and-a-half. The 20 this started
# at sits in the middle of that plateau, around the 15th percentile of the
# null: one legitimate rare word in six or seven, which is why that tier read
# as a backlog nobody could work.
RARE_MAX = 2

LETTERS = re.compile(r"\A[A-Za-z]+\Z")
QUOTES = "'’‘\"“”"
# A possessive is ordinary English and a quote mark at a token's edge is
# punctuation; neither is the damage an apostrophe *inside* a word is. Both are
# stripped before a token is scored, and the strip reaches a whole class the
# shape filter was throwing away: a scholar's name is quoted in the possessive
# as often as not, so `Pndmore's` went unscorable in the same file where
# `Pndmore` was a finding -- the same garble, silently unreported. What stays
# excluded is the apostrophe this corpus needs in the middle of a word
# (`al-Mada'in`, `Mut'`), which no letter confusion explains.
POSSESSIVE = re.compile(r"['’]s\Z")
# The path of a web address is not prose, and the OCR of one has no reading to
# recover: no scan settles a shortener's `com/ydpkqwd`, and no dictionary will
# ever hold it. `WORD_RE` cuts an address into tokens, so the test is on the
# token's surroundings -- a slash in its own whitespace-run, on a line that
# carries an address somewhere. Same exclusion the second-encoding screen makes
# with its `PRINTED` shape, and for the same reason.
#
# **The slash is the whole of it, and an `@` deliberately is not.** The local
# part of an e-mail address is usually somebody's name, and the OCR damages it
# like any other word -- `dlbum@ sonic net` for `album@sonic.net` is a real
# finding, and an address-shaped exclusion wide enough to catch the shortener
# threw it away.
URL_LINE = re.compile(r"https?|www\.|@[A-Za-z]", re.I)
URL_RUN = re.compile(r"/")
GLYPH_OK_RE = re.compile(r"(?:glyph-ok|source-typo)\s+([^\s][^\n]*?)"
                         r"(?=\s+(?:page|rect|reason)=|\s*-->|$)")
# The marker names this screen *reads*, and so the only ones its STALE report
# may speak about. `glyph-deferred` is deliberately absent: this screen does
# not honour it, so a `glyph-deferred` it could not use is not its to call
# stale. `marker_vocab.arguments` parses them.
MARKER_NAMES = ("glyph-ok", "source-typo")
# The script family settles a legend, and only the legend tier: see the module
# docstring. Matched loosely -- any of the family on the line is a verdict
# about that line's legend.
SCRIPT_OK_RE = re.compile(r"<!--\s*script-(?:ok|deferred|guess|unchecked|removed)\b")

TIERS = [f"{head}-{tail}" for head in ("ZERO", "RARE")
         for tail in ("WORD", "NAME", "LEGEND")]


def fold(word):
    """Lowercase-ready form: NFD with the combining marks dropped.

    A macron is typography, not a cluster. Without this the diacritics this
    corpus's transliterations are full of score as garble on the two trigrams
    they sit in, and every properly accented word is a finding.
    """
    return "".join(c for c in unicodedata.normalize("NFD", word)
                   if not unicodedata.combining(c))


def blank(match):
    """Spaces of the same length, newlines kept, so line numbers stay true."""
    return re.sub(r"[^\n]", " ", match.group(0))


def load(path):
    text = pathlib.Path(path).read_text(encoding="utf-8")
    for pattern in BLANKED:
        text = pattern.sub(blank, text)
    return text


def bare(word):
    """The word a token's letters make: edge quotes and a possessive off.

    Applied on both sides -- to the vocabulary the profile is counted from and
    to the token being scored -- so the two always ask about the same shape.
    """
    return POSSESSIVE.sub("", word.strip(QUOTES))


def trigrams(word):
    """The padded trigrams of a token, folded and lowercased.

    The padding is what makes a word-initial or word-final cluster scorable at
    all: `^rc` is a different fact from `rc` in the middle of a word.
    """
    s = "^" + fold(bare(word)).lower() + "$"
    return [s[i:i + 3] for i in range(len(s) - 2)]


def scorable(word):
    """Whether this token is one the screen can score.

    Letters only, and long enough that the oracle looked at it. A digit or an
    odd mark inside a token is `detect_confused_glyphs.py`'s finding, which
    reads the mark itself rather than guessing from the letters around it.
    """
    f = fold(bare(word))
    return len(f) >= MIN_LEN and bool(LETTERS.match(f))


# --- the oracle and the cache ---------------------------------------------

# What `load` blanks is part of what a cached token list means, and every
# cache here -- per file, the profile, the proposer's counts -- is keyed on the
# Markdown and the oracle, never on this code. So the blanking is versioned
# into the oracle's fingerprint: bump it whenever `BLANKED` changes, and a
# cache built under the old blanking, on this machine or any other, is re-asked
# rather than trusted. 2: `TAG_RE` stopped crossing lines (#407). 3: the
# oracle is asked about the case-folded form of a token carrying an internal
# case change, so cspell's camelCase split stops booking garble as vocabulary
# (#439). 4: a token is booked by its quote-stripped form, which is the form
# cspell answered about (#408).
TOKENS_VERSION = "4"


def oracle_hash():
    """A fingerprint of the spellchecker's config and the word lists it loads.

    Same input `survey.py`'s `READS` declares for every screen that asks
    cspell: a word added to a list is a word the oracle knows corpus-wide from
    then on, so it moves what every file's unknowns are, with no edit to any
    Markdown. `TOKENS_VERSION` rides along for the same reason.
    """
    h = hashlib.sha1()
    h.update(f"tokens {TOKENS_VERSION}\n".encode("utf-8"))
    h.update(CONFIG.read_bytes())
    for path in sorted(DICTS.glob("*.txt")):
        h.update(path.name.encode("utf-8"))
        h.update(path.read_bytes())
    return h.hexdigest()


def md_hash(stem):
    return hashlib.sha1((MD_DIR / f"{stem}.md").read_bytes()).hexdigest()


def stems():
    return sorted(p.stem for p in MD_DIR.glob("*.md"))


# cspell reads its input as a document: it splits a token at an internal case
# change and judges the fragments. The membership test below asks about the
# whole token, so a token whose fragments each spell acceptably was filed as
# vocabulary and never scored -- and, being "accepted", was counted into the
# profile, where it vouched for its own clusters. `jSLkii` came back as
# `Lkii`, `jxijUa` as `jxij`, `TegTn` as `Tn`. Measured over `jons/`: 2,215
# distinct tokens, 3,721 occurrences in 134 files (#439).
#
# The remedy is to ask about the case-folded form as well, which leaves no case
# change to split on. Only tokens that actually carry one are folded: cspell
# has already judged every other token whole, so folding them adds nothing and
# would change verdicts this screen has no complaint about.
#
# What it costs, named so the next reader is not surprised: a handful of names
# whose capitalisation is the whole of their spelling -- `McNabb`, `McNicoll`,
# `McGennis` -- are unknown once folded, about seven occurrences corpus-wide.
# `detect_confused_glyphs.py`'s `CAPITAL_STOP` excludes that shape on purpose;
# this screen reports them and the dictionary retires them.
#
# A quote mark at a token's edge is the same hole reached by the other side.
# cspell answers about the word, not the punctuation around it: asked about
# `'juliis`, it reports `juliis`, which the raw membership test never matches,
# so the token was filed as vocabulary too. The booking below therefore asks
# about the stripped form -- `strip(QUOTES)` and not `bare()`, because `bare`
# also drops a possessive and cspell answers about `Fedorov's` on its own
# terms. Measured over `jons/`: 1,429 distinct tokens, 1,949 occurrences in
# 105 files (#408). Most of them are vocabulary rather than damage -- an ʿayn
# or hamza written as `'` is how this corpus transliterates -- so the gain is
# a population the screens may judge, not a worklist of errors.
INTERNAL_CASE = re.compile(r"[a-z][A-Z]")


def cspell_unknown(words):
    """The subset of `words` cspell does not know, lowercased.

    Chunked because cspell caps one input at 10,000 reported problems and
    truncates the rest silently -- and a truncated answer here reads as "every
    one of those spells correctly", which would empty the screen.
    """
    words = set(words)
    words |= {w.lower() for w in words if INTERNAL_CASE.search(w)}
    unknown, words = set(), sorted(words)
    for i in range(0, len(words), 9000):
        try:
            out = subprocess.run(
                ["cspell", "--config", str(CONFIG), "--no-progress",
                 "--no-summary", "--words-only", "--unique", "stdin"],
                input="\n".join(words[i:i + 9000]),
                capture_output=True, text=True, cwd=REPO).stdout
        except FileNotFoundError:
            print("cspell is not on PATH", file=sys.stderr)
            raise SystemExit(2)
        unknown.update(w.lower() for w in out.split())
    return unknown


def tokens_of(stem):
    """Counter of this file's tokens, markers and image paths blanked out."""
    return collections.Counter(
        m.group(0) for m in WORD_RE.finditer(load(MD_DIR / f"{stem}.md")))


def cache_path(stem):
    return CACHE / "files" / f"{stem}.tsv"


def read_cache(stem, oracle):
    """`(known, unknown)` Counters from the cache, or None when it is stale.

    Stale means either fingerprint has moved: the file's own bytes, or the
    oracle's. Neither is a judgement call, so neither is reported -- the entry
    is simply re-asked.
    """
    path = cache_path(stem)
    if not path.is_file():
        return None
    known, unknown, head = collections.Counter(), collections.Counter(), {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            parts = line[1:].split()
            if len(parts) == 2:
                head[parts[0]] = parts[1]
            continue
        token, count, verdict = line.split("\t")
        (unknown if verdict == "U" else known)[token] = int(count)
    if head.get("oracle") != oracle or head.get("md") != md_hash(stem):
        return None
    return known, unknown


def write_cache(stem, oracle, known, unknown):
    path = cache_path(stem)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [f"{t}\t{n}\tK" for t, n in sorted(known.items())]
    rows += [f"{t}\t{n}\tU" for t, n in sorted(unknown.items())]
    path.write_text(f"# md {md_hash(stem)}\n# oracle {oracle}\n"
                    + "\n".join(rows) + "\n", encoding="utf-8")


def ensure_cached(want, oracle):
    """`{stem: (known, unknown)}`, asking the oracle only about what has moved.

    One cspell call for every stale file together rather than one apiece: the
    call costs about a second of process start before it reads a word, and a
    rebuild has hundreds of files to ask about.

    Batching is not quite free, and the cost is worth knowing because it is
    the one thing here that is not reproducible to the token: cspell reads its
    input as a document, splits camelCase and decides some tokens by what else
    is in that document, so a word list asked whole and the same word list
    asked a file at a time can disagree -- measured, by one token in a
    thousand. A file's count can therefore move by a finding when its cache
    entry is refreshed alone rather than with the corpus. Asking per file
    throughout would cost minutes instead of a minute and buy a reproducibility
    nothing downstream needs.
    """
    out, stale = {}, []
    for stem in want:
        got = read_cache(stem, oracle)
        if got is None:
            stale.append(stem)
        else:
            out[stem] = got
    if stale:
        # On stderr in every mode, including `rows`: `survey.py` reads a
        # screen's stdout as its worklist and never its stderr, and a cache
        # miss that rebuilt in silence would look like a screen that hung.
        print(f"spellchecking {len(stale)} file(s) the cache has not seen",
              file=sys.stderr)
        counts = {stem: tokens_of(stem) for stem in stale}
        unknown_lower = cspell_unknown(
            {t for c in counts.values() for t in c})
        for stem in stale:
            known, unknown = collections.Counter(), collections.Counter()
            for token, n in counts[stem].items():
                key = token.strip(QUOTES).lower()
                (unknown if key in unknown_lower else known)[token] = n
            write_cache(stem, oracle, known, unknown)
            out[stem] = (known, unknown)
    return out


def profile_of(known):
    """Trigram counts of an accepted vocabulary, weighted by occurrence."""
    prof = collections.Counter()
    for token, n in known.items():
        for tri in trigrams(token):
            prof[tri] += n
    return prof


def corpus_hash(want):
    h = hashlib.sha1()
    for stem in sorted(want):
        h.update(f"{stem} {md_hash(stem)}\n".encode("utf-8"))
    return h.hexdigest()


PROFILE = CACHE / "profile.tsv"


def build_profile(oracle):
    """Count the whole corpus's accepted vocabulary and cache the counts."""
    want = stems()
    cached = ensure_cached(want, oracle)
    prof, vocab, occ = collections.Counter(), set(), 0
    for stem in want:
        known = cached[stem][0]
        # A *type* is a spelling, counted once however many files hold it; the
        # occurrences are what the profile is weighted by. Summing each file's
        # type count instead reports the corpus several times over.
        vocab |= set(known)
        occ += sum(known.values())
        prof += profile_of(known)
    types = len(vocab)
    PROFILE.parent.mkdir(parents=True, exist_ok=True)
    head = [f"# built {datetime.date.today().isoformat()}",
            f"# oracle {oracle}",
            f"# corpus {corpus_hash(want)}",
            f"# files {len(want)}",
            f"# accepted-types {types}",
            f"# accepted-occurrences {occ}"]
    PROFILE.write_text(
        "\n".join(head + [f"{t}\t{n}" for t, n in sorted(prof.items())]) + "\n",
        encoding="utf-8")
    return prof, dict(built=head[0].split()[-1], oracle=oracle,
                      corpus=corpus_hash(want), files=str(len(want)),
                      **{"accepted-types": str(types),
                         "accepted-occurrences": str(occ)})


def read_profile():
    if not PROFILE.is_file():
        return None, {}
    prof, meta = collections.Counter(), {}
    for line in PROFILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            parts = line[1:].split()
            if len(parts) == 2:
                meta[parts[0]] = parts[1]
            continue
        tri, count = line.split("\t")
        prof[tri] = int(count)
    return prof, meta


def profile(oracle, rebuild=False):
    """`(counts, meta, refreshed)` -- the cached profile, rebuilt if it moved.

    A profile built against another oracle, or another corpus, is not a
    profile of this one. Both are checked rather than trusted to a date,
    because the thing a date cannot say is *what* has changed since.
    """
    prof, meta = read_profile()
    if not rebuild and prof:
        if (meta.get("oracle") == oracle
                and meta.get("corpus") == corpus_hash(stems())):
            return prof, meta, False
    prof, meta = build_profile(oracle)
    return prof, meta, True


# --- calibrating the RARE ceiling ------------------------------------------
#
# The bands the enrichment is reported over, and the percentiles of the null a
# cut can be read off. Neither is a threshold; they are the resolution the
# answer is printed at.
BANDS = [(0, 0), (1, 2), (3, 5), (6, 10), (11, 20), (21, 50), (51, 100),
         (101, 500), (501, 10 ** 9)]
PERCENTILES = (0.02, 0.05, 0.10, 0.20)
# A length whose null holds fewer types than this cannot supply a percentile
# worth reading, so it is reported and not cut on.
NULL_FLOOR = 40


def rarest(prof, token, own=0):
    """`(count, trigram)` of the token's rarest cluster.

    `own` is subtracted from every cluster the token contains, which is how a
    token is kept from vouching for itself -- see `calibrate()`.
    """
    return min((prof[t] - own, t) for t in trigrams(token))


def populations(prof, cached):
    """`(null, rejected)` -- the two things the ceiling is read off.

    `null` is the corpus's own **accepted** vocabulary: words some dictionary
    already vouches for, which is the only population here that is known not to
    be damage. Two corrections, and the tier is not honest without either:

    * **Leave the token's own occurrences out.** An accepted token witnesses
      its own clusters, so scored against the whole profile it can never be
      rare, and the null would say legitimate words are never rare at all.
    * **Keep the types that occur once.** The accepted vocabulary is mostly
      ordinary English, whose clusters are common because the words are; the
      population this screen's misses actually come from is undictionaried
      names and transliterations, which occur once or twice. A hapax type is
      the closest proxy the corpus holds, and it is the conservative one --
      the all-accepted null makes every band look cleaner than it is.

    `rejected` is the unknown list, scored as the screen scores it.
    """
    # Corpus-wide first, and the aggregation is not a detail: a word that
    # occurs once in each of a hundred files is not a hapax, and counting it
    # file by file put the commonest vocabulary in the corpus into a null
    # meant to hold the rarest.
    known, unknown = collections.Counter(), collections.Counter()
    for k, u in cached.values():
        known.update(k)
        unknown.update(u)
    null, rejected = collections.defaultdict(list), []
    for token, n in known.items():
        if n == 1 and scorable(token):
            null[len(fold(token))].append(rarest(prof, token, n)[0])
    for token, n in unknown.items():
        if scorable(token):
            rejected.append((len(fold(token)), rarest(prof, token)[0], n))
    return {L: sorted(v) for L, v in null.items()}, rejected


def calibrate(prof, cached):
    """Print what the two populations say the RARE ceiling should be.

    The reasoning, once, because the number is meant to be re-derived rather
    than believed: a cluster count is only evidence in so far as the unknown
    list is *enriched* in that count against legitimate vocabulary. So the
    report is an enrichment per band -- the share of unknowns in it over the
    share of the null -- and a cut read off the null as a percentile, which is
    the frequency rank the raw count was always standing in for.
    """
    null, rejected = populations(prof, cached)
    flat = sorted(c for v in null.values() for c in v)
    print(f"null: {len(flat)} accepted types that occur once, scored without "
          f"their own witness")
    print(f"unknown list: {len(rejected)} types, "
          f"{sum(n for _, _, n in rejected)} occurrences\n")

    print(f"{'band':>12} {'unknown%':>9} {'null%':>7} {'enrichment':>11} "
          f"{'types':>7} {'occurrences':>12}")
    for lo, hi in BANDS:
        ty = [n for _, c, n in rejected if lo <= c <= hi]
        r = len(ty) / len(rejected)
        a = sum(1 for c in flat if lo <= c <= hi) / len(flat)
        label = f"{lo}-{hi}" if hi < 10 ** 9 else f"{lo}+"
        print(f"{label:>12} {100 * r:8.2f}% {100 * a:6.2f}% "
              f"{(r / a if a else float('inf')):10.2f}x {len(ty):7d} "
              f"{sum(ty):12d}")

    print(f"\n{'len':>5} {'null':>6} "
          + " ".join(f"p{int(100 * p):02d}".rjust(5) for p in PERCENTILES))
    cuts = {}
    for L in sorted(null):
        v = null[L]
        mark = "" if len(v) >= NULL_FLOOR else "  (too few to cut on)"
        row = [v[min(int(p * len(v)), len(v) - 1)] for p in PERCENTILES]
        if not mark:
            cuts[L] = row
        print(f"{L:5d} {len(v):6d} " + " ".join(f"{c:5d}" for c in row) + mark)

    print("\nwhat a ceiling costs, in occurrences of the unknown list")
    for name, keep in (
            ("ZERO only", lambda L, c: c == 0),
            ("count <= 2", lambda L, c: c <= 2),
            ("count <= 5", lambda L, c: c <= 5),
            ("count <= 20", lambda L, c: c <= 20),
            (f"count <= {RARE_MAX} (the default)", lambda L, c: c <= RARE_MAX),
            ("p05, length-matched",
             lambda L, c: c <= cuts.get(L, [0] * len(PERCENTILES))[1]),
            ("p10, length-matched",
             lambda L, c: c <= cuts.get(L, [0] * len(PERCENTILES))[2])):
        hits = [n for L, c, n in rejected if keep(L, c)]
        print(f"  {name:32s} types {len(hits):6d}  occurrences {sum(hits):6d}")
    print("\nRead the knee, not a round number: the band where enrichment "
          "stops falling\nis where the count stops being evidence. "
          "`--rare-max` is where to put it.")


# --- the scan --------------------------------------------------------------

_LINES = {}


def md_lines(stem):
    """The file's raw lines, read once.

    Raw rather than blanked: this is what the marker tests and the context
    column read, and a marker blanked away cannot settle anything.
    """
    if stem not in _LINES:
        _LINES[stem] = (MD_DIR / f"{stem}.md").read_text(
            encoding="utf-8").split("\n")
    return _LINES[stem]


def tier_of(token, count, rare_max):
    """The tier a scored token lands in, or None when its clusters are ordinary.

    The head is the cluster count and the tail is the capitalisation, which is
    the cheapest discriminator here: a proper noun is capitalised, so a
    lowercase unknown has no "it's a name" defence, and capitals throughout are
    usually a legend rather than a word at all.
    """
    if count == 0:
        head = "ZERO"
    elif count <= rare_max:
        head = "RARE"
    else:
        return None
    f = fold(bare(token))
    if f.isupper():
        return f"{head}-LEGEND"
    return f"{head}-NAME" if f[0].isupper() else f"{head}-WORD"


def in_address(line, pos):
    """Whether the token at `pos` sits in the path of a web address."""
    if not URL_LINE.search(line):
        return False
    start = line.rfind(" ", 0, pos) + 1
    end = line.find(" ", pos)
    return bool(URL_RUN.search(line[start:end if end >= 0 else len(line)]))


def markers(line):
    """This screen's marker arguments on one line. `marker_vocab.arguments`
    has why the parse is stricter than the matcher, and `MARKER_NAMES` why
    `glyph-deferred` is not in it."""
    return marker_vocab.arguments(line, MARKER_NAMES)


def settled(line):
    """The tokens a marker on this line has already settled.

    `source-typo` counts alongside `glyph-ok`: it says the page prints the word
    as we have it and the author is the one who misspelled it, which is exactly
    the verdict this screen otherwise keeps re-proposing.

    Deliberately **not** `markers()`, though the two read the same comments:
    this is the matcher, and it honours a marker more loosely than the report
    speaks about one. Narrowing it here would retire fewer findings and move
    the `clusters` count, which is #445's business and not #446's.
    """
    out = set()
    for m in GLYPH_OK_RE.finditer(line):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part:
                out.add(part.strip())
                out.add(part.strip(QUOTES))
                out.add(bare(part.strip()))
    return out


def stale_markers(raw, text):
    """`[(line, argument)]` for the markers this screen can see no subject for.

    #446: five screens in this skill read `glyph-ok` / `source-typo`, match it
    against the line it sits on, and fail that match in silence. A later pass
    edits the token a marker names -- the normal outcome of a letters pass,
    the token being the thing repaired -- and the verdict stops matching
    anything, so the finding comes back next run looking like one nobody ever
    read and buys a second page crop. `glyph-ok Farshi` against a finding of
    `'Farshi'` was that bug found by eye; this reports the class.

    The test is **this screen's own matcher, run against the line with no
    finding required**: no token of the line answers to the argument under the
    three forms `scan` compares a token under (raw, quote-stripped, `bare`).
    Deliberately not "the marker suppressed no finding this run", which is
    #446's own prescription and what `detect_headings.py` does with its `used`
    set. That test does not survive this screen's pipeline: a token is dropped
    before the marker is ever consulted when its cluster is witnessed, when it
    is too short, or when the dictionaries vouch for it -- so on the corpus as
    this was written, 787 of 809 marker arguments were "unused", and nearly
    all of them sat beside the very token they name. A report with that in it
    is a report nobody reads twice.

    Two gates on what this screen is entitled to speak about at all, because
    `glyph-ok` has four readers in this skill and -- unlike `head-ok`, which
    `page=` assigns to one of two screens -- no owner mark:

    * `marker_vocab.class_names()`: a finding label (`WELD`, `CAPITAL`) is
      `detect_confused_glyphs.py`'s and a trace name (`caret`) is
      `detect_marker_noise.py`'s. Neither is a word of the line, and neither
      is a notion this screen has.
    * `scorable`: a digit or an odd mark inside the argument makes it
      `detect_confused_glyphs.py`'s subject by this screen's own rule, so
      `glyph-ok fig5` or `131AH` was never a verdict this screen could use.

    `text` is the blanked text `scan` works from, not `raw`: a marker's own
    argument must not count as a token of the line it is a verdict about
    (#343's convention -- blanked to spaces, so every line number and column
    still indexes the raw line).
    """
    foreign = marker_vocab.class_names()
    out = []
    for lineno, (rawline, line) in enumerate(zip(raw, text), 1):
        args = [a for a in markers(rawline)
                if a not in foreign and scorable(a)]
        if not args:
            continue
        forms = set()
        for m in WORD_RE.finditer(line):
            token = m.group(0)
            forms |= {token, token.strip(QUOTES), bare(token)}
        out.extend((lineno, a) for a in args
                   if not ({a, a.strip(QUOTES), bare(a)} & forms))
    return out


def scan(stem, prof, oracle, keep_self=False, rare_max=RARE_MAX):
    """`(findings, blind, total)` for one file.

    A finding is `(tier, line, token, cluster, count)`, one per occurrence: an
    occurrence is a line to read, and a token repeated down a column is the
    same reading being asked for again.
    """
    known, unknown = ensure_cached([stem], oracle)[stem]
    raw = md_lines(stem)
    if not keep_self:
        # A file whose garble the oracle happens to accept otherwise teaches
        # the profile its own clusters, and then vouches for them. Subtracting
        # the file's own contribution is the conservative direction; see the
        # module docstring's open question for what it costs.
        prof = prof - profile_of(known)
    text = load(MD_DIR / f"{stem}.md")

    # What this screen screens is the oracle's unknown list, so that is what
    # its coverage is measured over -- not the file's tokens. Counting every
    # token would put a constant 40-odd per cent in the `blind` column (the
    # file's short function words, which the spellchecker never looked at
    # either), and a constant is not a measurement: the column exists to tell
    # a clean file from an unasked question (#362), and a share that is the
    # same everywhere tells neither.
    found, marks, blind, total = [], {}, 0, 0
    for lineno, line in enumerate(text.split("\n"), 1):
        for m in WORD_RE.finditer(line):
            token = m.group(0)
            if token not in unknown:
                continue
            total += 1
            if not scorable(token) or in_address(line, m.start()):
                blind += 1
                continue
            count, cluster = rarest(prof, token)
            tier = tier_of(token, count, rare_max)
            if tier is None:
                continue
            if lineno not in marks:
                src = raw[lineno - 1] if lineno <= len(raw) else ""
                marks[lineno] = (settled(src), bool(SCRIPT_OK_RE.search(src)),
                                 LV.settles(src, "clusters") is not None)
            words, legend_ok, line_ok = marks[lineno]
            # A line read whole settles every token on it. This screen's
            # findings cluster on a line more than most -- its subject is the
            # spellchecker's unknown list, and an unfamiliar name produces
            # several at once -- which is the case #447 was filed about.
            if line_ok:
                continue
            # A marker naming the word settles the possessive of it too:
            # the verdict is about the letters, and the `'s` is not in dispute.
            if words & {token, token.strip(QUOTES), bare(token)}:
                continue
            # Only the legend tier, and for the reason the docstring gives: a
            # verdict about a legend is not a verdict about a word beside it.
            if legend_ok and tier.endswith("-LEGEND"):
                continue
            found.append((tier, lineno, token, cluster, count))
    return found, blind, total, stale_markers(raw, text.split("\n"))


def context(stem, lineno, width=90):
    line = md_lines(stem)[lineno - 1].strip()
    return line[:width] + ("..." if len(line) > width else "")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["profile", "calibrate", "scan", "rows"])
    ap.add_argument("stem", nargs="?")
    ap.add_argument("--rebuild", action="store_true",
                    help="profile: rebuild from the whole corpus")
    ap.add_argument("--rare", action="store_true",
                    help="include the RARE tiers, whose threshold is a "
                         "judgement call -- see the module docstring")
    ap.add_argument("--rare-max", type=int, default=RARE_MAX,
                    help=f"RARE's ceiling (default {RARE_MAX})")
    ap.add_argument("--only", help="comma-separated tiers: " + ", ".join(TIERS))
    ap.add_argument("--keep-self", action="store_true",
                    help="leave the file's own accepted tokens in the profile")
    args = ap.parse_args()

    oracle = oracle_hash()

    if args.cmd == "profile":
        prof, meta, refreshed = profile(oracle, args.rebuild)
        print(f"profile: {PROFILE}")
        for key in ("built", "files", "accepted-types", "accepted-occurrences"):
            print(f"  {key:22s} {meta.get(key, '?')}")
        print(f"  {'trigrams':22s} {len(prof)}")
        print(f"  {'oracle':22s} {oracle[:12]}")
        print("  " + ("rebuilt just now" if refreshed
                      else "current for this corpus and this oracle"))
        return 0

    if args.cmd == "calibrate":
        prof, meta, _ = profile(oracle, args.rebuild)
        calibrate(prof, ensure_cached(stems(), oracle))
        return 0

    if not args.stem:
        print(f"{args.cmd} needs a stem", file=sys.stderr)
        return 2
    stem = pathlib.Path(args.stem).stem
    if not (MD_DIR / f"{stem}.md").is_file():
        # Exit 2, not 1: "could not reach my inputs" is a third thing beside
        # "clean" (0) and "has findings" (1). #300.
        print(f"no such file: {MD_DIR / (stem + '.md')}", file=sys.stderr)
        return 2

    prof, meta, refreshed = profile(oracle, args.rebuild)
    found, blind, total, marker_stale = scan(stem, prof, oracle,
                                             args.keep_self, args.rare_max)

    wanted = set(args.only.upper().split(",")) if args.only else None
    if wanted is None:
        wanted = {t for t in TIERS if args.rare or t.startswith("ZERO")}
    bad = wanted - set(TIERS)
    if bad:
        print(f"unknown tier(s): {', '.join(sorted(bad))}", file=sys.stderr)
        return 2
    found = [f for f in found if f[0] in wanted]

    # A class already settled in `docs/exceptions.tsv` is reported, not
    # re-asked, and nothing is subtracted from the count: a number that hid its
    # own exceptions would buy a clean exit with the evidence for it.
    excepted, stale = [], []
    if exceptions_tsv is not None:
        found, excepted, stale = exceptions_tsv.settle(
            found, lambda f: f[2], "clusters", stem)

    counts = collections.Counter()
    for tier, lineno, token, cluster, count in sorted(found, key=lambda f: f[1]):
        counts[tier] += 1
        if args.cmd == "rows":
            print(f"{stem}\tline {lineno} {token}"
                  f"\t{tier} {cluster} n={count}  {context(stem, lineno)}")
        else:
            print(f"{stem}:{lineno}  {tier:11s} {token[:28]:30s} "
                  f"{cluster} n={count}")
    if args.cmd == "rows":
        if excepted:
            # A `#` line: `survey.py` drops these, so the worklist stays valid
            # and the count still has its exceptions on the record.
            print(f"# excepted {len(excepted)} {stem}")
        # Unconditional, for the reason #362 gives: the blind share is what
        # tells a measured `0` from a question nobody asked.
        print(f"# blind {blind} of {total} {stem}")
    if stale and exceptions_tsv is not None:
        exceptions_tsv.report_stale(stale)
    # In every mode, `rows` included, and on stderr: this is the one failure
    # the marker mechanism can have, and stderr is what keeps it out of the
    # worklist `survey.py` counts. #446.
    for lineno, arg in marker_stale:
        print(f"  STALE   marker  L{lineno:<5} names {arg!r}, which is not a "
              f"token of its line", file=sys.stderr)
    if args.cmd == "scan":
        summary = " ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "clean"
        print(f"\n{stem}: {summary}"
              + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
        share = 100.0 * blind / total if total else 0.0
        print(f"{stem}: {blind} of this file's {total} unknown occurrences "
              f"({share:.1f}%) were not scored -- a digit or an odd mark "
              f"inside the token, which is detect_confused_glyphs.py's "
              f"finding, or a web address, which no reading recovers. A token "
              f"the dictionaries vouch for is not screened here at all, and "
              f"is not counted here either.")
        print(f"{stem}: profile built {meta.get('built', '?')} from "
              f"{meta.get('accepted-types', '?')} accepted token types"
              + (" (rebuilt just now)" if refreshed else ""))
    return 1 if found or stale else 0


if __name__ == "__main__":
    sys.exit(main())
