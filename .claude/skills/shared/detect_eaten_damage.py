#!/usr/bin/env python3
"""Runs of a PDF page's text layer that the Markdown's page region has lost.

Every other screen in this repo reads one side. That is why a *deletion*
leaves no finding anywhere (#314):

* `detect_script_garble.py` reads the Markdown. Deleting garble deletes its
  own trigger, so a pass that removed a legend instead of marking it screens
  clean from then on, with nothing to say anything was ever there.
* `detect_figures.py` reads the scan's pixels on purpose, to catch what leaves
  no trace in the text -- but `page_ink()` erases every text-layer word box
  first, so wherever the OCR did lay word boxes over hand-drawn artwork the
  strokes go with them and no region survives to report.
* `detect_tables.py` sees a table that is present. It has no opinion about a
  table that is present with a column missing.

The invariant none of them can state: **every token in a page's text layer
should be accounted for in the Markdown region for that page** -- present,
repaired, or excused by a marker. It is only checkable by comparing the two,
which is this screen.

    detect_eaten_damage.py screen <STEM>
    detect_eaten_damage.py screen --all
    detect_eaten_damage.py rows <STEM>             # survey.py's `eaten` row

## What counts as a finding

A **contiguous run** of text-layer tokens the region does not hold. Contiguity
is the whole test, and it is what makes this cheap enough to run corpus-wide:
an isolated miss is `coms` -> `coins`, ordinary word-level repair and none of
this screen's business, while a run of 26 is a column somebody deleted. Two
further filters, both of which cost findings on purpose:

* **prose fraction <= 0.30.** Tokens of 3+ letters, all alphabetic, holding a
  vowel. A deleted legend, a numeral column or a row of rules scores near
  zero; a paragraph our OCR merely spelled differently scores high and is not
  reported. This is a filter on the run, never on the page -- see the match
  rate below.
* **a run whose letter-spacing undoes to text the region holds.** A text
  layer that reads `t h i r t e e n t h  c e n t u r i e s ,` where the
  Markdown correctly has `thirteenth centuries` is the single largest false
  class -- 83 runs in one file with this test defeated. Joining the run's tokens
  into one word is not enough, because the run spans a word boundary, so the
  test is a substring test against the region with every non-alphanumeric
  squeezed out.

## Two floors, and why neither is a prose floor

A page whose font cmap is dead has a text layer of pure mojibake, and the
first such page met produced a 658-token "finding": nothing was ever there on
that side to lose. Two independent tests catch that, and it takes both:

* **control bytes.** A dead cmap emits C0/C1 controls by the hundred, and
  this is the one test that compares nothing -- measured corpus-wide, such a
  page scores 0.36-0.55 and a page with a working cmap scores 0.00, with
  nothing in between (32 pages of 5,564 over the threshold). It runs first,
  because a comparison can be fooled: `norm`'s NFKC fold maps `²` to `2`, and
  on one mojibake page that was enough bytes matching by luck to carry it
  over the match rate below and offer 19 findings about text that never
  existed.
* **the match rate.** Under ~15% of a page's tokens appearing in the region
  means this screen cannot say anything about the page -- an unreadable text
  layer the controls test did not catch, or a `page-start` marker that has
  put the page in the wrong place.

A *prose* floor on the page would be the obvious guard and is the wrong one:
it suppresses a ruled coin catalogue -- pages of `date | numerals | catalogue
no. | symbol` that are legitimately almost prose-free and still match their
dates and catalogue numbers perfectly well, which is exactly the shape this
screen was written for. The match rate is what tells a catalogue page apart
from an unreadable one; prose-fraction belongs on the run.

The two pull against each other, so both want keeping as fixtures: loosening
the match-rate floor lets the mojibake page back in, and adding a page-level
prose floor silences the catalogue. `docs/skill-list.md` names the files
(#314), along with what a read of 30 findings measured about the rest.

## Page slicing is the weak point

The Markdown is sliced by the `<!-- page-start page=N -->` markers
`shared/page_markers.py` wrote -- corpus-wide and 0-based since #307. Page 0
starts at the top of the file; every other page starts at its marker.

1,599 of the corpus's 4,732 markers (34%) carry a `word=` or `line=` sub-line
offset: `word=W` says the boundary falls W Markdown words into the marker's
line, `line=+L` says the marker had to be moved L lines because the true line
was a table row, a heading or a blank. **This screen honours neither, and
widens the boundary instead**: each page's region is padded by `PAD_LINES`
lines at both ends, which is more than `safe_line()`'s +-5 displacement and
more than the one line a `word=` offset can split. Honouring the offsets
exactly would buy sharper attribution of a run to one of two adjacent pages
and nothing else, because the comparison is a token *set* -- while getting the
arithmetic wrong would move real findings onto the wrong page. The padding
costs sensitivity in one direction only: a run deleted within `PAD_LINES` of a
page boundary can be matched against the neighbouring page's text and go
unreported. False negatives at the seams, never a finding attributed to a page
it did not come from.

A page whose own marker is missing -- a boundary `page_markers.py` skipped
rather than guessed at -- has no region of its own and is reported `UNSLICED`
rather than measured. Its text still pads the neighbour that runs into it,
which again only loses findings.

## What excuses a page

`script-removed`, `script-deferred` and `table-deferred`, the three markers
that record content deliberately not in the file. With a `rect=` (PDF points,
the same convention `detect_figures.py` uses) only the tokens inside the rect
are excused, and the rest of the page is still screened; **without** one the
whole page is excused, because a rectless marker cannot say which part of the
page it meant. That rectless blanket is the defect this screen exists to
catch -- eleven rectless `figure` markers switched the pixel screen off across
three pages of a ruled catalogue, hiding a 456-cell region the pixel screen
had already measured -- so `script-removed` now *requires* `rect=`, and
`detect_script_garble.py screen` reports one without it as outstanding work.

Text inside an HTML comment counts as present. A run quoted in an
`<!-- OCR: ... -->` note or in a `script-removed ... reason=` marker is
recorded in the file, which is what the invariant asks for; reporting it again
would be asking somebody to re-record it.

## What retires a finding

A screen holds no state, so a run read against the page and **rejected**
comes back on every later run and the file's row never reaches zero. Two
answers, and for this screen they are the other way round from the rest of the
repo:

* **the run really was deleted** -> a `script-removed` marker in the Markdown,
  with the `page=` and `rect=` it requires, quoting what the text layer held.
  That is a repair, and it belongs in the file.
* **the finding is wrong about the page** -> a row in `docs/exceptions.tsv`
  under the screen name `eaten`, matched against the run's text. **Not** an
  in-file marker, which is what every other screen here prefers. The
  reasoning is the corpus rather than the mechanism: there are over a thousand
  of these, each a rect and a paragraph of why, and the Markdown is read by
  more than people now -- a file carrying a hundred comment blocks about
  runs that were never missing is a worse input to the next reader, human or
  machine, than a table beside it. The run's text is also the **stable** key,
  because it comes from the PDF text layer, which no later pass rewrites.

Both halves are reported and neither is subtracted: `screen` prints
`[N excepted: ...]` beside the measured count, `rows` prints
`# excepted N <stem>` for `survey.py`'s `excepted` column, and a row matching
nothing is `STALE` on stderr in both modes -- an exception granted to text
that is no longer there.

## Why the artwork class is not separable from the PDF's images

About a sixth of this screen's findings are the OCR making words out of a
halftone photograph, a coin plate or a hand-lettered legend facsimile: real
tokens in the text layer, correctly absent from the Markdown. The obvious
cheap test is geometric -- ask PyMuPDF whether a run's rect falls inside an
embedded image that is *not* the full-page scan, which costs no rasterising.
**It does not work on this corpus, and the measurement is recorded here so
that nobody builds it twice.** Over the 470 pages that carry a run:

* 390 hold exactly one image, and it is the page scan (area fraction 1.00, or
  a shade over where the scan overhangs the trim). A photograph on such a page
  is ink *inside* that one image and has no bbox of its own.
* 24 hold no image at all.
* the rest hold hundreds to thousands of sub-1% tiles -- 10,368 on one page --
  which are halftone cells and glyph bitmaps, not figures.

The area-fraction histogram over those pages is `{0.0: 95286, 0.1: 21,
0.5: 1, 1.0: 380}`. The figure-sized middle of the distribution is **empty**,
so there is no cutoff to look for: containment against what is actually there
retires 2 runs of 955, and one of those two is a 10-token run overlapping a
tile 1.3% of the page -- coincidence, not artwork. Localising a photograph
inside a page scan means reading pixels, which is `detect_figures.py`'s job
and `crop_sheets.py`'s cost.

What must **not** be done instead is excusing a page because it carries a
`figure` marker. See "What excuses a page" above: a rectless marker blanketing
its page is the defect this screen was built to catch, and the motivating case
in #314 has rectless `figure` markers on the very pages whose catalogue was
eaten.

## Tuning it

The four thresholds above -- `MIN_RUN`, `MAX_PROSE`, `MIN_MATCH`, `MAX_CTRL`
-- are the screen, and a change to any of them wants checking against
known-bad pages
rather than against the corpus total, which moves for good and bad reasons at
once. The pages that settled each of them, and the one file deliberately left
unrepaired so that a known-bad reading stays available to tune against, are
named in `docs/skill-list.md` under this screen's entry.
"""
import argparse
import os
import pathlib
import re
import sys
import unicodedata

