#!/usr/bin/env python3
"""Find lists that a `jons/` Markdown file does not render as lists.

`pdfmd` reads a list on the page as running text. The items come out as
one paragraph (`1A: Coins bearing ... 1341. 1B: Coins bearing ...`), as
labelled lines kramdown joins into one (`i. The silver ...` / `ii. The
silver ...`), or with their labels dropped altogether (ONS_130's eight
Bhutanese coins became `Obv. ... Wt. 3.4g. Obv. As last ...`). None of
these renders as a list, and the last leaves nothing in the Markdown to
search for. The scan still shows the list, though: each item starts a new
line, at the same left edge as the others, usually with a label the text
layer kept even where the Markdown lost it.

    detect_lists.py lint ONS_130            # Markdown only, seconds
    detect_lists.py lint jons/*.md
    detect_lists.py screen ONS_130          # scan against Markdown
    detect_lists.py screen --all
    detect_lists.py screen ONS_130 --md old.md
    detect_lists.py rows ONS_130            # crop_sheets.py rows

`lint` needs no PDF. It reports:
    LINED     two or more lines or paragraphs opening with sequential labels
              kramdown does not read as list items -- `1)`, `(a)`, `ii.`,
              `1A:` -- whether they end in `<br>` or not
    UNMARKED  a bullet list whose items open with labels, with no
              `{: .labelled}` above it, so it renders a bullet and a label
    IAL       a `{: .labelled}` with no blank line above it (kramdown hangs
              it on the paragraph instead), no bullet item under it, or an
              item under it with no label (the bullet is hidden, so nothing
              marks the item)
    FALSE-OL  a one-item `{: start="N"}` list under a paragraph that stops
              mid-clause -- not a list at all, but a severed citation whose
              continuation opens on a page or a year (`...(Kochnev 1997,
              282/1248,` + `1252. And it was ...`). Reported here only
              because the list it renders is the visible symptom and this is
              the screen somebody working lists runs; the defect belongs to
              `clean-ocr-formatting`, whose `detect_severed_paragraphs.py`
              judges it properly against the severed line above

`screen` reads the scan's text layer for runs of two or more lines at one
left edge whose labels count up -- arabic, roman, letter, digit+letter, read
OCR-tolerantly (`lA` is 1A, `ili.` is iii., a bare `1` followed by a
typewriter tab is 1., and `I` / `II` with the dots lost count on consecutive
lines only) -- with the lines of each item between them. Each line
is placed in the Markdown, and each break the page makes is read off what
the Markdown has there: a list item, a `<br>`, a paragraph break, or nothing
(a soft break or the middle of a line, both of which render as a space).
Verdicts:
    FLATTENED  an item glued to the one before it: the Markdown has no
               break where the page starts the next item. Labels the
               Markdown dropped are listed.
    NOT-LIST   every item starts its own line or paragraph, but not as a
               list item -- labelled paragraphs, or `<br>` lines
    RUN-ON     (`--loose`) the items are separate, but a short line inside
               one is run on into the next (ONS_130's Copper / Obverse /
               Reverse lines before they were given `<br>`)
    OK / UNPLACED  shown with -v; UNPLACED is a run the Markdown match was
               too weak to judge

Exit status 1 when anything is reported. Pages are 0-based, as in every
`page=N` marker, and `rect=` is in PDF points for `detect_script_garble.py
render --clip`.

Blind spots: a list whose items carry no label is not looked for at all --
a screen for short lines at one left edge was tried and dropped, because on
these justified typescripts it mostly finds the narrow columns of two-column
pages (8,719 hits); a list set in two columns side by side reads as a table
and is skipped (`detect-missing-tables`' job); a run whose text layer and
Markdown disagree badly (catalogue rows, heavy garble on either side) comes
back UNPLACED.
"""
import argparse
import os
import pathlib
import re
import statistics
import sys

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF only exposes the legacy `fitz` name
    try:
        import fitz
    except ImportError as exc:  # pragma: no cover
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF "
                 f"(see .claude/skills/requirements.txt).")

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "restore-headings" / "scripts"))
_stderr, sys.stderr = sys.stderr, open(os.devnull, "w")  # its archive warning; main() gives ours
try:
    from detect_headings import mostly_words, normalize  # noqa: E402
finally:
    sys.stderr.close()
    sys.stderr = _stderr

# MuPDF writes a dead font, a broken cmap or a bad stream length to
# *stdout*, where `survey.py` counts it as one more finding (#316).
# Display off; the buffer is re-emitted on stderr, where it belongs.
sys.path.insert(0, str(HERE.parents[2] / "shared"))
from mupdf_quiet import quiet            # noqa: E402 -- after the path insert
import line_verdicts as LV               # noqa: E402 -- after the path insert
quiet()

# ONS_ARCHIVE_DIR overrides the default checkout-relative path -- set it when
# the ons-website PDFs live somewhere else on this machine (they come from
# the private esnible/ons-website repo, not this one, so the path varies).
PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
).expanduser()
# Without it, `screen` and `rows` exit 2 -- the code for "could not reach my
# inputs" (#300). `lint` is Markdown-only and unaffected. 0 is a clean file
# and 1 is a file with findings; both are measurements, and a screen that
# never opened the scan is neither. Exiting 0 on an empty stdout is what let
# `survey.py` record `0 lists` with the day's date across the corpus.
MD_DIR = HERE.parents[4] / "jons"

