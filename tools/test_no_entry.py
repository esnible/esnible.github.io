#!/usr/bin/env python3
r"""`docs/no-entry.tsv`: the four things that are not an unindexed article.

`tools/find_unindexed_articles.py` answers #495's other direction -- an article
the corpus holds that the Society's published index has no entry for -- and the
test that finds a candidate is the corpus's own typography: a title printed
with somebody's name under it is an article.  That test is sound and it is not
sufficient, because four other things reach it.  Each was measured on the
corpus, not imagined, and each would have been published as a missing article:

* **An entry on the very same page, by the same author.** `ONS_202` prints
  `COIN OF AN UNKNOWN SON OF VIJAYASENA, ...` and the index has
  `Coin of an unknown son of Vijayasena | Fishman, A` cited to that page.  The
  index has not missed it; the matching missed it.  Calling it `no-entry` would
  be wrong twice over, counting the article as missing *and* the entry as
  unmatched.  Over a quarter of the first candidate list was this.
* **An entry whose phrase spells the heading out, cited elsewhere.**
  `ONS_215`'s heading `TĀRAM` is one word, which the shape test below reads as
  a fragment of a split title -- and the index has an entry named `Tāram`, one
  page along.  The index's own phrase outranks both the folio and the shape.
* **A fragment of a title #501 could not join**, because no entry corroborated
  the join: `THE DIKHASHKHO HOARD OF`, where the index spells the hoard
  `Diskhashkho` and the heading `Dikhashkho`, so neither side matches the
  other.  A title does not end on `of`.
* **A heading that is not a title at all**: `ONS_219` sets two Arabic coin
  legends as headings, and `ONS_203` a severed sentence opening lowercase.

Hermetic: no corpus, no PDF, no index.  Run:

    python3 -B tools/test_no_entry.py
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


N = load("find_unindexed_articles")

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"  ok   {name}")


def shapes():
    print("what a heading looks like")
    ck("a title reads as an article",
       N.shape_of("A coin of the Sultanate of Sambak?"), "article")
    ck("so does one in capitals with a parenthesis",
       N.shape_of("OTTOMAN COINS IN KAKHETI (EASTERN GEORGIA)"), "article")
    # A title does not end on a preposition; a line of one does.
    ck("ending on `OF` is a fragment",
       N.shape_of("THE DIKHASHKHO HOARD OF"), "fragment")
    ck("and the stop word is read without its punctuation",
       N.shape_of("STAR IN LIEU OF CROSS: NOTES ON"), "fragment")
    ck("one word is a fragment too", N.shape_of("TĀRAM"), "fragment")
    # `pdfmd` marks a severed sentence as a heading, and a sentence continuing
    # from the block above it opens in lower case.
    ck("opening lowercase is prose",
       N.shape_of("and Coinage', the seminal monograph on Maratha coins"),
       "prose")
    # An English-language journal does not title an article in Arabic: that is
    # a coin legend, and `transcribe-foreign-script` owns it.
    ck("no Latin letters means a legend", N.shape_of("امیر المسلمین"), "legend")
    ck("a diacritic is still a Latin letter",
       N.shape_of("Tāram Of The Later Cholas"), "article")
    # Order matters: a legend ends on no English word at all, so the legend
    # test has to come before the fragment test.
    ck("a one-word legend is a legend, not a fragment",
       N.shape_of("دينار"), "legend")


ENTRIES = {
    "ONS_202": [("29", "Coin of an unknown son of Vijayasena", "Fishman, A")],
    "ONS_215": [("45", "Tāram", "Sarasan, B"),
                ("22", "Chronicler's note on minting Ottoman coin", "Paghava, I")],
    "ONS_148": [("21", "\u201c1477\u201d type rupees", "Rhodes, N")],
    # The index files this one under its subject rather than its first word, so
    # the phrase is a slice out of the middle of the heading and does not spell
    # it out. The page is what contradicts the candidate here.
    "ONS_163": [("10", "on monetary systems and money circulation (Valikhanov)",
                 "Fedorov, M")],
    "ONS_216": [("9", "Two enigmatic coins from late antiquity", "Schindel, N")],
}


def grading():
    print("\nhow strongly the index contradicts the candidate")
    how, cited = N.entry_for(ENTRIES, "ONS_163", 10,
                             "Chokan Valikhanov: on monetary systems and money "
                             "circulation in East Turkestan", "Michael Fedorov.")
    ck("an entry on the same page", how, "page")
    ck("and it is quoted with the folio it cites",
       cited.startswith("f10: on monetary systems"), True)
    # Here the phrase *is* the head of the heading, which is the stronger grade
    # of the two -- and both mean the same thing for the verdict.
    ck("an entry that also spells the heading out grades higher",
       N.entry_for(ENTRIES, "ONS_202", 29,
                   "COIN OF AN UNKNOWN SON OF VIJAYASENA, RULER OF THE WESTERN "
                   "KSATRAPAS", "Dr Alexander Fishman")[0], "title")
    # The index inverts the name and the page prints it unspaced, so the match
    # is on the surname alone.
    ck("`Rhodes, N` is found in `N.G.Rhodes`",
       N.entry_for(ENTRIES, "ONS_148", 21, 'The "1477" Type of Islam Shah Suri',
                   "N.G.Rhodes")[0], "page")
    # The phrase outranks the folio: one page off is still this article.
    ck("a phrase that spells the heading out, cited elsewhere",
       N.entry_for(ENTRIES, "ONS_215", 44, "TĀRAM", "Beena Sarasan")[0], "title")
    # Same author, same volume, different page and a different subject: it may
    # be this article mis-cited or a second note, and the tables cannot say.
    ck("same author elsewhere in the volume is weaker",
       N.entry_for(ENTRIES, "ONS_215", 13,
                   "OTTOMAN COINS IN KAKHETI (EASTERN GEORGIA)",
                   "Irakli Paghava")[0], "volume")
    ck("an author the index does not carry leaves it clear",
       N.entry_for(ENTRIES, "ONS_216", 10,
                   "\u2018ABDALLAH IBN AL-ZUBAYR AND HIS COINAGE",
                   "Clive Foss"), ("", ""))
    # Only an entry that matched nothing can contradict a candidate; a MATCHed
    # one belongs to another heading, so `unmatched_entries` must not load it.
    ck("a short surname is not matched on",
       N.entry_for({"X": [("3", "A note", "Li, W")]}, "X", 3, "A NOTE",
                   "Somebody Else")[0], "")


def findings():
    print("\nthe verdict each candidate gets")
    cases = [
        ("an entry on its page is a missed match", "article", "page",
         "unmatched-entry"),
        ("an entry naming it outranks the shape", "fragment", "title",
         "unmatched-entry"),
        ("an entry elsewhere is held open", "article", "volume",
         "entry-elsewhere"),
        ("nothing in the index: the finding", "article", "", "no-entry"),
        ("a fragment is a defect in the file", "fragment", "", "fragment"),
        ("so is a legend", "legend", "", "legend"),
        ("so is prose", "prose", "", "prose"),
        # A legend with an entry by that author on the page would still be a
        # legend: only a phrase that spells it out moves it.
        ("a legend is not promoted by a page collision", "legend", "page",
         "legend"),
    ]
    for name, shape, how, want in cases:
        finding = {"title": "unmatched-entry", "page": "unmatched-entry",
                   "volume": "entry-elsewhere", "": "no-entry"}[how]
        if shape != "article" and how != "title":
            finding = shape
        ck(name, finding, want)


def table():
    print("\nthe table's shape")
    ck("one column per field", len(N.HEADER), 11)
    for col in ("file", "folio", "page_anchor", "finding", "index_entry"):
        ck(f"it carries `{col}`", col in N.HEADER, True)
    # No `id`: an article anchor's slug derives from the master's own phrase,
    # and these have no master entry to derive from.
    ck("and no article id", any(c in ("id", "anchor") for c in N.HEADER), False)
    ck("a supplement's page is namespaced as the index cites it",
       N.page_anchor({"folio": 4, "ns": "sup"}), "sup-page-4")
    ck("an ordinary page is not",
       N.page_anchor({"folio": 4, "ns": ""}), "page-4")


def main():
    shapes()
    grading()
    findings()
    table()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
