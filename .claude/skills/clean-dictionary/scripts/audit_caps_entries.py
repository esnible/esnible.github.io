#!/usr/bin/env python3
"""Audit the all-capitals entries of the project word lists for legend garble.

A word list is an allowlist, and the pass that maintains it is the pass that
*fixes letters*. So a legend that pass could not read is a plausible thing for
it to have added as vocabulary -- and once it is in, every screen that decides
by looking a word up goes blind to it, corpus-wide, forever. That is the defect
this screen is for (#305), and it has one shape above all others: a Greek
legend whose capitals an extraction read as their Latin lookalikes -- A for
Lambda and Delta, Z and C for Sigma, W and Q for Omega, F for Gamma. The
result is pronounceable, passes for a word, and so was added as one.

    audit_caps_entries.py inventory          # the whole population, with counts
    audit_caps_entries.py screen             # candidates still without a verdict
    audit_caps_entries.py read ENTRY [...]   # the occurrences, for the eye read
    audit_caps_entries.py unmask             # what a removal left for a repair pass
    audit_caps_entries.py rows STEM          # survey.py's `unmasked` row, one file

This screen reads the word lists and the Markdown and nothing else, so it
costs nothing to run. `read --fonts` is the one command that opens a PDF, and
it is the one that settles verdicts; see "What decides a verdict" below.

Exit status: `screen` exits 1 while any candidate is unread or any verdict
contradicts the lists, 0 when the audit is settled, 2 when it could not reach
its inputs (#300's convention -- a zero has to mean "measured").

## The population, and why it is not the candidate list

All-capitals alphabetic entries of CAPS_MIN letters or more. Lower-case
entries are out because the defect is a *legend*, and a legend is set in
capitals; the shortest are out because three letters carry no evidence.

Five branches make a candidate of one, and the last is the one that earns its
keep:

    SUFFIX   the entry ends in a Greek case ending written in Latin capitals
             -- the genitive -OY/-OU, the nominative -OC/-OZ/-OS, -HC, -WC,
             -WN. Morphology, not a threshold.
    GREEK    an occurrence has Greek codepoints within GAP characters. The
             strongest branch there is: a legend half-converted leaves the
             Greek that survived sitting beside the Latin that did not.
    PAIR     an occurrence has a second SUFFIX-shaped token within GAP
             characters. One such token is a word; two together are a legend.
    SHAPE    the entry is drawn *only* from the Latin capitals that are also
             Greek capital shapes, so an extraction reading Greek could have
             produced it and nothing else needs to be true. 39 entries, which
             is what makes it affordable: as a test on a *line* this shape is
             unusable, and as a test on a word-list entry it is one read each.
    SECTION  the entry shares a `#` section of a word list with a candidate of
             the three evidence branches -- not with a SHAPE candidate; see
             `candidates()`.

SECTION is not a shape test at all, and it is in because of how these entries
are *written*: a pass works one issue, and adds that issue's unreadable tokens
together, in one run, so they land in one section of one list. Reading the
section is therefore how a legend's other half is found -- and measured here,
it is worth more than every shape branch together. The four own-shape branches
reach 84 entries; SECTION adds 89, and 6 of the first audit's 23 removals are
among the 89, reachable by no shape test at all because the extraction had
mangled them past the point where they still look Greek: a titulature word the
coin's own trident cut in half, two pieces of one article's legends, a
nominative that lost its first three letters, a Latin legend word.

## What decides a verdict, which is a question about fonts and not letters

The tempting test is the letters: a spelling that preserves the Greek word's
*sound* (D for Delta, G for Gamma, L for Lambda, R for Rho, U for Upsilon, a
PH/TH/CH digraph) cannot have come from an extraction that reads *shapes*, so
it must be somebody typing Latin on purpose. It is a good instinct and it is
not safe, because a third mechanism produces sound-preserving Latin from Greek
with no human in the loop: **a symbol-encoded font.** Text set in one extracts
as the Latin letters its encoding happens to sit on -- `BASILEWS SWTHROS` is
not a transliteration, it is Sigma-Omega-Tau-Eta-Rho-Omicron-Sigma with the
font's own map applied, and it decodes mechanically (SYMBOL_GREEK below).

So the evidence that settles a verdict is the span's font and the page it sits
on, which is what `read --fonts` prints for every occurrence at once:

  1. **A symbol-encoded span** -- the Latin letters are an encoding of Greek.
     Decode them; no render, no judgment, and the entry turns out to have been
     masking text that was never unreadable at all.
  2. **A Latin text font, on a page carrying no image** -- the page is typeset
     text, so the letters are the author's own typing. Numismatists write a
     Greek legend in Latin capitals as a matter of course, reaching for Greek
     only where the shape has no Latin twin, and the giveaway is one span
     mixing the two. The Markdown is faithful: keep the entry, change nothing.
  3. **A page that is one full-page image** -- what we hold is a reading of a
     picture, and the font says nothing at all about what is printed on it.
     Greek surviving inside the same legend says the page prints Greek
     (garble); prose discussing the token *as letters* -- "the L becoming an
     I", "the sixth letter could be a G", "abbreviated to" -- says the author
     rendered the letterforms (keep). With neither, the page itself is needed,
     and the verdict is `deferred` until somebody opens it.

## The verdicts, in `docs/dictionary-entries.tsv`

A screen holds no state, so a candidate read and cleared comes back on every
later run. The table is where a verdict is recorded once, on `exceptions.tsv`'s
model, and the same four properties hold: it is keyed by the entry, it has a
vocabulary rather than a flat ignore, a row the lists contradict is reported,
and it never lowers a count.

    garble     lookalike garble. Entry removed; its occurrences need a reading.
    fragment   not a word at all -- a piece of one, split off at punctuation.
               Entry removed.
    stale      the lists carry it and the corpus no longer does, so it masks
               nothing today and would mask the same garble tomorrow. Entry
               removed, and no repair follows. The cheapest removals in an
               audit, and the proof of the defect: a repair pass fixed the
               text and left the vocabulary behind.
    printed    the source really prints these Latin letters. Entry **kept**.
               A removal here is worse than leaving the garble: it invites the
               next pass to "correct" what the page shows.
    split      printed in one file and garble in another. Entry **kept**, and
               the garble side is not the dictionary's to fix -- it belongs to
               the screens that read shapes rather than look words up.
    deferred   needs the page. Entry kept, and the row names the page.
    cleared    not a legend at all. Entry kept.

`split` is the verdict worth understanding before running this. It is why no
delete-or-keep decision on an entry can be right for every occurrence, and why
a spelling-config gate on a lookalike screen has to be measured branch by
branch rather than applied whole.

## Why a removal needs a row in `docs/screens.tsv`

A removal is only half the repair. The entry goes, and the occurrences it was
hiding are still garble -- they are merely *visible* garble now, to a spelling
checker nobody re-runs on a file that has already had its letter pass. So the
audit's own worklist cannot be the register: `unmask` answers a question only
somebody already auditing the word lists would think to ask.

`rows STEM` is the half that makes the work findable, and the precedent is the
one `survey.py`'s own `sections` comment states: *a screen nobody has a row for
is a screen nobody runs.* It emits one line per occurrence of a removed entry
in one file, so the count arrives in `survey.py show --file STEM` beside every
other screen's, and falls to zero as the readings are made. No PDF, no second
encoding -- the whole corpus re-measures in seconds.

It exits **2** rather than printing nothing when the verdict table is missing
or the word lists are unreachable, for #300's reason: without the table it
cannot tell a removed entry from one that was never there, and a 0 written
then would be a clean row on an unmeasured file.

A `split` entry's garble side is deliberately *not* counted here. Those
occurrences are still masked, correctly, and the screens that read shapes
rather than words are what report them -- counting them in this row would
claim a repair the word lists cannot deliver.
"""
import argparse
import collections
import csv
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "shared"))
from mupdf_quiet import quiet            # noqa: E402 -- after the path insert
TABLE = ROOT / "docs" / "dictionary-entries.tsv"
# Both cwd-relative, for `shared/mdpath.py`'s reason: an audit is rehearsed by
# copying the lists and the Markdown somewhere else and running it there.
LISTS = "dictionaries"
JONS = "jons"

