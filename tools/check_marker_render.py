#!/usr/bin/env python3
r"""Markers that kramdown will print on the published page (#503).

A marker is an HTML comment and must compile to one.  Two things in this
corpus stop that happening, and both leave the pass's own verdict -- the
reading note, the dpi, the subagent's caveat -- in the body text of
`/jons/<stem>.html`, where a reader meets it:

`PIPE`
    A `|` in the marker body.  kramdown decides table-ness per **block**, so a
    one-line paragraph containing a pipe is read as a table row: the comment is
    cut at the pipe, the `<!--` escaped, and both halves land in `<td>`s.  It
    is the one-line-ness that decides it -- the same marker with prose above
    and below it in the same paragraph compiles cleanly -- which is why this
    went unseen for so long and why the screen reports *every* pipe rather than
    only the ones that leak today.  A paragraph gains and loses lines on every
    pass.

`INDENT`
    The marker sits in a **code block**: a block whose first line is indented
    four or more spaces.  kramdown escapes everything in such a block, markers
    included -- the trap `tools/add_page_anchors.py` records for anchors,
    reaching a marker instead.  It is the block's first line that decides, not
    the marker's own: an indented *continuation* line of an ordinary paragraph
    is lazy continuation, not code, and 16 markers in this corpus sit on one
    and compile perfectly.  A screen that keyed on the marker's line alone
    reported all 17 and was wrong about 16 of them, which the built site
    settles.

Neither needs Jekyll, so this runs over the corpus in about a second and can be
asked before a build rather than after one.  **It does not prove the general
claim.**  Only the build does, and that proof belongs beside it:

    bundle exec jekyll build --destination /tmp/site
    grep -c '&lt;!--\|&lt;!–' /tmp/site/jons/*.html | grep -v ':0'

Match the comment opener and not `&lt;!`: three files print a `<!` the OCR left
in their body text, which kramdown escapes correctly, and `--` arrives as `–`
because kramdown makes it an en dash.

The separator for a marker that names several things is `+` since #503
(`docs/ocr-conventions.md`, *No pipe in a marker, ever*).  The readers still
accept `|`, so an old marker is honoured rather than reported `STALE`; this
screen is what stops a new one being written.

    python3 -B tools/check_marker_render.py --all
    python3 -B tools/check_marker_render.py ONS_202 --verbose

Exit status is 1 where anything is reported, 0 where nothing is, so it can gate
a pass.
"""
import argparse
import re
import sys
from pathlib import Path

JONS = Path("jons")

# A marker is any HTML comment: the vocabulary is not this screen's business,
# because a comment that leaks is a defect whatever word it starts with.
MARKER = re.compile(r"<!--.*?-->", re.S)
OPENER = re.compile(r"<!--")


LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


def code_lines(lines):
    """The line numbers (1-based) kramdown will treat as a code block.

    Four spaces is code only where nothing else claims the indentation.  After
    a list item it is that item's own content, and this corpus is full of
    indented tables, indented sub-lists and indented continuation paragraphs
    hanging off a numbered item -- 15 of the 16 indented markers here.  So the
    run of indented blocks is traced back to its start and the block before it
    is read: a list item anywhere in that block means continuation, anything
    else means code.

    This is a model of kramdown, not kramdown.  It is calibrated against a full
    `jekyll build` of this repository, where it names exactly the markers the
    built HTML escapes, and the build remains the proof -- see the module
    docstring.
    """
    blocks, cur = [], []
    for n, line in enumerate(lines + [""], start=1):
        if line.strip():
            cur.append(n)
            continue
        if cur:
            blocks.append(cur)
        cur = []

    out = set()
    for i, block in enumerate(blocks):
        if not lines[block[0] - 1].startswith("    "):
            continue
        # back to the start of this run of indented blocks
        j = i
        while j > 0 and lines[blocks[j - 1][0] - 1].startswith("    "):
            j -= 1
        prev = blocks[j - 1] if j > 0 else []
        # Any line of the block before it, not only its last: a wrapped item
        # (`2. ARMINIYYA … / written as Annoy).`) ends on a line that is not
        # itself a label, and an IAL (`{: start="2"}`) may precede the label.
        if any(LIST_ITEM.match(lines[n - 1]) for n in prev):
            continue                      # the item's own content, not code
        if any(LIST_ITEM.match(lines[n - 1]) for n in blocks[j]):
            continue                      # an indented list, not code
        out.update(block)
    return out


def findings(text):
    """`[(verdict, line_no, body)]` for one file's Markdown."""
    lines = text.split("\n")
    code = code_lines(lines)
    out = []
    for m in MARKER.finditer(text):
        n = text.count("\n", 0, m.start()) + 1
        body = m.group(0)
        if "|" in body[4:-3]:
            out.append(("PIPE", n, body))
        if n in code:
            out.append(("INDENT", n, body))
    return out


def excerpt(body, width=96):
    one = " ".join(body.split())
    return one if len(one) <= width else one[: width - 1] + "\u2026"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stems", nargs="*", help="file stems, e.g. ONS_202")
    ap.add_argument("--all", action="store_true", help="every file in jons/")
    ap.add_argument("--verbose", action="store_true", help="print each finding")
    args = ap.parse_args()
    if not args.stems and not args.all:
        ap.error("name a stem, or pass --all")
    if not JONS.is_dir():
        sys.exit(f"no {JONS}/ here -- run from the repository root")

    paths = ([JONS / f"{s}.md" for s in args.stems] if args.stems
             else sorted(JONS.glob("*.md")))
    total = {"PIPE": 0, "INDENT": 0}
    files = 0
    for path in paths:
        if not path.exists():
            sys.exit(f"no such file: {path}")
        got = findings(path.read_text(encoding="utf-8"))
        if not got:
            continue
        files += 1
        for verdict, line, body in got:
            total[verdict] += 1
            if args.verbose:
                print(f"{path.stem}\t{verdict}\tL{line}\t{excerpt(body)}")
    print(f"markers that would render: {total['PIPE']} PIPE, "
          f"{total['INDENT']} INDENT, in {files} file(s)")
    return 1 if files else 0


if __name__ == "__main__":
    sys.exit(main())
