#!/usr/bin/env python3
"""Where on the page was this verdict read? -- the marker grammar, and a backfill.

A verdict marker (`glyph-ok`, `source-typo`, `head-ok`, `boundary-ok`) records
that somebody read a site against the scan and decided the file is right. What
it has not recorded, for most of the corpus, is *which* site: the marker names a
token and sits on a Markdown line, and `pdfmd` flattens a whole printed
paragraph onto one line, so "the line it sits on" can be two columns of print.
#449 measures what that costs -- breaking ONS_163's paragraphs into printed
lines leaves 126 of its 154 `glyph-ok`/`source-typo` markers on a line that no
longer holds their token. A rect survives that; a token-and-line anchor does
not.

    tools/verdict_rects.py scan ONS_171
    tools/verdict_rects.py scan --all
    tools/verdict_rects.py fix ONS_171              # dry run
    tools/verdict_rects.py fix ONS_171 --write

## The grammar, once

Three programs read these markers -- this one, `render_rect_overlay.py` and
`check_rect_band.py` -- so the grammar lives here and not in each of them:

    <!-- <kind> <subject> [page=N] [rect=x0,y0,x1,y1] reason=<prose> -->

`subject` is everything between the kind and the first `page=`/`rect=`/`reason=`.
`page=` is **0-based**, as every page number in this corpus is
(`docs/ocr-conventions.md`). `rect=` is PDF points, `x0,y0,x1,y1`, the frame
`detect_headings.SCRIPT_RECT_RE` already parses. Keys are read from the part of
the body in front of `reason=`, so a reason that discusses a page number is
prose and not a key.

## Not every subject is a token, and that is the finding

`detect_confused_glyphs.py` consults a `glyph-ok` subject two ways -- `if tok in
settled or label in settled` -- and `detect_marker_noise.py` the same, against
`traces.tsv`'s names. So a subject may be:

* **a token**, `Harrisons`: one site, and a rect is exactly what it wants;
* **a class**, `WELD` or `quote-star`: a verdict over every occurrence of that
  class on the line, which is not one site and has no one box.

A class marker is reported `CLASS` and left alone. Giving it the line's box
would be the per-line anchor #450 rejected, and narrowing it to a literal token
would change what it settles -- a decision for a pass that has run the screen,
not for a backfill. The count is the point: it says how much of the corpus's
verdict apparatus is not per-site at all.

`head-ok` is the other subject that is not our token. Its text is the head **as
the screen prints it** -- the scan's `BACIA`, not our `ΒΑΣΙΛ` -- so it is looked
for in the text layer of its own `page=` and not in the Markdown.

## How a token's box is found, and why not by searching the page

Searching the page for the token finds every occurrence, and a line of this
corpus holds the same word many times. The box has to come from *this* site.

So the Markdown is aligned against the text layer with `garble_tiles.align()`,
the same alignment the tile cutter places crops with: Markdown token index ->
text-layer word, exact where the two OCRs read a token alike. The marker's
subject is then found among the tokens of the line the marker sits on, and the
box is that token's own word box.

Two things fall out of doing it this way rather than by search:

* **the page is derived, not trusted.** The located word carries its own page,
  so a marker that already states one is cross-checked against it. A
  disagreement is reported `PAGE-DISAGREES` and nothing is written.
* **a subject that is not on its line is reported**, not guessed at. Fourteen
  of them are, and they are the #446 question -- a verdict whose text has moved
  out from under it -- arriving as a side effect of asking for coordinates.

## What a `rect=` here is not

It is **not an outside oracle**. The box comes from the PDF's own text layer, so
handing it back to PyMuPDF as a clip proves only that the layer agrees with
itself: if the layer reports a line's box low -- #448's exact failure, and
#417's nine drifted boxes in seventy-one -- the clip returns the token and the
box is still wrong. Nothing here may be used as ground truth for a screen that
also reads the text layer, which is all of them. The check that does reach
past the layer is `tools/check_rect_band.py`, which reads the ink.

## `INEXACT` is written, and that was measured rather than assumed

A site is `INEXACT` where the alignment reached it through a *replaced* run --
the two OCRs did not read that token alike, so the box is the layer's word and
the word is not spelled as we spell it. These are the boxes #450 argues are the
point: `fabaristan` for `Ṭabaristān`, `Khu|and` for `Khujand`. Nothing else can
find them again, because the token a later pass would search for is not in the
layer.

They are also the boxes a proportional mapping could put on the wrong word, so
whether to write them is a question about the geometry and not about the text.
`tools/check_rect_band.py` answers it off the ink. Rehearsed over the whole
backfill before any of it was written:

    OK       179 scored, 175 corroborated   97.8%
    INEXACT   24 scored,  23 corroborated   95.8%

Indistinguishable at these counts, so both are written. `--exact-only` leaves
the second out.

Exit status follows the house convention: 0 measured and nothing outstanding,
1 measured with findings, 2 could not measure.
"""
import argparse
import pathlib
import re
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

