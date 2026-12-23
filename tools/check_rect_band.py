#!/usr/bin/env python3
"""Does the ink inside a marker's `rect=` read as the token the marker names?

A verdict marker's claim is about the **page**: `glyph-ok Harrisons reason=the
page prints this as it stands here`. Every check this corpus had for such a
marker asked the PDF's embedded text layer, which is where the rect came from
in the first place -- so it proved the layer agrees with itself and nothing
else. #450's own "147 of 152 return the token" is that check; #417 measures the
thing it cannot see and finds nine drifted boxes in seventy-one, and #448 was a
cutter whose crops were a printed line low while every layer check passed.

This one renders the page at its native dpi, crops the band the rect names, and
hands the pixels to tesseract. The reading does not come from the layer, so it
tests the geometry and the token together: a box round the wrong line reads as
the wrong line's words, and a verdict asserting the page prints what we hold is
either corroborated or not.

    ONS_ARCHIVE_DIR=... tools/check_rect_band.py ONS_163
    ONS_ARCHIVE_DIR=... tools/check_rect_band.py ONS_163 --verbose
    ONS_ARCHIVE_DIR=... tools/check_rect_band.py --all

CPU, not tokens: nothing here produces an image for anybody to look at. The
crop is read and thrown away, and only the verdict is kept.

## Reading the result

    ONS_163: 162 box(es); reads 129, near 11, differs 3, unread 16, unscorable 3

* **reads** -- tesseract's reading of the band holds the marker's subject.
  The box is on the right ink and the verdict's claim about the page stands.
* **near** -- it holds something within a letter or two of the subject. The
  box is on the right ink and tesseract is the one that slipped; this corpus's
  type gives it `Idegiz` for `Ildegiz` and `caravanbashd` for `caravanbashi`
  several times a file.
* **unread** -- it holds something else, and tesseract scored it below
  `CONF_FLOOR`: this corpus's type defeated it, so its disagreement is not
  evidence about the box. Counted, not scored.
* **differs** -- it holds something else, **confidently**. One of the two is wrong, and which
  is a page read: `tools/render_rect_overlay.py` draws the box to look at.
* **blank** -- too little ink, or tesseract returned nothing. Not a finding
  against the marker: a band one word wide is a hard crop, and a band of
  numerals or of foreign script is harder. It is counted, not scored.
* **unscorable** -- the marker names a class, its subject folds away to
  nothing (`glyph-ok «`), or every site it names is shorter than `MIN_SCORE`
  and none of them is in the reading. At that length there is nothing a
  reading could hold that a misreading could not.

A `differs` is a finding to read, not a verdict: tesseract is wrong often
enough on this corpus's type that the comparison folds away case and
diacritics (`gt.fold`) before asking. What it is reliable about is *which line*
it is looking at, which is the failure this exists to catch.

Run over the corpus's 391 verdict boxes it reports 332 of 339 scorable bands
corroborated and seven confident disagreements. Five of the seven are
tesseract's own slip -- `render_rect_overlay.py` shows the box squarely round
`creação`, `PhORO`, `bothe`, `TYPE I` and `shuhü(r...)`. The other two are
real, and are the reason for building this: on ONS_163 p22 the text layer sits
a printed line above its own ink, so the boxes for `Shadhurah` and `Seorha` --
which #450's clip check passed, because the clip reads that same layer -- are
drawn round *seen on the rupees of* and *Sindhia mint*. That is #417's drift,
and nothing else in the toolchain can see it.

Exit status: 0 measured and every scorable band reads, 1 measured with
findings, 2 could not measure.
"""
import argparse
import os
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import verdict_rects as vr                                      # noqa: E402

EXIT_FINDINGS = 1
EXIT_CANNOT = 2