# --- tuned defaults -------------------------------------------------------
# EDGE: points two lines' left edges may differ by and still be one column
#   of items. The scans wobble by a point or two; a paragraph indent is 20+.
# COL_GAP: fraction of the page width. Text-layer fragments on one baseline
#   further apart than this are two columns, not one line.
# MAX_BETWEEN: lines an item may run to between one label and the next.
# SLACK: points of room a line may leave at its end over and above the next
#   line's first word and a space, before the break counts as deliberate.
#   STRONG adds this fraction of the measure, for breaks with no label to
#   back them up (a short line inside an item): a ragged-right
#   typescript leaves a few characters of room on half its lines.
# K / LEAD / SNAP: Markdown matching -- see MdIndex.
EDGE, COL_GAP, MAX_BETWEEN, SLACK, STRONG = 6.0, 0.18, 12, 4.0, 0.15
K, LEAD, SNAP = 7, 2, 3
DEBUG = False

# --- labels ---------------------------------------------------------------


def _to_roman(n):
    out = ""
    for v, s in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out, n = out + s, n - v
    return out


ROMAN = {_to_roman(n): n for n in range(1, 40)}
LABEL_RE = re.compile(
    r"(?P<open>\()?(?P<lab>\d{1,3}[A-Za-z]|\d{1,3}|[ivxIVX]{1,6}|[ivxl1]{2,6}|[A-Za-z])"
    r"\\?(?P<close>[.):])(?=\s+\S)")
# The text layer's `lA Coins bearing ...`: a digit+letter label whose `1`
# came back `l` or `I` and whose colon was lost.
BARE_KEY_RE = re.compile(r"(?P<lab>[lI1]|\d{1,2})(?P<let>[A-H])(?=\s+[A-Z])")
REST_RE = re.compile(r"\s*[\w\"'‘“(\[*]")


def parse_label(text, ocr=False):
    """(candidates, label) for a label opening `text`, else None.

    A candidate is (kind, value). `i` is both roman 1 and the letter i, so a
    label can carry several; the run that takes it settles which. With
    `ocr`, a lone `l` or `I` may also be the digit 1."""
    m = LABEL_RE.match(text)
    if m:
        lab, close = m["lab"], m["close"]
        if m["open"] and close != ")":
            return None
        key = re.fullmatch(r"\d{1,3}[A-Za-z]", lab)
        if close == ":" and not key:
            return None
        rest = text[m.end():]
        if not REST_RE.match(rest):
            return None
        # `A. K. Narain`: initials, not a label
        if len(lab) == 1 and lab.isupper() and close == "." \
                and re.match(r"\s*[A-Z]\.", rest):
            return None
        low, cands = lab.lower(), set()
        if lab.isdigit():
            cands.add(("n", int(lab)))
        elif key:
            cands.add(("k", int(lab[:-1]) * 100 + ord(low[-1]) - 96))
        else:
            case = "u" if lab.isupper() else "l"
            if low in ROMAN:
                cands.add(("r", ROMAN[low]))
            if len(lab) == 1:
                cands.add(("a" + case, ord(low) - 96))
            if ocr and lab in ("l", "I"):
                cands.add(("n", 1))
        if ocr and not any(k[0] == "r" for k in cands) \
                and len(lab) > 1 and re.fullmatch(r"[ivxl1]+", lab) \
                and re.sub(r"[l1]", "i", lab) in ROMAN:
            cands.add(("r", ROMAN[re.sub(r"[l1]", "i", lab)]))
        return (frozenset(cands), m.group(0)) if cands else None
    if ocr:
        m = BARE_KEY_RE.match(text)
        if m:
            n = 1 if m["lab"] in "lI" else int(m["lab"])
            return frozenset({("k", n * 100 + ord(m["let"].lower()) - 96)}), m.group(0)
    return None


