#!/usr/bin/env python3
"""Checks for the two index pages this site publishes (#495).

The pages are the Society's own index repointed at our HTML, so the things
worth checking are the ones where repointing could quietly change, drop or
invent an entry:

* that a page number becomes a link **only** when a boundary was measured.
  Writing `#page-14` for a page nobody located would be #484 again, wearing a
  link's clothes; a volume we hold but have not measured gets a link to the
  volume and a plain page number, and a volume we do not hold gets neither.
* that a volume we hold is linked even when it carries no anchors at all.  An
  earlier cut keyed the volume link off `page-anchors.tsv`, which left the 160
  unmeasured files unlinked although their text is on the site.
* that the page number links to the **article** where the corpus carries an
  anchor for it, and to the measured page otherwise.  The article anchor is
  the better of the two targets and it is right even where no page boundary
  was ever measured, which is 316 of the matches; the page anchor is the
  fallback, not the first choice.
* that Excel's date coercion is undone in the printed cell -- `Jan-52` is the
  range `1-52`, and the Society's page prints it as a month.
* that a cell cannot break the table it sits in, and that the trailing `; `
  a blank continuation row leaves behind is dropped and nothing else is.
* that an entry files under the same letter here as there, which is
  `library_sort_key`'s business and so is reproduced rather than reinvented.

    python3 -B tools/test_build_indexes.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build_indexes as I                      # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


def row(**kw):
    base = {
        "file": "", "anchor": "", "page_anchor": "", "volume": "",
        "pages": "", "folio": "",
        "keyword": "", "phrase": "", "author": "", "year": "",
        "origin": "society",
    }
    base.update(kw)
    return base


HELD = {"ONS_164", "ONS_165", "ONS_197", "ONS_Supplement_193"}


def main():
    print("filing an entry under the same letter as the Society does")
    ck("hamza is skipped",
       I.sort_key("\u2018Abbasid \u2013 a fals"), "ABBASID \u2013 A FALS")
    ck("a lone hyphen sorts as an en dash",
       I.sort_key("Mughal - a rupee"), "MUGHAL \u2013 A RUPEE")
    ck("a second hyphen is left alone",
       I.sort_key("Indo-Greek - a drachm"), "INDO-GREEK - A DRACHM")
    ck("letter bucket", I.bucket("MUGHAL"), "M")
    ck("a digit files under Other", I.bucket("1862 DOTTED RUPEE"), "#")
    ck("a hamza'd entry files under its letter",
       I.bucket(I.sort_key("\u2018Abbasid \u2013 a fals")), "A")

    print("\nthe page number becomes a link only where a page was measured")
    ck("measured: the first page links",
       I.pages_cell(row(file="ONS_164", page_anchor="page-14", folio="14",
                        pages="14-15")),
       "[14](/jons/ONS_164.html#page-14)-15")
    ck("a single page",
       I.pages_cell(row(file="ONS_164", page_anchor="page-7", folio="7",
                        pages="7")),
       "[7](/jons/ONS_164.html#page-7)")
    ck("a supplement bound into a volume",
       I.pages_cell(row(file="ONS_165", page_anchor="sup-page-7", folio="7",
                        pages="7-9")),
       "[7](/jons/ONS_165.html#sup-page-7)-9")
    ck("held but not measured: no link, and no invented anchor",
       I.pages_cell(row(file="ONS_197", pages="11-20")), "11-20")
    ck("not held: no link",
       I.pages_cell(row(pages="61")), "61")

    print("\nthe page number links to the article where there is one")
    ck("the article wins over the page",
       I.pages_cell(row(file="ONS_164", anchor="art-a-fals-of-sijistan",
                        page_anchor="page-14", folio="14", pages="14-15")),
       "[14](/jons/ONS_164.html#art-a-fals-of-sijistan)-15")
    ck("an article on a page nobody measured still links",
       I.pages_cell(row(file="ONS_197", anchor="art-a-fals-of-sijistan",
                        folio="11", pages="11-20")),
       "[11](/jons/ONS_197.html#art-a-fals-of-sijistan)-20")
    ck("no article: the measured page still links",
       I.pages_cell(row(file="ONS_164", page_anchor="page-14", folio="14",
                        pages="14")),
       "[14](/jons/ONS_164.html#page-14)")

    print("\nExcel's date coercion, undone in the printed cell")
    ck("unlinked", I.pages_cell(row(pages="Jan-52")), "1-52")
    ck("linked",
       I.pages_cell(row(file="ONS_165", page_anchor="sup-page-1", folio="1",
                        pages="Jan-52")),
       "[1](/jons/ONS_165.html#sup-page-1)-52")

    print("\nthe trailing separator a blank continuation row leaves")
    ck("in a page cell", I.pages_cell(row(pages="10-11; ")), "10-11")
    ck("in a year cell", I.untrail("2010; "), "2010")
    ck("an internal separator is kept", I.untrail("2010; 2011"), "2010; 2011")

    print("\nthe volume, linked for every file we hold")
    ck("a volume with anchors",
       I.volume_cell(row(volume="164"), HELD),
       "[164](/jons/ONS_164.html)")
    ck("a volume we hold but have never measured",
       I.volume_cell(row(volume="197"), HELD),
       "[197](/jons/ONS_197.html)")
    ck("a supplement of its own",
       I.volume_cell(row(volume="193 supl."), HELD),
       "[193 supl.](/jons/ONS_Supplement_193.html)")
    ck("a supplement bound in",
       I.volume_cell(row(volume="165 sup."), HELD),
       "[165 sup.](/jons/ONS_165.html)")
    ck("several, the generator's own split",
       I.volume_cell(row(volume="164; 197"), HELD),
       "[164](/jons/ONS_164.html), [197](/jons/ONS_197.html)")
    ck("one we do not hold", I.volume_cell(row(volume="261"), HELD), "261")

    print("\nthe attribution, normalised the way their loader does")
    ck("a question mark", I.author_text("?"), "Unknown")
    ck("blank", I.author_text(""), "Unknown")
    ck("blank after a merge", I.author_text("; "), "Unknown")
    ck("an author is left alone", I.author_text("Goron, S"), "Goron, S")

    print("\na cell cannot break the table it sits in")
    ck("a pipe", I.esc("a|b"), "a\\|b")
    ck("a bracket", I.esc("[sic]"), "\\[sic\\]")
    ck("the keyword and the phrase are rejoined",
       I.article_cell(row(keyword="Mughal", phrase="a rupee of Akbar")),
       "Mughal \u2013 a rupee of Akbar")
    ck("an entry with no keyword",
       I.article_cell(row(phrase="Correspondence")), "Correspondence")

    print("\nwhose entry it is, marked on the title")
    ck("the Society's carries no mark",
       I.article_cell(row(phrase="A rupee of Akbar")), "A rupee of Akbar")
    ck("one supplied here is asterisked",
       I.article_cell(row(phrase="The Coinage of Bhutan", origin="corpus")),
       "The Coinage of Bhutan \\*")
    ck("the asterisk is literal, not emphasis",
       I.article_cell(row(phrase="x", origin="corpus")).endswith("\\*"), True)
    ck("a row predating the column is read as the Society's",
       I.supplied({"origin": "society"}), False)
    ck("and a row with no column at all likewise", I.supplied({}), False)
    ck("a sheet is linked to its file",
       I.volume_cell(row(volume="IS 24"), HELD | {"IS_024"}),
       "[IS 24](/jons/IS_024.html)")

    print("\nthe page Jekyll is handed")
    text = I.page("Title Index", ["intro."],
                  [row(keyword="Mughal", phrase="a rupee", author="Goron, S",
                       volume="164", pages="14-15", folio="14",
                       page_anchor="page-14", file="ONS_164", year="2000")],
                  I.TITLE_COLUMNS, lambda r: I.sort_key(I.article_cell(r)),
                  HELD)
    ck("front matter", text.splitlines()[:4],
       ["---", "layout: page", "title: Title Index", "---"])
    ck("the letter heading carries a block IAL on its own line",
       "## M\n{: #m}\n" in text, True)
    ck("the entry is there",
       "| Mughal \u2013 a rupee | Goron, S | [164](/jons/ONS_164.html) | "
       "[14](/jons/ONS_164.html#page-14)-15 | 2000 |" in text, True)

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        raise SystemExit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
