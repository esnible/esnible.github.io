#!/usr/bin/env python3
"""Record each source-PDF page boundary permanently in the Markdown.

Nothing in this repo can say which page a Markdown line came from without
paying for it. `locate_on_page.py` does it properly by OCRing every page with
tesseract, about four seconds a page. `crop_sheets.py` and `quote_crops.py`
place a finding by matching anchor words against the PDF's text layer, which
-- as `crop_sheets.py` says of itself -- is "garbled in exactly the places a
screen reports", so the placement fails precisely where it is needed. And
every screen that wants to report a page number has to redo one of the two.

A boundary written into the file is computed once and then simply read:

    ...the last great monarch of the line <!-- page-start page=13 -->

**One marker per boundary, start-only.** Page N runs from its marker to the
next one, or to the end of the file. End markers would double the insertions
and leave two things to keep consistent.

## Why the marker goes on the end of an existing line

Tested against this repo's kramdown 2.4.0:

* In prose both placements are invisible. A comment on its own line *inside* a
  paragraph does not split the paragraph.
* **A comment on its own line inside a pipe table destroys the table.**
  kramdown stops parsing it and emits the whole thing as one paragraph of
  literal `|` characters. Much of this corpus is tables somebody rebuilt by
  hand, so that rules out the own-line form as a blanket rule.
* A comment appended to a table *row* adds a phantom column.

So the marker is appended to a line, and `safe_line()` keeps it off the lines
where that would show: table rows, fenced code, headings, and any line already
carrying a comment that could swallow it.

Appending also leaves the **line count** alone, which matters more than it
sounds. `apply_edits.py` refuses any change to a file's line count, and
`fix-ocr`'s verification gate is `added == deleted` against the pre-pass
snapshot. A scheme that inserted lines would be at odds with every other skill
in the repo for as long as it existed.

## What makes this safe to run over 264 files

`apply` proves itself the way `detect_presentation_forms.py apply` does: the
file with every `page-start` marker stripped back out must be **byte-identical**
to the file before the pass, and the line count must be unchanged. The pass
cannot quietly reword anything, because the only edit it is capable of making
is one it can undo exactly.

## Where it refuses

The alignment is between the Markdown's words and the PDF text layer's words,
in order, so it fails wherever the Markdown is not that text in that order:

* **NO-TEXT-LAYER** -- ONS_177, ONS_197, OP_014 carry a page image nobody
  OCR'd into the PDF. There are no words to align against at all.
* **OUT-OF-ORDER** -- a file whose pages are bound out of reading order, or
  that `reconstruct-scrambled-md` has yet to repair, cannot carry a monotonic
  marker scheme. It is reported, not marked. (A census of the corpus's
  existing `page=N` markers found 11 files whose anchors already run
  backwards; these are the same files.)
* a boundary the alignment cannot place within `--slack` words is skipped
  individually, and counted, rather than guessed at.

Born-digital issues (ONS_186 onward) are the easy case rather than a refusal:
the text layer *is* the source, so their boundaries are exact.

    page_markers.py scan ONS_158
    page_markers.py scan --all
    page_markers.py apply ONS_158
    page_markers.py apply ONS_158 --write

## Asking which page a line is on

Importers get `page_at()` -- and `page_for(stem, line)`, which wires it to a
file and its scan. It answers with the page, the witness that said so, and the
candidates when there is no single answer.

What they no longer get is `page_of(stem)`, a dict from every Markdown line to
a page. It read the markers and then **carried the last one seen forward over
every line below it**, so past the final boundary in a file it returned a
confident number for pages it knew nothing about -- and the markers can stop
well short of a file's last page, for the reasons above. That is the mistake
#438 was filed about, made inside the function that was advertised here as the
way to avoid it. Nothing in the repo called it, so it is gone rather than
fixed.
"""
import argparse
import collections
import difflib
import os
import re
import sys
import unicodedata
from pathlib import Path

