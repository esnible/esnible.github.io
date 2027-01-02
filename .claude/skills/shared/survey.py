#!/usr/bin/env python3
"""Count what each screen has to say about each file, once, and keep it.

Running a screen is not free: `detect_figures` rasterises every page,
`detect_tables` every page again, `detect_headings` once more to probe for
underlines. Running all of them over a file to discover that three have
nothing to say is the wrong way round -- on seven newsletters measured,
`detect_tables` found nothing in any of them, because bordered grids are a
journal's habit.

So the counting happens once, across the corpus, and the answer is kept in a
table. Picking the next file is then a `sort` of that table rather than
twenty minutes of rendering, and working a file means running only the
screens the table says have something on it.

    survey.py run --all                  # fill in what is missing, resumably
    survey.py run ONS_181 --refresh      # re-measure one file
    survey.py show --screen figures      # the worklist for one screen
    survey.py show --file ONS_181        # outstanding on one file, in the
                                         #   order the skills go in
    survey.py show --stale               # rows their file, or something
                                         #   their screen reads, has outrun
    survey.py run --stale                # re-measure just those rows
    survey.py show --unmeasured          # file/screen pairs with no row
    survey.py triage                     # where the next page read pays best
    survey.py triage --scans             # ... among scanned paper only
    survey.py triage --scans --dpi-max 150
                                         # ... among the low-resolution scans,
                                         #   where only an eye settles anything
    survey.py triage --file ONS_181      # the same file view, read out loud
    survey.py sources --all              # classify every PDF: scan, digital
                                         #   or plate-only. Minutes, once.

The table is `docs/screens.tsv`: one row per file and screen, with the count
a render has to settle, the count a batch can write by itself, the count
already settled in `docs/exceptions.tsv` or by an in-file marker, and the date
it was measured. A screen's findings move when a file is repaired, so a row
is only as true as its date -- `--refresh` after working a file.

Read the two counts apart. `render` is the budget: a page crop and somebody's
eyes. `batch` is nearly free, and the corpus-wide ratio of the two is lopsided
enough that a file whose work is mostly `batch` is worth taking first whatever
its total -- `triage` reports both and the column is what to read, not this
line.

The `batch` side used to be `sections` and almost nothing else, which was the
standing argument for registering a screen: that row had no place here at all
until one was added, and so appeared in no worklist. #476 made the same point
twice over. It registered three more rows that carry a `batch` column --
`severed`, `italics`, and `sections`' own sibling `wordless` (which carries
none, and says so) -- and one of them is now the largest batch column in the
table. Every one of those findings existed before, written by a screen nobody
had a row for.

A row is written only where a screen actually measured something. A screen
that cannot reach its inputs -- no scan under `ONS_ARCHIVE_DIR`, no second
encoding under `ONS_SECOND_DIR` -- exits 2, and this leaves whatever row was
there alone rather than overwriting it. So `0` in this table means "measured,
nothing found", and **no row means nobody asked**; `show --unmeasured` is how
to read the second. It cost a bug to learn the difference: before #300 the
four screens that open a PDF reported a missing archive by writing nothing to
stdout, which counts as zero findings, so a run without `ONS_ARCHIVE_DIR` set
stamped `0` and the day's date across `headings`, `tables`, `figures` and
`lists` for every file it touched. 260 of 265 files read clean on all four.
ONS_183's four fresh zeroes were hiding 44, 18, 17 and 8.

Which is easy to forget, and the table does not say so on its face. `--stale`
compares each row's date against the newest commit touching that file, so the
rows nobody refreshed can be found without re-measuring anything: at the time
of writing, 129 of 264 files had been edited since they were last measured.
ONS_162's row still read `punctuation 195` three weeks after the punctuation
had been fixed; the true count was 19. Git metadata is free, and re-measuring
to discover the same thing would cost the hours `--stale` exists to save.

A count is worth what neither the file **nor the screen's other inputs** have
done since, and `--stale` reads both. A word added to a project dictionary for
one file's pass changes what cspell knows for the whole corpus; a row added to
`docs/exceptions.tsv` retires findings everywhere it applies; an edit to a
screen's own source changes what it reports about every file. Until #365 none
of that could make a row stale, so most of the table had been measured
before the last edit to something it depends on, while `--stale` reported
only the one file whose Markdown had moved. The two kinds are told apart
wherever they are printed, because they are different claims: a file edit
means the text the screen read is gone, a shared-input edit means the same
text would be judged differently today.
"""
import argparse
import contextlib
import csv
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / ".claude" / "skills"
MD_DIR = ROOT / "jons"
TABLE = ROOT / "docs" / "screens.tsv"
PDF_DIR = Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
# The second OCR of the same scan, which `boundaries`, `words` and `script`
# are diffs against. This comment used to say 35 of 267 files had one and that
# most of those three screens' gaps were therefore permanent rather than a
# backlog. Both halves are now wrong: nearly every file has one, so a gap in
# those rows is a backlog until proved otherwise. `show --unmeasured` is what
# says which is which, and it reads the disk rather than this line. #362.
#
# Having one is not the same as its covering the file: see the `blind` column.
SECOND_DIR = Path(os.environ.get(
    "ONS_SECOND_DIR", "~/personal/ocr-junk")).expanduser()
NEEDS_SECOND = ("boundaries", "words", "script")
FIELDS = ("file", "screen", "rows", "batch", "excepted", "blind", "measured")

# Which files are scanned paper and which are the publisher's own PDF. Kept
# in a table for the same reason the screen counts are: measuring it opens
# every page of every PDF, which is a minute and a half, and `triage` has to
# stay instant. `docs/pdf-sources.md` is the prose; this is the data under it.
SOURCES = ROOT / "docs" / "pdf-sources.tsv"
SOURCE_FIELDS = ("file", "class", "pages", "scanned", "digital", "plate",
                 "dpi", "measured")
# Per page, not per file: text below the floor means there is no usable layer
# on that page, and an image over the cover floor means the page is a picture
# of paper. Both thresholds are `classify_source.py`'s, and that script now
# reads this table rather than keeping a second opinion.
TEXT_FLOOR = 200
IMAGE_FLOOR = 0.6
# At or under this many dpi, a screen that reads pixels is reading a page that
# may not hold the evidence, so its silence is weak -- `triage` says so beside
# the file and `--dpi-min` / `--dpi-max` select on it. The figure is where the
# distribution puts it rather than a judgement: among `class=scan` files the
# measured resolutions run 72, 77, 96, 144, 150 and then jump to 297, so any
# cut between 151 and 296 splits the same two populations, and 150 is the top
# of the low band that actually exists. Re-derive it from the column rather
# than trusting this line (`cut -f2,7 docs/pdf-sources.tsv | sort -u`): a
# rescan moves a file between the bands and nothing here would notice.
DPI_WEAK = 150

