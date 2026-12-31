#!/usr/bin/env python3
"""Set an article's run-in title as the heading the conventions call for (#501).

The older newsletters print an article title as a **bold run-in** with the
byline on the same line --

    <span id="art-a-fals-of-sijistan"></span> **An 'Abbasid Fals of Sijistan Struck on Chinese-style Planchet** By Alexander Akin <span id="page-14"></span> <!-- page-start page=13 folio=14 folio-src=printed -->

-- where `docs/ocr-conventions.md` prescribes `## <article title>` + `*by
Author*`.  #517 banked the citation half for every one of these: the Society's
index matched the bold run, and `tools/add_article_anchors.py` wrote it an id.
What was left is the structure, and this is that repair:

    ## An 'Abbasid Fals of Sijistan Struck on Chinese-style Planchet <!-- page-start page=13 folio=14 folio-src=printed -->
    {: #art-a-fals-of-sijistan}

    *By Alexander Akin* <span id="page-14"></span>

Three things move, and none of them is cosmetic.

**The id becomes a block IAL, and does not change.**  A heading takes
`{: #art-slug}` on the following line rather than an inline `{#...}`: headings
in this corpus carry trailing comments, and the inline form renders the brace
*and the comment* as heading text (`docs/article-inventory.md`).  The slug is
untouched, so **no citation breaks**.

**The page anchor has to leave the line, and its marker goes with it.**
kramdown derives a heading's auto id from its text and an inline element there
poisons it -- `## A head <span id="page-12"></span>` becomes `id="a-head-"`,
which is #494's measurement and the reason headings take the IAL at all.  So
the span cannot stay; and **the marker cannot stay without it**.  That second
half was measured rather than assumed, by writing the other version first:
`build_articles.ANCHOR_RE` reads the span and the comment as one thing, so
separating them does not merely mis-key the title -- it loses the page boundary
for every heading after it until the next intact pair.  Thirteen lines carry
one, and leaving the comment behind cost 24 matches, every one of them falling
to `PAGE-OFF`.

The pair therefore moves together, onto a line of its own above the heading:

    <span id="page-14"></span> <!-- page-start page=13 folio=14 folio-src=printed -->

    ## An 'Abbasid Fals of Sijistan Struck on Chinese-style Planchet
    {: #art-a-fals-of-sijistan}

    *By Alexander Akin*

which is a shape the corpus already carries, and it keeps the title attributed
to the page the Society's index cites it at: `load_headings` reads the anchors
on and before a line, so a boundary written above the heading puts the article
on the new page, exactly as the run-in's own line did.

**A verdict marker follows the token it judges.**  `source-typo` and `glyph-ok`
name their token (`docs/ocr-conventions.md`), so a marker naming a word of the
title stays on the heading and one naming a word of the byline goes with the
byline.  Three of these lines carry one: ONS_169's `source-typo Unrecoreded` is
the title's own word, ONS_171's `source-typo Price` and ONS_165's `glyph-ok
DeShazo` are the byline's.  Guessing would put a reading of the page against
text it was not about.

What it refuses
---------------
Only two shapes are mechanical: the line is the title alone, or the title and
its byline and nothing else, **and** it starts a block.  Everything else is left
for somebody to read:

* the run-in sits inside a paragraph -- the display line was welded into the
  block above it, and that boundary is the repair, not this one;
* the line carries the article's first sentence as well, or a second bold run,
  or a byline inside the title's own bold (`**More on Ujjain coins by Richard
  Wells**`).  Where the title ends is then a judgement about the page.

`runin-inline` rows are not read at all: a bold run found in the middle of a
line is as often emphasis as a title, which is why `add_article_anchors.py`
writes no id for one either.

Both repairs here move block boundaries, so `boundaries` and `severed` have to
be re-measured on every file touched (`docs/skill-list.md`).

The heading level is the file's own
-----------------------------------
`##` is the convention, but a file that already sets its matched article titles
at `#` gets `#`: a repair that is visibly inconsistent with the file around it
is worse than the defect.  The level is read from the `source=heading` rows of
`docs/articles.tsv` for that file, and `##` is used only where the file has
none to copy.

Usage
-----
    python3 -B tools/promote_runin_titles.py                 # dry run, corpus
    python3 -B tools/promote_runin_titles.py --only ONS_164
    python3 -B tools/promote_runin_titles.py --rows          # what it refuses
    python3 -B tools/promote_runin_titles.py --write

Idempotent: a promoted line is a heading, and a heading is not a run-in, so a
second run finds nothing to do.
"""
import argparse
import collections
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))

