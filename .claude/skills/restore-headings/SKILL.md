---
name: restore-headings
description: Find section headings that `pdfmd` folded into the body text of a `jons/` Markdown file, and headings it invented where the scan has none. Use when a file's headings render in the wrong place -- glued to the end of a paragraph, or missing their emphasis -- or when checking a file against its PDF for structure rather than for spelling or tables.
---

# Restoring headings `pdfmd` lost

The source PDFs are typewritten scans. A section head is set on its own line,
separated from the paragraphs around it by extra leading, and marked either by
underlining it with the typewriter's underscore key or by typing it in capitals.

`pdfmd` frequently loses the line break and the mark together. The head is
appended to the tail of the paragraph above it, so it renders mid-sentence:

```
... widens their appeal to students and collectors alike. Historical Summary
```

That is the failure this skill finds. It is **not** the flattened-table failure
`detect-missing-tables` screens for -- no table is involved, and the
escaped-pipe fingerprint never fires on it. A file can pass `screen` with
`nothing outstanding` and still have every heading in the wrong place.

```
detect_headings.py scan IS_001            # report, change nothing
detect_headings.py scan IS_001 -v         # include what the Markdown got right
detect_headings.py fix  IS_001            # rewrite the Markdown
detect_headings.py rows IS_001            # the findings a render has to settle
```

There is a **second screen** in this skill, `detect_section_heads.py`, which
asks a different question and needs no PDF. Three defects are invisible to
"find a line set apart on the page, then ask what the Markdown did with it":
a standing section head (`Lists Received`, `Other News`) glued into the
paragraph beside it, an article's own head glued the same way while still
wearing its emphasis run (`...(Bartold 1968, 422). *References*`), and a
byline promoted to a heading (`# GPH`). See "Three defects the set-apart
question cannot reach", below. On a file whose text layer is broken it is the
only screen that works at all.

`scan` exits 1 when there is something to fix, and **2** when it could not
reach the scan or the Markdown -- "could not reach my inputs", the third code
beside 0 for a clean file. Both halves of `headings` and `sections` need it:
a missing `$ONS_ARCHIVE_DIR` used to fold into the same exit 1 a file with
findings gives, so `survey.py` read the empty stdout as a count of 0 and
stamped it with the day's date (#300). `detect_section_heads.py` reads only
the Markdown and so cannot hit it.

`rows` writes `file<TAB>label<TAB>page<TAB>anchor` for the findings `fix`
will not apply on its own -- the unsafe splits, the heads the scan has and
the Markdown lacks, and the candidates the shape test found alone -- and
pipes straight into the shared sheet builder:

```
detect_headings.py rows ONS_120 | grep -v '^#' > rows.tsv
python3 .claude/skills/shared/crop_sheets.py sheets --rows rows.tsv --out ONS_120-head
```

One image for five findings instead of five renders. The rows carry their
own page, so a two-word head (`fig. 2`, `Beischlage`) is found by searching
that page rather than by matching words across the whole file.

`UNMATCHED` is left out of `rows` on purpose: its text matches no line of
the scan and is mostly not words, so no crop settles it. Those are a
flattened table's cells wearing a `#`, and they belong to
`restructure-flattened-md` -- which is most of what a catalogue-heavy file
reports. On the worst of them, over half of all findings are that; the rest
are what a render can decide. `--include-unmatched` crops them anyway.

## The five signals, and the two routes to a candidate

| Signal | What it means |
|:--- |:--- |
| **set apart (gap)** | clear space above *and* below, and the line stops short of the right margin |
| **set apart (shape)** | no extra leading at all, but the three-line shape of a head: a short line, a paragraph's last line above it, a full-measure line below |
| **underline** | a long contiguous ink run under the line's own x-extent, **minus** the same measurement taken in the margin to its right |
| **capitals** | an all-capitals line (`NOTE`, `BIBLIOGRAPHY`) |
| **bold** | the OCR text layer flags the line's characters bold, end to end |

Being set apart makes a line a *candidate*. An underline, capitals, or bold
makes a candidate a *head*. A candidate that is none of these wants the
paragraph break but no marker. A line reaches candidacy by **either** route,
and the report tags each finding `[gap]` or `[shape]` so the difference is
visible.

Two rules the rest of this skill assumes:

- **A candidate found only by shape is reported but never written** without
  `--include-shape`. That evidence is weaker: confirm a `[shape]` finding
  against a render before applying it.