# Each screen: the command that writes `crop_sheets.py` rows for it, and the
# command (if any) that writes an `apply_edits.py` batch instead.
SCREENS = {
    "quotes": {
        "rows": ["fix-ocr/scripts/detect_quote_pairs.py", "rows", "@md"],
        "batch": ["fix-ocr/scripts/detect_quote_pairs.py", "ordinals", "@md"],
    },
    "headings": {
        "rows": ["restore-headings/scripts/detect_headings.py", "rows", "@stem"],
    },
    # restore-headings' *second* screen, and its own row because it is a
    # different question with different economics. `headings` above opens the
    # PDF and costs minutes a file; this one never opens it, works from a
    # closed vocabulary of the heads a newsletter and an article are built
    # from, and costs milliseconds -- so it is nearly free to keep current.
    #
    # It had no row until now, and nothing else counted it either: 518
    # findings that `fix` applies with no render at all were invisible to
    # `survey.py show` and to anything reading this table, with a prose total
    # in `docs/skill-list.md` as the only record. A screen nobody has a row
    # for is a screen nobody runs, which is the reason the two cheap
    # Markdown-only screens are measured here at all.
    #
    # The two columns carry the screen's own split, and it is the sharpest
    # case of that split in the table: `rows` is the `*-OPEN` tiers and the
    # bylines, where cutting may sever a sentence and the page has to say;
    # `batch` is a standing head set off in its own emphasis run, which needs
    # nobody. 160 against 518.
    "sections": {
        "rows": ["restore-headings/scripts/detect_section_heads.py",
                 "rows", "@stem"],
        "batch": ["restore-headings/scripts/detect_section_heads.py",
                  "fixable", "@stem"],
    },
    # The detector `clean-ocr-formatting`'s second artifact never had (#429):
    # a word the extractor broke around its own diacritic, `B ā k ū ya` for
    # `Bākūya`. It is in this table rather than left to cspell because cspell
    # is structurally blind to it -- a break one letter wide leaves no
    # misspelling to flag -- so without a row the damage is unmeasured, and
    # 4,540 occurrences of it reached the rendered corpus unseen.
    #
    # The split between the columns is `sections`', and sharper: `batch` is a
    # join the file's own PDF text layer confirms, which `fix` writes with no
    # render and no judgement; `rows` is the residue -- a break with no
    # witness, and the markup-adjacent class #429 holds back -- which costs a
    # page read each. On ONS_190 that is 392 against 111.
    #
    # Its pooled-text-layer witness reads every affected file's PDF, so the
    # corpus is an input of a kind. It is not declared, for the reason
    # `clusters` gives: a declaration that marks every row stale on every edit
    # to any file is a staleness signal nobody can act on.
    "splits": {
        "rows": ["clean-ocr-formatting/scripts/detect_split_words.py",
                 "rows", "@stem"],
        "batch": ["clean-ocr-formatting/scripts/detect_split_words.py",
                  "batch", "@stem"],
    },
    "tables": {
        "rows": ["detect-missing-tables/scripts/detect_tables.py", "rows", "@stem"],
    },
    "figures": {
        "rows": ["detect-missing-figures/scripts/detect_figures.py", "rows", "@stem"],
    },
    "lists": {
        "rows": ["restore-lists/scripts/detect_lists.py", "rows", "@stem"],
    },
    # Boundaries `pdfmd` lost between two blocks, found by diffing our encoding
    # against a second OCR of the same PDF. It measures nothing at all on a
    # file with no second encoding, and since #300 it says so with exit 2
    # rather than an empty stdout -- so a 0 in this row is a measurement, and
    # a file with no `<stem>.ou.md` has no row here at all. It used to be the
    # one screen whose 0 had to be read twice; `detect_lost_boundaries.py scan
    # <STEM>` no longer has to be consulted to find out which it was.
    "boundaries": {
        "rows": ["clean-ocr-formatting/scripts/detect_lost_boundaries.py",
                 "rows", "@stem"],
    },
    # `boundaries`' mirror, and the reason it got a row (#476). That screen's
    # safety argument is that a boundary it inserts wrongly breaks a paragraph
    # in half -- "which is the defect `detect_severed_paragraphs.py` exists to
    # find, so a mistake here lands in another screen's lap rather than
    # disappearing". The lap was unread: this screen had no row, so nothing
    # counted it before a pass or after one. On ONS_167 all 35 `boundaries`
    # findings were applied and `severed` went 11 -> 13, two footnote entries
    # cut through a scholar's name, with every row in this table clean.
    #
    # Unlike `boundaries` it needs no second encoding and opens no PDF: the
    # evidence is the line above the break, so every file in the corpus can
    # have a row. The split is the one `fix` already makes -- `batch` is what
    # it writes unasked (a function-word tail, a hyphen cut, a bracket left
    # open), `rows` what it refuses and sends to the page: the OCR'd dash that
    # renders as a bullet, the capitalised continuation, the margin evidence.
    "severed": {
        "rows": ["clean-ocr-formatting/scripts/detect_severed_paragraphs.py",
                 "rows", "@stem"],
        "batch": ["clean-ocr-formatting/scripts/detect_severed_paragraphs.py",
                  "batch", "@stem"],
    },
    # restore-italics' only screen, and the whole skill's worklist (#476).
    # `batch` is `MISSING`, the one verdict `fix` writes; `rows` is the rest of
    # the actionable ones, which the skill's verdict table calls "for a human
    # with the page open". `PRESENT` and `NOISE` are in neither column: there
    # is nothing to do about either.
    #
    # Read the `batch` column here more carefully than the others. It means
    # "needs nobody", on the premise that the PDF's font layer is evidence
    # about what was italic -- and #477 measured that premise failing on short
    # runs: judged by ink alone, 10 of 14 one-to-four-character bold runs on
    # ONS_167 were wrong in the layer, 4 of them invented outright. That was
    # bold rather than italic and a different writer, so nothing here is
    # narrowed on its account yet; when #477 settles which runs the layer
    # speaks for, this column is what it narrows.
    #
    # This row is now the worklist alone -- `LOST`, `PARTIAL`, `UNSAFE`,
    # `OVERLONG`, asked for by name with `--only WORKLIST`. It used to be
    # those four plus `AMBIGUOUS`, which is three quarters of the population
    # and is now `italics-ambiguous` below (#479). The caveat that stood here
    # until the split -- "read a high render count as mostly unmatched spans,
    # not as work waiting" -- is retired by it: what this column counts is
    # work waiting, and it reaches zero on a finished file.
    #
    # It reports no `blind` share and should: a page the layer tagged italic
    # end to end is dropped whole, above `--italic-noise`, and this row then
    # says nothing about that page rather than saying it is clean. `scan`
    # prints the dropped count; nothing carries it into the table. That is the
    # `0`-means-two-things problem the `blind` column exists for (#362), left
    # open here because fixing it means changing what `run_file` returns. It
    # is true of `italics-ambiguous` too, and for the same reason.
    "italics": {
        "rows": ["restore-italics/scripts/detect_italics.py",
                 "rows", "@stem", "--only", "WORKLIST"],
        "batch": ["restore-italics/scripts/detect_italics.py",
                  "batch", "@stem"],
    },
    # And this one is the backlog, on `marker-pages`/`marker-mismatch`'s model:
    # `AMBIGUOUS`, the layer having an italic run and the matcher being unable
    # to say which Markdown line carries it, because it matches text and never
    # position -- `pdfmd` computes each line's geometry, uses it to sort, and
    # throws it away (#449).
    #
    # Separate because the two numbers cannot be read together. A file that
    # has been worked end to end still reports dozens here, so pooled they
    # held the worklist off zero and `triage`'s value-per-page ranking read a
    # matcher's shrug as work. #479 measured what the one available lever does
    # about it: `--pair-repeats` resolves 16.3% of the population, 86% of that
    # into `PRESENT` -- emphasis the Markdown already carried, where retiring
    # the finding writes nothing. The verdict is assigned for three reasons (a
    # rival line within `margin`, a best line repeating the run's own anchor
    # words, two runs colliding on one span) and the flag reaches only the
    # first, so no setting of it empties this row. The per-line geometry of
    # #449/#450 is what removes the class.
    #
    # No `batch`, and it could not have one: the finding is the matcher
    # declining to choose, so there is nothing for `fix` to write. The
    # `MISSING` batch stays on `italics`, where `fix` already writes it.
    "italics-ambiguous": {
        "rows": ["restore-italics/scripts/detect_italics.py",
                 "rows", "@stem", "--only", "AMBIGUOUS"],
    },
    # restore-headings' third screen: not what became of a line the scan set
    # apart, but which `#` headings have no word in them at all -- a vertical
    # column header read one glyph at a time, a ruled grid arriving a cell at a
    # time, a plate's labels. It was deliberately unregistered until #476, on
    # the rule that a screen earns a row once its verdicts have been settled on
    # real files; #416's census settled them, and both of its gates were earned
    # by a page read that retired every false positive.
    #
    # The count is **runs, not lines**: one destroyed grid emits a heading per
    # cell, and a reader who opens that page settles the whole run at once. No
    # `batch` -- the screen says a heading has no word in it and has no opinion
    # about what the page has there, so every finding wants the page.
    "wordless": {
        "rows": ["restore-headings/scripts/detect_wordless_heads.py",
                 "rows", "@stem"],
    },
    # A page scanned flipped, which the OCR read left to right in the right
    # word order with every word's glyphs reversed: `dehsilbup` for
    # `published`. It earns a row for the reason the screen was written
    # (#476) -- the damage is invisible to every other screen here. The letter
    # screens see unknown tokens, correctly judge them unguessable, and report
    # residual garble; ONS_100 went through a whole pass that way and stayed
    # broken. No `batch`: the decode is mechanical, but which run on the page
    # it belongs to, and whether `pdfmd` dropped a clause while it was there,
    # are not.
    #
    # The first fill of this row found nothing outstanding anywhere in the
    # corpus -- the repairs the screen was written for were all made and all
    # held. So it is a guard rather than a backlog, and that is worth a row
    # exactly because the alternative is what it was before: a screen whose
    # silence nobody had ever recorded, so that "clean" and "never asked"
    # looked the same on every file.
    "mirrored": {
        "rows": ["fix-ocr/scripts/detect_mirrored_text.py", "rows", "@stem"],
    },
    # The other screen that needs a second encoding, and like `boundaries` it
    # now exits 2 without one rather than printing nothing, so its 0 means
    # "clean" and nothing else. Its own row rather than part of `glyphs`
    # because the oracle is different: `glyphs` is the Markdown judged against
    # a dictionary, this is the Markdown judged against a second pass over the
    # same pixels.
    "words": {
        "rows": ["fix-ocr/scripts/detect_word_disagreements.py",
                 "rows", "@stem"],
    },
    # The other way to read a spelling checker's unknown list, and the one
    # that needs no oracle beyond the corpus itself. Every other word row here
    # looks a token *up*; this one scores the token's rarest letter cluster
    # against a profile of the vocabulary the word lists already vouch for, so
    # it can speak for the tokens nobody has dictionaried -- a scholar's name,
    # a place name, a romanised title -- which is most of what an unknown list
    # holds. Markdown-only, no second encoding, a tenth of a second a file,
    # and it never exits 2 for want of an oracle: every file in the corpus has
    # a row.
    #
    # The row is the `ZERO` tiers alone -- a cluster the accepted vocabulary
    # never produces. `RARE` is several times the size and its threshold is a
    # judgement call, so it stays behind `--rare` with no row: a number in this
    # table whose threshold is unsettled invites a re-measurement that moves
    # it for no reason anybody can act on.
    #
    # Two things to know about the `blind` column on this row. Its denominator
    # is the **file's unknown occurrences**, not its tokens, because the
    # unknown list is what this screen screens; counting every token would
    # park a constant forty-odd per cent there (the short function words no
    # spellchecker looked at either). And `triage`'s loud blind flag reads the
    # `words` row only, which is deliberate while the two denominators differ.
    #
    # What `READS` cannot declare for this screen: its profile is built from
    # the whole corpus, so a repair in *another* file moves this count a
    # little. Declaring `jons` as an input would mark every row here stale on
    # every edit anywhere, which is a signal nobody can act on. The answer is
    # that curing the staleness is cheap -- the whole corpus re-measures in
    # well under a minute -- and that the screen refreshes its own profile
    # when the corpus or the word lists move.
    # `fix-ocr`'s by-eye letter screen, and the only row here whose findings
    # are read off the scan's own pixels rather than off the Markdown. It cuts
    # each suspect word out of the page image with a word of context either
    # side and packs the tiles onto a sheet, so a whole file is two or three
    # thousand image tokens instead of a render a word.
    #
    # No `batch`. Every other screen's batch is a repair nobody has to look
    # at; here looking *is* the measurement, and there is nothing to apply
    # until a reader has answered the tiles.
    #
    # **The row records the default round, on every file, with no flags.** The
    # screen has a second round -- `--agreed --only-spell`, which on a file
    # whose text layer was reused is where nearly all of its findings are --
    # and on some files that round tiles twenty times what the default does.
    # Recording whichever round suits each file would be the wrong trade three
    # ways: `rows` would not mean the same thing on two files, so the column
    # could not be compared or summed; the `blind` share is exactly what says
    # a file wants the second round, and measuring the second round would hide
    # that by reporting a covered file; and a row has to be reproducible by
    # `survey.py measure <STEM> tiles`, which takes no per-file flags and has
    # nowhere to keep them. So the row is the default round's, the blind share
    # names the files it was the wrong round for, and `BLIND_SAID` prints the
    # command that reaches them.
    "tiles": {
        "rows": ["fix-ocr/scripts/garble_tiles.py", "rows", "@stem"],
    },
    "clusters": {
        "rows": ["fix-ocr/scripts/detect_rare_clusters.py", "rows", "@stem"],
    },
    # The confusion matrix's worklist (#391): a candidate repair drawn from
    # `fix-ocr/confusions.tsv` and scored against the corpus lexicon, so the
    # eye reads a proposal instead of a token. Markdown-only and cheap (0.2s a
    # file on a warm cache), but its counts are corpus-wide: a candidate is
    # only offered where the corpus attests it, so `READS` declares the shared
    # table and the word lists, and the aggregate is cached under the corpus
    # hash the way `clusters` caches its profile. No `batch`: the finding is a
    # proposal, and `edits` only turns an adjudicated TSV into an apply batch.
    "proposals": {
        "rows": ["fix-ocr/scripts/propose_confusions.py", "rows", "@stem"],
    },
    # Two more Markdown-only screens -- `sections` above is the third. They
    # need no render, so they cost milliseconds against the minutes the
    # rasterising five spend -- but they are measured here all the same,
    # because a screen nobody has a row for is a screen nobody runs. Both
    # report candidates for the rendering tools and write nothing themselves.
    "punctuation": {
        "rows": ["fix-ocr/scripts/detect_dropped_punct.py", "rows", "@md"],
    },
    "markers": {
        "rows": ["fix-ocr/scripts/detect_marker_noise.py", "rows", "@md"],
    },
    # The decimal points an extraction ate out of a measurement -- `weighed 2
    # 52 grams`, `weigh 9 2, 9 3 and 10 2 g` (#478, the corpus-wide form of
    # #276). Its own row and not a tier of `punctuation`, because the two have
    # different oracles and that is the whole of the defect: `punctuation` is
    # about the sentence periods the same pages lost, and the tool behind it
    # aligns our Markdown against the PDF's text layer -- which on these pages
    # has lost the decimal points too and reads `2 52 grams` itself. A screen
    # whose oracle agrees with the damage cannot be the screen that measures
    # it.
    #
    # Nothing else counted this either. cspell does not tokenise numbers, so
    # `words`, `clusters` and `proposals` are structurally blind, and the
    # damage is in-line, so no structural row sees it.
    #
    # **No `batch`, and the reason is a Hard constraint rather than a
    # threshold.** fix-ocr's third constraint adds, changes or removes a mark
    # only with the page image as evidence, and a sibling measurement six
    # pages away is context; `punctuation` emits no batch for the same reason.
    # The convenience that was on offer is also smaller than it looks: a
    # sibling carrying both the point and a unit covers 130 of the 1,180
    # sites, and the mark between the digits of a weight is not invariably a
    # point in a corpus with European contributors -- an eaten decimal comma
    # leaves this shape exactly.
    #
    # Markdown-only: no render, no second encoding, seconds corpus-wide. Every
    # file can have a row and it never exits 2 for want of an oracle.
    "decimals": {
        "rows": ["fix-ocr/scripts/detect_eaten_decimals.py", "rows", "@stem"],
    },
    # The skips keep this row measuring what it has always measured. All
    # three skipped labels are in the screen's default gate, and this row runs
    # with no `--only`, so without the skips it silently absorbs each new tier
    # -- the exact failure the separate rows exist to prevent, and it did
    # happen once, to VOWEL, before the first skip was added. **A label added
    # to that gate needs its skip here in the same commit**, and
    # `tools/test_elision_capitals.py` now fails if one does not.
    "glyphs": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--skip", "VOWEL", "--skip", "ELISION", "--skip", "ALLCAPS"],
    },
    # Its own row rather than part of `glyphs`, and not for `variants`'
    # reason -- this one does reach zero. It is separate so the two rules can
    # be measured against each other: folded into `glyphs`, a narrow new tier
    # would move a row that already counts orders of magnitude more, and
    # neither its precision nor its exhaustion would ever be visible (#413).
    "vowels": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "VOWEL"],
    },
    # The third row off the same screen, and separate for `vowels`' reason
    # rather than `variants`': it reaches zero, and it is small enough that
    # folded into `glyphs` it would be invisible from the first day. #413
    # asks for a row per damage class so that two populations never share a
    # number, because once they do neither can be measured against the other.
    "elisions": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "ELISION"],
    },
    # The fourth row off the same screen. It is the one of them whose
    # precision is not near-total, which is exactly why it may not share
    # `glyphs`' number: a tier that reports a Greek legend among its plate
    # numbers has to be visible enough to be argued with (#413).
    "allcaps": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "ALLCAPS"],
    },
    # The fifth, and the only one of them that is a worklist rather than a
    # defect list. It is `vowels`' own shape where the corpus attests no
    # reading, so there is nothing to propose and **every hit needs a page**.
    # Off by default for `variants`' reason: a population retired one render
    # at a time would mean no file ever screened clean. Its `rows` output is
    # already `crop_sheets.py`'s input shape, so a file's worth settles on
    # two or three sheets rather than a render apiece (#413).
    "opaque": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "OPAQUE"],
    },
    # Its own row rather than part of `glyphs`, because the two mean different
    # things: `glyphs` reaches zero on a finished file, and this is a standing
    # backlog of one name spelled two ways across 138 files.
    "variants": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "VARIANT"],
    },
    # transcribe-foreign-script's two span verdicts: a legend pdfmd read as
    # Latin and printed inside a paragraph, where the screen's older LATIN and
    # CARET tests measure the whole line and are structurally blind. Only
    # these two are measured here. RAW and COMMENT are already in that
    # screen's own exit status, and LATIN and CARET have had their passes;
    # what had nobody counting it is the span population.
    #
    # Two rows, not one, and #300 is why. They are a single `rows` command
    # with two oracles behind it: INLINE reads our own Markdown and can be
    # measured on every file, SCRIPT needs a second encoding and not every
    # file has one. Counted together, a file with no `<stem>.ou.md` yielded
    # a number that was right about INLINE and silent about SCRIPT -- the same
    # partial count dressed as a total that this whole issue is about, and the
    # reason exit 2 could not simply be bolted onto the joint command: 14
    # files carry real INLINE findings with no second encoding to be had, 34
    # of them on ONS_Supplement_197 alone, and they would have gone from
    # half-counted to uncounted.
    # `detect_script_garble.py`'s own worklist -- RAW, COMMENT and UNCHECKED,
    # the three verdicts in its exit status. It went unrowed until the exit
    # status was taken for enough, and it is not: one boolean per file says
    # whether a file has script work and never how much, while this table is
    # what a pass sorts to choose the file. `ONS_222` showed the size of the
    # gap -- four rows totalling 217 findings here, 176 raw runs there, and
    # the footer below telling the reader to do script work next. 2,654
    # findings in 125 files, counted nowhere. Same shape as `sections` (#299)
    # and cheap for the same reason: no render, no second encoding, fifteen
    # seconds corpus-wide. Marker-settled findings come back as `excepted`,
    # the way the two heading screens report theirs.
    "legends": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "LEGENDS"],
    },
    "inline": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "INLINE"],
    },
    # The same screen's seventh verdict, and the one defect on that page that
    # every other verdict misses at once: Greek capitals pdfmd read as their
    # Latin lookalikes, which come out *pronounceable* and so look like clean
    # English to a codepoint test, a noise-density test and an anchor test
    # alike. #294 part 1 reached it in the 55 files with a second encoding by
    # widening `SCRIPT_BLOCKS`; this row is part 2, the same defect in the
    # 211 files with nothing to compare against. Like `inline` it reads our own
    # Markdown, so it is measurable on every file and never exits 2 -- the
    # reason it is a row beside `script` rather than inside it.
    "greek": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "GREEK"],
    },
    # The one row here whose oracle is the source PDF's *fonts*. Every other
    # script verdict reads our Markdown and decides from its shape; CODES asks
    # which spans are set in a broken display font and reports the tokens of
    # one still standing in our text. That is what reached `##?p\\pm` on
    # ONS_233 -- no Arabic codepoint in it, one token on a line of its own, so
    # RAW, LATIN, CARET, INLINE, GREEK and SCRIPT were blind to it at once
    # (#434).
    #
    # It exits 2 on a PDF that sets no such font, and that is most of the
    # corpus: 16 files of 267 are reachable at all. A missing `codes` row is
    # therefore usually permanent, like `script` on a file with no second
    # encoding -- but it is not in NEEDS_SECOND, because what it lacks is a
    # font and not an `.ou.md`, and `show --unmeasured` must not conflate the
    # two. Re-running the screen is what tells them apart; it says which.
    #
    # Minutes, not seconds: it opens every page of every PDF. That is why it
    # is a row and not part of the `screen` subcommand.
    "codes": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "CODES"],
    },
    # The third screen needing a second encoding, with `boundaries` and
    # `words`, and like them it exits 2 without one.
    "script": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "SCRIPT"],
    },
    # `check-markers`, which until now was the one screen in the repo with no
    # row at all: 2,794 `page=` markers across 145 files, counted nowhere.
    # That is how #307 happened -- 344 markers naming the wrong page, 39 of
    # them past the last page of their own PDF, while every row here read
    # clean. `detect_section_heads.py`'s `sections` row said it first and this
    # is the second case of the same sentence: a screen nobody has a row for
    # is a screen nobody runs.
    #
    # Two rows, on `glyphs`/`variants`' model. This one is a worklist and
    # reaches zero on a finished file; every verdict in it -- OFF-BY-1,
    # DISPUTED, UNWITNESSED, RANGE -- is one a render settles.
    "marker-pages": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "MARKER-PAGES"],
    },
    # And this one is the backlog: 307 markers whose page the word score puts
    # nowhere near the top, which #307 scoped out as "a different and larger
    # defect". Separate because a file with one of these is not a file with
    # work ready to do, and because 239 of the 307 sit inside their own
    # `page-start` window -- the second witness keeps them, and whether that
    # makes them findings at all is unmeasured (#331).
    "marker-mismatch": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "MARKER-MISMATCH"],
    },
    # The only row here whose findings were made *visible* by a repair rather
    # than found by a test. `clean-dictionary` retires a word-list entry that
    # was really a legend -- Greek capitals an extraction read as their Latin
    # lookalikes, written down as vocabulary by the pass that fixes letters --
    # and the occurrences it had been masking are still garble afterwards.
    # Merely visible garble, to a spelling checker nobody re-runs on a file
    # whose letter pass is long done.
    #
    # That is what this row is for, and it is `sections` (#299) one step
    # further on: there the work was invisible because no row counted it, here
    # it would be invisible because the only thing that knows about it is an
    # audit of the word lists, which nobody opens while working a file. #305's
    # pass retired 23 entries and left 32 occurrences in 11 files behind it,
    # each wanting a transcription or a `glyph-ok`, and `survey.py show --file
    # <STEM>` said nothing about any of them. A repair that creates work has
    # to put that work where the next pass will look.
    #
    # Markdown-only: no render, no second encoding, seconds corpus-wide. It
    # exits 2 where the verdict table or the word lists cannot be read, since
    # without them it cannot tell a retired entry from one that was never
    # there. A `split` entry's garble side is not counted -- those occurrences
    # stay masked on purpose and belong to `greek` and `script`, which read
    # shapes rather than looking words up.
    #
    # No `batch`, and four of the first 32 findings are the reason to say so
    # rather than leave it blank: they are symbol-encoded spans that decode by
    # a font table and need no page at all, so they look batchable. `batch` is
    # a fix the screen itself can apply, and this one is forbidden to write to
    # the corpus -- the repair is `transcribe-foreign-script`'s, under its own
    # markers. Cheap to read is not the same as safe to apply unread.
    "unmasked": {
        "rows": ["clean-dictionary/scripts/audit_caps_entries.py",
                 "rows", "@stem"],
    },
    # The one screen here that compares the two sides of a file. Every other
    # row reads the Markdown, or the scan's pixels, or a second OCR of the
    # same scan -- and a *deletion* is invisible from any one side alone: it
    # removes the Markdown trigger, it leaves the pixels alone, and the second
    # encoding has gaps of its own exactly where a passage went missing (the
    # `blind` column, #362 -- this comment used to say the encoding was "only
    # had for 35 files", a count long since overtaken and not the reason the
    # second encoding cannot answer this). This row is runs of the PDF's own
    # text layer that the Markdown's region for that page no longer holds
    # (#314).
    #
    # It needs the archive, so it exits 2 without one. It does not rasterise
    # anything -- the text layer is already there to be read -- so it costs
    # seconds a file rather than the minutes the five rendering screens spend,
    # and it is cheap to keep current.
    #
    # No `batch`, and it could never have one: the repair is a reading of the
    # page, written back under a `script-removed` marker with the rect the row
    # carries. What the row buys is the inventory, which was the expensive
    # half -- 1,025 runs in 183 files that nothing in this table counted.
    "eaten": {
        "rows": ["shared/detect_eaten_damage.py", "rows", "@stem"],
    },
}

# The screen-shaped scripts that have no row on purpose, and why. #476 found
# six scripts with no row; four of them are registered above and these are the
# two it left, written down rather than left to be re-derived -- and checked,
# by `tools/test_screen_registry.py`, which fails if a `detect_*.py` appears
# under any skill and is in neither this mapping nor `SCREENS`. That test is
# the durable half of #476: "a screen nobody has a row for is a screen nobody
# runs" was true three times over (`sections`, `marker-pages`, then these six)
# because nothing but a reader's memory was enforcing it.
#
# An entry here is a claim that the script has no worklist to contribute, not
# that nobody has got round to it. Registering the script is what retires the
# entry; the test refuses to let a path sit in both.
UNREGISTERED = {
    "fix-ocr/scripts/detect_presentation_forms.py":
        "scan/apply over Arabic presentation forms. `apply` is a "
        "normalisation, not a worklist: a row would count characters nobody "
        "has to decide anything about.",
    "fix-ocr/scripts/punct_candidates.py":
        "the `--apply` half of `punctuation`, which has a row already, and it "
        "needs the scan, tesseract and a page range. A row would count the "
        "same findings twice under two names, which is the one thing a table "
        "of counts must not do.",
}


# --------------------------------------------------------------------------
# What a count is worth: the inputs behind it
#
# `last_edited()` asks git when a file's Markdown last changed, and for a long
# time that was the whole of staleness. It is not. A screen compares the
# Markdown against something, and when the something moves the count moves
# with it while the file holds still -- a row whose inputs went out from under
# it, carrying an old count under a date that invites nobody to re-measure.
# #365 is where the size of that was measured, and it was most of the table.
#
# Three kinds of shared input, each invalidating in its own direction:
#
# * **The spelling oracle** -- `cspell.config.yaml` and the three project word
#   lists it loads. A word added for one file's pass is a word cspell knows
#   corpus-wide from then on, so every screen that asks it reports one finding
#   fewer wherever that word appears. This is how #365 surfaced: counts moved
#   with no edit to their Markdown, and the screen's previous revision
#   reported the same new numbers, so its code was not the cause.
# * **The verdict tables** -- `docs/exceptions.tsv`, and for `unmasked`
#   `docs/dictionary-entries.tsv`. A row added there retires findings, so a
#   count taken before it reads high; a row narrowed or removed leaves one
#   that reads low.
# * **The screen's own source**, which `script_inputs()` derives rather than
#   declares. restore-headings' SKILL.md had been carrying this case by hand:
#   a widened rule recovered heads on files nobody had edited, so those
#   `headings` rows were wrong and `show --stale` could not say so.
#
# What is deliberately *not* an input is this file. `run_screen()` does count
# the lines a screen prints, so an edit here can move a number -- but every
# row in the table would then be stale on every edit to the tool that reports
# staleness, which is a signal nobody can act on. A change to the *schema*
# already has its own answer in `load()`: a column a row predates reads as
# "nobody asked", not as a zero.
# --------------------------------------------------------------------------

