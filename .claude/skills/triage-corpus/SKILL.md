---
name: triage-corpus
description: Say where the next page read should go — across the whole `jons/` corpus, or inside one file — by reading the survey table (`docs/screens.tsv`) and git metadata, and nothing else. Reports which rows are too stale to trust, which findings a batch can write with no render at all, which files pay back the most findings per page opened, what one file needs and in what order, and which damage no screen in the table can see. Use when the user asks what to work on next, which file to pick, where the big wins are, whether the table can be trusted, or what a given file still needs. Read-only: it never renders a page, never re-measures, and never edits a file.
---

# Triaging the corpus

Every screen in this repo writes its count into `docs/screens.tsv`, and in
practice nobody reads it. The damage that gets reported is the damage a reader
can see unaided in the bare Markdown — letter-level garble — so `fix-ocr` is
the skill most often asked for, while a flattened table, an unsplit list and a
dropped heading sit in the table for weeks with nobody looking. This skill's
only job is to turn that table into one answer: *spend the next page read
here.*

It owns no repair. It names the skill and points at the order; everything
about how a repair is actually done belongs to the skill that does it and to
`docs/skill-list.md`, "Order of operations".

## It reads. It measures nothing and renders nothing.

```sh
.claude/skills/shared/survey.py triage                 # corpus
.claude/skills/shared/survey.py triage --scans         # scanned paper only
.claude/skills/shared/survey.py triage --scans --dpi-max 150
                                                       # low-resolution scans
.claude/skills/shared/survey.py triage --dpi-min 200   # ... and the rest
.claude/skills/shared/survey.py triage --file <STEM>   # one file
.claude/skills/shared/survey.py triage --markdown      # the whole ranking,
                                                       # worst volume first
.claude/skills/shared/survey.py triage --markdown --by-value
                                                       # ... best page read first
.claude/skills/shared/survey.py triage --markdown --out <PATH>
                                                       # write the report
```

The last one is the only thing here that writes, and it writes a **generated
report**, never a corpus file and never one of the measurement tables. The
default terminal view is unchanged: a top-10 by value per page read.

Both read `docs/screens.tsv`, one `git log` over `jons/`, and each candidate
scan's page count — which opens no page and rasterises nothing, so the corpus
view costs well under a second. Export `ONS_ARCHIVE_DIR` anyway: without it the
page count falls back to the file's own `page-start` markers, which under-count
wherever a file's markers are incomplete, and an under-count flatters the score.

Three things this skill must never do, because each is somebody else's job and
each is expensive:

- **Re-measure.** `survey.py run` costs minutes a file. Triage reports *that* a
  row needs refreshing; it does not refresh it.
- **Render a page.** The page read is the budget being allocated. Spending one
  to decide where to spend one is the whole mistake.
- **Edit anything under `jons/`.** Triage produces a recommendation, not a
  repair.

## Scanned paper and born-digital are different work, not different amounts

About a quarter of the corpus is the publisher's own PDF rather than a
photograph of paper, and there the text layer is authoritative: a `glyphs` or
`markers` finding is a question about *extraction*, not about reading, and
settling it usually needs no render at all. Ranking the two halves together
therefore ranks unlike things on one axis. `--scans` and `--digital` narrow the
ranking to one of them, before anything is counted, so every total printed is a
total of what was asked for.

The classification lives in `docs/pdf-sources.tsv`, measured by `survey.py
sources --all`; `docs/pdf-sources.md` is the prose over the same facts, and it
is the better read for *what changes* on a born-digital file. A file in
`screens.tsv` with no row there is reported and left out, rather than silently
assumed to be either.

**Measure it per page, and never from a sample.** A born-digital issue whose
early pages carry image-only plates reads as a scan from the first three pages
— which is how `fix-ocr/scripts/classify_source.py` came to call six
born-digital files `SCAN`, and why `survey.py sources` opens every page
instead. That script now reads this table too, so there is one answer in the
repo rather than two that can drift.

**Then weigh the pages, rather than asking whether any page is a scan.** That
second rule is as easy to get wrong as the first, and in the same corpus: a
born-digital issue carrying one full-page Spink advert has one raster page with
text over it, and "any scanned page wins" hands the whole issue the wrong
class on the strength of an advertisement. `classify()` takes whichever kind of
text page there are more of, and the per-page tallies stay in the table beside
the verdict so a mixed file can be seen to be mixed. Changing that rule costs
nothing: `survey.py sources --reclass` re-judges the stored tallies without
opening a PDF.

## The published report, and the two orderings