EXIT_FINDINGS = 1
EXIT_CANNOT = 2

# The markers that record a verdict about a site. `script-*` is not here: it
# has carried `page=`/`rect=` since #294 and is read, not written, by this
# program.
VERDICT_KINDS = ("glyph-ok", "source-typo", "head-ok", "boundary-ok")
# Every marker this corpus writes a rect on, for the readers below.
RECT_KINDS = VERDICT_KINDS + (
    "script-ok", "script-guess", "script-unchecked", "script-deferred",
    "script-removed", "figure", "table")

MARKER_RE = re.compile(
    r"<!--\s*(" + "|".join(re.escape(k) for k in RECT_KINDS) + r")\b(.*?)-->",
    re.S)
KEY_END_RE = re.compile(r"\b(?:page|rect|reason)=")
PAGE_RE = re.compile(r"\bpage=(\d+)")
RECT_RE = re.compile(r"\brect=([0-9.,eE+-]+)")

# `_glyph_ok()` in detect_confused_glyphs.py splits a subject on exactly this,
# so a subject naming several tokens is split the same way here.
SUBJECT_SPLIT_RE = re.compile(r"[,\s]+")


def class_names():
    """Every subject that names a class rather than a token.

    Two vocabularies, both read from the screens themselves rather than copied,
    so a label or trace added there is recognised here without an edit.
    """
    names = set()
    try:
        import detect_confused_glyphs as dcg
        names |= set(dcg.LABELS)
        names.add("VARIANT")                   # consulted at dcg.py:567
    except Exception:
        pass
    traces = ROOT / ".claude/skills/fix-ocr/traces.tsv"
    if traces.is_file():
        for row in traces.read_text(encoding="utf-8").split("\n"):
            if row.startswith("#") or "\t" not in row:
                continue
            cols = row.split("\t")
            if len(cols) > 1 and cols[1].strip():
                names.add(cols[1].strip())
    return names


class Marker:
    """One marker, and where in the file it sits."""

    __slots__ = ("kind", "subject", "page", "rect", "start", "end", "line",
                 "body", "key_at")

    def __init__(self, kind, body, start, end, line):
        self.kind, self.body, self.start, self.end, self.line = \
            kind, body, start, end, line
        cut = len(body)
        reason = body.find("reason=")
        head = body if reason < 0 else body[:reason]
        m = KEY_END_RE.search(body)
        if m:
            cut = m.start()
        self.subject = body[:cut].strip()
        self.key_at = cut
        p = PAGE_RE.search(head)
        self.page = int(p.group(1)) if p else None
        r = RECT_RE.search(head)
        self.rect = parse_rect(r.group(1)) if r else None

    def __repr__(self):
        return (f"<{self.kind} {self.subject!r} page={self.page} "
                f"rect={self.rect} line={self.line}>")


def parse_rect(raw):
    """`x0,y0,x1,y1` in PDF points, or None if it is not four numbers."""
    parts = [p for p in raw.split(",") if p]
    if len(parts) != 4:
        return None
    try:
        return tuple(float(p) for p in parts)
    except ValueError:
        return None


def markers(text, kinds=RECT_KINDS):
    """Every marker of `kinds`, in file order, with its 1-based Markdown line."""
    out = []
    for m in MARKER_RE.finditer(text):
        if m.group(1) not in kinds:
            continue
        out.append(Marker(m.group(1), m.group(2), m.start(), m.end(),
                          text.count("\n", 0, m.start()) + 1))
    return out