- **Read `scan` before running `fix`, and never sweep `fix` across the
  corpus.** Bold is not a trustworthy signal on every page, and one pass that
  ran `fix` over ten files without reading the report first demoted nearly
  every section heading in all ten.

No single measurement decides, and none of the five is sufficient alone. What
each one is not enough for, the margin control that keeps a page-wide scan
streak from scoring as an underline, and the `--bold-noise` gate that switches
bold off on a page whose body text is bold too, are in
[`references/signals.md`](references/signals.md).

The pages carry no vector drawings (`get_drawings() == []`), so the underline is
found in pixels, the same way `detect_tables.py` finds ruling lines.

## Both directions, because each finds what the other cannot

| Direction | Verdict | Meaning |
|:--- |:--- |:--- |
| PDF → Markdown | `FOLDED` | the scan sets this head apart; the Markdown appended it to the paragraph above |
| | `FOLDED-PLAIN` | set apart but *not* marked as a head, and still appended |
| | `FLAT` | on its own line already, but with no marker |
| | `LOST` | a head with no counterpart in the Markdown at all |
| Markdown → PDF | `OVERSET` | the Markdown marks it as a head; the scan does not |
| | `UNMATCHED` | the Markdown marks it as a head, and its text matches no line of the scan at all |

Without the second direction, `## The attribution: and chronology of some of the
coins described in this` -- an ordinary sentence promoted to a heading, and cut
in half by the line break -- is invisible, because there is no set-apart PDF
line to start from.

`UNMATCHED` is what `OVERSET` cannot see: a heading that is not in the scan
at all. It is almost always garble -- a borderless table OCR'd one column at
a time, whose lines happened to start with `#` (`IS_020`'s catalogue became
`## Qa'itbay " " Reign 841-842 842-857 ...` and `#8 © EF EEE + Ww`). Headings
shorter than 4 letters (`## by`) are too short to match and are not reported.

A verdict may carry a suffix, and a suffixed verdict is **reported but never
applied** -- see [`references/refused-repairs.md`](references/refused-repairs.md).

`fix` repairs `FOLDED`, `FLAT`, and `OVERSET`. `UNMATCHED` is reported only and
counted as "to review", not "to fix": dropping the marker would leave the garble
behind, so it goes to `restructure-flattened-md` (a flattened table) or
`fix-ocr`. `LOST` is reported only: inserting
a head means choosing both its wording and its position, and the wording comes
from the garbled OCR layer (`B I B L I O G R A P H Y`). Read the render and add
it by hand. `FOLDED-PLAIN` needs `--include-plain`, because a wrong call there
puts a paragraph break into running text.

## Three defects the set-apart question cannot reach

Everything above starts from the scan: find a line **set apart on the page**,
then ask what the Markdown did with it. Three common defects are invisible to
that question, and `detect_section_heads.py` -- a second screen in this skill,
which needs no PDF -- is what finds them.

```
detect_section_heads.py scan ONS_152            # report, change nothing
detect_section_heads.py scan --all              # sweep jons/
detect_section_heads.py scan ONS_152 -v         # show the rejected matches too
detect_section_heads.py rows ONS_152            # the findings a render settles
detect_section_heads.py fix  ONS_152            # rewrite the Markdown
```

**A standing section head glued into a neighbouring block.** The newsletters
run the same section heads issue after issue -- `Lists Received`, `Other
News`, `Auction News`, `From the Editor`, `New and Recent Publications` -- and
`pdfmd` routinely glues one to the tail of the paragraph above it or to the
head of the bold run-in below it. `detect_headings.py` does not report these:
the Markdown line the head folded into matches the page's own head line only
in part, so the fuzzy match lands on the paragraph instead. On ONS_152 it
detected 23 set-apart lines and reported `FOLDED 1 OVERSET 8 LOST 7 OK 3`, and
not one finding was `Other News`, `Lists Received` or `Auction News`, all three
of which are plainly bold and set apart on that page.

**An article's own head glued into a neighbouring block.** The same failure,
one level down: `References`, `Notes`, `Bibliography`, `Conclusion`,
`Introduction` and their kin, appended to the end of the paragraph above
(`...Hasan b. Arslan Khan Sulaiman (Bartold 1968, 422). *References*`) or run
into the paragraph below (`*References* Bartold, V. V. 1963. ...`). These are
much the commonest of the three, by better than an order of magnitude, and
`detect_headings.py` does not report them either, for the same reason it
misses the standing heads. [`references/vocabulary.md`](references/vocabulary.md)
is why they are safe to screen on vocabulary despite being ordinary English
words.