# A text-layer word box is as tall as the font's bounding box, so it already
# stands well clear of the ink -- the distinction #448 turned on. Padding it
# vertically pulls in the ascenders of the line below and the descenders of the
# line above, and tesseract's single-line mode then reads **nothing at all**:
# measured over ONS_163's first six boxes, 0 of 6 read at 0.25 of the height,
# 1 of 6 at 0.10, and 6 of 6 at none. So the band is the box's own height.
PAD_Y = 0.0
PAD_X = 0.06            # of its width, either side: tesseract wants a margin
MIN_PX = 6              # a band thinner than this in either axis is not read
INK = 0.004             # a band with less dark ink than this is blank
OCR_ZOOM = 2            # tesseract reads this corpus's 300 dpi type better doubled
NEAR = 0.75             # a window this like the subject is tesseract's slip
# Below this mean word confidence tesseract did not read the band, so its
# disagreement with the subject says nothing. Measured on ONS_163: every band
# whose reading holds its subject scores above it bar one, and every band whose
# reading is visible nonsense (`| cs, eae ane t`, `aa HER.`) below it.
CONF_FLOOR = 50.0
# A subject with fewer folded characters than this cannot be scored. `fold`
# lowercases and strips diacritics, which is what makes the comparison survive
# tesseract on this type -- and it also throws away the one distinction a
# marker like `glyph-ok EI` is **about**, capital I against lowercase l. At
# that length a right reading and a wrong one are the same distance apart, so
# the band is counted and not scored.
MIN_SCORE = 4
VERDICTS = ("reads", "near", "differs", "unread", "blank", "unscorable",
            "no-pixels")


def band(img, rect, sx, sy, ox, oy):
    """The pixels of `rect`, padded, or None if the crop is off the page."""
    x0 = (rect[0] - ox) * sx
    y0 = (rect[1] - oy) * sy
    x1 = (rect[2] - ox) * sx
    y1 = (rect[3] - oy) * sy
    px, py = PAD_X * (x1 - x0), PAD_Y * (y1 - y0)
    box = (int(max(0, x0 - px)), int(max(0, y0 - py)),
           int(min(img.width, x1 + px)), int(min(img.height, y1 + py)))
    if box[2] - box[0] < MIN_PX or box[3] - box[1] < MIN_PX:
        return None
    return img.crop(box)


def grade(want, got):
    """`reads`, `near` or `differs`, for a folded subject against a folded band.

    The middle grade is what keeps this honest. Tesseract misreads a letter of
    this corpus's type often -- `Ildegiz` off the ink as `Idegiz`, `caravanbashi`
    as `caravanbashd` -- and scoring those as `differs` would bury the finding
    this check exists for under its own noise. A box on the wrong line reads as
    *other words*, and no window of other words is three-quarters of the way to
    the subject.

    The comparison is over windows rather than the whole reading because a band
    holds its neighbours: the box is one word and the strip it sits in is a
    phrase.
    """
    import difflib
    if want in got:
        return "reads"
    n = len(want)
    for i in range(max(1, len(got) - n + 1)):
        window = got[i:i + n]
        if difflib.SequenceMatcher(None, want, window).ratio() >= NEAR:
            return "near"
    # A reading shorter than the subject is a band tesseract read only part of
    # -- a narrow box clipped at one end, `SO` for `sofar`. What it did read
    # can corroborate that much of the subject and no more, so a match there is
    # `near` and never `reads`.
    if 0 < len(got) < n and \
            difflib.SequenceMatcher(None, want[:len(got)], got).ratio() >= NEAR:
        return "near"
    return "differs"


def best(wants, got):
    """The kindest grade any of a marker's sites earns against one reading.

    A site shorter than `MIN_SCORE` is graded by containment only. It can still
    corroborate a box -- `SJ3` read back off the ink as `SJ3` is as good a
    corroboration as a long word is -- but it cannot *fail* one, because at
    that length a right reading and a wrong one are the same distance apart.
    Dropping such sites outright was worse: `glyph-ok SJ3,SJ5` was then scored
    against the comma-joined whole, which no band holds, and called `differs`.
    """
    order = {v: i for i, v in enumerate(("reads", "near", "differs",
                                         "unscorable"))}
    grades = [grade(w, got) if len(w) >= MIN_SCORE
              else ("reads" if w in got else "unscorable") for w in wants]
    return min(grades, key=lambda v: order[v]) if grades else "unscorable"


