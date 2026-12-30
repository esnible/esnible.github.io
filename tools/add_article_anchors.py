#!/usr/bin/env python3
"""Give every matched article an id an outside citation can reach (#494).

`tools/add_page_anchors.py` made the printed *page* addressable.  This makes
the *article* addressable, so the Society's index can send a reader to the
piece rather than to the page it starts on:

    /jons/ONS_223.html#art-the-24th-shukla-day-exhibition

The target is a match `tools/build_articles.py` already found, so this program
derives nothing of its own.  It runs that program's pipeline, takes the
anchorable articles out of it, and writes two forms:

    heading, joined   a block IAL on the line after the heading

        ## THE ACCESSION OF HARUN AL-RASHID <!-- page-start ... -->
        {: #art-the-accession-of-harun-al-rashid}

    runin             an empty span before the bold run, in place

        <span id="art-the-coinage-of-ibn-malik"></span> **The Coinage of
        "Ibn Malik"** by A S. DeShazo

Why two forms
-------------
A heading is a block, so it can take kramdown's block IAL -- and must: an
inline `{#id}` is read as heading text wherever a trailing comment follows it,
which 30 headings in this corpus carry, and an element written *inside* the
heading poisons the auto id kramdown derives from the heading's own text
(`tools/add_page_anchors.py` has that measurement).  It is also the cheaper
of the two forms in the alignment stream, though not free: `md_words()`
strips comments but neither tags nor an IAL, so an IAL contributes its own
slug's words and a span contributes `span id` as well.  The corpus already
pays this for every page anchor it carries.

A run-in title is not a block at all -- it is a bold run inside a paragraph,
with the byline beside it -- so there is no block for an IAL to attach to and
nothing to hang an id on but a span.  It is written *before* the run rather
than *around* it, which was measured rather than assumed: wrapping welds the
tag onto the first and last word of the title, and `garble_tiles` tokenises on
whitespace, so `<span id="art-the-coinage-of-qumm">**The` becomes one token
that no word on the scan can match.  On ONS_174, five wrapped run-ins took
`tiles` from 50 to **59** -- nine tile requests for words that are not there,
the defect #448 is about.  Five empty spans before the same five runs leave it
at 50, because a standalone span is space-separated, which is why every page
anchor costs nothing.  The id, its place in the paragraph and the link it
serves are identical either way.  Promoting those 386 run-ins to headings
is the structurally right repair and is a separate piece of work: it moves
block boundaries, so it has to be re-measured against `boundaries` and
`severed` (`docs/skill-list.md`).  This writes the span and moves no boundary.

What is deliberately left alone
-------------------------------
`runin-inline` -- a bold run found in the *middle* of a line.  It is as often
emphasis as it is a title whose block boundary was lost, and an id is the one
thing other sites keep a copy of; the weakest claim in the set does not get a
permanent target.  `build_articles.ANCHOR_SOURCES` is where that is decided.

Idempotent, and it never renames.  A line that already carries an id keeps it,
even where the slug now derives to something else -- the OCR'd title it was
built from can be repaired, and a citation published against the old id must
not rot (`docs/article-inventory.md`).

Usage
-----
    export ONS_ARCHIVE_DIR=~/personal/ons/ons3/static/archive
    python3 -B tools/add_article_anchors.py                  # dry run
    python3 -B tools/add_article_anchors.py --only ONS_223
    python3 -B tools/add_article_anchors.py --write

Then rebuild the tables, which read the ids back out of the corpus:

    python3 -B tools/build_articles.py --write
    python3 -B tools/build_indexes.py --write
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_articles as BA     # noqa: E402


def plan(only=None):
    """`{stem: [(line, anchor_id, source, title), ...]}` -- what to write."""
    md_dir = BA.JONS
    if not md_dir.is_dir():
        sys.exit(f"no {md_dir}/ here -- run from the repository root")
    path = BA.master_path()
    if path is None or not path.exists():
        sys.exit("set ONS_MASTER_INDEX (or ONS_ARCHIVE_DIR) to reach the master")
    entries, _ = BA.load_master(path)
    anchors = BA.load_anchors(md_dir)
    written = BA.load_article_anchors(md_dir)
    headings = BA.load_headings(md_dir)
    held = set(BA.stems(md_dir))
    joined, _ = BA.build(entries, anchors, headings, held)
    articles = BA.assign_anchors(BA.dedupe(joined), written)

    out = collections.defaultdict(list)
    for art in articles:
        if art["anchor_state"] != "proposed":
            continue
        if only and art["file"] not in only:
            continue
        out[art["file"]].append(
            (int(art["head_line"]), art["anchor_id"], art["title_src"],
             art["title"])
        )
    return out, headings


def apply_file(lines, jobs, tally):
    """Write one file's anchors.  `jobs` is the plan's list for that file.

    Bottom-up, because an IAL is an inserted line and every line number in the
    plan is the number before any insertion.
    """
    for line_no, anchor_id, src, title in sorted(jobs, reverse=True):
        if not 0 <= line_no < len(lines):
            tally["line out of range"] += 1
            continue
        line = lines[line_no]
        if src == "runin":
            head = BA.RUNIN_RE.match(line)
            if not head:
                tally["run-in no longer at the head of its line"] += 1
                continue
            start, end = head.start("t") - 2, head.end("t") + 2
            if BA.bare(line[start:end]) != BA.bare(title):
                tally["run-in text moved"] += 1
                continue
            if f'id="{anchor_id}"' in line:
                tally["span already there"] += 1
                continue
            lines[line_no] = (
                f'{line[:start]}<span id="{anchor_id}"></span> {line[start:]}'
            )
            tally["span written"] += 1
        else:
            if not BA.HEADING_RE.match(line):
                tally["heading moved"] += 1
                continue
            after = lines[line_no + 1] if line_no + 1 < len(lines) else ""
            if BA.ART_IAL_RE.match(after.strip()):
                tally["IAL already there"] += 1
                continue
            lines.insert(line_no + 1, "{: #" + anchor_id + "}")
            tally[f"IAL written ({src})"] += 1
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", action="append", default=[], metavar="STEM")
    ap.add_argument("--write", action="store_true", help="apply; else dry run")
    ap.add_argument("--list", action="store_true", help="print the plan, a row a line")
    args = ap.parse_args()

    jobs, _headings = plan(set(args.only) or None)
    tally, touched = collections.Counter(), 0
    for stem in sorted(jobs):
        path = BA.JONS / f"{stem}.md"
        text = path.read_text(encoding="utf-8")
        lines = text.split("\n")
        if args.list:
            for line_no, anchor_id, src, title in sorted(jobs[stem]):
                print(f"{stem}\t{line_no}\t{src}\t{anchor_id}\t{title}")
        new = "\n".join(apply_file(lines, jobs[stem], tally))
        if new != text:
            touched += 1
            if args.write:
                path.write_text(new, encoding="utf-8")

    print(f"{'wrote' if args.write else 'would write'} anchors in {touched} file(s)")
    for key in sorted(tally):
        print(f"  {key:46s}{tally[key]}")
    print(f"  {'planned':46s}{sum(len(v) for v in jobs.values())}")
    if not args.write:
        print("  dry run: pass --write to apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