try:
    import pymupdf
except ImportError:  # pymupdf < 1.24 installed itself as `fitz`
    try:
        import fitz as pymupdf
    except ImportError as exc:
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF.")

PDF_DIR = Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
REPO_ROOT = Path(__file__).resolve().parents[3]

# Which Markdown file an argument names lives in `mdpath`, beside this file:
# `apply --write` writes, so it has to follow the argument rather than
# `__file__`, or it cannot be rehearsed on a copy (#279). `PDF_DIR` above stays
# anchored -- the archive is a fixed external location with its own override.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdpath import md_dir, resolve          # noqa: E402 -- after the path insert
# MuPDF writes a dead font or a broken cmap to *stdout*, where `survey.py`
# counts a screen's non-blank stdout lines as findings (#316). This module is
# usually imported rather than run, and the call is still right here: `quiet()`
# is idempotent, every importer in this repo wants exactly this, and the only
# effect on one that does not call it is that MuPDF's diagnostics move from
# stdout to stderr, which is where they belong. The alternative -- guarding
# `main()` alone -- leaves `align()` unguarded for every caller that imports
# it, which is the whole population at risk (#437).
from mupdf_quiet import quiet              # noqa: E402 -- after the path insert
quiet()

# `line=` carries its sign both ways (`marker()` formats it `%+d`), so the
# value class has to admit `+` as well as `-`: a regex that reads back only
# half the offsets the writer emits cannot strip what it wrote.
MARKER_RE = re.compile(r" ?<!-- page-start page=(\d+)(?: [a-z]+=[-+\d]+)* -->")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
# A kramdown block attribute list: a whole line, and this toolchain's own --
# `{: start="27"}` over a renumbered list, `{: #art-...}` naming an article's
# anchor.  Line-anchored for `garble_tiles.ATTR_RE`'s reason: the unanchored
# form also matches a brace the page printed, and the corpus has those.
ATTR_LINE_RE = re.compile(r"^[ \t]*\{:[^{}\n]*\}[ \t]*$")
WORD_RE = re.compile(r"[0-9A-Za-zÀ-ɏ]+")
# A line the marker must not be appended to, and why.
UNSAFE = (
    (re.compile(r"^\s*\|"), "table row"),
    (re.compile(r"^\s*#"), "heading"),
    (re.compile(r"^\s*(```|~~~)"), "code fence"),
    (re.compile(r"^\s*$"), "blank"),
    (re.compile(r"-->\s*$"), "ends in a comment"),
    (re.compile(r"<!--(?!.*-->)"), "unclosed comment"),
)


# One page boundary. `md`/`pdf` are the two readings of the same spot, printed
# side by side so a placement that landed on the wrong words is obvious before
# anybody opens a render -- the habit `locate_on_page.py` established.
Boundary = collections.namedtuple(
    "Boundary", "page line word note pdf md")


def norm(word):
    return word.lower()


def md_words(text):
    """[(normalised word, line number)] for the Markdown, comments removed.

    A marker or an `<!-- OCR: ... -->` note is this toolchain talking, not the
    page, so its words must not take part in the alignment.  So is a block
    attribute list, and an article anchor's slug is seven of its words:
    `{: #art-some-new-denomination-coins-of-nadir-shah}` moved one of ONS_202's
    markers from MARKER-MISMATCH to MARKER-PAGES by itself.
    """
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        if ATTR_LINE_RE.match(line):
            continue
        bare = COMMENT_RE.sub(" ", line)
        out += [(norm(m.group()), n) for m in WORD_RE.finditer(bare)]
    return out


def pdf_words(pdf):
    """([normalised word], [first word index of each page], page count)."""
    words, starts = [], []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            starts.append(len(words))
            words += [norm(m.group())
                      for m in WORD_RE.finditer(page.get_text())]
        return words, starts, doc.page_count


