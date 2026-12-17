#!/usr/bin/env python3
"""Tally a `garble_tiles.py candidates` sweep over the corpus.

A sweep is one `candidates` run per stem with its whole printed stats line and
its exit code kept, which is minutes of CPU and no page reads. This reads that
`sweep.tsv` back and answers the questions the line itself cannot: which skip
bucket actually fires the exit status, how much of the corpus each bucket
costs, and which files the round covered.

It writes nothing, and it reads nothing but the TSV it is pointed at -- in
particular it does not touch `docs/screens.tsv`, whose `tiles` row is still
unwritten and is not this script's business.

    tally_tiles_skip.py [SWEEP.tsv | SWEEP_DIR]
    tally_tiles_skip.py DEFAULT_SWEEP ALTERNATIVE_SWEEP     # compare mode

With no argument it reads `$ONS_SWEEP_DIR/sweep.tsv`. Sweeps live outside the
repo, beside the other large working sets, because they outlive a session and
nothing in them belongs in git.

Given two sweeps it compares them file by file instead: the same corpus run
with different flags, to answer whether a flag should become the default. The
answer is per file and the aggregate hides it -- `--agreed --only-spell` is
+38% of tiles corpus-wide while costing 161 of 201 files tiles and taking 23
of them to none at all -- so the comparison reports the gain and the loss
separately, and tests whether one number from the default round predicts which
files a flag helps.

**Argument order matters in compare mode**: the default round first. The share
that does the predicting is the agreement bucket's, and only the default
round's lines carry it -- under `--agreed` those words are not skipped, so
`both OCRs agree` reads 0 throughout and the share would be a constant. The
script checks for that and says so rather than printing a table of zeroes.

A stats line is parsed or the row is skipped, so born-digital stems -- which
`classify_source.py` declines, printing no stats line -- fall out of the
denominator by construction rather than by a special case. Their count is in
the status tally at the top.
"""
import collections
import csv
import os
import pathlib
import re
import sys

# #379 named the units: the headline counts tiles (spans) and says how many
# suspect words they came from. That count is not consumed here -- the buckets
# are -- so it is skipped, and the optional group keeps the sweeps taken
# before the wording changed parseable. `--layer-garble` moves the text-layer
# bucket into the parenthetical and is not a sweep this tool reads.
PAT = re.compile(r"(\d+) words; tiles (\d+)(?: from \d+ suspect words)? "
                 r"\(cspell (\d+), OCRs disagree (\d+)\); skipped: "
                 r"both OCRs agree (\d+), foreign script (\d+) \(already marked\), "
                 r"text layer garbled (\d+), unplaced (\d+)")
KEYS = ["words", "tiles", "cspell", "disagree", "agreed", "foreign", "pdf garble", "unplaced"]
# What `skip_verdict` warns about, and the narrower pair it gates on, as
# `garble_tiles.py` defines them. Kept in step with that script by hand: this
# is a reporting tool and importing a skill's script for two tuples would tie
# a sweep's reading to the checkout it is read on.
WARN = ("agreed", "pdf garble", "unplaced")
GATES = ("agreed", "unplaced")

SWEEP_DIR = pathlib.Path(
    os.environ.get("ONS_SWEEP_DIR", "~/personal/ons-sweeps/tiles-skip-20261213")
).expanduser()


def read(path):
    """A sweep's rows, and the parsed counts for those that have a stats line."""
    rows = list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))
    counts = {}
    for r in rows:
        m = PAT.search(r["line"] or "")
        if m:
            counts[r["stem"]] = dict(zip(KEYS, map(int, m.groups())))
    return rows, counts


def agree_share(d):
    """Of the words the two readings have an opinion about, the share they
    agree is a non-word. High means the text layer is not an independent
    second reading of the page but a copy of what the Markdown holds, so the
    agreement is one document read twice (see `fix-ocr/SKILL.md`)."""
    opinionated = d["agreed"] + d["disagree"] + d["pdf garble"]
    return d["agreed"] / opinionated if opinionated else 0.0


