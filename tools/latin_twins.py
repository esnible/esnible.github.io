#!/usr/bin/env python3
"""Find a transliteration the OCR Latinised, by matching it against the ones
it did not.

An article that transliterates Sogdian prints Greek letters and carons --
`γwβ`, `kšβ'n'k`, `m'stč` -- and `pdfmd` writes down the Latin letters they
look like, so the Markdown carries `ywP`, `ksP'n'k`, `m'stc` instead. The
damage leaves a plausible-looking word behind, which is why no screen in
`docs/screens.tsv` reports it: on ONS_175 the five marker-reading screens
counted 679 findings before and after the last eleven spans were repaired.

What gives it away is that the damage is rarely total. The same word usually
survives correctly somewhere else in the same file, and those survivors are a
dictionary of exactly the words the damaged ones should have been. So: expand
every Greek-bearing token back through the lookalike mapping, and ask whether
an expansion is also a word in that file. If it is, and it carries no Greek of
its own, it is the same word with the damage still in it.

    tools/latin_twins.py ONS_176
    tools/latin_twins.py --all
    tools/latin_twins.py ONS_183 --seed ONS_175 --seed ONS_176

Needs no PDF, no scan and no network: it reads one Markdown file and compares
it with itself.

## What a hit is, and is not

A hit is a strong claim -- the file contains both spellings of one word -- but
it is still a claim about *spelling*, not a reading. It does not say which
Greek letter belongs where, and for one of the letters that matters:

    page    γ        β          δ        š       č
    OCR     y Y      p P B      S 5      S s     c e ó

`S` is delta as often as it is s-caron (`twk'spδ'k`, `smyδn`, `hwδ'δ` against
`kšβ'n'k`, `'wnš`). When a Latinised token expands to two different survivors,
both are printed and the page decides. Repair still goes back under a
`script-ok` carrying `page=` and `rect=` (#450), read off a render.

A hit whose damaged spelling still carries some Greek of its own is printed
as `(part-repaired)`: that is a token somebody began to repair and did not
finish, which `docs/running-a-pass.md` treats as its own defect, because a
half-done class leaves a file the next pass cannot read. The corpus has none
today, which is a measurement and not an assumption.

Two things it deliberately does not flag. An **Aramaic ideogram** -- `MR'Y`,
`MRYn`, `MLK'` -- is printed in Latin capitals on purpose; an all-capital
token is never a hit. And a **real word** that happens to look Latinised, like
ONS_175's `Skān [Salān?]`, cannot be a hit either, because a hit requires a
Greek-bearing twin in the same file and `Skān` has none.

## Where it is blind, which is most of the corpus

It needs a seed. In a file where *every* transliteration was Latinised there is
no survivor to match against and it reports nothing -- not "clean", nothing.
Of the 60 `jons/` files that mention Sogdian, 48 carry fewer than three
correctly-set forms; ONS_177, ONS_179, ONS_182 and ONS_183 are visibly damaged
and in that position (ONS_183 md 293 reads `ê'cnk ywpw c'cnk ywPw`, with no γ
or β anywhere in the file).

`--seed` is the answer to that: the vocabulary is small and shared across these
articles, so a file that has been read can lend its survivors to one that has
not. A seeded hit is a weaker claim than a self-matched one -- the lending file
is a different article, and two articles can spell a name differently -- so the
two are counted and printed apart. Issue #456 tracks the hunt.
"""
import argparse
import collections
import itertools
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

EXIT_FINDINGS = 1
EXIT_CANNOT = 2

# What the page prints -> what pdfmd writes in its place. Ordered by how often
# each shape turned up over ONS_175's fifty spans, which is the only file this
# has been measured on.
# Each entry begins with the letter itself: the OCR damaged most of a token's
# Greek but not always all of it, so an expansion has to be able to leave a
# letter standing. That is what makes a half-repaired token findable.
LOOK = {
    "\u03b3": "\u03b3yY",        # gamma
    "\u03b2": "\u03b2pPB",       # beta
    "\u03b4": "\u03b4S5s",       # delta
    "\u0161": "\u0161Ss",        # s with caron
    "\u010d": "\u010dce\u00f3",  # c with caron
}
GREEK = re.compile("[" + "".join(LOOK) + "]")
COMMENT = re.compile(r"<!--.*?-->", re.S)
# An ideogram is set in Latin capitals on purpose. Apostrophes, brackets and
# the kramdown backslashes that escape them are part of the convention.
IDEOGRAM = re.compile(r"^[A-Z'\u2019\[\]\\()]+$")
EDGE = "*_`,.()[]{}:;?!\"\u201c\u201d\u2018\u2019"
MIN_LEN = 3
# A token of n Greek letters has up to 3**n spellings. Past this it is not a
# transliteration but a line of them run together, and expanding it buys
# nothing; ONS_175's longest real token, `γwβ''γwrpt`, has four.
MAX_GREEK = 8