def subjects(marker, classes=None):
    r"""The subject split into the sites it names: `[(text, is_class)]`.

    Three kinds of subject, and the screens split them three ways:

    * `head-ok` names whole **heads**, several to a marker separated by `+`
      (`docs/ocr-conventions.md`). A head is a phrase -- `centre square
      contains the word darb` -- so it is never split on its spaces.
    * `boundary-ok` names the token either side of a lost boundary, also
      `|`-separated, and the pair is one site: the join between them.
    * `glyph-ok` and `source-typo` name tokens or classes, split on `[,\s]+`,
      which is exactly `detect_confused_glyphs._glyph_ok`'s own split.

    For the third, the whole subject is offered before its parts, because a
    token may hold a comma of its own: `Depeartment,` is printed that way and
    carries a rect already.
    """
    classes = class_names() if classes is None else classes
    whole = marker.subject.strip()
    if not whole:
        return []
    if marker.kind in ("head-ok", "boundary-ok"):
        # `+` since #503, `|` still read so no marker goes STALE.
        return [(p.strip(), False) for p in re.split(r"[+|]", whole) if p.strip()]
    parts = [p for p in SUBJECT_SPLIT_RE.split(whole) if p]
    seen, out = set(), []
    for cand in ([whole] if parts != [whole] else []) + parts:
        if cand in seen:
            continue
        seen.add(cand)
        out.append((cand, cand in classes))
    return out


def splice(text, marker, page, rect):
    """`text` with `page=`/`rect=` written into `marker`, by index.

    By index and not by a string literal, per `docs/running-a-pass.md`: these
    subjects hold kramdown escapes (`C\\*a`), and a literal written in Python
    to match one of those is the expensive failure. The slice is proved before
    anything is written.

    The insertion point is in front of whatever key came first -- `page=`,
    `reason=` or the end of the marker -- so an existing `page=` is replaced
    rather than doubled, and the line count cannot move.
    """
    body = marker.body
    head, tail = body[:marker.key_at], body[marker.key_at:]
    tail = PAGE_RE.sub("", tail, count=1)
    tail = RECT_RE.sub("", tail, count=1)
    tail = re.sub(r"\s{2,}", " ", tail).lstrip()
    fields = f"page={page} rect=" + ",".join(f"{v:.1f}" for v in rect)
    new_body = head.rstrip() + " " + fields + (" " + tail if tail else " ")
    old = text[marker.start:marker.end]
    want = f"<!-- {marker.kind}"
    if not old.startswith(want):
        raise AssertionError(f"marker at {marker.start} is not {want!r}")
    new = f"<!-- {marker.kind}" + new_body + "-->"
    assert "\n" not in new or "\n" in old, "splice would add a line"
    return text[:marker.start] + new + text[marker.end:]


def strip_rect(marker_text):
    """A marker's text with `page=`/`rect=` taken back out: the undo check."""
    out = RECT_RE.sub("", marker_text)
    out = PAGE_RE.sub("", out)
    return re.sub(r"\s{2,}", " ", out)


# --- locating a subject on the page ---------------------------------------

# Verdicts, in the order a report ranks them. `OK` is the only one `fix` writes.
VERDICTS = ("OK", "INEXACT", "TOO-NARROW", "PAGE-DISAGREES", "AMBIGUOUS",
            "UNPLACED", "OFF-LINE", "CLASS", "NO-SUBJECT", "NO-LAYER")

# A box narrower than this share of what its token needs is not round that
# token. The want is the page's own median per-character width times the
# token's length, so it follows the type size of the page rather than a
# constant. Measured over the corpus's 351 measurable verdict boxes the median
# ratio is 1.77 -- a word box carries side bearings, and ONS_163's are tile
# boxes a word wider either side -- and exactly three fall below 0.5: a 3pt box
# for `1265`, a 4.4pt box for `1552`, a 7.6pt box for `sofar`. The ink check
# independently reports two of those three; this one costs no render at all.
NARROW = 0.5
# Below this many characters the arithmetic says nothing: a two-letter token's
# box is mostly side bearing.
NARROW_MIN = 3


class Located:
    __slots__ = ("marker", "text", "verdict", "page", "rect", "note")

    def __init__(self, marker, text, verdict, page=None, rect=None, note=""):
        self.marker, self.text, self.verdict = marker, text, verdict
        self.page, self.rect, self.note = page, rect, note