**A byline promoted to a heading.** A short right-justified set of initials at
the foot of an article becomes an `# H1`: `# GPH` (ONS_152's conference
reporter), `# M.B.` (ONS_153's, Muriel Broome signing her husband's obituary).
The page *does* set those apart, so `detect_headings.py` matches them against
the Markdown's `# GPH`, finds a heading, and reports `OK`. It has no test for
the reverse error -- a line correctly read as set apart, but which is a byline
rather than a head. Other files set the same initials as running text
(`...April 25-26, 1992. GPH`), which is what the rest of the corpus
does.

### Where the head sits decides the verdict

`prose` here means alphanumeric text outside the markup.

| Verdict | Shape | Cuts |
|:--- |:--- |---:|
| `GLUED-END` | prose before, nothing after, and the prose closes a sentence | 1 |
| `GLUED-RUNIN` | nothing before, prose after | 1 |
| `GLUED-BOTH` | prose both sides, head set off in an emphasis run of its own | 2 |
| `GLUED-HEADING` | already a heading, and it holds a second head after the first | 1 |

Reported, never applied:

| Verdict | Refused because |
|:--- |:--- |
| `GLUED-END-OPEN`, `GLUED-BOTH-OPEN` | the prose before the head does not close a sentence, so the cut may sever one. A real head does reach here -- `...at these meetings will be badly missed JL **Members News**` signs off with initials and no stop -- and so does a mid-sentence mention, so a render decides. A trailing `---` counts as closing the sentence and keeps a head out of this tier: it is the rule `pdfmd` leaves where a page break fell, so a head after one cannot be continuing a sentence from before it whatever the punctuation does. That moved a handful of findings corpus-wide into the fixable tiers, among them `...*ANSMN* 23, pp. 161-199 --- **Notes**`, where the stop is missing only because the bibliography entry had none. |
| `GLUED-COMPOUND` | the head shares an emphasis run with the text after it, so the repair has to re-close the emphasis on both sides of the cut and then decide what the remainder is. Sometimes the remainder is a sub-head wanting promotion rather than un-emphasising: `**OBITUARY Dr Jarmila Štěpková (7.1.1926-12.10.1997)**`. |
| `GLUED-HEADING-JOINED` | two heads in one heading with a conjunction between them -- `## Lists Received and Auction News` -- where the scan may well print one combined head, and a cut leaves a dangling `and`. |
| `GLUED-END-INRUN` | the head ends the line, but the delimiter after it closes a run that opened earlier rather than one of the head's own. Taking it with the heading leaves that run unclosed and the rest of the file in bold: `**New Members** *UK Region European Region* **Revised Addresses Obituary**`. |
| `GLUED-MID` | prose both sides and no emphasis run around the head. Not the dead end it looks: sampled, around half are real -- but see *Settling the review findings* below, and do not take a rate for this bucket from a sample. What is left is a bibliography entry (`...issued 1984) KM Obituary Nun Pere, NI 17, 73 (1984)...`) or a contents listing the reject rules missed. |
| `BYLINE` | dropping the marker is a one-character edit, but deciding the line *is* a byline needs the page. `# AV` is as likely to be the metal as anyone's initials. |

`fix` writes the first four and nothing else. It makes **one cut per line**: a
second head on a line the first cut moved is re-screened on the next run,
against the text as it then stands.

It pads a blank line around the cut only on the side the heading is actually
on. That rule used to be applied above the block and not below it, so a
`GLUED-RUNIN` or `GLUED-BOTH` repair put a blank line after the body text it
kept from the cut line — and that body text is the first line of a paragraph
that carries on down the following source lines. ONS_171's `*References*
Bartold, V. V. 1963. "Istoriia kul'turnoi zhizni Turkestana",` wraps onto
`*Sochineniia,* t. 2, chast' 1, Moskva.`, and the repair left the
bibliography's first entry split across two blocks in the middle of its
title. The bug was invisible while the vocabulary was small -- a handful of
`GLUED-RUNIN` findings corpus-wide; `ARTICLE_HEADS` took that into the
hundreds, so it had to be fixed. **`detect_severed_paragraphs.py` is what catches this class of
mistake** — run it before and after a `fix` and require the count not to
rise.