try:
    import pymupdf as fitz
except ImportError:                       # pymupdf < 1.24 installed as `fitz`
    try:
        import fitz
    except ImportError as exc:
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF.")

# `survey.py` runs a screen with `python -I`, which drops the script's own
# directory from `sys.path`, so the import has to name it even from inside
# `shared/`.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    import exceptions as exceptions_tsv
except ImportError:                       # keep the screen usable if shared/ moves
    exceptions_tsv = None

# MuPDF writes its own diagnostics -- a dead font, a broken cmap, the very
# defects this screen reports around -- to **stdout**, and `survey.py` counts
# every non-blank stdout line a screen prints as one finding. One font warning
# is therefore a phantom row in `screens.tsv`, and it was: a four-page file
# measured 3 where the screen reports 2. Display off, and whatever MuPDF
# accumulated is re-emitted on stderr once per file, where a diagnostic
# belongs and where `survey.py` reads it only to explain a refusal.
try:
    fitz.TOOLS.mupdf_display_errors(False)
    fitz.TOOLS.mupdf_display_warnings(False)
except AttributeError:                     # much older PyMuPDF
    pass

PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
).expanduser()
REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
MD_DIR = REPO_ROOT / "jons"

PAGE_START_RE = re.compile(r"<!--\s*page-start\s+page=(\d+)")
# The three markers that record content deliberately *not* in the file. A
# `script-ok` or `table-ok` is not here: those say the content is present and
# correct, so the tokens should match and a missing run is a real finding.
EXCUSE_RE = re.compile(
    r"<!--\s*(script-removed|script-deferred|table-deferred)\b([^>]*)")