def latinise(token):
    """Every way the OCR could have spelled `token` with Latin lookalikes.

    The undamaged spelling is one of them -- every letter can stay as it is --
    and the caller drops it. Leaving that to one place keeps the mapping the
    only thing this function knows.
    """
    if sum(1 for c in token if c in LOOK) > MAX_GREEK:
        return
    for combo in itertools.product(*(LOOK.get(c, c) for c in token)):
        yield "".join(combo)


def vocabulary(text):
    """Every word in `text`, mapped to the lines it appears on.

    Comments go first. A marker is a verdict *about* a line and must not be
    read as part of it -- a `script-ok` whose reason quotes the garble it
    replaced would otherwise re-report that garble for ever.
    """
    out = collections.defaultdict(set)
    for n, line in enumerate(COMMENT.sub(" ", text).split("\n"), 1):
        for raw in line.split():
            word = raw.strip(EDGE)
            if word:
                out[word].add(n)
    return out


def survivors(vocab):
    """The correctly-set transliterations in a vocabulary: this file's seed."""
    return {w for w in vocab if len(w) >= MIN_LEN and GREEK.search(w)}


def twins(vocab, seed):
    """`seed`'s words that `vocab` also holds a damaged spelling of.

    Returns `(whole, part)`, each `{damaged: {correct, ...}}`. A damaged
    spelling that still carries some Greek of its own goes in `part`: that is a
    token whose repair was begun and not finished, which is its own defect --
    `docs/running-a-pass.md` is emphatic that a half-repaired class leaves a
    file the next pass cannot read -- and it is reported apart because the
    reading it needs is smaller.
    """
    whole, part = collections.defaultdict(set), collections.defaultdict(set)
    for good in seed:
        for cand in latinise(good):
            if cand == good or cand not in vocab:
                continue
            if IDEOGRAM.match(cand):
                continue      # Latin capitals on purpose; see the module docstring
            (part if GREEK.search(cand) else whole)[cand].add(good)
    return whole, part


def scan(text, lent=frozenset()):
    """One file's hits: self-matched first, then any the lent seed adds.

    A word already matched against this file's own survivors is not reported
    again from the lent seed, so the two counts never double-count a site.
    """
    vocab = vocabulary(text)
    seed = survivors(vocab)
    own, part = twins(vocab, seed)
    lent_whole, _lent_part = twins(vocab, lent)
    borrowed = {k: v for k, v in lent_whole.items() if k not in own}
    return vocab, seed, own, part, borrowed


def rows(vocab, hits):
    """`hits` as printable rows, in the order a reader meets them in the file."""
    return [(min(vocab[bad]), bad, sorted(good), sorted(vocab[bad]))
            for bad, good in sorted(hits.items())]


def report(stem, vocab, seed, own, part, borrowed, verbose):
    """Print one file's hits. Returns the number of line-sites found.

    A file with no hit and no seed is the blind case, not a clean one, so
    `--verbose` says which of the two it is rather than leaving silence to
    stand for both.
    """
    sites = 0
    for label, hits in (("", own), (" (part-repaired)", part),
                        (" (seeded)", borrowed)):
        for _first, bad, good, lines in sorted(rows(vocab, hits)):
            sites += len(lines)
            where = ", ".join(f"md{n}" for n in lines)
            print(f"{stem}\t{bad} -> {'/'.join(good)}{label}\t{where}")
    if verbose and not sites:
        print(f"# {stem}: no twin; {len(seed)} correctly-set form(s) to match "
              f"against", file=sys.stderr)
    return sites


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", nargs="*", help="a corpus stem, e.g. ONS_176")
    ap.add_argument("--all", action="store_true", help="every file in jons/")
    ap.add_argument("--seed", action="append", default=[], metavar="STEM",
                    help="lend this file's correctly-set forms to the others; "
                         "repeatable")
    ap.add_argument("--verbose", action="store_true",
                    help="say, for a file with no hit, how big a seed it had")
    args = ap.parse_args(argv)
    if not args.stem and not args.all:
        ap.error("name a stem, or pass --all")

    import mdpath
    if args.all:
        paths = sorted(mdpath.md_dir().glob("*.md"))
    else:
        paths = [mdpath.resolve(s) for s in args.stem]

    lent = set()
    for s in args.seed:
        try:
            lent |= survivors(vocabulary(mdpath.resolve(s).read_text(encoding="utf-8")))
        except OSError as exc:
            print(f"# cannot read the seed {s}: {exc}", file=sys.stderr)
            return EXIT_CANNOT

    total = files = 0
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"# cannot read {path}: {exc}", file=sys.stderr)
            return EXIT_CANNOT
        vocab, seed, own, part, borrowed = scan(text, lent)
        n = report(path.stem, vocab, seed, own, part, borrowed, args.verbose)
        total += n
        files += bool(n)
    seeded = f", seed of {len(lent)} form(s)" if lent else ""
    # A site is one Latinised token on one line: two different Latinisations of
    # the same word on one line are two sites, because each is its own repair.
    print(f"# {total} line-site(s) in {files} of {len(paths)} file(s){seeded}")
    return EXIT_FINDINGS if total else 0


if __name__ == "__main__":
    sys.exit(main())
