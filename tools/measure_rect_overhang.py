#!/usr/bin/env python3
"""Find the rects that are the wrong size, by looking at the ring of page the
cut takes in around them.

Since #510 `extract_figures.py crop` cuts the 2-point margin from the page
rather than painting it white, so the stored crop now shows what is just
outside the rect. Two faults that the painted band had been hiding are visible
there, and neither leaves a trace in the Markdown, so no screen over the text
can see either one:

* **undershoot** -- the drawing carries on past its own rect. A side's strip
  of the ring comes back mostly ink, which is to say the rect is short of its
  own drawing *at its own threshold*: not an element too faint to have been
  measured, but one that was measured and then left out. `IS_001`'s deer
  standing on a row of clouds was being cut off at the clouds.
* **intrusion** -- the rect sits close enough to a neighbour that two points
  of real page brings a piece of it in: the descenders of the caption line
  above a plate, a dot from the next cell.

The repair for either is the rect, not the margin. Padding the cut back out
would put the concealment back, and the rect is the shared record of where the
figure is -- `docs/figure-windows/`, the screens and the stored width all read
it.

    ONS_ARCHIVE_DIR=... python3 tools/measure_rect_overhang.py IS_001 IS_002

With no stem it reads every file under `jons/` that has a figure with a rect.

A finding read against the scan and rejected goes in
`docs/figure-windows/<STEM>.declined.tsv`, so that it is not re-derived on the
next pass. Following `.claude/skills/shared/exceptions.py`, a declined row does
not lower the count: it is printed beside the flags, not instead of them.
"""

import argparse
import pathlib
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import extract_figures as ef                                    # noqa: E402

INK = 160            # the threshold the rects are measured at
DARK_SIDE = 0.25     # share of a side's strip that makes it an undershoot
STRAY = 20           # px of unconnected ring ink that makes it an intrusion


def declined(stem):
    """The findings already looked at and left on this file, by figure name."""
    path = ef.REPO_ROOT / "docs" / "figure-windows" / f"{stem}.declined.tsv"
    out = {}
    if not path.exists():
        return out
    for ln in path.read_text().split("\n"):
        if not ln.strip() or ln.startswith("#"):
            continue
        name, kind, read = (ln.split("\t") + ["", ""])[:3]
        out[name] = (kind, read)
    return out


def sides(a, pad):
    """The four strips of the ring, as (name, array)."""
    return [
        ("top", a[:pad, :]),
        ("bottom", a[-pad:, :]),
        ("left", a[:, :pad]),
        ("right", a[:, -pad:]),
    ]


def stray_ink(a, pad):
    """Ink in the ring that is not connected to anything inside the rect.

    Everything the figure's own strokes reach is its own, however far past the
    rect it runs -- that is the undershoot, and it is counted separately. What
    is left over came from somewhere else on the page."""
    ink = a < INK
    if not ink.any():
        return 0
    lab, n = ndimage.label(ink)
    inner = np.zeros_like(ink)
    inner[pad:-pad, pad:-pad] = True
    own = set(np.unique(lab[inner & ink]))
    ring = np.zeros_like(ink)
    ring[:pad, :] = ring[-pad:, :] = True
    ring[:, :pad] = ring[:, -pad:] = True
    return int(np.isin(lab[ring & ink], [i for i in range(1, n + 1) if i not in own]).sum())


def measure(stem):
    _, marks = ef.read_markers(stem)
    have = [mk for mk in marks if mk.rect]
    if not have:
        return []
    doc = ef.open_pdf(stem)
    scan = ef.Scan(doc)
    seen = declined(stem)
    pad = round(ef.MARGIN * ef.SCALE)
    out = []
    for mk in have:
        a = np.asarray(ef.crop(doc, mk.page, mk.rect, ef.MARGIN, scan))
        if min(a.shape) <= 2 * pad:
            continue
        worst, share = None, 0.0
        for name, strip in sides(a, pad):
            s = float((strip < INK).mean())
            if s > share:
                worst, share = name, s
        stray = stray_ink(a, pad)
        ring = int((a < INK).sum()) - int((a[pad:-pad, pad:-pad] < INK).sum())
        if share > DARK_SIDE or stray >= STRAY:
            out.append({
                "stem": stem, "name": mk.name, "page": mk.page,
                "rect": ",".join("%g" % v for v in mk.rect),
                "stored": "%dx%d" % (a.shape[1], a.shape[0]),
                "ring": ring, "side": worst, "share": share, "stray": stray,
                "kind": "undershoot" if share > DARK_SIDE else "intrusion",
                "declined": mk.name in seen,
            })
    stale = sorted(set(seen) - {mk.name for mk in have})
    for name in stale:
        print("STALE: %s/%s is declined and has no figure" % (stem, name), file=sys.stderr)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stems", nargs="*", help="file stems; default every file with a rect")
    args = ap.parse_args()

    stems = args.stems
    if not stems:
        stems = sorted(
            p.stem for p in ef.MD_DIR.glob("*.md")
            if "rect=" in p.read_text()
        )

    rows = []
    for stem in stems:
        rows.extend(measure(stem))

    print("figure\tkind\trect\tstored\tring ink\tside\tdark\tstray\tverdict")
    for r in sorted(rows, key=lambda r: (r["declined"], r["kind"], -r["share"], -r["stray"])):
        print("%s/%s\t%s\t%s\t%s\t%d\t%s\t%.0f%%\t%d\t%s" % (
            r["stem"], r["name"], r["kind"], r["rect"], r["stored"],
            r["ring"], r["side"], r["share"] * 100, r["stray"],
            "looked at, left" if r["declined"] else "open"))
    # The count stays as measured: a declined row is reported beside the
    # flags, never subtracted from them.
    left = sum(1 for r in rows if r["declined"])
    print("\n%d figure(s) flagged: %d undershoot, %d intrusion%s" % (
        len(rows),
        sum(1 for r in rows if r["kind"] == "undershoot"),
        sum(1 for r in rows if r["kind"] == "intrusion"),
        " (%d looked at and left)" % left if left else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
