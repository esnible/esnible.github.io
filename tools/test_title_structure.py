#!/usr/bin/env python3
r"""The two title repairs of #501, and the four things that nearly went wrong.

`tools/promote_runin_titles.py` sets a bold run-in as the heading
`docs/ocr-conventions.md` prescribes; `tools/join_split_titles.py` puts back
together a title `pdfmd` read as one heading per printed line.  Each decision
checked here cost a measurement to find, and three of them were found by
writing the wrong version first:

* **The page anchor and its marker move as one piece.**
  `build_articles.ANCHOR_RE` reads `<span id="page-N"></span> <!-- page-start
  ... -->` as a single thing, so separating them does not mis-key one title --
  it loses the page boundary for every heading after it.  Leaving the comment
  on the heading and moving only the span cost 24 matches, all of them falling
  to `PAGE-OFF`.
* **A verdict marker follows its own token.** `source-typo` and `glyph-ok` name
  the word they judge.  ONS_169's names a word of the title and ONS_171's a
  word of the byline, so the two go to different blocks.
* **`bare()` is the wrong tool on a byline.** It deletes every asterisk, so
  ONS_211's `By Mahesh A. Kalra\*` -- a footnote star the Markdown escapes --
  comes back as `By Mahesh A. Kalra\` and wrapping it in emphasis escapes the
  closing delimiter.
* **A byline printed over two lines is left alone.** ONS_237 prints `Irakli
  Paghava, Pavle Chumburidze and` on one line and `Goga Gabashvili` welded into
  the article's first sentence on the next.  Setting the first as a paragraph
  put half a byline in emphasis and left `severed` reporting a cut that a `fix`
  run would have been willing to join.

Hermetic: no corpus, no PDF, no index.

    python3 -B tools/test_title_structure.py
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


P = load("promote_runin_titles")
J = load("join_split_titles")

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


MARKER = "<!-- page-start page=13 folio=14 folio-src=printed -->"
SPAN = '<span id="page-14"></span>'


def main():
    print("which run-in lines are mechanical")
    lines = ["", '<span id="art-x"></span> **A Fals of Sijistan** By Alexander Akin', ""]
    ck("title and byline", P.classify(lines, 1)[0], "title+byline")
    ck("the byline is read off the line",
       P.classify(lines, 1)[2], "By Alexander Akin")
    ck("title alone", P.classify(["", "**A Fals of Sijistan**", ""], 1)[0], "title")
    # `RUNIN_RE` asks for eight characters, so a very short bold run is not
    # offered as a title at all.
    ck("a short bold run is not a run-in title",
       P.classify(["", "**A Fals**", ""], 1)[0], "not a run-in any more")
    # The display line was welded into the paragraph above it. That boundary is
    # the repair, and it is not this one.
    ck("a run-in inside a paragraph is refused",
       P.classify(["prose above", "**A Fals of Sijistan** By Akin", ""], 1)[0],
       "inside a paragraph")
    # `BYLINE_RE` is greedy, so the article's first sentence comes back as
    # part of the name whenever it starts like one. Eight corpus tails get
    # through it, and italicising a publications notice as the author is worse
    # than leaving the line alone.
    ck("the article's first sentence on the title's line is refused",
       P.classify(["", "**A Fals of Sijistan** By Akin In 1996 one of the "
                   "authors acquired a coin", ""], 1)[0],
       "the tail is more than a byline")
    ck("a publications notice is not a byline",
       P.is_only_a_byline("by Joe Cribb 288pp 80 plates with 464 figures"), False)
    ck("a footnote digit stuck to the name is not either",
       P.is_only_a_byline("By Pankaj Tandon120"), False)
    ck("a name and an affiliation of eight words is",
       P.is_only_a_byline("By Kevin Clancy, Assistant Curator, Royal Mint, UK"),
       True)
    ck("a heading is not a run-in",
       P.classify(["", "## A Fals of Sijistan", ""], 1)[0],
       "not a run-in any more")

    print("\nthe page boundary moves as one piece, above the heading")
    out, _ = P.promote(
        ["", f'<span id="art-x"></span> **A Fals of Sijistan** {SPAN} {MARKER}', ""],
        1, "art-x", 2)
    ck("span and marker stay together", out[0], f"{SPAN} {MARKER}")
    ck("on a line of their own, above the heading", out[1:3],
       ["", "## A Fals of Sijistan"])
    ck("the id follows as a block IAL", out[3], "{: #art-x}")
    ck("and nothing is left inside the heading",
       any("<span" in l for l in out if l.startswith("#")), False)

    print("\na verdict marker follows the token it judges")
    title_mark = "<!-- source-typo Unrecoreded page=44 -->"
    by_mark = "<!-- source-typo Price page=8 -->"
    head, below = P.markers_for(
        f"**An Unrecoreded Date** By Vincent Price {title_mark} {by_mark} {MARKER}",
        "An Unrecoreded Date", "By Vincent Price")
    ck("the title's marker stays on the heading", title_mark in head, True)
    ck("the byline's goes with the byline", below, [by_mark])
    ck("the page-start marker is the heading's", MARKER in head, True)

    print("\nthe byline's own characters survive (join)")
    ck("a paired wrapper comes off", J.plain("**A TITLE**"), "A TITLE")
    ck("an escaped star does not",
       J.plain("By Mahesh A. Kalra\\*"), "By Mahesh A. Kalra\\*")
    ck("and such a byline is not wrapped in emphasis",
       J.as_italic("By Mahesh A. Kalra\\*"), None)
    ck("an ordinary byline is", J.as_italic("By Alexander Akin"),
       "*By Alexander Akin*")
    ck("a trailing comma goes", J.as_italic("Amelia Dowler,"), "*Amelia Dowler*")
    ck("a comment is not part of the text",
       J.plain("A TITLE <!-- page-start page=1 -->"), "A TITLE")

    print("\na byline the page prints over two lines is left as it is")
    ck("ends on `and`", J.finished_byline("Irakli Paghava, Pavle Chumburidze and"),
       False)
    ck("ends on a comma", J.finished_byline("Irakli Paghava,"), False)
    ck("ends on a name", J.finished_byline("Irakli Paghava"), True)

    print("\nthe join refuses what it cannot see all of")
    frags = [{"line": 0, "level": 1, "text": "A RARE DIRHAM OF THE"},
             {"line": 2, "level": 1, "text": "'ALID REBEL"}]
    run = frags + [{"line": 4, "level": 2, "text": "By Aram Vardanyan"}]
    lines = ["# A RARE DIRHAM OF THE", "", "# 'ALID REBEL", "",
             "## By Aram Vardanyan"]
    lo, end, out, by = J.join(lines, frags, run)
    ck("the fragments become one heading", out[0],
       "# A RARE DIRHAM OF THE 'ALID REBEL")
    ck("the byline becomes a paragraph", out[-1], "*By Aram Vardanyan*")
    ck("and the span reaches it", (lo, end), (0, 4))
    # A line that is neither fragment nor spacer must never be deleted.
    lines[1] = "a line of the page"
    ck("a line of the page inside the span refuses the join",
       J.join(lines, frags, run)[2],
       "a line that is not a fragment sits inside the run")
    # Two ids mean two citations, and a heading carries one.
    lines[1] = "{: #art-one}"
    lines[3] = "{: #art-two}"
    ck("two article ids refuse it", J.join(lines, frags, run)[2],
       "the run carries two article ids")
    # The same id twice is not two citations. It is a duplicate `id` in the
    # built HTML -- invalid, and resolving silently to the first -- and joining
    # the run is what removes it. Refusing left eight of them standing.
    lines[1] = lines[3] = "{: #art-one}"
    out = J.join(lines, frags, run)[2]
    ck("the same id twice is joined, not refused",
       out[:2], ["# A RARE DIRHAM OF THE 'ALID REBEL", "{: #art-one}"])
    ck("and it is emitted once", sum(1 for l in out if l == "{: #art-one}"), 1)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