import build_articles as BA                      # noqa: E402

ARTICLES = os.path.join(HERE, "docs", "articles.tsv")
JONS = os.path.join(HERE, "jons")

PAGE_SPAN_RE = re.compile(r'<span id="(?:sup-)?page-\d+"></span>')
PAGE_START_RE = re.compile(r"<!--\s*page-start[^>]*-->")
COMMENT_RE = re.compile(r"<!--.*?-->")
TOKEN_MARKER_RE = re.compile(r"<!--\s*(?:source-typo|glyph-ok)\s+(?P<token>\S+)")
ANY_TAG_RE = re.compile(r"<span id=\"[^\"]*\"></span>|<!--.*?-->")
DEFAULT_LEVEL = 2


def rows_from(path):
    """The run-in article rows, and the heading level each file already uses."""
    runin, level = [], collections.defaultdict(collections.Counter)
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if not r["anchor_line"]:
                continue
            if r["source"] == "runin":
                runin.append(r)
            elif r["source"] == "heading":
                level[r["file"]][r["anchor_line"]] = 1
    return runin, level


def file_level(stem, lines, heading_lines):
    """The heading level this file sets a matched article title at."""
    seen = collections.Counter()
    for i in heading_lines.get(stem, {}):
        m = BA.HEADING_RE.match(lines[int(i)])
        if m:
            seen[len(m.group(1))] += 1
    return seen.most_common(1)[0][0] if seen else DEFAULT_LEVEL


def classify(lines, i):
    """-> (verdict, title, byline, tail) for the run-in on line `i`.

    `verdict` is `title`, `title+byline`, or a reason this line is refused.
    """
    line = lines[i]
    m = BA.RUNIN_RE.match(line)
    if not m:
        return "not a run-in any more", "", "", ""
    title, tail = m.group("t"), line[m.end("t") + 2:]
    if i > 0 and lines[i - 1].strip():
        return "inside a paragraph", title, "", tail
    plain = " ".join(ANY_TAG_RE.sub(" ", tail).split())
    if not plain:
        return "title", title, "", tail
    byline = BA.byline_after(lines, i, title) or ""
    if byline and plain.rstrip(".").lower() in (byline.lower(),
                                                ("by " + byline).lower()):
        if not is_only_a_byline(plain):
            return "the tail is more than a byline", title, plain, tail
        return "title+byline", title, plain, tail
    return "title carries more than its byline", title, byline, tail


BY_LEAD_RE = re.compile(r"^(?:by|By|BY)\b")
BYLINE_MAX_WORDS = 8


def is_only_a_byline(text):
    """Whether the tail after the title is the byline and nothing more.

    `build_articles.byline_after` answers "does this read as a byline", and on
    a run-in line that is not quite the question: `BYLINE_RE` is greedy, so it
    hands back the article's first sentence along with the name whenever the
    sentence happens to start like one.  Eight of the corpus's run-in tails get
    through it --

        by Joe Cribb 288pp 80 plates with 464 coin illustrations and figures
        By Sanjeev Kumar and Ellen M. Raven SKANDAGUPTA - A New Variety of ...
        By Pankaj Tandon120

    -- a publications notice, a title welded on behind the names, and a
    footnote digit.  Italicising any of those as the author is worse than
    leaving the line alone, so the two tests `is_byline` applies to a heading
    are applied here too: no digit, and at most eight words.  It refuses two
    real bylines that print an affiliation as well, and those stay on the
    worklist rather than being written wrong.
    """
    core = BY_LEAD_RE.sub("", text).strip()
    if re.search(r"\d", core):
        return False
    return 0 < len(core.split()) <= BYLINE_MAX_WORDS


def markers_for(line, title, byline):
    """-> (on the heading, on the byline). A marker follows its own token."""
    head, below = [], []
    for c in COMMENT_RE.findall(line):
        if PAGE_START_RE.match(c):
            head.append(c)
            continue
        m = TOKEN_MARKER_RE.match(c)
        token = m.group("token") if m else ""
        if token and token in byline and token not in title:
            below.append(c)
        else:
            head.append(c)
    return head, below