def content_line(text, line):
    """The line a marker speaks for: its own, or -- when the marker is all
    there is on it -- the content line before it.

    `detect_script_garble.py` resolves a stand-alone marker against the
    previous content line and `docs/ocr-conventions.md` says both placements
    are allowed for `head-ok`, so this follows the screens rather than
    inventing a third rule.
    """
    lines = text.split("\n")
    bare = re.sub(r"<!--.*?-->", "", lines[line - 1], flags=re.S).strip()
    if bare:
        return line
    for n in range(line - 1, 0, -1):
        if re.sub(r"<!--.*?-->", "", lines[n - 1], flags=re.S).strip():
            return n
    return line


def _token_sites(toks, text, line, want):
    """Markdown token indices on `line` whose text holds `want`.

    Whole token first, then a token containing it: `glyph-ok «` names one
    character of a word, and `source-typo 5.` a label with its stop.
    """
    on_line = [i for i, t in enumerate(toks) if t[3] == line]
    exact = [i for i in on_line if toks[i][2] == want]
    if exact:
        return exact
    return [i for i in on_line if want in toks[i][2]]


def locate(stem, text, scan, gt, only_rectless=True, classes=None):
    """A verdict for every verdict marker in `text`.

    One `Located` per *site*, so a subject naming several tokens yields several
    -- the per-token convention #450 settled, whose whole cost is the marker
    count.
    """
    classes = class_names() if classes is None else classes
    toks = gt.md_tokens(text)
    where, exact = gt.align(toks, scan.words)
    out = []
    for mk in markers(text, VERDICT_KINDS):
        if only_rectless and mk.rect is not None:
            continue
        sites = subjects(mk, classes)
        if not sites:
            out.append(Located(mk, "", "NO-SUBJECT",
                               note="the marker names nothing"))
            continue
        if all(is_class for _t, is_class in sites):
            out.append(Located(mk, sites[0][0], "CLASS",
                               note="a verdict over a class on the line, not a site"))
            continue
        line = content_line(text, mk.line)
        if mk.kind == "boundary-ok":
            out.append(_boundary_site(mk, sites, toks, text, line, scan, where))
            continue
        if mk.kind == "head-ok":
            for subj, _is_class in sites:
                out.append(_head_site(mk, subj, scan, gt))
            continue
        # The whole subject and its parts are *alternatives*, not two sites:
        # `Depeartment,` is one printed token and `imnpossible,occured` is two,
        # and the only thing that tells them apart is which is on the line. So
        # the whole is tried first and the parts are the fallback.
        whole = sites[0][0] if sites[0][0] == mk.subject.strip() else None
        if whole is not None and len(sites) > 1 and not sites[0][1]:
            got = _token_verdict(mk, whole, toks, text, line, scan, where, exact)
            if got.verdict in ("OK", "INEXACT"):
                out.append(got)
                continue
            sites = sites[1:]
        for subj, is_class in sites:
            if is_class:
                continue
            out.append(_token_verdict(mk, subj, toks, text, line, scan,
                                      where, exact))
    widths = {}
    return [too_narrow(g, scan, gt, widths) for g in out]


def _box(w):
    return (w[1], w[2], w[3], w[4])


def char_width(scan, page, cache):
    """The page's median per-character width in points, from its own layer.

    Per page and not per corpus: these scans run from 8pt catalogue type to a
    masthead, and a constant would flag one and excuse the other.
    """
    if page not in cache:
        ws = [w for w in scan.words if w[0] == page and len(w[5]) >= 4]
        cache[page] = (statistics.median((w[3] - w[1]) / len(w[5]) for w in ws)
                       if ws else 0.0)
    return cache[page]


def too_narrow(got, scan, gt, cache):
    """`got` regraded `TOO-NARROW` where its box cannot hold its own token."""
    if got.rect is None or got.verdict not in ("OK", "INEXACT"):
        return got
    n = len(gt.plain(got.text))
    cw = char_width(scan, got.page, cache)
    if n < NARROW_MIN or not cw:
        return got
    want, wide = cw * n, got.rect[2] - got.rect[0]
    if wide >= NARROW * want:
        return got
    return Located(got.marker, got.text, "TOO-NARROW", got.page, got.rect,
                   note=f"{wide:.1f}pt for a {n}-character token, "
                        f"against ~{want:.1f}pt of this page's type")