def _read(crop, lang="eng"):
    """`(text, confidence)` for one band: tesseract's reading and how sure it is.

    `--psm 7` is the right mode and the one `garble_tiles.ocr_line` uses, but
    it returns the empty string rather than a worse answer whenever the band
    does not look like one line to it -- a two-word box on a page of tight
    leading, a band of foreign script. Falling back to `--psm 6` and keeping
    its longest line recovers those without loosening what a reading means.

    The confidence is taken because it is the one signal here that comes from
    neither the text layer nor the subject: it says whether tesseract could
    read the ink at all, which is a different question from whether the ink is
    what the marker says. Over ONS_163's boxes the two populations barely
    overlap -- a band of legible type scores 70-92, a band this type defeats
    scores 0-38 or returns no word at all.
    """
    import subprocess
    import tempfile
    im = crop.resize((crop.width * OCR_ZOOM, crop.height * OCR_ZOOM)) \
        if OCR_ZOOM > 1 else crop
    with tempfile.TemporaryDirectory() as td:
        png = pathlib.Path(td) / "band.png"
        im.save(png)
        for psm in ("7", "6"):
            out = subprocess.run(
                ["tesseract", str(png), "stdout", "-l", lang, "--psm", psm,
                 "tsv"], capture_output=True, text=True).stdout
            lines = _tsv_lines(out)
            if lines:
                words = max(lines.values(), key=lambda ws: len(" ".join(
                    w for w, _c in ws)))
                text = " ".join(w for w, _c in words)
                conf = sum(c for _w, c in words) / len(words)
                return text, conf
    return "", -1.0