CAPS_MIN = 4
ENTRY_RE = re.compile(r"^[A-Z]{%d,}$" % CAPS_MIN)
# A token, not a substring: an entry is masking a word, and `ISCH` inside
# `DISCHARGE` is not that word.
TOKEN_RE = re.compile(r"(?<![A-Za-z])[A-Z]{%d,}(?![A-Za-z])" % CAPS_MIN)
# The Greek case endings as an extraction writes them in Latin capitals: the
# genitive -OY and the nominative -OC, with the spellings the other two
# mechanisms produce for the same endings beside them -- -OU and -OS from a
# symbol-encoded font or an author transliterating, -OV where an extraction
# read the Upsilon as a V. Every ending here is attested in this population;
# add one when it turns up, rather than enumerating the paradigm.
#
# -OV brings the one false-positive class any of these has: it is also the
# commonest Russian surname ending, and the lists hold a scholarly
# bibliography. 11 candidates, all of them in two sections, and that is a
# class worth naming rather than a number worth tuning -- a name read and
# cleared costs one row in the table and never comes back.
SUFFIX_RE = re.compile(r"(OY|OU|OV|OC|OZ|OS|HC|HS|WC|WS|WN|QN|QC|EC|EI)$")
# Roman numerals are drawn from these letters by construction, and a plate or
# volume number is never a legend. Out by what they are, not by precision.
ROMAN_RE = re.compile(r"^M*(CM|CD|D?C{0,4})(XC|XL|L?X{0,4})(IX|IV|V?I{0,4})$")
GREEK_CP_RE = re.compile("[\\u0370-\\u03ff\\u1f00-\\u1fff]")
# `INLINE_GAP`'s value and `INLINE_GAP`'s reason: two pieces of one legend,
# printed inside a paragraph, are rarely further apart than this.
GAP = 60
CONTEXT = 110
# The Latin capitals that are also Greek capital *shapes*, a narrower set than
# the ones a Greek capital can be read as: `detect_script_garble.py`'s
# `GREEK_SET`, shared with it deliberately so that the screen reading lines and
# the screen reading entries agree about what a lookalike is.
SHAPE_SET = frozenset("AEHIKMNOPTXYZ")

