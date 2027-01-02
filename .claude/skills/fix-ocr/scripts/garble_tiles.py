#!/usr/bin/env python3
"""Put a file's suspect words in front of a reader at the scan's own pixels.

Reading garble off the page one render at a time costs a whole page image
per word, and a render at a fixed 300 dpi of a 72-dpi scan is four parts
interpolation to one part evidence. This screen does the opposite: it finds
the words worth looking at, cuts each one -- with a word of context either
side -- out of the page image at its native resolution, and packs the tiles
onto a few labelled sheets. The reader answers only for the tiles whose
reading differs from the OCR; silence accepts it.

    garble_tiles.py candidates ONS_159          # counts only, no images
    garble_tiles.py rows <STEM>                 # the same, as survey.py rows
    garble_tiles.py sheets ONS_159              # writes sheets + manifest
    garble_tiles.py edits ONS_159 replies.txt   # replies -> apply_edits.py input

A word is a candidate when the evidence disagrees about it:

  - `cspell` does not know it, and the PDF's own text layer -- a second,
    independent OCR of the same page -- does not spell it the same way; or
  - the two OCRs read it differently, whether or not either is a word.

A non-word both engines read identically is probably printed that way (a
rare name, a transliteration) and is left out unless `--agreed` is given. So is a real word in the Markdown
whose text-layer counterpart is a non-word: the garble is on the other side.
Foreign-script words are tiled too, unless their line already carries a
`script-ok`/`script-guess`/`script-deferred` marker: the reader writes the
reading in, flagged, rather than leaving it for a later pass to look again.

**A tile read and rejected has somewhere to go** (#521). Three routes, and
this screen honours all three before it cuts anything:

  - a `script-*` marker, for a foreign-script token, as above;
  - a `glyph-ok`/`glyph-deferred`/`source-typo` marker naming the token, for
    any token -- see `MARKER_NAMES`. Until #521 that check sat inside the
    foreign-script branch, so a Latin token reached no route at all, which on
    a Latin file is every finding this screen produces;
  - a row in `docs/exceptions.tsv` under the `tiles` screen, for the verdict
    that is about a class -- a text layer that garbles every overtyped
    heading underline on a typewritten file, or loses the space after every
    full stop, is a fact about the file and not about a word.

None of the three lowers the count quietly: the marker skips are a bucket in
the stats line (`marked n`) and the table's are a `# excepted n <stem>` line
`survey.py` reads into the `excepted` column of `docs/screens.tsv`.

**The text layer is a locator and a second opinion, never an authority.**
Its boxes say where to cut; its reading is shown beside the Markdown's in
the manifest. The tile decides. On some scans the layer is not registered to
the pixels, so the boxes are calibrated to the page image once per page and
each crop is then snapped onto the ink band it covers (#389) -- a correction
kept on a short leash, for the reason `calibrate_vertical` gives.

**And the cutter proves its own tiles** (#448). A crop placed a printed line
off its word does not look broken -- it looks like a legible tile of some
other word -- so this fault reached four readers before anything noticed, and
two of them answered off the sheet about words they had never seen. So each
tile is read back by tesseract and matched against the layer's reading of the
line it should be on, and the manifest says which tiles were moved onto their
own line and which could not be proved either way. `--no-verify` turns it off;
nothing else about the round changes.

Pixels. A page whose scan is one axis-aligned image is cut straight out of
that image, pixel for pixel. A deskewed page (the image is placed with a
slight rotation) is rendered at exactly the image's own resolution, which is
the nearest thing to its pixels the PDF can give. Nothing is enlarged
or interpolated unless asked: a 72-dpi scan gives 72-dpi tiles. `--zoom n`
draws each scan pixel as an exact n-by-n block, at n-squared the image
tokens; it adds nothing the scan does not hold. Sheets are kept under the
1568-pixel side the API would otherwise shrink them to.

Replies, one per line, `ID reading`:

    a7 Sasaman
    b12 1,000 Muhammad      # a reading may be several words
    b13 added6 => added<sup>6</sup>   # superscripts as <sup>, not Unicode digits
    c3 ?                    # unreadable: left alone, listed for the user
    a9 Sasa man => Sasaman  # echo the span: refused if the manifest disagrees
    L486 ^jJï => قلوغ        # a reading beside a tile, by line: `old` must be
                            # on that line once

The reading replaces the tile's highlighted span -- the exact Markdown text
the manifest prints between the guillemets -- so markup in that span must be
carried over. `edits` turns replies into whole-line `old => new` edits,
one per changed line, for `apply_edits.py`, which checks and applies them
all or nothing.

`rows` is the same measurement in `survey.py`'s dialect: one line a tile in
the three tab-separated fields the other screens write, everything else behind
a `#`, and a `# blind n of m` line giving the words this round had an opinion
about and showed nobody. It answers in survey's exit codes rather than this
script's -- see below.

`docs/screens.tsv`'s `tiles` row is the **default** round on every file, with
no flags, so that a count means the same thing on two files and the blind
share is left free to say which files the default round was the wrong one for.
Run the second round by hand on those; do not measure the table with it.

Exit status. 0 when the round is sound. 2 when the file is born-digital and
was not tiled at all (`--anyway` overrides). 4 from `sheets` when the
self-check had to move more tiles onto the right line than it found already on
it: that is a broken calibration rather than a few odd lines, and no sheet is
written, because a reader given a sheet reads it. 3 from `candidates` when the
words skipped as `both OCRs agree`, or those it could not place on the page,
outweigh the tiles: the round left more words unlooked-at than it put on a
sheet, and the warning beside the stats line says whether a second round
recovers them -- on most scanned files it does not, and the warning says so
rather than recommending it anyway. A `text layer garbled` bucket bigger than the tiles is warned about but
does not set the status; it is the ordinary state of a scanned file.

`rows` answers differently, because `survey.py` reads a screen by its exit
code and has its own meanings: 0 is a clean measurement, 1 is a measurement
with findings, and anything else means the screen measured nothing and the
row keeps its old count and old date (#300). So `rows` returns 1 when it
tiled anything and 0 when it did not, 2 for a born-digital file or a missing
input -- with the reason on stderr, where survey reads it -- and never 3. A
round that skipped half the file still measured it, and a survey row is not
where that stop belongs. 3 is a measurement about the file, not a failure of the
script -- `sheets` still writes its sheets, and they are good as far as they
go. A pass that wants the whole file should treat it as a stop.
"""
import argparse
import bisect
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

try:
    import pymupdf
except ImportError as exc:                                   # pragma: no cover
    sys.exit(f"missing dependency: {exc}. Needs PyMuPDF "
             f"(see .claude/skills/requirements.txt).")
from PIL import Image, ImageDraw, ImageFont

# MuPDF writes its diagnostics to *stdout*, ahead of whatever a screen prints,
# and `rows` mode's stdout is a measurement survey.py counts line by line --
# which is how one file's dead-font message was recorded as a finding that
# does not exist. `quiet()` moves them to stderr rather than swallowing them,
# so `candidates` and `sheets` still report what the library has to say, and
# its buffer is more complete than the display was. #316.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from mupdf_quiet import quiet           # noqa: E402 -- after the path insert

quiet()

# This screen's own directory, for the same reason: `survey.py` runs a screen
# with `python -I`, which drops it from `sys.path`.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import exceptions as exceptions_tsv   # noqa: E402 -- after the path insert
except ImportError:                       # pragma: no cover -- shared/ moved
    exceptions_tsv = None
try:
    import marker_vocab                   # noqa: E402 -- after the path insert
except ImportError:                       # pragma: no cover -- fix-ocr moved
    marker_vocab = None

PDF_DIR = Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
REPO_ROOT = Path(__file__).resolve().parents[4]
OUT_ROOT = Path("/tmp/garble-tiles")

SHEET_SIDE = 1568       # the API shrinks a longer edge, so stay under it
LABEL_W = 44            # the ID column to the left of each tile
GAP = 4                 # pixels between tiles
LABEL_PT = 16           # the ID's type size
MARK_H = 3              # the bar under the suspect span, below the crop
ZOOM = 1                # whole-number enlargement; `--zoom` sets it, 1 is the scan
WEAK = 0.6              # a page matching less than this is read by tesseract
TALL = 2.0              # a crop taller than this many lines is not a word
INK = 0.004             # a crop with less dark ink than this missed the word
PAD = 0.1               # of a line height above and below; 4x that across
CAL_GAIN = 1.15         # a calibration must beat identity by this much
CAL_STEP = 0.04         # vertical scale searched within +/- this fraction
CAL_OFFSET = 0.03       # and offset within +/- this fraction of the page height
CAL_BAND = 0.2          # ink read this fraction of a pitch either side of a line
CAL_NEAR = 0.25         # an offset past this fraction of a line pitch is suspect
CAL_ALIAS = 1.6         # ... and must beat the best near-zero offset by this
SNAP_PAD = 0.2          # of the calibrated crop height, above and below the ink
OCR_ZOOM = 2            # tesseract reads a 300-dpi line better doubled
OCR_LANG = os.environ.get("ONS_TESS_LANG", "eng")
VERIFY_HIT = 0.5        # how much of its line a crop must read back as
VERIFY_MOVE = 0.6       # ... and how much before a crop is moved to another
VERIFY_EDGE = 0.2       # ... by this much more than where it was cut
VERIFY_MIN = 8          # a line shorter than this many letters proves nothing
VERIFY_STEPS = (1, -1, 2, -2)   # printed lines either way offered to a failed crop
STRIP_PAD = 0.15        # of a line pitch, above and below the strip it reads
PLACEMENT_FLOOR = 0.5   # of the proved tiles, this share must need no moving