### The byline shape

Dotted initials (`# M.B.`, `# B.N.H.`) are distinctive enough to stand alone.
Bare capitals (`# GPH`, `# SLG`) have exactly the shape of a catalogue's column
heads and rarity grades, so three further tests apply. Those tests, the two
shapes next to a byline that must not be taken for one, and what each cost, are
in [`references/byline.md`](references/byline.md).

### Settling the review findings

`rows` emits the three-column form, with no page -- this screen never opens the
PDF, so it does not know one, and `crop_sheets.py` then searches every page for
the anchor. That is what these findings want anyway: which page the line sits
on is part of the question.

```
detect_section_heads.py rows ONS_166 > rows.tsv
python3 .claude/skills/shared/crop_sheets.py sheets --rows rows.tsv --out ONS_166-sec
```

A `BYLINE`'s own text is two to four characters, far too little for a fuzzy
word match, so its anchor is the line above it -- the tail of the article the
initials sign.

### The two counts, and the `sections` row

```
detect_section_heads.py rows    ONS_185   # the findings that need a page
detect_section_heads.py fixable ONS_185   # the ones that need nobody
```

Those are the screen's own two halves and their economics are opposite. `rows`
is the `*-OPEN` tiers and the bylines, where cutting might sever a sentence and
only the scan can say; `fixable` is a standing head set off in its own emphasis
run, which `fix` cuts out mechanically. Corpus-wide the second is much the
larger of the two.

`survey.py` measures both into the `sections` row of `docs/screens.tsv`, as
`render` and `batch`, which is where to read either one today. The screen had
no row there until that was added, so the whole batchable half appeared in no
worklist and the corpus looked as though it held a handful of batchable
findings in total. The screen never opens a PDF, so re-measuring the corpus
costs seconds -- unlike `headings`, which rasterises every
page of every file.