def fenced(text):
    """Line numbers that sit inside a fenced code block."""
    inside, out = False, set()
    for n, line in enumerate(text.split("\n"), 1):
        if re.match(r"^\s*(```|~~~)", line):
            inside = not inside
            out.add(n)
        elif inside:
            out.add(n)
    return out


def safe_line(lines, fences, want):
    """The nearest line to `want` a marker may be appended to.

    Returns (line number, offset from `want`, reason it moved) or None.
    """
    for delta in range(0, 6):
        for n in ({want - delta, want + delta} if delta else {want}):
            if not 1 <= n <= len(lines) or n in fences:
                continue
            line = lines[n - 1]
            why = next((w for rx, w in UNSAFE if rx.search(line)), None)
            if why is None:
                return n, n - want, None
    return None


def align(stem, slack, md=None):
    """Where each page begins in the Markdown.

    Returns (findings, verdict, page count). A finding is
    (page, line, word offset in the line, note) with line None when the
    boundary could not be placed.
    """
    md = md or md_dir() / f"{stem}.md"
    pdf = PDF_DIR / f"{stem}.pdf"
    if not md.exists():
        return [], f"NO-MARKDOWN {md}", 0
    if not pdf.exists():
        return [], f"NO-PDF {pdf}", 0

    text = md.read_text(encoding="utf-8")
    mw = md_words(text)
    pw, starts, npages = pdf_words(pdf)
    if len(pw) < 50:
        return [], "NO-TEXT-LAYER", npages

    # An order-preserving correspondence between the two word sequences. The
    # text layer is a second, independent OCR of the same page, so the two
    # disagree word by word -- but they disagree locally, and the matching
    # blocks between the disagreements are enough to carry a page boundary
    # across. autojunk drops the words common enough to match anywhere.
    sm = difflib.SequenceMatcher(None, [w for w, _ in mw], pw)
    blocks = sm.get_matching_blocks()

    snip = lambda seq, i: " ".join(seq[i:i + 7])
    findings = []
    for page in range(1, npages):             # page 0 starts at the top
        want = starts[page]
        pdf_snip = snip(pw, want)
        if want >= len(pw):                   # a page with no text of its own
            findings.append(Boundary(page, None, 0, "page carries no text",
                                     pdf_snip, ""))
            continue
        # Anchor on the first word of *this page* that actually aligns, and
        # never on a word from the next one. Both halves are paid for:
        #
        # Taking the start of the next matching block wherever the page's own
        # words did not align quietly hands this page the next page's first
        # line -- ONS_158's plate page 17, whose caption garble matches
        # nothing, came out pointing at page 18's opening sentence.
        #
        # Demanding the page's very first word align is the opposite failure.
        # `get_text()` returns the running header and the folio, which the
        # Markdown drops, so the page's first word is the one least likely to
        # be in it: born-digital ONS_190, whose text layer *is* the source,
        # placed 1 boundary of 48 under that rule.
        end = starts[page + 1] if page + 1 < len(starts) else len(pw)
        hit = into = None
        for j in range(want, min(want + slack, end)):
            b = next((b for b in blocks
                      if b.size and b.b <= j < b.b + b.size), None)
            if b:
                hit, into = b.a + (j - b.b), j - want
                break
        if hit is None or hit >= len(mw):
            room = min(want + slack, end) - want
            findings.append(Boundary(
                page, None, 0,
                f"no aligned word in this page's first {room}", pdf_snip, ""))
            continue
        line = mw[hit][1]
        first = next(i for i, (_, l) in enumerate(mw) if l == line)
        note = f"anchored {into} words into the page" if into else None
        findings.append(Boundary(page, line, hit - first, note, pdf_snip,
                                 snip([w for w, _ in mw], hit)))

    placed = [f for f in findings if f[1]]
    backwards = sum(1 for a, b in zip(placed, placed[1:]) if b[1] < a[1])
    verdict = "OUT-OF-ORDER" if backwards else "SCAN"
    return findings, verdict, npages