def _token_verdict(mk, subj, toks, text, line, scan, where, exact):
    """The box for one named token, from the alignment and nothing else."""
    cands = _token_sites(toks, text, line, subj)
    if not cands:
        return Located(mk, subj, "OFF-LINE", note=f"not on md line {line}")
    boxed = [i for i in cands if i in where]
    if not boxed:
        return Located(mk, subj, "UNPLACED",
                       note="the alignment places no occurrence")
    if len({where[i][0] for i in boxed}) > 1:
        return Located(mk, subj, "AMBIGUOUS",
                       note=f"{len(boxed)} occurrences on the line")
    w = scan.words[where[boxed[0]][0]]
    page, rect = w[0], _box(w)
    if mk.page is not None and mk.page != page:
        return Located(mk, subj, "PAGE-DISAGREES", page, rect,
                       note=f"marker says p{mk.page}, the layer p{page}")
    if boxed[0] in exact:
        return Located(mk, subj, "OK", page, rect)
    return Located(mk, subj, "INEXACT", page, rect,
                   note=f"the layer reads {w[5]!r}")


def _boundary_site(mk, sites, toks, text, line, scan, where):
    """One box for a `boundary-ok before|after` pair: the join they name.

    The two tokens are adjacent in the print, so their union is a tight box and
    is the one thing a reader needs to see -- a box over either token alone
    would not show whether the page sets a space between them, which is the
    whole of the verdict.
    """
    got = []
    for subj, _is_class in sites:
        cands = [i for i in _token_sites(toks, text, line, subj) if i in where]
        if len({where[i][0] for i in cands}) != 1:
            return Located(mk, mk.subject, "AMBIGUOUS" if cands else "OFF-LINE",
                           note=f"{subj!r}: {len(cands)} placed occurrences")
        got.append(scan.words[where[cands[0]][0]])
    if len(got) != 2 or got[0][0] != got[1][0]:
        return Located(mk, mk.subject, "UNPLACED",
                       note="the pair is not two words on one page")
    a, b = sorted(got, key=lambda w: (w[2], w[1]))
    page = a[0]
    rect = (min(a[1], b[1]), min(a[2], b[2]), max(a[3], b[3]), max(a[4], b[4]))
    if mk.page is not None and mk.page != page:
        return Located(mk, mk.subject, "PAGE-DISAGREES", page, rect,
                       note=f"marker says p{mk.page}, the layer p{page}")
    return Located(mk, mk.subject, "OK", page, rect)


def _head_site(mk, subj, scan, gt):
    """A `head-ok` head, looked for in the text layer of its own page.

    The subject is the head as `detect_headings.py` prints it -- the scan's
    reading, not ours -- so the Markdown holds no copy of it to align. It is a
    phrase, and the box is the run of consecutive layer words that spell it:
    tight on the head, and nothing like a line box, since a folded head is
    typically a few words of a justified line.

    Without a `page=` the marker is `detect_section_heads.py`'s, whose findings
    are anchored on a line of the Markdown and not of the scan. There is no
    page here to search and none is guessed at.
    """
    if mk.page is None:
        return Located(mk, subj, "NO-LAYER",
                       note="a section-head verdict: no page to search")
    want = gt.fold(subj)
    if not want:
        return Located(mk, subj, "NO-SUBJECT", note="no letters to search for")
    ws = [w for w in scan.words if w[0] == mk.page]
    hits = []
    for i in range(len(ws)):
        run, j = "", i
        while j < len(ws) and len(run) < len(want):
            run += gt.fold(ws[j][5])
            j += 1
            if run == want:
                hits.append(ws[i:j])
                break
            if not want.startswith(run):
                break
    if not hits:
        return Located(mk, subj, "OFF-LINE",
                       note=f"not in the layer of p{mk.page}")
    if len(hits) > 1:
        return Located(mk, subj, "AMBIGUOUS", note=f"{len(hits)} on p{mk.page}")
    run = hits[0]
    rect = (min(w[1] for w in run), min(w[2] for w in run),
            max(w[3] for w in run), max(w[4] for w in run))
    return Located(mk, subj, "OK", mk.page, rect)


# --- the commands ---------------------------------------------------------