EXCUSE_PAGE_RE = re.compile(r"\bpage=(\d+)\b")
EXCUSE_RECT_RE = re.compile(r"\brect=([0-9.,+-]+)")
# Every script, not just Latin: a page whose Markdown correctly carries the
# Arabic the text layer also carries must be able to *match* it. A Latin-only
# normaliser reduces every Arabic token to the empty string, so none of them
# can ever match and the page reports its own correct transcription as eaten.
WORD_RE = re.compile(r"[^\W_]+")
SQUASH_RE = re.compile(r"[\W_]+")
VOWELS = set("aeiouyAEIOUY")

PAD_LINES = 6        # see "Page slicing is the weak point" above
MIN_RUN = 6          # shorter is word-level repair, not a deletion
MAX_PROSE = 0.30     # a run above this reads as text, not as eaten structure
MIN_MATCH = 0.15     # below this the page is UNUSABLE, never EATEN
MAX_CTRL = 0.10      # ... and so is a text layer this full of control bytes

# C0 and C1 control characters, tabs and newlines excepted. A dead font cmap
# emits them by the hundred, and they are the one mark of mojibake that does
# not depend on comparing anything: measured over this corpus, a page with a
# dead cmap scores 0.36-0.55 and every page with a working one scores 0.00,
# with nothing in between. 32 pages of 5,564 are over the threshold.
CTRL_CHARS = (set(range(0x00, 0x09)) | {0x0b, 0x0c}
              | set(range(0x0e, 0x20)) | set(range(0x80, 0xa0)))