ANCHOR_RE = re.compile(r"<!--\s*(?!page-start)[a-z-]+[^>]{0,80}?page=(\d+)")


def anchors(text):
    """[(line, page)] for the page= markers other passes already left.

    The corpus carries about 2,750 of these -- `figure page=6`,
    `script-ok page=12`, `table-ok page=3` -- each placed in position by
    somebody who had the render open. They cover only 27% of pages on
    average, so they are no substitute for the alignment; what they are is a
    free test of it, in the 144 files that have any.
    """
    return [(n, int(m.group(1)))
            for n, line in enumerate(text.split("\n"), 1)
            for m in [ANCHOR_RE.search(line)] if m]


def boundaries(text):
    """[(line, col, page)] for the `page-start` markers already in the file.

    The reverse of everything above it: `align` computes boundaries and
    `place` writes them, at four seconds a page; this reads back what was
    written, at the cost of a regex. 261 of the corpus's files carry them, so
    for almost any Markdown line the page it came from is already recorded and
    free to look up -- which is the whole point of having written them down.

    `line` is 1-based, as an editor shows it. `col` is kept because a marker
    is appended to an existing line and other `page=` markers can sit on that
    same line before it, so a boundary's position within the line decides
    which side of it they fall.
    """
    return sorted((n, m.start(), int(m.group(1)))
                  for n, line in enumerate(text.split("\n"), 1)
                  for m in MARKER_RE.finditer(line))


def window(starts, line, col=0):
    """The pages a position can belong to, as `(lo, hi)`; `None` without any.

    Page N runs from its own marker to the next one, so a position between
    the marker for page A and the marker for page B belongs to a page in
    `[A, B-1]`. It is a range rather than a page because `place` skips a
    boundary it cannot put anywhere safe (`safe_line`), and because `align`
    reports rather than guesses where the words do not line up -- so a file
    can be missing the marker for a page in the middle of a run.

    `hi` is `None` past the last marker, where the only bound is the end of
    the PDF; the caller knows the page count and this does not.
    """
    if not starts:
        return None
    before = [p for (l, c, p) in starts if (l, c) < (line, col)]
    after = [p for (l, c, p) in starts if (l, c) >= (line, col)]
    lo = max(before) if before else max(0, starts[0][2] - 1)
    hi = min(after) - 1 if after else None
    return lo, (hi if hi is None or hi >= lo else lo)


# The phrase search `docs/running-a-pass.md` prescribes, moved into code.
#
# `squash` is not `norm` above. `norm` lowercases one word for the *alignment*,
# where the Markdown and the text layer are compared word against word.  This
# flattens a whole phrase to bare letters so it can be found *inside* a page's
# text, which breaks words wherever the printed line does -- at a hyphen, at a
# column edge, or between two `get_text()` fragments of one word.
PHRASE_CHARS = 70     # how much of a line is taken as the phrase
PHRASE_MIN = 40       # a shorter one is not distinctive enough to be a witness


def squash(s):
    """A phrase flattened to bare letters, for searching a page's own text.

    Case folded, diacritics stripped, and everything else dropped -- spaces,
    hyphens and digits included.  This is deliberately the exact recipe the
    #438 measurement used as its third witness, to settle which of the markers
    and the cropper was wrong where they disagreed; a normaliser that kept
    digits or spaces would be a different witness than the one that was
    checked.
    """
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", s).lower())


# What a lookup can say about where a Markdown line came from.
#
# `page`  the 0-based PDF page index, or None when it cannot be said.
# `how`   which witness answered -- "markers", "text", "markers+text" -- or
#         None when none of them could.
# `pages` the candidates, in order: what to hand a reader when there is no
#         single answer.  Empty when even the candidates are unbounded.
# `why`   one line on how it got there, for the caller to print.
PageAnswer = collections.namedtuple("PageAnswer", "page how pages why")


