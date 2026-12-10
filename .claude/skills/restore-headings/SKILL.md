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

## Why four signals

No single measurement decides. Each of these is necessary and none is
sufficient:

| Signal | What it means | Why it is not enough alone |
|:--- |:--- |:--- |
| **set apart (gap)** | clear space above *and* below, and the line stops short of the right margin | a short body line between two figures looks identical |
| **set apart (shape)** | no extra leading at all, but the three-line shape of a head: a short line, a paragraph's last line above it, a full-measure line below | about half of what it adds beyond the gap test is a head; the rest are run-in labels and closing notes |
| **underline** | a long contiguous ink run under the line's own x-extent, **minus** the same measurement taken in the margin to its right | a scan streak running clear across the page scores as high as a real underline |
| **capitals** | an all-capitals line | how these typewriters mark a head when they do not underline it (`NOTE`, `BIBLIOGRAPHY`) |
| **bold** | the OCR text layer flags the line's characters bold, end to end | some scans mis-tag a whole page's body text bold too, so this is only trusted where that is not happening (see below) |

Being set apart makes a line a *candidate*. An underline, capitals, or bold
makes a candidate a *head*. A candidate that is none of these wants the
paragraph break but no marker.

A line reaches candidacy by **either** route. The gap test is the stronger
evidence and is what `fix` acts on; the shape test exists because some heads
have no gap to find. ONS_109's `ONS News` and `Notes` sit flush in the text
block -- 9.1-11.5pt of leading against the 13.8pt the gap test wants -- on a
page whose text layer tagged nothing, so heading, body line and article title
all come back Times-Roman 9.0 with `bold=0.00`. Neither of the other signals
exists there; the shape is all that is left, and it is what a reader uses.

Because that evidence is weaker, **a candidate found only by shape is reported
but never written** without `--include-shape`. The report tags each finding
`[gap]` or `[shape]` so the difference is visible. Confirm a `[shape]` finding
against a render before applying it.

Its other effect is defensive, and is the reason to leave it on. A head the
gap test cannot see never reaches the PDF->Markdown pass, so a correct `##` in
the Markdown falls through to the Markdown->PDF pass, finds no head evidence,
and is reported `OVERSET` -- marker to be *removed*. Over six files the shape
test stopped two such removals, both verified on the page: ONS_130's
`More ONS News` (bold) and OP_017's `Class C` (underlined).

The pages carry no vector drawings (`get_drawings() == []`), so the underline is
found in pixels, the same way `detect_tables.py` finds ruling lines.

The margin control is the part that is easy to leave out and expensive to omit.
On IS_001 page 12 the line `September 1971` sits over a page-wide scan streak
and scores 0.37 under the text -- but 0.37 in the margin too. Real underlines
stop where the text stops: they score 0.90+ under the text against ~0.00 beside
it.

Bold is read straight off the span flags PyMuPDF reports for the OCR text
layer, not measured in pixels, so it needs no render and no DPI. Newsletters
from `ONS_131` on print heads in a bold proportional face with no underline at
all, which the underline test is structurally blind to -- it looks for ink
under the line, and bold prints none. Discovered the hard way: an earlier pass
ran `fix` across `ONS_130`-`139` without reading the report first, and because
every one of those headings is `OVERSET` under underline/capitals alone, `fix`
demoted nearly every section heading in all ten files to plain text before the
diff was caught and reverted. Bold closes that hole for the files it is
reliable on -- but see the reliability gate below; it is not reliable on
every file, and the discipline of reading `scan` before trusting `fix` still
applies.

Bold is not treated as self-evidently reliable, because it fails the same way
a scan streak fools the underline test: some pages' whole text layer comes
back bold, not just the heads on it. Before bold is used at all on a page, the
page's own long (10+ character), not-set-apart lines are checked -- if more
than `--bold-noise` (default 0.15) of them score over 50% bold, the page's
body text is bold too and the signal is switched off for every line on that
page, heads included, falling back to underline and capitals alone. Checked
across a sample of the archive, a sizeable minority of pages trip this
gate.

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
applied** -- see "Splits that are refused" below.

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
misses the standing heads. See "Why a closed vocabulary instead of a
measurement" for why they are safe to screen on vocabulary despite being
ordinary English words.