def report(stem, got, verbose=False):
    """One line of counts a pass can put in a commit message, then the gaps."""
    tally = {v: 0 for v in VERDICTS}
    for g in got:
        tally[g.verdict] += 1
    total = sum(tally.values())
    head = f"{stem}: {total} rectless site(s)"
    print(head + "; " + ", ".join(f"{v.lower()} {tally[v]}"
                                  for v in VERDICTS if tally[v]))
    if verbose:
        for g in got:
            if g.verdict == "OK":
                continue
            where = f"md {g.marker.line}"
            print(f"  {g.verdict:<14} {where:<9} {g.marker.kind} "
                  f"{g.text!r} {g.note}")
    return tally


def write_back(path, text, got, write, verdicts=("OK", "INEXACT")):
    """Splice every `OK` site in, from the end of the file backwards.

    Backwards because a splice moves every offset after it, and the markers
    were collected against the text as it stands. One marker may name several
    sites; only its first takes the rect, and the rest are reported, because a
    marker holds one `rect=`. Splitting a marker into one per site is a change
    of text and not of coordinates, so it is not done here.
    """
    ok = [g for g in got if g.verdict in verdicts and g.rect is not None]
    first, extra = {}, []
    for g in ok:
        if g.marker.start in first:
            extra.append(g)
        else:
            first[g.marker.start] = g
    new = text
    for start in sorted(first, reverse=True):
        g = first[start]
        new = splice(new, g.marker, g.page, g.rect)
    if new.count("\n") != text.count("\n"):
        raise AssertionError("the splice moved the line count")
    if strip_rect(new) != strip_rect(text):
        raise AssertionError("the splice changed something other than the keys")
    if write:
        path.write_text(new, encoding="utf-8")
        print(f"wrote {path}: {len(first)} rect(s)")
    else:
        print(f"would write {path}: {len(first)} rect(s) (pass --write)")
    if extra:
        print(f"  {len(extra)} further site(s) named by a marker that already "
              f"took one; they want a marker of their own")
    return len(first), len(extra)


def stems(args):
    import mdpath
    if args.all:
        return sorted(p.stem for p in mdpath.md_dir().glob("*.md"))
    return [pathlib.Path(s).stem for s in args.stem]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("scan", "fix"))
    ap.add_argument("stem", nargs="*", help="a corpus stem, e.g. ONS_171")
    ap.add_argument("--all", action="store_true", help="every file in jons/")
    ap.add_argument("--write", action="store_true",
                    help="`fix` only: actually write the files")
    ap.add_argument("--exact-only", action="store_true",
                    help="leave out the boxes whose token the text layer reads "
                         "differently")
    ap.add_argument("--verbose", action="store_true",
                    help="name every site that gets no rect, and why")
    args = ap.parse_args(argv)
    if not args.stem and not args.all:
        ap.error("name a stem, or pass --all")

    import mdpath
    import garble_tiles as gt

    rc, totals = 0, {v: 0 for v in VERDICTS}
    for stem in stems(args):
        path = mdpath.resolve(stem)
        if not path.is_file():
            print(f"no Markdown at {path}", file=sys.stderr)
            rc = max(rc, EXIT_CANNOT)
            continue
        text = path.read_text(encoding="utf-8")
        if not markers(text, VERDICT_KINDS):
            continue
        if not (gt.PDF_DIR / f"{stem}.pdf").is_file():
            print(f"no scan for {stem}: {gt.PDF_DIR / (stem + '.pdf')}; "
                  f"set ONS_ARCHIVE_DIR", file=sys.stderr)
            rc = max(rc, EXIT_CANNOT)
            continue
        scan = gt.Scan(stem)
        got = locate(stem, text, scan, gt)
        if not got:
            continue
        tally = report(stem, got, args.verbose)
        for k, v in tally.items():
            totals[k] += v
        if args.command == "fix":
            write_back(path, text, got, args.write,
                       ("OK",) if args.exact_only else ("OK", "INEXACT"))
        if total_outstanding(tally):
            rc = max(rc, EXIT_FINDINGS)
    if args.all or len(args.stem) > 1:
        print("\ntotal: " + ", ".join(f"{v.lower()} {totals[v]}"
                                      for v in VERDICTS if totals[v]))
    return rc


def total_outstanding(tally):
    """Sites a backfill cannot settle: everything that is not a written rect."""
    return sum(v for k, v in tally.items() if k != "OK")


if __name__ == "__main__":
    sys.exit(main())
