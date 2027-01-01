# The article inventory, and the Society's index measured against it

Three tables, all written by one run of `tools/build_articles.py`, so that they
cannot drift apart:

| file | one row per |
|---|---|
| `docs/page-anchors.tsv` | page anchor the corpus carries |
| `docs/articles.tsv` | distinct article |
| `docs/index-diff.tsv` | entry in the Society's published index |

and a fourth, `docs/no-entry.tsv`, written separately by
`tools/find_unindexed_articles.py`, one row per article the corpus holds that
the index has no entry for — the one question the three cannot answer, because
every row in them descends from an index entry.

and `tools/build_indexes.py` turns the last of those into the site's own two
index pages, `jons/title-index.md` and `jons/author-index.md`.

    export ONS_ARCHIVE_DIR=~/personal/ons/ons3/static/archive
    python3 -B tools/build_articles.py --stats      # measure, write nothing
    python3 -B tools/build_articles.py --write      # rewrite the three
    python3 -B tools/build_articles.py --master-defects

`--master-defects` re-measures the faults #495 found in the master and prints
the population each is counted over — rows, rows carrying an `Article`, or
entries after the continuation merge. The three differ, and a figure quoted
without its population is a figure nobody can check.

`--stats` prints every tally the tables are built from. Read it rather than
counting rows by hand, and put the numbers in a pull request or an issue rather
than in this page: a measured figure in Markdown is a figure that goes stale
without anyone noticing.

## Why the master index is one of the two sources

The corpus has **no author data**. Byline-shaped lines in `jons/` number in the
hundreds against articles in the thousands, so an inventory cannot be derived
from the Markdown alone, and nothing here pretends otherwise.

The Society's master —
`ons3/data-files/index-by-title.txt`, UTF-16, tab-delimited, read by
`ons3/scripts/authorindex.py` — supplies author, year and subject keyword. The
corpus supplies the printed title, the PDF page and the anchor #494 wrote.
**Neither side is the master**, which is what `index-diff.tsv` is for.

Point `ONS_MASTER_INDEX` at that file, or let it be found beside
`ONS_ARCHIVE_DIR`.

### Read it with `csv.reader`, not by splitting lines

Some of its continuation rows are **entirely blank** — five empty cells — so a
parse that skips blank lines drops exactly those and reports fewer rows and
fewer continuations than the generator sees. Both figures have been written
down as the file's size; only the one `csv.reader` gives belongs to the page
that is actually published.

Those rows are not harmless. `load_delimited_file` merges a continuation into
the entry above it with `"; "` joins, so each blank one appends a bare `"; "`
to four cells of the entry before it — which is where published volume cells
ending in `; ` come from.

## Provenance, on every row