# The Adobe Symbol encoding, Latin capital to Greek capital. A span in such a
# font extracts as the left-hand letters and *means* the right-hand ones, so
# this is a decoder and not a guess: verified here against seven legends whose
# decode is ordinary Greek titulature, in two files.
SYMBOL_GREEK = {
    "A": "Α", "B": "Β", "C": "Χ", "D": "Δ", "E": "Ε", "F": "Φ", "G": "Γ",
    "H": "Η", "I": "Ι", "K": "Κ", "L": "Λ", "M": "Μ", "N": "Ν", "O": "Ο",
    "P": "Π", "Q": "Θ", "R": "Ρ", "S": "Σ", "T": "Τ", "U": "Υ", "V": "ς",
    "W": "Ω", "X": "Ξ", "Y": "Ψ", "Z": "Ζ",
}
VERDICTS = ("garble", "fragment", "stale", "printed", "split", "deferred",
            "cleared")
# Which verdicts expect the entry gone from the lists, and which expect it
# still there. A row that disagrees with the lists is a finding: either the
# removal was never made, or somebody removed what a verdict says to keep.
REMOVED = ("garble", "fragment", "stale")
FIELDS = ("entry", "verdict", "reading", "note")


# --- the lists ---------------------------------------------------------------

class Entry:
    """One all-capitals word-list entry, with where it sits and what uses it."""

    def __init__(self, word):
        self.word = word
        self.sites = []          # (path, line, section) per list it is in
        self.occurrences = []    # (md path, line, offset, text) per use

    @property
    def sections(self):
        return {section for _, _, section in self.sites}

    def branches(self):
        """Which candidate branches reach this entry (SECTION added later)."""
        found = set()
        if SUFFIX_RE.search(self.word) and not ROMAN_RE.match(self.word):
            found.add("SUFFIX")
        if set(self.word) <= SHAPE_SET and not ROMAN_RE.match(self.word):
            found.add("SHAPE")
        for _, _, offset, text in self.occurrences:
            near = text[max(0, offset - GAP):offset + len(self.word) + GAP]
            if GREEK_CP_RE.search(near):
                found.add("GREEK")
            if any(other != self.word and SUFFIX_RE.search(other)
                   and not ROMAN_RE.match(other)
                   for other in TOKEN_RE.findall(near)):
                found.add("PAIR")
        return found

    def files(self):
        return sorted({pathlib.Path(p).stem for p, _, _, _ in self.occurrences})


