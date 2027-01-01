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
* that a title `pdfmd` did not set as a single heading is still found: a
  display title split into one heading per printed line, and the bold run-in
  the older newsletters use instead of a heading.  Both rest on the twelve
  pages read against the scan on 2026-12-30 (#501), where every excluded
  fragment was a section label or a byline and none was a second article.
  The traps are in the peeling, not the joining: `Part 3` is a title line on
  ONS_224 f26 and peeling it publishes `Part 3` as the author, while
  ONS_239 f9's byline lost its text altogether and the empty heading left
  behind must not be joined into the title.
* that an article's id is derived from the **index's** phrase and not from the
  corpus title, which is the whole argument of #494's second half: the master
  is stable and the OCR'd heading is not, so a repair pass that rewrites a
  title must not rewrite the citation.  And that an id already in a file is
  never renamed when the slug derives to something else, for the same reason.
* that an `{: #art-...}` written under the first fragment of a joined title
  does not break the heading run the match was derived from.  It would
  otherwise erase its own evidence: the next rebuild would see two runs where
  there was one, find no joined title, and report the anchor as unaccounted
  for.
* that nothing written here can crash the Society's build, which asserts
  `'|' not in ''.join(row)`.

    python3 -B tools/test_build_articles.py
"""
import pathlib
import sys
import tempfile
import time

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

    print("\na title pdfmd did not set as one heading (#501)")
    # Every fragment below is as the twelve pages read on 2026-12-30 print
    # them: the title in bold caps, the byline under it in ordinary roman,
    # and the section label above it at a size of its own.
    lines = [
        "", "", "", "", "", "", "", "", "", "", "", "",
        "## Articles",
        "",
        "# A BRIEF NOTE ON THREE SASANIAN",
        "",
        "# COPPER AND BRONZE COINS",
        "",
        "## By Bahram Badiyi",
        "",
        "The three coins published here...",
    ]
    hs = [
        {"text": "Articles", "level": 2, "folio": 5, "ns": "main", "line": 12},
        {"text": "A BRIEF NOTE ON THREE SASANIAN", "level": 1, "folio": 5,
         "ns": "main", "line": 14},
        {"text": "COPPER AND BRONZE COINS", "level": 1, "folio": 5,
         "ns": "main", "line": 16},
        {"text": "By Bahram Badiyi", "level": 2, "folio": 5, "ns": "main",
         "line": 18},
    ]
    frags, byline = B.peel_run(B.heading_runs(lines, hs)[0])
    ck("the section label is peeled", [f["text"] for f in frags],
       ["A BRIEF NOTE ON THREE SASANIAN", "COPPER AND BRONZE COINS"])
    ck("the byline is peeled, and kept", byline, "By Bahram Badiyi")
    joined = B.joined_titles(lines, hs)
    ck("the two printed lines are offered as one title",
       [j["text"] for j in joined], ["A BRIEF NOTE ON THREE SASANIAN COPPER AND BRONZE COINS"])
    ck("and the join says where it came from", joined[0]["src"], "joined")

    # The byline at `##` under a `#` title is the commonest shape there is,
    # so a run is not required to hold one heading level.
    ck("a mixed-level run still joins", len(joined), 1)

    # ONS_224 f26 prints `Part 3` as the third line of the display block.
    # Peeling it as a byline loses it from the title and publishes `Part 3`
    # as the author.
    ck("a numbered part of a title is not a byline", B.is_byline("Part 3"), False)
    ck("a name under the title is", B.is_byline("Heinz Gawlik"), True)
    ck("so is `By ...`", B.is_byline("By Pankaj Tandon"), True)
    ck("a title line is not", B.is_byline("COPPER AND BRONZE COINS"), False)
    # ONS_239 f9's byline lost its text entirely; the empty heading is all
    # that is left of it, and it must not be joined into the title.
    ck("an empty heading is the byline's remains", B.is_byline(""), True)
    # `RUNIN_NAME_RE` is ambiguous under IGNORECASE -- its initials group and
    # its name group both match a lowercase letter -- so a long sentence makes
    # it backtrack exponentially. 10 of the corpus's 8,813 headings took over a
    # quarter of a second apiece and ONS_160's took minutes. The word count has
    # to be tested *first*: it bounds the pattern's input and changes no
    # verdict, both tests being pure. `peel_run` asks only about the last
    # fragment of a heading run, which is why the build has never hit it -- and
    # #501 moves blocks around headings for a living.
    sentence = ("Is the practice of banker's marking linked with fineness and "
                "with the recorded weight of the coin as struck")
    t0 = time.monotonic()
    got = B.is_byline(sentence)
    spent = time.monotonic() - t0
    ck("a sentence is not a byline", got, False)
    ck("and it is answered at once rather than backtracked", spent < 0.25, True)

    print("\na title set as a bold run-in, with the byline beside it")
    lines = ['**The Coinage of "Ibn Malik"** By A S. DeShazo', "", "This coin..."]
    hs = []
    cands = B.runin_titles(lines, hs)
    ck("the run-in is offered as a title", cands[0]["text"],
       'The Coinage of "Ibn Malik"')
    ck("at the head of its line it is a title", cands[0]["src"], "runin")
    ck("the byline beside it is read",
       B.byline_after(lines, 0, 'The Coinage of "Ibn Malik"'), "A S. DeShazo")
    ck("a bold run inside a line is a weaker claim",
       B.runin_titles(["Prose and then **A HOARD OF LEAD COINS** mid-line."], [])[0]["src"],
       "runin-inline")
    ck("a heading is not also read as a run-in",
       B.runin_titles(["# **A HOARD OF LEAD COINS**"], []), [])

    print("\na byline the page itself gets wrong")
    ck("a source-typo marker names its token",
       B.source_typo_tokens(
           "**A Title** By Vincent Price <!-- source-typo Price page=8 "
           "reason=the newsletter misprinted the surname -->"),
       {"Price"})
    ck("a line with no marker names none",
       B.source_typo_tokens("**A Title** By Vincent Price"), set())
    ck("another marker is not read as one",
       B.source_typo_tokens("<!-- glyph-ok Price page=8 reason=x -->"), set())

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
    ck("an Occasional Paper likewise", B.cited_as("OP_007", "main"), "")

    print("\nhow this repository cites what the Society's index cannot")
    ck("a sheet", B.our_citation("IS_024"), "IS 24")
    ck("a paper", B.our_citation("OP_007"), "OP 7")
    ck("a newsletter is not ours to cite", B.our_citation("ONS_164"), "")

    print("\na sheet or paper citation resolves only to a file we hold")
    held = {"IS_024", "OP_007", "ONS_164"}
    ck("a sheet", B.resolve_volume("IS 24", held), ("IS_024", "main", ""))
    ck("a paper", B.resolve_volume("OP 7", held), ("OP_007", "main", ""))
    ck("unpadded and unspaced alike",
       B.resolve_volume("OP7", held), ("OP_007", "main", ""))
    ck("one we do not hold is not held, never a newsletter",
       B.resolve_volume("IS 3", held), (None, "", "not held"))

    print("\nthe sheets and papers this repository supplies")
    with tempfile.TemporaryDirectory() as tmp:
        table = pathlib.Path(tmp) / "monographs.tsv"
        table.write_text(
            "file\ttitle\ttitle_origin\tauthor\tauthor_sort\tyear\tkind"
            "\tseries\tpart\tread_src\tnote\n"
            "IS_024\tA Sheet\tmasthead\tK. Wiggins\tWiggins, K.W.\t1982"
            "\tsheet\t\t\ttext-layer\t\n"
            "OP_007\tA Paper\tmasthead\t\tUnknown\t\tpaper"
            "\t\t\tread\tno date on the masthead\n"
            "ONS_999\tNot Held\tmasthead\t\tUnknown\t1999\tpaper"
            "\t\t\tmasthead\t\n",
            encoding="utf-8")
        anchors = {"IS_024": {("main", 1): ("page-1", "0", "run")}}
        mono = B.load_monographs(anchors, {"IS_024", "OP_007"}, "2027-01-01",
                                 path=table)
    ck("a file we do not hold is not supplied", [m["file"] for m in mono],
       ["IS_024", "OP_007"])
    ck("a measured page 1 makes the page a link",
       [mono[0]["page_anchor"], mono[0]["folio"], mono[0]["pages"]],
       ["page-1", "1", "1"])
    ck("an unmeasured one gets no folio, so no page link is written",
       [mono[1]["page_anchor"], mono[1]["folio"], mono[1]["pages"]],
       ["", "", ""])
    ck("the entry is ours even though the title is the volume's",
       {m["origin"] for m in mono}, {"corpus"})
    ck("and how the masthead was read is kept per row",
       [m["source"] for m in mono], ["text-layer", "read"])
    ck("a masthead with no date asserts no year", mono[1]["year"], "")
    ck("the subject keyword is left empty rather than invented",
       {m["keywords"] for m in mono}, {""})
    ck("no master entry is claimed for it",
       {m["entries"] for m in mono}, {"0"})
    ck("the verdict says supplied, not matched",
       B.monograph_diff_row(mono[0])[1], "SUPPLIED")

    print("\na citable id, from the index's phrase")
    ck("plain", B.slugify("The accession of Harun al-Rashid"),
       "the-accession-of-harun-al-rashid")
    ck("diacritics decompose rather than transliterate",
       B.slugify("Ab\u016b al-\u1e24usayn A\u1e25mad"), "abu-al-husayn-ahmad")
    ck("the two spellings slug alike",
       B.slugify("Abu al-Husayn Ahmad"), B.slugify("Ab\u016b al-\u1e24usayn A\u1e25mad"))
    ck("an apostrophe closes up",
       B.slugify("Some \u2018Alid revolts"), "some-alid-revolts")
    ck("quotation marks and commas separate",
       B.slugify('The Coinage of "Ibn Malik", part 2'),
       "the-coinage-of-ibn-malik-part-2")
    ck("cut at a word boundary, never mid-word",
       B.slugify("A new mint discovered for the Mughal emperor Ahmad Shah "
                 "Bahadur of Hindustan"),
       "a-new-mint-discovered-for-the-mughal-emperor-ahmad-shah")
    ck("nothing to slug", B.slugify("\u0627\u0644\u0639\u0631\u0628\u064a\u0629"), "")

    print("\nwho gets an id, and who keeps the one the file already has")

    def art(**kw):
        base = {"file": "ONS_164", "head_line": 10, "title_src": "heading",
                "phrase": "The accession of Harun al-Rashid", "title": "X"}
        base.update(kw)
        return base

    arts = [art(), art(head_line=20, phrase="Some \u2018Alid revolts"),
            art(head_line=30, title_src="runin-inline", phrase="A bold run"),
            art(head_line="", title_src="index", phrase="Nothing matched"),
            art(head_line=40, phrase="The accession of Harun al-Rashid")]
    B.assign_anchors(arts, {})
    ck("a heading is anchored", arts[0]["anchor_id"],
       "art-the-accession-of-harun-al-rashid")
    ck("nothing is in the file yet", arts[0]["anchor"], "")
    ck("the state says so", arts[0]["anchor_state"], "proposed")
    ck("a run found inside a line is not anchored", arts[2]["anchor_id"], "")
    ck("an entry with no corpus match is not anchored",
       arts[3]["anchor_id"], "")
    ck("a second article with the same phrase gets its own id",
       arts[4]["anchor_id"], "art-the-accession-of-harun-al-rashid-2")

    arts = [art(), art(head_line=10, phrase="Another entry, same heading")]
    B.assign_anchors(arts, {})
    ck("one heading, one id", arts[1]["anchor_id"], arts[0]["anchor_id"])
    ck("and the second says it is sharing", arts[1]["anchor_state"], "shared")

    arts = [art()]
    B.assign_anchors(arts, {"ONS_164": {10: "art-the-accession-of-harun-al-rashid"}})
    ck("the file carries it", arts[0]["anchor_state"], "written")
    arts = [art()]
    B.assign_anchors(arts, {"ONS_164": {10: "art-an-older-slug"}})
    ck("an id in the file is never renamed", arts[0]["anchor"], "art-an-older-slug")
    ck("and the table publishes that one", arts[0]["anchor_id"], "art-an-older-slug")
    ck("the state says it was kept", arts[0]["anchor_state"], "kept")

    print("\nreading the ids back out of a file")
    text = ("# ARTICLES\n\n## THE ACCESSION OF HARUN AL-RASHID\n"
            "{: #art-the-accession-of-harun-al-rashid}\n\nbody\n\n"
            "## A TITLE <!-- page-start page=7 -->\n\n{: #art-a-title}\n\n"
            '<span id="art-ibn-malik"></span> **The Coinage of "Ibn Malik"**'
            " by A S. DeShazo\n")
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp)
        (d / "ONS_999.md").write_text(text, encoding="utf-8")
        got = B.load_article_anchors(d)["ONS_999"]
    ck("an IAL names the heading above it",
       got.get(2), "art-the-accession-of-harun-al-rashid")
    ck("across a blank line too", got.get(7), "art-a-title")
    ck("a span names its own line", got.get(11), "art-ibn-malik")
    ck("nothing else is claimed", len(got), 3)

    print("\nan IAL does not break the heading run it was derived from")
    lines = ["# ARTICLES", "{: #art-articles}", "", "# A TITLE SET",
             "{: #art-a-title-set}", "", "## OVER TWO LINES", ""]
    hs = [{"line": 0, "text": "ARTICLES", "level": 1, "folio": 4, "ns": "main"},
          {"line": 3, "text": "A TITLE SET", "level": 1, "folio": 4, "ns": "main"},
          {"line": 6, "text": "OVER TWO LINES", "level": 2, "folio": 4,
           "ns": "main"}]
    ck("the run survives", len(B.heading_runs(lines, hs)), 1)
    ck("all three fragments are in it", len(B.heading_runs(lines, hs)[0]), 3)
    ck("and the joined title is still found",
       [j["text"] for j in B.joined_titles(lines, hs)], ["A TITLE SET OVER TWO LINES"])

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