# cspell reads the three word lists through its config, so an edit to either
# changes the same answers. Named together because no screen depends on one
# without the other.
CSPELL = ("cspell.config.yaml", "dictionaries")

# Only what a screen reads *when it measures*. Living in the same script is
# not enough: `detect_script_garble.py` shells out to cspell for `stoplist`
# and `spellcheck` and never for `rows`, so its `GREEK` verdict depends on the
# `GREEK_KNOWN` baked into its source rather than on the word lists that
# generated it -- a dictionary edit does not move that row, and a regeneration
# does. `variants` is the same distinction one flag down: `--only VARIANT`
# leaves out `PUNCT`, which is the one label of `glyphs` that asks cspell.
READS = {
    "glyphs":   CSPELL + ("docs/exceptions.tsv",),
    "clusters": CSPELL + ("docs/exceptions.tsv",),
    # The matrix is data, not an import, so `script_inputs()` cannot find it:
    # a row added there changes every file's proposals without touching this
    # screen's source. The corpus itself is not declared for the reason
    # `clusters` gives -- every edit anywhere would mark every row stale.
    # `pdf-sources.tsv` says which files are born-digital, and on those the
    # publisher's text layer settles a finding before it is offered.
    "proposals": CSPELL + ("docs/exceptions.tsv",
                           ".claude/skills/fix-ocr/confusions.tsv",
                           "docs/pdf-sources.tsv"),
    "words":    CSPELL + ("docs/exceptions.tsv",),
    # The source table decides one of this screen's verdicts: a diacritic the
    # text layer also sets alone is the publisher's own spacing on a digital
    # file, and two OCRs making the same mistake on a scan. Reclassify a file
    # and findings move between WORD and UNCONFIRMED.
    "splits":   ("docs/pdf-sources.tsv",),
    # No cspell: `--only VOWEL` leaves out `PUNCT`, the one label of this
    # screen that asks the oracle. The corpus is this row's other input and is
    # deliberately absent, for `clusters`' reason -- declaring it would mark
    # every row stale on any edit anywhere. The lexicon cache carries the
    # corpus hash instead, so a stale lexicon is rebuilt rather than believed.
    "vowels":   ("docs/exceptions.tsv",),
    # No cspell and no corpus either: `--only ELISION` asks nothing outside
    # the file it is reading. The shape is the whole oracle.
    "elisions": ("docs/exceptions.tsv",),
    # The same, and for the same reason: a Roman numeral is well formed or it
    # is not, and no corpus has to be consulted to say which.
    "allcaps":  ("docs/exceptions.tsv",),
    # The corpus is this row's other input, as it is `vowels`', and is left
    # undeclared for the same reason -- declaring it would mark every row
    # stale on any edit anywhere, and the lexicon cache carries the corpus
    # hash instead.
    "opaque":   ("docs/exceptions.tsv",),
    "variants": ("docs/exceptions.tsv",),
    "headings": ("docs/exceptions.tsv",),
    "sections": ("docs/exceptions.tsv",),
    "eaten":    ("docs/exceptions.tsv",),
    # No cspell: numbers are what this screen reads and no spelling oracle
    # has an opinion about them. The verdict table is its only shared input.
    "decimals": ("docs/exceptions.tsv",),
    "unmasked": ("dictionaries", "docs/dictionary-entries.tsv"),
    # The word lists, because a tile is a cspell hit or an OCR disagreement
    # and an edit to either list moves the first; and the source table,
    # because `classify_source.py` reads it to decide whether to tile the file
    # at all -- reclassify a file and this row goes from a count to a decline
    # or back. The first screen here to depend on that table.
    "tiles":    CSPELL + ("docs/pdf-sources.tsv", "docs/exceptions.tsv"),
    # #521 gave the last of the screens that could not record a verdict one.
    # Each reads `docs/exceptions.tsv` now, so a row added there moves these
    # counts with the Markdown untouched -- which is the whole of what this
    # map exists to catch. `italics` and `italics-ambiguous` are one script
    # and two namespaces; both read the table, so both are declared.
    "severed":  ("docs/exceptions.tsv",),
    "italics":  ("docs/exceptions.tsv",),
    "italics-ambiguous": ("docs/exceptions.tsv",),
    "figures":  ("docs/exceptions.tsv",),
    "quotes":   ("docs/exceptions.tsv",),
    "mirrored": ("docs/exceptions.tsv",),
    # No cspell here either: the shape of a capital butted against a lowercase
    # word is the whole oracle, as it is for `elisions`.
    "punctuation": ("docs/exceptions.tsv",),
}
_INPUTS = {}


def script_inputs(name):
    """Repo-relative paths whose edit can change what screen `name` counts.

    The screen's own source and the repo-local modules it imports, read out of
    the imports rather than declared: a declaration drifts the moment a screen
    grows a dependency, and the drift is invisible -- the row stays fresh and
    the count is wrong. Then whatever `READS` says that screen consults.
    """
    if name in _INPUTS:
        return _INPUTS[name]
    spec = SCREENS[name]
    queue = [SKILLS / cmd[0]
             for cmd in (spec.get("rows"), spec.get("batch")) if cmd]
    me, seen = Path(__file__).resolve(), []
    while queue:
        path = queue.pop()
        rel = path.relative_to(ROOT).as_posix()
        # This file is not one of a screen's inputs: see the section above.
        if rel in seen or path == me or not path.exists():
            continue
        seen.append(rel)
        src = path.read_text(encoding="utf-8", errors="replace")
        for mod in sorted(set(re.findall(
                r"^\s*(?:import|from)\s+([A-Za-z_]\w*)", src, re.M))):
            # A screen's modules sit beside it or in shared/; anything else
            # that matches is the standard library and has no path here.
            for folder in (path.parent, SKILLS / "shared"):
                if (folder / f"{mod}.py").exists():
                    queue.append(folder / f"{mod}.py")
    _INPUTS[name] = tuple(sorted(seen)) + READS.get(name, ())
    return _INPUTS[name]


def git_dates(paths):
    """{path: the newest commit date touching it}, in one `git log`.

    One call, for `last_edited()`'s reason: twenty-odd screens over a handful
    of shared files is still dozens of calls, paid on every read of the table.
    A path git has never seen gets no entry rather than an old date -- an
    untracked word list has no date to be newer than anything, and must not
    read as 1970.
    """
    paths = sorted(set(paths))
    if not paths:
        return {}
    out = subprocess.run(
        ["git", "log", "--name-only", "--format=%cs", "--", *paths],
        cwd=ROOT, capture_output=True, text=True).stdout
    newest, date = {}, None
    for line in (l.strip() for l in out.splitlines()):
        if len(line) == 10 and line[:2] == "20" and line[4] == "-":
            date = line
        elif line:
            for p in paths:
                # A declared path may be a directory (`dictionaries`), so the
                # file git names is matched by prefix as well as outright.
                if line == p or line.startswith(p.rstrip("/") + "/"):
                    newest.setdefault(p, date)   # newest-first: first wins
    return newest


def input_edited():
    """{screen: (path, date)}: the newest edit to anything a screen reads
    besides the Markdown, and which of its inputs that was."""
    per = {name: script_inputs(name) for name in SCREENS}
    dates = git_dates([p for paths in per.values() for p in paths])
    out = {}
    for name, paths in per.items():
        dated = [(dates[p], p) for p in paths if p in dates]
        if dated:
            date, path = max(dated)
            out[name] = (path, date)
    return out


def staleness(table):
    """{(file, screen): (kind, path, date)} for every row an edit has outrun.

    Two kinds, and they make different claims:

    * **`file`** -- `jons/<STEM>.md` was edited after the row was measured.
      The text the screen read is gone, so the count could be anything in
      either direction, a `0` included: a file is as likely to have acquired
      findings as to have lost them.
    * **`input`** -- the Markdown held still and something else the screen
      reads moved (the section above `READS` says which things, and why each
      one moves a count). The text is the same; what has changed is how it
      would be judged differently today, so the count is wrong by
      whatever that change was worth -- a finding or two apiece in the
      rows that surfaced #365, where the arithmetic is.

    A row outrun by both is reported as `file`: it is the stronger claim, and
    the re-measure that answers it is the same either way.
    """
    edited, inputs = last_edited(), input_edited()
    marks = {}
    for (f, sc), row in table.items():
        when = row["measured"]
        if edited.get(f, "") > when:
            marks[(f, sc)] = ("file", f"{MD_DIR.name}/{f}.md", edited[f])
            continue
        path, date = inputs.get(sc, (None, ""))
        if date > when:
            marks[(f, sc)] = ("input", path, date)
    return marks


# `# excepted N <stem>`: a screen saying how many of its findings carry a
# verdict already settled in `docs/exceptions.tsv`. Those findings are kept out
# of the worklist -- an exception that still bought a page crop would buy
# nothing -- but the number is not allowed to go missing with them, which is
# what the `excepted` column is for. A count that quietly dropped by 71 would
# be indistinguishable from 71 repairs.
EXCEPTED_RE = re.compile(r"^#\s*excepted\s+(\d+)\b")
# The same channel carrying the other thing a count cannot say for itself: how
# much of the file the screen's oracle was never in a position to speak for.
# `excepted` above distinguishes a count that fell from a count that was
# settled; this distinguishes a `0` that means clean from a `0` that means
# nobody could look. `words` and `clusters` report it; a screen that says
# nothing leaves the column empty rather than writing 0 -- the whole point is
# that an unasked question and a measured zero are different things. #362.
#
# **The denominator is the screen's own subject, not always the file's
# tokens.** `words` measures over our tokens, because a second encoding is in
# a position to speak for every one of them. `clusters` measures over the
# file's spellchecker unknowns, because the unknown list is the whole of what
# it screens -- over tokens it would report a constant forty-odd per cent
# everywhere, which distinguishes nothing. So the column compares within a
# screen's rows and not across two screens', and `triage`'s loud flag below
# reads the `words` row alone.
BLIND_RE = re.compile(r"^#\s*blind\s+(\d+)\s+of\s+(\d+)\b")
# The share at which `triage` says so beside a ranked file. Set from the
# measured spread rather than picked: dropping it to 5% roughly triples the
# files named, and raising it to 15% cuts them to a handful, so 10% is where
# the list stays short enough to read and long enough to be worth printing.
# Re-derive it from the column rather than trusting this line -- the spread
# moves whenever a second encoding is rebuilt.
BLIND_LOUD = 0.10


def run_screen(spec, stem):
    """(lines, excepted, None, blind), or (None, 0, why, None) when nothing was
    measured. `blind` is `(unscreened, total)` from a screen that reports its
    own coverage, and None from one that does not.

    The three exit codes a screen may hand back, and why the third one has to
    exist. `0` and `1` are both measurements: a screen exits 1 when it *has*
    findings, so 1 cannot mean failure. `2` is a screen saying it could not
    reach its inputs -- no scan under `ONS_ARCHIVE_DIR`, no second encoding
    under `ONS_SECOND_DIR`, no Markdown where the stem said.

    Until #300 there was no such code, and the four screens that open a PDF
    reported a missing archive by writing nothing to stdout. A stdout line
    count of 0 is what a clean file looks like, so the row went into the table
    as `0` with the day's date on it -- and a current date invites nobody to
    re-measure. 260 of 265 files read clean on all four rendering screens that
    way; ONS_183 alone was hiding 1145 findings behind four fresh zeroes.
    """
    cmd = [sys.executable, "-I", str(SKILLS / spec[0]), spec[1]]
    cmd.append(str(MD_DIR / f"{stem}.md") if spec[2] == "@md" else stem)
    cmd.extend(spec[3:])          # a screen may need flags, e.g. --only VARIANT
    try:
        # `cwd=ROOT`, because a screen's bare-stem argument is resolved against
        # the current directory: `detect_tables.py` and `detect_script_garble.py`
        # have always done that, and #279 put `restore-headings`' two screens
        # and `restore-italics` on the same rule. A survey run from anywhere
        # but the repo root would otherwise have measured nothing for them and
        # reported it as a measurement failure.
        out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                             timeout=900)
    except subprocess.TimeoutExpired:
        return None, 0, "timed out after 900s", None
    if out.returncode != 0 and out.returncode != 1:
        # Whatever the code, the run measured nothing, and the screen's own
        # last word on stderr is the only thing that says what it wanted.
        tail = [l for l in (out.stderr or "").splitlines() if l.strip()]
        why = tail[-1].strip().lstrip("# ") if tail else "no reason given"
        return None, 0, (why if out.returncode == 2
                         else f"exit {out.returncode}: {why}"), None
    lines, excepted, blind = [], 0, None
    for l in out.stdout.splitlines():
        if not l.strip():
            continue
        if l.startswith("#"):
            m = EXCEPTED_RE.match(l)
            if m:
                excepted += int(m.group(1))
            m = BLIND_RE.match(l)
            if m:
                blind = (int(m.group(1)), int(m.group(2)))
            continue
        lines.append(l)
    return lines, excepted, None, blind


def measure(stem, screens):
    for name in screens:
        spec = SCREENS[name]
        rows, excepted, why, blind = run_screen(spec["rows"], stem)
        if rows is None:
            # No row is written, and any row already there keeps its old count
            # and its old date. That is the point: a stale row invites a
            # re-measure, and the zero this used to write did the opposite.
            print(f"  {stem} {name}: not measured -- {why}"
                  f" (row left as it was)", file=sys.stderr)
            continue
        batch = 0
        if "batch" in spec:
            # The batch run's own `# excepted n` is added to the same column,
            # not dropped (#521). Until that issue no screen's batch half had
            # exceptions to report, so discarding it lost nothing; now three
            # do, and a finding excepted there would fall out of `batch` and
            # out of `excepted` both -- a count lowered silently, which is the
            # one thing this column exists to prevent.
            #
            # It cannot double count. Where a screen drives both columns it
            # reports each half's exceptions against that half alone and the
            # halves are disjoint by construction: `severed` splits on its fix
            # rules, `italics` on WORKLIST against FIXABLE, `quotes` on the
            # worklist findings against the ordinals. A screen that printed
            # one total in both modes would be the bug, and is worth checking
            # for in any screen wired after this.
            got, batch_excepted, _, _ = run_screen(spec["batch"], stem)
            batch = len(got) if got else 0
            excepted += batch_excepted
        yield {"file": stem, "screen": name, "rows": len(rows),
               "batch": batch, "excepted": excepted,
               # Empty, not 0, from a screen that does not report coverage:
               # see `BLIND_RE`. Written as `n/total` so the share is legible
               # without a second lookup and the denominator travels with it --
               # 40 blind tokens means one thing in a 2,000-token file and
               # another in a 50,000-token one.
               "blind": f"{blind[0]}/{blind[1]}" if blind else "",
               "measured": time.strftime("%Y-%m-%d")}


def load():
    if not TABLE.exists():
        return {}
    with TABLE.open(encoding="utf-8") as fh:
        table = {(r["file"], r["screen"]): r
                 for r in csv.DictReader(fh, delimiter="\t")}
    # A row measured before `excepted` existed has no value for it, which is
    # not the same as zero -- nobody asked. It reads as 0 and the row is
    # stale-by-schema until it is re-measured.
    for r in table.values():
        if not r.get("excepted"):
            r["excepted"] = "0"
        # `blind` gets the opposite default, and deliberately. An empty
        # `excepted` can read as 0 because a row with no exceptions and a row
        # measured before the column existed both leave the worklist alone. An
        # empty `blind` cannot: zero unscreened tokens is the strongest claim
        # this screen makes, and no row may make it by default. Empty stays
        # empty and means nobody asked. #362.
        if not r.get("blind"):
            r["blind"] = ""
    return table


# What a `blind` share is measured over, and what being blind there means.
# One column, three screens, three populations: `words` compares our tokens
# against a second encoding of the same scan, `clusters` scores a
# spellchecker's unknown list (#363), and `tiles` puts suspect words in front
# of a reader. The remedies differ too -- a blind
# `words` token wants a page read, a blind `clusters` token is another
# screen's finding -- so the sentence is per screen rather than one for all.
# A screen not named here gets the generic pair, which claims nothing it
# cannot support.
BLIND_SAID = {
    "words": (
        "the second encoding had a counterpart for all {total} tokens, so "
        "that count is about the whole file",
        "{n} of {total} tokens ({share}) had no counterpart in the second "
        "encoding -- unscreened rather than clean, and no marker settles "
        "them; only a page read or a better encoding can"),
    "clusters": (
        "every one of this file's {total} spellchecker unknowns was scored, "
        "so that count is about the whole unknown list",
        "{n} of this file's {total} spellchecker unknowns ({share}) were not "
        "scored -- a digit or an odd mark inside the token, which is "
        "detect_confused_glyphs.py's finding, or a web address, which no "
        "reading recovers"),
    "proposals": (
        "every one of this file's {total} damaged or unknown tokens in the "
        "matrix's populations was judged, so the count is about all of them",
        "{n} of this file's {total} matrix-population tokens ({share}) were "
        "not judged -- an address, or a non-Latin token the Latin matrix has "
        "no rule for; `clusters` and the script screens are where those go"),
    # The population is the words this round had an opinion about, not the
    # file: a file holds tens of thousands of words the screen never had a
    # view on, and counting those would put the same near-100% on every row
    # in the corpus, which is a constant and not a measurement.
    "tiles": (
        "every one of the {total} words this round had an opinion about was "
        "tiled, so that count is the whole of what this screen screens",
        "{n} of the {total} words this round had an opinion about ({share}) "
        "were skipped and shown to nobody -- mostly non-words the Markdown "
        "and the text layer agree on, which proves nothing on a file whose "
        "text layer was reused rather than re-OCRed (docs/pdf-sources.md says "
        "which issues those are); `garble_tiles.py rows --agreed "
        "--only-spell` is what reaches them"),
}
BLIND_GENERIC = (
    "all {total} of what this screen reads were screened",
    "{n} of {total} ({share}) were never screened -- unscreened is not clean, "
    "and the screen's own scan footer says what would reach them")


