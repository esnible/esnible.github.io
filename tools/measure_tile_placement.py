#!/usr/bin/env python3
"""Does each tile `garble_tiles.py` cuts sit on the printed line it is labelled with?

This is the check that settled #448, kept because any later change to the
cutter needs the same question answered and nobody should have to re-derive the
way to ask it. It is **not** a `tools/test_*.py`: those run under a plain
interpreter with no PDF, no scan and no tesseract, and this needs all three
plus about a minute a file.

    ONS_ARCHIVE_DIR=... tools/measure_tile_placement.py ONS_163
    ONS_ARCHIVE_DIR=... tools/measure_tile_placement.py ONS_163 --manifest m.json
    ONS_ARCHIVE_DIR=... tools/measure_tile_placement.py ONS_175 --verbose

## Why an oracle rather than a look at the sheets

The fault #448 reports cannot be seen in the generator's own output and can
barely be seen by eye: a crop placed a line off its word does not look broken,
it looks like a legible tile of some other word. Four readers answered off such
sheets and two returned confident verdicts about words they had never seen. So
the check has to be a program, and the program has to get its answer from
somewhere the cutter has no say in.

`get_text(clip=box)` is not that somewhere. It works in PDF coordinates, so it
proves the box agrees with the *text layer* -- and a layer unregistered to its
own page image is the very condition the calibration exists for. It would pass
a tile whose pixels are a line away.

**The oracle here is the ink.** For each tile it takes the layer line's own
rows, maps them to the image with no calibration and no snap, slides them whole
pitches either way, reads each strip with tesseract, and scores it against the
layer's reading of that line. The offset that wins is where the ink for that
line actually is. It consults neither `calibration` nor `_snap` nor `place`, so
it can judge all three. Where no offset wins -- an unreadable line, a line of
numerals, a strip off the page -- the tile is counted as unsettled rather than
guessed at, which is the honest answer and not a verdict against the cutter.

Then the placement the cutter would emit, `nudge` from its own self-check
included, is compared with that: on its line if the two centres are within half
a pitch.

## Reading the result

    ONS_163: 568 tiles; 512 the ink settles
      on its line    509   (moved 1, ok 481, unverified 27)
      off its line     3   (ok 3)
      unsettled       56   (no line to go on 6, no offset won 50)

The second column is the measurement. The parenthetical is `garble_tiles`'
own verdict on the same tiles, so the two together say not just how often the
cutter is right but how often it knows: an `off its line` tile reported `ok` is
one the self-check passed and should not have, and those are the ones to read
in `--verbose`.

Measured this way when #448 was fixed, over the manifests of the letters pass
and each file's default round:

    file      settled   off its line, before   after
    ONS_163       512                    ~78%       3
    ONS_175       205                     ~30%      6
    ONS_176       141                     ~22%      3
    ONS_178       142                     ~38%      8

The "before" column is approximate because the pre-#448 module had no
`context_line`, `pitch` or `tile_rows` for the oracle to call, so it was
measured by replicating its three placement lines against the same ink; the
"after" column is this program's own output. All but one of the 20 remaining
are reported `unverified` by the cutter itself -- it says it cannot prove them
rather than passing them off.

The oracle does not depend on the cutter, so it is cached per file and
manifest under $ONS_TILE_ORACLE (default a directory in the system temp). A
re-run after a change to `garble_tiles.py` re-scores in seconds; `--rebuild`
discards the cache.

Exit status follows the house convention for a screen: 0 measured and every
settled tile on its line, 1 measured with findings, 2 could not measure.
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

EXIT_FINDINGS = 1
EXIT_CANNOT = 2
SPAN = 4            # pitches searched either way for the ink
WIN = 0.5           # a placement is on its line within this share of a pitch
CACHE = pathlib.Path(os.environ.get(
    "ONS_TILE_ORACLE", tempfile.gettempdir() + "/ons-tile-oracle"))


def _cands(stem, manifest):
    """The tiles to judge: a saved manifest, or the file's own default round."""
    if manifest:
        return json.loads(pathlib.Path(manifest).read_text())
    import garble_tiles as gt
    _scan, cands, _stats = gt.candidates(stem)
    out = []
    for i, c in enumerate(cands):
        keep = {k: c[k] for k in ("line", "md", "pdf", "page", "box", "mark")}
        out.append(dict(keep, id=f"t{i + 1}"))
    return out


def _oracle(args):
    """Where the ink puts each of these tiles' lines. No cutter involved."""
    stem, tiles = args
    import garble_tiles as gt
    scan = gt.Scan(stem)
    out = []
    for t in tiles:
        page = t["page"]
        got = scan.native(page)
        line = gt.context_line(scan, t)
        pitch = scan.pitch(page)
        rec = {"id": t["id"], "page": page, "pitch": round(pitch, 1)}
        if got is None or line is None or not pitch \
                or len(gt.fold(line[2])) < gt.VERIFY_MIN:
            out.append(dict(rec, want=None, why="no line to go on"))
            continue
        img, sx, sy, ox, oy, _dpi = got
        y0, y1 = (t["box"][1] - oy) * sy, (t["box"][3] - oy) * sy
        X0 = max(0, int((line[0] - ox) * sx))
        X1 = min(img.width, int(round((line[1] - ox) * sx)))
        scores = {}
        for k in range(-SPAN, SPAN + 1):
            a, b = int(y0 + k * pitch), int(y1 + k * pitch)
            if a < 0 or b > img.height or X1 - X0 < 8:
                continue
            scores[k] = gt.holds(gt.ocr_line(img.crop((X0, a, X1, b))), line[2]) or 0.0
        if not scores:
            out.append(dict(rec, want=None, why="off the page"))
            continue
        order = sorted(scores.items(), key=lambda kv: -kv[1])
        (k, best), second = order[0], (order[1][1] if len(order) > 1 else 0.0)
        if best < gt.VERIFY_HIT or best - second < gt.VERIFY_EDGE:
            out.append(dict(rec, want=None, why="no offset won"))
            continue
        out.append(dict(rec, want=round((y0 + y1) / 2 + k * pitch, 1), k=k,
                        best=round(best, 3)))
    return out


