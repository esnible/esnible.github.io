#!/usr/bin/env python3
"""Turn a page's rotated marginal text upright, so it can be read.

The Mosul dinar catalogue in ONS_201 sets each coin's marginal legend
*vertically* beside the central legend, and the newsletters do the same with
the odd rotated column head. Rendered as it sits on the page, that text is
unrecognisable -- a reader calls it garble, the finding gets deferred, and
`transcribe-foreign-script` carries it forever. It is not garble. Rotate the
clip and `بن زنكي` is simply `بن زنكي`.

    ONS_ARCHIVE_DIR=... tools/render_upright.py ONS_201 --page 30 \
        --strip 54,188,64,224 --strip 168,186,184,229

It writes one stacked sheet per turn and prints a key -- strip number, rect,
and what the sheet really delivers once the vision budget has had it.

## Why it writes both turns unless told which

The two margins of one legend block **turn opposite ways**: the left-hand text
reads bottom-to-top, the right-hand text top-to-bottom, exactly as a book's
spine does. Nothing in the clip says which one a given strip is, and a strip
read the wrong way round is not subtly wrong -- it is unreadable, which looks
precisely like the damage this tool is for. So `--turn both` is the default:
take the readable tile from each sheet and ignore its twin. `--turn ccw`
or `--turn cw` once you know.

## One clip per strip

Two rotated texts usually sit side by side in the gap between the obverse and
reverse blocks, a few points wide each. One clip spanning both does not give
you two lines -- it gives you one line and a cut one, because they are
separate columns and not a paragraph. Clip them separately. The rects are
narrow (4-20 points) and finding them is eye work; see `--grid`.

## The enlargement is interpolation, not information

A strip rendered at 300 dpi off a 150 dpi scan is already 2x interpolated, and
this tool then enlarges it again so the line is tall enough to survive the
vision budget's shrink. No pixel of that is new evidence. It is still worth
doing: a sheet that lands at 37% of its drawn size turns a 40-pixel line of
Arabic into 15 pixels, which is unreadable in a way the full-size strip is
not. `--dpi` above the scan's own resolution buys nothing except that
head-room -- the tool says so when it applies.

## When a strip reads as garble on BOTH sheets

Suspect the rectangle, not the text. A rect off by ten points yields a sheet
that looks exactly like the damage this tool is for, so the failure mode is
indistinguishable from the fault -- which is how the same mistake was made
twice on ONS_201 page 39. Re-clip the gap plain, at a high `--dpi`, with
`detect_script_garble.py render`: that shows where the column really is, and
the strip then reads clean. `--grid` is the cheaper way to not make the
mistake at all.

## What it will not do

Find the strips. It takes rectangles and asks no questions about them, the
same way `render` does. `--grid` overlays a labelled coordinate grid on the
whole page, which is the cheap way to read the rects off before clipping.
"""
import argparse
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import render_budget                                            # noqa: E402

EXIT_FINDINGS = 1
EXIT_CANNOT = 2

PDF_DIR = pathlib.Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()

TARGET_H = 190          # pixels tall we want an upright line to end up
MAX_SCALE = 4           # beyond this the enlargement is all blur
GAP = 12                # pixels of air between stacked strips
RULE = 0xC0             # grey of the separator between them
TURNS = {"ccw": 270, "cw": 90}


def parse_strip(text):
    """`x0,y0,x1,y1` in PDF points, as a tuple. Raises ValueError on anything else."""
    parts = text.replace(" ", "").split(",")
    if len(parts) != 4:
        raise ValueError(f"a strip is four numbers, got {text!r}")
    x0, y0, x1, y1 = (float(p) for p in parts)
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"empty strip {text!r}: needs x0<x1 and y0<y1")
    return x0, y0, x1, y1


def upright(width, height):
    """What a strip measures once it is turned a quarter turn."""
    return height, width


def enlargement(height, target=TARGET_H, cap=MAX_SCALE):
    """The whole-number factor that brings an upright line to a readable height.

    Whole-number because a 3x LANCZOS enlargement of type is noticeably cleaner
    than a 2.7x one, and nothing here needs the strips to match each other in
    size -- they are read one at a time.
    """
    if height <= 0:
        return 1
    return max(1, min(cap, int(target / height)))


def sheet_size(sizes, gap=GAP):
    """(width, height) of the stack, and the y each strip starts at."""
    if not sizes:
        return 0, 0, []
    tops, y = [], 0
    for _w, h in sizes:
        tops.append(y)
        y += h + gap
    return max(w for w, _h in sizes), y - gap, tops


def stack(tiles, gap=GAP):
    """The tiles one above the next, separated by a rule, on a white sheet."""
    from PIL import Image, ImageDraw
    width, height, tops = sheet_size([t.size for t in tiles], gap)
    sheet = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(sheet)
    for n, (tile, top) in enumerate(zip(tiles, tops), 1):
        sheet.paste(tile, (0, top))
        if n < len(tiles):
            y = top + tile.height + gap // 2
            draw.line([(0, y), (width, y)], fill=RULE, width=1)
        draw.text((2, top + 2), str(n), fill=0)
    return sheet