try:
    FONT = ImageFont.load_default(size=16)
except TypeError:                                            # Pillow < 10.1
    FONT = ImageFont.load_default()


def fold(tok):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", tok).lower())


def plain(tok):
    """A token's letters and digits, case kept: what the two OCRs compare."""
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", tok)).replace("_", "")


def foreign(tok):
    return any(ord(c) > 0x2FF and unicodedata.category(c).startswith("L")
               for c in tok)


# --- the Markdown ---------------------------------------------------------

COMMENT_RE = re.compile(r"<!--.*?-->", re.S)

# kramdown's block attribute lists -- `{: start="27"}` above a renumbered list,
# `{: .labelled}` above a labelled one. Ours, not the page's, and until #383
# this tokenizer read `start="27"}` as a word of the prose and aligned it
# against the scan, which has no such word.
#
# Anchored to the start of a line on purpose, and not the unanchored
# `\{:?[^{}\n]*\}` two of the word screens share: a block attribute list *is*
# a whole line, so this is a line test, while the unanchored form also matches
# a brace the page actually printed. The corpus has such spans -- an OCR'd
# bracket closing a translated legend -- and blanking one would hide a run of
# real words from the only screen that compares them against the scan.
ATTR_RE = re.compile(r"(?m)^[ \t]*\{:[^{}\n]*\}")

# The other thing this toolchain writes into the Markdown that the page never
# printed: the empty `<span id="page-7"></span>` anchor of #494, which arrives
# as the two tokens `<span` and `id="page-7"></span>`.  Those are on no page,
# so every one of them is a token the alignment against the PDF has to carry
# with nothing to match it -- and the corpus holds thousands.  Unanchored is
# safe here where `ATTR_RE` is not: a page prints a brace, and prints `span`,
# but it does not print `<span id="...."></span>`.
ANCHOR_RE = re.compile(r'<span id="[^"]*"></span>')


def _hidden_spans(text):
    """Sorted, non-overlapping [(start, end)] of the text that is not page text.

    `md_tokens` walks these with a single forward pointer, so they have to
    arrive sorted and merged: a comment sitting on the same line as a block
    attribute list (`{: start="3"} <!-- page-start ... -->`) yields two spans
    that touch.
    """
    spans = sorted([(m.start(), m.end()) for m in COMMENT_RE.finditer(text)] +
                   [(m.start(), m.end()) for m in ATTR_RE.finditer(text)] +
                   [(m.start(), m.end()) for m in ANCHOR_RE.finditer(text)])
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [tuple(s) for s in merged]


def md_tokens(text):
    """[(start, end, token, line)] for the words of the prose.

    HTML comments, kramdown block attribute lists, the `<span id>` anchors
    #494 writes and the `[Original PDF]` header are not page text; a token
    inside one is never a candidate and never aligned.
    """
    hidden = _hidden_spans(text)
    toks, h, line, last = [], 0, 1, 0
    for m in re.finditer(r"\S+", text):
        while h < len(hidden) and hidden[h][1] <= m.start():
            h += 1
        if h < len(hidden) and hidden[h][0] <= m.start() < hidden[h][1]:
            continue
        line += text.count("\n", last, m.start())
        last = m.start()
        if line == 1 and text.startswith("[Original PDF]"):
            continue
        if m.group() in ("*[figure]*",) or not plain(m.group()):
            continue
        toks.append((m.start(), m.end(), m.group(), line))
    return toks


def cspell_unknown(path):
    """{(line, col)} cspell reports, 1-based both, as it prints them."""
    try:
        out = subprocess.run(
            ["cspell", "--config", str(REPO_ROOT / "cspell.config.yaml"),
             "--no-progress", "--no-summary", str(path)],
            capture_output=True, text=True, cwd=REPO_ROOT).stdout
    except FileNotFoundError:
        sys.exit("cspell is not on PATH")
    hits = set()
    for m in re.finditer(r":(\d+):(\d+) - (?:Unknown|Forbidden) word", out):
        hits.add((int(m.group(1)), int(m.group(2))))
    return hits


def cspell_words(words):
    """The subset of `words` cspell does not know."""
    if not words:
        return set()
    out = subprocess.run(
        ["cspell", "--config", str(REPO_ROOT / "cspell.config.yaml"),
         "--no-progress", "--no-summary", "--words-only", "--unique", "stdin"],
        input="\n".join(words), capture_output=True, text=True, cwd=REPO_ROOT).stdout
    return set(out.split())


# --- the scan -------------------------------------------------------------

def calibrate_vertical(lines, dark, height, pitch=0.0):
    """Best (scale, offset) mapping text-layer line centres to image ink rows.

    A scan's text layer is not always registered to its image: where it was
    reused from the PDF rather than made against the pixels, as on the
    `ONS_172`-`ONS_185` band (`docs/pdf-sources.md`), its y coordinates can
    drift from the ink. A tile cut on drifted coordinates shows the line above
    and only a sliver of the one it meant.

    **Whether any file in this corpus needs it is undecided.** This was written
    for #389, on the reading that the clipping reported on ONS_175, ONS_176 and
    ONS_178 came from such a drift. #389 as filed is a row-packing bug -- tiles
    overwritten by the row above because the sheet's row pitch was set from
    something other than the tallest tile placed in it -- and measured against
    an OCR oracle over those three files' 490 placeable tiles (#448), the fit
    was putting 30%, 22% and 38% of them on the wrong printed line, where
    plain identity put 2% to 6%. So the fit is kept and guarded, for a file
    that turns out to need it; do not read its presence as evidence that one
    does.

    Recovering the drift costs no eye and no OCR: the layer's line positions
    and the image's ink profile are the same lines, and the transform between
    them is a scale and an offset. `lines` are line *centres* in image pixels,
    `dark` the image's per-row dark counts, `height` its height, `pitch` the
    median spacing between the lines, also in pixels. Returns `(1.0, 0.0)`
    when the layer is already registered -- a fit that does not beat identity
    by CAL_GAIN is not evidence of a drift.

    **Centres, not tops** (#448). This took its reference from the line *tops*
    until a scan whose layer is registered came back fitted `a=1.000,
    b=+23..+39` on sixteen pages, and 401 of ONS_163's 517 placeable tiles were
    cut a line below their word. A text-layer word box is as tall as the font's bounding box,
    so its top sits well above the ink -- about 0.45 of a pitch above it on
    `ONS_163` -- while its centre sits within a few pixels of the ink band's
    centre. Matching tops to ink therefore made a registered page look most of
    a line out, every page by the same amount, and `tile()` applied that
    constant as though it were a displacement. A bias in the model is not a
    drift in the scan; measuring from the centres removes it, and on ONS_163
    the fitted offsets fall from +36 to +6.

    **Whole-line aliasing, and the guard against it.** What is left is a real
    ambiguity: the thing being matched is a periodic comb of text lines, so a
    shift of nearly a whole line still scores almost as well as the true shift,
    the lines landing on their neighbours' ink. CAL_GAIN alone did not reject
    it -- ONS_163's page 3 fitted -79 px against a 40 px pitch, two whole lines.
    So an offset past CAL_NEAR of a pitch has to beat the best fit within that
    band by CAL_ALIAS before it is believed, and the scale term is left free to
    carry a real drift.

    The guard is deliberately *not* "an offset within a few pixels of a
    multiple of the pitch", which is how #448 first put it: ONS_163's +36
    against a 45 px pitch is nine pixels short of one whole line and that form
    would have let every one of them through. What makes an offset suspect is
    being large compared with the pitch at all, because that is the whole range
    over which the comb repeats.

    What the guard does not touch is a drift *down the page* -- the layer
    agreeing with the ink at the top and a line out at the bottom -- because
    that is a scale, and the guard only doubts offsets. That is the shape of
    drift a reused layer produces, and the one case this fit is still here for.
    """
    if len(lines) < 3 or height <= 0:
        return 1.0, 0.0

    # The window is a share of the pitch rather than a fixed five rows: a line
    # of 10 pt type at 300 dpi puts about 18 rows of ink on the page, and a
    # five-row window centred on it reads a fifth of the evidence there is.
    half = max(2, int(CAL_BAND * pitch)) if pitch > 0 else 2

    def score(a, b):
        v = 0
        for c in lines:
            q = int(round(a * c + b))
            if half <= q < height - half:
                v += sum(dark[q - half:q + half + 1])
        return v

    ident = score(1.0, 0.0)
    lim = CAL_NEAR * pitch if pitch > 0 else None
    best = (ident, 1.0, 0)      # int offset: the refine loop below steps in px
    near = (ident, 1.0, 0)      # the best of those inside `lim`
    off = max(1, int(height * CAL_OFFSET))
    step = int(CAL_STEP * 1000)
    for ai in range(-step, step + 1, 2):
        a = 1.0 + ai / 1000.0
        for b in range(-off, off + 1, 2):
            s = score(a, b)
            if s > best[0]:
                best = (s, a, b)
            if lim is not None and abs(b) <= lim and s > near[0]:
                near = (s, a, b)

    def refine(seed, bounded):
        out = seed
        for ai in range(-4, 5):
            a = round(seed[1] + ai / 1000.0, 4)
            for b in range(seed[2] - 2, seed[2] + 3):
                if bounded and abs(b) > lim:
                    continue
                s = score(a, b)
                if s > out[0]:
                    out = (s, a, b)
        return out

    best = refine(best, False)
    if lim is not None:
        near = refine(near, True)
        if abs(best[2]) > lim and best[0] < near[0] * CAL_ALIAS:
            best = near
    if best[0] < ident * CAL_GAIN:
        return 1.0, 0.0
    return best[1], best[2]