def _placed(args):
    """Where the cutter would emit each tile, its own self-check included."""
    stem, tiles = args
    import garble_tiles as gt
    scan = gt.Scan(stem)
    out = []
    for t in tiles:
        _im, verdict, nudge = gt.place(scan, t)
        rows = scan.tile_rows(t["page"], t["box"], t["mark"], nudge)
        out.append({"id": t["id"], "verdict": verdict,
                    "centre": None if rows is None else round(sum(rows) / 2, 1)})
    return out


def _run(fn, stem, tiles, jobs, chunk):
    parts = [(stem, tiles[i:i + chunk]) for i in range(0, len(tiles), chunk)]
    out = []
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for got in ex.map(fn, parts):
            out.extend(got)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", help="a corpus stem, e.g. ONS_163")
    ap.add_argument("--manifest", help="judge this manifest's tiles rather than\n"
                                       "the file's own default round")
    ap.add_argument("--verbose", action="store_true",
                    help="name every tile that is off its line")
    ap.add_argument("--rebuild", action="store_true", help="discard the cached oracle")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    args = ap.parse_args(argv)
    stem = pathlib.Path(args.stem).stem

    if not shutil.which("tesseract"):
        print("tesseract not on PATH (brew install tesseract): the oracle is an "
              "OCR of the ink and there is nothing to measure without it",
              file=sys.stderr)
        return EXIT_CANNOT
    import garble_tiles as gt
    if not (gt.PDF_DIR / f"{stem}.pdf").is_file():
        print(f"no scan for {stem}: {gt.PDF_DIR / (stem + '.pdf')}; "
              f"set ONS_ARCHIVE_DIR", file=sys.stderr)
        return EXIT_CANNOT

    tiles = _cands(stem, args.manifest)
    if not tiles:
        print(f"{stem}: no tiles to judge", file=sys.stderr)
        return EXIT_CANNOT

    key = hashlib.sha256(json.dumps(
        [[t["page"], t["box"], t["mark"]] for t in tiles],
        sort_keys=True).encode()).hexdigest()[:16]
    cached = CACHE / f"{stem}-{key}.json"
    if cached.is_file() and not args.rebuild:
        ink = json.loads(cached.read_text())
        print(f"oracle from {cached}", file=sys.stderr)
    else:
        print(f"reading the ink for {len(tiles)} tiles of {stem} "
              f"(cached afterwards at {cached})", file=sys.stderr)
        ink = _run(_oracle, stem, tiles, args.jobs, 8)
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(ink, indent=0))
    ink = {r["id"]: r for r in ink}

    cut = {r["id"]: r for r in _run(_placed, stem, tiles, args.jobs, 8)}

    on, off, unsettled = [], [], []
    for t in tiles:
        truth, mine = ink.get(t["id"], {}), cut.get(t["id"], {})
        if truth.get("want") is None or mine.get("centre") is None:
            unsettled.append((t, truth, mine))
        elif abs(mine["centre"] - truth["want"]) < WIN * truth["pitch"]:
            on.append((t, truth, mine))
        else:
            off.append((t, truth, mine))

    def by_verdict(rows):
        seen = {}
        for _t, _truth, mine in rows:
            seen[mine.get("verdict", "-")] = seen.get(mine.get("verdict", "-"), 0) + 1
        return ", ".join(f"{k} {v}" for k, v in sorted(seen.items()))

    print(f"{stem}: {len(tiles)} tiles; {len(on) + len(off)} the ink settles")
    print(f"  on its line  {len(on):>5}   ({by_verdict(on)})")
    print(f"  off its line {len(off):>5}   ({by_verdict(off)})")
    if unsettled:
        why = {}
        for _t, truth, _m in unsettled:
            why[truth.get("why", "-")] = why.get(truth.get("why", "-"), 0) + 1
        print(f"  unsettled    {len(unsettled):>5}   "
              f"({', '.join(f'{k} {v}' for k, v in sorted(why.items()))})")
    if off and args.verbose:
        print("  -- off its line, worst first")
        for t, truth, mine in sorted(
                off, key=lambda r: -abs(r[2]["centre"] - r[1]["want"])):
            gap = (mine["centre"] - truth["want"]) / truth["pitch"]
            print(f"     {t['id']:>6} p{t['page']:<3} L{t['line']:<5} "
                  f"«{t['md']}»  {gap:+.2f} line(s)  "
                  f"said {mine['verdict']}")
    elif off:
        print("  -- `--verbose` names them")
    return EXIT_FINDINGS if off else 0


if __name__ == "__main__":
    sys.exit(main())
