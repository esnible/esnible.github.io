#!/usr/bin/env python3
"""Put back together a title `pdfmd` read as one heading per printed line (#501).

A display-set title is printed over two, three or four lines, and `pdfmd` reads
each printed line as a heading of its own, so the corpus holds

    # A RARE DIRHAM OF THE 'ALID REBEL
    # ABŪ AL-ḤUSAYN AḤMAD IBN MUḤAMMAD (AH 270)
    ## By Aram Vardanyan (Yerevan)

where the page prints one title and a byline under it.  `build_articles.py`
joins the fragments for the *match* already (`source=joined`), so the Society's
index has been citing the article correctly since #515; the Markdown is still
split, and no screen sees it.  This is the other half:

    # A RARE DIRHAM OF THE 'ALID REBEL ABŪ AL-ḤUSAYN AḤMAD IBN MUḤAMMAD (AH 270)
    {: #art-a-rare-dirham-of-the-alid-rebel}

    *By Aram Vardanyan (Yerevan)*

Why only the runs the index corroborates
----------------------------------------
Shape alone cannot say where a title ends.  Measured over the corpus, heading
runs of two or more are counted in four figures, and #501's strict reading --
every fragment ALL CAPS, all at one level -- is both narrower and wrong:
`docs/article-inventory.md` has the measurement, and the byline at `##` under a
`#` title is the commonest shape there is.

So the rule here is evidence, not shape: a run is joined only where the
Society's index matched that exact joined text, which is `articles.tsv`'s
`source=joined` with the fragments rebuilding the row's `title` character for
character.  Everything else is left alone and reported.  A run that holds
**two** article ids is refused as well: a joined heading can carry one IAL, and
the other id is a citation somebody may already have followed.

The byline fragment
-------------------
`peel_run` already knows the trailing fragment of a run can be the byline, and
`docs/ocr-conventions.md` sets one as `*by Author*`.  Where the fragment after
the matched title is the last of its run and `is_byline` says it is a name, it
is set as that -- the same repair `tools/promote_runin_titles.py` makes on the
other shape, and the reason the two go in one pass.

This moves block boundaries, so `boundaries` and `severed` have to be
re-measured on every file touched (`docs/skill-list.md`).

Usage
-----
    python3 -B tools/join_split_titles.py                 # dry run, corpus
    python3 -B tools/join_split_titles.py --only ONS_211
    python3 -B tools/join_split_titles.py --rows          # what it refuses
    python3 -B tools/join_split_titles.py --write

Idempotent: a joined title is one heading, so the run it was derived from is
gone and a second run finds nothing to do.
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
import promote_runin_titles as PR                # noqa: E402

ARTICLES = os.path.join(HERE, "docs", "articles.tsv")
JONS = os.path.join(HERE, "jons")

WRAPPED = ("**", "*", "_")


def plain(text):
    r"""A fragment's text, with its markup off and its own characters kept.

    `build_articles.bare` is the wrong tool here, and that was measured: it
    deletes **every** asterisk, so ONS_211's byline `By Mahesh A. Kalra\*` --
    where the page prints a footnote star and the Markdown escapes it -- comes
    back as `By Mahesh A. Kalra\`, and wrapping that in emphasis produces
    `*By Mahesh A. Kalra\*`, whose closing delimiter is escaped.  A table can
    afford to drop a character; the file the reader is served cannot.

    So only a *paired* wrapper comes off, and anything else the fragment holds
    stays exactly as it is.
    """
    text = re.sub(r"\s*<!--.*?-->\s*", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = " ".join(text.split())
    for mark in WRAPPED:
        if len(text) > 2 * len(mark) and text.startswith(mark) and text.endswith(mark):
            inner = text[len(mark):-len(mark)]
            if mark not in inner:
                text = inner
                break
    return text.strip()


def as_italic(text):
    """`*text*`, or None where an asterisk of its own would break the pair."""
    text = text.strip().rstrip(",")
    return None if "*" in text else "*" + text + "*"


def matched_run(lines, hs, line, title):
    """-> (fragments, run) whose joined text is `title`, or (None, reason)."""
    run = next((c for c in BA.heading_runs(lines, hs)
                if any(h["line"] == line for h in c)), None)
    if run is None:
        return None, "no heading run at that line"
    frags, _byline = BA.peel_run(run)
    if not frags or frags[0]["line"] != line:
        return None, "the run does not start at the match"
    want = BA.norm(title)
    for a in range(len(frags)):
        for b in range(a + 2, len(frags) + 1):
            part = frags[a:b]
            if BA.norm(" ".join(BA.bare(h["text"]) for h in part)) == want:
                return part, run
    return None, "the fragments do not rebuild the matched title"


# A byline that is itself printed over two lines, where the second line was
# welded into the article's first sentence: `## Irakli Paghava, Pavle
# Chumburidze and` above `Goga Gabashvili This short article ...` (ONS_237).
# Setting the heading as a paragraph there would leave half a byline in
# emphasis and the other half in the prose below, and `severed` -- which says
# nothing about a heading above a block -- would then report it as a cut
# paragraph a `fix` run would be willing to join. The damage is older than
# this pass and is left exactly as it was found.
UNFINISHED = ("and", "&", "with", "et")


def finished_byline(text):
    """Whether the byline ends where the fragment does."""
    words = text.rstrip().rstrip(",").split()
    return bool(words) and words[-1].lower() not in UNFINISHED \
        and not text.rstrip().endswith(",")