def follows(prev, cur, kind=None):
    """The kind under which `cur` is the label after `prev`, else None."""
    for k, v in prev:
        if kind and k != kind:
            continue
        nxt = {v + 1}
        if k == "k":  # 1A -> 1B, and 1B -> 2A
            nxt.add((v // 100 + 1) * 100 + 1)
        if any(k2 == k and v2 in nxt for k2, v2 in cur):
            return k
    return None


def label_norm(label):
    """A label as normalize() spells it, with the text layer's l/I for 1."""
    s = normalize(label)[0]
    return s


# --- the scan -------------------------------------------------------------


TAB_LABEL_RE = re.compile(r"\(?(\d{1,3}|[ivx]{1,5}|[a-h])[.)]?$")


def tab_label(ws, charw):
    """A label the text layer kept only as a word followed by a tab."""
    if len(ws) < 2 or not TAB_LABEL_RE.fullmatch(ws[0][4]):
        return None
    if ws[1][0] - ws[0][2] < 3 * charw + 4:
        return None
    return parse_label(ws[0][4].rstrip(".)") + ". " + ws[1][4], ocr=True)


BARE_ROMAN_RE = re.compile(r"(?P<lab>[IVX]{1,5}|[ivx]{2,5})(?=\s+[A-Z])")


def bare_roman(text):
    """A roman label whose full stop the text layer lost, as ONS_130's
    `I The silver 100 kurus piece` / `II The silver 1 lira`. Alone it is
    worthless -- `I think` -- so label_runs() keeps a run of these only when
    the numbers count up from one line to the next."""
    m = BARE_ROMAN_RE.match(text)
    if m and m["lab"].lower() in ROMAN:
        return frozenset({("r", ROMAN[m["lab"].lower()])}), m["lab"]
    return None


def gutter(frags, width):
    """x of the right column's left edge, on a page set in two columns.

    `COL_GAP` alone cannot see a tightly set gutter: IS_029 leaves 22 points
    between its columns on a 592-point page, a sixth of what that fraction
    allows, so every baseline merged into one line that read straight across
    the page -- entry 5's citation came back glued to the middle of entry 9's
    annotation, and the run was judged against the wrong Markdown. The
    columns give themselves away by their left edges instead: a two-column
    page starts a crowd of fragments at each of two x values and none
    between them. Returns None unless the page shows that pattern, so a
    single-column page merges exactly as before.
    """
    starts = sorted(min(w[0] for w in ws) for ws in frags)
    if len(starts) < 20:
        return None
    groups = []
    for x in starts:
        if groups and x - groups[-1][0] <= EDGE:
            groups[-1].append(x)
        else:
            groups.append([x])
    big = sorted((g for g in groups if len(g) >= 8), key=len, reverse=True)
    if len(big) < 2:
        return None
    a, b = sorted((big[0][0], big[1][0]))
    if a < 0.35 * width and 0.40 * width < b < 0.65 * width:
        return b - EDGE
    return None


def page_lines(page):
    """The page's lines as a reader sees them, per column, in reading order.

    Built from word boxes so that each line knows its widest internal gap (a
    table row has one) and the width of its first word (what the line above
    would have had to fit to make the break a wrap)."""
    width = page.rect.width
    frags = {}
    for x0, y0, x1, y1, word, block, line, _ in page.get_text("words"):
        frags.setdefault((block, line), []).append((x0, y0, x1, y1, word))
    frags = sorted(frags.values(), key=lambda ws: (min(w[1] for w in ws),
                                                   min(w[0] for w in ws)))
    gut = gutter(frags, width)
    lines = []
    for ws in frags:
        y0 = min(w[1] for w in ws)
        x0, x1 = min(w[0] for w in ws), max(w[2] for w in ws)
        for ln in reversed(lines[-4:]):
            if gut and (ln["x0"] < gut <= x0 or x0 < gut <= ln["x0"]):
                continue            # two columns, however narrow the gutter
            if abs(ln["y0"] - y0) <= 2.5 and x0 - ln["x1"] < COL_GAP * width \
                    and ln["x0"] - x1 < COL_GAP * width:
                ln["words"].extend(ws)
                ln["x0"], ln["x1"] = min(ln["x0"], x0), max(ln["x1"], x1)
                break
        else:
            lines.append({"y0": y0, "x0": x0, "x1": x1, "words": list(ws)})
    for ln in lines:
        ws = sorted(ln["words"])
        ln["y1"] = max(w[3] for w in ws)
        ln["text"] = " ".join(w[4] for w in ws)
        chars = sum(len(w[4]) for w in ws)
        ln["charw"] = sum(w[2] - w[0] for w in ws) / chars if chars else 5.0
        ln["tab"] = tab_label(ws, ln["charw"])
        gaps = [b[0] - a[2] for a, b in zip(ws, ws[1:])]
        if gaps and (ln["tab"] or parse_label(ws[0][4] + " x", ocr=True)):
            gaps = gaps[1:]  # `1.    The coin looks ...`: a tab after the label
        ln["gap"] = max(gaps, default=0.0)
        ln["first"] = ws[0][2] - ws[0][0]
        ln["col"] = 0 if ln["x0"] < 0.45 * width else 1
    long_x1 = [l["x1"] for l in lines if len(l["text"]) >= 40]
    columns = []
    for col in (0, 1):
        cl = sorted((l for l in lines if l["col"] == col), key=lambda l: l["y0"])
        if not cl:
            continue
        own = sorted(l["x1"] for l in cl if len(l["text"]) >= 40)
        ref = own if len(own) >= 4 else sorted(long_x1)
        if not ref:
            continue
        right = ref[int(len(ref) * 0.9)]
        lefts = sorted(l["x0"] for l in cl if len(l["text"]) >= 40) or [cl[0]["x0"]]
        deltas = [b["y0"] - a["y0"] for a, b in zip(cl, cl[1:]) if 0 < b["y0"] - a["y0"] < 40]
        leading = statistics.median(deltas) if deltas else 12.0
        for l in cl:
            l["right"], l["measure"], l["leading"] = right, right - lefts[0], leading
        columns.append(cl)
    return columns


def room(a, b, strong=False):
    """True when line `a` stops with room left for line `b`'s first word."""
    need = b["first"] + 2 * b["charw"] + SLACK
    if strong:
        need += STRONG * a["measure"]
    return a["right"] - a["x1"] > need


def tabular(ln):
    return ln["gap"] > 4 * ln["charw"] + 6


def label_runs(lines):
    """Runs of lines whose labels count up at one left edge.

    Returns dicts with `members` (line indices, items and the lines between
    them), `labels` (indices of the labelled lines) and `kind`."""
    parsed, bare = [None] * len(lines), set()
    for i, ln in enumerate(lines):
        if tabular(ln) or len(ln["text"]) < 4:
            continue
        lab = parse_label(ln["text"], ocr=True) or ln["tab"]
        if not lab:
            lab = bare_roman(ln["text"])
            if lab:
                bare.add(i)
        if lab:
            parsed[i] = lab
    runs = []
    for i, lab in enumerate(parsed):
        if not lab:
            continue
        x = lines[i]["x0"]
        best = None
        for run in runs:
            j = run["labels"][-1]
            if abs(lines[j]["x0"] - x) > EDGE or i - j > MAX_BETWEEN + 1:
                continue
            between = range(run["members"][-1] + 1, i)
            if any(lines[b]["x0"] < x - EDGE for b in between):
                continue  # text back at a smaller indent ended the list
            if (i in bare or j in bare) and i - j != 1:
                continue  # a bare numeral is a label only on the next line
            kind = follows(parsed[j][0], lab[0], run["kind"])
            if kind:
                best = (run, kind)
        if best:
            run, kind = best
            run["kind"] = kind
            run["members"].extend(range(run["members"][-1] + 1, i + 1))
            run["labels"].append(i)
        else:
            runs.append({"members": [i], "labels": [i], "kind": None})
    out = []
    for run in runs:
        if len(run["labels"]) < 2:
            continue
        # the last item's own lines, as long as the longest item before it
        labs = run["labels"]
        longest = max(b - a for a, b in zip(labs, labs[1:])) - 1
        hang = {round(lines[m]["x0"]) for m in run["members"] if m not in labs}
        x = lines[labs[-1]]["x0"]
        j = labs[-1]
        while longest > 0 and j + 1 < len(lines):
            nxt = lines[j + 1]
            if parsed[j + 1] or nxt["y0"] - lines[j]["y0"] > 1.6 * nxt["leading"]:
                break
            if not (abs(nxt["x0"] - x) <= EDGE or any(abs(nxt["x0"] - h) <= EDGE for h in hang)):
                break
            j += 1
            longest -= 1
            run["members"].append(j)
        run["parsed"] = {i: parsed[i] for i in labs}
        out.append(run)
    return out


# --- the Markdown ---------------------------------------------------------

DROP_RE = re.compile(r"<!--.*?-->|<[^>\n]+>|\]\([^)\s]*\)")
IAL_RE = re.compile(r"^\s*\{:.*\}\s*$")
ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d{1,9}\.)\s+")
HEAD_RE = re.compile(r"^\s{0,3}#{1,6}\s")
FENCE_RE = re.compile(r"^\s*```")


class MdIndex:
    """The Markdown as one normalized string, mapped back to rows.

    Lines of the scan are placed by voting: every K-character chunk of a
    line's normalized text that occurs in the Markdown proposes where the
    line starts, and the best-supported start wins, preferring one at or
    after the previous line's. The text layer and the Markdown were OCR'd
    separately, so whole-line matching fails exactly where the list is.
    """

    def __init__(self, text):
        self.rows = text.split("\n")
        chars, where, self.kind, self.first = [], [], [], []
        in_fence = in_comment = False
        for r, line in enumerate(self.rows):
            kind = "text"
            if FENCE_RE.match(line):
                in_fence, kind = not in_fence, "fence"
            elif in_fence:
                kind = "fence"
            elif not line.strip():
                kind = "blank"
            elif IAL_RE.match(line):
                kind = "ial"
            elif line.lstrip().startswith("|"):
                kind = "table"
            elif HEAD_RE.match(line):
                kind = "heading"
            elif ITEM_RE.match(line):
                kind = "item"
            keep = line
            if in_comment:
                end = keep.find("-->")
                if end < 0:
                    keep = ""
                else:
                    keep, in_comment = " " * (end + 3) + keep[end + 3:], False
            start = keep.find("<!--")
            if start >= 0 and keep.find("-->", start) < 0:
                keep, in_comment = keep[:start], True
            keep = DROP_RE.sub(lambda m: " " * len(m.group(0)), keep)
            if kind == "ial":
                keep = ""
            first = None
            for col, ch in enumerate(keep):
                if ch.isalnum():
                    if first is None:
                        first = len(chars)
                    chars.append(ch.lower())
                    where.append((r, col))
            if first is None and kind == "text":
                kind = "comment"  # nothing left once the markup is gone
            self.kind.append(kind)
            self.first.append(first)
        self.norm, self.where = "".join(chars), where
        self.index = {}
        for i in range(len(self.norm) - K + 1):
            self.index.setdefault(self.norm[i:i + K], []).append(i)

    def locate(self, needle, cursor=0):
        """Normalized index where `needle` starts in the Markdown, or None."""
        if len(needle) < K + 2:
            return None
        step = 2 if len(needle) < 30 else 3
        offsets = list(range(0, len(needle) - K + 1, step))
        hits = {}
        for o in offsets:
            at = self.index.get(needle[o:o + K], ())
            if len(at) > 40:
                continue
            for p in at:
                hits.setdefault(p - o, []).append(o)
        if not hits:
            return None
        keys = sorted(hits)
        scored = []
        for k in keys:
            near = [o for k2 in keys if abs(k2 - k) <= 4 for o in hits[k2]]
            scored.append((len(near), k))
        need = max(2, len(offsets) // 4)
        good = [(n, k) for n, k in scored if n >= need]
        if not good:
            return None
        best = max(good)
        # A repeated line (`Reverse: As no. 3.`, six times in ONS_130) matches
        # everywhere equally well; the copy to take is the next one ahead.
        fwd = [(n, k) for n, k in good if k >= cursor - 50]
        if fwd and max(fwd)[0] >= 0.6 * best[0]:
            top = max(n for n, _ in fwd)
            n, k = min(((n, k) for n, k in fwd if n >= 0.8 * top), key=lambda c: c[1])
        else:
            n, k = best
        # the start the earliest matching chunk implies: a label the two
        # OCRs read differently sits at the front, and shifts nothing after it
        cluster = [(o, k2) for k2 in keys if abs(k2 - k) <= 4 for o in hits[k2]]
        return max(0, min(cluster)[1])

    def has_label(self, at, want):
        """Whether the Markdown has a label where a line placed at `at` starts.

        On a row of its own, any label will do -- the two OCRs read labels
        differently (`lA` / `1A:`, `ili.` / `iii.`), and an ordered item's
        marker is its label. Inside a row, `want` itself has to sit at the
        match or just before it: the match starts at the first chunk both
        OCRs agree on, which can be just past a label too short to make one.
        """
        r = self.where[at][0]
        if at - self.first[r] <= LEAD:
            row = self.rows[r]
            if self.kind[r] == "item" and re.match(r"\s*\d{1,9}\.\s", row):
                return True
            return bool(parse_label(re.sub(r"^\s*[-*+]\s+", "", row).lstrip(), ocr=True))
        alts = {want, re.sub(r"^[li]", "1", want), re.sub(r"[l1]", "i", want)}
        return any(self.norm[at - len(a) - k:at - k] == a for a in alts for k in (0, 1)) \
            or any(self.norm[at:at + len(a)] == a for a in alts)

    def at(self, b):
        """(row, col) of normalized index b."""
        return self.where[b]

    def boundary(self, a, alen, b):
        """What the Markdown has between a line placed at `a` (`alen`
        normalized characters long) and the next line, placed at `b`."""
        if a is None or b is None or not a < b <= a + alen * 1.5 + 80:
            return "UNPLACED", b
        r, _ = self.where[b]
        # a line the Markdown starts on a new row, minus a label it dropped,
        # is placed a character or two before that row
        for d in range(1, SNAP + 1):
            if b + d < len(self.where) and self.where[b + d][0] != r \
                    and b - self.first[r] > LEAD:
                b = b + d
                r = self.where[b][0]
                break
        if b - self.first[r] <= LEAD:
            if self.kind[r] == "item":
                return "ITEM", b
            if self.kind[r] in ("table", "heading", "fence"):
                return "BLOCK", b
            p = r - 1
            if p < 0 or self.kind[p] in ("blank", "ial", "comment", "heading",
                                         "table", "fence"):
                return "PARA", b
            if re.search(r"<br\s*/?>\s*$", self.rows[p]):
                return "BR", b
            return "FLAT", b
        pr, pc = self.where[b - 1]
        if pr == r and re.search(r"<br\s*/?>", self.rows[r][pc:self.where[b][1]]):
            return "BR", b
        return "FLAT", b


# --- screen ---------------------------------------------------------------


def judge(lines, members, labels, parsed, md, cursor):
    """(verdict, detail dict, new cursor) for one run."""
    locs, lens = {}, {}
    for i in members:
        needle = normalize(lines[i]["text"])[0]
        lens[i] = len(needle)
        locs[i] = md.locate(needle, cursor)
        if locs[i] is not None:
            cursor = locs[i]
    flat = notlist = unplaced = checked = glued = 0
    missing, starts = [], {}
    for a, b in zip(members, members[1:]):
        is_label = b in labels
        if not is_label and not room(lines[a], lines[b], strong=True):
            continue  # a wrap inside an item
        checked += 1
        cls, at = md.boundary(locs[a], lens[a], locs[b])
        starts[b] = at
        if DEBUG:
            where = md.where[at][0] + 1 if at is not None else "?"
            print(f"      {cls:8} md {where}: {lines[b]['text'][:60]!r}")
        if cls == "UNPLACED":
            unplaced += 1
        elif cls == "FLAT":
            flat += 1
            glued += is_label
        elif is_label and cls in ("PARA", "BR"):
            notlist += 1
    for i in labels:
        at = starts.get(i, locs[i])
        want = label_norm(parsed[i][1]) if parsed else ""
        if at is not None and want and not md.has_label(at, want):
            missing.append(parsed[i][1].strip())
    placed = [locs[i] for i in members if locs[i] is not None]
    if placed:
        cursor = min(placed)  # a run nested inside this one is judged next
    rows = (md.where[min(placed)][0] + 1, md.where[max(placed)][0] + 1) if placed else None
    if glued:
        verdict = "FLATTENED"
    elif flat:
        verdict = "RUN-ON"
    elif notlist:
        verdict = "NOT-LIST"
    elif not checked or unplaced * 2 > checked:
        verdict = "UNPLACED"
    else:
        verdict = "OK"
    return verdict, {"rows": rows, "missing": missing, "glued": glued, "inner": flat - glued}, cursor


def settling_verdict(md_lines, rows):
    """The `line-ok`/`line-deferred` covering a run's own Markdown lines.

    A `lists` finding is a *run* spanning a range of lines, not one line, so
    a verdict anywhere inside the range answers it: the reader who settled
    the run read it whole, and which of its lines they put the marker on is
    not a fact about the finding. The marker goes on the run's first line by
    convention, because that is the line the screen names.

    `rows` is 1-based and may be `None` -- an UNPLACED run with nothing
    placed has no Markdown range at all, and nothing line-scoped can reach
    it. That is a real limit and not an oversight: a verdict about a line
    cannot settle a finding that could not be tied to a line. Those are
    `rect=`'s business (#450).

    This reads the **raw** lines. `DROP_RE` blanks every comment before the
    run detection, which is #461's "invisible to it by construction" -- but
    that blanking is right and must stay: it pads with spaces of the same
    width so the normalised text keeps its offsets, which is what lets a run
    be placed at all. So the marker is read from the file's own lines beside
    the matcher rather than let through it.
    """
    if not rows:
        return None
    lo, hi = rows
    for n in range(lo, hi + 1):
        if 0 < n <= len(md_lines):
            v = LV.settles(md_lines[n - 1], "lists")
            if v is not None:
                return v
    return None


def screen_file(stem, md_path, loose):
    pdf_path = PDF_DIR / f"{stem}.pdf"
    text = md_path.read_text(encoding="utf-8")
    md_lines = text.split("\n")
    md = MdIndex(text)
    found, cursor = [], 0
    with fitz.open(pdf_path) as doc:
        for pno, page in enumerate(doc):
            for lines in page_lines(page):
                for run in label_runs(lines):
                    members, labels, parsed = run["members"], run["labels"], run["parsed"]
                    verdict, detail, cursor = judge(lines, members, labels, parsed, md, cursor)
                    sel = [lines[m] for m in members]
                    found.append({
                        "settled": settling_verdict(md_lines, detail["rows"]),
                        "verdict": verdict, "page": pno,
                        "rect": (min(l["x0"] for l in sel), min(l["y0"] for l in sel),
                                 max(l["x1"] for l in sel), max(l["y1"] for l in sel)),
                        "labels": [parsed[i][1].strip() for i in labels],
                        "text": sel[0]["text"], **detail})
    return found


REPORTED = ("FLATTENED", "NOT-LIST")
LOOSE = ("RUN-ON",)


def describe(f):
    labs = f["labels"]
    span = f"{labs[0]}..{labs[-1]} ({len(labs)})" if labs else "no labels"
    rows = f"md {f['rows'][0]}-{f['rows'][1]}" if f["rows"] else "md ?"
    x0, y0, x1, y1 = f["rect"]
    out = (f"  {f['verdict']:9} p{f['page']:<3} {rows:12} rect={x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}"
           f"  {span}  {f['text'][:50]!r}")
    if f["verdict"] in ("FLATTENED", "RUN-ON"):
        out += (f"\n{'':14}{f['glued']} item(s) glued to the one before, "
                f"{f['inner']} short line(s) run on inside items")
    if f["missing"] and f["verdict"] in REPORTED + LOOSE:
        out += f"\n{'':14}label(s) not in the Markdown: {' '.join(f['missing'])}"
    return out


def cmd_screen(args):
    stems = stems_of(args)
    status, unreachable = 0, 0
    for stem in stems:
        md_path = pathlib.Path(args.md) if args.md else MD_DIR / f"{stem}.md"
        if not (PDF_DIR / f"{stem}.pdf").exists() or not md_path.exists():
            pdf = PDF_DIR / f"{stem}.pdf"
            print(f"{stem}: " + (f"no PDF at {pdf}" if not pdf.exists()
                                 else f"no Markdown at {md_path}"))
            unreachable += 1
            continue
        found = screen_file(stem, md_path, args.loose)
        shown = REPORTED + (LOOSE if args.loose else ())
        counts = {}
        for f in found:
            v = f["verdict"] if f["verdict"] in shown + ("OK", "UNPLACED") else "OK"
            counts[v] = counts.get(v, 0) + 1
        # A settled run is one somebody read and answered, so it is not work
        # -- but the number is not allowed to go missing with it. A count
        # that fell because the list was rebuilt and one that fell because a
        # reader rejected the finding are different facts (#461).
        settled = [f for f in found
                   if f["settled"] is not None and f["verdict"] in shown]
        todo = sum(counts.get(v, 0) for v in shown) - len(settled)
        tail = "  ".join(f"{v} {counts[v]}" for v in shown + ("OK", "UNPLACED") if v in counts)
        if settled:
            tail += f"  SETTLED {len(settled)}"
        print(f"{stem}: {len(found)} run(s) | {tail or 'none'} -- "
              + (f"{todo} to look at" if todo else "nothing outstanding"))
        for f in found:
            if f["settled"] is not None and not args.verbose:
                continue
            if f["verdict"] in shown or args.verbose:
                print(describe(f))
        # Printed in every mode: a verdict that is doing nothing is the one
        # thing its writer cannot find out any other way (#445).
        for n, v in LV.file_faults(md_path.read_text(encoding="utf-8").split("\n")):
            print(f"  md line {n}: {v.says()}")
        status |= bool(todo)
    # 2 before 1: a run that could not reach one of its files has not measured
    # what it was asked about, whatever it found in the rest.
    return 2 if unreachable else status


def cmd_rows(args):
    out, unreachable = [], 0
    for stem in args.stems:
        md_path = pathlib.Path(args.md) if args.md else MD_DIR / f"{stem}.md"
        if not (PDF_DIR / f"{stem}.pdf").exists() or not md_path.exists():
            # No `#` prefix: the prefix is a stdout convention for comment
            # lines, and on stderr it only made the message look accounted for.
            pdf = PDF_DIR / f"{stem}.pdf"
            print(f"{stem}: " + (f"no PDF at {pdf}" if not pdf.exists()
                                 else f"no Markdown at {md_path}"),
                  file=sys.stderr)
            unreachable += 1
            continue
        excepted = 0
        for f in screen_file(stem, md_path, args.loose):
            if f["verdict"] not in REPORTED + (LOOSE if args.loose else ()):
                continue
            if f["settled"] is not None:
                excepted += 1
                continue
            x0, y0, x1, y1 = f["rect"]
            where = f"line {f['rows'][0]}" if f["rows"] else f"p{f['page']}"
            labs = f"{f['labels'][0]}..{f['labels'][-1]}" if f["labels"] else ""
            out.append(f"{stem}\t{where} {f['verdict']} {labs}".rstrip()
                       + f"\t{f['page']}\t@{x0 - 4:.0f},{y0 - 3:.0f},{x1 + 4:.0f},{y1 + 3:.0f}")
        # `survey.py`'s channel for "these findings exist and are settled",
        # so the verdict reaches `screens.tsv`'s `excepted` column instead of
        # vanishing with the finding it retired.
        if excepted:
            out.append(f"# excepted {excepted} {stem}")
    print("\n".join(out))
    if unreachable:
        return 2
    return 1 if out else 0


# --- lint -----------------------------------------------------------------

LABELLED_IAL_RE = re.compile(r"^\s*\{:[^}]*\.labelled\b[^}]*\}\s*$")
# `{: start="1252"}` -- what `scripts/fix_list_starts.rb` writes above an
# ordered list that does not begin at 1.
START_IAL_RE = re.compile(r"^\s*\{:\s*start=\"(\d+)\"\}\s*$")
OL_ITEM_RE = re.compile(r"^\s{0,3}\d{1,9}\.\s")
# Trailing quotes, brackets and emphasis a sentence's full stop can hide behind.
CLOSERS = "\"'’”»)]}*_"
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
BARE_LABEL_RE = re.compile(r"(?P<lab>\d{1,3}|[ivx]{1,6}|[a-z])(?=\s+\S)")
# IS_027's king-list numbers forty rulers and marks three more with an
# asterisk, for princes who probably struck coins but whose coins are not
# known. It is a printed label like any other, and it has to be escaped in
# the source or kramdown reads `- * Name` as a nested bullet list.
STAR_LABEL_RE = re.compile(r"\\?\*(?=\s+\S)")


def bare_labels(items):
    """Rows of `items` whose label is printed with no full stop after it.

    ONS_128's footnotes to the Jammu table are typed `1 Drapery below
    shield shown as`, keys and no punctuation, and the convention copies a
    label as the page prints it. A lone numeral opening an item is not a
    label on its own -- `- 1967 saw the first of them` is a sentence -- so
    one is only believed when the item beside it carries the label that
    counts up from it. That makes this far narrower than teaching
    `parse_label` about bare labels, which would read a label into the
    opening of every item that starts with a number.

    The neighbour's own label may be punctuated: IS_027's king-list prints
    `38.` and `40.` either side of a `39` whose full stop the typesetter
    dropped, and a bare label with a stopped one counting on from it is
    believed on the same evidence as two bare ones."""
    seen = []
    for k, text in items:
        got = parse_label(text)
        if got:
            seen.append((k, got[0], False))
            continue
        m = BARE_LABEL_RE.match(text)
        got = parse_label(m["lab"] + ". x") if m else None
        seen.append((k, got[0] if got else None, True))
    out = set()
    for (ka, a, bare_a), (kb, b, bare_b) in zip(seen, seen[1:]):
        if a and b and follows(a, b):
            out.update(k for k, is_bare in ((ka, bare_a), (kb, bare_b)) if is_bare)
    return out
INLINE_OL_RE = re.compile(r"(?:^|\s\s)(\d{1,4})\.\s")


def sibling_ol(rows, kinds, item_row, n, reach=2):
    """True when a numbered item within 4 of `n` sits near `item_row`.

    Looks `reach` prose blocks each way, and mid-line as well as at the start
    of one, because a real numbered run in this corpus is written one item per
    block and pdfmd glues the occasional item into its neighbour's text.
    """
    for step in (-1, 1):
        r, blocks_seen = item_row, 0
        while 0 <= r < len(rows) and blocks_seen <= reach:
            r += step
            if not (0 <= r < len(rows)):
                break
            if kinds[r] == "blank":
                blocks_seen += 1
                continue
            if kinds[r] not in ("item", "text", "ial"):
                break
            for mm in INLINE_OL_RE.finditer(rows[r]):
                if abs(int(mm.group(1)) - n) <= 4:
                    return True
    return False


def lint_file(path):
    rows = path.read_text(encoding="utf-8").split("\n")
    kinds, in_fence = [], False
    for line in rows:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            kinds.append("fence")
        elif in_fence:
            kinds.append("fence")
        elif not line.strip():
            kinds.append("blank")
        elif LABELLED_IAL_RE.match(line):
            kinds.append("labelled-ial")
        elif IAL_RE.match(line):
            kinds.append("ial")
        elif line.lstrip().startswith(("|", "<!--")) or HEAD_RE.match(line):
            kinds.append("skip")
        elif BULLET_RE.match(line):
            kinds.append("bullet")
        elif ITEM_RE.match(line):
            kinds.append("item")
        else:
            kinds.append("text")
    found = []

    def chains(entries, link):
        """Group (row, cands, label) entries into runs that count up."""
        runs = []
        for e in entries:
            for run in reversed(runs):
                kind = follows(run["last"][1], e[1], run["kind"])
                if kind and link(run["last"], e):
                    run.update(kind=kind, last=e)
                    run["rows"].append(e)
                    break
            else:
                runs.append({"kind": None, "last": e, "rows": [e]})
        return [r["rows"] for r in runs if len(r["rows"]) >= 2]

    # LINED: label-led rows that are not list items
    plain = []
    for r, line in enumerate(rows):
        if kinds[r] != "text":
            continue
        lab = parse_label(line.lstrip())
        if lab and not (lab[1].strip()[:-1].isdigit() and lab[1].strip().endswith(".")):
            plain.append((r, lab[0], lab[1].strip(), len(line) - len(line.lstrip())))

    def near(a, b):
        between = [k for k in range(a[0] + 1, b[0]) if kinds[k] not in ("blank",)]
        return b[0] - a[0] <= 12 and len(between) <= 4 and abs(a[3] - b[3]) <= 1 \
            and all(kinds[k] in ("text", "ial") for k in between)
    for run in chains(plain, near):
        found.append((run[0][0], "LINED", f"{run[0][2]}..{run[-1][2]} ({len(run)})",
                      rows[run[0][0]]))

    # UNMARKED and IAL
    for r, line in enumerate(rows):
        if kinds[r] == "labelled-ial":
            nxt = r + 1
            if r > 0 and kinds[r - 1] != "blank":
                found.append((r, "IAL", "no blank line above, so it attaches to the paragraph", line))
            if nxt >= len(rows) or kinds[nxt] != "bullet":
                found.append((r, "IAL", "no bullet item under it", line))
                continue
            indent = len(BULLET_RE.match(rows[nxt]).group(1))
            k, items = nxt, []
            while k < len(rows) and kinds[k] != "blank" or (
                    k + 1 < len(rows) and kinds[k] == "blank" and kinds[k + 1] == "bullet"
                    and len(BULLET_RE.match(rows[k + 1]).group(1)) == indent):
                if kinds[k] == "bullet" and len(BULLET_RE.match(rows[k]).group(1)) == indent:
                    items.append((k, BULLET_RE.match(rows[k]).group(2)))
                k += 1
            bare = bare_labels(items)
            for k, text in items:
                if not parse_label(text) and k not in bare \
                        and not STAR_LABEL_RE.match(text):
                    found.append((k, "IAL", "item has no label, and its bullet is hidden",
                                  rows[k]))
    bullets = []
    for r, line in enumerate(rows):
        if kinds[r] != "bullet":
            continue
        m = BULLET_RE.match(line)
        lab = parse_label(m.group(2))
        if lab and re.fullmatch(r"[A-Z]\.", lab[1].strip()) \
                and re.match(r"[A-Z]\.\s+[A-Z][a-z]", m.group(2)):
            continue  # an initial: `- R. Gobl, The Roman ...`
        if lab:
            bullets.append((r, lab[0], lab[1].strip(), len(m.group(1))))

    def adjacent(a, b):
        return a[3] == b[3] and b[0] - a[0] <= 8 and all(
            kinds[k] in ("bullet", "blank", "text") for k in range(a[0] + 1, b[0]))
    for run in chains(bullets, adjacent):
        top = run[0][0] - 1
        while top >= 0 and kinds[top] in ("bullet", "text") and \
                BULLET_RE.match(rows[top] if kinds[top] == "bullet" else "") is not None:
            top -= 1
        if top < 0 or kinds[top] != "labelled-ial":
            found.append((run[0][0], "UNMARKED", f"{run[0][2]}..{run[-1][2]} ({len(run)})",
                          rows[run[0][0]]))

    # FALSE-OL: a one-item `{: start="N"}` list under a paragraph that was cut.
    # A pointer, not a judgement -- `clean-ocr-formatting` owns the repair and
    # tests the severed line properly. Kept narrow on purpose: of the 1,510
    # `{: start=}` IALs in the corpus, 1,361 are single-item lists and most of
    # those are real (a numbered footnote run whose items each became their own
    # block renders as a string of one-item `<ol>`s and is perfectly correct).
    # The two tests that separate them are the paragraph above stopping
    # mid-clause, and N not being 1 -- a real list restarts at 1.
    for r, line in enumerate(rows):
        if kinds[r] != "ial":
            continue
        m = START_IAL_RE.match(line)
        if not m or int(m.group(1)) == 1:
            continue
        nxt = r + 1
        if nxt >= len(rows) or kinds[nxt] != "item":
            continue
        item = OL_ITEM_RE.match(rows[nxt])
        if not item:
            continue
        # A sibling item means the list is real. It has to be looked for in
        # both directions and mid-line, not just under the IAL: this corpus
        # writes a numbered run one item per block, and pdfmd glues the odd
        # item into the middle of its neighbour (ONS_121's `... and 97. 6.
        # Unvala records ...`). Searching forwards only reported IS_029's
        # entry 35, whose entry 34 is two blocks up, and ONS_121's note 7,
        # whose note 6 is mid-line above.
        n = int(m.group(1))
        if sibling_ol(rows, kinds, nxt, n):
            continue
        prev = r - 1
        while prev >= 0 and kinds[prev] == "blank":
            prev -= 1
        if prev < 0 or kinds[prev] != "text":
            continue
        # Only the two tails that are mechanical: a comma or semicolon, and a
        # number cut at its dash. `clean-ocr-formatting` also reads a
        # function-word tail, which needs its word list; this screen stays a
        # strict subset of that one rather than inventing a looser rule of its
        # own. Testing merely "no terminal punctuation" instead reported 435
        # in 94 files against the owning screen's 91 -- most of them a real
        # list under a masthead line or an untagged heading.
        core = rows[prev].rstrip().rstrip(CLOSERS).rstrip()
        if not (core.endswith((",", ";")) or re.search(r"\d-$", core)):
            continue
        found.append((r, "FALSE-OL",
                      f"`{m.group(1)}.` under a paragraph that stops "
                      f"mid-clause -- a severed citation, not a list; "
                      f"clean-ocr-formatting's detect_severed_paragraphs.py "
                      f"owns it", rows[prev].strip()[-60:]))

    found.sort()
    return found


def cmd_lint(args):
    status, total = 0, 0
    for target in args.files:
        path = pathlib.Path(target)
        if not path.suffix:
            path = MD_DIR / f"{target}.md"
        found = lint_file(path)
        total += len(found)
        for r, verdict, what, line in found:
            print(f"{path}:{r + 1}: {verdict:8} {what}  {line.strip()[:70]!r}")
        status |= bool(found)
    print(f"total: {total}")
    return status


# --- main -----------------------------------------------------------------


def stems_of(args):
    if args.all:
        return sorted(f.stem for f in MD_DIR.glob("*.md") if (PDF_DIR / f"{f.stem}.pdf").exists())
    if not args.stems:
        sys.exit("give one or more stems, or --all")
    if args.md and len(args.stems) != 1:
        sys.exit("--md takes exactly one stem")
    return args.stems


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lint", help="Markdown only: labelled lines that are not list items")
    p.add_argument("files", nargs="+", help="jons/X.md, or a stem")
    p.set_defaults(func=cmd_lint)
    for name, func, help_text in (("screen", cmd_screen, "scan against Markdown"),
                                  ("rows", cmd_rows, "crop_sheets.py rows for the findings")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("stems", nargs="*", help="e.g. ONS_130")
        p.add_argument("--md", help="read this Markdown file instead (one stem only)")
        p.add_argument("--loose", action="store_true",
                       help="also report RUN-ON: short lines run together inside items")
        if name == "screen":
            p.add_argument("--all", action="store_true", help="every jons/*.md that has a PDF")
            p.add_argument("-v", "--verbose", action="store_true", help="also list OK and UNPLACED runs")
            p.add_argument("--debug", action="store_true", help=argparse.SUPPRESS)
        p.set_defaults(func=func)
    args = ap.parse_args()
    global DEBUG
    DEBUG = getattr(args, "debug", False)
    if not PDF_DIR.is_dir() and args.cmd != "lint":
        print(f"warning: PDF archive {PDF_DIR} does not exist -- set ONS_ARCHIVE_DIR "
              "to the ons-website static/archive checkout", file=sys.stderr)
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
