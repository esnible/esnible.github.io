#!/usr/bin/env python3
"""Find the decimal points an extraction ate out of a measurement.

    measured 36 mm and weighed 2 52 grams. The specimens illustrated
    weigh 9 2, 9 3 and 10 2 g

Three coin weights and a diameter with their decimal points gone (#478, the
corpus-wide form of #276). **The text layer is no oracle here**, which is what
separates this from every other punctuation screen in the skill: on the
affected pages the extraction lost every period, sentence periods included,
so the layer reads `2 52 grams` too. `detect_dropped_punct.py` is about the
sentence periods on those same pages and its repair tool aligns our Markdown
against that layer; neither can be asked about a mark the layer has also lost.
The page image is the only witness, and this screen's whole job is to say
which page is worth opening.

Nothing else sees this at all. cspell does not tokenise numbers, so `words`,
`clusters` and `proposals` are structurally blind to it, and the damage is
in-line, so no structural screen notices either.

## Why the bare shape will not do, and what the anchor is

`\\d{1,3} \\d{1,3}` matches about 90 places on ONS_167 and only about half are
the defect -- `++962 6 461 8165`, `HS8 5SJ`, `ISBN 0 9524144 2 2`, and the
`452, 453 454` of a list of regnal years. The rule that works requires a
**unit immediately after the second group**:

    (?<![\\d.\\-/])\\d{1,3} \\d{1,3}(?![\\d])(?=[ ,]*(?:g|gm|gms|grams?|mm|%))

On ONS_167 that cut 90 candidates to 46 and every one of them was the defect,
confirmed in #478 by reading ten pages at 1600-3000 dpi. The units are the
measured list and not a guess at a general one: `grains`, `cm` and `kg` are
deliberately out, because the population behind them was never read and a
widened anchor would be an unmeasured rule wearing a measured one's precision.

One shape the anchor declines and a reader should not: **the far end of a
range**. In `weights between 0 63-0 78 g` both weights have lost their point,
and only the first is a candidate -- the second's first group sits against the
`-`, which the lookbehind reads as the tail of a number. Keeping it would mean
dropping the lookbehind, which is what holds `1234 56 g` and `4.235 6 g` out,
so the range stays uncounted here and is picked up by eye on the page the
first half of it sends you to.

Lines that are pipe-table rows are skipped whole. A borderless catalogue
column of weights is whitespace-aligned digits and this shape is what it is
made of; `docs/exceptions.tsv` retires such a column by class, per file.

## What the ten pages settled, and the one thing they did not

ONS_167's sites were repaired in #475 with the pages open, which makes that
file a free ground truth for this anchor -- `git show ca96f36^:jons/ONS_167.md`
against the file as it now stands. 29 sites before, **0 after, and every one
of the 29 was written back as a point**: the file's marked measurements went
19 -> 50 and not one of them took any other mark.

#478 names two sites on that file where the eaten mark was *not* a point, and
the useful finding is that **the anchor caught neither of them**:

* `the decreed ratio ... was 2 1 So on the one hand` is `2:1`, verified at
  3000 dpi -- and no unit follows `2 1`, so this screen never sees it;
* `(4 235-6 = 0 706 g)` is `(4.235÷6 = 0.706 g)`. The anchor catches `0 706`,
  which is a point and was repaired as one. It does not catch `4 235`, whose
  next character is the `-` standing in for the eaten `÷`.

So the gap is not inside a finding, it is **beside** one: a reader who repairs
the reported site and stops has left the `÷` in the same bracket unread. That
is what the `expr` flag below is for. The screen proposes nothing either way
-- it reports a site, a witness and a flag, and the mark is written from the
page.

## The witness, and why there is no `batch`

Many sites corroborate themselves from the line, with no render: the file
prints the same measurement elsewhere with its point intact. The verdicts are

    SIBLING   the file prints `a.b` elsewhere, with a unit after it
    ECHO      it prints `a.b` elsewhere, but never as a measurement
    OPEN      nothing in the file speaks for this site

and any of them may carry `+expr`, meaning the site sits inside an arithmetic
or ratio clause -- an `=`, a `÷`, a `-` eaten between two digit groups, the
word `ratio` -- where a second eaten mark is in play and may not be a point.

**There is no `batch` column and there must not be**, for a reason that
overrides the convenience: fix-ocr's third Hard constraint is that a mark is
added, changed or removed *only with the page image as evidence*, and a
sibling six pages away is context, not the page. `detect_dropped_punct.py`
settles nothing for the same reason and emits no batch either. Two things
measured here say the constraint is not merely ceremonial: a sibling carrying
both the point and a unit covers 130 of the corpus's 1,180 sites, so a batch
would be a ninth of the class at best; and the mark this corpus's authors
print between the digits of a weight is not invariably a point -- a decimal
comma is in living use among its European contributors, and a comma eaten
leaves exactly this shape.

Usage:
    detect_eaten_decimals.py scan ONS_174
    detect_eaten_decimals.py scan jons/*.md
    detect_eaten_decimals.py rows ONS_174      # crop_sheets.py rows

`rows` is the shape `survey.py` counts (#476): one line a finding, no header,
no total, no `clean` line, everything else on stderr. Exit 0 clean, 1 with
findings, 2 when the input could not be reached or the command was not
understood -- never 0 or 1 for those, because `survey.py` reads both as
measurements and would stamp a fresh date on a file nobody screened (#300).

A site read against the page and **rejected** -- the scan really does print a
space there -- is retired with a `glyph-ok` naming the two groups as the file
writes them, which `marker_vocab.arguments()` returns as two arguments in
order:

    <!-- glyph-ok 452 453 page=17 rect=... -->

A class is retired in `docs/exceptions.tsv` under the screen name `decimals`.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "shared"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

try:
    import exceptions as exceptions_tsv      # noqa: E402 -- after path insert
except ImportError:                          # pragma: no cover
    exceptions_tsv = None
try:
    import marker_vocab                      # noqa: E402 -- after path insert
except ImportError:                          # pragma: no cover
    marker_vocab = None

SCREEN = "decimals"

# The units, exactly as #478 measured them. Widening this list widens the
# anchor onto a population nobody has read -- see the docstring.
UNITS = r"(?:g\b|gm\b|gms\b|grams?\b|mm\b|%)"
# The lookbehind keeps the first group off the tail of a longer number, a date
# range or a fraction; the lookahead keeps the second group whole.
SITE_RE = re.compile(r"(?<![\d.\-/])(\d{1,3}) (\d{1,3})(?![\d])"
                     r"(?=[ ,]*" + UNITS + r")")
# The same measurement with its mark surviving, used two ways: as the in-file
# witness for one site, and as the file's house style in `scan`'s footer.
MARKED_RE = re.compile(r"(?<![\d.\-/])\d{1,3}\.\d{1,3}(?![\d])"
                       r"(?=[ ,]*" + UNITS + r")")
# An arithmetic or ratio clause, where a *second* mark has been eaten and the
# reader must repair the expression rather than the site: the `=` and `÷` of
# `(4 235-6 = 0 706 g)`, the `ratio` of the same file's `2:1`.
#
# A hyphen between two digit groups is deliberately **not** a flag, although
# it is the character standing in for that `÷`. Measured over the corpus it
# raises the flagged share from 51 sites to 218, and the 167 it adds are
# overwhelmingly ranges -- `0 63-0 78 g`, `77 97-63 48%` -- which are not
# expressions and have no second mark in them. The division that matters
# carries its `=` in the same clause, and that is what is keyed on.
#
# Measured over a window either side of the site rather than the whole line,
# because `pdfmd` flattens a printed paragraph onto one line and a line-wide
# test would flag most of a page.
EXPR_RE = re.compile(r"[=÷×]|\bratios?\b")
EXPR_WINDOW = 70
# How much context a `crop_sheets.py` row carries, ending at the site so the
# band lands on it. detect_dropped_punct.py's figure, for the same cropper.
ANCHOR_CHARS = 170


def resolve(arg):
    """`jons/<stem>.md`, cwd-relative, or a path taken as given.

    `shared/mdpath.py`'s rule, repeated here rather than imported for the
    reason that module gives for the two `clean-ocr-formatting` screens: this
    one writes nothing, so it needs no rehearsal machinery, only the same
    answer to the same argument.
    """
    path = pathlib.Path(arg)
    if not path.exists() and "/" not in str(arg) and not str(arg).endswith(".md"):
        path = pathlib.Path("jons") / f"{arg}.md"
    return path


def readable(text):
    """The file with HTML comments and fenced code blanked, offsets kept.

    The OCR skills quote bad readings inside `<!-- ... -->` on purpose -- a
    `<!-- OCR: ... -->` placeholder holds exactly the digits this screen keys
    on -- so a screen that reads them reports its own apparatus as damage.
    Blanking rather than deleting keeps every offset and line number true.
    """
    for pattern, flags in ((r"<!--.*?-->", re.S), (r"(?ms)^```.*?^```", 0)):
        text = re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                      text, flags=flags)
    return text


def table_rows(text):
    """Offsets spanned by pipe-table rows, which are skipped whole.

    A ruled table's cells are already columns of digits; the shape this screen
    looks for is what such a column is made of, and a cell boundary is not a
    lost decimal point.
    """
    spans, at = [], 0
    for line in text.split("\n"):
        if line.lstrip().startswith("|"):
            spans.append((at, at + len(line)))
        at += len(line) + 1
    return spans


def witness(text, a, b):
    """Whether the file prints `a.b` elsewhere, and whether as a measurement.

    Returns `SIBLING`, `ECHO` or `OPEN`. The joined form is matched as a
    number of its own -- not inside `4.2355` and not inside `993.4.1` -- for
    the reason any sibling test has: a substring is not an occurrence.
    """
    joined = re.escape(f"{a}.{b}")
    if re.search(r"(?<![\d.])" + joined + r"(?![\d.])[ ,]*" + UNITS, text):
        return "SIBLING"
    if re.search(r"(?<![\d.])" + joined + r"(?![\d.])", text):
        return "ECHO"
    return "OPEN"


def settled_pairs(line):
    """Digit pairs a `glyph-ok` on this line has already settled.

    `marker_vocab.arguments()` splits a marker's arguments on whitespace, so
    the two groups of a site are two arguments and a settled site is written
    `<!-- glyph-ok 452 453 page=17 rect=... -->`. Adjacency is the test: a
    lone digit argument belongs to whichever screen wrote it, and this screen
    must not read another's verdict as its own (#446).
    """
    if marker_vocab is None:                 # pragma: no cover
        return set()
    args = marker_vocab.arguments(line, names=("glyph-ok",))
    return {(x, y) for x, y in zip(args, args[1:])
            if x.isdigit() and y.isdigit()}


def findings(text):
    """[(line, a, b, verdict, expr, anchor)] for one file, in file order.

    `verdict` is SIBLING/ECHO/OPEN and `expr` says the site sits in an
    arithmetic or ratio clause, where the mark eaten *beside* it may not be a
    point -- #478's `(4 235-6 = 0 706 g)`.
    """
    body = readable(text)
    skip = table_rows(body)
    lines = body.split("\n")
    raw_lines = text.split("\n")
    out, at = [], 0
    for n, line in enumerate(lines, 1):
        start = at
        at += len(line) + 1
        if any(a <= start < b for a, b in skip):
            continue
        settled = settled_pairs(raw_lines[n - 1])
        for m in SITE_RE.finditer(line):
            a, b = m.group(1), m.group(2)
            if (a, b) in settled:
                continue
            window = line[max(0, m.start() - EXPR_WINDOW):
                          m.end() + EXPR_WINDOW]
            anchor = " ".join(line[max(0, m.end() - ANCHOR_CHARS):m.end()].split())
            out.append((n, a, b, witness(body, a, b),
                        bool(EXPR_RE.search(window)), anchor))
    return out


def stale_markers(text, found):
    """`glyph-ok` digit pairs naming a site that is no longer on their line.

    The one failure this mechanism can have: the verdict guards nothing, and
    the next pass cannot see that it does not. Reported on stderr in every
    mode, so the worklist `survey.py` counts stays a worklist.
    """
    out = []
    held = {(n, a, b) for n, a, b, _v, _e, _a in found}
    blanked = readable(text).split("\n")
    for n, line in enumerate(text.split("\n"), 1):
        for a, b in sorted(settled_pairs(line)):
            # Against the *blanked* line, not the raw one: the marker writes
            # the pair out itself, so a raw containment test can never see
            # the pair go and would report nothing, ever.
            if (n, a, b) not in held and f"{a} {b}" not in blanked[n - 1]:
                out.append((n, a, b))
    return out


def label(a, b, verdict, expr, n):
    tail = " +expr" if expr else ""
    return f"{verdict}{tail} line {n} {a} {b} -> {a}.{b}?"


def cmd_rows(stem, text):
    found = all_found = findings(text)
    excepted, stale = [], []
    if exceptions_tsv is not None:
        found, excepted, stale = exceptions_tsv.settle(
            found, lambda f: f"{f[1]} {f[2]}", SCREEN, stem)
    for n, a, b, verdict, expr, anchor in found:
        print(f"{stem}\t{label(a, b, verdict, expr, n)}\t{anchor}")
    if excepted:
        # A `#` line: `survey.py` drops it from the count and keeps it in the
        # `excepted` column, so a row that fell by 71 can be told from 71
        # repairs.
        print(f"# excepted {len(excepted)} {stem}")
    if stale and exceptions_tsv is not None:
        exceptions_tsv.report_stale(stale)
    report_stale_markers(text, all_found)
    return 1 if found else 0


def report_stale_markers(text, found):
    for n, a, b in stale_markers(text, found):
        print(f"  STALE   marker  L{n:<5} glyph-ok names {a!r} {b!r}, which "
              f"is not a measurement of its line", file=sys.stderr)


def cmd_scan(stem, text, quiet_clean=False):
    found = all_found = findings(text)
    excepted = []
    if exceptions_tsv is not None:
        found, excepted, stale = exceptions_tsv.settle(
            found, lambda f: f"{f[1]} {f[2]}", SCREEN, stem)
        if stale:
            exceptions_tsv.report_stale(stale)
    report_stale_markers(text, all_found)
    house = len(MARKED_RE.findall(readable(text)))
    if not found:
        if not quiet_clean:
            print(f"{stem}: no measurement has lost its point"
                  + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
        return 0
    counts = {}
    for n, a, b, verdict, expr, anchor in found:
        counts[verdict] = counts.get(verdict, 0) + 1
        print(f"{stem}:{n}  {label(a, b, verdict, expr, n):34s} "
              f"{anchor[-58:]!r}")
    tail = " ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    print(f"\n{stem}: {len(found)} site(s), {tail}"
          + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
    # The file's own house style, which is the lead a reader wants before
    # opening a page: a file that prints 50 measurements with the point and 97
    # without has told you what its typesetter does, even though it has not
    # told you what this site prints.
    print(f"{stem}: prints {house} measurement(s) with the point intact")
    print("  -> settle each against the page (shared/crop_sheets.py); never "
          "from the sibling alone -- fix-ocr's third Hard constraint")
    return 1


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("-")]
    if len(args) < 2 or args[0] not in ("scan", "rows"):
        # stderr, and exit 2: a caller counting stdout lines would otherwise
        # book this docstring as findings against a file it never screened.
        print(__doc__, file=sys.stderr)
        return 2
    rc = 0
    for arg in args[1:]:
        path = resolve(arg)
        if not path.exists():
            print(f"no such file: {path}", file=sys.stderr)
            rc = max(rc, 2)
            continue
        text = path.read_text(encoding="utf-8")
        if args[0] == "rows":
            rc = max(rc, cmd_rows(path.stem, text))
        else:
            rc = max(rc, cmd_scan(path.stem, text, quiet_clean=len(args) > 2))
    return rc


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except BrokenPipeError:          # piped into `head`, which is expected
        sys.exit(1)