def norm(token):
    """A token reduced to what the two OCRs can be expected to agree on.

    NFKC first, and it is the single largest false-positive fix this screen
    has had. A PDF text layer stores Arabic as **presentation forms**
    (U+FExx, the contextual shapes) while a transcription writes ordinary
    Arabic letters, so without the fold not one token of an Arabic legend can
    ever match its own correct transcription and every such legend reports as
    a deletion. Measured: the fold retires 223 of 1,328 runs (17%) with no
    page ever being opened, and takes the corpus's then-worst file from 91
    runs to 1. It is the same arithmetic for CJK fullwidth forms and Latin
    ligatures.

    `WORD_RE.findall` joins what is left, so a compatibility decomposition
    that expands to several words (the Arabic ligature characters do) still
    comes back as one token rather than silently becoming several.
    """
    return "".join(WORD_RE.findall(unicodedata.normalize("NFKC", token))).lower()


def squash(text):
    return SQUASH_RE.sub("", unicodedata.normalize("NFKC", text).lower())


def ctrl_share(text):
    """Fraction of a page's non-space characters that are control bytes."""
    chars = [c for c in text if not c.isspace()]
    return (sum(1 for c in chars if ord(c) in CTRL_CHARS) / len(chars)
            if chars else 0.0)


def prose_fraction(run):
    """How much of a run reads as running prose: 3+ letters, a vowel, all alpha."""
    ok = 0
    for token in run:
        bare = token.strip(".,;:()[]{}’‘'\"!?-")
        if len(bare) >= 3 and bare.isalpha() and any(v in bare for v in VOWELS):
            ok += 1
    return ok / len(run)


def page_regions(lines):
    """page -> (token set, squashed text) for the Markdown region of each page.

    Only pages with a region of their own are in the result: the caller reports
    the rest as `UNSLICED` rather than measuring them against somebody else's
    text.
    """
    starts = [(0, 0)]                      # page 0 begins at the top of the file
    for i, line in enumerate(lines):
        m = PAGE_START_RE.search(line)
        if m:
            starts.append((i, int(m.group(1))))
    out = {}
    for n, (line_no, page) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines) - 1
        lo = max(0, line_no - PAD_LINES)
        hi = min(len(lines), end + 1 + PAD_LINES)
        text = "\n".join(lines[lo:hi])
        tokens = {t for t in (norm(w) for w in text.split()) if t}
        # Last marker wins for a duplicated page number, which is what a
        # `--replace` run of `page_markers.py` would leave; the regions are
        # near-identical either way.
        out[page] = (tokens, squash(text))
    return out


def excuses(lines):
    """page -> list of rects, with `None` for a marker that gives none.

    `page=` on the marker is authoritative -- it is 0-based and corpus-wide
    (#307) and whoever wrote it had the render open. A marker without one is
    attributed to the page region it sits in, which is the best this can do.
    """
    at = {}
    for i, line in enumerate(lines):
        m = PAGE_START_RE.search(line)
        if m:
            at[i] = int(m.group(1))
    out, page = {}, 0
    for i, line in enumerate(lines):
        page = at.get(i, page)
        for m in EXCUSE_RE.finditer(line):
            body = m.group(2)
            pm = EXCUSE_PAGE_RE.search(body)
            pno = int(pm.group(1)) if pm else page
            rm = EXCUSE_RECT_RE.search(body)
            rect = None
            if rm:
                try:
                    v = [float(x) for x in rm.group(1).split(",")]
                except ValueError:
                    v = []
                if len(v) == 4:
                    rect = tuple(v)
            out.setdefault(pno, []).append(rect)
    return out


def inside(rect, box):
    """Is the centre of a word box inside an excuse rect?"""
    x0, y0, x1, y1 = rect
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return min(x0, x1) <= cx <= max(x0, x1) and min(y0, y1) <= cy <= max(y0, y1)


