#!/usr/bin/env python3
"""Checks that `garble_tiles.py` says when it has tiled half a file (#345).

The default round skips more words than it tiles. On ONS_202 -- 46,294 words
-- it tiles 1,017 and skips 1,259 as `both OCRs agree` and 1,403 more as
`text layer garbled`. The agreement bucket is the one that should not exist:
on many scans pdfmd kept the PDF's own text layer rather than re-OCRing, so
the two "OCRs" are one document and agreeing with itself is no evidence at
all. Nothing in the printed stats line said so, and `candidates` returned 0
either way, so a pass could read the line, see a four-figure word count and a
four-figure tile count, and never learn it had covered under half the file.

`skip_verdict` is the judgement pulled out of `main` so it can be tested: a
stats dict and a tile count in, warning lines and an exit status out. The
status follows the BORN-DIGITAL precedent, where a non-zero return already
means "I did not do the work"; 3 is "I did part of it". Every bucket over the
tile count is named in a warning, but only `agreed` and `unplaced` set the
status: `text layer garbled` is the largest bucket on most scanned files, and
gating on it would make a non-zero status the ordinary outcome.

Both directions are pinned. ONS_202's real numbers warn about the agreement
bucket and exit non-zero; a file with a clean sweep (`agreed` 0, every bucket
under the tile count) stays silent and returns 0. The `foreign` bucket is
pinned as *not* a skip of this kind -- those lines already carry a
`script-ok`/`script-guess`/`script-deferred` marker, so someone has read
them, and counting them would fail a file that is in good order.

`blind_counts` is the other half, and the same kind of thing: the arithmetic
behind the `# blind n of m` line that `rows` writes for `survey.py`, which is
what tells a measured 0 in a `screens.tsv` row from a file the round never
looked at. Its numerator is the gating buckets and its denominator adds only
the tiles, so the share is of what the screen screens rather than of the file.

The script imports `garble_tiles` for the functions and touches nothing else:
no `jons/` file, no PDF, no text layer, no tesseract, no second encoding.
PyMuPDF is optional at import there, so a plain interpreter runs this:

    python3 tools/test_garble_tiles_skip.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import garble_tiles as gt                          # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def stats(**kw):
    """A stats dict in the shape `candidates` builds, with the counts given."""
    d = {"weak": [], "tokens": 0, "foreign": 0, "agreed": 0,
         "cspell": 0, "disagree": 0, "pdf garble": 0, "unplaced": 0}
    d.update(kw)
    return d


def main():
    # The share first: everything below is a judgement built on it, so a
    # wrong denominator here should fail as itself rather than as a
    # ZeroDivisionError three checks later.
    # `tokens` is set here only so that a denominator mistake fails as a wrong
    # share rather than as a ZeroDivisionError: it must not be in the sum.
    ck("the share is the agreement bucket over the opinionated words",
       round(gt.agree_share(stats(tokens=1000, agreed=30, disagree=50,
                                  **{"pdf garble": 20})), 3),
       0.3)
    ck("a round with no opinion about anything has no share",
       gt.agree_share(stats()), 0.0)
    ck("neither the tiles nor the file are in the denominator",
       gt.agree_share(stats(tokens=99999, agreed=1, disagree=1)), 0.5)
    ck("an already-marked foreign line is not in it either",
       gt.agree_share(stats(agreed=1, disagree=1, foreign=500)), 0.5)

    # ONS_202, measured: 46294 words; tiles 1017 (cspell 176, OCRs disagree
    # 984); skipped: both OCRs agree 1259, foreign script 321 (already
    # marked), text layer garbled 1403, unplaced 38.
    ons202 = stats(tokens=46294, cspell=176, disagree=984, agreed=1259,
                   foreign=321, **{"pdf garble": 1403}, unplaced=38)
    warn, code = gt.skip_verdict(ons202, 1017)

    ck("ONS_202 exits non-zero", code, gt.EXIT_SKIPPED_MOST)
    ck("and does not collide with the born-digital code",
       gt.EXIT_SKIPPED_MOST == gt.EXIT_BORN_DIGITAL, False)
    ck("it names the agreement count",
       sum("1259" in w for w in warn) > 0, True)
    ck("and the flags that recover those words",
       sum("--agreed --only-spell" in w for w in warn) > 0, True)
    ck("it names the larger `pdf garble` bucket too",
       sum("pdf garble" in w and "1403" in w for w in warn) > 0, True)
    ck("and ONS_202 would still exit non-zero on `agreed` alone",
       gt.skip_verdict(stats(tokens=46294, agreed=1259), 1017)[1],
       gt.EXIT_SKIPPED_MOST)
    ck("but not the already-marked foreign-script words",
       sum("321" in w or "foreign" in w for w in warn), 0)

    # A file with more already-marked foreign-script words than tiles is in
    # good order, not in trouble: the marker is the record that someone read
    # the line. Counting that bucket would fail the files most worked on.
    warn, code = gt.skip_verdict(stats(tokens=900, foreign=500), 10)
    ck("a big already-marked foreign bucket says nothing", warn, [])
    ck("and does not fail the round", code, 0)

    # OP_004's shape: everything it could look at, it looked at.
    clean = stats(tokens=550, cspell=4, disagree=8, agreed=0, foreign=0,
                  **{"pdf garble": 1}, unplaced=0)
    warn, code = gt.skip_verdict(clean, 12)
    ck("a clean sweep says nothing", warn, [])
    ck("and returns 0", code, 0)

    # One word skipped as agreed is still a word nobody looked at, and the
    # flag that recovers it is worth printing -- but one word is not half a
    # file, so it is a warning and not a status.
    warn, code = gt.skip_verdict(stats(agreed=1), 400)
    ck("a single agreed skip warns", len(warn), 1)
    ck("without failing the round", code, 0)

    # The threshold is strictly `more than`: a bucket that merely equals the
    # tile count has not outweighed it.
    ck("a bucket equal to the tiles does not fail",
       gt.skip_verdict(stats(agreed=40), 40)[1], 0)
    ck("one word more does",
       gt.skip_verdict(stats(agreed=41), 40)[1], gt.EXIT_SKIPPED_MOST)

    # `text layer garbled` is warned about and never gates. It is the largest
    # bucket on most scanned files, so gating on it would make a non-zero
    # status the ordinary outcome; and what it measures -- how often the text
    # layer rather than the Markdown is the garbled one -- has not been sized.
    warn, code = gt.skip_verdict(stats(**{"pdf garble": 400}), 10)
    ck("a text-layer-garbled bucket over the tiles is named",
       sum("pdf garble" in w and "400" in w for w in warn), 1)
    ck("but does not set the status", code, 0)
    ck("and it does not mask a gating bucket beside it",
       gt.skip_verdict(stats(agreed=11, **{"pdf garble": 400}), 10)[1],
       gt.EXIT_SKIPPED_MOST)

    # A file that tiled nothing at all: every bucket outweighs zero tiles,
    # and this is the case a pass most needs to hear about.
    warn, code = gt.skip_verdict(stats(unplaced=3), 0)
    ck("nothing tiled and something skipped fails", code, gt.EXIT_SKIPPED_MOST)
    ck("and nothing skipped either does not",
       gt.skip_verdict(stats(), 0)[1], 0)

    # --- the second round, and who should run it ---------------------------
    #
    # The warning used to recommend `--agreed --only-spell` whenever anything
    # was skipped as agreed, which is most scanned files -- and on most of
    # them the flags destroy more tiles than they find, because `--only-spell`
    # discards the bare disagreements that are the whole of what the round
    # found there. The agreement share is what tells the two apart.
    # Under `--agreed` the bucket is empty by construction -- those words are
    # tiled, not skipped -- so nothing recommends a round already being run.
    # (The `pdf garble` bucket still warns on its own account here -- that is
    # a different sentence about a different thing, so the check is that
    # nothing says anything about the agreement bucket, not that nothing is
    # said at all.)
    ck("the second round does not recommend itself",
       [w for w in gt.skip_verdict(stats(agreed=0, disagree=900,
                                         **{"pdf garble": 900}), 50)[0]
        if "agree" in w or "--agreed" in w], [])

    hi = stats(agreed=1469, disagree=40, **{"pdf garble": 163}, unplaced=2)
    lo = stats(agreed=4, disagree=146, **{"pdf garble": 166}, unplaced=6)
    ck("over the share it says to run the second round",
       sum("Run `--agreed --only-spell`" in w for w in gt.skip_verdict(hi, 46)[0]), 1)
    ck("under it, it says the opposite",
       sum("would cost this file more than it recovers" in w
           for w in gt.skip_verdict(lo, 142)[0]), 1)
    ck("and never both at once",
       sum("Run `--agreed --only-spell`" in w for w in gt.skip_verdict(lo, 142)[0]), 0)
    ck("the count is reported either way",
       sum("4 non-word(s) skipped" in w for w in gt.skip_verdict(lo, 142)[0]), 1)
    # ONS_202's measured numbers put it over the threshold, which is the
    # answer the issue's own figures imply: 1259 agreed against 984 bare
    # disagreements is a file whose text layer is not a second reading.
    ck("ONS_202 is told to run the second round",
       sum("Run `--agreed --only-spell`" in w
           for w in gt.skip_verdict(ons202, 1017)[0]), 1)
    # The threshold is a floor, not a midpoint.
    at = stats(agreed=30, disagree=70)
    ck("exactly at the share recommends",
       round(gt.agree_share(at), 2) == gt.SECOND_ROUND_SHARE
       and sum("Run `--agreed" in w for w in gt.skip_verdict(at, 5)[0]), 1)
    ck("a hair under does not",
       sum("Run `--agreed" in w
           for w in gt.skip_verdict(stats(agreed=29, disagree=71), 5)[0]), 0)

    # --- the `# blind n of m` line `rows` writes for survey.py -------------
    #
    # A `screens.tsv` row is read through this arithmetic, so a wrong number
    # here does not look like a bug, it looks like a measurement.
    ck("ONS_202's blind count is its gating buckets",
       gt.blind_counts(ons202, 1017), (1259 + 38, 1259 + 38 + 1017))
    ck("the text layer's own garble is not blindness",
       gt.blind_counts(stats(agreed=5, **{"pdf garble": 4000}), 10), (5, 15))
    ck("nor is an already-marked foreign-script line",
       gt.blind_counts(stats(agreed=5, foreign=4000), 10), (5, 15))
    ck("the denominator is what the screen screens, not the file",
       gt.blind_counts(stats(tokens=46294, agreed=3), 7), (3, 10))
    ck("a round that tiled nothing and saw nothing claims nothing",
       gt.blind_counts(stats(), 0), (0, 0))
    ck("and a round that tiled everything it saw is 0 of n",
       gt.blind_counts(stats(), 40), (0, 40))
    # survey.py's `blind_share` guards the zero denominator itself
    # (`n / total if total else 0.0`), so 0 of 0 is safe to write.

    # --- the stats line names its units (#379) -----------------------------
    #
    # The headline counts span-shaped tiles; the parenthetical counts words.
    # On 194 of 201 tiled files the two did not reconcile, and on 48 the
    # parenthetical was larger than its headline -- arithmetic nonsense that
    # invites a reader to conclude the counts are unreliable rather than that
    # the units differ. The fix names the suspect population, and its buckets
    # sum to it.
    line = gt.stats_line("ONS_202", ons202, 1017)
    ck("the tile count is named as spans", "tiles 1017 from" in line, True)
    ck("the suspect words are named",
       "from 1160 suspect words" in line, True)          # 176 + 984
    ck("and the parenthetical sums to them",
       "(cspell 176, OCRs disagree 984)" in line, True)
    ck("the text layer stays a skip in the default round",
       "skipped: both OCRs agree 1259, foreign script 321 (already marked), "
       "text layer garbled 1403, unplaced 38" in line, True)

    # `--layer-garble` tiles those words instead of skipping them, so they
    # belong in the suspect population and out of the skip list. Reported in
    # both places, the headline could exceed the population it says it came
    # from -- #379's defect one flag away.
    lay = gt.stats_line("ONS_202", ons202, 1751, layer_garble=True)
    ck("layer-garble words join the suspect population",
       "from 2563 suspect words" in lay, True)           # 176 + 984 + 1403
    ck("and leave the skip list",
       "text layer garbled" in lay.split("skipped:", 1)[1], False)
    ck("the tesseract pages still ride at the end",
       gt.stats_line("X", stats(weak=[4, 9]), 0).endswith(
           "tesseract boxes on p4,9"), True)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