**A byline promoted to a heading.** A short right-justified set of initials at
the foot of an article becomes an `# H1`: `# GPH` (ONS_152's conference
reporter), `# M.B.` (ONS_153's, Muriel Broome signing her husband's obituary).
The page *does* set those apart, so `detect_headings.py` matches them against
the Markdown's `# GPH`, finds a heading, and reports `OK`. It has no test for
the reverse error -- a line correctly read as set apart, but which is a byline
rather than a head. Other files set the same initials as running text
(`...April 25-26, 1992. GPH`), which is what the rest of the corpus
does.

### Why a closed vocabulary instead of a measurement

These are the only two findings in the skill that need no render to detect,
and the reason is the vocabulary. `Lists Received` written that way, in this
corpus, is a section head; it is not a phrase that turns up in a sentence. So
the screen can work from the Markdown alone and reserve the render for
settling the handful of candidates it is not sure about.

That is only true of heads whose wording is distinctive. `Articles`, `Notes`,
`References`, `Introduction`, `Bibliography` and the rest of the heads an
*article* is built from are all common here too, and none of them can be in
`SECTION_HEADS`: each is an ordinary English word that appears in running
prose ("the articles in this issue"), so head-casing does not separate head
from mention and the screen would be mostly false positives.

They are in a second vocabulary, `ARTICLE_HEADS`, which is admitted through a
different door. **A match there counts only when it IS a complete emphasis
run, by itself, with the delimiters its own**: `...(Bartold 1968, 422).
*References*` qualifies, `*References and further reading*` does not, and a
bare unmarked `References` does not either. The run shape stands in for the
casing test, and it is strictly better evidence here, because a mention in
prose is lower-case and sits inside its sentence — it is never a span that is
the whole of a run. Measured over `jons/` before the vocabulary was added, every one of these that
sits at a block edge with the prose before it closing a sentence was read, and
not one was a mention.

The gate has to be the run and not the position. "Any emphasis run ending a
paragraph" returns thousands of hits corpus-wide and is useless: this corpus
italicises a mint formula at the end of a sentence over and over (`sikka zad
bar haft kishwar`, `ẓarb murshīdābād sanah 19`), dozens of times each.

Adding it multiplied the screen's corpus-wide findings by more than twenty.
One file went from `none` to a dozen findings, every one of them real — it
had passed this screen clean with four `*References*` heads, two `*Notes*`
and a `*Conclusion*` sitting in the middle of paragraphs.

Three rules keep the vocabulary from turning into coincidence:

| Rule | What it drops |
|:--- |:--- |
| **head-casing** -- every significant word of the match starts with a capital | `he wrote many articles and several book reviews, mainly in Dutch`, `a short obituary was published by K. M. MacKenzie`, and the contents lines set in sentence case (`ONS news - meetings: Oxford, Leiden`) |
| **own-run** -- for `ARTICLE_HEADS` only, the match must be a complete emphasis run and share it with nothing | every prose mention of `references`, `notes` or `introduction` in the corpus, since none of them is set in a span of its own |
| **reject rules** | a head named rather than used (`found under "Members News" on page 2`), a contents entry (it ends in its page number, or carries dot leaders), and a bibliography's own sub-head, which puts the colon inside the emphasis run (`**Obituaries:**` among ONS_152's seven) -- a heading, but at `###` under the section it divides, not the newsletter's own section level |
| **position** | see below -- a cut is applied only where there is exactly one place to put it |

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

### The byline shape, and the two shapes next to it

Dotted initials (`# M.B.`, `# B.N.H.`) are distinctive enough to stand alone.
Bare capitals (`# GPH`, `# SLG`) have exactly the shape of a catalogue's
column heads and rarity grades, so three further tests apply, and between them
they cut the candidates by more than ten to one:

- **vocabulary** -- the column heads (`REF`, `SIZE`, `MINT`, `AH`, `RY`, ...),
  the rarity grades (`RRR`, `RR`, each set as a heading many times over), the
  bibliography sigla, and the short all-capitals strings that are words rather
  than initials (`NEWS`, `NOTE`, `COIN`).
- **uniqueness within the file** -- a byline is a signature and appears once. A
  flattened table's cell text repeats; ONS_247 sets `RRR` as a heading dozens
  of times.
- **density within the file** -- above four bare-capital candidates the file is
  a catalogue, and every candidate in it is table debris. A catalogue reports
  dozens; the two files that gave real bylines reported one each.

**What the bucket turned out to hold.** Read against the scan, every `BYLINE`
candidate in the corpus gave just **two** bylines, each
right-justified at the foot of the piece it signs. The rest were other
things entirely, and three further rejects came out of reading them:

| What it really was | Example |
|:--- |:--- |
| a cell of a flattened table, next to another short heading | ONS_201's die study runs `# AQ` into `# AQ cGl cG2 cG3`; ONS_172 puts `# OQCL` between `# MOR.2.2` and `# MOR.8.6` |
| a siglum under the paper's own key | ONS_179 sets `## Abbreviations used in the paper`, then `## BN` for `Bibliotheque Nationale catalogue` |
| a mint or province name, correctly a heading | ONS_146's `### DERA` stands over a plate of Dera rupees; ONS_205 and ONS_225 head mint catalogues with `FARS` |
| a legend quoted in the text | ONS_239's `## KUOB`, explained on the next line as `i.e. K(oronik'on) UOB (472)` |
| garble OCR'd out of a coin photograph | ONS_118's `# NGF` and ONS_197's `# PR` and `# IA` each sit between two paragraphs where the scan has figures, and appear nowhere in the PDF's text layer |

The first two are now rejected by rule (`siglum-section`, `heading-run`).
The last three need the page, and the last one needs the PDF rather than the
Markdown: absence from the text layer is what identifies it, and this screen
never opens the PDF. A `BYLINE` finding is reported, never applied, and
`fix --corroborated` writes one only when a row names it.

Two neighbouring shapes stay out of scope deliberately, because their fix is
different:

- **flattened table headers as headings** -- `# REF`, `# SIZE`, `# AH` and
  similar, concentrated in the catalogue-heavy files.
  They come from catalogue tables `pdfmd` flattened and belong to
  `restructure-flattened-md`.
- **bibliography sigla as headings** -- ONS_219 alone has eight (`HDSL`,
  `HYCD`, `MDBL`, `SHM`, `SSM`, `SZP`, `YCBS`, `YS`), the abbreviation keys of
  a reference list. Same visual shape as a byline, different fix.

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

### Three defects that rehearsal found, and `fixable` would not have

`fixable` lists the *sites*. It says nothing about whether the cut at each one
comes out right, and all three of these were invisible until `fix` was run and
the result measured. **Rehearse before trusting a batch:**

```console
$ mkdir -p /tmp/t/jons && cp jons/ONS_183.md /tmp/t/jons/ && cd /tmp/t
$ .../detect_section_heads.py fix ONS_183
  wrote jons/ONS_183.md (11 line(s) changed)      # the copy, not the corpus
$ diff ~/.../jons/ONS_183.md jons/ONS_183.md
```