def page_at(starts, line, col=0, phrase=None, page_text=None, npages=None):
    """Which 0-based PDF page a Markdown line is on, or an honest refusal.

    **This is the one place to ask that question.**  Three implementations of
    it exist in this repo -- the markers here, `crop_sheets.locate()`'s fuzzy
    anchor match, and `locate_on_page.py`'s tesseract index -- and every pass
    that has rolled its own fourth has got it wrong in the same way: by
    turning a range into a number.  The page-read campaign behind #438 worked
    its reader pages out from the markers by hand, and every page it derived
    that way was wrong.

    The witnesses, in order:

    1. **The markers**, via `window()`, when they pin the position to a single
       page.  `page-start page=N` carries the 0-based PDF page index -- not the
       folio the issue prints -- so no offset is applied to it, and a pass that
       reaches for one is the bug.
    2. **The line's own words**, when the markers only give a range: `squash`
       the line and ask which page's text layer contains it.  A single hit
       inside the range settles it; a single hit *outside* the range is taken
       too, and says so, because where the two have been seen to disagree it
       was the markers' range that was wrong.
    3. **Nothing.**  Past the last marker, in a gap between markers the phrase
       cannot resolve, or where the line's words are on no page at all (an
       undecoded font cmap, #222), the answer is `page=None` with the
       candidates.  It is never the last page seen: that was `page_of()`, and
       that is what it was retired for.

    `starts` is `boundaries(text)`.  `phrase` is the Markdown line's own text,
    comments included or not -- they are dropped here.  `page_text` is the text
    layer page by page (see `page_texts()`); without it only witness 1 can
    speak.  `npages` closes the open end past the last marker.

    Pure, so it tests without a PDF: both witnesses arrive as arguments.
    """
    win = window(starts, line, col)
    lo, hi = win if win else (None, None)
    if win and hi is None and npages:
        hi = npages - 1
    span = ("page %d" % lo if lo == hi else
            "pages %d-%d" % (lo, hi) if hi is not None else
            "pages %d and up" % lo) if win else "nothing"
    inside = lambda p: (lo is None or lo <= p) and (hi is None or p <= hi)

    flat = squash(COMMENT_RE.sub(" ", phrase or ""))[:PHRASE_CHARS]
    hits = ()
    if page_text is not None and len(flat) >= PHRASE_MIN:
        hits = tuple(i for i, t in enumerate(page_text) if flat in squash(t))

    if len(hits) == 1 and (not win or inside(hits[0])):
        return PageAnswer(hits[0], "markers+text" if win else "text", hits,
                          "the line's own words are on this page alone"
                          + (f", within the markers' {span}" if win else
                             ", and the markers say nothing here"))
    if len(hits) == 1:
        return PageAnswer(hits[0], "text", hits,
                          f"the line's own words are on this page alone, "
                          f"outside the markers' {span} -- where those two "
                          f"have disagreed it was the markers (#438)")
    if hits:
        narrow = tuple(p for p in hits if inside(p))
        if len(narrow) == 1:
            return PageAnswer(narrow[0], "markers+text", narrow,
                              f"the line's words are on {len(hits)} pages and "
                              f"only this one is in the markers' {span}")
        named = ", ".join("p%d" % p for p in hits[:6])
        return PageAnswer(None, None, narrow or hits,
                          f"the line's words are on {len(hits)} pages "
                          f"({named}{', ...' if len(hits) > 6 else ''}): too "
                          f"common a phrase, or a running head")

    searched = (" and its words are on no page's text layer -- the line is "
                "garbled, or the scan's font cmap is undecoded (#222)"
                if page_text is not None and len(flat) >= PHRASE_MIN else
                " and the line is too short to search for" if page_text is
                not None else " and no page text was given to search")
    if win and lo == hi:
        return PageAnswer(lo, "markers", (lo,),
                          f"the markers pin this line to {span}{searched}")
    if not win:
        return PageAnswer(None, None, (),
                          f"this file carries no page-start markers{searched}")
    if hi is None:
        return PageAnswer(None, None, (),
                          f"the markers stop at page {lo} and this line is "
                          f"below the last of them{searched}; pass `npages` "
                          f"for the candidates, and do not carry {lo} forward")
    return PageAnswer(None, None, tuple(range(lo, hi + 1)),
                      f"the markers give this line {span}{searched}")