def promote(lines, i, anchor_id, level):
    """-> the replacement lines for line `i`, or None if it is refused."""
    verdict, title, byline, _tail = classify(lines, i)
    if verdict not in ("title", "title+byline"):
        return None, verdict
    line = lines[i]
    spans = PAGE_SPAN_RE.findall(line)
    head_marks, below_marks = markers_for(line, title, byline)
    # The page boundary leaves as one piece: the span, where there is one,
    # and its own marker.  A marker with no span is moved too, and for the
    # same reason rather than for tidiness -- a boundary is a boundary whether
    # or not the file has a folio measurement to key it with, and leaving the
    # unkeyed ones behind would put the page break after the title on one file
    # and before it on the next.
    boundary = []
    starts = [m for m in head_marks if PAGE_START_RE.match(m)]
    if starts:
        pair = (spans[0] + " " + starts[0]) if spans else starts[0]
        boundary = [pair, ""]
        spans = spans[1:] if spans else spans
        head_marks = [m for m in head_marks if m not in starts[:1]]

    head = "#" * level + " " + title.strip()
    if head_marks:
        head += " " + " ".join(head_marks)
    out = boundary + [head]
    if anchor_id:
        out.append("{: #%s}" % anchor_id)

    below = ""
    if byline:
        below = "*" + byline.strip().rstrip(",") + "*"
    trailing = spans + below_marks
    if below:
        if trailing:
            below += " " + " ".join(trailing)
        out += ["", below]
    elif trailing:
        # No byline block to carry them. They belong to the first block of the
        # new page, so they go at the head of the next line that holds text
        # rather than on a line of their own: an empty span alone is a
        # paragraph of nothing, and these files already open the page with a
        # byline or the article's first sentence.  A heading is the exception
        # -- no anchor goes inside one -- and keeps its own line.
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and not BA.HEADING_RE.match(lines[j]):
            lines[j] = " ".join(trailing) + " " + lines[j]
        else:
            out += ["", " ".join(trailing)]
    # The block may run on into the article's first sentence; a blank line
    # keeps the byline from being swallowed by it.
    if i + 1 < len(lines) and lines[i + 1].strip():
        out.append("")
    return out, verdict


def process(stem, lines, rows, heading_lines, written, tally, refused):
    level = file_level(stem, lines, heading_lines)
    out = list(lines)
    for r in sorted(rows, key=lambda r: -int(r["anchor_line"])):
        i = int(r["anchor_line"])
        anchor = written.get(stem, {}).get(i, "")
        new, verdict = promote(out, i, anchor, level)
        if new is None:
            tally[verdict] += 1
            refused.append((stem, i, verdict, out[i][:120]))
            continue
        tally[verdict] += 1
        tally["  level %d" % level] += 1
        if not anchor:
            tally["  with no id to carry"] += 1
        out[i:i + 1] = new
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", action="append", default=[], metavar="STEM")
    ap.add_argument("--write", action="store_true", help="apply; otherwise dry run")
    ap.add_argument("--rows", action="store_true",
                    help="print the lines it refuses, one to a line")
    args = ap.parse_args()

    if not os.path.exists(ARTICLES):
        sys.exit(f"missing {ARTICLES}: run tools/build_articles.py --write first")
    runin, heading_lines = rows_from(ARTICLES)
    written = {s: {int(k): v for k, v in m.items()}
               for s, m in BA.load_article_anchors(BA.JONS).items()}

    by_file = collections.defaultdict(list)
    for r in runin:
        if not args.only or r["file"] in args.only:
            by_file[r["file"]].append(r)

    tally, refused, touched = collections.Counter(), [], 0
    for stem in sorted(by_file):
        path = os.path.join(JONS, stem + ".md")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        lines = text.split("\n")
        new = process(stem, lines, by_file[stem], heading_lines, written,
                      tally, refused)
        if new != lines:
            touched += 1
            if args.write:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(new))

    if args.rows:
        for stem, i, verdict, line in sorted(refused):
            print(f"{stem}\tline {i}\t{verdict}\t{line}")
        return 0

    print(f"{'promoted' if args.write else 'would promote'} run-in titles "
          f"in {touched} file(s)")
    for key in sorted(tally):
        print(f"  {key:38} {tally[key]}")
    if not args.write:
        print("  dry run: pass --write to apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