def read_lists():
    """Every all-capitals entry, by word. Sections are the `#` comment lines."""
    paths = sorted(pathlib.Path(LISTS).glob("*.txt"))
    if not paths:
        return None, None
    entries, sections = {}, collections.defaultdict(list)
    for path in paths:
        section = f"{path}:0"
        for number, line in enumerate(path.read_text(encoding="utf-8")
                                      .splitlines(), 1):
            word = line.strip()
            if word.startswith("#"):
                section = f"{path}:{number}"
                continue
            if not ENTRY_RE.match(word):
                continue
            entries.setdefault(word, Entry(word)).sites.append(
                (path, number, section))
            sections[section].append(word)
    return entries, sections


def read_corpus(entries):
    """Fill in each entry's occurrences. One pass over the Markdown."""
    paths = sorted(pathlib.Path(JONS).glob("*.md"))
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8")
                                      .splitlines(), 1):
            for match in TOKEN_RE.finditer(line):
                entry = entries.get(match.group(0))
                if entry is not None:
                    entry.occurrences.append(
                        (path, number, match.start(), line))
    return paths


def candidates(entries, sections):
    """{word: branches}. The four own-shape branches, then SECTION over three.

    SECTION deliberately does **not** expand over SHAPE. Its premise is that a
    legend's other half was written down in the same run, and that is a bet on
    the seed being a legend: a case ending, surviving Greek or a pair pays for
    the read, while a bare shape match is satisfied by ordinary vocabulary and
    only dilutes it. Measured, seeding SECTION from SHAPE as well takes the
    candidate list from 173 in 28 sections to 249 in 50, and the 76 it adds
    are the word lists' Chinese, Indic and Turkish names.
    """
    found = {w: b for w, b in ((w, e.branches()) for w, e in entries.items())
             if b}
    touched = {s for w in found if found[w] - {"SHAPE"}
               for s in entries[w].sections}
    for section in touched:
        for word in sections[section]:
            found.setdefault(word, set()).add("SECTION")
    return found, touched


# --- the verdict table -------------------------------------------------------

def read_table():
    """The verdicts, by entry. An absent table is an empty list, not an error."""
    if not TABLE.exists():
        return {}
    rows = {}
    with TABLE.open(encoding="utf-8") as handle:
        lines = [l for l in handle if not l.lstrip().startswith("#")]
    for raw in csv.DictReader(lines, fieldnames=FIELDS, delimiter="\t"):
        entry = (raw.get("entry") or "").strip()
        if not entry or entry == "entry":
            continue
        verdict = (raw.get("verdict") or "").strip()
        if verdict not in VERDICTS:
            sys.exit(f"{TABLE}: {entry} has verdict {verdict!r}; expected one "
                     f"of {', '.join(VERDICTS)}")
        if not (raw.get("note") or "").strip():
            sys.exit(f"{TABLE}: {entry} has no note. A verdict without its "
                     f"evidence cannot be re-checked, which is the whole "
                     f"point of recording it.")
        rows[entry] = {f: (raw.get(f) or "").strip() for f in FIELDS}
    return rows


# --- the PDF side, which is optional -----------------------------------------

