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

With no argument it reads `$ONS_SWEEP_DIR/sweep.tsv`. Sweeps live outside the
repo, beside the other large working sets, because they outlive a session and
nothing in them belongs in git.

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

PAT = re.compile(r"(\d+) words; tiles (\d+) \(cspell (\d+), OCRs disagree (\d+)\); skipped: "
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


def main(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))
    print(collections.Counter(r["status"] for r in rows))
    tot, fires, n, nofire = collections.Counter(), collections.Counter(), 0, []
    for r in rows:
        m = PAT.search(r["line"] or "")
        if not m:
            continue
        d = dict(zip(KEYS, map(int, m.groups())))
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


if __name__ == "__main__":
    arg = pathlib.Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else SWEEP_DIR
    tsv = arg if arg.suffix == ".tsv" else arg / "sweep.tsv"
    if not tsv.exists():
        sys.exit(f"no sweep at {tsv}\nset ONS_SWEEP_DIR or pass the path")
    sys.exit(main(tsv))