def page_findings(page, region, rects):
    """(verdict, runs, match rate) for one page.

    `runs` is [(token count, prose fraction, text, rect)]; empty unless the
    verdict is EATEN. The third value is why, in one short field, for the
    report to print. A rect in `rects` excuses the tokens inside it; a `None`
    in `rects` excuses the page, and the caller handles that before calling.
    """
    tokens, squashed = region
    # The dead-cmap test comes first, and it is deliberately *not* a
    # comparison: a page of mojibake cannot be judged by how much of it the
    # Markdown holds, because the fold in `norm` will make a few of its
    # bytes match by luck -- one such page crossed MIN_MATCH on `²` folding
    # to `2` and offered 19 findings about text that was never there.
    ctrl = ctrl_share(page.get_text())
    if ctrl > MAX_CTRL:
        return "UNUSABLE", [], f"ctrl={ctrl:.2f}"
    stream = []           # (normalised, raw, box, accounted-for)
    for x0, y0, x1, y1, word, *_ in page.get_text("words"):
        n = norm(word)
        covered = any(inside(r, (x0, y0, x1, y1)) for r in rects if r)
        # A token of nothing but punctuation normalises to the empty string
        # and so can never match. It is kept in the stream all the same: a row
        # of drawn rules or a dash column reaches the text layer as exactly
        # that, and `-^ "3-- '^-- ' ^ - "3-^` -- a flattened row of rules --
        # is a finding made of nothing else. It is kept out of the match
        # rate below, where an unmatchable token could only drag a page under
        # the floor for no reason.
        stream.append((n, word, (x0, y0, x1, y1),
                       covered or (bool(n) and n in tokens)))
    if not stream:
        return "EMPTY", [], "no text"
    # The denominator is the tokens this screen was allowed to ask about: a
    # page whose figure rect is excused must not score as unmatched for it.
    asked = [t for t in stream
             if t[0] and not any(inside(r, t[2]) for r in rects if r)]
    if not asked:
        return "EXCUSED", [], "every token excused by a rect"
    rate = sum(1 for t in asked if t[3]) / len(asked)
    if rate < MIN_MATCH:
        return "UNUSABLE", [], f"match={rate:.2f}"

    runs, run = [], []

    def close(run):
        if len(run) < MIN_RUN:
            return
        raw = [t[1] for t in run]
        # A pure-punctuation run squashes to nothing, and `"" in anything` is
        # true, so the letter-spacing test has to be skipped for one or every
        # such run is silently suppressed.
        joined = squash("".join(raw))
        if joined and joined in squashed:
            return                         # letter-spaced in the scan, joined here
        pr = prose_fraction(raw)
        if pr > MAX_PROSE:
            return
        boxes = [t[2] for t in run]
        rect = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))
        runs.append((len(run), round(pr, 2), " ".join(raw), rect))

    for token in stream:
        if token[3]:                       # present, repaired, or excused
            close(run)
            run = []
        else:
            run.append(token)
    close(run)
    return ("EATEN" if runs else "CLEAN"), runs, f"match={rate:.2f}"