def page_texts(stem, pdf=None):
    """Every page's text layer, in page order: `page_at`'s second witness."""
    pdf = pdf or PDF_DIR / f"{stem}.pdf"
    with pymupdf.open(pdf) as doc:
        return [page.get_text() for page in doc]


def page_for(stem, line, col=0, md=None):
    """`page_at` wired to a file and its scan: the importer's entry point.

    Reads the markers and the line out of the Markdown and the text layer out
    of the PDF, so a caller with a stem and a line number needs nothing else.
    Opening the scan costs a second or so; a caller asking about many lines of
    one file should hold `boundaries()` and `page_texts()` itself and call
    `page_at` directly, which is the whole reason that one is pure.
    """
    md = md or md_dir() / f"{stem}.md"
    text = md.read_text(encoding="utf-8")
    lines = text.split("\n")
    pdf = PDF_DIR / f"{stem}.pdf"
    pages = page_texts(stem, pdf) if pdf.exists() else None
    return page_at(boundaries(text), line, col,
                   phrase=lines[line - 1] if 1 <= line <= len(lines) else "",
                   page_text=pages, npages=len(pages) if pages else None)


def cross_check(text, findings):
    """Compare the computed boundaries against the existing anchors.

    Returns (agree, disagree, inconclusive), where a disagreement is an
    anchor naming page P that falls outside the lines the alignment gives
    page P. A page whose own boundary was skipped is still checked, against
    the nearest known boundaries either side -- weaker, but it still catches
    a boundary that landed a page out.
    """
    placed = sorted((b.page, b.line) for b in findings if b.line)
    placed.insert(0, (0, 1))
    agree, unknown, bad = 0, 0, []
    for line, page in anchors(text):
        lo = max((l for p, l in placed if p <= page), default=None)
        hi = min((l for p, l in placed if p > page), default=None)
        if lo is None or hi is None:
            unknown += 1
        elif lo <= line < hi:
            agree += 1
        else:
            said = next((p for p, l in reversed(placed) if l <= line), None)
            bad.append((line, page, lo, hi, said))
    return agree, bad, unknown


def marker(page, word_off, line_off):
    extra = ""
    if word_off:
        extra += f" word={word_off}"
    if line_off:
        extra += f" line={line_off:+d}"
    return f" <!-- page-start page={page}{extra} -->"


def place(text, findings, slack_lines=True):
    """Return (new text, [(page, line)] written, [(page, why)] skipped)."""
    lines = text.split("\n")
    fences = fenced(text)
    written, skipped, edits = [], [], {}
    for b in findings:
        if b.line is None:
            skipped.append((b.page, b.note))
            continue
        spot = safe_line(lines, fences, b.line)
        if spot is None:
            skipped.append((b.page, "no safe line within 5"))
            continue
        n, line_off, _ = spot
        if n in edits:
            skipped.append((b.page, f"line {n} already carries page {edits[n]}"))
            continue
        edits[n] = b.page
        lines[n - 1] += marker(b.page, b.word, line_off)
        written.append((b.page, n))
    return "\n".join(lines), written, skipped


def strip(text):
    """`text` with every page-start marker removed."""
    return MARKER_RE.sub("", text)