def blind_share(row):
    """`(blind, screened-over, share)` for a row that reports coverage, else None.

    None is the answer for every screen but `words`, `clusters` and `tiles`,
    and for a row of any of them measured before the column existed. It is not
    0.0: a screen that never said how much of the file it could see has not
    told you it saw all of it.

    The second element is the population *that screen* measured over --
    `words` our tokens, `clusters` the file's spellchecker unknowns, `tiles`
    the words its round had an opinion about -- so the share compares within a
    screen's rows and not across two screens'.
    `BLIND_SAID` carries the wording each needs.
    """
    raw = (row.get("blind") or "").strip()
    if "/" not in raw:
        return None
    n, total = (int(x) for x in raw.split("/", 1))
    return n, total, (n / total if total else 0.0)


def _atomic_write(path, write):
    """Call `write(tmp)` on a temporary beside `path`, then rename it over.

    Atomically, because the alternative was measured: opening the real path
    for writing truncates it, so a row the writer cannot serialise destroys
    the measurement already on disk on its way to the traceback. For
    `pdf-sources.tsv` that was six and a half minutes of page-opening; for
    `screens.tsv` it is every render a pass has ever paid for, and nothing
    rebuilds it but running every screen over every file again.

    The two tables share this and not their serialisers. `_write_table`
    sends `FIELDS` straight through; `_write_sources` maps `kind` to the
    `class` column and `.get`s `dpi` for a row written before it existed.
    Folding those together would put a branch inside the row loop for the
    sake of six shared lines, so only the wrapper is shared.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tsv.tmp")
    try:
        write(tmp)
    except Exception:
        # The row that cannot be serialised is the whole reason for the
        # temporary file, so it must not also leave one behind: `docs/` is in
        # the repository and an untracked `*.tsv.tmp` is somebody else's
        # puzzle later.
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(path)


def save(table):
    """Write the whole table, via a temporary file: see `_atomic_write`.

    `cmd_run` calls this inside the per-file loop, so a run over the corpus
    rewrites the table once per stem -- a few hundred windows rather than
    one, which is what made the unguarded write worth closing (#374).
    """
    _atomic_write(TABLE, lambda tmp: _write_table(tmp, table))


def _write_table(path, table):
    with path.open("w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, FIELDS, delimiter="\t", lineterminator="\n")
        out.writeheader()
        for key in sorted(table):
            out.writerow(table[key])


def last_edited():
    """Commit date of the newest commit touching each jons/ file.

    One `git log` for the whole directory, not one per file: the corpus has
    264 scans and a call apiece would dominate the run.
    """
    out = subprocess.run(
        ["git", "log", "--name-only", "--format=%cs", "--", str(MD_DIR)],
        cwd=ROOT, capture_output=True, text=True).stdout
    seen, date = {}, None
    for line in (l.strip() for l in out.splitlines()):
        if len(line) == 10 and line[:2] == "20":
            date = line
        elif line.endswith(".md") and Path(line).stem not in seen:
            # git log is newest-first, so the first sighting is the newest
            seen[Path(line).stem] = date
    return seen


def stale_rows(table, kinds=("file",)):
    """Rows an edit has outrun, of the `staleness()` kinds asked for.

    A measurement is only worth what the file has not done since. ONS_162's
    row read `punctuation 195` three weeks after the punctuation had been
    fixed -- the true count was 19. This is git metadata, so it costs
    nothing; re-measuring to find out would cost the hours it is meant to
    save.

    `kinds` is why there is an argument at all, and the default is a
    judgement rather than an oversight. `--stale` asks for both kinds, since
    both are rows whose counts are wrong and both are answered by the same
    re-measure. `rank()` and `free_wins()` take the default and hold back only
    the file-stale ones: a file edit leaves the count unbounded, while a
    dictionary word or an `exceptions.tsv` row moves it by what that change
    was worth -- a correction below the first significant figure of a score
    `rank()` already says not to read past. Excluding both would empty the
    ranking on the day a word is added, which is the day somebody is working
    the corpus hardest. Those rows get a line of their own in `triage`
    instead, and stay in the ranking.
    """
    marks = staleness(table)
    return [r for key, r in table.items()
            if marks.get(key, ("",))[0] in kinds]


def unknown_stems(stems):
    """The given stems that name no `jons/<stem>.md`, in the order given.

    A stem that resolves to nothing is not an empty measurement, it is no
    measurement -- but a screen that needs no oracle beyond the Markdown
    cannot tell the difference. It reads a path that does not exist, finds no
    findings in it, and exits 0; `measure()` then writes `0`, dated today,
    and `triage` reads a 0 as a reading of the file.

    `--screens` has had this check since it had a name (`no such screen:`
    below). The stems never did, and what that cost was not a typo: twenty-one
    of them went through an unquoted shell variable and arrived as one
    argument -- a "file" named `ONS_142 ONS_160 ... ONS_202`. The screens
    needing an oracle reported they could not reach one and left their rows
    alone (#300); `sections`, `glyphs` and `variants` --
    `detect_section_heads.py` and `detect_confused_glyphs.py`, which need
    only the Markdown -- wrote three fresh zeroes under that name, and the
    rows had to be deleted by hand.

    A stem that is not a bare name is unknown whatever is on disk: `../foo`
    would otherwise resolve to a file outside the corpus and be measured as
    though it were in it.
    """
    return [s for s in stems
            if not s or Path(s).name != s
            or not (MD_DIR / f"{s}.md").is_file()]


def check_stems(stems):
    """Exit, naming every stem that resolves to nothing, before any screen.

    Before, and not after: `run` spends minutes a stem, and the row a bad one
    writes outlives the run. The message names each one rather than counting
    them, and says what a stem holding whitespace almost certainly is, because
    that is the shape the defect arrived in.
    """
    bad = unknown_stems(stems)
    if not bad:
        return
    lines = [f"no such file in {MD_DIR}:"]
    for s in bad:
        lines.append(f"  {s!r}")
        if len(s.split()) > 1:
            lines.append(f"      reads as {len(s.split())} stems in one "
                         f"argument: an unquoted shell variable, or `--all`")
        else:
            lines.append(f"      no {MD_DIR / f'{s}.md'}")
    lines.append(f"Nothing was measured and {TABLE} is untouched; "
                 f"{MD_DIR.name}/ is the list of stems.")
    sys.exit("\n".join(lines))


def all_stems():
    """Every file in the corpus that has a scan: what `--all` asks about.

    Derived from the Markdown directory rather than typed, so every stem here
    has a `jons/<stem>.md` by construction and `unknown_stems()` over it is
    empty -- which is why `check_stems()` guards the typed stems and not this
    list. `tools/test_survey.py` pins that rather than trusting the sentence,
    including the case this order is deliberate for: a PDF under the archive
    whose Markdown has been removed is not a stem, and globbing the archive
    instead would make it one.
    """
    return sorted(f.stem for f in MD_DIR.glob("*.md")
                  if (PDF_DIR / f"{f.stem}.pdf").exists())


def cmd_run(args):
    stems = list(args.stems)
    # First of all, before even the archive warning below: a stem that names
    # no file is a typo or a quoting accident, and the run has nothing to
    # measure for it. See `unknown_stems()` for what the silence used to be
    # written down as.
    check_stems(stems)
    # Said once, up front, because the alternative is what #300 was: a run
    # that cannot see the scans measuring the five screens that do not need
    # them and reporting the other screens' silence as a count.
    if not PDF_DIR.is_dir():
        print(f"warning: PDF archive {PDF_DIR} does not exist -- set "
              f"ONS_ARCHIVE_DIR to the ons-website static/archive checkout.\n"
              f"         The screens that open a scan will report that they "
              f"could not reach it, and their rows will be left as they are.",
              file=sys.stderr)
    if args.all:
        stems = all_stems()
        if not stems:
            # `--all` is "every file with a scan", so with no archive it is
            # every file with a scan out of none -- which used to print
            # `-- 0 file(s) measured` and exit 0.
            sys.exit(f"--all found no scan for any of "
                     f"{len(list(MD_DIR.glob('*.md')))} file(s) in {MD_DIR}: "
                     f"looked in {PDF_DIR}. Set ONS_ARCHIVE_DIR.")
    # Resolved before --stale below, so the count that run prints is a count
    # of what this run will actually ask about: --stale and --screens narrow
    # the same set from two directions.
    unknown = [s for s in (args.screens.split(",") if args.screens else [])
               if s not in SCREENS]
    if unknown:
        sys.exit(f"no such screen: {', '.join(unknown)}. "
                 f"Have: {', '.join(SCREENS)}")
    screens = args.screens.split(",") if args.screens else list(SCREENS)
    pairs = None
    if args.stale:
        marks = {k: v for k, v in staleness(load()).items()
                 if k[1] in set(screens)}
        stale = sorted({f for f, _sc in marks})
        stems = [s for s in stems if s in stale] if stems or args.all else stale
        args.refresh = True        # a stale row is already in the table
        if not stems:
            print("nothing stale: every measurement is newer than its file "
                  "and than everything its screen reads")
            return 0
        # Scoped to the rows, not to their files: see `todo` below.
        pairs = {k for k in marks if k[0] in set(stems)}
        own = sum(1 for k in pairs if marks[k][0] == "file")
        print(f"-- {len(pairs)} row(s) across {len(stems)} file(s) outrun by "
              f"an edit: {own} by their own Markdown,\n"
              f"-- {len(pairs) - own} by something their screen reads -- a "
              f"word list, a verdict table, or its own source")
    if not stems:
        sys.exit("give one or more stems, or --all, or --stale")
    table = load()
    done, asked, measured, permanent = 0, 0, 0, 0
    for stem in stems:
        # With --stale, refresh the rows an edit actually outran and not
        # every screen of their files. Before #365 one edited file re-ran the
        # rendering screens too -- minutes a file, for rows nothing had
        # invalidated; now a dictionary edit refreshes the rows that read a
        # dictionary. A gap is filled in either mode: a screen with no row
        # has never been asked, whatever made the others stale.
        todo = [s for s in screens
                if (stem, s) not in table
                or (args.refresh and (pairs is None or (stem, s) in pairs))]
        if not todo:
            continue
        got = []
        for row in measure(stem, todo):
            table[(row["file"], row["screen"])] = row
            got.append(row["screen"])
        save(table)                       # written as it goes: this is slow
        asked += len(todo)
        measured += len(got)
        # A `boundaries`, `words` or `script` screen on a file with no
        # `<stem>.ou.md` has no oracle and never will. It is not the same
        # absence as a scan this machine cannot find, and the two must not
        # share a diagnosis: on a re-run over a finished corpus these are the
        # *only* screens still without a row, so a bare "nothing could be
        # measured -- check ONS_ARCHIVE_DIR" would fire every time and be
        # wrong every time.
        has_second = (SECOND_DIR / stem / f"{stem}.ou.md").exists()
        if not has_second:
            permanent += sum(1 for sc in todo
                             if sc not in got and sc in NEEDS_SECOND)
        if got:
            done += 1
        # Only the screens this run actually measured. Printing the table's
        # own numbers back was how the repro in #300 came to read like a
        # measurement: four stale zeroes echoed under a line that said one
        # file had been measured.
        left = [s for s in todo if s not in got]
        print(f"{stem}: " + ("  ".join(f"{s} {table[(stem, s)]['rows']}"
                                       for s in screens if s in got)
                             or "nothing measured")
              + (f"  [{len(left)} not measured: {','.join(left)}]"
                 if left else ""), flush=True)
    print(f"-- {measured} of {asked} (file, screen) measurement(s) across "
          f"{done} file(s) written to {TABLE}"
          + (f"; {permanent} had no oracle to ask" if permanent else ""))
    if asked and not measured:
        if permanent == asked:
            # Every gap is a file with no second encoding. Nothing is wrong
            # and nothing is owed: say so and exit 0.
            print(f"-- nothing left to measure: all {asked} are "
                  f"{'/'.join(NEEDS_SECOND)} on files with no second "
                  f"encoding under {SECOND_DIR}")
            return 0
        # Nothing reached its inputs, and not because the oracle does not
        # exist. Exit nonzero so a scripted pass stops here rather than
        # reporting a successful run that changed nothing.
        print("-- nothing could be measured: check ONS_ARCHIVE_DIR and "
              "ONS_SECOND_DIR", file=sys.stderr)
        return 2
    return 0


# The order a single file is worked in. Structure first: a list whose labels
# the OCR destroyed cannot be numbered until it is split, and a footnote
# marker buried in foreign-script garble is invisible until the garble goes.
# Content last, and punctuation last of all -- punct_candidates.py --apply is
# a run-once pass, so the structure should be settled before it is spent.
ORDER = ["boundaries", "severed", "tables", "lists", "headings", "sections",
         "wordless", "figures",
         "eaten", "legends", "unmasked", "inline", "greek", "script",
         "codes",
         "marker-pages", "marker-mismatch", "splits", "italics",
         "italics-ambiguous",
         "mirrored", "quotes", "glyphs",
         "vowels", "elisions", "allcaps", "opaque", "variants", "clusters",
         "proposals", "markers", "words",
         "tiles", "decimals",
         "punctuation"]
PHASE = {
    # First of all, where it can run: it says a heading, a list item or a
    # byline is sitting inside a paragraph, and the three structure screens
    # below all key on those being blocks of their own.
    "boundaries":  "structure -- needs a second encoding (no row: not asked)",
    # Beside `boundaries` because it is the same question from the other side,
    # and the screen that catches `boundaries`' own mistakes: an inserted break
    # that cuts a sentence shows up here and nowhere else. Needs no second
    # encoding, so unlike `boundaries` every file can have a row. Re-measure
    # it *after* applying any `boundaries` finding, not only before (#476).
    "severed":     "structure -- no render; re-measure after `boundaries`",
    "tables":      "structure",
    "lists":       "structure",
    "headings":    "structure",
    # After `headings`, which is the same skill's other screen: that one can
    # move a head the scan proves is there, and this one reads the Markdown as
    # it then stands.
    "sections":    "structure -- no render; `batch` needs nobody",
    # restore-headings' third screen, after the two that can move a head: this
    # one reads the headings as they then stand and asks which have no word in
    # them at all. Counts runs rather than lines -- one destroyed grid is one
    # defect and one page read.
    "wordless":    "structure -- no render; runs, not lines",
    "figures":     "structure",
    # Step 2 of docs/skill-list.md's order: after the structural work, because
    # a table somebody rebuilds from the text layer stops being eaten, and
    # before the script pass, because that is where these are repaired.
    "eaten":       "after structure, before script -- needs the scan",
    # Between structure and content, which is where docs/skill-list.md's
    # order of operations puts it: script before markers, because a footnote
    # marker inside an Arabic legend is invisible to a Markdown screen until
    # the legend around it has been cleared.
    # The worklist the other two are leads towards, and the only one of the
    # three that is in the screen's exit status.
    "legends":     "script -- before markers; no render",
    # Beside `legends`, because the repair is the same skill's -- a legend to
    # transcribe -- and unlike every other row here these findings arrive with
    # the reading already attached, from `docs/dictionary-entries.tsv`.
    "unmasked":    "script -- before markers; no render; reading known",
    "inline":      "script -- before markers; no render",
    # Beside `script` rather than inside it: same defect, but this one reads
    # our own Markdown, so it is measurable on every file and never exits 2.
    "greek":       "script -- before markers; no render",
    "script":      "script -- before markers; needs a second encoding "
                   "(no row: not asked)",
    # Beside `script` and for the same reason: an oracle outside our Markdown,
    # so a missing row is "not asked" and not "clean". Its witness is the
    # PDF's own fonts rather than a second OCR, and most of the corpus has
    # none -- 16 files of 267 are reachable.
    "codes":       "script -- before markers; needs a display font in the "
                   "PDF (no row: not asked)",
    # Beside the script rows because `check-markers` is this skill's, and
    # after them because a legend that is still garble gives the word score
    # nothing to place the marker with.
    "marker-pages":    "script -- marker page numbers; needs the scan",
    "marker-mismatch": "script -- standing backlog, not a worklist",
    # Head of the content block rather than beside the glyph rows: it is
    # `clean-ocr-formatting`'s, and docs/skill-list.md puts that skill's
    # whole pass before `fix-ocr`'s letters -- "worth taking before any eye
    # read of that file, because it removes thousands of broken tokens the
    # letter pass would otherwise read one at a time". Within the skill it
    # follows `merge_emphasis_runs.py`, which settles where the emphasis
    # markers are; this screen refuses any join that would cross one.
    "splits":      "content -- clean-ocr-formatting's joins, before the "
                   "fix-ocr letter rows; `batch` needs the text layer, no "
                   "render",
    # Last of clean-ocr-formatting's emphasis work and the gate on this skill:
    # restore-italics refuses a file whose emphasis is still mangled, so
    # `merge_emphasis_runs.py` and `splits` both come first.
    "italics":     "content -- after `splits`; `batch` is the layer's word, "
                   "and #477 is measuring what that is worth",
    # Beside `italics` in a pass, because it is the same screen and the same
    # render -- but a backlog rather than a worklist, like `marker-mismatch`
    # and `variants`: a span the matcher could not place is not settled by
    # opening the page, and this row does not reach zero (#479).
    "italics-ambiguous": "content -- standing backlog, not a worklist",
    # First of the content phase's letter work, and it has to be: a mirrored
    # run reads as unrecoverable noise to every screen below, which report it
    # as residual garble and call the file done.
    "mirrored":    "content -- before the letter rows; no render",
    "quotes":      "content",
    # `fix-ocr`'s order within the content phase is letters, then markers,
    # then punctuation, so the two glyph rows come before `markers`.
    "glyphs":      "content -- letters, before markers",
    # Beside `glyphs` and in the same phase: the same screen, the same kind of
    # finding, and it reaches zero the same way.
    "vowels":      "content -- letters, before markers",
    # Beside the other two glyph rows: the same screen, the same phase, and
    # the repair is a letter like theirs.
    "elisions":    "content -- letters, before markers",
    "allcaps":     "content -- letters, before markers",
    # Beside them in the phase, but not in kind: this one cannot be worked
    # from the Markdown at all, so it is scheduled with the renders.
    "opaque":      "content -- letters, a page per finding",
    # Like `marker-mismatch`, a standing backlog rather than a worklist: one
    # name spelled two ways across the corpus, which never reaches zero.
    "variants":    "content -- standing backlog, not a worklist",
    # After the glyph rows, whose repairs take tokens off the unknown list
    # this one ranks, and before `words`, because it costs nothing and needs
    # no second encoding: a file with no `.ou.md` still gets this much.
    "clusters":    "content -- letters, after the glyph rows; no render",
    # The matrix's worklist, beside `clusters` and for the same reason: it is
    # cheaper than a render and takes tokens off `tiles`' sheet. A letter
    # proposal needs no render; a case proposal does, and the finding says so,
    # so this row is not a batch even when every proposal is right.
    "proposals":   "content -- letters, after the glyph rows; a render for case "
                   "only",
    "markers":     "content (after transcribe-foreign-script)",
    "words":       "content -- needs a second encoding (no row: not asked)",
    # Last of the letter rows, because it is the only one that costs image
    # tokens and a reader's eye: every cheaper letter repair above takes words
    # off the sheet it would otherwise print. Still before `punctuation`,
    # which is run-once.
    "tiles":       "content -- letters by eye, after the cheaper letter rows; "
                   "needs the scan",
    # Beside `tiles` rather than with the letter rows: it is a punctuation
    # repair, every finding of it needs the page, and the cheapest page a
    # finding can be read on is one the file is already being cropped for --
    # so its sites belong on `tiles`' sheets rather than on renders of their
    # own. Still before `punctuation`, which is run-once.
    "decimals":    "content -- a mark per finding, on `tiles`' sheets; "
                   "no render to build the worklist",
    "punctuation": "content -- run last, --apply is run-once",
}


EXCEPTIONS = ROOT / "docs" / "exceptions.tsv"


def settled_here(stem):
    """`docs/exceptions.tsv` rows that apply to one file, as report lines."""
    if not EXCEPTIONS.exists():
        return []
    sys.path.insert(0, str(SKILLS / "shared"))
    try:
        import exceptions as exceptions_tsv
    except ImportError:
        return []
    out = []
    for screen in sorted(SCREENS):
        for r in exceptions_tsv.load(screen, stem, table=EXCEPTIONS):
            out.append(f"-- settled: {screen} {r.scope} {r.pattern} "
                       f"[{r.verdict}] ({r.where})")
            out.append(f"     {r.note}")
    return out


def unmeasured(table, stem=None, screen=None):
    """(file, screen) pairs the table has no row for.

    A screen that cannot reach its inputs leaves no row, so "no row" is the
    table's word for "never measured" and has to be readable -- otherwise the
    fix for #300 only moves the ambiguity from a 0 to an absence. It was
    already a state the table used: `boundaries` had rows for 2 of 264 files.
    """
    files = [stem] if stem else sorted(f.stem for f in MD_DIR.glob("*.md"))
    screens = [screen] if screen else list(SCREENS)
    return [(f, s) for f in files for s in screens if (f, s) not in table]


def cmd_show(args):
    table = load()
    if not table:
        sys.exit(f"nothing measured yet: run `survey.py run --all` ({TABLE})")
    if args.unmeasured:
        gaps = unmeasured(table, args.file, args.screen)
        by_screen = {}
        for f, sc in gaps:
            by_screen.setdefault(sc, []).append(f)
        for sc in sorted(by_screen, key=lambda k: -len(by_screen[k])):
            files = by_screen[sc]
            shown = ", ".join(files[:args.top])
            print(f"{sc:11} {len(files):>4} file(s)  {shown}"
                  + (f", ... (+{len(files) - args.top})"
                     if len(files) > args.top else ""))
        # Split the gaps the way a reader has to: a `boundaries` row missing
        # because the file has no `<stem>.ou.md` will never exist, and is not
        # the same kind of absence as a screen nobody has run yet.
        no_oracle = sum(1 for f, sc in gaps if sc in NEEDS_SECOND
                        and not (SECOND_DIR / f / f"{f}.ou.md").exists())
        print(f"-- {len(gaps)} (file, screen) pair(s) never measured. A gap "
              f"is not a count of 0:\n"
              f"-- a screen that could not reach its inputs leaves the row "
              f"alone rather than\n"
              f"-- writing a zero over it (#300).")
        print(f"-- of those, {no_oracle} are {'/'.join(NEEDS_SECOND)} on a "
              f"file with no second encoding\n"
              f"-- under {SECOND_DIR}: nothing to measure, now or later. "
              f"{len(gaps) - no_oracle} are a backlog.")
        return 0
    marks = {}
    if args.stale:
        # every stale row, including those measured as clean: a file edited
        # since it was measured may have acquired findings as well as lost
        # them, and "0" from before the edit is not evidence of anything.
        # Both kinds, because both counts are wrong and one re-measure
        # answers either (#365).
        marks = staleness(table)
        rows = stale_rows(table, ("file", "input"))
    else:
        rows = [r for r in table.values() if int(r["rows"]) or int(r["batch"])]
    if args.screen:
        rows = [r for r in rows if r["screen"] == args.screen]
    if args.file:
        rows = [r for r in rows if r["file"] == args.file]
    if args.file and not args.screen:
        # One file is worked in dependency order, not worst-first: structure
        # before content. An unsplit list hides its own labels from the
        # markers screen, and foreign-script garble hides the markers inside
        # it, so running fix-ocr first means doing it twice. See the "Order
        # of operations" section of docs/skill-list.md for why.
        rows.sort(key=lambda r: (ORDER.index(r["screen"]) if r["screen"] in ORDER
                                 else len(ORDER), r["file"]))
    else:
        rows.sort(key=lambda r: (-int(r["rows"]), -int(r["batch"]), r["file"]))
    if args.stale:
        # The file edits first. Both kinds are listed, but a row whose text
        # has moved is the stronger claim, and `--top` cuts the tail.
        rows.sort(key=lambda r: (marks[(r["file"], r["screen"])][0] != "file",
                                 r["file"], r["screen"]))
    print(f"{'file':22} {'screen':9} {'render':>6} {'batch':>6} {'exc':>4}"
          f"  measured" + ("  outrun by" if args.stale else ""))
    for r in rows[:args.top]:
        note = f"  <- {PHASE[r['screen']]}" if args.file and not args.screen \
               and r["screen"] in PHASE else ""
        if args.stale:
            _kind, what, when = marks[(r["file"], r["screen"])]
            note = f"  {what} {when}"
        print(f"{r['file']:22} {r['screen']:9} {r['rows']:>6} {r['batch']:>6}"
              f" {r['excepted']:>4}  {r['measured']}{note}")
    if args.stale:
        files = sorted({r["file"] for r in rows})
        own = sum(1 for r in rows
                  if marks[(r["file"], r["screen"])][0] == "file")
        print(f"-- {len(rows)} stale row(s) across {len(files)} file(s); "
              f"their counts predate the edits and cannot be trusted")
        print(f"-- {own} outrun by their own Markdown: the text the screen "
              f"read is gone, so the count\n"
              f"-- could be anything, a 0 included. {len(rows) - own} by "
              f"something else their screen\n"
              f"-- reads -- a word list, a verdict table, or its own source: "
              f"the same text, judged\n"
              f"-- differently today (#365).")
        # Grouped by what moved, because that is the actionable half: one
        # edit to one screen's source can account for a third of the table,
        # and the re-measure is then one `--screens` away rather than a
        # corpus-wide re-run of everything.
        moved = {}
        for r in rows:
            kind, what, when = marks[(r["file"], r["screen"])]
            if kind == "input":
                moved.setdefault((what, when), set()).add(r["screen"])
        for (what, when), screens in sorted(
                moved.items(), key=lambda kv: -len(kv[1])):
            n = sum(1 for r in rows
                    if marks[(r["file"], r["screen"])][1] == what)
            print(f"--   {what} {when}: {n} row(s), "
                  + ",".join(sorted(screens)))
        print("-- refresh them with: survey.py run --stale   "
              "# just these rows, not every screen of their files")
        return 0
    exc = sum(int(r["excepted"]) for r in rows)
    print(f"-- {len(rows)} row(s) with work; "
          f"{sum(int(r['rows']) for r in rows)} need a render, "
          f"{sum(int(r['batch']) for r in rows)} are batchable"
          + (f"; {exc} already settled and kept out of the counts -- by an "
             f"in-file marker or an {EXCEPTIONS.name} row" if exc else ""))
    if args.file and not args.screen and rows:
        print("-- work top to bottom: structure, then script, then content "
              "(docs/skill-list.md, \"Order of operations\")")
    # Printed for one file whether or not it has work: a screen with no row
    # here has not been run, which is a different thing from a screen that
    # ran and found nothing, and the second is the only one this worklist can
    # speak for.
    if args.file and not args.stale:
        f = args.file
        gaps = [sc for _f, sc in unmeasured(table, f, args.screen)]
        has_second = (SECOND_DIR / f / f"{f}.ou.md").exists()
        # A `boundaries` gap on a file with no `<stem>.ou.md` is not a
        # backlog entry, and telling somebody to run it would waste the trip.
        runnable = [sc for sc in gaps
                    if has_second or sc not in NEEDS_SECOND]
        if gaps:
            print(f"-- never measured here ({len(gaps)}, not 0): "
                  + " ".join(sorted(gaps, key=lambda sc: (
                      ORDER.index(sc) if sc in ORDER else len(ORDER), sc))))
            if runnable:
                print(f"-- run `survey.py run {f} --screens "
                      + ",".join(sorted(runnable)) + "`")
            if len(runnable) < len(gaps):
                print(f"-- the rest need a second encoding and this file has "
                      f"none under {SECOND_DIR}")
        # The gap *inside* a row, beside the gaps between rows above. A
        # `words` count is read as "this many findings, and the rest of the
        # file is screened"; on the worst files a large share of the text had
        # no counterpart in the second encoding for any tier to consult, and
        # the column beside `rows` is where that share lives now. #362.
        #
        # Read from the whole table and not from `rows` above, which holds
        # only the rows with work. A file whose `words` row is 0 is dropped
        # there -- and that is precisely the file this line exists for, the
        # one reading "clean" on a count that covered part of the text.
        for key in sorted(k for k in table if k[0] == f):
            r = table[key]
            got = blind_share(r)
            if got is None:
                continue
            n, total, share = got
            said = BLIND_SAID.get(r["screen"], BLIND_GENERIC)[0 if n == 0 else 1]
            print(f"-- {r['screen']}: "
                  + said.format(n=n, total=total, share=f"{share:.1%}"))
    # The question a later pass could not ask: what was already settled here,
    # and on what grounds. Printed in full, because the point of recording a
    # verdict is that the next person can weigh it instead of re-reaching it.
    if args.file:
        for line in settled_here(args.file):
            print(line)
    return 0


# --------------------------------------------------------------------------
# triage: the table read as advice rather than as a list
#
# `show` answers "what is outstanding". It cannot answer "where should the
# next page read go", because it sorts by raw count and a count is not a
# cost. The two questions have different answers often enough to be worth
# separating: a row of 500 findings spread over 60 pages is a worse buy than
# 300 over 12.
# --------------------------------------------------------------------------

def page_count(stem):
    """`(pages, source)` for one file, or `(None, why)`.

    The scan when the archive is reachable: `doc.page_count` opens no page
    and rasterises nothing, so this is milliseconds a file -- 0.25s across
    the corpus -- against the minutes a rendering screen costs. Failing
    that, the file's own `page-start` markers, which cost a regex.

    The markers are the weaker source and the fallback says so. Measured over
    the 262 files with both, the two agree exactly on 233; the other 29
    under-count, by 1 to 19 pages, because the markers stop at the last page
    the aligner could match and a trailing plate or blank has no text to
    match with. An under-count *flatters* a file's score -- same findings,
    fewer pages to divide by -- so the source is printed and the scan wins
    where there is one.
    """
    pdf = PDF_DIR / f"{stem}.pdf"
    if pdf.is_file():
        try:
            import fitz
            sys.path.insert(0, str(SKILLS / "shared"))
            import mupdf_quiet
            # #316: MuPDF writes a dead font or a broken cmap to *stdout*, and
            # this view's stdout is a ranking somebody reads.
            mupdf_quiet.quiet()
            with fitz.open(pdf) as doc:
                return doc.page_count, "scan"
        except Exception as e:                        # a scan we cannot open
            return None, f"{type(e).__name__}: {e}"
    md = MD_DIR / f"{stem}.md"
    if not md.is_file():
        return None, "no scan and no Markdown"
    sys.path.insert(0, str(SKILLS / "shared"))
    try:
        import page_markers
    except ImportError:
        return None, f"no scan under {PDF_DIR}"
    starts = page_markers.boundaries(md.read_text(encoding="utf-8"))
    if not starts:
        return None, f"no scan under {PDF_DIR}, and no page-start markers"
    return max(p for _l, _c, p in starts) + 1, "markers (may under-count)"


def classify(scanned, digital, plate):
    """The file's verdict from its page tallies: by weight, not by presence.

    **Whichever kind of text page there are more of wins**, and a file with
    no text page at all is `plate-only`. The obvious rule -- a file is a scan
    if *any* page is scanned -- is wrong, and the corpus says so with two
    files: `ONS_237` and `ONS_239` are born-digital issues carrying a single
    full-page Spink advert, a raster with text over it, and that one page in
    28 is enough to call the whole issue a scan under an any-page rule. The
    advert is a page, not a provenance.

    The counts are kept in the table beside the verdict for the same reason,
    so a mixed file can be seen to be mixed rather than rounded off.
    """
    if not scanned and not digital:
        return "plate-only"
    return "scan" if scanned > digital else "digital"


def measure_sources(stems):
    """Classify each file's PDF by counting its pages, not sampling them.

    A page is **scanned** when a raster image covers most of it and there is
    text on top: paper, photographed, with an OCR layer. A page with text and
    no such image is the publisher's own (**digital**). A page with an image
    and almost no text is a **plate** -- artwork, which says nothing either
    way about how the issue was made.

    The whole-file verdict is `scan` if any page is scanned, else `digital`
    if any page is digital, else `plate-only` (an issue with no text layer at
    all, which no screen that locates words on the page can work with).

    **Every page, deliberately.** `fix-ocr/scripts/classify_source.py`
    used to ask the same question off the first three pages and a 0.6
    image-cover floor, and that is wrong for a born-digital issue whose early
    pages carry plates: measured per page, ONS_188, ONS_205, ONS_206,
    ONS_207, ONS_226 and ONS_232 have *zero* scanned pages between them --
    ONS_207 is 30 digital pages and 18 plates -- and all six read as `SCAN`
    from a three-page sample. `docs/pdf-sources.md`'s page-by-page
    measurement had them right and the sample did not. That script now reads
    this table where it exists and measures every page where it does not, so
    the two agree by construction rather than by coincidence.

    **`dpi` is the scan's own resolution, not the renderer's.** For each page
    whose covering raster clears `IMAGE_FLOOR`, it is that image's pixel area
    over the area it is drawn into: `72 * sqrt(px / pt^2)`, which is the
    linear dpi for an ordinary scan and does not care how the page is
    rotated. The file's figure is the median over those pages, so an issue
    carrying one advert at another resolution still reads as itself. `0`
    means no page had such an image -- born-digital text, where the question
    does not arise.

    It is measured here because this loop already walks every image rect of
    every page, so the figure is free, and because a sample would be wrong
    for the same reason it is wrong about `class`. What it is *for*: tesseract
    and the `.ou.md` second encoding both want about 300 dpi, and most of the
    screens that cost a render are reporting against pages that have far
    less. A file's dpi says how much of its remaining damage a machine
    reading could ever have found, and so whether a page must go to the eye.
    """
    try:
        import pymupdf
    except ImportError as exc:
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF "
                 f"(see .claude/skills/requirements.txt).")
    today = time.strftime("%Y-%m-%d")
    out, missing = {}, []
    for stem in stems:
        pdf = PDF_DIR / f"{stem}.pdf"
        if not pdf.exists():
            missing.append(stem)
            continue
        doc = pymupdf.open(pdf)
        scanned = digital = plate = 0
        dpis = []
        for pg in doc:
            area = abs(pg.rect) or 1.0
            cover, px, pts = 0.0, 0, 0.0
            for img in pg.get_images(full=True):
                for r in pg.get_image_rects(img[0]):
                    if abs(r) / area > cover:
                        cover, px, pts = abs(r) / area, img[2] * img[3], abs(r)
            chars = len(pg.get_text().strip())
            if chars <= TEXT_FLOOR:
                plate += 1
            elif cover > IMAGE_FLOOR:
                scanned += 1
            else:
                digital += 1
            if cover > IMAGE_FLOOR and px and pts:
                dpis.append(round(72 * math.sqrt(px / pts)))
        pages = len(doc)
        doc.close()
        kind = classify(scanned, digital, plate)
        out[stem] = dict(file=stem, kind=kind, pages=pages,
                         scanned=scanned, digital=digital, plate=plate,
                         dpi=sorted(dpis)[len(dpis) // 2] if dpis else 0,
                         measured=today)
    return out, missing


def load_sources():
    """`{stem: row}` from the table, or `{}` when nobody has measured yet.

    The verdict is carried as `kind` in memory and written as `class`, the
    column name, because `class` is a keyword and reads badly in code. The
    mapping happens here and in `save_sources` and nowhere else: when it
    lived in only one of them, a run that merged into an existing table
    truncated the file and then raised `KeyError` on the first row it had
    loaded, which is a destructive way to spell a typo.
    """
    if not SOURCES.exists():
        return {}
    with SOURCES.open(encoding="utf-8") as fh:
        rows = {r["file"]: dict(r) for r in csv.DictReader(fh, delimiter="\t")}
    for r in rows.values():
        r["kind"] = r.pop("class", "") or ""
    return rows


def scan_dpi(sources, stem):
    """The scan's own resolution from `pdf-sources.tsv`, or None.

    Three answers, and the caller has to keep them apart, because they are the
    same distinction `screens.tsv` draws one column over:

    * a number -- measured, and the ceiling on every screen that reads pixels;
    * `0` -- measured, and no page carried a covering raster, which is what a
      born-digital file looks like from this angle. Not a low resolution: a
      file with no scan is not a bad scan, so the `--dpi-*` filters leave it
      out rather than sorting it below 72;
    * `None` -- no row, or a row written before the column existed. Nobody
      measured. `docs/pdf-sources.md`, "The scan's own resolution".
    """
    raw = sources.get(stem, {}).get("dpi")
    # A row read from the TSV carries strings; one built in memory -- a
    # caller holding rows it has not round-tripped, a test fixture -- may
    # carry the int it means. Both are a measurement and neither should be
    # a traceback.
    if isinstance(raw, int):
        return raw
    raw = (raw or "").strip()
    return int(raw) if raw.isdigit() else None


def in_dpi_band(d, lo=None, hi=None):
    """Whether a `scan_dpi` answer falls inside `[lo, hi]`; 0 and None do not.

    The rule lives here rather than in the loop that filters, because it is
    one rule and it is the easy thing to get wrong: neither `0` nor `None` is
    a low resolution. A `0` is a file with no covering raster -- there is no
    scan to out-resolve -- and `None` is a file nobody has measured. Sorting
    either of them below 72 would answer a question about scan quality with a
    file that has no scan, so both are reported and left out. Either bound
    may be None, which does not constrain that end.
    """
    if not d:
        return False
    return (lo is None or d >= lo) and (hi is None or d <= hi)


def save_sources(rows):
    """Write the whole table, via a temporary file: see `_atomic_write`."""
    _atomic_write(SOURCES, lambda tmp: _write_sources(tmp, rows))


def _write_sources(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, SOURCE_FIELDS, delimiter="\t",
                             lineterminator="\n")
        out.writeheader()
        for stem in sorted(rows):
            r = rows[stem]
            out.writerow({"file": r["file"], "class": r["kind"],
                          "pages": r["pages"], "scanned": r["scanned"],
                          "digital": r["digital"], "plate": r["plate"],
                          # `get` and not `[]`: a row loaded from a table
                          # written before `dpi` existed has no such key, and
                          # the whole table goes through here. An empty field
                          # is the honest value -- nobody measured -- and it
                          # is `screens.tsv`'s "no row at all", one column
                          # down. A `0` means measured and no raster page.
                          "dpi": r.get("dpi", ""),
                          "measured": r["measured"]})


def orphaned(table):
    """Rows measured against a second encoding that is no longer on disk.

    `words`, `boundaries` and `script` are diffs against `<stem>.ou.md`, and
    that file is assembled from the `.part` files beside it rather than being
    the OCR's own output -- so it can be, and has been, cleared away after a
    measurement. The row it left behind is not stale: no edit to the file
    invalidated it, and `--stale` is right not to list it. But the screen
    that wrote it exits 2 today (#300), which means the count can neither be
    confirmed nor acted on until the oracle is rebuilt, and nothing in the
    table says so on its face.

    This matters to the ranking rather than to the row, because the three
    screens are large: at the time of writing they are 40% of the corpus's
    render findings, and most of that sits on files with no assembled
    oracle. A ranking that counts them silently puts a file first on the
    strength of work nobody can start. So they are counted and marked, not
    dropped -- the findings were really measured, and the fix is to re-OCR
    the oracle, not to forget the file.

    How an encoding gets made is deliberately not this module's business --
    there may be more than one of them in time, and the command is somebody's
    manual step either way. Two things about it do belong here, because they
    decide what a reader should be told:

    An encoding that is missing is an OFFER, not a finding. The screens that
    need one are large, so a file without one is less measured rather than
    cleaner, and the useful sentence is "these rows cannot be confirmed until
    another encoding exists -- shall one be made?" rather than a lower rank
    and no explanation.

    And it is not assembled from whatever intermediate files are lying beside
    the corpus. A joined text says nothing about what went into it: inputs
    that silently omit a stretch of pages join into a witness that looks
    whole, and one that read a page twice joins just as quietly -- both were
    there the first time anybody checked (#323). What makes an encoding
    trustworthy is coverage checked against the page images, not the presence
    of an input file beside them.

    A row reading 0 is included, and it is the one worth naming twice. The
    count filter this function used to carry -- `and int(r["rows"])` -- was
    written for the ranking, where a zero contributes nothing and so seemed
    not to matter. What it did instead was let the table present an unasked
    screen as a finished one: `IS_019 script 0`, measured against an encoding
    since removed, reads exactly like a file with no script problems. An
    absence is not a clean reading, and the row that says so loudest is the
    one that says nothing at all. Callers that care about the ranking should
    weigh the counts themselves; this function answers which rows rest on an
    oracle that is gone.
    """
    return {(f, sc) for (f, sc), r in table.items()
            if sc in NEEDS_SECOND
            and not (SECOND_DIR / f / f"{f}.ou.md").exists()}


def rank(table, stale=()):
    """Files by findings-per-page: `[(score, stem, render, pages, src, by)]`.

    **The formula is `render / pages`, and the reasoning is the cost unit.**

    A finding is not a unit of cost; a page opened and looked at is. The
    repo already measured why: `shared/render_budget.py` shows that a full
    page saturates the vision model's image cap, so it costs about the same
    whatever DPI is asked for -- pages are countable and near-constant, which
    is exactly what findings are not.

    From that, one step. A page read settles every finding on that page at
    once, whichever screen found it: the crop sheet and the whole-page render
    that `docs/running-a-pass.md` describes do not care which screen put a
    line on them. So a pass that opens each of a file's `pages` pages once
    retires all `render` of its findings, and `render / pages` is literally
    findings retired per page opened.

    Three consequences worth stating, because each is a choice:

    * **Screens are summed, not ranked separately.** Their sharing of the
      render is the whole lever -- it is why a file with fourteen screens
      reporting beats a file with one -- and a per-screen ranking throws it
      away.
    * **`batch` is not in the numerator.** It needs no page at all, so its
      value per page read is not a number. It is reported above the ranking
      instead, which is where a free win belongs.
    * **Every finding weighs 1, and this is the formula's weak point.** A
      `words` finding arrives with a proposed reading; a `figures` finding
      needs somebody's judgement. The table records no cost per finding, so
      nothing here can weigh them apart -- hence the leading screens are
      printed beside each score, and the score is not worth reading past its
      first significant figure.

    Stale rows are excluded, by key, rather than their whole file: a file is
    not all-or-nothing, and its remaining rows are still measurements. What
    the file's score then is, is a *floor*, so the count of its excluded rows
    is carried out for printing.
    """
    by = {}
    for (f, sc), r in table.items():
        if (f, sc) in stale or not int(r["rows"]):
            continue
        by.setdefault(f, {})[sc] = int(r["rows"])
    out, skipped = [], []
    for f, screens in by.items():
        pages, src = page_count(f)
        if not pages:
            skipped.append((f, src))
            continue
        total = sum(screens.values())
        out.append((total / pages, f, total, pages, src, screens))
    out.sort(key=lambda t: (-t[0], -t[2], t[1]))
    return out, skipped


# #392 records the owner's defect priority, and it is the first thing in this
# repo that can say a finding is worth more than another finding. `rank()`
# above deliberately weighs every finding 1 and says so -- that is the right
# answer to "where does the next page read pay best", because a page read
# retires whatever is on the page whatever tier it is. It is the wrong answer
# to "which volume is in the worst state", which is the question a reader of
# the published page is asking, and the two want different formulas rather
# than one formula with a caveat.
#
# So: a second ordering, beside the first rather than replacing it, with its
# own weights written down here where they can be argued with.
TIER = {
    # 1. Foreign script turned into Latin garble, carets, false punctuation.
    #    The content is simply absent and nothing downstream recovers it.
    "script": 1, "legends": 1, "inline": 1, "greek": 1, "unmasked": 1,
    "codes": 1,
    # 2. Approximate tables and columns instead of garble -- structure is
    #    worth more than per-cell fidelity. The structural screens.
    "tables": 2, "lists": 2, "figures": 2, "headings": 2, "sections": 2,
    "eaten": 2,
    # A wordless heading run is a destroyed grid or plate far more often than
    # it is a heading, so it is here with `tables` and `figures` rather than
    # with the heading rows it is shaped like.
    "wordless": 2,
    # 3. Spelling, footnote superscripts, paragraph breaks. `boundaries` is
    #    here rather than with the structure rows because #392's third tier
    #    names paragraph breaks explicitly.
    "boundaries": 3, "words": 3, "glyphs": 3, "vowels": 3, "elisions": 3,
    # `severed` sits with `boundaries` for that row's reason -- #392's third
    # tier names paragraph breaks -- and the two registries are answering
    # different questions, which is worth saying once here: `ORDER` is when in
    # a pass a screen runs, and it runs first; `TIER` is what one of its
    # findings is worth against a foreign-script run, and that is third. #476
    # asked for the call and this is it.
    "severed": 3,
    # Emphasis is not in #392's list at all. Third rather than second: what is
    # lost is a title's presentation and not its text, and #477 has the
    # evidence for some of these in question. Second would rank a file up the
    # triage list for findings a reader may not be able to act on.
    "italics": 3,
    # The same weight as `italics`, because a finding of either is the same
    # lost emphasis; what differs is whether opening the page settles it, and
    # that is the separate row rather than a different tier. The sentence
    # above -- "findings a reader may not be able to act on" -- was written
    # about the pooled row and is now about this half of it alone (#479).
    "italics-ambiguous": 3,
    # Latin garble, and the content is recoverable by reversing each token --
    # which is what keeps it out of tier 1, where the text is simply gone.
    # Within tier 3 it is the first thing to run: until it is decoded the run
    # reads as noise to every other letter screen.
    "mirrored": 3,
    "allcaps": 3, "opaque": 3, "clusters": 3,
    "tiles": 3,
    "proposals": 3, "splits": 3,
    # With `punctuation`, which #392's third tier names outright. Not tier 4:
    # a weight that reads `9 42 g` is a *wrong number* and not a dot missing
    # off a letter -- the figure a reader takes off the page is false, where a
    # missing macron leaves the word legible.
    "decimals": 3,
    "punctuation": 3, "quotes": 3, "markers": 3, "marker-pages": 3,
    "marker-mismatch": 3,
    # 4. Dots and diacritics. A mismatch is a real finding and findings
    #    already read are kept -- but budget is not to be spent looking for
    #    more, so the weight is the smallest non-zero one rather than 0.
    "variants": 4,
}

# Derived from the one worked comparison #392 itself makes: "a file with 600
# diacritic findings and no foreign-script garble is in better shape than one
# with 40 unread legends". That fixes the ratio of tier 1 to tier 4 at more
# than 15, and the rest is the ordering stated in prose -- each tier worth
# some multiple of the one below. 16/4/2/1 is the cheapest set that satisfies
# the example (40*16 = 640 > 600*1) and keeps every tier distinct.
#
# These are a first cut and they are meant to be edited. What matters is that
# they are in one place, derived from a stated example, and visible beside
# the column they weigh -- not that they are right to two significant figures.
TIER_WEIGHT = {1: 16, 2: 4, 3: 2, 4: 1}
TIER_SAID = {
    1: "foreign script read as Latin, carets, false punctuation",
    2: "flattened tables, lists, figures, headings",
    3: "spelling, footnote markers, paragraph breaks",
    4: "dots and diacritics -- not to be hunted",
}


def tier_of(screen):
    """#392's tier for a screen, or 3 for one nobody has placed yet.

    3 rather than 1 or 4 on purpose: an unplaced screen should neither shout
    nor vanish, and the middle is where a spelling-shaped default belongs.
    A new screen wants a line in `TIER` above; this keeps the table honest
    until it gets one.
    """
    return TIER.get(screen, 3)


def damage(table, stale=(), sources=None, by_value=False):
    """Files by weighted damage: `[(score, stem, rows)]`, worst first.

    The companion to `rank()` and emphatically not a replacement for it.
    `rank()` answers "where does the next page read pay best" and divides by
    pages, because a page is the cost unit. This answers "which volume is in
    the worst state", which does not divide by anything: a long file with a
    lot of damage is in a worse state than a short one with a little, and
    that is the question a reader arriving at the published page is asking.

    The score is `sum(rows * TIER_WEIGHT[tier])`. Both the weighted score and
    the raw total are carried out, and every per-screen count with them, so
    the page can show what the weighting did rather than asking anyone to
    take it on faith.

    Stale rows are excluded by key exactly as in `rank()`, and the count of
    excluded rows travels with the file so the page can mark the score a
    floor.
    """
    by, held = {}, {}
    for (f, sc), r in table.items():
        if (f, sc) in stale:
            held[f] = held.get(f, 0) + 1
            continue
        n = int(r["rows"])
        if n:
            by.setdefault(f, {})[sc] = n
    out = []
    for f, screens in by.items():
        pages, src = page_count(f)
        total = sum(screens.values())
        score = sum(n * TIER_WEIGHT[tier_of(sc)] for sc, n in screens.items())
        tiers = {}
        for sc, n in screens.items():
            tiers[tier_of(sc)] = tiers.get(tier_of(sc), 0) + n
        out.append({
            "file": f, "score": score, "total": total,
            "pages": pages, "page_src": src, "screens": screens,
            "tiers": tiers, "held": held.get(f, 0),
            "kind": (sources or {}).get(f, {}).get("kind", ""),
            "dpi": scan_dpi(sources or {}, f),
        })
    if by_value:
        # `rank()`'s question, asked of the weighted score: where the next
        # page read pays best, rather than which volume is worst. A file
        # with no page count cannot answer it and sorts last rather than
        # being dropped -- it is still in the worst-first ordering, and a
        # row that vanishes when a flag is passed is worse than a row at
        # the bottom.
        out.sort(key=lambda d: (-(d["score"] / d["pages"]) if d["pages"]
                                else 1, -d["score"], d["file"]))
    else:
        out.sort(key=lambda d: (-d["score"], -d["total"], d["file"]))
    return out



# The published page lives in the site tree, not under `docs/`: `_config.yml`
# excludes `docs/` from Jekyll, so a table there would be committed and still
# unreadable by the people it is for.
STATUS_PAGE = MD_DIR / "status.md"


def _cell(n):
    """A count, with 0 as an empty cell: 262 rows of zeroes is a wall."""
    return str(n) if n else ""


def markdown_page(ranked, table, sources, stale, shared, skipped,
                  by_value=False):
    """The published ranking, as one Markdown document.

    Returns a list of lines. A generated report about the corpus is where
    measured counts belong -- the rule those counts are kept out of prose by
    is about hand-written Markdown that nobody re-measures, and this is
    regenerated from `screens.tsv` by one command.

    It carries a generation date and the count of rows left out as
    file-stale, because a reader deserves to know how old the guide is. It
    carries no staleness *gate*: a regeneration costs over an hour, the
    screens change often, and a small screen edit must not invalidate the
    page. The numbers are a guide for the cleaning process, not a claim of
    record.
    """
    # Only the screens with something to say in this view get a column.
    # Ordered by tier, then by what they total, so the leftmost columns are
    # the ones #392 ranks first rather than the ones that happen to be
    # alphabetically early.
    totals = {}
    for d in ranked:
        for sc, n in d["screens"].items():
            totals[sc] = totals.get(sc, 0) + n
    cols = sorted(totals, key=lambda sc: (tier_of(sc), -totals[sc], sc))

    out = []
    out.append("---")
    out.append("layout: page")
    out.append("title: Corpus cleanup status")
    out.append("---")
    out.append("")
    out.append("# Corpus cleanup status")
    out.append("")
    out.append(f"Generated {time.strftime('%Y-%m-%d')} from "
               f"`docs/screens.tsv` and `docs/pdf-sources.tsv`:")
    out.append("")
    out.append("```")
    out.append(".claude/skills/shared/survey.py triage --markdown "
               "--out jons/status.md")
    out.append("```")
    out.append("")
    out.append("Which volume should be cleaned next, and what is wrong with "
               "it. Every number here is")
    out.append("a count of what an automated screen *reported*, not of "
               "defects anybody has confirmed:")
    out.append("a screen that reports nothing has not proved a file clean, "
               "and a large count is often")
    out.append("one defect repeated. Read it as a guide, not as a measure "
               "of quality.")
    out.append("")

    # The weighting, stated before the table that uses it.
    out.append("## How the ranking is weighted")
    out.append("")
    out.append("Not every finding is worth the same, so the ranking weighs "
               "them by defect priority:")
    out.append("")
    out.append("| tier | weight | what it covers |")
    out.append("| ---: | ---: | --- |")
    for tr in (1, 2, 3, 4):
        names = ", ".join(f"`{sc}`" for sc in cols if tier_of(sc) == tr)
        out.append(f"| {tr} | {TIER_WEIGHT[tr]} | {TIER_SAID[tr]}"
                   + (f"<br>{names}" if names else "") + " |")
    out.append("")
    out.append("So `weighted` is the sum of each screen's count times its "
               "tier weight"
               + (", and the table below is sorted by `w/page`, that score "
                  "divided by pages of scan." if by_value else
                  ", and it is what the table below is sorted by.")
               + " `total` is")
    out.append("the same findings unweighted. A file high on `total` and")
    out.append("low on `weighted` is one whose damage is mostly spelling and "
               "diacritics -- real work, but")
    out.append("not the work to do first.")
    out.append("")

    # Honesty about the inputs, in the body rather than a footnote.
    staled = sorted({f for f, _sc in stale})
    out.append("## What this page does not know")
    out.append("")
    if staled:
        out.append(f"- **{len(stale)} row(s) across {len(staled)} file(s) "
                   f"are left out**: their Markdown was edited after the "
                   f"screen last ran, so the count could be wrong in either "
                   f"direction. Those files score lower here than they "
                   f"should.")
    if shared:
        out.append(f"- {len(shared)} further row(s) were measured before "
                   f"something their screen reads last changed -- a word "
                   f"list, a verdict table, or the screen's own source. "
                   f"Those are still counted: such a change moves a count "
                   f"by what the change was worth, not without bound.")
    if skipped:
        out.append(f"- {len(skipped)} file(s) have no page count and are "
                   f"left out of the `/page` column: "
                   + ", ".join(f"`{f}`" for f, _w in skipped[:6]) + ".")
    out.append("- **A file appears here only if some screen has found "
               "something in it.** A file whose every row reads 0, or whose "
               "only findings are in rows held out as stale, is absent -- "
               "which is not the same as clean.")
    out.append("- A blank cell is zero findings. An empty `dpi` is a "
               "resolution nobody has measured, and `0` is a file with no "
               "raster page at all -- not a bad scan.")
    out.append("- `blind` is the share of a file the `words` screen had no "
               "counterpart for in the second encoding. A low `words` count "
               "beside a high `blind` share is a clean *sample*, not a "
               "clean file.")
    out.append("- Resolution is reported, never weighted. A 72 dpi scan "
               "silences every screen that reads pixels, so its low counts "
               "are a floor.")
    out.append("")

    if by_value:
        out.append("## Best next page read first")
        out.append("")
        out.append("Ordered by `w/page` -- weighted damage divided by pages "
                   "of scan, which is where the")
        out.append("next page read pays best rather than which volume is in "
                   "the worst state. "
                   "`--markdown`")
        out.append("without `--by-value` gives the other ordering.")
        out.append("")
    else:
        out.append("## Worst first")
        out.append("")
    head = (["rank", "file", "class", "dpi", "pages", "weighted", "w/page",
             "total"] + cols + ["blind", "stale"])
    out.append("| " + " | ".join(head) + " |")
    out.append("| " + " | ".join(["---:", "---", "---", "---:", "---:",
                                  "---:", "---:", "---:"]
                                 + ["---:"] * len(cols)
                                 + ["---:", "---:"]) + " |")
    for i, d in enumerate(ranked, 1):
        # Weighted, not raw: it is what `--by-value` sorts by, and a column
        # headed `/page` that a sort flag does not agree with is a trap.
        per = (f"{d['score'] / d['pages']:.0f}" if d["pages"] else "")
        got = blind_share(table.get((d["file"], "words"), {}))
        out.append("| " + " | ".join(
            [str(i), f"`{d['file']}`", d["kind"] or "?",
             "" if d["dpi"] is None else str(d["dpi"]),
             str(d["pages"] or ""), str(d["score"]), per, str(d["total"])]
            + [_cell(d["screens"].get(sc, 0)) for sc in cols]
            + [f"{got[2]:.0%}" if got else "",
               str(d["held"]) if d["held"] else ""]) + " |")
    out.append("")
    out.append(f"{len(ranked)} file(s) ranked.")
    out.append("")

    # The lookup table. Deliberately narrow: a reader who wants one volume
    # wants to find it, and repeating thirty columns to let them is how a
    # page stops being read at all.
    out.append("## By volume")
    out.append("")
    out.append("The same files in catalogue order, for looking one up.")
    out.append("")
    out.append("| file | rank | class | dpi | weighted | total | "
               "worst tier present |")
    out.append("| --- | ---: | --- | ---: | ---: | ---: | --- |")
    place = {d["file"]: i for i, d in enumerate(ranked, 1)}
    for d in sorted(ranked, key=lambda d: d["file"]):
        worst = min(d["tiers"]) if d["tiers"] else ""
        out.append("| " + " | ".join(
            [f"`{d['file']}`", str(place[d["file"]]), d["kind"] or "?",
             "" if d["dpi"] is None else str(d["dpi"]),
             str(d["score"]), str(d["total"]),
             f"{worst} -- {TIER_SAID[worst]}" if worst else ""]) + " |")
    out.append("")
    return out


def free_wins(table, stale, stem):
    """The `batch` column, printed apart from the ranking because it is not on
    it: a batchable finding costs no page, so it has no value *per page read*
    -- it is just value. Most of them are one screen that had no row here at
    all until #299, and so appeared in no worklist for as long as it existed.

    Stale rows are left out here too, for the same reason as in `rank`: the
    screen may have written the batch already.
    """
    scope = [r for r in table.values()
             if int(r["batch"]) and (r["file"], r["screen"]) not in stale
             and (stem is None or r["file"] == stem)]
    if not scope:
        return
    print(f"\nNO PAGE READ NEEDED -- {sum(int(r['batch']) for r in scope)} "
          f"finding(s) a batch writes by itself:")
    per = {}
    for r in scope:
        per.setdefault(r["screen"], []).append(r)
    for sc in sorted(per, key=lambda k: -sum(int(r["batch"]) for r in per[k])):
        n = sum(int(r["batch"]) for r in per[sc])
        where = "" if stem else f" in {len(per[sc])} file(s)"
        print(f"  {sc:11} {n:>5}{where}  <- {PHASE.get(sc, '')}")
    print("  Take these first whatever their total: nothing here needs a "
          "render.")


def cmd_sources(args):
    """Fill in `docs/pdf-sources.tsv`. Minutes for the corpus, then free."""
    # The per-page tallies are in the table, so a change to `classify()`'s
    # rule can be applied to them without opening a single PDF again. The
    # six and a half minutes are for counting pages, not for judging them.
    if args.reclass:
        rows = load_sources()
        if not rows:
            sys.exit(f"nothing to reclassify ({SOURCES}): run "
                     f"`survey.py sources --all` first")
        moved = []
        for stem, r in sorted(rows.items()):
            was = r["kind"]
            now = classify(int(r["scanned"]), int(r["digital"]),
                           int(r["plate"]))
            if now != was:
                moved.append(f"{stem} {was} -> {now} "
                             f"(scanned {r['scanned']}, digital "
                             f"{r['digital']}, plate {r['plate']})")
            r["kind"] = now
        save_sources(rows)
        print(f"{len(rows)} row(s) reclassified from the tallies already in "
              f"{SOURCES.name}; {len(moved)} changed:")
        for line in moved:
            print(f"  {line}")
        return 0
    stems = args.stems
    if args.all or not stems:
        stems = sorted(p.stem for p in MD_DIR.glob("*.md")
                       if (PDF_DIR / f"{p.stem}.pdf").exists())
    if not stems:
        sys.exit(f"no PDFs found under {PDF_DIR} -- set ONS_ARCHIVE_DIR")
    fresh, missing = measure_sources(stems)
    rows = load_sources()
    for stem, r in fresh.items():
        rows[stem] = r
    save_sources(rows)
    counts = {}
    for r in fresh.values():
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    print(f"{len(fresh)} file(s) measured into {SOURCES}: "
          + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())))
    if missing:
        print(f"-- {len(missing)} file(s) have no PDF under {PDF_DIR} and so "
              f"no row: " + " ".join(missing[:8])
              + (f" ... (+{len(missing) - 8})" if len(missing) > 8 else ""))
    # A plate-heavy born-digital issue is the case a three-page sample gets
    # wrong, so it is worth printing rather than leaving in the table.
    platey = sorted((r["file"] for r in fresh.values()
                     if r["kind"] == "digital" and r["plate"] >= 5))
    if platey:
        print(f"-- {len(platey)} born-digital file(s) carry 5+ plate pages: "
              + " ".join(platey) + "\n"
              "-- those are the ones a first-pages sample misreads as scans "
              "(see measure_sources).")
    return 0


def cmd_triage(args):
    # In --markdown the document *is* stdout, and every banner below it is
    # `!!` prose written for a terminal -- a filter's summary, a backlog
    # count, a warning about an encoding that is gone. Interleaving the two
    # produces neither a readable warning nor valid Markdown, and the filter
    # banners are printed before the branch that emits the document, so they
    # cannot simply be skipped there.
    #
    # So they go to stderr, where a human running the command still reads
    # them and a pipe or a `--out` never sees them. Closed just before the
    # document is written; `markdown_page` carries what a reader of the page
    # needs from them into the page itself.
    notes = contextlib.ExitStack()
    if getattr(args, "markdown", False):
        notes.enter_context(contextlib.redirect_stdout(sys.stderr))
    table = load()
    if not table:
        sys.exit(f"nothing measured yet: run `survey.py run --all` ({TABLE})")
    marks = staleness(table)
    stale = {(r["file"], r["screen"]): r for r in stale_rows(table)}
    # The rows a *shared* input outran, held apart from `stale` and left in
    # the ranking -- `stale_rows()`'s docstring has the reasoning. What
    # triage owes them is a line saying how many and how to refresh them,
    # because nothing else in this output would show a count that is wrong by
    # a dictionary word. #365.
    shared = {k: v for k, v in marks.items() if v[0] == "input"}
    # `table` is narrowed below by --scans/--digital, and the gap count must
    # not be: a row the filter removed is a row that exists. Hold the whole
    # table and the files in view separately, and ask each of them for what it
    # alone can answer.
    measured, in_view = table, None

    # Scanned paper and the publisher's own PDF are different work, not
    # different amounts of it: on a born-digital file the text layer is
    # authoritative and a finding is a question about extraction, so ranking
    # the two together ranks unlike things. `docs/pdf-sources.md`, "What it
    # changes". Narrowing happens here, before anything is counted, so every
    # total printed below is a total of what was asked for.
    if args.scans and args.digital:
        sys.exit("--scans and --digital are opposites; pick one")
    # Not in file mode: there the file was named, and narrowing it to nothing
    # would answer a question about one file by pretending it does not exist.
    want = None if args.file else \
        ("scan" if args.scans else ("digital" if args.digital else None))
    # One read of a TSV, opening no PDF, so it happens whether or not a filter
    # asked for it: the `dpi` column below is printed for every ranked file,
    # and a reader who has to pass a flag to see why a file is where it is
    # will not pass it.
    sources = load_sources()
    lo, hi = (None, None) if args.file else (args.dpi_min, args.dpi_max)
    if (want or lo is not None or hi is not None) and not sources:
        sys.exit(f"no source measurement yet ({SOURCES}): run "
                 f"`survey.py sources --all` once -- it opens every page "
                 f"of every PDF, so about 90 seconds for the corpus.")
    if want:
        keep = {f for f, r in sources.items() if r["kind"] == want}
        in_view = keep
        unknown = sorted({f for f, _sc in table} - set(sources))
        table = {k: r for k, r in table.items() if k[0] in keep}
        stale = {k: r for k, r in stale.items() if k[0] in keep}
        shared = {k: v for k, v in shared.items() if k[0] in keep}
        print(f"-- {want.upper()} ONLY: {len(keep)} of {len(sources)} "
              f"classified file(s) ({SOURCES.name}). The rest are left out "
              f"entirely,\n"
              f"-- counts below included. A born-digital finding is a "
              f"question about extraction, not\n"
              f"-- about reading: docs/pdf-sources.md, \"What it changes\".")
        # Two kinds of unclassified, and only one of them is a backlog: a
        # file with no PDF under ONS_ARCHIVE_DIR can never be classified,
        # and telling somebody to measure it would waste the trip (#300's
        # lesson, one table over).
        noscan = [f for f in unknown if not (PDF_DIR / f"{f}.pdf").exists()]
        todo = [f for f in unknown if f not in set(noscan)]
        if todo:
            print(f"!! {len(todo)} file(s) in {TABLE.name} have no row in "
                  f"{SOURCES.name} and are left out\n"
                  f"!! on no evidence: " + " ".join(todo[:6])
                  + (f" ... (+{len(todo) - 6})" if len(todo) > 6
                     else "") + f". Run `survey.py sources --all`.")
        if noscan:
            print(f"-- {len(noscan)} file(s) have no PDF under {PDF_DIR} at "
                  f"all, so cannot be classified\n"
                  f"-- either way and are left out: " + " ".join(noscan[:6])
                  + (f" ... (+{len(noscan) - 6})" if len(noscan) > 6
                     else "") + ".")
        if not table:
            sys.exit(f"no {want} file has a row with work in {TABLE}")

    # Resolution narrows the same way the class does, and for the same reason
    # it is a filter rather than a weight: see "Resolution is reported, not
    # weighted" in triage-corpus/SKILL.md. A band is a way of asking for one
    # kind of work -- the low-resolution scans, where only an eye will ever
    # settle anything, or the high-resolution ones, where a screen's silence
    # can be believed and a second encoding is worth building.
    if lo is not None or hi is not None:
        if lo is not None and hi is not None and lo > hi:
            sys.exit(f"--dpi-min {lo} is above --dpi-max {hi}: no file can "
                     f"match")
        keep, flat, nodpi = set(), [], []
        for f in sorted({f for f, _sc in table}):
            d = scan_dpi(sources, f)
            if d is None:
                nodpi.append(f)
            elif not d:
                flat.append(f)
            elif in_dpi_band(d, lo, hi):
                keep.add(f)
        # `keep` is drawn from `table`, which the class filter has already
        # narrowed, so this intersects with `in_view` by construction.
        in_view = keep
        table = {k: r for k, r in table.items() if k[0] in keep}
        stale = {k: r for k, r in stale.items() if k[0] in keep}
        shared = {k: v for k, v in shared.items() if k[0] in keep}
        band = (f"{lo}-{hi}" if lo is not None and hi is not None
                else (f"{lo}+" if hi is None else f"up to {hi}"))
        print(f"-- {band} DPI ONLY: {len(keep)} file(s), by the scan's own "
              f"resolution ({SOURCES.name}). The\n"
              f"-- rest are left out entirely, counts below included.")
        # The two filters are one axis each, and a resolution is not a class:
        # a born-digital file carrying 144dpi plates is in this band without
        # being the kind of work the band was asked for.
        mixed = sum(1 for f in keep
                    if sources.get(f, {}).get("kind") == "digital")
        if mixed:
            print(f"-- {mixed} of them are born-digital, where the text layer "
                  f"is the authority and the\n"
                  f"-- resolution bounds nothing: a band is a resolution, not "
                  f"a class. Add --scans for\n"
                  f"-- scanned paper only.")
        if flat:
            print(f"-- {len(flat)} file(s) measured 0 dpi -- no page carries "
                  f"a covering raster at all -- and are\n"
                  f"-- left out of both bands: a file with no scan is not a "
                  f"bad scan. --digital asks for\n"
                  f"-- the class; this asks for the resolution.")
        if nodpi:
            print(f"!! {len(nodpi)} file(s) have no dpi measured and are left "
                  f"out on no evidence: "
                  + " ".join(nodpi[:6])
                  + (f" ... (+{len(nodpi) - 6})" if len(nodpi) > 6 else "")
                  + f"\n!! Run `survey.py sources --all`.")
        if not table:
            sys.exit(f"no file in that dpi band has a row with work in "
                     f"{TABLE}")

    # The published page, and nothing else on stdout. It branches here --
    # above every banner below -- because those banners are `!!` prose for a
    # terminal, and interleaving them with a Markdown document would produce
    # neither. What a reader of the page needs from them is carried into it
    # by `markdown_page` under "What this page does not know".
    if getattr(args, "markdown", False):
        if args.file:
            sys.exit("--markdown is the corpus view; --file is one file's "
                     "worklist in prose. Pick one.")
        _ranked, skipped = rank(table, stale)
        notes.close()
        ranked = damage(table, stale, sources, args.by_value)
        page = markdown_page(ranked, table, sources, stale, shared, skipped,
                             args.by_value)
        text = "\n".join(page) + "\n"
        if args.out:
            dest = Path(args.out)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            # On stderr: stdout is the document even when it went to a file,
            # so a caller piping one is never surprised by a status line.
            print(f"wrote {dest} -- {len(page)} line(s), "
                  f"{len(ranked)} file(s) ranked", file=sys.stderr)
        else:
            sys.stdout.write(text)
        return 0

    # Said first, and before any number is interpreted. A ranking drawn from
    # rows their file has outrun is worse than no ranking: it sends somebody
    # confidently at work that is already done, which is what #256 was about.
    if args.file:
        mine = {k: r for k, r in stale.items() if k[0] == args.file}
        here = [k for k in table if k[0] == args.file]
        if mine:
            print(f"!! {args.file}: {len(mine)} of {len(here)} row(s) are "
                  f"STALE -- the file was edited after they were measured, so\n"
                  f"!! their counts cannot be trusted in either direction (a "
                  f"0 from before the edit\n"
                  f"!! is not evidence of anything either). Refresh before "
                  f"reading anything below:\n"
                  f"!!     survey.py run {args.file} --stale")
            print(f"!! stale here: "
                  + " ".join(sorted(sc for _f, sc in mine)) + "\n")
        elif here:
            print(f"-- {args.file}: all {len(here)} row(s) are newer than the "
                  f"file's last edit.\n")
        theirs = sorted(sc for f, sc in shared if f == args.file)
        if theirs:
            print(f"!! {args.file}: {len(theirs)} row(s) were measured before "
                  f"something their screen reads\n"
                  f"!! last changed -- a word list, a verdict table, or the "
                  f"screen's own source. The\n"
                  f"!! text is the same, so they are still read below, but "
                  f"each count is off by\n"
                  f"!! whatever that change was worth:\n"
                  f"!!     survey.py run {args.file} --stale\n"
                  f"!! inputs moved under: " + " ".join(theirs) + "\n")
    else:
        if stale:
            files = sorted({f for f, _sc in stale})
            print(f"!! {len(stale)} of {len(table)} row(s) are STALE, across "
                  f"{len(files)} file(s): their file was\n"
                  f"!! edited after they were measured. They are LEFT OUT of "
                  f"the ranking below, so\n"
                  f"!! a file with stale rows scores lower than it should. "
                  f"Refresh them first:\n"
                  f"!!     survey.py run --stale          "
                  f"# survey.py show --stale to see them")
        if shared:
            files = sorted({f for f, _sc in shared})
            print(f"!! {len(shared)} further row(s), across {len(files)} "
                  f"file(s), were measured before\n"
                  f"!! something their screen reads last changed -- a word "
                  f"list, a verdict table, or\n"
                  f"!! its own source. Those stay IN the ranking, since a "
                  f"shared input moves a count\n"
                  f"!! by what the change was worth and not without bound, "
                  f"and the same command\n"
                  f"!! refreshes them:\n"
                  f"!!     survey.py run --stale          "
                  f"# survey.py show --stale to see them")
        # Against `measured`, not `table`: `unmeasured` reports the pairs a
        # table has no row for, so handing it a filtered table reports every
        # row the filter took out as never measured. With --scans that read
        # 1,615 pairs and a 1,166-pair backlog where the table held 484 and
        # 50 -- a 23x overstatement, in the banner whose whole job is to stop
        # somebody acting on a number that reads high.
        gaps = [(f, sc) for f, sc in unmeasured(measured)
                if in_view is None or f in in_view]
        backlog = [(f, sc) for f, sc in gaps
                   if sc not in NEEDS_SECOND
                   or (SECOND_DIR / f / f"{f}.ou.md").exists()]
        print(f"-- {len(gaps)} (file, screen) pair(s) have no row at all, "
              f"{len(backlog)} of them a backlog\n"
              f"-- rather than a screen with no oracle. A gap is not a count "
              f"of 0 (#300):\n"
              f"--     survey.py show --unmeasured")
        orph = orphaned(table)
        if orph:
            n = sum(int(table[k]["rows"]) for k in orph)
            files = sorted({f for f, _sc in orph})
            # Split by count, because the two halves say different things to
            # somebody deciding where to work. A row with findings is work
            # nobody can start; a row reading 0 is a screen that was never
            # really asked, wearing the one answer that stops anybody asking
            # again. The second needs saying even when it is the whole of it.
            print(f"!! {len(orph)} row(s) on {len(files)} file(s), "
                  f"{n} finding(s), were measured against a second\n"
                  f"!! encoding that is NOT on disk now, so those screens "
                  f"exit 2 today and the counts\n"
                  f"!! can be neither confirmed nor worked. They are counted "
                  f"in the ranking and\n"
                  f"!! flagged there. Nothing here can confirm them until "
                  f"another encoding of those\n"
                  f"!! pages exists, and making one is a manual step outside "
                  f"this tool: OFFER to have\n"
                  f"!! one made before any page is read on these files. Do "
                  f"not assemble one out of\n"
                  f"!! whatever is lying beside {SECOND_DIR} -- an "
                  f"intermediate file's presence is not\n"
                  f"!! evidence that the run behind it was sound "
                  f"(#309, #323).")
            blank = sorted(k for k in orph if not int(table[k]["rows"]))
            if blank:
                bf = sorted({f for f, _sc in blank})
                print(f"!! {len(blank)} of them read 0 -- "
                      + ", ".join(f"{f} {sc}" for f, sc in blank[:6])
                      + ("..." if len(blank) > 6 else "")
                      + f"\n!! -- which is NOT a clean screen on "
                      f"{len(bf)} file(s): it is the count from a run whose\n"
                      f"!! oracle has since gone, and nothing has asked those "
                      f"screens since. Treat them as\n"
                      f"!! unmeasured (#300) and offer an encoding before "
                      f"reporting any of it clean.")

    if args.file:
        return triage_file(args, table, stale, sources)

    free_wins(table, stale, None)
    ranked, skipped = rank(table, stale)
    print(f"\nVALUE PER PAGE READ -- render findings / pages of scan. "
          f"See rank() for the reasoning.")
    print(f"{'file':22} {'pages':>5} {'dpi':>5} {'render':>7} {'/page':>6} "
          f"{'scr':>4}  leading screens")
    orph = orphaned(table)
    weak = []
    for score, f, total, pages, src, screens in ranked[:args.top]:
        lead = ", ".join(f"{sc} {n}" for sc, n in
                         sorted(screens.items(), key=lambda kv: -kv[1])[:3])
        mark = "*" if src != "scan" else " "
        held = sum(1 for _f, sc in stale if _f == f)
        # The score counts these, so say which part of it cannot be started.
        dead = sum(n for sc, n in screens.items() if (f, sc) in orph)
        # Printed, never multiplied in. An empty cell is "nobody measured" and
        # a `0` is "no raster page", exactly as in the table it comes from.
        d = scan_dpi(sources, f)
        # The warning below is about pixels being the only witness, so it is
        # not said of a born-digital file: there the text layer is
        # authoritative, a finding is a question about extraction rather than
        # about reading, and the resolution of whatever images the file does
        # carry bounds none of that. The number is still printed -- its plate
        # pages are that resolution -- but it is not evidence of blindness.
        # `docs/pdf-sources.md`, "What it changes".
        if d and d <= DPI_WEAK and sources.get(f, {}).get("kind") != "digital":
            weak.append(f"{f} {d}")
        print(f"{f:22} {pages:>4}{mark} {'' if d is None else d:>5} "
              f"{total:>7} {score:>6.1f} "
              f"{len(screens):>4}  {lead}"
              + (f"  (+{held} stale, not counted)" if held else "")
              + (f"  [+{dead} needs the oracle rebuilt]" if dead else ""))
    print(f"-- {len(ranked)} file(s) ranked"
          + (f"; {len(skipped)} skipped for want of a page count "
             f"({', '.join(f for f, _w in skipped[:4])})" if skipped else ""))
    if any(src != "scan" for _s, _f, _t, _p, src, _b in ranked[:args.top]):
        print("-- * page count came from the file's own page-start markers, "
              "which under-count on\n"
              "-- 29 of 262 files; that flatters the score. Set "
              "ONS_ARCHIVE_DIR to use the scan.")
    print("-- then read the file: survey.py triage --file "
          + (ranked[0][1] if ranked else "<STEM>"))
    # The one blind spot the table *can* now see, said about the files a
    # reader is actually looking at. A `words` count covering a fraction of a
    # file is not the same evidence as one covering all of it, and the
    # ranking's own arithmetic -- findings per page -- cannot express that:
    # the findings are real, the silence beside them is what is unmeasured.
    # Reported, not weighted. Whether it should move a file's rank is the
    # question #357 is asking of `dpi`, and the two want deciding together.
    loud = []
    for _score, f, _t, _p, _src, _screens in ranked[:args.top]:
        got = blind_share(table.get((f, "words"), {}))
        if got and got[2] >= BLIND_LOUD:
            loud.append(f"{f} {got[2]:.0%}")
    if loud:
        print(f"-- the second encoding had no counterpart for this share of "
              f"these files, so their\n"
              f"-- `words` count is a sample rather than a reading of the "
              f"whole text (#362):\n"
              f"--   " + ", ".join(loud))
    if weak:
        print(f"-- these are {DPI_WEAK} dpi or under, which is the ceiling on "
              f"every screen that reads pixels\n"
              f"-- and on anything a second encoding could ever have found "
              f"(docs/pdf-sources.md, \"The\n"
              f"-- scan's own resolution\"):\n"
              + "".join(f"--   " + ", ".join(weak[i:i + 4]) + "\n"
                        for i in range(0, len(weak), 4))
              + f"-- So their counts are a floor and their silences are "
              f"weak: a low `words` or `glyphs`\n"
              f"-- count here is not a clean file, and only a page read will "
              f"settle it. Resolution is\n"
              f"-- NOT in the score -- triage-corpus/SKILL.md, \"Resolution "
              f"is reported, not weighted\".")
    print("-- a clean screen is weak evidence: the blind spots this table "
          "cannot see are listed\n"
          "-- in .claude/skills/triage-corpus/SKILL.md, \"What the table "
          "cannot see\".")
    return 0


def triage_file(args, table, stale, sources):
    """One file, in dependency order, with the order read out in prose."""
    stem = args.file
    show = argparse.Namespace(file=stem, screen=None, stale=False,
                              unmeasured=False, top=len(SCREENS))
    print()
    cmd_show(show)

    pages, src = page_count(stem)
    live = {sc: int(r["rows"]) for (f, sc), r in table.items()
            if f == stem and (f, sc) not in stale and int(r["rows"])}
    total = sum(live.values())
    print()
    # Only the rows this file has not outrun -- so where some are stale, the
    # reading below is of a *subset* of the table above it, and has to say so
    # rather than quietly disagree with the totals a reader just saw.
    mine = sum(1 for f, _sc in stale if f == stem)
    if mine:
        print(f"-- reading only the {len(live)} trustworthy row(s) with work; "
              f"the {mine} stale row(s) above are\n"
              f"-- left out, so the numbers below are a FLOOR and the corpus "
              f"rank is meaningless until\n"
              f"-- `survey.py run {stem} --stale` has been run.")
    # Said here too, because this is where somebody arrives to start work:
    # a screen whose oracle is gone cannot be run at all today.
    orph = {sc for f, sc in orphaned(table) if f == stem}
    if orph:
        n = sum(live.get(sc, 0) for sc in orph)
        # A screen here with no findings is not absent from the file's work:
        # it is a 0 that no longer has anything behind it.
        blank = sorted(sc for sc in orph if not live.get(sc, 0))
        if blank:
            print(f"!! " + ", ".join(blank) + f" read 0 against "
                  f"{stem}.ou.md, which is not on disk\n"
                  f"!! now -- so that 0 is NOT a clean screen. It is the "
                  f"answer from a run whose\n"
                  f"!! oracle has since gone, and nothing has asked those "
                  f"screens again. Treat them as\n"
                  f"!! unmeasured (#300): ASK whether another encoding should "
                  f"be made, and do not\n"
                  f"!! record this file as checked for them (#309, #323).")
        with_work = sorted(sc for sc in orph if live.get(sc, 0))
        if with_work:
            print(f"!! {n} of those finding(s) -- "
                  + ", ".join(with_work) + f" -- were measured against\n"
                  f"!! {stem}.ou.md, which is not on disk now. Those "
                  f"screens exit 2 until another\n"
                  f"!! encoding of these pages exists -- ASK whether one "
                  f"should be made before reading\n"
                  f"!! a page here, and do not build it from what is lying "
                  f"beside the corpus (#309,\n"
                  f"!! #323). The rest of the file is workable now.")
    if pages and total:
        ranked, _ = rank(table, stale)
        place = next((i for i, t in enumerate(ranked, 1) if t[1] == stem), None)
        print(f"-- {pages} page(s) ({src}), {total} render finding(s) in "
              f"{len(live)} screen(s): {total / pages:.1f} per page"
              + (f", {place} of {len(ranked)} in the corpus" if place else ""))
    elif not pages:
        print(f"-- no page count ({src}), so no value-per-page-read score")
    # After the score and before the phases: it changes how every count above
    # should be read, and it changes none of them.
    dpi = scan_dpi(sources, stem)
    kind = sources.get(stem, {}).get("kind", "")
    if dpi and kind == "digital":
        print(f"-- born-digital, with its images at {dpi} dpi: the text layer "
              f"is the authority here, so\n"
              f"-- that resolution bounds nothing above it. "
              f"docs/pdf-sources.md, \"What it changes\".")
    elif dpi and dpi <= DPI_WEAK:
        print(f"-- the scan itself is {dpi} dpi. That is the ceiling on every "
              f"screen that reads pixels\n"
              f"-- and on any second encoding of these pages, so the counts "
              f"above are a FLOOR and a low\n"
              f"-- one is not a clean file -- only a page read settles what "
              f"the pixels cannot carry.\n"
              f"-- docs/pdf-sources.md, \"The scan's own resolution\".")
    elif dpi:
        print(f"-- the scan itself is {dpi} dpi, enough for a screen's "
              f"silence to be worth something.")
    elif dpi == 0:
        print(f"-- no page here carries a covering raster (0 dpi): there is "
              f"no scan to out-resolve.")
    else:
        print(f"-- no dpi measured for this file ({SOURCES.name}), so nothing "
              f"here says how much of its\n"
              f"-- damage a screen could have found: `survey.py sources "
              f"{stem}`.")

    # The phases, in ORDER, with the screens that actually have work in each.
    # Their names and their order are not restated here -- `docs/skill-list.md`
    # "Order of operations" owns that, and a coordinator that paraphrases it
    # is a coordinator that goes out of date.
    phases = {}
    for sc in ORDER:
        if sc in live:
            phase = PHASE.get(sc, "unphased").split(" -- ")[0].split(" (")[0]
            phases.setdefault(phase, []).append(f"{sc} {live[sc]}")
    for phase, items in phases.items():
        print(f"--   {phase:36} " + ", ".join(items))
    if phases:
        print("-- Work it top to bottom, not worst-first: several of these "
              "screens cannot see their own\n"
              "-- damage while another kind is still in place -- an unsplit "
              "list hides its labels from\n"
              "-- `markers`, and script garble hides the markers inside it. "
              "docs/skill-list.md,\n"
              "-- \"Order of operations\".")
        free_wins(table, stale, stem)
    else:
        print("-- no screen on this file reports work.")
    # Printed either way, and last. A file whose every screen reads 0 is the
    # one most likely to be mistaken for a finished file, and a file with work
    # still has damage no row here counts.
    print("-- A clean screen is weak evidence. What this table cannot see is "
          "listed in\n"
          "-- .claude/skills/triage-corpus/SKILL.md, \"What the table cannot "
          "see\".")
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="measure files into the table")
    r.add_argument("stems", nargs="*")
    r.add_argument("--all", action="store_true", help="every file with a scan")
    r.add_argument("--screens", help="comma-separated subset of "
                                     + ",".join(SCREENS))
    r.add_argument("--refresh", action="store_true",
                   help="re-measure files already in the table")
    r.add_argument("--stale", action="store_true",
                   help="only the rows an edit has outrun -- their own "
                        "Markdown, or a word list, verdict table or screen "
                        "source they read (implies --refresh)")
    r.set_defaults(func=cmd_run)
    s = sub.add_parser("show", help="read the table")
    s.add_argument("--screen")
    s.add_argument("--file")
    s.add_argument("--stale", action="store_true",
                   help="only rows outrun by an edit: to their file, or to "
                        "something their screen reads")
    s.add_argument("--unmeasured", action="store_true",
                   help="file/screen pairs with no row at all -- never "
                        "measured, which is not the same as measured at 0")
    s.add_argument("--top", type=int, default=25)
    s.set_defaults(func=cmd_show)
    t = sub.add_parser("triage", help="where the next page read pays best; "
                                      "reads the table, writes nothing")
    t.add_argument("--file", help="one file, in dependency order, with the "
                                  "order read out in prose")
    t.add_argument("--top", type=int, default=10)
    t.add_argument("--scans", action="store_true",
                   help="rank only files that are scanned paper, leaving out "
                        "the born-digital quarter of the corpus")
    t.add_argument("--digital", action="store_true",
                   help="the complement of --scans: born-digital files only")
    t.add_argument("--dpi-min", type=int, metavar="N",
                   help="rank only files whose scan is N dpi or better -- "
                        "where a screen's silence is worth something, and "
                        "where a second encoding is worth building")
    t.add_argument("--dpi-max", type=int, metavar="N",
                   help="the low-resolution scans: N dpi or under, where only "
                        "a page read will ever settle anything. Files "
                        "measured at 0 dpi (no raster page) are in neither "
                        "band")

    t.add_argument("--markdown", action="store_true",
                   help="the whole ranking as one Markdown document, worst "
                        "first, one column per screen -- the published "
                        "corpus-status page. Writes nothing but the "
                        "document to stdout")
    t.add_argument("--by-value", action="store_true",
                   help="with --markdown, order by weighted damage per page "
                        "of scan -- where the next page read pays best -- "
                        "instead of worst volume first")
    t.add_argument("--out", metavar="PATH",
                   help="with --markdown, write the document there instead "
                        f"of stdout; the published page is "
                        f"{STATUS_PAGE.relative_to(ROOT)}")
    t.set_defaults(func=cmd_triage)
    p = sub.add_parser("sources", help="measure which files are scanned "
                                       "paper and which are born-digital")
    p.add_argument("stems", nargs="*")
    p.add_argument("--all", action="store_true",
                   help="every file in jons/ that has a PDF")
    p.add_argument("--reclass", action="store_true",
                   help="re-apply classify() to the page tallies already in "
                        "the table, opening no PDF")
    p.set_defaults(func=cmd_sources)
    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