def measure(stem, md_override=None):
    """(page count, findings, excepted, stale) or None if unreachable.

    A finding is `(verdict, page, payload)`. `None`, not an empty list, for the
    same reason `detect_figures.screen` returns it: "I could not reach my
    inputs" has to be distinguishable from "I ran and the file is clean"
    (#300).

    `excepted` is the EATEN findings a `docs/exceptions.tsv` row has already
    settled, each with the row that settled it; `stale` is the rows that
    matched nothing. Nothing is subtracted from what was measured -- both are
    handed back for the caller to print, which is the property that keeps a
    table of exceptions from buying a clean exit (see `shared/exceptions.py`).
    """
    pdf_path = PDF_DIR / f"{stem}.pdf"
    md_path = (pathlib.Path(md_override) if md_override
               else MD_DIR / f"{stem}.md")
    if not pdf_path.exists():
        print(f"{stem}: no PDF at {pdf_path}", file=sys.stderr)
        return None
    if not md_path.exists():
        print(f"{stem}: no Markdown at {md_path}", file=sys.stderr)
        return None
    lines = md_path.read_text(encoding="utf-8").splitlines()
    regions = page_regions(lines)
    if len(regions) < 2:
        # No `page-start` marker anywhere: the file cannot be sliced, so there
        # is no region to compare a page against. That is an unreachable input
        # like a missing PDF -- `page_markers.py apply` is the fix -- and not a
        # clean file.
        print(f"{stem}: no page-start markers; run page_markers.py apply first",
              file=sys.stderr)
        return None
    excused = excuses(lines)
    found = []
    with fitz.open(pdf_path) as doc:
        for pno in range(doc.page_count):
            rects = excused.get(pno, [])
            if any(r is None for r in rects):
                found.append(("EXCUSED", pno, None))
                continue
            if pno not in regions:
                found.append(("UNSLICED", pno, None))
                continue
            verdict, runs, why = page_findings(doc[pno], regions[pno], rects)
            if verdict == "EATEN":
                found.extend(("EATEN", pno, r) for r in runs)
            elif verdict in ("UNUSABLE", "EXCUSED"):
                found.append((verdict, pno, why))
        npages = doc.page_count
    try:
        noise = fitz.TOOLS.mupdf_warnings(reset=True)
    except AttributeError:
        noise = ""
    if noise:
        for line in str(noise).splitlines():
            if line.strip():
                print(f"{stem}: mupdf: {line.strip()}", file=sys.stderr)

    # Only the EATEN findings are settleable. The other three verdicts are
    # pages this screen could not measure rather than claims about them, so
    # there is nothing in one for a verdict to be about -- and a row that
    # could switch off UNUSABLE would hide a dead font cmap behind a table.
    excepted, stale = [], []
    if exceptions_tsv is not None:
        eaten = [f for f in found if f[0] == "EATEN"]
        kept, excepted, stale = exceptions_tsv.settle(
            eaten, lambda f: f[2][2], "eaten", stem, page=lambda f: f[1])
        keep = {id(f) for f in kept}
        found = [f for f in found
                 if f[0] != "EATEN" or id(f) in keep]
    return npages, found, excepted, stale