def _tsv_lines(out):
    """{(block, par, line): [(word, conf)]} from tesseract's TSV, text only."""
    lines = {}
    for row in out.split("\n")[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or not cols[11].strip():
            continue
        try:
            conf = float(cols[10])
        except ValueError:
            continue
        if conf < 0:
            continue
        lines.setdefault((cols[2], cols[3], cols[4]), []).append(
            (cols[11].strip(), conf))
    return lines


def scorable(marker, gt, classes):
    """Every text a reading of this marker's band could hold, or `[]`.

    A list and not one string, for two reasons that both showed up the first
    time this was run over a backfill:

    * a marker holds **one** rect and may name several sites -- `glyph-ok
      JaGaDa,TiVaRa,SuGa,JaGa` is four -- so the band holds one of them and
      not the comma-joined whole. Scoring against the whole called 23 correct
      boxes `differs`.
    * the whole and its parts are alternatives (`verdict_rects.subjects`), and
      which one the box was cut for is not recorded in the marker.

    So the band passes if it holds **any** of them. That is weaker than naming
    the site, and it is what the marker's own grammar supports.

    A class subject (`WELD`) names no text, and a punctuation one (`«`) folds
    away to nothing: a comparison whose want is the empty string passes on
    every band in the corpus.
    """
    sites = vr.subjects(marker, classes)
    return [gt.fold(s) for s, is_class in sites if not is_class and gt.fold(s)]


def _check(args):
    """One file's bands. A whole process, because `Scan` holds a PDF open."""
    stem, which = args
    import garble_tiles as gt
    from PIL import ImageStat
    classes = vr.class_names()
    scan = gt.Scan(stem)
    out = []
    for mk in which:
        wants = scorable(mk, gt, classes)
        rec = {"line": mk.line, "kind": mk.kind, "subject": mk.subject,
               "page": mk.page, "rect": mk.rect, "read": ""}
        if not wants:
            out.append(dict(rec, verdict="unscorable",
                            note=f"no subject of {MIN_SCORE} letters or digits"))
            continue
        got = scan.native(mk.page)
        if got is None:
            out.append(dict(rec, verdict="no-pixels",
                            note="the page has no image and no visible text"))
            continue
        img, sx, sy, ox, oy, _dpi = got
        crop = band(img, mk.rect, sx, sy, ox, oy)
        if crop is None:
            out.append(dict(rec, verdict="blank", note="the band is off the page"))
            continue
        dark = sum(ImageStat.Stat(crop.point(lambda v: 255 if v < 128 else 0))
                   .mean) / 255.0
        if dark < INK:
            out.append(dict(rec, verdict="blank", note="no ink in the band"))
            continue
        read, conf = _read(crop)
        rec["read"], rec["conf"] = read, round(conf, 1)
        if not gt.fold(read):
            out.append(dict(rec, verdict="blank", note="tesseract read nothing"))
            continue
        verdict = best(wants, gt.fold(read))
        if verdict == "differs" and conf < CONF_FLOOR:
            verdict = "unread"
        out.append(dict(rec, verdict=verdict))
    return out


def run(stem, marks, jobs, chunk=24):
    parts = [(stem, marks[i:i + chunk]) for i in range(0, len(marks), chunk)]
    out = []
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for got in ex.map(_check, parts):
            out.extend(got)
    return out


def report(stem, got, verbose):
    tally = {v: 0 for v in VERDICTS}
    for g in got:
        tally[g["verdict"]] += 1
    print(f"{stem}: {len(got)} box(es); " +
          ", ".join(f"{v} {tally[v]}" for v in VERDICTS if tally[v]))
    if verbose:
        for g in got:
            if g["verdict"] in ("reads", "near", "unscorable"):
                continue
            rect = ",".join(f"{v:.0f}" for v in g["rect"])
            print(f"  {g['verdict']:<10} md {g['line']:<5} p{g['page']:<3} "
                  f"{rect:<22} {g['subject']!r} -> {g.get('read') or g['note']!r}")
    return tally


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", nargs="*", help="a corpus stem, e.g. ONS_163")
    ap.add_argument("--all", action="store_true", help="every file in jons/")
    ap.add_argument("--kind", action="append", dest="kinds",
                    help="only this marker kind; repeat for several")
    ap.add_argument("--verbose", action="store_true",
                    help="name every band that does not read")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    args = ap.parse_args(argv)
    if not args.stem and not args.all:
        ap.error("name a stem, or pass --all")

    import shutil
    if not shutil.which("tesseract"):
        print("tesseract not on PATH (brew install tesseract): the reading is "
              "an OCR of the ink and there is nothing to measure without it",
              file=sys.stderr)
        return EXIT_CANNOT

    import mdpath
    import garble_tiles as gt

    rc, totals = 0, {v: 0 for v in VERDICTS}
    stems = (sorted(p.stem for p in mdpath.md_dir().glob("*.md"))
             if args.all else [pathlib.Path(s).stem for s in args.stem])
    for stem in stems:
        path = mdpath.resolve(stem)
        if not path.is_file():
            print(f"no Markdown at {path}", file=sys.stderr)
            rc = max(rc, EXIT_CANNOT)
            continue
        marks = [mk for mk in vr.markers(path.read_text(encoding="utf-8"))
                 if mk.rect is not None and mk.page is not None
                 and (not args.kinds or mk.kind in args.kinds)]
        if not marks:
            continue
        if not (gt.PDF_DIR / f"{stem}.pdf").is_file():
            print(f"no scan for {stem}: {gt.PDF_DIR / (stem + '.pdf')}; "
                  f"set ONS_ARCHIVE_DIR", file=sys.stderr)
            rc = max(rc, EXIT_CANNOT)
            continue
        tally = report(stem, run(stem, marks, args.jobs), args.verbose)
        for k, v in tally.items():
            totals[k] += v
        if tally["differs"]:
            rc = max(rc, EXIT_FINDINGS)
    if args.all or len(stems) > 1:
        print("\ntotal: " + ", ".join(f"{v} {totals[v]}"
                                      for v in VERDICTS if totals[v]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