`--markdown` is the whole ranking as one document: every file, one row, one
column per screen, plus the source class, the scan resolution, the `words`
screen's blind share and the count of rows held out as stale. It is meant to
be committed and published, so that somebody who will never run this tool can
read which volume is next and what is wrong with it.

Two orderings, because they answer different questions and both get asked:

| | question | sorted by |
| --- | --- | --- |
| default | which volume is in the **worst state** | `weighted`, the tier-weighted finding total |
| `--by-value` | where the **next page read** pays best | `w/page`, that score divided by pages of scan |

The default does not divide by pages, deliberately: a long file with a lot of
damage *is* in a worse state than a short one with a little, and that is the
question a reader of the page is asking. `rank()`'s own per-page reasoning is
unchanged and still drives the terminal view.

### Not every finding is worth the same, and the weights say so

`rank()` weighs every finding 1 and argues for it — a page read retires
whatever is on the page, whichever screen found it. That is right for "where
does the next read pay best" and wrong for "which volume is worst", so
`damage()` carries a second formula beside it rather than amending the first.

The tiers and their weights are `TIER` and `TIER_WEIGHT` in
`shared/survey.py`, with the derivation written beside them. They are a first
cut and are meant to be edited; what matters is that they are in one place and
that the page prints the per-screen counts beside the score, so a reader can
see what the weighting did.

A screen with no entry in `TIER` is weighed as the middle tier rather than
dropped — add it a line when a new screen gets a row.

### Regenerating it

```sh
.claude/skills/shared/survey.py triage --markdown --out <PATH>
```

The report carries its generation date and the count of rows left out as
stale. It carries no staleness *gate*, on purpose: a full re-measure costs
over an hour, the screens change often, and a small change to one screen must
not invalidate the whole page. **The numbers do not have to be exactly
right** — the report is a guide for the cleaning process, not a claim of
record. Re-measure from the current screens before publishing a refresh, and
otherwise leave it alone.

This is also why the counts are allowed here at all. The rule that keeps
measured figures out of Markdown is about hand-written prose that nobody
re-measures, and about the corpus files themselves, where a count is payload
that every later pass pays to read. A generated report is the destination that
rule exists to protect.

## Lead with the stale count, before any number is interpreted

A ranking drawn from rows whose file has moved on is worse than no ranking: it
sends somebody confidently at work that is already done. So the stale count is
the first line of output in both modes, and it is the first thing to say out
loud.

Three properties of staleness that change how it has to be reported:

- **A stale `0` is not evidence of anything.** A file edited since it was
  measured is as likely to have *acquired* findings as lost them, so `show
  --stale` lists rows measured clean too, and so must any reading of them.
- **Finding stale rows is free** — one `git log`, no rendering — so there is no
  cost argument for skipping the check, ever.