def report(stem, findings, verdict, npages, verbose, md=None):
    placed = [b for b in findings if b.line]
    skipped = [b for b in findings if not b.line]
    if verdict not in ("SCAN", "OUT-OF-ORDER"):
        print(f"{stem}: {verdict}")
        return 0
    text = (md or md_dir() / f"{stem}.md").read_text(encoding="utf-8")
    agree, bad, unknown = cross_check(text, findings)
    checked = (f"  anchors {agree} agree"
               + (f", {len(bad)} DISAGREE" if bad else "")
               + (f", {unknown} inconclusive" if unknown else "")
               if agree + len(bad) + unknown else "")
    print(f"{stem}: {verdict}  {npages} pages  "
          f"{len(placed) + 1} placed  {len(skipped)} skipped{checked}")
    for line, page, lo, hi, said in bad:
        print(f"    line {line} says page {page}; the alignment gives that "
              f"line to page {said} (page {page} is lines {lo}-{hi - 1})")
    if not verbose:
        return len(skipped) + len(bad)
    for b in findings:
        where = (f"line {b.line}" + (f" word {b.word}" if b.word else "")
                 if b.line else f"SKIP  {b.note}")
        print(f"    page {b.page:>3} -> {where}")
        # Both readings of the boundary. They are two OCRs of the same words,
        # so they differ; what says the placement is wrong is them being
        # different *words*, not differently spelled ones.
        print(f"        pdf : {b.pdf}")
        if b.md:
            print(f"        md  : {b.md}")
    return len(skipped) + len(bad)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("scan", "apply"))
    ap.add_argument("stems", nargs="*", metavar="ONS_158")
    ap.add_argument("--all", action="store_true", help="every .md in jons/")
    ap.add_argument("--write", action="store_true",
                    help="with apply: write the file (default is a dry run)")
    ap.add_argument("--replace", action="store_true",
                    help="with apply: strip the existing markers and "
                         "recompute, instead of refusing an already-marked file")
    ap.add_argument("--slack", type=int, default=40, metavar="N",
                    help="how many words of alignment gap a boundary may sit "
                         "behind before it is skipped (default 40)")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="one line per boundary")
    args = ap.parse_args()

    # (stem, path): the stem names the file and finds its PDF, the path says
    # which bytes to read and -- under `apply --write` -- to write. Threaded
    # through `align` and `report` rather than rebuilt from `__file__` in each,
    # so that a rehearsal on a copy reads and writes the same file (#279).
    targets = [(p.stem, p) for p in map(resolve, args.stems)]
    if args.all:
        targets += [(p.stem, p) for p in sorted(md_dir().glob("*.md"))]
    if not targets:
        sys.exit("no files: name a stem or pass --all")

    outstanding = 0
    for stem, md in targets:
        findings, verdict, npages = align(stem, args.slack, md)
        outstanding += report(stem, findings, verdict, npages,
                              args.verbose or args.cmd == "apply", md)
        if args.cmd != "apply":
            continue
        if verdict != "SCAN":
            print(f"  refusing to mark: {verdict}")
            continue

        before = md.read_text(encoding="utf-8")
        # Appending to a line that already carries a marker is not something
        # `safe_line` can rescue: it would move to the neighbouring line and
        # leave the file with two markers for one boundary. A second run
        # starts from the stripped text instead.
        if MARKER_RE.search(before):
            if not args.replace:
                print("  already marked: pass --replace to recompute")
                continue
            before = strip(before)
        after, written, skipped = place(before, findings)

        # The only edit this pass can make is one it can take back exactly.
        assert strip(after) == before, f"{stem}: text outside the markers moved"
        assert after.count("\n") == before.count("\n"), \
            f"{stem}: line count changed"
        assert place(strip(after), findings)[0] == after, \
            f"{stem}: the pass is not idempotent"

        print(f"  {len(written)} marker(s), {len(skipped)} skipped"
              f"{'' if args.write else '  (dry run)'}")
        for page, why in skipped:
            print(f"    page {page:>3} not marked: {why}")
        if args.write:
            md.write_text(after, encoding="utf-8")
            print(f"  wrote {md}")
    return 1 if outstanding else 0


if __name__ == "__main__":
    sys.exit(main())