def byline_fragment(run, last):
    """The run's trailing byline fragment, where the title ends just above it."""
    if len(run) < 2 or run[-1]["line"] <= last["line"]:
        return None
    nxt = run[run.index(last) + 1] if last in run else None
    if nxt is None or nxt is not run[-1]:
        return None
    if not BA.is_byline(nxt["text"]):
        return None
    text = plain(nxt["text"])
    # The same guard the run-in repair needs, and for the same reason:
    # `is_byline` returns True for anything opening `By`, so a fragment that
    # carries a figure label or a footnote digit behind the names -- `By
    # Konstantin Khromov fig 1 fig` -- would be set as the author.
    if not PR.is_only_a_byline(text):
        return None
    return nxt if finished_byline(text) else None


def join(lines, frags, run):
    """-> (first_line, last_line, replacement, byline) for one split title."""
    lo, hi = frags[0]["line"], frags[-1]["line"]
    by = byline_fragment(run, frags[-1])
    end = by["line"] if by else hi
    # Over the whole span this replaces, not just the fragments: an IAL
    # written under the *last* fragment addresses the same title, and counting
    # only as far as `hi` let a second id through.
    #
    # Counted by **id**, not by line, and that distinction was measured: a run
    # whose fragments each carry an IAL of the *same* id is not two citations,
    # it is one id written twice -- which is a duplicate `id` in the built HTML,
    # invalid and silently resolving to the first.  Refusing those left eight of
    # them standing; joining them is what removes them.  `add_article_anchors`
    # writes the second, because a joined match is keyed to the run's first
    # fragment and the id may already sit under its last.
    ials, seen = [], set()
    for l in lines[lo:end + 1]:
        m = BA.ART_IAL_RE.match(l.strip())
        if m and m.group("id") not in seen:
            seen.add(m.group("id"))
            ials.append(l.strip())
    if len(ials) > 1:
        return None, None, "the run carries two article ids", None
    keep = {h["line"] for h in frags} | ({by["line"]} if by else set())
    for n in range(lo, end + 1):
        line = lines[n]
        if n in keep or not line.strip() or BA.ART_IAL_RE.match(line.strip()):
            continue
        # Something that is neither a fragment nor a spacer sits inside the
        # span this would replace.  `heading_runs` should never allow it, and
        # a join that quietly deleted a line of the page would be the worst
        # thing in this file.
        return None, None, "a line that is not a fragment sits inside the run", None

    level = frags[0]["level"]
    text = " ".join(plain(h["text"]) for h in frags)
    out = ["#" * level + " " + text]
    out += ials
    if by:
        italic = as_italic(plain(by["text"]))
        if italic is None:
            # Its own asterisk would close the emphasis early.  The fragment
            # is still not a heading, so it is set as a paragraph and named.
            return lo, end, out + ["", plain(by["text"])], ("plain", by)
        out += ["", italic]
    return lo, end, out, ("italic", by) if by else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", action="append", default=[], metavar="STEM")
    ap.add_argument("--write", action="store_true", help="apply; otherwise dry run")
    ap.add_argument("--rows", action="store_true", help="print what it refuses")
    args = ap.parse_args()

    if not os.path.exists(ARTICLES):
        sys.exit(f"missing {ARTICLES}: run tools/build_articles.py --write first")
    with open(ARTICLES, encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t")
                if r["source"] == "joined" and r["anchor_line"]
                and (not args.only or r["file"] in args.only)]

    by_file = collections.defaultdict(list)
    for r in rows:
        by_file[r["file"]].append(r)

    tally, refused, touched = collections.Counter(), [], 0
    for stem in sorted(by_file):
        path = os.path.join(JONS, stem + ".md")
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        # Bottom up, so a join never moves a line another row still names.
        for r in sorted(by_file[stem], key=lambda r: -int(r["anchor_line"])):
            heads = [{"level": len(m.group(1)), "text": m.group(2), "line": i}
                     for i, line in enumerate(lines)
                     for m in [BA.HEADING_RE.match(line)] if m]
            frags, run = matched_run(lines, heads, int(r["anchor_line"]), r["title"])
            if frags is None:
                tally[run] += 1
                refused.append((stem, r["anchor_line"], run, r["title"][:70]))
                continue
            lo, end, out, by = join(lines, frags, run)
            if lo is None:
                tally[out] += 1
                refused.append((stem, r["anchor_line"], out, r["title"][:70]))
                continue
            tally["joined"] += 1
            tally["  fragments %d" % len(frags)] += 1
            if by:
                tally["  with a byline set as *by*" if by[0] == "italic"
                      else "  with a byline left plain: it carries an asterisk"] += 1
            lines[lo:end + 1] = out
        with open(path, encoding="utf-8") as fh:
            if fh.read().split("\n") != lines:
                touched += 1
                if args.write:
                    with open(path, "w", encoding="utf-8") as out_fh:
                        out_fh.write("\n".join(lines))

    if args.rows:
        for row in sorted(refused):
            print("\t".join(str(c) for c in row))
        return 0
    print(f"{'joined' if args.write else 'would join'} split titles in "
          f"{touched} file(s)")
    for key in sorted(tally):
        print(f"  {key:38} {tally[key]}")
    if not args.write:
        print("  dry run: pass --write to apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