class Scan:
    def __init__(self, stem):
        pdf = PDF_DIR / f"{stem}.pdf"
        if not pdf.exists():
            sys.exit(f"no scan for {stem}: {pdf}\nset ONS_ARCHIVE_DIR")
        self.stem = stem
        self.doc = pymupdf.open(pdf)
        self.words = []          # (page, x0, y0, x1, y1, text)
        for p, page in enumerate(self.doc):
            for w in page.get_text("words", sort=False):
                if plain(w[4]):
                    self.words.append((p, *w[:5]))
        self._images = {}
        self._heights = {}
        self._calib = {}
        self._rows = {}
        self._pitch = {}

    def line_height(self, page_no):
        """The page's median word height, in points."""
        if page_no not in self._heights:
            hs = sorted(w[4] - w[2] for w in self.words if w[0] == page_no)
            self._heights[page_no] = hs[len(hs) // 2] if hs else 12.0
        return self._heights[page_no]

    def rows(self, page_no):
        """The page's text-layer line centres, in image pixels.

        Centres rather than tops: a word box is as tall as the font's bounding
        box, so its top sits well above the ink while its centre sits on it.
        That distinction was #448 -- see `calibrate_vertical`.
        """
        if page_no in self._rows:
            return self._rows[page_no]
        got = self.native(page_no)
        ws = [w for w in self.words if w[0] == page_no] if got else []
        if not got or len(ws) < 6:
            self._rows[page_no] = []
            return self._rows[page_no]
        _img, _sx, sy, _ox, oy, _dpi = got
        groups = []
        for y in sorted(((w[2] + w[4]) / 2 - oy) * sy for w in ws):
            if groups and y - groups[-1][-1] < 4:
                groups[-1].append(y)
            else:
                groups.append([y])
        self._rows[page_no] = [sum(g) / len(g) for g in groups if len(g) >= 3]
        return self._rows[page_no]

    def pitch(self, page_no):
        """The median spacing of a page's text lines, in image pixels.

        A two-column page interleaves the two columns' lines, so the plain
        median gap comes out well under the printed pitch -- on ONS_163's
        page 0, 32 px against a printed 45. Counting only gaps wide enough to
        be a line of this page's own type recovers it, and the type size is the
        one thing the layer is reliable about even where its y coordinates are
        not.
        """
        if page_no in self._pitch:
            return self._pitch[page_no]
        rows, got = self.rows(page_no), self.native(page_no)
        self._pitch[page_no] = 0.0
        if got and len(rows) >= 3:
            floor = 0.5 * self.line_height(page_no) * got[2]
            gaps = sorted(b - a for a, b in zip(rows, rows[1:])
                          if floor < b - a < 200)
            if gaps:
                self._pitch[page_no] = gaps[len(gaps) // 2]
        return self._pitch[page_no]

    def weak_pages(self, exact, where, floor=WEAK):
        """Pages too little of whose text layer matched the Markdown exactly.

        Some scans' OCR layers are font-encoded noise (`gSIp[I[FIcp`) on
        whole pages: nothing on them can be placed by the text layer.
        """
        used = {}
        for k in exact:
            p = self.words[where[k][0]][0]
            used[p] = used.get(p, 0) + 1
        total = {}
        for w in self.words:
            total[w[0]] = total.get(w[0], 0) + 1
        return {p for p in range(self.doc.page_count)
                if total.get(p, 0) < 20 or used.get(p, 0) < floor * total[p]}

    def reread(self, pages):
        """Replace those pages' words with tesseract's, from the cached
        `locate_on_page.py` index (built on first use, CPU only)."""
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import locate_on_page
        index = locate_on_page.load_index(self.stem)
        keep = [w for w in self.words if w[0] not in pages]
        for entry in index:
            p = entry["page"]
            if p not in pages:
                continue
            k = 72 / entry["dpi"]
            for w in entry["words"]:
                if plain(w["t"]):
                    keep.append((p, w["x"] * k, w["y"] * k, (w["x"] + w["w"]) * k,
                                 (w["y"] + w["h"]) * k, w["t"]))
        self.words = sorted(keep, key=lambda w: w[0])     # stable: page order only
        self._heights = {}
        self._calib = {}
        self._rows = {}
        self._pitch = {}

    def native(self, page_no):
        """(image, sx, sy, ox, oy, dpi) for the page's pixels, or None.

        `sx`, `sy` are pixels per PDF point and `ox`, `oy` where the image's
        corner sits on the page. A scan with an invisible OCR layer (text
        render mode 3) is cut from its own embedded image when that image is
        placed square; a deskewed one is rendered at the image's own dpi. A
        page whose text is drawn visibly is typeset, not scanned, and is
        rendered: vector glyphs have no native pixels to preserve.
        """
        if page_no in self._images:
            return self._images[page_no]
        page = self.doc[page_no]
        area = page.rect.width * page.rect.height
        best = None
        for info in page.get_image_info(xrefs=True):
            x0, y0, x1, y1 = info["bbox"]
            if (x1 - x0) * (y1 - y0) > 0.8 * area and info["xref"]:
                best = info
        visible = any(t["type"] != 3 for t in page.get_texttrace())
        if best is None and not visible:
            self._images[page_no] = None
            return None
        img = None
        if best and not visible:
            x0, y0, x1, y1 = best["bbox"]
            sx, sy = best["width"] / (x1 - x0), best["height"] / (y1 - y0)
            dpi = round(72 * sx)
            a, b, c, d, _e, _f = best["transform"]
            if abs(b) < 1e-3 and abs(c) < 1e-3 and a > 0 and d > 0 \
                    and page.rotation == 0:
                try:
                    pix = pymupdf.Pixmap(self.doc, best["xref"])
                    if pix.alpha or pix.n != 1:
                        pix = pymupdf.Pixmap(pymupdf.csGRAY, pix)
                    img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                    ox, oy = x0, y0
                except Exception:
                    img = None
        else:
            dpi = 300 if visible else round(72 * best["width"] / (best["bbox"][2] - best["bbox"][0]))
        if img is None:
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
            img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            sx, sy = pix.width / page.rect.width, pix.height / page.rect.height
            ox = oy = 0
        self._images[page_no] = (img, sx, sy, ox, oy, dpi)
        return self._images[page_no]

    def calibration(self, page_no):
        """(scale, offset) from this page's text-layer rows to its image rows.

        Built once per page from the layer's line tops and the image's own ink
        profile. `reread` replaces the words with tesseract's on the pages
        whose layer could not be placed, and those are registered to the image
        already, so the fit returns identity there.

        The rows handed to the fit are the layer lines' *centres*, not their
        tops: see `calibrate_vertical` for why that distinction was #448.
        """
        if page_no in self._calib:
            return self._calib[page_no]
        got = self.native(page_no)
        ws = [w for w in self.words if w[0] == page_no] if got else []
        rows = self.rows(page_no)
        if len(ws) < 6 or len(rows) < 3:
            self._calib[page_no] = (1.0, 0.0)
            return self._calib[page_no]
        img, sx, sy, ox, oy, _dpi = got
        xlo = max(0, int((min(w[1] for w in ws) - ox) * sx))
        xhi = min(img.width, int((max(w[3] for w in ws) - ox) * sx))
        if xhi - xlo < 8:
            self._calib[page_no] = (1.0, 0.0)
            return self._calib[page_no]
        band = img.crop((xlo, 0, xhi, img.height))
        data, bw = band.tobytes(), band.width
        dark = [sum(1 for v in data[y * bw:(y + 1) * bw][::2] if v < 128)
                for y in range(band.height)]
        self._calib[page_no] = calibrate_vertical(
            rows, dark, img.height, self.pitch(page_no))
        return self._calib[page_no]

    def _snap(self, img, sx, sy, ox, oy, box, mark, py0, py1):
        """Move a calibrated crop onto the ink band it covers.

        The fit is good to a few pixels, and a few pixels at the top of a line
        is where an ascender or a macron lives. The marked span's own x range
        says which band in a small window is the word's; a run that does not
        meet the calibrated crop at all means the fit missed, and the crop is
        left where the calibration put it.
        """
        X0 = max(0, int((mark[0] - ox) * sx))
        X1 = min(img.width, int((mark[1] - ox) * sx))
        if X1 - X0 < 4:
            X0 = max(0, int((box[0] - ox) * sx))
            X1 = min(img.width, int((box[2] - ox) * sx))
        if X1 - X0 < 4:
            return py0, py1
        h = max(1.0, py1 - py0)
        lo = max(0, int(py0 - h))
        hi = min(img.height, int(py1 + h))
        if hi - lo < 4:
            return py0, py1
        band = img.crop((X0, lo, X1, hi))
        data, bw = band.tobytes(), band.width
        prof = [sum(1 for v in data[y * bw:(y + 1) * bw] if v < 128)
                for y in range(band.height)]
        runs, start, last = [], None, None
        for i, v in enumerate(prof):
            if v:
                if start is None:
                    start = i
                last = i
            elif start is not None and i - last > 3:
                runs.append((lo + start, lo + last))
                start = None
        if start is not None:
            runs.append((lo + start, lo + last))

        def overlap(r):
            return max(0, min(r[1] + 1, py1) - max(r[0], py0))

        runs = [r for r in runs if r[1] - r[0] >= 2 and overlap(r) > 0]
        if not runs:
            return py0, py1
        r = max(runs, key=lambda r: (overlap(r), r[1] - r[0]))
        pad = max(3.0, SNAP_PAD * h)
        return max(0, r[0] - pad), min(img.height, r[1] + 1 + pad)

    def tile_rows(self, page_no, box, mark, nudge=0.0):
        """The image rows `tile` would cut this box at, or None.

        Split out so the self-check can read the very rows the tile is cut
        from, widened to the whole printed line, rather than something nearby
        (#448).
        """
        got = self.native(page_no)
        if got is None:
            return None
        img, sx, sy, ox, oy, _dpi = got
        a, b = self.calibration(page_no)
        py0 = a * ((box[1] - oy) * sy) + b + nudge
        py1 = a * ((box[3] - oy) * sy) + b + nudge
        py0, py1 = self._snap(img, sx, sy, ox, oy, box, mark, py0, py1)
        if py1 <= py0:
            py1 = py0 + 1
        return py0, py1

    def zoom(self, page_no):
        """The whole-number enlargement to draw a page's tiles at: 1, the
        scan's own pixels, unless `--zoom` asked for more."""
        return ZOOM

    def tile(self, page_no, box, mark, nudge=0.0):
        """A PIL image of `box` (PDF points) at native pixels, with `mark`
        (x0, x1 in points) underlined in a strip below the crop.

        The box is placed by the text layer, which on some scans is not
        registered to the image (#389); `calibration` recovers the drift and
        `_snap` puts the crop on the ink band the marked span belongs to.
        `--zoom n` enlarges by a whole number with nearest-neighbour
        sampling: each scan pixel becomes an exact n-by-n block. It holds
        no value the scan did not, but costs n-squared the image tokens, so
        it is never the default.

        `nudge` moves the crop that many pixels before it is snapped, which is
        how `place()` offers the neighbouring printed line as a candidate when
        the tile as placed does not hold its own word (#448).
        """
        got = self.native(page_no)
        if got is None:
            return None
        img, sx, sy, ox, oy, _dpi = got
        x0, _y0, x1, _y1 = box
        rows = self.tile_rows(page_no, box, mark, nudge)
        if rows is None:
            return None
        py0, py1 = rows
        crop = img.crop((max(0, round((x0 - ox) * sx)),
                         max(0, int(round(py0))),
                         min(img.width, round((x1 - ox) * sx)),
                         min(img.height, int(round(py1)))))
        n = self.zoom(page_no)
        if n > 1:
            crop = crop.resize((crop.width * n, crop.height * n), Image.NEAREST)
        out = Image.new("L", (crop.width, crop.height + MARK_H + 1), 255)
        out.paste(crop, (0, 0))
        left = max(0, round((mark[0] - x0) * sx * n))
        right = min(crop.width, round((mark[1] - x0) * sx * n))
        ImageDraw.Draw(out).rectangle(
            (left, crop.height + 1, max(left + 1, right), crop.height + MARK_H), fill=0)
        return out


# --- the generator proves its own tiles -----------------------------------
#
# #448: `sheets` put most of a file's crops a printed line below the word they
# were labelled with, and nothing in its own output said so. A tile that lands
# on *some* other word looks perfectly legible, so two of four readers answered
# off the sheet and returned confident verdicts about words they had never
# seen. Every reader found the fault and none of the machinery did.
#
# The only honest check is the tile's own pixels against the word it claims,
# because a `get_text(clip=box)` comparison proves the box agrees with the text
# *layer*, and a layer unregistered to its image is the condition at issue. So
# each cut tile is OCR'd and matched against the layer's reading of the
# context either side of the marked span -- the context, not the span, because
# the span is the garble nobody can read yet and that is the whole point of the
# tile. If the context is not there and the neighbouring line's is, the crop is
# re-cut on that line; if nothing matches, the tile is still shown and said to
# be unverified, because an unreadable tile is often the most valuable one.
#
# Tesseract is already this toolchain's second reader (`locate_on_page.py`,
# `punct_candidates.py`). It costs about 20 ms a tile, so a sheet's worth is a
# few seconds; `--no-verify` turns it off.

def ocr_line(img, lang=None):
    """Tesseract's reading of one cut tile, as a single line.

    `lang` defaults at call time rather than at definition time, because
    `--lang` rebinds the module's OCR_LANG and a default bound at import would
    have ignored it. #395 is why the flag exists: `-l eng+tur` read `kuruş` on
    12 of 15 occurrences where plain `eng` did not.
    """
    lang = lang or OCR_LANG
    im = img.resize((img.width * OCR_ZOOM, img.height * OCR_ZOOM)) \
        if OCR_ZOOM > 1 else img
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "tile.png"
        im.save(png)
        out = subprocess.run(["tesseract", str(png), "stdout", "-l", lang,
                              "--psm", "7"], capture_output=True, text=True)
    return out.stdout.strip()


def context_line(scan, cand, dy=0.0):
    """`(x0, x1, text)`: the layer's whole printed line `dy` points below this
    tile's box.

    The tile itself is too small to judge: it is the marked span and one word
    either side, which leaves one or two words to match once the span -- the
    garble nobody can read yet -- is set aside. Measured over ONS_163's 568
    tiles, a one-word test called 19% of correctly placed tiles unproved and
    moved five of them onto a neighbour. The whole line gives eight to twelve
    words for the same single tesseract call, and the strip it is read from is
    thrown away: only the verdict is kept, so this costs no image tokens.

    In layer coordinates, which is the claim the manifest makes, so the check
    does not rest on the calibration it is checking. The line is cut at any gap
    wider than a line's height, which keeps a two-column page's gutter from
    joining the two columns' lines into one.
    """
    page, box, mark = cand["page"], cand["box"], cand["mark"]
    top, bot = box[1] + dy, box[3] + dy
    ws = sorted((w for w in scan.words
                 if w[0] == page
                 and min(w[4], bot) - max(w[2], top) > 0.5 * (w[4] - w[2])),
                key=lambda w: w[1])
    if not ws:
        return None
    here = min(range(len(ws)),
               key=lambda i: abs((ws[i][1] + ws[i][3]) / 2 - (mark[0] + mark[1]) / 2))
    gutter = 1.5 * scan.line_height(page)
    lo = hi = here
    while lo > 0 and ws[lo][1] - ws[lo - 1][3] < gutter:
        lo -= 1
    while hi + 1 < len(ws) and ws[hi + 1][1] - ws[hi][3] < gutter:
        hi += 1
    run = ws[lo:hi + 1]
    return run[0][1], run[-1][3], " ".join(w[5] for w in run)


def holds(text, want):
    """How much of `want` this reading of the page holds, 0.0 to 1.0.

    None when there is nothing to go on. Letters only, and a ratio rather than
    a word count: a crop of a scan read at its own pixels comes back with
    `obverses` as `ovverses`, so an exact-word test would fail the legible
    strips along with the misplaced ones.
    """
    a, b = fold(want), fold(text)
    if len(a) < VERIFY_MIN:
        return None
    if not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def strip_text(scan, cand, line, nudge):
    """Tesseract's reading of the printed line the crop lands on.

    The strip is the tile's own rows widened to `line`'s x range, so the
    reading is of the pixels the tile was cut from and nothing else moves.

    The rows are padded by a share of the pitch rather than of their own
    height, because `_snap` has already pulled them tight around the ink: on a
    150-dpi scan that leaves about ten pixels, and tesseract reads ten pixels
    of a line as nothing at all. An empty reading then let a line three pitches
    away win by default, which moved two correctly placed tiles on ONS_175 and
    ONS_176. Padding to the pitch keeps the margin a reader's eye would have
    and still stops short of the next line.
    """
    got = scan.native(cand["page"])
    if got is None:
        return None
    img, sx, _sy, ox, _oy, _dpi = got
    rows = scan.tile_rows(cand["page"], cand["box"], cand["mark"], nudge)
    if rows is None:
        return None
    py0, py1 = rows
    pitch = scan.pitch(cand["page"])
    pad = max(3, int(STRIP_PAD * pitch)) if pitch else max(2, int(0.1 * (py1 - py0)))
    crop = img.crop((max(0, int((line[0] - ox) * sx)),
                     max(0, int(py0 - pad)),
                     min(img.width, int(round((line[1] - ox) * sx))),
                     min(img.height, int(py1 + pad))))
    if crop.width < 8 or crop.height < 4:
        return None
    return ocr_line(crop)


def place(scan, cand, verify=True):
    """`(image, verdict, nudge)` for one candidate.

    `ok` the crop as calibrated lands on the printed line the text layer says
    it should, `moved` it did not and a neighbouring line matched well enough
    to re-cut there, `unverified` no reading was good enough to say either way,
    `unchecked` there was nothing to check against.

    The test is comparative, not a floor. Two neighbouring lines of English
    prose share most of their letters, so a strip cut a line out still scores
    better than half against the line it claims: on ONS_163 an absolute floor
    passed five of the seven misplaced tiles. What settles it is that the
    strip's reading must match the line the layer names *better than it matches
    that line's neighbours*, which a crop on the wrong line cannot do.

    A move needs more evidence than a pass, because moving a correctly placed
    crop is the worse mistake: it must clear VERIFY_MOVE outright *and* beat
    the placement as cut by VERIFY_EDGE. Anything short of that leaves the crop
    where the calibration put it and says so.
    """
    got = scan.tile(cand["page"], cand["box"], cand["mark"])
    if got is None or not verify:
        return got, "unchecked", 0.0
    line = context_line(scan, cand)
    if line is None or len(fold(line[2])) < VERIFY_MIN:
        return got, "unchecked", 0.0
    pitch = scan.pitch(cand["page"])
    got_px = scan.native(cand["page"])
    step = pitch / got_px[2] if pitch and got_px else 0.0      # points, not px
    near = [context_line(scan, cand, k * step)
            for k in (-1, 1)] if step else []
    near = [n[2] for n in near if n and len(fold(n[2])) >= VERIFY_MIN]

    def judge(nudge):
        """`(own, best-neighbour, read-anything)` for the strip cut at `nudge`."""
        text = strip_text(scan, cand, line, nudge)
        if text is None:
            return None
        mine = holds(text, line[2])
        if mine is None:
            return None
        other = max((holds(text, n) or 0.0 for n in near), default=0.0)
        return mine, other, len(fold(text)) >= VERIFY_MIN

    here = judge(0.0)
    if here is None:
        return got, "unchecked", 0.0
    if here[0] >= VERIFY_HIT and here[0] > here[1]:
        return got, "ok", 0.0
    if not here[2]:
        # Nothing was read where the crop sits. That is no evidence about the
        # placement -- it is the absence of evidence -- and a neighbouring line
        # must not be allowed to win a comparison against silence.
        return got, "unverified", 0.0
    best = (here[0], 0.0)
    for k in VERIFY_STEPS:
        if not pitch:
            break
        got_s = judge(k * pitch)
        if got_s is None:
            continue
        mine, other = got_s[0], got_s[1]
        if mine > best[0] and mine > other:
            best = (mine, k * pitch)
        if mine >= VERIFY_MOVE and mine > other and mine - here[0] >= VERIFY_EDGE:
            break
    if best[1] and best[0] >= VERIFY_MOVE and best[0] - here[0] >= VERIFY_EDGE:
        moved = scan.tile(cand["page"], cand["box"], cand["mark"], best[1])
        if moved is not None:
            return moved, "moved", best[1]
    return got, "unverified", 0.0


# --- candidates -----------------------------------------------------------

REACH = 40              # how far past an unaligned run its words are sought
SMALL = 3               # a replaced run this short is a word-for-word swap


def align(toks, words):
    """md index -> (lo, hi) text-layer words, and the md indices whose match
    is exact.

    Equal runs map one to one. A short replaced run -- `Sasa man` against
    `Sasaman`, `modem` against `modern` -- maps proportionally, which is
    exact for the one-for-one swap and close enough for a split or a join.
    A long one is a passage the two OCRs did not read alike at all (a table,
    a legend, a page whose text layer is font-encoded noise) and maps to
    nothing: a proportional guess there lands on unrelated words.
    """
    a = [fold(t[2]) for t in toks]
    b = [fold(w[5]) for w in words]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    where, exact = {}, set()
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                where[i1 + k] = (j1 + k, j1 + k + 1)
                exact.add(i1 + k)
        elif op == "replace" and i2 - i1 <= SMALL and j2 - j1 <= SMALL:
            n, m = i2 - i1, j2 - j1
            for k in range(n):
                lo = j1 + (k * m) // n
                hi = max(lo + 1, j1 + ((k + 1) * m + n - 1) // n)
                where[i1 + k] = (lo, hi)
        elif op in ("replace", "delete"):
            pin(a, b, i1, i2, max(0, j1 - REACH), min(len(b), j2 + REACH),
                where, exact)
    return where, exact


def pin(a, b, i1, i2, j1, j2, where, exact):
    """Place what can be placed inside a long unaligned run.

    Columns the two OCRs read in a different order (a masthead, a two-column
    page) leave a run the diff cannot align, though most of its words are
    there. A word is pinned where its two neighbours sit either side of one
    word in the text layer, once only in reach; a word the two read alike
    is then exact.
    """
    trio = {}
    for j in range(max(1, j1), min(len(b) - 1, j2)):
        trio.setdefault((b[j - 1], b[j + 1]), []).append(j)
    for k in range(max(1, i1), min(len(a) - 1, i2)):
        if k in where:
            continue
        hits = trio.get((a[k - 1], a[k + 1]), [])
        if len(hits) == 1:
            where[k] = (hits[0], hits[0] + 1)
            if a[k] == b[hits[0]]:
                exact.add(k)


def same_line(u, v):
    h = min(u[4] - u[2], v[4] - v[2])
    return u[0] == v[0] and abs(u[2] - v[2]) < 0.6 * h


def bracket(scan, toks, exact, where, span):
    """(page, box, mark) for a span with no reading of its own in the text
    layer, from the exactly-matched words either side of it on its line.

    Without both neighbours on one printed line the crop would be a guess,
    and a crop of the wrong words is worse than none.
    """
    k0, k1 = span[0], span[-1]
    p = next((k for k in range(k0 - 1, max(-1, k0 - 6), -1) if k in exact), None)
    q = next((k for k in range(k1 + 1, min(len(toks), k1 + 6)) if k in exact), None)
    if p is None or q is None:
        return None
    u, v = scan.words[where[p][0]], scan.words[where[q][0]]
    if not same_line(u, v) or v[1] <= u[3]:
        return None
    box = (u[1], min(u[2], v[2]), v[3], max(u[4], v[4]))
    return u[0], box, (u[3] + 1, v[1] - 1)


EXIT_BORN_DIGITAL = 2
EXIT_SKIPPED_MOST = 3
EXIT_MISPLACED = 4

# The buckets that hold words nobody has looked at. `foreign` is not one of
# them: a word is only counted there when its line already carries a
# `script-ok`/`script-guess`/`script-deferred` marker, so a reader has been
# past it. `weak` and `tokens` are not buckets at all.
WARN_BUCKETS = ("agreed", "pdf garble", "unplaced")

# The in-file markers that settle a **Latin-script** token for this screen,
# and the reason the `script-*` check above is not the whole story (#521,
# option 3). That check sits inside `if foreign(tok):`, so until now a Latin
# token reached no route at all -- and on a Latin file that is every finding
# the screen produces. These three are token-scoped, which is what makes them
# safe to honour here: `marker_vocab.arguments` returns the token a marker
# names, and only a candidate equal to one of them is skipped. A line-scoped
# marker would silence a whole paragraph, `pdfmd` having flattened one onto
# each line.
#
# * `glyph-ok`       -- the token is what the page prints.
# * `glyph-deferred` -- the token is wrong and the repair has been declined.
# * `source-typo`    -- the page is wrong and our file is faithful to it.
#
# The last two are verdicts about a reading that will not change, so a tile
# comparing it against the layer disagrees forever; the first is the reading
# itself. None of them is this screen's to write, which is the other half of
# why honouring them cannot let it except itself quiet: every one was written
# by a reader with the page in front of them.
MARKER_NAMES = ("glyph-ok", "glyph-deferred", "source-typo")


def edgeless(word):
    """`word` without the quote marks at either end -- #404's rule, reused.

    `md_tokens` cuts on whitespace, so the token here is `'Farshi'` where the
    marker was written `glyph-ok Farshi` from a span that had none. Only the
    edges are touched, so `al-Mada'in` keeps its own apostrophe.

    Nothing else is stripped. A tile's span is the whole whitespace run --
    `illus.).` is one token -- and `glyph-ok illus` is a verdict about a word,
    not about the marks beside it, which is the same argument that keeps a
    word marker from retiring a `GLUE` finding (`docs/ocr-conventions.md`,
    "Token edges"). A reader who means the punctuation writes the token the
    file holds.
    """
    return word.strip("'\u2019\u2018\"\u201c\u201d")

# Of those, the ones that set the exit status. `pdf garble` warns but does not
# gate: it is the largest bucket on most scanned files, so gating on it would
# make a non-zero status the ordinary outcome and teach a pass to ignore it.
# What that bucket is really measuring -- how often the text layer, not the
# Markdown, is the garbled one -- has not been sized yet, and until it has,
# a stop is not the honest thing to report about it.
GATE_BUCKETS = ("agreed", "unplaced")


# Of the words the round had an opinion about, the share the two readings
# agree is a non-word -- which is the one number that says whether the second
# round is worth running on a file.
OPINIONATED = ("agreed", "disagree", "pdf garble")

# Above this share the second round is where nearly all of a file's findings
# are; below it, it costs more than it recovers. Measured, not chosen: run
# `tools/tally_tiles_skip.py DEFAULT_SWEEP AGREED_SWEEP` over two corpus
# sweeps and it prints the threshold that best separates the files the flags
# help from the files they hurt. Re-derive it from that rather than trusting
# this line -- the corpus drifts, and the figure is a property of the corpus
# and not of the arithmetic.
SECOND_ROUND_SHARE = 0.30


def agree_share(stats):
    """The share of opinionated words the two readings agree is a non-word.

    Pure, and the screen's own copy of what `tools/tally_tiles_skip.py`
    computes from a sweep: high means the text layer is not an independent
    reading of the page but close to a copy of what the Markdown holds, so
    agreeing with it is one document read twice.

    0.0 when the round had no opinion about anything, and 0.0 under
    `--agreed` as well, where the agreement bucket is empty by construction --
    those words are tiled rather than skipped. Both are the answer that stops
    this recommending a round that is already being run.
    """
    opinionated = sum(stats.get(b, 0) for b in OPINIONATED)
    return stats.get("agreed", 0) / opinionated if opinionated else 0.0


def blind_counts(stats, n_tiles):
    """`(blind, screened-over)` for the `# blind n of m` line `rows` writes.

    Pure, and separate from the printing for the same reason `skip_verdict`
    is: this is the arithmetic a `screens.tsv` row is read through, and
    getting it wrong writes a number that looks like a measurement.

    The numerator is GATE_BUCKETS -- the words this screen had an opinion
    about and showed nobody. The denominator adds the tiles and nothing else,
    so the share is of what the screen screens rather than of the file: a file
    has tens of thousands of words this screen never had a view on, and
    counting those would put the same near-100% on every row in the corpus,
    which is a constant and not a measurement (#363).

    `pdf garble` is outside both. There the screen reached a verdict -- the
    garble is the text layer's, not ours -- rather than going blind, and
    #345's third point is whether that verdict holds. `foreign` is outside for
    the plainer reason that those lines carry a marker: someone has read them.
    """
    blind = sum(stats.get(b, 0) for b in GATE_BUCKETS)
    return blind, blind + n_tiles


def stats_line(stem, stats, n_tiles, layer_garble=False):
    """The round's one-line report, with both units named (#379).

    `n_tiles` counts spans -- neighbouring suspect words are cut as one tile,
    because a reader settles `Sasa man` as one word -- and every bucket in the
    parenthetical counts words. The line used to print the word counts in
    parentheses under the span count, which read as a breakdown of it, and on
    48 files the parenthetical was visibly larger than its headline. Naming
    the suspect population, and choosing the buckets so they sum to that
    number, keeps the two units from being mistaken for one another.

    `layer_garble` is the one mode that moves a bucket across the line: those
    words are tiled rather than skipped, so they join the suspect population
    and leave the skip list. Without that, the headline could exceed the
    population it says it came from, which is this issue again.
    """
    buckets = [("cspell", stats["cspell"]),
               ("OCRs disagree", stats["disagree"])]
    skipped = [f"both OCRs agree {stats['agreed']}",
               f"foreign script {stats['foreign']} (already marked)"]
    if layer_garble:
        buckets.append(("text layer garbled", stats["pdf garble"]))
    else:
        skipped.append(f"text layer garbled {stats['pdf garble']}")
    skipped.append(f"unplaced {stats['unplaced']}")
    # Last, and with `.get`: every sweep under `~/personal/ons-sweeps/` was
    # taken before this bucket existed, and `tools/tally_tiles_skip.py` reads
    # those files. Its pattern is unanchored and ends at `unplaced`, so a
    # bucket appended here leaves them parseable (#521).
    #
    # It counts **words skipped**, exactly as `foreign script n (already
    # marked)` beside it does, and not tiles withheld -- the skip is taken
    # before the gates that decide whether a word was going to be tiled at
    # all. So it is not the amount by which this row fell when the route was
    # added, and is much larger than it: most marked tokens are words no
    # round would have tiled. Every bucket in the skip list reads this way;
    # the one number that is tiles is the headline.
    skipped.append(f"marked {stats.get('marked', 0)}")
    suspects = sum(n for _, n in buckets)
    line = (f"{stem}: {stats['tokens']} words; tiles {n_tiles} from "
            f"{suspects} suspect words "
            f"({', '.join(f'{name} {n}' for name, n in buckets)}); "
            f"skipped: {', '.join(skipped)}")
    if stats["weak"]:
        line += f"; tesseract boxes on p{','.join(map(str, stats['weak']))}"
    return line


def skip_verdict(stats, n_tiles):
    """What the round skipped, and whether that invalidates it.

    Pure: a stats dict and a tile count in, warning lines and an exit status
    out. Every bucket in WARN_BUCKETS that outweighs the tiles is named;
    `code` is EXIT_SKIPPED_MOST when one of the narrower GATE_BUCKETS does,
    which means the round covered under half the words it had an opinion
    about for a reason that is this screen's own doing.
    """
    warn = []
    agreed = stats.get("agreed", 0)
    if agreed:
        share = agree_share(stats)
        where = (f"{agreed} non-word(s) skipped because both OCRs agree -- "
                 f"{share:.0%} of the words this round had an opinion about.")
        if share >= SECOND_ROUND_SHARE:
            warn.append(
                f"{where} Over {SECOND_ROUND_SHARE:.0%}, which means the text "
                f"layer is close to a copy of the Markdown rather than an "
                f"independent reading, so agreeing with it is one document "
                f"read twice. **Run `--agreed --only-spell` on this file**: "
                f"that is where nearly all of its findings are.")
        else:
            warn.append(
                f"{where} Under {SECOND_ROUND_SHARE:.0%}, so the two readings "
                f"are independent here and their agreement is evidence. "
                f"`--agreed --only-spell` would cost this file more than it "
                f"recovers, because `--only-spell` discards the bare "
                f"disagreements that are most of what this round found. A "
                f"note, not a recommendation.")
    over = [b for b in WARN_BUCKETS if stats.get(b, 0) > n_tiles]
    for bucket in over:
        warn.append(
            f"skipped {stats[bucket]} word(s) as `{bucket}`, more than the "
            f"{n_tiles} tiled: this round looked at under half of what it could.")
    gated = [b for b in over if b in GATE_BUCKETS]
    return warn, (EXIT_SKIPPED_MOST if gated else 0)


def candidates(stem, agreed=False, tesseract=True, layer_garble=False):
    path = REPO_ROOT / "jons" / f"{stem}.md"
    text = path.read_text(encoding="utf-8")
    toks = md_tokens(text)
    scan = Scan(stem)
    where, exact = align(toks, scan.words)
    if tesseract:
        weak = scan.weak_pages(exact, where)
        if weak:
            scan.reread(weak)
            where, exact = align(toks, scan.words)
    else:
        weak = set()
    line_starts = [0] + [m.end() for m in re.finditer("\n", text)]
    starts = [t[0] for t in toks]
    spell = set()
    for line, col in cspell_unknown(path):
        off = line_starts[line - 1] + col - 1
        k = bisect.bisect_right(starts, off) - 1
        if 0 <= k < len(toks) and toks[k][0] <= off < toks[k][1]:
            spell.add(k)

    stats = {"weak": sorted(weak), "tokens": len(toks), "foreign": 0, "agreed": 0,
             "cspell": 0, "disagree": 0, "pdf garble": 0, "unplaced": 0,
             "marked": 0}
    # The token-scoped verdicts already written on each line, read once per
    # line rather than once per token: a line carrying no comment cannot carry
    # a marker, and most lines do not.
    md_lines = text.split("\n")
    classes = marker_vocab.class_names() if marker_vocab is not None else set()
    settled_on = {}
    for n, raw in enumerate(md_lines, 1):
        if "<!--" not in raw or marker_vocab is None:
            continue
        # `class_names()` holds back the arguments that name a *class* rather
        # than a token -- `glyph-ok WELD`, `glyph-ok quote-star` -- which
        # settle a kind of finding on their line and not a word. A tile is a
        # word, so a class label is not an answer about one. The same filter
        # `detect_confused_glyphs.stale_markers` applies, for the same reason.
        args = {edgeless(a) for a in marker_vocab.arguments(raw, MARKER_NAMES)
                if a not in classes}
        if args:
            settled_on[n] = args
    pending = []
    for k, (s, e, tok, line) in enumerate(toks):
        if foreign(tok):
            # A reading already marked script-ok/guess/deferred has been
            # looked at; raw foreign-script OCR has not, and is tiled like
            # any other garble.
            ls = text.rfind("\n", 0, s) + 1
            le = text.find("\n", s)
            if "<!-- script-" in text[ls:le if le >= 0 else len(text)]:
                stats["foreign"] += 1
                continue
            if k not in spell:
                spell.add(k)
        elif edgeless(tok) in settled_on.get(line, ()):
            # MARKER_NAMES: a Latin token a reader has already settled on this
            # line. Counted rather than dropped, for the reason every bucket
            # here is counted -- a skip nobody can see is a screen excepting
            # itself quiet.
            stats["marked"] += 1
            continue
        pdf = (" ".join(w[5] for w in scan.words[slice(*where[k])])
               if k in where else None)
        if k in exact:
            # Both engines read the same letters, and a non-word they agree
            # on is probably printed that way.
            if k in spell and not agreed:
                stats["agreed"] += 1
                continue
            if k not in spell:
                continue
        elif k not in spell:
            if pdf is None or plain(tok).lower() == plain(pdf).lower():
                continue    # unaligned, or a difference of case alone
        pending.append((k, pdf))

    # A real word in the Markdown against a non-word in the text layer is
    # the text layer's garble, not ours. A real word against another real
    # word is the confusion cspell cannot see, and stays. Lowercased, since
    # cspell splits `earUer` at the capital and passes both halves.
    def letters(pdf):
        return re.findall(r"[^\W\d_]+", pdf.lower())
    unknown = cspell_words(sorted({w for k, pdf in pending if k not in spell
                                   for w in letters(pdf)}))
    sus = []
    for k, pdf in pending:
        if k in spell:
            stats["cspell"] += 1
        elif any(w in unknown for w in letters(pdf)) \
                or not re.search(r"[^\W\d_]", pdf):
            stats["pdf garble"] += 1
            if not layer_garble:
                continue
        else:
            stats["disagree"] += 1
        sus.append(k)

    # Neighbouring suspects become one span: a reader settles `Sasa man` as
    # one word, not two.
    spans = []
    for k in sus:
        if spans and k == spans[-1][-1] + 1 and toks[k][3] == toks[spans[-1][-1]][3]:
            spans[-1].append(k)
        else:
            spans.append([k])

    out = []
    for span in spans:
        core = [j for k in span if k in where for j in range(*where[k])]
        placed = None
        if core and all(scan.words[j][0] == scan.words[core[0]][0] for j in core) \
                and all(same_line(scan.words[core[0]], scan.words[j]) for j in core):
            page = scan.words[core[0]][0]
            cb = [scan.words[j] for j in core]
            mark = (min(b[1] for b in cb), max(b[3] for b in cb))
            nb = [scan.words[where[k][0]] for k in (span[0] - 1, span[-1] + 1)
                  if k in exact and same_line(scan.words[where[k][0]], cb[0])]
            boxes = cb + nb
            # The height comes from the neighbours both OCRs agree on when
            # there are any: a garbled word's own box is as unreliable as
            # its letters, and has been seen to sit between printed lines.
            rows = nb or cb
            box = (min(b[1] for b in boxes), min(b[2] for b in rows),
                   max(b[3] for b in boxes), max(b[4] for b in rows))
            if box[3] - box[1] <= TALL * scan.line_height(page):
                placed = (page, box, mark, " ".join(b[5] for b in cb))
        else:
            got = bracket(scan, toks, exact, where, span)
            if got:
                placed = (*got, None)
        if placed is None:
            stats["unplaced"] += 1
            continue
        page, box, mark, pdf = placed
        h = box[3] - box[1]
        box = (box[0] - 4 * PAD * h, box[1] - PAD * h,
               box[2] + 4 * PAD * h, box[3] + PAD * h)
        s, e = toks[span[0]][0], toks[span[-1]][1]
        out.append({
            "line": toks[span[0]][3], "start": s, "end": e,
            "md": text[s:e], "pdf": pdf,
            "spell": any(k in spell for k in span),
            "page": page, "box": box, "mark": mark,
        })
    return scan, out, stats


# --- sheets ---------------------------------------------------------------

def cut(scan, cands, verify=True):
    """`(tiles, blank, checks)`: every candidate cut, proved, and counted.

    Separate from `pack` so that the run can be refused before a sheet is
    written: a reader given a sheet reads it, and #448 is what that costs when
    the crops are wrong. `checks` tallies `place`'s verdicts.
    """
    tiles, blank, checks = [], [], {}
    for c in cands:
        got, verdict, nudge = place(scan, c, verify)
        if got is None:
            continue
        body = got.crop((0, 0, got.width, got.height - MARK_H - 1))
        dark = sum(body.point(lambda v: 255 if v < 128 else 0).histogram()[255:])
        if dark < INK * body.width * body.height:
            blank.append(c)     # the box landed between printed lines
            continue
        checks[verdict] = checks.get(verdict, 0) + 1
        tiles.append((dict(c, verify=verdict, nudge=round(nudge, 1)), got))
    return tiles, blank, checks


def placement_verdict(checks):
    """What the self-check found, and whether a sheet may be written.

    Pure, like `skip_verdict`: a tally in, report lines and an exit status out.
    A tile that had to be moved to find its word is a tile the calibration
    placed wrongly, so when those outnumber the ones it placed rightly the fit
    is wrong for the file rather than for a few lines -- and a corrected sheet
    built on a wrong fit is not something to hand a reader without saying so.
    `unverified` does not count against the fit: on a scanned file a crop whose
    context tesseract cannot read is ordinary, and withholding it would throw
    away the hardest tiles, which are the ones worth an eye.
    """
    ok, moved = checks.get("ok", 0), checks.get("moved", 0)
    lines = []
    if ok or moved or checks.get("unverified"):
        lines.append(
            f"self-check: {ok} tile(s) hold their word where the text layer "
            f"puts it, {moved} moved to the neighbouring printed line, "
            f"{checks.get('unverified', 0)} unverified, "
            f"{checks.get('unchecked', 0)} with no context word to check")
    if moved and ok + moved and ok / (ok + moved) < PLACEMENT_FLOOR:
        lines.append(
            f"WARNING: {moved} of {ok + moved} proved tiles were on the wrong "
            f"printed line, so the vertical calibration is wrong for this file "
            f"and not merely for a few lines (#448). No sheet written. Re-run "
            f"with --no-verify to get them anyway.")
        return lines, EXIT_MISPLACED
    return lines, 0


def pack(tiles, stem, outdir):
    """Shelf-pack the tiles onto sheets no side of which exceeds SHEET_SIDE."""
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob(f"{stem}-*.png"):
        old.unlink()
    sheets, manifest = [], []
    sheet_no, x, y, shelf, placed = 0, 0, 0, 0, []

    def flush():
        nonlocal sheet_no, placed
        if not placed:
            return
        h = max(py + im.height for _l, _px, py, im in placed)
        w = max(px + LABEL_W + im.width for _l, px, py, im in placed)
        sheet = Image.new("L", (w, h), 255)
        draw = ImageDraw.Draw(sheet)
        for label, px, py, im in placed:
            sheet.paste(im, (px + LABEL_W, py))
            draw.text((px + 2, py + max(0, im.height // 2 - LABEL_PT // 2)),
                      label, fill=0, font=FONT)
            draw.line((px, py + im.height + GAP // 2,
                       px + LABEL_W + im.width, py + im.height + GAP // 2), fill=200)
        out = outdir / f"{stem}-{sheet_no + 1}.png"
        sheet.save(out, optimize=True)
        sheets.append(out)
        sheet_no += 1
        placed = []

    letters = "abcdefghijklmnopqrstuvwxyz"
    n_on_sheet = 0
    for c, im in tiles:
        im = im.crop((0, 0, min(im.width, SHEET_SIDE - LABEL_W), im.height))
        need = LABEL_W + im.width
        if x + need > SHEET_SIDE:
            x, y, shelf = 0, y + shelf + GAP, 0
        if y + im.height > SHEET_SIDE:
            flush()
            x, y, shelf, n_on_sheet = 0, 0, 0, 0
        label = f"{letters[sheet_no % 26]}{n_on_sheet + 1}"
        n_on_sheet += 1
        placed.append((label, x, y, im))
        manifest.append(dict(c, id=label, sheet=sheet_no + 1))
        x += need + GAP
        shelf = max(shelf, im.height)
    flush()
    (outdir / f"{stem}.json").write_text(json.dumps(manifest, indent=0))
    return sheets, manifest


def show(m):
    """One manifest line: the Markdown span, and the text layer's if different."""
    if m["pdf"] is None:
        alt = "  pdf:-"
    else:
        alt = "" if plain(m["pdf"]) == plain(m["md"]) else f"  pdf:{m['pdf']}"
    note = ""
    if m.get("verify") == "moved":
        note = f"  [moved {m['nudge']:+.0f}px onto its own line]"
    elif m.get("verify") == "unverified":
        note = "  [unverified: tesseract did not find this tile's context]"
    return f"{m['id']} L{m['line']} «{m['md']}»{alt}{note}"


# --- replies --------------------------------------------------------------

def edits(stem, replies, outdir):
    """`old => new` lines for apply_edits.py, one per changed Markdown line.

    Every reply is applied to a copy of the file first, last span first so
    the manifest's offsets stay good, and each changed line is then written
    out whole. Two readings on one line therefore make one edit, not two
    that overlap. Besides tile IDs a reply may name a line directly,
    `L486 ^jJï => قلوغ`, for a reading the eye found next to a tile: its
    `old` must occur on that line exactly once.
    """
    text = (REPO_ROOT / "jons" / f"{stem}.md").read_text(encoding="utf-8")
    man = {m["id"]: m for m in json.loads((outdir / f"{stem}.json").read_text())}
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    spans, unread, bad = {}, [], 0
    for raw in replies:
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        tid, _, reading = line.strip().partition(" ")
        said = None
        # `a7 Sasa man => Sasaman` names the span it means to replace, which
        # catches a reply written against an older manifest.
        if " => " in reading:
            said, reading = reading.split(" => ", 1)
            said = said.strip()
        if re.fullmatch(r"L\d+", tid):
            n = int(tid[1:])
            body = text[starts[n - 1]:starts[n] - 1 if n < len(starts) else len(text)]
            if said is None or body.count(said) != 1:
                print(f"# {tid}: «{said}» is not on that line exactly once", file=sys.stderr)
                bad += 1
                continue
            s0 = starts[n - 1] + body.index(said)
            spans[(s0, s0 + len(said))] = (tid, reading.strip())
            continue
        if tid not in man:
            print(f"# unknown id {tid}", file=sys.stderr)
            bad += 1
            continue
        m = man[tid]
        if said is not None and said != m["md"]:
            print(f"# {tid} is «{m['md']}» in the manifest, not «{said}»; skipped",
                  file=sys.stderr)
            bad += 1
            continue
        if reading.strip() == "?":
            unread.append(m)
            continue
        if text[m["start"]:m["end"]] != m["md"]:
            print(f"# {tid}: the file changed since the sheets were cut", file=sys.stderr)
            bad += 1
            continue
        spans[(m["start"], m["end"])] = (tid, reading.strip())

    order = sorted(spans)
    for (s0, e0), (s1, _e1) in zip(order, order[1:]):
        if s1 < e0:
            sys.exit(f"{spans[(s0, e0)][0]} and {spans[(s1, _e1)][0]} overlap; "
                     f"merge them into one reply")
    new = text
    for s0, e0 in reversed(order):
        new = new[:s0] + spans[(s0, e0)][1] + new[e0:]
    a, b = text.split("\n"), new.split("\n")
    if len(a) != len(b):
        sys.exit("a reading holds a line break; nothing written")
    out = []
    for n, (x, y) in enumerate(zip(a, b), 1):
        if x == y:
            continue
        if text.count(x) != 1:
            print(f"# L{n} repeats verbatim elsewhere; edit it by hand", file=sys.stderr)
            bad += 1
            continue
        out.append(f"{x} => {y}")
    for m in unread:
        out.append(f"# unread {m['id']} L{m['line']} {m['md']}")
    if bad:
        print(f"# {bad} reply(ies) not used", file=sys.stderr)
    return out


def main(argv=None):
    global ZOOM, OCR_LANG
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("candidates", "sheets", "edits", "rows"))
    ap.add_argument("stem")
    ap.add_argument("replies", nargs="?", help="for `edits`: replies file (default stdin)")
    ap.add_argument("--agreed", action="store_true",
                    help="also tile non-words both OCRs read identically")
    ap.add_argument("--only-spell", action="store_true",
                    help="tile only cspell hits, not bare OCR disagreements")
    ap.add_argument("--layer-garble", action="store_true",
                    help="also tile the words skipped as `text layer garbled`,\n"
                         "where our word is one cspell knows and the text\n"
                         "layer's is not. The skip is a verdict -- the garble is\n"
                         "the layer's, not ours -- and this is how to check it")
    ap.add_argument("--no-tesseract", action="store_true",
                    help="never fall back to tesseract's boxes for pages whose\n"
                         "text layer does not match the Markdown")
    ap.add_argument("--no-verify", action="store_true",
                    help="do not OCR each cut tile to prove it holds the word\n"
                         "it is labelled with (#448). Faster, and blind to the\n"
                         "one fault a reader cannot report, because a crop that\n"
                         "lands on some other word still looks legible")
    ap.add_argument("--lang", default=OCR_LANG,
                    help=f"tesseract language(s) for the self-check "
                         f"(default {OCR_LANG}; $ONS_TESS_LANG sets it)")
    ap.add_argument("--zoom", type=int, default=1,
                    help="draw each scan pixel n-by-n (nearest-neighbour);\n"
                         "costs n-squared the tokens (default 1)")
    ap.add_argument("--anyway", action="store_true",
                    help="tile a born-digital file regardless")
    ap.add_argument("--out", type=Path, help=f"default {OUT_ROOT}/<STEM>")
    args = ap.parse_args(argv)
    stem = Path(args.stem).stem
    ZOOM = max(1, args.zoom)
    OCR_LANG = args.lang
    outdir = args.out or OUT_ROOT / stem

    if args.cmd == "edits":
        with open(args.replies, encoding="utf-8") if args.replies else sys.stdin as fh:
            print("\n".join(edits(stem, fh, outdir)))
        return 0

    rows = args.cmd == "rows"
    # `rows` is survey.py's mode, and survey.py reads a screen by its exit
    # code: 0 clean, 1 has findings, anything else "measured nothing", with
    # the reason taken from stderr (#300). So in this mode an unreachable
    # input is EXIT_BORN_DIGITAL -- which is survey's 2 -- and said on stderr,
    # and EXIT_SKIPPED_MOST is never returned: a round that skipped half the
    # file still measured it, and a survey row is not the place that stop
    # belongs. `candidates` keeps the louder contract.
    if rows:
        md = REPO_ROOT / "jons" / f"{stem}.md"
        if not md.is_file():
            print(f"no such file: {md}", file=sys.stderr)
            return EXIT_BORN_DIGITAL
        if not (PDF_DIR / f"{stem}.pdf").is_file():
            print(f"no scan for {stem}: {PDF_DIR / (stem + '.pdf')}; "
                  f"set ONS_ARCHIVE_DIR", file=sys.stderr)
            return EXIT_BORN_DIGITAL

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import classify_source
    verdict, note = classify_source.classify(PDF_DIR / f"{stem}.pdf")
    if verdict == "BORN-DIGITAL" and not args.anyway:
        print(f"{stem}: {verdict} ({note}). Its text was never OCR'd, so a "
              f"disagreement with the Markdown is pdfmd's, not the page's. "
              f"Pass --anyway to tile it regardless.",
              file=sys.stderr if rows else sys.stdout)
        return EXIT_BORN_DIGITAL
    scan, cands, stats = candidates(stem, args.agreed, not args.no_tesseract,
                                    args.layer_garble)
    if args.only_spell:
        if args.layer_garble:
            sys.exit("--only-spell discards every --layer-garble word: ours is a "
                     "word cspell knows, which is what --only-spell filters out")
        cands = [c for c in cands if c["spell"]]
    # The class verdict, after the per-token markers above and in every mode
    # (#521). `sheets` wants it as much as `rows` does: a reader handed a tile
    # somebody has already read against the page is the cost this table exists
    # to stop paying twice. The subject is our own reading -- `c["md"]` -- so a
    # row is written round the word the file holds, which is how the rows in
    # the table were written; `page` is the PDF page the tile was cut from.
    excepted, stale = [], []
    if exceptions_tsv is not None:
        cands, excepted, stale = exceptions_tsv.settle(
            cands, lambda c: c["md"], "tiles", stem, page=lambda c: c["page"])
    # The round's arithmetic counts an excepted tile, and the worklist does
    # not. An exception is a word this screen had an opinion about and reached
    # a verdict on, so it belongs with the tiles in every ratio here -- the
    # skip warnings compare a bucket against what the round looked at, and the
    # blind share's denominator is what the screen screens (#362). Taking them
    # out would shrink that denominator and print a louder blind share on a
    # file somebody has finished reading, which is the opposite of the truth.
    # The split is on the `# excepted n <stem>` line, where `survey.py` reads
    # it into a column of its own.
    n_round = len(cands) + len(excepted)
    print(("# " if rows else "")
          + stats_line(stem, stats, n_round, args.layer_garble))
    warn, code = skip_verdict(stats, n_round)
    for w in warn:
        print(f"{'# ' if rows else ''}{stem}: WARNING: {w}")
    if rows:
        # One line a tile, in the three tab-separated fields the other screens
        # write: the stem, where it is, and what is suspect about it.
        for c in cands:
            print(f"{stem}\tline {c['line']} {c['md']}"
                  f"\t{'cspell' if c['spell'] else 'disagree'} "
                  f"pdf:{'-' if c['pdf'] is None else c['pdf']} p{c['page']}")
        # Unconditional, for the reason #362 gives: the blind share is what
        # tells a measured 0 in this row from a file the round never looked
        # at. The numerator is GATE_BUCKETS -- the words this screen had an
        # opinion about and showed nobody -- and the denominator adds the
        # tiles, so the share is of what the screen screens and not of the
        # file. `pdf garble` is deliberately outside both: there the screen
        # reached a verdict (the garble is the text layer's), it did not go
        # blind. #345's third point is whether that verdict holds.
        print("# blind {} of {} {}".format(*blind_counts(stats, n_round), stem))
        if excepted:
            # A `#` line: `survey.py` reads it into the `excepted` column and
            # `crop_sheets.py` drops it, so the worklist stays a worklist and
            # the count keeps its exceptions on the record.
            print(f"# excepted {len(excepted)} {stem}")
        if stale:
            exceptions_tsv.report_stale(stale)
        return 1 if (cands or stale) else 0
    if stale:
        exceptions_tsv.report_stale(stale)
    if excepted:
        print(f"{stem}:{exceptions_tsv.summary(excepted)}")
    if args.cmd == "candidates":
        return code
    verify = not args.no_verify
    if verify and not shutil.which("tesseract"):
        print("tesseract not on PATH: cutting the tiles without proving them "
              "(brew install tesseract). #448 is what that misses.",
              file=sys.stderr)
        verify = False
    tiles, blank, checks = cut(scan, cands, verify)
    for c in blank:
        print(f"no ink where the text layer puts L{c['line']} «{c['md']}» (p{c['page']}); not tiled")
    report, placed = placement_verdict(checks)
    for line in report:
        print(f"{stem}: {line}")
    if placed:
        return placed
    sheets, manifest = pack(tiles, stem, outdir)
    res = sorted({scan.native(p)[5] for p in {c["page"] for c in cands}
                  if scan.native(p)})
    zooms = sorted({scan.zoom(c["page"]) for c in cands} - {1})
    print(f"native {', '.join(map(str, res))} dpi"
          + (f" (shown x{zooms[0]}, nearest-neighbour)" if zooms else " (shown at native pixels)")
          + f"; manifest {outdir / (stem + '.json')}")
    for s in sheets:
        w, h = Image.open(s).size
        print(f"{s}  {w}x{h}  ~{w * h // 750} tokens")
    sheet = 0
    for m in manifest:
        if m["sheet"] != sheet:
            sheet = m["sheet"]
            print(f"-- sheet {sheet}")
        print(show(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