def compare(path_a, path_b):
    """Two sweeps of the same corpus, file by file. `path_a` is the default."""
    _, a = read(path_a)
    _, b = read(path_b)
    both = sorted(set(a) & set(b))
    if not both:
        sys.exit("the two sweeps share no file with a stats line")
    if not any(a[s]["agreed"] for s in both):
        sys.exit("the first sweep has no `both OCRs agree` counts at all, so it is\n"
                 "not the default round. Pass the default sweep first.")
    print(f"{len(both)} files in both sweeps"
          + (f" ({len(set(a) ^ set(b))} in only one, ignored)" if set(a) ^ set(b) else ""))

    ta, tb = (sum(x[s]["tiles"] for s in both) for x in (a, b))
    print(f"\ncorpus tiles: {ta} -> {tb}  ({100 * (tb - ta) / ta:+.0f}%)")
    up = [s for s in both if b[s]["tiles"] > a[s]["tiles"]]
    down = [s for s in both if b[s]["tiles"] < a[s]["tiles"]]
    blinded = [s for s in both if b[s]["tiles"] == 0 < a[s]["tiles"]]
    print(f"per file:     {len(up)} gain, {len(down)} lose, "
          f"{len(both) - len(up) - len(down)} unchanged")
    print(f"              {len(blinded)} go to no tiles at all from a non-zero round")
    if len(down) > len(up):
        print("\n  The aggregate and the per-file counts disagree in sign. Read the\n"
              "  per-file counts: a flag that adds tiles to a few very large files\n"
              "  and removes them from most others is not an improvement to apply\n"
              "  everywhere, whatever the corpus total does.")

    print("\nby the default round's agreement share:")
    print(f"  {'share':<10} {'files':>5} {'gain':>5} {'lose':>5} {'tiles':>8} {'->':>8}")
    for lo, hi in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, 1.01)):
        g = [s for s in both if lo <= agree_share(a[s]) < hi]
        if not g:
            continue
        gain = sum(b[s]["tiles"] > a[s]["tiles"] for s in g)
        print(f"  {f'{lo:.0%}-{hi:.0%}':<10} {len(g):>5} {gain:>5} {len(g) - gain:>5} "
              f"{sum(a[s]['tiles'] for s in g):>8} {sum(b[s]['tiles'] for s in g):>8}")

    # One threshold on that share, picking the alternative above it. The
    # ceiling is what picking the better of the two per file would give, which
    # no rule can beat and a good one nearly reaches.
    ceiling = sum(max(a[s]["tiles"], b[s]["tiles"]) for s in both)
    best = max(((t / 100,
                 sum((b if agree_share(a[s]) >= t / 100 else a)[s]["tiles"] for s in both),
                 sum((b[s]["tiles"] > a[s]["tiles"]) != (agree_share(a[s]) >= t / 100)
                     for s in both))
                for t in range(5, 100, 5)), key=lambda r: r[1])
    t, tiles, wrong = best
    print(f"\nbest single threshold on that share: >= {t:.0%}")
    print(f"  {'default everywhere':<26} {ta:>7} tiles")
    print(f"  {'alternative everywhere':<26} {tb:>7} tiles  ({len(blinded)} blinded)")
    print(f"  {'per file at the threshold':<26} {tiles:>7} tiles  "
          f"({wrong} on the wrong side, {100 * tiles / ceiling:.1f}% of the ceiling)")
    print(f"  {'ceiling (better of the two)':<26} {ceiling:>7} tiles")
    print(f"\n  {sum(agree_share(a[s]) >= t for s in both)} files would take the alternative, "
          f"{sum(agree_share(a[s]) < t for s in both)} the default.")
    for s in both:
        if (b[s]["tiles"] > a[s]["tiles"]) != (agree_share(a[s]) >= t):
            print(f"    on the wrong side: {s} (share {100 * agree_share(a[s]):.0f}%, "
                  f"tiles {a[s]['tiles']} -> {b[s]['tiles']})")

    print("\nlargest moves (default -> alternative):")
    for s in sorted(both, key=lambda s: -(b[s]["tiles"] - a[s]["tiles"]))[:6]:
        print(f"   {s:<9} {a[s]['tiles']:>5} -> {b[s]['tiles']:>5}  "
              f"(share {100 * agree_share(a[s]):>3.0f}%, {a[s]['words']:>6} words)")
    for s in sorted(both, key=lambda s: b[s]["tiles"] - a[s]["tiles"])[:6]:
        print(f"   {s:<9} {a[s]['tiles']:>5} -> {b[s]['tiles']:>5}  "
              f"(share {100 * agree_share(a[s]):>3.0f}%, {a[s]['words']:>6} words)")
    # Tiles are coverage, not value: each one is a word put in front of a
    # reader at image-token cost. This says which round to run on which file,
    # not that every tile it finds is worth the reading.
    return 0


def main(path):
    rows, counts = read(path)
    print(collections.Counter(r["status"] for r in rows))
    tot, fires, n, nofire = collections.Counter(), collections.Counter(), 0, []
    for r in rows:
        d = counts.get(r["stem"])
        if d is None:
            continue
        n += 1
        tot.update(d)
        over = [b for b in WARN if d[b] > d["tiles"]]
        fires.update(over)
        fires["(any gate)"] += any(b in GATES for b in over)
        fires["agreed>0 (warns)"] += bool(d["agreed"])
        if not any(b in GATES for b in over):
            nofire.append((r["stem"], d["tiles"], d["agreed"], d["pdf garble"], d["unplaced"]))
    # The `status` column is whatever the exit code meant on the day the sweep
    # ran; the gate has been recalibrated since (#345). Say so rather than let
    # the two tallies be read as a contradiction.
    gated = fires["(any gate)"]
    stale = sum(r["status"] == "SKIPPED-MOST" for r in rows)
    if stale != gated:
        print(f"\nnote: {stale} rows were recorded as SKIPPED-MOST, against {gated}\n"
              f"      that the current gate would fire on. The status column is the\n"
              f"      exit code as it was defined when the sweep ran; the figures\n"
              f"      below are recomputed from the counts in the stats line.")
    print(f"\n{n} files with a stats line")
    for b in ("(any gate)", *WARN, "agreed>0 (warns)"):
        print(f"  {b:<18} {fires[b]:>4}  ({100 * fires[b] / n:.0f}%)")
    print("\ncorpus totals:")
    for k in KEYS:
        print(f"  {k:<12} {tot[k]:>8}")
    print(f"\n{len(nofire)} files trip no gate (stem, tiles, agreed, pdf garble, unplaced):")
    for x in sorted(nofire, key=lambda t: -t[1]):
        print("  ", x)
    return 0


def resolve(arg):
    p = pathlib.Path(arg).expanduser()
    tsv = p if p.suffix == ".tsv" else p / "sweep.tsv"
    if not tsv.exists():
        sys.exit(f"no sweep at {tsv}\nset ONS_SWEEP_DIR or pass the path")
    return tsv


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) > 2:
        sys.exit(f"usage: {pathlib.Path(sys.argv[0]).name} [SWEEP] [ALTERNATIVE_SWEEP]")
    if len(args) == 2:
        sys.exit(compare(resolve(args[0]), resolve(args[1])))
    sys.exit(main(resolve(args[0] if args else SWEEP_DIR)))