def open_archive():
    """(pymupdf, archive dir), or (None, reason). The only PDF-reading part."""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError:
            return None, "PyMuPDF is not installed"
    quiet()   # its diagnostics belong on stderr, not in a row count (#316)
    archive = pathlib.Path(os.environ.get(
        "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
    ).expanduser()
    if not archive.is_dir():
        return None, f"no PDF archive at {archive} -- set ONS_ARCHIVE_DIR"
    return pymupdf, archive


def spans_for(pymupdf, archive, stem, word):
    """(page, font, image cover, text, decode) per span of `stem`'s PDF.

    `decode` is the Symbol reading where the font is symbol-encoded, and None
    otherwise -- the difference between "read this page" and "apply the table".
    """
    pdf = archive / f"{stem}.pdf"
    if not pdf.exists():
        return None
    out, cover = [], {}
    with pymupdf.open(pdf) as document:
        for number in range(document.page_count):
            try:
                blocks = document[number].get_text("dict")["blocks"]
            except Exception:                                # pragma: no cover
                continue
            for block in blocks:
                for line in block.get("lines", ()):
                    for span in line["spans"]:
                        if word in span["text"]:
                            font = span["font"]
                            decode = (symbol_decode(span["text"])
                                      if "Symbol" in font else None)
                            if number not in cover:
                                cover[number] = page_images(document[number])
                            out.append((number, font, cover[number],
                                        span["text"].strip(), decode))
    return out


def page_images(page):
    """Share of the page covered by images: 1.0 is a scan, 0.0 is typeset text.

    Asked of the *page* the token sits on, not of the file. Another screen
    classifies whole files and is the authority on what a source is, but
    neither of its answers is the question here: a born-digital issue can be
    half image-only plates, and an issue whose first pages are cover art reads
    as a scan however its text pages are set. What rule 2 needs to know is how
    the glyphs beside this one token got there.
    """
    area = abs(page.rect) or 1.0
    cover = 0.0
    for image in page.get_images(full=True):
        for rect in page.get_image_rects(image[0]):
            cover += abs(rect) / area
    return cover


def symbol_decode(text):
    """What a symbol-encoded span says, once its own encoding is applied."""
    return "".join(SYMBOL_GREEK.get(c, c) for c in text)


# --- commands ----------------------------------------------------------------

def load():
    """(entries, sections, candidate branches, touched sections, table)."""
    entries, sections = read_lists()
    if entries is None:
        print(f"no word lists in ./{LISTS} -- run this from the checkout, or "
              f"from a copy holding ./{LISTS} and ./{JONS}", file=sys.stderr)
        raise SystemExit(2)
    if not read_corpus(entries):
        print(f"no Markdown in ./{JONS} -- the occurrence counts would all be "
              f"zero, which is not a measurement", file=sys.stderr)
        raise SystemExit(2)
    found, touched = candidates(entries, sections)
    return entries, sections, found, touched, read_table()


def cmd_inventory(args):
    entries, _, found, touched, table = load()
    chosen = sorted(entries) if args.all else sorted(found)
    for word in chosen:
        entry = entries[word]
        row = table.get(word)
        branches = ",".join(sorted(found.get(word, ()))) or "-"
        verdict = row["verdict"] if row else "UNREAD"
        where = " ".join(f"{p}:{n}" for p, n, _ in entry.sites)
        print(f"{word:14s} {len(entry.occurrences):4d} occ "
              f"{len(entry.files()):3d} files  {branches:26s} "
              f"{verdict:9s} {where}")
    print(f"\n{len(entries)} entries of {CAPS_MIN}+ capitals, "
          f"{sum(1 for e in entries.values() if e.occurrences)} of them in use; "
          f"{len(found)} candidates in {len(touched)} sections")
    return 0


def cmd_screen(args):
    entries, _, found, touched, table = load()
    unread = sorted(w for w in found if w not in table)
    for word in unread:
        entry = entries[word]
        print(f"  UNREAD   {word:14s} {len(entry.occurrences):4d} occ  "
              f"{','.join(sorted(found[word]))}  {' '.join(entry.files()[:6])}")
    problems = 0
    for word, row in sorted(table.items()):
        here = word in entries
        if row["verdict"] in REMOVED and here:
            print(f"  PENDING  {word:14s} verdict {row['verdict']} and the "
                  f"lists still carry it: "
                  f"{' '.join(f'{p}:{n}' for p, n, _ in entries[word].sites)}")
            problems += 1
        elif row["verdict"] not in REMOVED and not here:
            print(f"  REMOVED  {word:14s} verdict {row['verdict']} says keep "
                  f"it and no list carries it")
            problems += 1
    print(f"\n{len(found)} candidates in {len(touched)} sections, "
          f"{len(table)} with a verdict, {len(unread)} unread, "
          f"{problems} contradicting the lists")
    return 1 if unread or problems else 0


def cmd_read(args):
    entries, _, found, _, table = load()
    pymupdf = archive = None
    if args.fonts:
        pymupdf, archive = open_archive()
        if pymupdf is None:
            print(f"-- no fonts, so rule 1 and rule 2 cannot be asked: "
                  f"{archive}", file=sys.stderr)
            archive = None
    for word in args.entries:
        entry = entries.get(word)
        row = table.get(word)
        print(f"=== {word}  "
              f"{','.join(sorted(found.get(word, ()))) or 'not a candidate'}"
              f"  {row['verdict'] + ': ' + row['note'] if row else 'UNREAD'}")
        if entry is None:
            # A removal. Its occurrences are still the thing a note has to be
            # re-checked against, so read them out of the Markdown anyway --
            # this is the command that answers "was that removal right?".
            print("  no list carries this entry")
            entry = Entry(word)
            read_corpus({word: entry})
        for path, number, _ in entry.sites:
            print(f"  list {path}:{number}")
        for path, number, offset, text in entry.occurrences:
            near = text[max(0, offset - CONTEXT):offset + len(word) + CONTEXT]
            print(f"  {pathlib.Path(path).stem}:{number}  ...{near.strip()}...")
        if pymupdf is not None:
            for stem in entry.files():
                spans = spans_for(pymupdf, archive, stem, word)
                if spans is None:
                    print(f"  {stem}: no PDF in the archive")
                    continue
                if not spans:
                    print(f"  {stem}: not in the PDF's own text")
                for page, font, cover, text, decode in spans:
                    print(f"  {stem} p{page} {font} images {cover:.2f}"
                          f"{'  DECODES ' + decode if decode else ''}"
                          f"  :: {text[:70]!r}")
    return 0


def cmd_unmask(args):
    """What the removals left behind: the occurrences a repair pass now owns.

    Derived, never stored. A list of locations written down at removal time is
    stale the moment somebody repairs one of them; this re-reads the Markdown,
    so it empties itself as the work is done.
    """
    entries, _, _, _, table = load()
    pending = collections.defaultdict(list)
    total = 0
    for word, row in sorted(table.items()):
        if row["verdict"] not in ("garble", "fragment"):
            continue
        if word in entries:
            continue                      # still masked; `screen` says so
        for path in sorted(pathlib.Path(JONS).glob("*.md")):
            for number, line in enumerate(path.read_text(encoding="utf-8")
                                          .splitlines(), 1):
                here = sum(1 for match in TOKEN_RE.finditer(line)
                           if match.group(0) == word)
                if here:
                    total += here
                    pending[path.stem].append(
                        (number, word, here, row["reading"]))
    for stem in sorted(pending):
        print(f"{stem}")
        for number, word, here, reading in sorted(pending[stem]):
            times = f" x{here}" if here > 1 else ""
            print(f"  {stem}:{number:<6d} {word}{times} -> {reading}")
    print(f"\n{total} occurrences in {len(pending)} files await a reading")
    return 1 if total else 0


def cmd_rows(args):
    """`survey.py`'s `unmasked` row for one file: a removal's leftover work.

    Reads the lists, the table and one Markdown file -- never the whole
    corpus, because `survey.py` calls this once per file.
    """
    table = read_table()
    if not table:
        print(f"no verdicts in {TABLE} -- without them a removed entry cannot "
              f"be told from one that was never in the lists, and a 0 here "
              f"would be a clean row on an unmeasured file", file=sys.stderr)
        return 2
    entries, _ = read_lists()
    if entries is None:
        print(f"no word lists in ./{LISTS} -- nothing to measure against",
              file=sys.stderr)
        return 2
    path = pathlib.Path(args.stem)
    if not path.exists() and "/" not in args.stem \
            and not args.stem.endswith(".md"):
        path = pathlib.Path(JONS) / f"{args.stem}.md"
    if not path.exists():
        print(f"no Markdown at {path}", file=sys.stderr)
        return 2
    wanted = {w: r for w, r in table.items()
              if r["verdict"] in ("garble", "fragment") and w not in entries}
    found = 0
    for number, line in enumerate(path.read_text(encoding="utf-8")
                                  .splitlines(), 1):
        for match in TOKEN_RE.finditer(line):
            row = wanted.get(match.group(0))
            if row is None:
                continue
            found += 1
            near = line[max(0, match.start() - CONTEXT):
                        match.end() + CONTEXT].strip()
            print(f"{path.stem}\tUNMASKED {match.group(0)} -> "
                  f"{row['reading']} line {number}\t{near}")
    return 1 if found else 0


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inventory", help="the population, with counts")
    p.add_argument("--all", action="store_true",
                   help="every entry, not only the candidates")
    p.set_defaults(func=cmd_inventory)

    p = sub.add_parser("screen", help="candidates without a verdict")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("read", help="the occurrences of one entry")
    p.add_argument("entries", nargs="+")
    p.add_argument("--fonts", action="store_true",
                   help="also report the font of each span in the source PDF, "
                        "and decode it where the font is symbol-encoded")
    p.set_defaults(func=cmd_read)

    p = sub.add_parser("unmask", help="occurrences a removal left for a repair")
    p.set_defaults(func=cmd_unmask)

    p = sub.add_parser("rows", help="survey.py's `unmasked` row for one file")
    p.add_argument("stem")
    p.set_defaults(func=cmd_rows)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