That `wrote` line used to name a path under the repo however you invoked it:
this screen was one of three that rebuilt the Markdown path from `__file__`, so
a `fix` rehearsed on a copy wrote `jons/` instead (#279, now fixed -- see
`.claude/skills/shared/mdpath.py` for the rule, and the census of all nine
scripts that write a `jons/` file -- #279 counted five).
`--all` is read against the current directory too, which is what makes a
whole-corpus rehearsal possible at all.

**1. An article head in a run crashed `apply`.** `***Introduction.***` --
a head in its own emphasis run with the sentence's stop inside the delimiters
-- was classified `GLUED-RUNHEAD`, because `CLOSE_EMPH_RE` did not admit a
`.` before the closing delimiter and so read the run as "opens with the head
and carries on". `apply` then stripped the delimiters and re-matched with
`head_matches`, which does not know the article heads at all, while
`article_head_matches` only admits a head that *is* a complete emphasis run
and so could never match text with its delimiters removed. `[0]` on the empty
list raised `IndexError`.

That hit **nearly every `GLUED-RUNHEAD` finding in the corpus**, and
`apply` builds the whole file before `main` writes it -- so one crash discarded
a whole file's worth of good repairs with it, and a multi-file run died at the
first affected file. Fixed in three places: `CLOSE_EMPH_RE` admits `[.:]`, so
these classify as `GLUED-END`/`GLUED-RUNIN`/`-OPEN` and never reach that
branch; `apply` tries both matchers, with the delimiters put back for the
second; and a finding it still cannot place is refused and re-screened rather
than fatal, the way an unmatchable run already was.

**2. The cut stranded the head's own closing delimiter.** `**Abstract.** This
article offers...` cut to `## Abstract` over a body opening `.** This article
offers...`. The delimiter-stripping beside it had always been there -- its
comment names this exact rendering failure -- but it tested
`body.startswith(delim)` and the stop sits in between. Same `[.:]` admission.

**3. `prose_after` was ASCII-only, in a half-non-Latin corpus.**
`re.sub(r"[^A-Za-z0-9]", "", after)` stripped Georgian, Cyrillic, Arabic and
Chinese along with the punctuation, so a non-Latin continuation read as
"nothing but markup follows the head" -- which is `GLUED-END`, and `GLUED-END`
sweeps what follows into the heading. ONS_228's `**References** 1 Even the
Odishi principality...` produced a heading with a whole Georgian bibliography
entry inside it. `prose_of()` counts `str.isalnum()` instead, and changes
exactly one verdict corpus-wide: that site, to the correct `GLUED-BOTH`.

Measured after all three: **a 23-file rehearsal with no problems at all** --
no text lost, no unbalanced emphasis, no over-long heading. Before them the
same files produced broken headings, and most of those were not pre-existing:
blanking the inline comments moved findings from `GLUED-BOTH` to the correct
`GLUED-END`, and defect 2 lived in that branch.

One cosmetic residue is left and is not damage: `**Bibliography**: ...` cuts to
`## Bibliography` over a body opening `: `. The colon is outside the head's
delimiters, so it stays with the body.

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

`detect_section_heads.py` replaces every `<!-- ... -->` with spaces of the same
length before classifying -- blanked, not removed, so every column a finding
carries still indexes the raw line that `apply` cuts.

It has to, or `head-ok` defeats itself: a marker naming `Bibliography` contains
the word `Bibliography`, and a screen reading the comment reports the
retirement as a fresh finding. `lint_structure.py` had the same blindness --
it treated a comment as something that only ever *starts* a line, where this
corpus writes them inline -- and #280 is now fixed: its `visible()` removes
every comment span and its prose rules read that instead. The two differ in
one way worth knowing if you borrow either. This screen *blanks* a comment,
because its findings carry a column that `apply` cuts by; `lint_structure.py`
*removes* one, because its findings only quote the line back and a run of
spaces would be the thing a reader sees.

Two measured consequences, both corrections:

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
predates the change**, and the files were not edited, so `survey.py
show --stale` will not flag them. The `headings` rows want a `survey.py run --refresh` -- **with
`ONS_ARCHIVE_DIR` set**, or this screen reports that it could not reach the
scan and the row is left exactly as it was (#300).

### What the last two buckets turned out to be

**`GLUED-END-OPEN` was right every time.** Every one that survived the
text-layer and OCR routes was read on the page, across a dozen files, and
every one is a head. The verdict exists because the prose before the head does not close a sentence,
and in this corpus that turns out to mean the sentence ends in an ISBN, a
price, an e-mail address, a row of asterisks, a contributor's name or a
`---` -- not that the head is in doubt. None of them could be settled from a
text layer: a finding is `-OPEN` largely because the PDF's own text layer
glued the head too, so `locate_in_pdf` has no set-apart line to match. Crops
anchored on the finding's own words settled every one of them.

One of them was not a head at all and is now rejected by rule: ONS_112's
references list ends a line `...The Trilingual coins, ONS News-` with
`letter 85-86, Aug.-Oct. 1983` beginning the next. The head pattern already
refused `News-letter` written on one line; it now refuses the hyphen at a
line break too.

**`GLUED-HEADING-JOINED` was wrong every time, and is no longer a finding.**
Every one was `## Lists Received and Auction News`, and the scan sets exactly
that, bold, on a single line above the numbered list; another issue's text
layer has it the same way. The publisher combined the two sections under one
head in that era. The Markdown is right, so the shape is now
`reject:combined-head` rather than something for a reader to look at.

### Checking the findings against the scan

Every finding `fix` would write across an eleven-file sweep was checked
against the scan, four ways, and every one is a real head. No false positive
was found. In descending order of how many each way settled:

| How it was settled |
|:--- |
| the text layer has the head on a line of its own, marked (underlined, capitals or bold) |
| the text layer folded it the same way the Markdown did, and the head's own words are visible in the folded line (`...had ever Lists Received`, `By Nick Rhodes From the Editor`) |
| the text layer extracts as garbage, so the page was rendered and read |
| the text layer has it on a line of its own, unmarked -- a 12-to-27-character line standing alone is a head whatever the mark test says |

The second row is the reason this screen exists. Where the PDF's own text layer
lost the line break, `detect_headings.py` cannot see the head set apart in
either direction, at any threshold -- there is no set-apart line in the
geometry to find. The third row is worse: a run of these files has a
broken `ToUnicode` map, so `page.get_text()` returns control
characters and scrambled letters. Every text-layer screen in this repo is blind on those files --
`detect_headings.py`, and `crop_sheets.py`'s anchor matching with it -- while
`pdfmd --ocr auto` re-OCR'd the page image and read the words correctly. On a
file like that this Markdown-only screen is the only one that works.

`fix` only moves structure, so the word stream is the audit, the same one
`detect_headings.py` uses:

```python
w = lambda t: re.findall(r'[A-Za-z0-9]+', t)
w(old) == w(new)   # False means text was lost, duplicated, or split mid-word
```

Over the whole corpus every cut made so far preserved the word stream. It is
worth running, not a formality: it caught the
cut column being measured against the line with its `## ` stripped and then
used against the line with it still on, which turned `## ONS News Obituaries`
into `## ONS Ne` plus `### ws Obituaries` in three files.

### Settling the `-OPEN` findings against the scan

`GLUED-END-OPEN` and `GLUED-BOTH-OPEN` are refused for one reason: the prose
before the head does not close a sentence, so the cut might sever one. That
is a question about the page, and `corroborate_heads.py` answers it without a
render and without a reader:

```
corroborate_heads.py report ONS_189 ONS_191      # what the scan says
corroborate_heads.py rows   ONS_189 ONS_191 > c.tsv
detect_section_heads.py fix --corroborated c.tsv ONS_189 ONS_191
```

It asks the PDF text layer whether the head stands on a short line of its
own -- `CONFIRMED` when it is also marked, `OWN-LINE` when it is not, and an
8-to-27 character line standing alone is a head whatever the mark test says.
`rows` emits those two and nothing else; `fix --corroborated` then cuts the
named head on the named line, and only that.

Measured over the corpus, this route settles a little under half of the
`-OPEN` findings. Roughly as many again sit in the run of files whose text
layer is broken, some match no line at all, and the rest need a page.

Three things to know before trusting it:

- **The match can land on the wrong page.** `locate_in_pdf` takes the best
  ratio anywhere in the file, so a head that also appears in the issue's own
  contents listing can match that instead. ONS_189's `Other News` matched
  `Other news 4` on page 32 while the real head sits on page 4. A match whose
  line ends in a page number is reported `SUSPECT-CONTENTS`; read the report
  rather than piping `rows` straight into `fix`.
- **The rows go stale between passes.** They name a line number, and the
  first cut on a line moves everything below it, so a line carrying two heads
  needs the rows regenerated before the second pass. ONS_189's line 42 holds
  both `Other News` and `Auction News` and took two rounds.
- **No underline probe.** No pixmap is taken, so on the pre-ONS_131 issues --
  which underline their heads rather than printing them bold -- `NO-LINE` and
  `UNMARKED` mean "not settled here", not "not a head".

A row names the head as well as the line, because settling one head says
nothing about another on the same line.

**What it cannot settle, and why.** The question it asks is whether the
head's text is set apart *somewhere in the PDF* -- not whether *this
occurrence* is a head. For an `-OPEN` finding the two coincide, because
that finding already sits where a head would sit. For `GLUED-MID` they come
apart, and the answers are worse than useless: run against the `GLUED-MID`
findings it returned `CONFIRMED` or `OWN-LINE` on several, every one of which
is a citation or a contents entry whose words also appear as a real head
elsewhere in the same issue. One of those matches even named the wrong
page -- the real line is on page 1, the match reported page 2.

What settles a `GLUED-MID` is a crop anchored on the finding's *own*
surrounding words, which is what `crop_sheets.py` does, or the page read
directly:

```
detect_section_heads.py rows ONS_151 > rows.tsv
python3 .claude/skills/shared/crop_sheets.py sheets --rows rows.tsv --out mid
```

Read against the scan, the `GLUED-MID` findings came out about half real.
Do not take a rate from a sample of this bucket: an earlier sample gave four
in five, because it was drawn while the compound `**ONS NEWS
<Head>**` shape was still in it and `GLUED-PAIR` has since taken that out.

#### When the text layer is broken

A run of consecutive issues carries a broken `ToUnicode` map:
`page.get_text()` returns control characters and scrambled letters, and every
text-layer screen in this repo is blind on them -- `detect_headings.py`,
`crop_sheets.py`'s anchor matching, and the check above. Those files hold
something like a third of all `-OPEN` findings, so they are not a corner case.

The fallback reads the page image with tesseract, through PyMuPDF's
`get_textpage_ocr`. Two things follow from that:

- **OCR reports no bold**, so the mark test is reduced to capitals and the
  verdict is almost always `OWN-LINE-OCR`. That is the signal Phase A found
  decisive anyway. Checked against a render: one such page sets
  `New and Recent Publications` bold on a line of its own, exactly where the
  OCR placed it, and the OCR called it `plain`.
- **OCR is slow**, about seven seconds a page, so re-reading a fifty-page
  issue for one finding is not worth it. The search starts from where the
  finding sits in the Markdown instead: both files run in the same order, so
  the row's position scales to a page estimate, and only a window either side
  of it is read, widening once if the head is not found. A finding the window
  misses reports `NO-LINE-OCR` and wants a render.

An OCR verdict is weaker evidence than a clean text layer, but not by much
for this question: a false positive would need tesseract to invent the head's
exact wording on a short line of its own.

### How much of the corpus this is

No figure for that is written here; the `sections` row of `docs/screens.tsv`
carries it, split into what a batch can write and what a reader must settle,
with the date it was measured beside it. `detect_section_heads.py fixable`
re-measures the first half for a file and `rows` the second.

What is worth recording is the shape of what is left rather than its size.
The writable tier has been swept to nothing over a series of batches, with
`GLUED-PAIR` and `corroborate_heads.py` each taking a share of what the
sweeps could not; everything still reported is a verdict a reader has to
settle, and `GLUED-COMPOUND`, `GLUED-END-OPEN` and `GLUED-MID` are most of
it, in that order.

The same discipline as the rest of this skill applies, and for the same
reason: read `scan` before running `fix`, and never sweep `fix` across the
corpus.

**What the vocabulary cannot reach.** A section head this screen knows is one
the newsletters print issue after issue. An article's *own* sub-heads are
arbitrary -- one issue's bibliography divides into `Numismatic Monographs:`,
`Articles on Islamic numismatics:`, `Annual Work Reports:` and several more,
each bold and set apart on the page, two of them folded into the end of the
paragraph above. No vocabulary reaches those, and `detect_headings.py`
reported only a couple of them, both as `LOST`, because the fuzzy match wants
the head to account for most of its Markdown line and these lines are long
paragraphs. They were restored by hand. Between the two screens there is
still a gap here, and it is the harder half of the problem.

### Working that gap by hand

One file hid **dozens of heads** in it and `scan` reported none of them. Two
cheap passes find them, and neither needs a render where the text layer is clean.

**1. Build the head inventory from the PDF.** Dump the text layer line by
line with `page.get_text("dict")`, printing `y`, `x0-x1`, the span's bold
fraction (`flags & 1<<4`) and the text. A head is a short line standing
alone; `b=1.00` confirms it, but **plain heads are common** — that file sets
`References` bold on most of its pages and plain on the rest, so a bold test
alone would have found most of them and trusted the wrong ones.

**2. Match the inventory against the Markdown by line tails.** The defect is
a head glued to the *end* of a long line, so look for an emphasis run at
end-of-line on a line over about 80 characters:

```
^(.*?\S)\s+(\*{1,3}[^*]{2,60}\*{1,3})\s*(<!--[^>]*-->)?\s*$
```

Run it both with and without a skip for lines that *start* with `*` —
its `**Farghana.**` hid at the end of a bibliography line that opens
with an italic title. Then match a bare trailing word as well, for heads
whose emphasis the OCR dropped entirely, and reject the ones that are
sentence-final words rather than heads by reading the tail.

Two traps:

- **Expect the screen's count to go UP after the fix.** This is the
  `OVERSET` mechanism described above, in bulk: a head neither screen can see
  never reaches the PDF→Markdown pass, so each correct `##` you write falls
  through to it and reports `OVERSET`. Every `OVERSET` finding that file then reported
  was a false positive — a short head is matched against the whole file, so
  `### Kesh` matched `Arendsa, Tashkent` eight pages away. Measure the
  `screens.tsv` row with `rows`, not with a count of findings "to fix".
- **A marker on a heading line makes it unmatchable.** `page_markers.py`'s
  `safe_line()` excludes headings, and a trailing `<!-- page-start -->` left
  on one reports `UNMATCHED`. After splitting heads out, re-run
  `page_markers.py apply <stem> --replace --write`; it re-places only the
  boundaries the split disturbed and guarantees the stripped text is
  byte-identical.

## Matching the two OCR layers

The PDF text layer and the Markdown were OCR'd separately and disagree --
`ORIEOTAL` against `ORIENTAL` -- so a head is matched fuzzily. Three rules keep
that from turning into coincidence:

- **Two anchors only.** A head either starts its Markdown line or was appended
  to the end of one. A match floating in the middle of a paragraph is a
  coincidence. Allowing the middle is what let `B I B L I O G R A P H Y` match
  the words `Bibliography of hoards` inside a numbered reference.
- **Locality.** The matched pieces must sit together, within about 1.4x the
  head's length. Summing scattered blocks lets a long paragraph "contain" any
  short head.
- **Document order.** Both files run in the same order, so a match at or after
  the previous head's row wins ties. Without this the bibliography subhead
  `Historical` on page 11 matches `## Historical Summary` back on page 1 with a
  perfect score, and the real head goes unreported.

A `start` match must also account for most of its line. That is what stops the
heading `# NOTE` from matching the body line `Note: Up to twenty small marks
may occur...`.

## Splits that are refused

A `FOLDED` fix cuts a Markdown line in two. Three kinds of cut are always
wrong, and each was found by sweeping `fix` across the corpus and auditing the
result:

| Suffix | Refused because |
|:--- |:--- |
| `-MIDWORD` | the cut lands inside a word. It turned `# ORIENTAL NUMISMATIC SOCIETY INFORMATION SHEET` into `# ORIEN` plus `## TAL NUMISMATIC SOCIETY INFORMATION SHEET`. |
| `-EMPH` | the cut lands inside a `**...**` or `*...*` run, so the opening marker is left dangling on the head and the closing one is orphaned inside the heading: `## Bibliography**`, `## References***`, `Secretary General**:  Paul Stevens`. |
| `-LOWER` | the head starts lower-case and was cut out of running prose, so it is a sentence tail, not a head: `(see` / `appendix).`, `I have now developed a` / `classific-`, `to an accuracy of 0 02 of a` / `millimeter`. |

`-EMPH` is not a case `-MIDWORD` can see. The cut *is* at a word boundary; it
just happens to be a word boundary inside an emphasis run, which is where a
bold run-in label puts one. The masthead is the shape that produces it most
reliably -- every file with a `Secretary General**:` line has one -- and a
catalogue that sets a bold mint line above each table produces dozens
(`ONS_247`). The predicate is `shared/emphasis.py`'s `open_at`, which is also
what settles the mirror defect in `restore-italics` (#226): one asks whether a
run is open at a fold point, the other whether one is open at a span's start.

Refusing the cut loses little. The operator reads the report and moves the
marker by hand, which is what a suffixed verdict is for. Moving the cut
outward to the nearest marker boundary would recover the finding
automatically, but it changes which words land in the heading, so it wants a
reader either way.

## Un-markings that are refused

`OVERSET` does the opposite of a split: it takes a marker *off* a line the
scan does not set apart. `MARKER_RE` is `^(#{1,6}\s+|\*\*|__)`, so a fully
bold line counts as a marked head -- and the repair used to remove only what
the pattern matched, orphaning the closing half:

```
**Soho Mint - Copper, Pattern Half Pie - 1809**   ->   Soho Mint ... 1809**
```

That is the defect #279 reported from ONS_171 and #324 measured. `unmark()`
now takes both halves off a line that *is* the bold span, and `***Text***`
keeps its italic half as `*Text*`.

A line that merely **starts** with a bold run-in label and continues in prose
is a different thing and gets `OVERSET-EMPH` -- reported, never applied:

```
**Secretary General**:  Paul Stevens, pjes3288@hotmail.com
```

Under no reading is that a marked heading, and un-marking it would delete an
emphasis the page sets. Every masthead in the corpus has one, which is why
this verdict is common rather than exotic.

`-LOWER` has one deliberate exception: a **by-line** cut from a title, such as
`# THE COINAGE OF COOCH BEHAR` / `by N.G. Rhodes`. What is left behind there is
a heading rather than a sentence, so the cut is right. The exception requires
the remainder to be both marked *and* at most `TITLE_LEN` (60) characters --
a paragraph that has picked up a stray `#` is still a paragraph, and letting
the marker alone vouch for it is exactly what cut `millimeter` loose.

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
