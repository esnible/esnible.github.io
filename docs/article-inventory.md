# The article inventory, and the Society's index measured against it

Three tables, all written by one run of `tools/build_articles.py`, so that they
cannot drift apart:

| file | one row per |
|---|---|
| `docs/page-anchors.tsv` | page anchor the corpus carries |
| `docs/articles.tsv` | distinct article |
| `docs/index-diff.tsv` | entry in the Society's published index |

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
| `read` | opened and read |

`build_articles.py` opens no PDF and writes no `read`. A row only becomes
`read` when somebody reads the page and says so.

## Three page numbers, which must not be conflated

1. `page-start page=N` — the 0-based PDF index (`docs/ocr-conventions.md`)
2. the index's `Page(s)` — the printed folio
3. a viewer's `#page=N` — 1-based

`articles.tsv` keeps `pdf_page` and `folio` in separate columns for this
reason, and fills `pdf_page` only from an anchor somebody measured.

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
| `AUTHOR-DIFF` | a heading matched and the byline under it names nobody the index names |
| `NO-ARTICLE` | nothing in the corpus matched; `note` says why |
| `NO-ENTRY` | **reserved** — see below |

`AUTHOR-DIFF` compares *sets of surnames*, not strings and not a first author.
The master files `Bose, SK & Rhodes, N` where the page prints `SK Bose and NG
Rhodes`; an earlier cut compared first surnames and reported a disagreement for
every entry whose author was spelled out.

`NO-ENTRY` — an article we hold that the index has no entry for — cannot be
emitted yet. It needs an inventory of our own saying which heading in the
corpus is an article title, and heading level does not say: `IS_001` uses `#`
for the article title, for the author's name and for a section heading alike.
Writing one would be guessing, so nothing writes it.

## What `anchor` is waiting on

`articles.tsv`'s `anchor` column holds the `{#art-…}` id an external citation
would use, and it is **empty on every row**. Writing those ids means deciding,
per heading, that it is an article title — the same question `NO-ENTRY` is
blocked on. When they are written:

* the slugs are hand-written, not generated;
* they go in as a **block IAL on the following line**, `{: #art-slug}`, not as
  an inline `{#…}` — headings in this corpus carry trailing comments, and the
  inline form renders those as literal text;
* no anchor goes *inside* a heading. kramdown derives a heading's auto id from
  its text, and an inline element there poisons it
  (`tools/add_page_anchors.py` has the measurement).

Build the site before believing any of it works:

    bundle exec jekyll build --destination /tmp/site
    grep -c '&lt;span id=' /tmp/site/jons/*.html     # must be 0

## The two index pages

    python3 -B tools/build_indexes.py            # dry run: counts only
    python3 -B tools/build_indexes.py --write    # rewrite the two pages

`jons/title-index.md` and `jons/author-index.md` are the Society's index,
repointed. Every entry, subject keyword and author attribution is theirs;
nothing is dropped and nothing is invented. What changes is the destination:

    theirs    [14](/archive/ONS_164.pdf#page=14)      a PDF, at a guessed page
    ours      [14](/jons/ONS_164.html#page-14)        the text, at a measured one

A page number is a link only where we hold the volume **and** that page's
boundary has been measured. Where the volume is held but unmeasured, the
volume is a link and the page number is plain text — writing `#page-14` for a
page nobody located would be #484 in a link's clothing. Where the volume is
not held, neither is a link; there is no dead link to `/jons/unavailable/`.

Two presentation repairs, and no others: Excel's date coercion is undone in
the printed cell (`Jan-52` is the range `1-52`), and the trailing `; ` a blank
continuation row leaves on four cells of the entry above it is dropped. A
blank or `?` author reads `Unknown`, which is their own loader's substitution.

Rebuild order after a pass that records new page boundaries:

    python3 -B tools/add_page_anchors.py --write
    python3 -B tools/build_articles.py --write
    python3 -B tools/build_indexes.py --write