def turn(pix, angle, target=TARGET_H, cap=MAX_SCALE):
    """One rendered strip, turned upright and enlarged to a readable height.

    The quarter turn is exact -- a transpose, not a resample -- so the only
    interpolation here is the enlargement, which is why that is reported.
    """
    from PIL import Image
    img = Image.frombytes("L" if pix.n == 1 else "RGB",
                          (pix.width, pix.height), pix.samples)
    if img.mode != "L":
        img = img.convert("L")
    img = img.rotate(angle, expand=True)
    k = enlargement(img.height, target, cap)
    if k > 1:
        img = img.resize((img.width * k, img.height * k), Image.LANCZOS)
    return img, k


def grid_page(page, dpi, step):
    """The whole page with a labelled point grid on it, to read rects off."""
    import pymupdf
    for x in range(0, int(page.rect.width) + 1, step):
        page.draw_line(pymupdf.Point(x, 0), pymupdf.Point(x, page.rect.height),
                       color=(0.85, 0.2, 0.2), width=0.3)
        page.insert_text(pymupdf.Point(x + 1, 8), str(x), fontsize=5,
                         color=(0.85, 0.2, 0.2))
    for y in range(0, int(page.rect.height) + 1, step):
        page.draw_line(pymupdf.Point(0, y), pymupdf.Point(page.rect.width, y),
                       color=(0.2, 0.3, 0.85), width=0.3)
        page.insert_text(pymupdf.Point(2, y - 1), str(y), fontsize=5,
                         color=(0.2, 0.3, 0.85))
    return page.get_pixmap(dpi=dpi)


def report(path, enlarged):
    """What the sheet will really look like once it has been read.

    Borrowed from `crop_sheets.report`, and for the same reason: a stack taller
    than about 2.1x its width is cut down by the budget's longest-edge cap, so
    the words shrink twice over and nothing else in the pipeline says so.
    """
    from PIL import Image
    with Image.open(path) as img:
        w, h = img.size
    tok, fw, fh, scale = render_budget.cost_px(w, h)
    line = (f"{path} | {w}x{h} -> {fw}x{fh} | ~{tok} tok | "
            f"strips enlarged {'x'.join(str(k) for k in enlarged)}")
    if scale < 0.6:
        line += (f"\n  note: the sheet is too tall -- its words land at "
                 f"{scale * 100:.0f}% of drawn size. Fewer --strip per run.")
    return line


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", help="a corpus stem, e.g. ONS_201")
    ap.add_argument("--page", type=int, required=True, help="0-based, as every page= in this corpus")
    ap.add_argument("--strip", action="append", dest="strips", metavar="X0,Y0,X1,Y1",
                    help="a rotated strip in PDF points; repeat for several")
    ap.add_argument("--turn", choices=("ccw", "cw", "both"), default="both",
                    help="which way to turn them (default both: the two margins differ)")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--target", type=int, default=TARGET_H,
                    help=f"pixels tall to enlarge an upright line to (default {TARGET_H})")
    ap.add_argument("--grid", action="store_true",
                    help="instead, render the whole page with a coordinate grid")
    ap.add_argument("--grid-step", type=int, default=50, help="grid spacing in points")
    ap.add_argument("--out-stem", default=None)
    args = ap.parse_args(argv)
    if not args.grid and not args.strips:
        ap.error("name at least one --strip, or pass --grid to find them")

    import pymupdf

    stem = pathlib.Path(args.stem).stem
    pdf = PDF_DIR / f"{stem}.pdf"
    if not pdf.is_file():
        print(f"no scan for {stem}: {pdf}; set ONS_ARCHIVE_DIR", file=sys.stderr)
        return EXIT_CANNOT

    out_stem = pathlib.Path(args.out_stem or
                            pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
                            / "ons-upright" / f"{stem}-p{args.page}")
    out_stem.parent.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(pdf)
    try:
        if args.page >= doc.page_count:
            print(f"p{args.page}: past the end of a {doc.page_count}-page PDF",
                  file=sys.stderr)
            return EXIT_CANNOT
        page = doc[args.page]

        if args.grid:
            out = out_stem.with_name(out_stem.name + "-grid.png")
            grid_page(page, args.dpi, args.grid_step).save(str(out))
            print(f"{out} | grid every {args.grid_step}pt on a "
                  f"{page.rect.width:.0f}x{page.rect.height:.0f}pt page")
            return 0

        try:
            rects = [parse_strip(s) for s in args.strips]
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return EXIT_CANNOT

        native = render_budget.native_dpi(page)
        if native and args.dpi > native * 1.05:
            print(f"note: the scan is {native:.0f} dpi, so --dpi {args.dpi} is "
                  f"{args.dpi / native:.1f}x interpolation -- head-room for the "
                  f"enlargement, not detail")

        pixmaps = [page.get_pixmap(dpi=args.dpi, clip=pymupdf.Rect(*r),
                                   colorspace=pymupdf.csGRAY) for r in rects]
        for name in (("ccw", "cw") if args.turn == "both" else (args.turn,)):
            tiles, scales = [], []
            for pix in pixmaps:
                tile, k = turn(pix, TURNS[name], args.target)
                tiles.append(tile)
                scales.append(k)
            out = out_stem.with_name(f"{out_stem.name}-{name}.png")
            stack(tiles).save(str(out))
            print(report(out, scales))
        for n, r in enumerate(rects, 1):
            print(f"  {n:>3} {','.join(f'{v:g}' for v in r)}")
        if args.turn == "both":
            print("  (the two margins turn opposite ways: read each strip off "
                  "whichever sheet shows it upright)")
    finally:
        doc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