`fixable` doubles as the dry run `fix` has never had (#279): it prints what
`fix` would cut without cutting it.

### Rehearse before trusting a batch

`fixable` lists the *sites*. It says nothing about whether the cut at each one
comes out right. Run `fix` on a copy, measure the result, and read the
word-stream check under *Auditing a fix* below before applying a batch to
`jons/`. Three defects that only rehearsal found — each invisible to `fixable`
— are in [`references/rehearsal.md`](references/rehearsal.md).

### Recording a finding you read and rejected: `head-ok`

Neither heading screen used to have anywhere to put a verdict of *no*. They
hold no state, so a finding read against the page and rejected came back on
every later run, and where the rejection is permanent the file's `headings`
row could never reach zero -- so the next person re-rendered the page to
re-derive it. `detect_lost_boundaries.py` closed exactly this for its own
screen with `boundary-ok` (commit 77f0e4f); `head-ok` is the same mechanism
here.

```
... a *Bibliography* a list of *Collections*.  <!-- head-ok Catalogue|Bibliography reason=... -->
```

- **Keyed on text, never on a line number.** Every later pass moves lines: the
  ONS_169 pair this was written for had already moved from line 339 to 341
  between the issue being filed and the fix landing.
- **Either placement reads**: appended to the line it excuses, as above, or on
  its own line immediately above it. Both screens blank every `<!-- ... -->`
  to spaces before they classify or match a line (see below), so a marker
  cannot change the text it is a verdict about. `detect_headings.py` did not
  blank, until #343, and appending the marker there was a trap: the head's own
  line no longer matched the scan line it came from, so the finding the marker
  was written for was *deleted* rather than settled -- the set-apart count
  fell with it, which was the only tell -- and the marker then reported
  `STALE -- names no finding` on stderr in every mode, `fix` included,
  forever.
- **`detect_section_heads.py` owns the markers with no `page=`**, and
  `detect_headings.py` those with one (0-based, as every `page=` in this
  corpus). The two share the name and the `headings` row of `screens.tsv`, and
  the page is how each tells its own markers from its sibling's. Before that
  split, each reported the other's markers `STALE` on sight.
- **A marker matching nothing is `STALE`**, printed on stderr in every mode
  including `fix`. Not stdout: `rows` output is read by machine, and
  `survey.py` counts every non-`#` line of it as a finding wanting a crop.
- **Scoped to its own line** in `detect_section_heads.py`, which is
  `glyph-ok`'s contract: the same head genuinely folded elsewhere in the file
  is still reported.

`detect_headings.py` additionally reads the `script-ok`/`script-guess`/
`script-deferred` family, which `detect_figures.py` has always read for the
same reason in its own terms -- a transcribed legend is not a missing figure,
and it is not a lost heading either. A `rect=` is **required** here, unlike on
the figures screen, where a rectless marker covers its whole page: a page can
hold a transcribed legend and a lost head at once, and ONS_169's p19 does.

What the markers cannot hold is a verdict about a whole *class*; that goes in
`docs/exceptions.tsv` under the `headings` screen. See
`docs/ocr-conventions.md`, "Recording a finding you have read and rejected".

### Inline comments are blanked before a line is classified

Both screens replace every `<!-- ... -->` with spaces of the same length
before classifying -- blanked, not removed, so every column a finding carries
still indexes the raw line that `apply` cuts and `report` prints.

It has to, or `head-ok` defeats itself: a marker naming `Bibliography` contains
the word `Bibliography`, and a screen reading the comment reports the
retirement as a fresh finding. `lint_structure.py` had the same blindness --
it treated a comment as something that only ever *starts* a line, where this
corpus writes them inline -- and #280 is now fixed: its `visible()` removes
every comment span and its prose rules read that instead. The two differ in
one way worth knowing if you borrow either. These screens *blank* a comment,
because their findings carry a column that `apply` cuts by; `lint_structure.py`
*removes* one, because its findings only quote the line back and a run of
spaces would be the thing a reader sees.

On `detect_headings.py` blanking buys something the other screen never needed,
and #343 is what it cost not to have it. Every finding there is a line of the
scan matched against a line of the Markdown, fuzzily, because the two were
OCR'd separately -- so a comment left in the Markdown line is garble added to
one side of that comparison. It pushed matches three ways, each silent: the
line stopped matching at all, and a head present in the Markdown was reported
`LOST` -- the tier that buys a page render -- or, where the scan's line was
not marked as a head either, reported as nothing at all and dropped from the
candidate count; a head genuinely folded onto the end of a line matched the
*wrong* line, so `fix` would have cut a line the page sets as prose; and a
line that is wholly a bold span came back `OVERSET-EMPH` instead of `OVERSET`,
because `unmark` saw the comment's `-->` where the closing `**` should be and
read the span as unclosed. A page marker is appended to a line all over this
corpus, so none of the three was rare.

On `detect_section_heads.py`, two measured consequences, both corrections:

- **False positives gone.** `**Notes** <!-- page-start page=21 -->` was
  reported `GLUED-RUNIN` because the page marker was being read as the prose
  the head is glued to. More were reclassified from a two-cut verdict
  (`GLUED-BOTH*`) to the correct one-cut one (`GLUED-END*`), for the same
  reason on the other side.
- **Genuine folded heads recovered**, by bounding the contents-entry rule to
  `CONTENTS_ENTRY_LEN` characters. That rule rejects an entry ending in its
  page number (`Obituary - Lance Dane (S. Bhandare) 1`), and over the corpus
  it was the only rule firing on almost every line it fired on -- long prose
  that merely ends in a footnote number, `p. 38` or `aged 64`. The entries it
  is really for are a contents page's own, which run to 37, 46 and 53
  characters against `CONTENTS_ENTRY_LEN`; the shortest it wrongly rejects
  alone is 92. Until the comments were blanked, a
  trailing `<!-- page-start -->` had been shielding some of those lines from
  the rule by accident.

**Those recovered heads are new findings on files whose `screens.tsv` row
predates the change**, and the files themselves were not edited. Since #365
that is what `survey.py show --stale` flags: a screen's own source is one of
the inputs a row is measured against, so an edit to this screen marks every
`headings` row it outran, and `survey.py run --stale` re-measures those rows
and nothing else. Run it **with `ONS_ARCHIVE_DIR` set**, or this screen
reports that it could not reach the scan and the row is left exactly as it
was (#300).

## A heading with no word in it: `detect_wordless_heads.py`

Both screens above look for a head that ought to be marked and is not. The
third screen in this skill asks the opposite question -- which lines are marked
as heads and are not heads at all -- and it asks it of the Markdown alone:

```
detect_wordless_heads.py screen <STEM>          # the count, and an exit code
detect_wordless_heads.py scan <STEM>            # the lines, with their runs
detect_wordless_heads.py scan --all             # sweep jons/
```

**A table or a plate promoted to a heading.** A column header set *vertically*
on the page is read horizontally by the OCR, one glyph at a time, and `pdfmd`
meets the result as a short text block standing on its own -- so it writes a
Markdown heading. The same thing happens to a ruled grid, which arrives a cell
at a time, and to the labels under a plate of drawings.

`detect_headings.py` has an `UNMATCHED` tier for this and the coverage is
real, but it is a Markdown-against-PDF comparison, which costs a page open per
file and is **blind by construction wherever `pdfmd` reused the PDF's own OCR
text layer** (#380): there the Markdown and the layer agree on the garble, the
fuzzy match succeeds, and no verdict fires. That is where this damage
concentrates, so the tier misses it exactly where it is worst.

The discriminator is not the symbols -- a legend in Latin capitals, a row of
plate references and a denominations table all carry punctuation and no prose.
It is that **there is no word on the line at all**: four or more tokens and not
one alphabetic run of three characters, once emphasis, the `pdfmd` backslash
escapes, comments and image paths come off. The screen opens no PDF, so it
reads the whole corpus in a fraction of a second and it calls no `quiet()`.

Two gates, and neither is a tuning knob -- #416 earned both with a page read
that retired every candidate they exclude:

- **`LABEL`** a real figure sub-label or catalogue id (`# A.`, `# 3`,
  `# I-XXIX-A-29`) is one or two tokens. The four-token floor is what keeps
  them out, which is why the screen counts tokens before it looks at any.
- **`SCRIPT`** a line carrying two or more foreign-script codepoints is a
  legend `transcribe-foreign-script` has usually already transcribed
  correctly. The wordless test would fire on finished work.

Findings are grouped into **runs** -- consecutive wordless headings, broken by
content and not by a cell under the `LABEL` floor -- because one destroyed grid
emits a heading per cell. A run of nine is one defect, and a reader who opens
that page settles all of it at once.

Two verdicts, because the repairs are different. `DEBRIS` is a line of raw C0
control bytes: font codes the cmap could not decode, which #222 owns and which
no page read can answer. `WORDLESS` is everything else.

**It writes the `wordless` row of `docs/screens.tsv`** (#476). It had none
until then, on the rule that a screen earns a row once its verdicts have been
settled on real files; #416's census is that settling, and both gates above are
what it earned. What the row carries is still a candidate list, so it is all
`rows` and no `batch` -- the screen says a heading has no word in it and has no
opinion about what the page has there.

The row counts **runs, not lines**, for the reason above: one destroyed grid is
one defect and one page read. `survey.py` is the only caller of the `rows`
mode; `screen` and `scan` are unchanged and are what to run by hand. Neither of
those two is countable -- `screen` prints a sentence even about a clean file,
and `scan` prints a per-file header above its findings -- which is why the third
mode exists at all.

## When to open a reference

All three screens read cheaply: `detect_section_heads.py` and
`detect_wordless_heads.py` need no PDF at all, and `detect_headings.py` needs
the text layer and the page pixels but no model.
**Run them first and read the report — then open a reference only when a
finding calls for it.** On a file whose verdicts are all plain, none of these
is a page you pay for.

| open when | reference | what it holds |
|---|---|---|
| a `[shape]` finding, an `OVERSET` you doubt, or before tuning | [`references/signals.md`](references/signals.md) | why it takes five signals, what each is not sufficient for, the underline's margin control, and the `--bold-noise` gate |
| a `detect_section_heads.py` false positive, or a proposal to change the vocabulary | [`references/vocabulary.md`](references/vocabulary.md) | why a closed vocabulary beats a measurement for the two findings that need no render |
| a `BYLINE` finding, or a byline the screen missed | [`references/byline.md`](references/byline.md) | the three tests that separate bare initials from a catalogue's column heads |
| any batch `fix` or `apply` | [`references/rehearsal.md`](references/rehearsal.md) | three defects rehearsal found and `fixable` would not have |
| a `GLUED-END-OPEN` / `GLUED-BOTH-OPEN` finding, or a broken text layer | [`references/settling-against-the-scan.md`](references/settling-against-the-scan.md) | what the two `-OPEN` buckets turned out to be, the four ways a finding was settled against the scan, `corroborate_heads.py`, and the route for a file whose `ToUnicode` map is dead |
| `scan` reports nothing and the file still reads wrong | [`references/the-gap.md`](references/the-gap.md) | how much of the corpus this is, and the two cheap passes that find heads neither screen reports |
| a suffixed verdict, or a `fix` that reported and did not write | [`references/refused-repairs.md`](references/refused-repairs.md) | the three fuzzy-matching rules, the splits that are always refused, and the un-markings that are |

## Auditing a fix

`fix` only ever moves structure, so the word stream is the check:

```python
w = lambda t: re.findall(r'[A-Za-z0-9]+', t)
w(old) == w(new)   # False means text was lost, duplicated, or split mid-word
```

Across a corpus-wide sweep this caught the one mid-word split immediately. It does
**not** catch a cut made at a legitimate word boundary in the wrong place --
the emphasis markers of #324 are not `[A-Za-z0-9]`, so a split straight
through `**...**` passes this check unchanged. Count the markers too:

```sh
# lines whose `**` count is odd, before and after: it must not rise
awk '{n=gsub(/\*\*/,"&"); if (n%2) c++} END {print c+0}' jons/<STEM>.md
```

Then also check for headings the sweep created that begin lower-case:

```
git diff <before> -- jons/ | awk '/^\+\+\+ b\// {f=substr($2,3)}
                                  /^\+## / {t=substr($0,5)
                                             if (t ~ /^[a-z]/) print f": "t}'
```

## Tuning

- `--min-underline` (default 0.45) -- ink run under a line, over the line's own
  width. Scans differ: IS_001's heads score 0.90+, IS_003's running heads score
  0.42 and need `--min-underline 0.40`. Check the render before lowering it.
- `--min-margin` (default 0.25) -- how far that run must beat the margin
  control. Lowering this re-admits scan streaks.
- `--gap` (default 1.4) -- blank space above and below, in multiples of the
  page's own median leading. IS_001's heads clear 1.9x against 1.0x for ordinary
  interline spacing.
- `--width` (default 0.75) -- longest a head may be, as a fraction of the page's
  body measure.
- `--no-shape` -- require the gap test, disabling the shape route entirely.
- `--include-shape` (`fix` only) -- also apply what only the shape test found.
  Off by default; see above.
- `--min-ratio` (default 0.72) -- similarity before two lines count as the same
  text.
- `--min-bold` (default 0.9) -- fraction of a line's own characters the OCR
  layer must flag bold before it counts as a bold head. Real heads come back
  1.00; nothing seen scoring under 0.75 was a real head.
- `--bold-noise` (default 0.15) -- fraction of a page's long body lines that
  may score over 50% bold before the bold signal is distrusted for that whole
  page. Lowering this makes more pages fall back to underline/capitals only;
  raising it re-admits pages whose body text itself OCR'd bold.
- `--marker` (default `##`) -- what `fix` prefixes a head with.

## Scope

Tuned and verified against IS_001, which is typewritten prose. Run `scan` and
read it before running `fix`; never sweep `fix` across the corpus.

On catalogue-heavy files -- IS_003, IS_005, IS_007 -- the report is noisier, for
two reasons worth knowing:

- A **table rule** sits under a line of cells exactly the way an underline sits
  under a head, and the margin control does not always separate them. Expect
  `LOST` findings whose text is table debris (`o. 1 . 0 80`).
- Ruler names in a catalogue are set in capitals that the OCR mangles into mixed
  case (`MANSTJR I ibn miH`), so the capitals test misses them and they report as
  `OVERSET`.

Both are false positives to read past, not defects to fix blindly.

The same discipline applies to bold. The noise gate catches a page whose
*whole* text layer OCR'd bold, but not a page that is merely inconsistent --
a masthead block of names and addresses, say, where some run-in labels are
genuinely bold and most body text is not, scoring under the gate's threshold
without every bold line on the page being a head. `ONS_072`'s page 1 (a
regional-secretaries masthead) is like this. Read `scan`'s report, including
the `bold=` column, before trusting an `OVERSET`-to-`OK` flip on a page like
that -- the gate reduces false positives, it does not eliminate the need to
read the report.

## Verification

The tool was written after five heading errors in IS_001 were found by hand.
Run against the file as it stood before those repairs, it reproduces all five
with the same verdicts, and finds four more that the manual pass missed --
including a `BIBLIOGRAPHY` head absent from the Markdown entirely.

After a `fix`, check that only structure moved:

```python
w = lambda t: re.findall(r'[A-Za-z0-9]+', t)
w(old) == w(new)   # True unless you also edited text by hand
```