- **Two kinds, and they are different claims (#365).** A row is outrun either
  by *its own text* — the Markdown was edited, so the count could be anything —
  or by a *shared input*: a word list, a verdict table, or the screen's own
  source moved while the file held still, so the same text would be judged
  differently today. Say which kind when reporting a count; `triage` prints
  them as separate banners and `show --stale` names the path in an `outrun by`
  column.

`triage` excludes stale rows from the ranking by *row*, not by file, because a
file is not all-or-nothing: its remaining rows are still measurements. A file
with stale rows therefore scores lower than it should, and the output marks how
many of its rows were held back. In file mode, where some of a file's rows are
stale, the prose reading covers only the trustworthy ones and says so — the
numbers are a floor and the corpus rank is meaningless until
`survey.py run <STEM> --stale` has been run.

Only the *file*-stale rows are held back that way. A shared-input row stays in
the ranking, because a dictionary word or an `exceptions.tsv` row moves a count
by what that change was worth rather than without bound — and holding them back
would empty the ranking on the day a word is added, which is the day somebody
is working the corpus hardest. `stale_rows()`'s docstring carries that
reasoning. Report them as a caveat on the numbers, with the refresh command,
not as a reason to withhold the reading.

## The ranking: findings per page opened

`survey.py show` sorts by raw finding count. That is the wrong order for
deciding where to go next, because a count is not a cost. The formula `triage`
uses instead, with its reasoning, is in `rank()`'s docstring in
`.claude/skills/shared/survey.py`; read that before quoting the numbers. In
short:

> **score = the file's render findings / the file's pages.** A finding is not a
> unit of cost; a page opened and looked at is — `shared/render_budget.py`
> measured why: a full page saturates the vision model's image cap, so it costs
> about the same whatever DPI is asked for. A page read settles every finding
> on that page at once, whichever screen found it, so a pass that opens each of
> a file's pages once retires all of its findings, and findings÷pages is
> literally findings retired per page opened.

Three things to carry when reporting it:

- **Screens are summed per file, not ranked separately.** Their sharing of one
  render is the lever — it is why a file with fifteen screens reporting beats a
  file with one — and a per-screen ranking throws it away.
- **Every finding weighs 1, and that is the formula's weak point.** A `words`
  finding arrives with a proposed reading attached; a `figures` finding needs
  somebody's judgement. The table records no cost per finding, so nothing can
  weigh them apart. That is why the leading screens are printed beside each
  score — read them, and do not read the score past its first significant
  figure.
- **`batch` is not in the numerator** and is reported above the ranking
  instead, because a finding that needs no page has no value *per page read*.

## Resolution is reported, not weighted

`docs/pdf-sources.tsv` carries one measurement that is not about class: the
scan's own `dpi`. It is the pixels the page was scanned at, and therefore the
ceiling on every screen that reads pixels and on any second encoding of those
pages -- nothing downstream can recover detail the scanner never took, and
resampling does not invent it (`docs/pdf-sources.md`, "The scan's own
resolution"). `triage` prints it beside every ranked file, names the files at
or under `DPI_WEAK`, and says it in the per-file view. It does **not** enter
the score.

That was a decision (#357), and these are its reasons rather than its numbers
-- re-derive those by joining `cut -f1,2,7 docs/pdf-sources.tsv` against
`docs/screens.tsv` and comparing medians by band:

- **Where a resolution factor would be safe it would change nothing.** The
  low-resolution scans carry orders of magnitude more `words` and `glyphs`
  findings than the rest, so nearly all of them already stand at the top of
  the ranking on their counts alone. Multiplying a score that is already first
  does not move it.
- **Where it would act, it would act on the wrong files.** The low-resolution
  scans that rank *low* are the ones that have already been taken through the
  screens -- check any of them with `git log -- jons/<STEM>.md` before
  believing this. A factor on findings-per-page would send the next page read
  back to files that have already had one.
- **There is no coefficient to weight with.** A weight claims how many
  findings an eye adds per page on a poor scan beyond what the screens
  reported, and neither table measures that. A factor chosen to look about
  right is an invention wearing a number.
- **It is not a fact about cost.** The score is findings retired per page
  opened. Resolution does not change how many findings a page read retires; it
  changes how much of the page's damage the screens were ever in a position to
  report. That is the same kind of fact as the `blind` column (#362) -- a
  statement about coverage, not about work -- and it is handled the same way.

What resolution does change is how the counts should be *read*, and the two
directions are opposite:

- **A low-resolution file's counts are a floor and its silences are weak.** A
  small `words` or `glyphs` count there is as consistent with damage no screen
  could see as with a clean file, and only a page read tells them apart. Never
  report such a file as clean on its rows.
- **A high-resolution file's silence is worth something.** Where the pixels
  support the screens, a row of zeroes is evidence -- still weak, but
  evidence -- and that is the half where a pixel-reading screen is worth
  building at all.

`--dpi-min` and `--dpi-max` select the two halves, on the model of `--scans`
and `--digital`: a band is a way of asking for one kind of work rather than
for a different amount of it. A file measured at `0` dpi has no covering
raster at all -- a file with no scan is not a bad scan -- so it falls in
neither band, and `--digital` is the filter for those. The two axes compose
and should be, because a band is a resolution and not a class: a born-digital
issue carrying low-resolution plates sits in the low band while its text layer
is still the authority over every word in it, so `--scans --dpi-max <N>` is
the one that means "the scans where only an eye will settle anything".

## The free wins go first

The `batch` column is a count of findings the screen itself can write, with no
render and nobody's eyes. Report them before the ranking and recommend them
whatever their total — the ratio that makes everything else a judgement call
does not apply.

**It means "needs no render", not "safe to apply blind",** and the phase note
printed beside each row is where a screen says what its own batch column rests
on. Recommending the work is not the same as recommending it unrehearsed:
`docs/running-a-pass.md`, "Rehearse a mutating `fix` on a copy", and the
measurement that follows it. The `italics` column is the live case — it rests
on the PDF font layer being evidence about what was emphasised, and #477 is
measuring where that premise fails.

They used to be nearly all one screen, and the reason is worth repeating
because it is the argument for this skill existing: that screen had no row in
the table at all until somebody gave it one, and until then every worklist read
off the table showed none of its findings. **A screen nobody has a row for is a
screen nobody runs.** They are now spread across several screens, which is the
same sentence a third time rather than a refutation of it -- #476 registered
three more, two of them carrying a batch column, and every one of those
findings had existed all along. So read the column per screen and name which
screen each total belongs to; do not assume it is still the one.

## One file

`triage --file <STEM>` prints the stale verdict, then `show --file`'s
dependency-ordered table with the phase against each row, then the same thing
in prose: how many pages, how many findings, where the file sits in the corpus,
and the screens with work grouped by phase.

Say the order, and say that it *is* an order rather than a worst-first list —
three of the screens cannot see damage that another kind of damage is hiding,
so running the most numerous screen first means running it twice. Then point at
`docs/skill-list.md`, "Order of operations", for why and for which skill owns
which row. Do not paraphrase it here: a coordinator that restates another
document is a coordinator that goes out of date.

Two distinctions in the per-file view that are easy to flatten and should not
be:

- **A worklist row reaches zero on a finished file; a backlog row does not.**
  `marker-mismatch`, `variants` and `italics-ambiguous` carry the phase string
  "standing backlog, not a worklist" for that reason — they are kept out of
  the worklists deliberately so they cannot hold a file off zero for years.
  Never tell somebody a file is unfinished on the strength of one.

  `italics-ambiguous` is the newest of the three and the clearest case of why
  the distinction is kept (#479): it was inside the `italics` row until the
  two were split, it was most of that row, and while it was there a file that
  had been worked end to end still reported a double-digit `italics` count. A
  render settles nothing in it — the finding is the matcher unable to say
  which Markdown line an italic run belongs to, for want of any geometry to
  place it with (#449) — so it must never be named as a reason to open a
  page, and the value-per-page ranking should not be read as speaking for it.
- **No row is not a count of 0.** `show --file`'s footer lists the screens
  never measured on that file, split from the ones with no oracle to ask.

## A missing encoding is an offer to make, not a fact to report

Several screens read another encoding of the same pages -- a second OCR of the
same scan, kept outside the repository -- and a file that has none carries no
row for them at all. The row is absent, not zero (#300), so the file is *less
measured* rather than cleaner: it ranks low because nobody asked, and the
screens that would have asked are among the largest.

How much such an encoding can add is bounded by the same ceiling as
everything else that reads pixels: on a low-resolution scan another engine is
reading the detail the scanner never took, so a rebuild there is a supplement
to the page read and not a substitute for it, while the high-resolution half
is where building one -- or any new screen that reads the raster, such as a
pass with a second language model over a file's legends -- is worth the time
at all. The measurements behind that are in #357; `triage --dpi-min <N>` is
how to see which files they are.

So when the rows a file is missing are the ones that need such an encoding,
say so in the recommendation and **offer to have one made before any page is
read there**. Making one is a manual step outside this skill and outside
`survey.py`, there may be more than one kind to choose from, and the choice
belongs to whoever is running the pass. Two things not to do unasked: do not
report the absence as a clean bill, and do not assemble an encoding out of
whatever intermediate files are lying beside the corpus. A joined text says
nothing about what went into it: inputs that silently omit a stretch of pages
join into a witness that looks whole (#323). What makes an encoding worth
reading against is coverage checked against the pages, not the presence of an
input file beside them.

## What the table cannot see

A clean screen is weak evidence, and a clean *table* is weaker. Every reading
this skill gives has to name the gaps rather than imply the table is complete.
The general rule is `docs/skill-list.md`'s, under "The pattern worth
remembering": **a screen cannot report damage that destroys the feature it keys
on.** The specific gaps known at the time of writing, each with the command
that re-measures it so this list can be checked rather than believed:

A size is written for none of them. A count in prose is a count nobody
re-measures, and this skill has to outlive this corpus: run the command.

| Gap | How to size it today |
|:--- |:--- |
| **A screen with no row is not in this table at all, and so is in no reading this skill gives.** It has happened three times -- `sections`, `marker-pages`, then six scripts at once in #476 -- and the last of those included the mirror of a screen that does have a row, so the table read clean while a paragraph was cut through a name. It is now a test rather than a habit: the check fails if a `detect_*.py` under any skill is in neither `survey.py`'s `SCREENS` nor its `UNREGISTERED`, and the second requires a reason. Two scripts are exempt there on purpose, and that file says why. | `python3 tools/test_screen_registry.py` |
| Spaced-out domains in e-mail addresses and URLs — `fix-ocr`'s sweeps filter out `www\|http\|@`, so they are blind to the addresses that lost their periods with the prose. Issue #257, open. | `gh issue view 257` |
| A list whose labels the OCR destroyed. `restore-lists` anchors on `1.` / `i.` / `a)`, so the one case where the labels *are* the damage is the one case it cannot see. Issue #258, open. | `gh issue view 258` |
| `check-markers`' `BOUNDARY` verdict: the word score is content with the marker's page and the file's own `page-start` boundaries are not. It is in no row of the table and in no exit status, deliberately — an uncalibrated verdict must not put a file on a worklist — so it is in no worklist at all. | `detect_script_garble.py check-markers`, read the `summary:` line |
| The `marker-mismatch` backlog is probably much smaller than its count. Most of its markers sit *inside* their own `page-start` window, so the second witness keeps them and whether they are findings at all is unmeasured (#331). | `check-markers`, compare each `MISMATCH` line's `page=` against its `page-start [lo,hi]` |
| The three screens that need a second OCR of the same scan — `words`, `boundaries`, `script` — are a large share of all render findings, and a file with no second encoding has no row for any of them. A file without one is *less measured*, not cleaner, and ranks lower for that reason alone. Most of the corpus has one now, so treat such a gap as a backlog entry rather than a permanent one, and check rather than assume. Since #363 it is not word-level *silence*: the `clusters` row needs no second encoding and no scan, so every file carries one, and on the files where the second encoding is blindest it is the row with something to say. | `survey.py show --unmeasured`, then the `clusters` row of the files it names |
| **Having a second encoding is not the same as its covering the file.** Where it has no counterpart for a region of ours, every tier of the `words` screen reports nothing — and nothing is what they report for a region both encodings agree on. So a low `words` count can mean "clean", or it can mean "clean across the part the oracle could see, and unexamined across the rest", and until #362 the two were indistinguishable here. The `blind` column carries the share as `unscreened/total` tokens; an empty column means the row predates the measurement, which is not the same as zero. Those tokens are reachable by a page read or a better encoding and by nothing else: no marker settles them, because there is no finding to settle. | `survey.py show --file <STEM>`, read the `-- words:` line |
| The inverse of the row above, and sharper, because it pushes files *up* the ranking rather than down: `<stem>.ou.md` is assembled from the `.part` files beside it, not the OCR's own output, so it can be cleared away after a measurement — leaving a row that is not stale (no edit invalidated it) but whose screen exits 2 today, so the count can be neither confirmed nor worked. **Re-joining those parts does not bring the oracle back.** The ones behind these rows were cleared away *as corrupt*, and the corruption is a word the loop guard rewrote rather than repeated (#309), which leaves nothing in the text to find — the trace is `guard blocked` in the batch's `.log`. The fix is to re-OCR the batch (#323), not to re-join it. `triage` counts these and flags them; `survey.py`'s `orphaned()` carries the reasoning. | `survey.py triage`, read the `!!` banner |
| **A clean screen on a low-resolution scan is not a clean file.** The scan's own `dpi` is the ceiling on every screen that reads pixels, and on any second encoding of those pages — so a small `words` or `glyphs` count there is as consistent with damage nothing could have found as with a clean file. It cannot push the file up the ranking, because the count that would say so is the count that is missing — see "Resolution is reported, not weighted". Issue #357. | `survey.py triage --scans --dpi-max 150`, and the `dpi` column beside every ranked file |
| A gap in the table is not a zero (#300). A screen that could not reach its inputs leaves the row alone rather than writing a `0` with today's date over it — and a current date is the one thing that stops anybody re-measuring. | `survey.py show --unmeasured` |

When reporting a file whose every screen reads 0, say that the screens found
nothing — not that the file is clean.

## What a good answer looks like

- The stale count first, with `survey.py run --stale` if it is large, and the
  two kinds told apart: text that moved, against inputs that moved under it.
- The batchable findings next, named as needing no render.
- Then the ranking, three to ten files, with the leading screens and one
  sentence on why that order is the order.
- Then the blind spots, as a caveat on the whole thing rather than a footnote.
- Where a file in that reading is a low-resolution scan, say so *beside its
  counts* rather than at the end: its numbers are a floor, and a reader who
  has already decided on the strength of a low count will not go back for the
  caveat.
- No stems, counts or per-file numbers copied into this file or any other skill
  file: per-file counts live in `docs/screens.tsv` and verdicts in
  `docs/exceptions.tsv`, and a number pasted into prose is a number that goes
  stale silently.