`source` says how the row was established, the discipline a marker's
`folio-src` keeps (#484):

| `source` | the page was |
|---|---|
| `index` | never opened; the row is the master's own claim |
| `heading` | never opened; a heading in the Markdown matched the entry |
| `joined` | never opened; consecutive headings, joined, matched the entry |
| `runin` | never opened; a bold run-in at the head of a line matched it |
| `runin-inline` | never opened; a bold run *inside* a line matched it |
| `read` | opened and read |

`build_articles.py` opens no PDF and writes no `read`. A row only becomes
`read` when somebody reads the page and says so.

The middle three are all "a title the Markdown holds but not as a heading of
its own", and they are kept apart because they are not equally strong claims:

* `joined` — `pdfmd` reads a display-set title as one heading per printed
  line, so a title set over three lines arrives as three headings (#501).
  The run is joined after peeling a leading section label (`Articles`, set
  much larger on the page) and a trailing byline. Nothing requires the run to
  share a heading level: the byline under a `#` title is normally `##`, and a
  rule that demands one level excludes exactly the commonest case.
* `runin` — the older newsletters print an article title as a bold run-in
  with the byline on the same line, which offers no heading to hang a match
  on. `docs/ocr-conventions.md` would set these as a heading; much of the
  corpus does not.
* `runin-inline` — the same bold run, found in the middle of a line. It is
  usually a run-in title whose block boundary was lost, so the display line
  was welded into the paragraph above; but a bold run inside prose is also
  just emphasis. Weakest of the three, and ranked last when one article's
  rows disagree.

A title's emphasis marks are the OCR's rather than the page's — `pdfmd` bolds
part of a title printed in one uniform face — so `title` is written without
them.

### Two of those three are a defect in the Markdown, and are repaired

`joined` and `runin` say the corpus holds the title but not as a heading of its
own, which `docs/ocr-conventions.md` says it should be (`## <article title>` +
`*by Author*`). Matching around that was #515's job; putting the Markdown right
is a separate pass, and these two write it:

    python3 -B tools/promote_runin_titles.py      # a bold run-in -> a heading
    python3 -B tools/join_split_titles.py         # fragments -> one heading

Both read `docs/articles.tsv` and act only where the Society's index
corroborates the title, because **shape alone cannot say where a title ends**.
Both refuse far more than they write — a run-in welded into the paragraph above
it, a line that carries the article's first sentence as well, a tail that is
more than a byline, a run holding two article ids — and print what they refused
with `--rows`. Each is idempotent: what they write is a heading, and a heading
is neither a run-in nor a run.

Three rules they keep, each of which cost a measurement:

* **An id never changes.** A span becomes the block IAL on the line under the
  heading, carrying the same slug, so no citation breaks.
* **A page anchor and its marker move as one piece.** `ANCHOR_RE` reads
  `<span id="page-N"></span> <!-- page-start ... -->` as a single thing;
  separating them does not mis-key one title, it loses the page boundary for
  every heading after it. The pair goes on a line of its own above the
  heading, which leaves the heading free of inline elements and keeps the
  article on the page the index cites.
* **A verdict marker follows the token it judges.** `source-typo` and
  `glyph-ok` name their word, so one naming a word of the title stays with the
  heading and one naming a word of the byline goes with the byline.

They move block boundaries, so `boundaries` and `severed` are re-measured on
every file they touch (`docs/skill-list.md`). Expect `severed` to move in both
directions and for one reason: its `margin-cut` rule estimates the column width
from the prose lines around a break, and a display title set as a heading stops
being counted as prose — which is what the rule asks for.

## Three page numbers, which must not be conflated

1. `page-start page=N` — the 0-based PDF index (`docs/ocr-conventions.md`)
2. the index's `Page(s)` — the printed folio
3. a viewer's `#page=N` — 1-based

`articles.tsv` keeps `pdf_page` and `folio` in separate columns for this
reason, and fills `pdf_page` only from an anchor somebody measured.

### Where a folio comes from, which is `source`'s discipline again

`tools/measure_folio_offset.py` relates the two, into `docs/folio-offsets.tsv`,
and every `page-start` marker says on its face which oracle answered for it:

| `folio-src` | the folio was |
|---|---|
| `printed` | read off that page's own text layer |
| `run` | derived from the measured offset of the run the page falls in |
| `extent` | never read at all: it is the only offset that puts every folio the Society's index cites on a page the PDF has (#502) |
| `heading` | never read at all either: the index's entries were matched to this file's own headings, and the `page-start` marker above each said which PDF page it sat on |

The last two are the Society's index arguing from something other than a page,
and that is weaker evidence than a page -- which is the whole reason each is a
value of its own and neither is folded into `run`. `index-diff.tsv` exists to
*doubt* the index, so a later reader has to be able to tell a folio somebody
read from one an argument forced. Both answer only where no page in the file
prints a folio to read.

`extent` writes nothing unless the arithmetic leaves a single offset standing:

    0 <= f - offset <= n - 1   for every cited folio f
      =>  offset in [ max(f) - (n-1), min(f) ]

Where that interval holds several offsets the file stays unmeasured. Narrowing
is not measuring, and the midpoint -- or `+1`, because `+1` is usually right --
would be #484 in a measurement's clothing. Where it holds none, the index and
the PDF contradict each other, which is a finding of its own: it gets no offset
and a `folio` row in `docs/exceptions.tsv`, which the tool reads back so the
next pass does not re-derive the arithmetic.

`heading` is what reads the interval the extent only narrowed. A file nobody
has measured still records its boundaries: the printed number of each page is
the only thing missing. So where the index says an entry is printed on folio
`f`, and the heading `index-diff.tsv` matched that entry to sits under a marker
naming PDF page `p`, the entry votes for the offset `f - p`. A heading can be
matched to the wrong entry and `pdfmd` can set a marker a paragraph late, so a
vote is believed only under three gates at once: it must fall inside the
extent's interval, it must be the only voted offset in there, and it must be
seconded. A vote *outside* the interval is not evidence against the one inside
-- it is a bad match, and the interval is what says so.

The gates are what make it safe rather than plausible, and they were measured
against the files the page-reading oracle had already settled: on those, the
rule refuses about a third and has never yet contradicted a folio read off a
page. Every file whose raw plurality disagrees with the page is among the
refusals. `tools/test_folio_headings.py` holds each gate.

Two guards belong to `add_page_anchors.py` rather than to either oracle. A run
measured over part of a document extrapolates outward to the rest, and off the
front of a short document that can reach folio 0. There is no page 0, so no
marker is written below folio 1 -- the extrapolation has run out of document,
and an anchor there would point at nothing.

The other is **PDF page 0's own boundary**, which `page_markers.py` records
nowhere. "Page 0 starts at the top" is an identity of a start-only scheme
rather than a boundary anybody has to find, which is right for slicing a file
into pages and wrong for addressing one: the index cites folios that resolve
to page 0 in dozens of files, and there was no marker to key them to. So that
one marker is *written* rather than found, appended to the `[Original PDF]`
line -- page 0 begins after that link and before everything else, which is why
it is the host, and `ONS_231` and `ONS_232` had already had their page 1
marker put there the same way. Where that line carries a marker already,
nothing is written: a second boundary at one point would be a claim, and on
those two files page 0 holds no Markdown text to address.

The published index conflates the last two: `linked_jons_page_markdown` emits
`ONS_165.pdf#page=14` for folio 14. That is right wherever the offset happens
to make it right — which, the corpus's measured offsets being what they are, is
most of the newsletter run — and wrong by tens of pages for every supplement
bound into a volume. `--stats` reports the split.

## Supplements

The master spells one four ways — `sup.`, `supl.`, `suppl.`, `Supl.` — and
`authorindex.py` strips the suffix and links the main volume. So a supplement
entry is published today as a link into the main volume's PDF, at the
supplement's own folio: the wrong document, at a page that means nothing there.

Here a supplement resolves to `ONS_Supplement_NNN` where we hold one, and
otherwise to the `sup-page-N` namespace #494 gave the files that carry a
bound-in supplement. One we hold under neither name is **not held** — never
silently the main volume.

## The verdicts in `index-diff.tsv`

| verdict | means |
|---|---|
| `MATCH` | a heading on the cited page matched the entry |
| `PAGE-OFF` | a heading matched, but not on the cited page; `note` says where |
| `AUTHOR-DIFF` | a title matched and the byline by it names nobody the index names |
| `NO-ARTICLE` | nothing in the corpus matched; `note` says why |
| `NO-ENTRY` | not a verdict here: it has a table of its own — see below |

`AUTHOR-DIFF` compares *sets of surnames*, not strings and not a first author.
The master files `Bose, SK & Rhodes, N` where the page prints `SK Bose and NG
Rhodes`; an earlier cut compared first surnames and reported a disagreement for
every entry whose author was spelled out.

A review is exempt, and so is a publications notice: the byline printed by a
review's title is the *reviewed book's* author, not the reviewer's, so
comparing them reports a disagreement that is not one. Half of the
disagreements raised when run-in titles were first admitted were this.

### `NO-ENTRY` has a table of its own: `docs/no-entry.tsv`

An article we hold that the index has no entry for is the other direction, and
it does not belong in `index-diff.tsv`: one row there is one *published entry*,
so a `NO-ENTRY` row's `line`, `author`, `year` and `keyword` cells would all be
empty. It does not reach `articles.tsv` either — every row there derives from a
master entry, and this would be the first with no master behind it. Both calls
are Ed's, 2026-12-30.

    python3 -B tools/find_unindexed_articles.py             # counts only
    python3 -B tools/find_unindexed_articles.py --rows      # the table, to stdout
    python3 -B tools/find_unindexed_articles.py --write     # docs/no-entry.tsv

What made the question answerable was not a new rule but a repaired file. It
needs an inventory of our own saying which heading is an article title, and
heading level does not say: `IS_001` uses `#` for the article title, for the
author's name and for a section heading alike. #501 set the corpus's own
article titles as headings, and the byline came with them, so the test is the
journal's typography rather than a guess — **a title printed with somebody's
name under it is an article, and a section head is not.**

No row carries an article `id`, for the reason the slug section below gives: a
slug comes from the master's own descriptive phrase, and there is no master
phrase here to derive one from. A reader cites the page, which is what
`page_anchor` holds.

Four things reach that test and are not an article the index missed, so the
`finding` column says which the screen thinks it has rather than dropping any
of them silently:

| `finding` | means |
|---|---|
| `no-entry` | a title, with a byline, and the index has nothing for it |
| `unmatched-entry` | the index *does* have an entry, by that author, on that very page or one whose phrase spells the heading out: a missed match, not a missing entry |
| `entry-elsewhere` | an unmatched entry by the same author elsewhere in the volume; it may be this article mis-cited, and the tables cannot say |
| `fragment` | it ends on a word no title ends on, or is a single word: a split title #501 could not join, because no entry corroborated the join |
| `legend` | no Latin letters at all — a coin legend set as a heading, `transcribe-foreign-script`'s business |
| `prose` | it opens lowercase: a sentence `pdfmd` marked as a heading, `restore-headings`' business |

Only the first is a finding about the index. The next two are findings about
the *matching*, and belong to #497; the last three are findings about the file,
and each names the skill that owns it. The cross-check against the index earns
its keep — a quarter of the first candidate list turned out to be an entry the
index does carry, and publishing those as missing would have been wrong twice
over, counting the article as missing and the entry as unmatched.

## The article anchor

A page anchor makes the printed page addressable; an article anchor makes the
*article* addressable, which is what an index entry actually cites:

    /jons/ONS_223.html#art-the-24th-shukla-day-exhibition

`tools/add_article_anchors.py` writes them, from the matches this program
already found — it derives no title of its own, and it writes an anchor only
where `source` is `heading`, `joined` or `runin`. `runin-inline` is left out:
a bold run found in the *middle* of a line is as often emphasis as a title
whose block boundary was lost, and an id is the one thing other sites keep a
copy of.

### The slug comes from the index, not from the corpus

The id is built from the master's own descriptive phrase, not from the title
the OCR read. That is the whole argument for writing an explicit id at all:
the master is stable and the heading is not, so a repair pass that corrects a
title must not break a citation. For the same reason **an id already in a file
is never renamed** — where the slug now derives to something else, the file
wins and the table publishes what the file carries. `anchor_state` says which:

| `anchor_state` | means |
|---|---|
| `written` | the file carries the id this slug derives to |
| `kept` | the file carries a different id, and keeps it |
| `proposed` | the slug is derived; nothing has written it yet |
| `shared` | a second entry matched the same heading, which can carry one id |
| *(blank)* | no anchorable match — `source` is `index` or `runin-inline` |

`anchor` is read back out of the Markdown, never assumed, which is
`folio-src`'s discipline again (#484): `anchor_id` is what the slug derives to
and `anchor` is what a citation can actually reach.

### Two forms, and neither is a choice of taste

* A heading takes a **block IAL on the following line**, `{: #art-slug}`, not
  an inline `{#…}`: headings in this corpus carry trailing comments, and the
  inline form renders the brace *and the comment* as heading text.
* A run-in takes an **empty span before the bold run**, not one wrapped around
  it. Wrapping welds the tag onto the title's first and last word, and
  `garble_tiles` tokenises on whitespace, so a wrapped title becomes a token
  no word on the scan can match — a tile request for a word that is not there,
  which is #448 again. A standalone span is space-separated and costs nothing,
  which is why every page anchor costs nothing.
* No anchor goes *inside* a heading. kramdown derives a heading's auto id from
  its text, and an inline element there poisons it
  (`tools/add_page_anchors.py` has the measurement).

### An id is not a word of the page

Four screens read a file word by word and had to be told so — `variants`,
`marker-pages`/`marker-mismatch`, the alignment in `page_markers.md_words`,
and `headings`, where an anchor in front of a run-in hid the very row that
says to promote it. `tools/test_anchor_not_text.py` holds each case and what
it cost before it was fixed. `tiles`, `clusters` and `words` already knew.

Build the site before believing any of it works:

    bundle exec jekyll build --destination /tmp/site
    grep -c '&lt;span id=' /tmp/site/jons/*.html     # must be 0

and check that every id reaches the HTML, once and unescaped, rather than that
the build succeeded.

## The two index pages

    python3 -B tools/build_indexes.py            # dry run: counts only
    python3 -B tools/build_indexes.py --write    # rewrite the two pages

`jons/title-index.md` and `jons/author-index.md` carry two sets of entries,
and the pages say which is which.

Most are the Society's index, repointed: the entry, its subject keyword and
its author attribution are theirs, and none is dropped. What changes is the
destination:

    theirs    [14](/archive/ONS_164.pdf#page=14)      a PDF, at a guessed page
    ours      [14](/jons/ONS_164.html#page-14)        the text, at a measured one

A page number is a link where we hold the volume **and** can reach the piece:
to the article's own anchor where one was written, and otherwise to the
printed page, where that page's boundary has been measured. The article is
preferred because it is the better target of the two and because it is right
even where no boundary was ever measured. Where neither is located, the volume
is a link and the page number is plain text — writing `#page-14` for a page
nobody located would be #484 in a link's clothing. Where the volume is not
held, neither is a link; there is no dead link to `/jons/unavailable/`.

### The entries this repository supplies

An entry marked `*` on the published pages is ours, not the Society's. These
are the Information Sheets and the Occasional Papers (#520). Their absence
from the master index is not an oversight in the pass that built these
tables: the master indexes the newsletter run and nothing else — its
`Volume no.` column holds newsletter numbers only — so there is no upstream
entry to repoint and `build_indexes.py` cannot derive one. The pages
therefore had to stop promising that nothing in them is invented, and say
instead which entries are whose.

The reading behind each one is `docs/monographs.tsv`, a **curated** table and
the only hand-written input to this inventory. A monograph is one piece
starting on page 1, so it needs no per-article parse and no boundary hunt —
the row comes off the volume's own printed masthead. Its columns:

    title_origin    masthead, where the volume prints the title itself; a
                    title composed here would say `supplied`, and none does
    read_src        how the masthead was established — `masthead` from the
                    Markdown, `text-layer` from the PDF's own text layer,
                    `read` from a page opened at 300 dpi and read by eye
    series, part    the multi-part runs, so the title index can group them
    note            what the page would not yield, per row

`articles.tsv` and `index-diff.tsv` both carry an `origin` column: `society`
for an entry derived from the master, `corpus` for one of these. The diff
table's verdict for them is `SUPPLIED`, which is deliberately not one of the
match verdicts — counting it with `MATCH` would overstate how much of the
Society's index has been matched.

Two rules hold the supply honest, and both cost coverage:

* **A subject keyword is left empty, never derived.** Most mastheads carry a
  region (`CHINA —`, `INDIA:`), so one could be inferred; an inferred keyword
  sitting in a column otherwise filled from the Society's own subject
  headings would be indistinguishable from theirs.
* **Nothing absent from the page is guessed.** Where a masthead prints no
  date or carries no byline, the cell is empty, even where the neighbouring
  numbers in the run would bracket the year to within months.

Two presentation repairs, and no others: Excel's date coercion is undone in
the printed cell (`Jan-52` is the range `1-52`), and the trailing `; ` a blank
continuation row leaves on four cells of the entry above it is dropped. A
blank or `?` author reads `Unknown`, which is their own loader's substitution.

Rebuild order after a pass that records new page boundaries, or repairs a
heading an article was matched on:

    python3 -B tools/measure_folio_offset.py --all --extent --headings --tsv \
        > docs/folio-offsets.tsv
    python3 -B tools/add_page_anchors.py --write
    python3 -B tools/build_articles.py --write
    python3 -B tools/add_article_anchors.py --write    # new matches only
    python3 -B tools/build_articles.py --write         # read the new ids back
    python3 -B tools/build_indexes.py --write
    python3 -B tools/find_unindexed_articles.py --write   # the fourth table

The writer is idempotent and never renames, so the middle step is safe on
every rebuild: it writes an anchor for a match that has none and leaves every
id already in a file alone.

The first step reads `docs/index-diff.tsv`, which the fourth step writes, so
the order is a cycle and not a pipeline: `--extent` needs the folios the index
cites and `--headings` needs the headings it matched. The table it reads is
therefore the *previous* build's, and **the cycle is run until the offsets
table stops changing**, not once. Recording page 0's boundary is what showed
that this matters: it gave the headings above the first old marker a page to
vote from, which settled two more files and un-settled `ONS_048`, whose
interval then held two voted offsets. A pass that repairs titles or records
boundaries should expect the second turn to move something.

A turn of the cycle that moves an offset leaves the markers behind it, because
the writer is idempotent and a marker that already carries a folio is left
alone. `add_page_anchors.py --rekey` rebuilds every marker from the table
instead -- correcting a folio, correcting the `folio-src` it claims, and
taking the folio and anchor off a page no offset supports any more.
`tools/test_marker_folio_agreement.py` is the gate: no `folio=` in `jons/` may
disagree with `docs/folio-offsets.tsv`, and no anchor id may disagree with its
own marker. A wrong folio looks exactly like a right one, so nothing else
would show it.
