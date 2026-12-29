#!/usr/bin/env python3
"""Checks for the article inventory's joins (#495).

Everything here rests on a decision no corpus count can show, so each is
checked against text written by hand -- no corpus, no PDF, no master index:

* that the master is read the way the Society's own generator reads it,
  **including its 13 entirely blank continuation rows**.  That is the trap
  this issue was nearly built on: a parse that skips blank lines loses exactly
  those 13 and reports 3,119 rows and 79 continuations, where `csv.reader`
  -- which is what `load_delimited_file` uses -- sees 3,132 and 92.  Both
  numbers have been written down as the file's size, and only the second
  belongs to the page that is actually published.
* that a supplement resolves to the supplement.  `authorindex.py` strips
  `sup.`/`supl.`/`suppl.`/`Supl.` and links the main volume, so `193 supl.`
  is published as a link into `ONS_193.pdf`, the wrong document.  A supplement
  we hold under neither name must come back **not held**, never the main
  volume.
* that the two sides' authors are compared as sets of surnames.  The master
  files `Bose, SK & Rhodes, N` where the page prints `SK Bose and NG Rhodes`;
  comparing a first surname, or the strings, reports a disagreement for every
  entry whose author is spelled out.  An earlier cut of this did exactly that
  and raised 31 AUTHOR-DIFFs, all of them spelling.
* that nothing written here can crash the Society's build, which asserts
  `'|' not in ''.join(row)`.

    python3 -B tools/test_build_articles.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build_articles as B                     # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


HEADER = "Article\tAuthor\tVolume no.\tPage(s)\tYear"


def master_fixture(body_lines):
    """A UTF-16 master index holding `body_lines`, as a path."""
    tmp = tempfile.NamedTemporaryFile(
        "w", encoding="utf-16", suffix=".txt", delete=False, newline=""
    )
    tmp.write(HEADER + "\r\n")
    for line in body_lines:
        tmp.write(line + "\r\n")
    tmp.close()
    return pathlib.Path(tmp.name)


def main():
    print("the master's continuation rows, the generator's rule")
    path = master_fixture([
        "Mughal \u2013 a rupee of Akbar\tGoron, S\t164\t14-15\t2000",
        "\t\t165\t3\t2001",                       # ordinary continuation
        "\t\t\t\t",                               # entirely blank: still one
        "Correction\t\t166\t9\t2001",             # the literal `Correction`
        "China \u2013 a cash of Kangxi\tYih, TD\t170\t7\t2002",
    ])
    entries, stats = B.load_master(path)
    path.unlink()
    ck("data rows counted", stats["data rows"], 5)
    ck("continuations counted", stats["continuation rows"], 3)
    ck("blank continuations counted", stats["  of them entirely blank"], 1)
    ck("`Correction` counted", stats["  of them `Correction`"], 1)
    ck("entries after merging", len(entries), 2)
    ck("blank row still merged",
       entries[0]["cells"][2], "164; 165; ; 166")

    print("\nthe generator's own special case, which the published page shows")
    path = master_fixture([
        "Stan Goron\u2019s articles in JONS,\tGoron, S\t200\t1\t2017",
        "1978-2017\t\t\t\t",
        "China \u2013 a cash of Kangxi\tYih, TD\t170\t7\t2002",
    ])
    entries, stats = B.load_master(path)
    path.unlink()
    ck("special case fired", stats["generator special cases"], 1)
    ck("entries", len(entries), 2)
    ck("title joined",
       entries[0]["cells"][0], "Stan Goron\u2019s articles in JONS, 1978-2017")

    print("\nwhich file a volume cell names")
    held = {"ONS_164", "ONS_062-063", "ONS_165", "ONS_193",
            "ONS_Supplement_193"}
    ck("plain volume", B.resolve_volume("164", held), ("ONS_164", "main", ""))
    ck("zero padding", B.resolve_volume("63", held), (None, "", "not held"))
    ck("double issue",
       B.resolve_volume("62-63", held), ("ONS_062-063", "main", ""))
    ck("supplement we hold as a file",
       B.resolve_volume("193 supl.", held), ("ONS_Supplement_193", "main", ""))
    ck("supplement bound into the volume",
       B.resolve_volume("165 sup.", held), ("ONS_165", "sup", ""))
    ck("supplement held under neither name is not the main volume",
       B.resolve_volume("250 suppl.", held), (None, "", "not held"))
    ck("a year in the volume column",
       B.resolve_volume("2014", held), (None, "", "not held"))
    ck("`most issues`",
       B.resolve_volume("most issues", held), (None, "", "unparseable"))
    ck("the generator's own split",
       B.volume_tokens("102, 103; 104, 105, 106; "),
       ["102", "103", "104", "105", "106"])

    print("\nwhich page, through Excel's date coercion")
    ck("a range", (B.first_folio("14-15"), B.last_folio("14-15")), (14, 15))
    ck("a single page", (B.first_folio("7"), B.last_folio("7")), (7, None))
    ck("`Jan-52` is 1-52",
       (B.first_folio("Jan-52"), B.last_folio("Jan-52")), (1, 52))
    ck("`2-Apr` is 2-4",
       (B.first_folio("2-Apr"), B.last_folio("2-Apr")), (2, 4))
    ck("a merged cell takes the first",
       B.first_folio("10-11; 5"), 10)
    ck("no page at all", B.first_folio(""), None)

    print("\nthe author, as the two sides actually write it")
    ck("spelled out vs filed",
       bool(B.surnames("Bose, SK & Rhodes, N")
            & B.surnames("SK Bose and NG Rhodes")), True)
    ck("initials do not count as names",
       B.surnames("Yih, TD"), {"yih"})
    ck("a real disagreement",
       bool(B.surnames("Goron, S") & B.surnames("Vincent West")), False)
    ck("an unsigned byline is not a disagreement",
       B.surnames("the Editor"), set())
    ck("the author hiding after a tilde",
       B.split_author("A Letter from Your Secretary General ~ Pankaj Tandon", ""),
       ("A Letter from Your Secretary General", "Pankaj Tandon"))
    ck("author_sort takes the first",
       B.author_sort("Farr, J.A. & V.N. Nastich"), "Farr, J.A.")

    print("\nthe indexer's keyword, which is not the printed title")
    ck("keyword split",
       B.split_keyword("Mughal \u2013 a rupee of Akbar"),
       ("Mughal", "a rupee of Akbar"))
    ck("no keyword", B.split_keyword("Correspondence"), ("", "Correspondence"))

    print("\nmatching a heading")
    heads = [
        {"text": "A Remarkable Standing Caliph Fals", "folio": 5, "line": 3},
        {"text": "Correspondence", "folio": 5, "line": 9},
    ]
    hit = B.match_heading("a remarkable standing Caliph fals", heads)
    ck("the printed title, cased differently", hit[0]["text"],
       "A Remarkable Standing Caliph Fals")
    ck("a short heading inside a long phrase is refused",
       B.match_heading("Punchmarked coins, correspondence on", heads), None)
    ck("too short to match on", B.match_heading("Tibet", heads), None)

    print("\nthe byline printed under a heading")
    lines = ["## A Rupee of Akbar", "", "*by S. Goron*", "The coin is..."]
    ck("found", B.byline_near(lines, 0), "S. Goron")
    ck("not found in prose further down",
       B.byline_near(["## Head", "", "", "", "", "*by S. Goron*"], 0), None)

    print("\nwhat a cell may carry")
    ck("the pipe their build asserts on", B.clean("a|b"), "a/b")
    ck("a tab", B.clean("a\tb"), "a b")
    ck("a newline", B.clean("a\nb"), "a b")

    print("\nhow the index cites a run")
    ck("a volume", B.cited_as("ONS_164", "main"), "164")
    ck("a bound-in supplement", B.cited_as("ONS_165", "sup"), "165 sup.")
    ck("a supplement of its own",
       B.cited_as("ONS_Supplement_193", "main"), "193 supl.")
    ck("a double issue", B.cited_as("ONS_062-063", "main"), "62-63")
    ck("an Information Sheet is cited by neither index",
       B.cited_as("IS_024", "main"), "")

    print("\nthe tables are plain tab-separated, quotation marks and all")
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "t.tsv"
        B.write_tsv(out, ["a", "b"], [["The Coinage of \"Ibn Malik\"", "x"]])
        text = out.read_text(encoding="utf-8")
    ck("no quoting added",
       text.splitlines()[1], "The Coinage of \"Ibn Malik\"\tx")

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