def cmd_screen(stems, md_override, verbose):
    eaten, unreachable, orphaned = False, 0, False
    for stem in stems:
        got = measure(stem, md_override)
        if got is None:
            unreachable += 1
            continue
        npages, found, excepted, stale = got
        runs = [f for f in found if f[0] == "EATEN"]
        pages = sorted({f[1] for f in runs})
        unusable = [f for f in found if f[0] == "UNUSABLE"]
        excused = [f for f in found if f[0] == "EXCUSED"]
        unsliced = [f for f in found if f[0] == "UNSLICED"]
        tokens = sum(f[2][0] for f in runs)
        if runs:
            eaten = True
            status = (f"{len(runs)} run(s) to review on "
                      f"{len(pages)} page(s)")
        else:
            status = "nothing outstanding"
        print(f"{stem}: {npages} page(s) | EATEN {len(runs)} run(s) "
              f"{tokens} tok | UNUSABLE {len(unusable)}  "
              f"EXCUSED {len(excused)}  UNSLICED {len(unsliced)} -- {status}"
              + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
        for _v, pno, (n, pr, text, rect) in runs:
            print(f"  {'EATEN':9} p{pno}  {n:>3} tok  prose={pr:.2f}  "
                  f"rect={rect[0]:.0f},{rect[1]:.0f},{rect[2]:.0f},{rect[3]:.0f}"
                  f"  {text[:80]!r}")
        # In every mode, on stderr: the one failure this mechanism can have
        # is a row whose text is gone, so the verdict guards nothing and the
        # page wants re-reading.
        if stale and exceptions_tsv is not None:
            exceptions_tsv.report_stale(stale)
            orphaned = True
        if verbose:
            for f, row in excepted:
                print(f"  {'EXCEPTED':9} p{f[1]}  {f[2][0]:>3} tok  "
                      f"{row.verdict} {row.where}  {f[2][2][:60]!r}")
        if not verbose:
            continue
        # The three non-findings, under -v, because each is a page this screen
        # did *not* measure and a bare count of them reads as a measurement.
        for _v, pno, why in unusable:
            print(f"  {'UNUSABLE':9} p{pno}  {why} -- "
                  + ("this page's text layer is mojibake: the font cmap is "
                     "dead, so there was never anything here to lose"
                     if why.startswith("ctrl")
                     else "the text layer and this page's region barely "
                          "overlap: a page-start marker in the wrong place, "
                          "or a text layer nobody can read"))
        for _v, pno, _x in excused:
            print(f"  {'EXCUSED':9} p{pno}  a rectless script-removed/"
                  "script-deferred/table-deferred marker covers the whole page")
        for _v, pno, _x in unsliced:
            print(f"  {'UNSLICED':9} p{pno}  no page-start marker of its own; "
                  "page_markers.py skipped this boundary")
    # 2 before 1: a run that could not reach its inputs has not measured what
    # it was asked about, whatever it found in the files it could read.
    # UNUSABLE is deliberately not in the exit status. It is per page, not per
    # file -- the rest of the file was measured -- and it is a report about
    # somebody else's defect (a dead font cmap, a misplaced marker), the way
    # `detect_figures.py` keeps RULED and UNCOVERED out of its own.
    # A STALE row counts like a finding: it is work -- re-read the page and
    # either rewrite the row or take it out -- and a file that screened clean
    # with one standing would be the exceptions table silently rotting.
    return 2 if unreachable else (1 if eaten or orphaned else 0)


def cmd_rows(stems, md_override):
    """`file<TAB>label<TAB>page<TAB>@rect`, the form `detect_figures.py` emits.

    The rows carry the run's own bounding box in PDF points rather than an
    anchor to search for: the text layer is where the finding came from, so
    its coordinates are known exactly and `shared/crop_sheets.py` can crop the
    region as it stands. There is nothing to search for in any case -- the
    words are not in the Markdown, which is the finding.

    One row per run, not per page. A page with a deleted legend row and a
    deleted numeral column is two readings and two reasons to write down.

    `UNUSABLE`, `EXCUSED` and `UNSLICED` are not rows. None of them is this
    screen's worklist: they are pages it could not measure, and a crop of one
    would answer a question nobody asked. They stay in `screen`.
    """
    out, unreachable, orphaned = [], 0, False
    for stem in stems:
        got = measure(stem, md_override)
        if got is None:
            unreachable += 1
            continue
        _npages, found, excepted, stale = got
        for verdict, pno, payload in found:
            if verdict != "EATEN":
                continue
            n, _pr, _text, (x0, y0, x1, y1) = payload
            out.append(f"{stem}\tEATEN {n} tok\t{pno}\t"
                       f"@{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}")
        if excepted:
            # A `#` line: `survey.py` reads it into the `excepted` column and
            # `crop_sheets.py` drops it, so the worklist stays a worklist and
            # the count keeps its exceptions on the record rather than
            # quietly missing them.
            print(f"# excepted {len(excepted)} {stem}")
        if stale and exceptions_tsv is not None:
            exceptions_tsv.report_stale(stale)
            orphaned = True
    print("\n".join(out))
    return 2 if unreachable else (1 if out or orphaned else 0)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("screen", help="report runs the Markdown has lost")
    p.add_argument("stems", nargs="*", metavar="STEM")
    p.add_argument("--all", action="store_true",
                   help="every jons/*.md that has a PDF")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="also list the pages that could not be measured")
    p.add_argument("--md", help="read this Markdown file instead of "
                               "jons/<STEM>.md (one stem only)")
    r = sub.add_parser("rows", help="crop_sheets.py rows for the runs to read")
    r.add_argument("stems", nargs="+", metavar="STEM")
    r.add_argument("--md", help="read this Markdown file instead")
    args = ap.parse_args()

    # The archive is this screen's other half. Without it there is no text
    # layer to compare anything against, and exiting 0 with an empty stdout
    # would be recorded by `survey.py` as a clean measurement with today's
    # date on it (#300).
    if not PDF_DIR.is_dir():
        print(f"error: PDF archive {PDF_DIR} does not exist -- set "
              "ONS_ARCHIVE_DIR to the ons-website static/archive checkout",
              file=sys.stderr)
        return 2

    stems = args.stems
    if args.cmd == "screen" and args.all:
        stems = sorted(f.stem for f in MD_DIR.glob("*.md")
                       if (PDF_DIR / f"{f.stem}.pdf").exists())
    if not stems:
        ap.error("give one or more stems, or --all")
    if args.md and len(stems) != 1:
        ap.error("--md takes exactly one stem")
    if args.cmd == "rows":
        return cmd_rows(stems, args.md)
    return cmd_screen(stems, args.md, args.verbose)


if __name__ == "__main__":
    sys.exit(main())
