---
name: restore-italics
description: Restore italic passages -- book and journal titles, foreign terms, the masthead's run-in labels -- that the source PDF's text layer records and the `jons/` Markdown lost, because `pdfmd` re-OCR'd the page image and never saw the fonts. Use when a file's bibliography reads as plain prose, when a title or a transliterated term that is italic in the scan is unmarked in the Markdown, or when checking a file against its PDF for emphasis rather than for spelling, tables or headings.
---

# Restoring italics `pdfmd` dropped

The archive PDFs were OCR'd by ABBYY, which assigns a real font face per span
rather than one flat font. Book titles, foreign terms and the masthead's
run-in labels come back as `Times-Italic`, `*Times New Roman-BoldItalic-*`,
`*Cambria-BoldItalic-*`:

```
1. Whitehead, R.B. Catalogue of the Coins in the Punjab Museum Lahore. Vol. III
                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ Times-Italic
```

`pdfmd` re-OCRs the page image and never sees any of it. On ONS_111 the text
layer carries 35 italic runs, 14 of them real text, and the Markdown carries
one `*...*` -- so both its bibliographies read as flat prose.

```
detect_italics.py scan ONS_111            # report, change nothing
detect_italics.py scan ONS_111 -v         # include PRESENT and NOISE
detect_italics.py fix  ONS_111            # wrap the MISSING spans
```

`scan` exits non-zero when there is something to fix. A file takes about a
second, and the worst in the corpus under a minute -- almost all of it in the
fuzzy match, which is quadratic in runs against paragraphs.

## Where the text layer came from, and why the report says so

The archive holds two kinds of file, and a verdict means something different
in each. Every report opens by saying which one it is reading:

```
ONS_111: 35 italic run(s) | MISSING 14  NOISE 21  -- 14 to fix
  text layer: OCR'd layer -- ABBYY in the file's metadata
  a machine's reading of the page: the words in a run are approximate and its
  ends are too, so a span can take in the word after the italics stop. Read
  the render before trusting fix.
  NOISE 21 is ordinary here -- the engine flags garble italic as readily as
  prose.
```

```
ONS_210: 979 italic run(s) | MISSING 1  ...  NOISE 599  -- 1 to fix
  text layer: drawn layer -- no page scan behind the text on 6 pages, and the
  text is drawn visibly
  the typesetter's own text: the words in a run are exact and so are its ends,
  so what the Markdown disagrees with is the Markdown.
  1 of them matched under 0.95, which on this layer means the Markdown's own
  OCR is wrong there, not the run. Worth reading.
  NOISE 599 is not garble here, the words being exact: it is runs too short to
  place -- a single italic letter, or a fragment of a transliterated legend.
```

On an **OCR'd layer** both sides of the match are machine readings, so a low
ratio is ordinary, a large NOISE count is ordinary, and the boundary is the
thing to distrust. On a **drawn layer** the run is the typesetter's own text:
the words and the boundaries are right, every remaining disagreement belongs
to the Markdown, and the matches under 0.95 are called out because they point
at `pdfmd`'s own errors rather than at the run.

Most of the archive is an OCR'd layer, the majority of those identified from
metadata and the rest from the pages; a minority are drawn -- the later
issues, from ONS_186 on. One file carries no text at all, and is reported as
such instead of as an empty result.

How it decides, in order: an OCR engine named in the file's metadata; then,
over the first six pages **that carry text**, whether an image covers most of
the page behind that text, or the text is drawn hidden (render mode 3) under
the page it was read from. Only text-bearing pages count, and that is the
whole of the difficulty: ONS_206 and ONS_232 set their plates as full-page
images between pages of drawn text, so sampling the first four pages of either
finds three plates and calls a born-digital journal a scan.

## This is not the mangled-emphasis problem

On roughly two files in five `pdfmd` *did* carry emphasis across -- as
per-word asterisks, `*word *` around every word of the passage. There the italics are
not missing, they are mangled, and that is `clean-ocr-formatting`'s job.
`scan` says so when it sees more than 20 such spans in a file, and `fix`
refuses to write there until they are cleaned, because the "is this span
already emphasised?" test cannot be trusted on a file carpeted with stray
asterisks. The two skills are complementary: clean the asterisks first, then
screen for what is still missing.

## Signals, and what each one cannot do

| Signal | What it means | Why it is not enough alone |
|:--- |:--- |:--- |
| **span flags** | `flags & 2`, or `italic` in the font name -- the same span data `detect_headings.py` reads bold off, one bit over | ABBYY tags unreadable glyph soup italic as readily as prose: 21 of ONS_111's 35 runs are `IVi-`, `J:>`, `2=T` |
| **run joining** | adjacent italic spans are one run, and a run that reaches the end of a line and continues at the start of the next is one run | joining is a guess -- two italic titles on consecutive lines look identical to one that wrapped, so the unjoined pieces are kept and retried |
| **fuzzy match** | the run is located in the Markdown by text, never by position | the text layer and the Markdown are separate OCR passes and disagree (`Umayad` for `Umayyad`, `Coins m the` for `Coins in the`) |
| **capitals** | which words are capitalised, as a tie-break | only decides between matches that already agree on their letters |

Position is not available at all. The Markdown came from a different pass over
the same page, so nothing in it maps back to a span's coordinates -- this is
the constraint `flag-unruled-catalogs` documents from the other direction,
where the embedded layer reads Arabic as Latin mojibake and `pdfmd` does not.

## Verdicts

| | |
|:--- |:--- |
| `MISSING` | italic in the scan, plain in the Markdown, located cleanly. The only one `fix` writes. |
| `PRESENT` | already emphasised -- an emphasis run is open at the span's start and unbroken across it. Nothing to do; `-v` to see them. |
| `PARTIAL` | emphasis overlaps *part* of the span, or the line is unbalanced so parity cannot answer the question. |
| `AMBIGUOUS` | two lines match about as well, or one line repeats the run's own words. `song-pei` occurs 14 times in ONS_111 line 187 and the span cannot say which one is italic. |
| `UNSAFE` | located, but the span cannot be wrapped -- it lands inside a comment, a table cell, or an existing marker. |
| `OVERLONG` | a run the length of a paragraph. What this corpus italicises is a title or a phrase, so a run this long means a page mis-tagged below the noise gate -- ONS_064 p3's quotation in French is the honest kind, and it is still not written. |
| `LOST` | no match in the Markdown. Usually the passage is garbled past matching; occasionally `pdfmd` dropped it. |
| `NOISE` | the run is not words. Counted, never matched. |

Only `MISSING` is ever written, because a wrong call here is silent: a `*` in
the wrong place reads as ordinary prose, and nothing downstream flags it. The
other verdicts are for a human with the page open.

That sentence is also the split `docs/screens.tsv` carries, and since #479 it
is two rows rather than one. `italics` is the worklist: `batch` is `MISSING`
alone, the verdict `fix` writes with nobody watching, and `rows` is `PARTIAL`,
`UNSAFE`, `OVERLONG` and `LOST` -- readings a page settles, so the row reaches
zero on a finished file. `italics-ambiguous` is the standing backlog:
`AMBIGUOUS` alone, with no `batch`, because the finding is the matcher
declining to choose and there is nothing for `fix` to write. `PRESENT` and
`NOISE` are in no column at all, there being nothing to do about either.
`survey.py` asks for the two populations one at a time with `rows --only`;
`scan` is what to run by hand and reports every verdict as it always did.

**The `batch` column is a claim about the font layer, and #477 is measuring
what that claim is worth.** It rests on the premise this skill opens with --
that the layer records the emphasis the Markdown lost -- and on short runs the
premise fails: judged by ink alone at 1100-3000 dpi, 10 of 14 one-to-four
character **bold** runs on ONS_167 were wrong in the layer, four of them
invented outright, and two of those had split a year and a page range into
separate tokens. That was bold rather than italic, and a different writer than
this screen's `fix`, so nothing here is narrowed on its account yet. When #477
settles which runs the layer speaks for, that column is what it narrows. Until
then, a `batch` figure in this row means "`fix` would write these", not "these
are right".

**`italics-ambiguous` is a backlog and should be read as one.** The verdict is
this matcher declining to choose between two lines that look alike, which it
has to do because it matches a span's *text* and never its position -- `pdfmd`
knows where every line came from and does not write it down (#449). Opening
the page does not retire the finding, so the row does not reach zero on a
finished file, and a file that has been worked end to end still carries one.
That is why it is not in the `italics` row: pooled, the backlog held the
worklist off zero and `triage`'s value-per-page ranking read a shrug as work.

The one lever that exists is `--pair-repeats`, and #479 sized it: it resolves
a modest share of the population, most of that into `PRESENT` -- emphasis the
Markdown already carried, where retiring the finding writes nothing -- and it
reaches only one of the three reasons the verdict is assigned. It is off by
default and the row is measured with it off. The per-line geometry of
#449/#450 is what would remove the class.

One thing the row does not say, and should: a page dropped above
`--italic-noise` -- tagged italic end to end, the layer's own mistake -- is a
page this screen cannot speak for, and the row reports nothing about it rather
than reporting that it is clean. `scan` prints the dropped count in its header;
nothing carries it into `screens.tsv`'s `blind` column, which is where that
distinction lives for the screens that do report it (#362). So read a low
count in either row on a file whose `scan` header mentions dropped pages as
"clean across the pages the layer could be asked about".

`PRESENT` asks `shared/emphasis.py`'s `open_at`, not whether the markers are
flush with the span. That is #226: ABBYY's run boundary and the Markdown's
emphasis boundary differ by a character of trailing punctuation often enough
to matter -- the Markdown takes the comma into the italics and the run does
not -- and the old flush test read a correctly italic phrase as `MISSING` for
`fix` to wrap a second time, turning `*...nasra(hu),*` into
`*...nasra(hu*),*`. Measured over twelve files: **MISSING 64 to 37**, so 27 of
the 64 spans `fix` would have written were already italic, and on `ONS_247`
every one of them was. `ONS_169` went 12 to 1 and `ONS_202` 14 to 1.

The same read moved 740 spans from `PARTIAL` to `PRESENT` (838 to 98). Those
are not a loss of reporting: a run open at the span's start with no marker
inside the span covers the whole span, so "a human decides" was the wrong
answer to a question that has a definite one. The one case parity genuinely
cannot answer -- a line that is *itself* unbalanced, where one stray marker
makes every span after it look emphasised -- is held back as `PARTIAL`. It did
not fire once across those twelve files, which is what a guard against a known
hazard looks like when the hazard is rare.

## Thresholds

All on the command line; the defaults are tuned in the script's header with
the evidence for each number.

- `--min-ratio` (0.85) -- how much of a run must be found in a Markdown line
  before the two count as the same text. It has to tolerate two disagreeing
  OCR passes, so it cannot be 1.0.
- `--margin` (0.10) -- how far the best match must beat the second best before
  it is trusted rather than reported `AMBIGUOUS`.
- `--pair-repeats` (off) -- a title cited k times in the scan matches k places
  in the Markdown equally well, and every one of them is `AMBIGUOUS` on the
  margin test. Both files are the same publication in the same order, so when
  the counts agree exactly this pairs them off in document order: on ONS_134
  it turns 4 of the 10 review items into fixes, correctly (`Numismatic Digest`
  p5/p7 to lines 292/364, `Xinjiang Tuzhi` twice on p7 to lines 383/396). Off
  by default, because the counts agreeing is evidence and not proof -- one bad
  match, or one citation the Markdown lost, shifts the whole assignment by one
  and writes every marker in the wrong place.
- `--italic-noise` (0.9) -- fraction of a page's own characters that may be
  italic before the page is dropped whole, the gate `detect_headings.py`
  applies to bold. Across the archive's text-bearing pages the great majority
  score under 0.1 and a bare handful over 0.9, and that high end holds two
  different things the share cannot separate: OP_001 p0 is an upright letter-spaced
  typescript ABBYY tagged italic to the last character, ONS_191 p22 is a plate
  whose captions genuinely are all italic. The default catches the first and
  accepts losing the second.
- `DENSITY` (0.80, in the script) -- the matched letters over the span of
  Markdown they are spread across. This is what stops a match from annexing a
  neighbouring word: ONS_125's garbled `The World oflslanr` matches
  `The World of Islam4 provided` at 0.88 on letters, and wrapping that
  italicises `provided`.

## What it gets wrong

**Structurally blind to an author-italic bibliography.** The "is this run
words?" gate classifies an initials-heavy span (`H. W. Bailey,`,
`M. B. Mitchiner,`) as `NOISE`, and `NOISE` is counted but **never matched**.
So on any issue whose bibliography italicises the *author* rather than the
title, `fix` reports a clean scan while silently writing none of the
attributions: on ONS_056 all 16 of page 3's attributions came back `NOISE`
with `MISSING 1`. Do those by hand against the page's span dump — the
attribution is Times-Italic (`flags=6`) through the comma before the title,
with title and venue Times-Roman (`flags=4`). A clean italics scan proves no
more than a clean foreign-script scan does.

**An `AMBIGUOUS` hit on a byline usually means the name simply occurs twice**
— once in the byline and again in the body prose. Check which occurrence the
page actually sets italic rather than wrapping both.

**The boundary, by a word.** ABBYY sometimes runs an italic span one word past
where the italics stop on the page. ONS_111 p6 reads `In his *Siamese
porcelain and other tokens*, Ramsden names...` and the text layer gives the
run as `Siamese porcelain and other tokens. Ramsden`, so `fix` italicises the
author's name along with the title. This cannot be screened out by rule: a
title that legitimately continues past a full stop is common in this corpus
(`Catálogo de Monedas de Plata Columnarias y de Busto. Ceca de Potosi`), so a
"trim the tail after the last stop" rule would break more than it fixed. Read
the diff.

**An italic passage broken by a Markdown line break comes out half roman.**
The text layer reports a caption or a quotation one line of the page at a
time, and those pieces are reassembled before matching -- ONS_210 line 66 is
one italic caption, `*Turko-Hephthalite, Prince of Bukhara, c. AD 585-700,
with legend in Sogdian*`, as the page prints it. What cannot be reassembled is
a break `pdfmd` put in the *Markdown*: a run is matched against one line at a
time, so when a title straddles two of them only the first half is wrapped.
ONS_210 ends up with 17 of these, among them `*Shomin no ayunda*` followed by
`kin'yushi, Fukutoku Ginko, 1991` on the line below. A partial restoration,
not a wrong one, but on a file like that expect to finish some by hand.

ONS_210 is one of the drawn files, which `scan` now says in its opening
lines, and an extreme one: no producer metadata, embedded Times subsets,
visible text, and its photographs sliced into images one pixel high (13,930
of them on page 2, against 59 text blocks). That is why its italics are both
plentiful and clean.

Measured on ONS_111 against the rendered pages: 14 of 14 proposed spans are
genuinely italic in print, and 13 of 14 have the right boundary. A further 8
spans were drawn at random from 8 other files; the 3 rendered and read (ONS_125's
`Mazandaran and Astarabad`, ONS_129's `Standard Catalog of World Coins`,
ONS_064's `Regional Secretaries`) were right, and the other 5 were masthead
labels of the kind already checked on ONS_111.

**A repaired file stops matching, and the screen reads that as lost
emphasis.** The span comes from the PDF's text layer, and the ratio is a
fuzzy match of that span against our line. So the better our spelling is, the
worse the match: a bibliography title this corpus has corrected off the scan
-- diacritics restored, a transliteration un-garbled -- no longer resembles
the layer's own reading of it, and the screen reports `LOST` at ratio 0.00
over text that is already correctly wrapped in `*...*`. A worked pass can
therefore *raise* this row while improving the file, and every finding on a
file whose words have been repaired wants the line read before it is
believed. `PARTIAL` has a second, milder form of the same thing: a title our
encoding deliberately breaks -- a volume number left roman inside an italic
run -- scores just under the threshold.

**A heading is not a lost italic.** Where the page sets a section head in
italic and this corpus marks it `##`, our structure is the better encoding
and `SKIP_MD` takes `#` lines off our side of the comparison -- so the span
survives on the PDF side with nothing to match, and reports `LOST`.
Restoring the emphasis would be a regression.

**Both retire through `docs/exceptions.tsv`** (#521), which this screen reads
under two names: `italics` for the worklist verdicts and `italics-ambiguous`
for the backlog. They are deliberately not one namespace -- a verdict about a
span the matcher could not place is not a verdict about one a reader settled
against the page. A row's `pattern` is matched against the italic run's own
text, which is what the reports print, and `scope` may be `page:N` for a
verdict that holds on one page only, the run carrying the page it was found
on. No in-file marker is honoured: `italic-ok` was considered with #521's
option 2 and declined, so the table is the route.

The table is read in **every** mode, `fix` included, and that is the point of
it rather than a side effect: a `LOST` run a reader has rejected -- the page
sets it in italic and the convention writes it plain -- is one `fix` would
otherwise wrap.

## What NOT to do

- Don't run `fix` on a file whose per-word asterisks have not been cleaned --
  that is `clean-ocr-formatting`'s job, and `fix` refuses it for a reason.
- Don't trust `fix` on a new file without reading the diff. The same
  discipline `restore-headings` learned the expensive way applies here: the
  script proposes, the render decides. Rehearse it on a copy first --
  `mkdir -p /tmp/t/jons && cp jons/<STEM>.md /tmp/t/jons/ && cd /tmp/t`, then
  `fix <STEM>` writes the copy and `diff` says what it did. That did not work
  until #279: this script rebuilt the Markdown path from `__file__`, so a run
  from a scratch directory rewrote `jons/` anyway. See
  `.claude/skills/shared/mdpath.py` for the rule, and the census of all
  nine scripts that write a `jons/` file.
- Don't correct the OCR of the text it wraps -- not the title's spelling, not
  the author's. `fix-ocr` owns the words; this skill owns the markers only.
- Don't resolve an `AMBIGUOUS` or `PARTIAL` by lowering `--margin` until it
  becomes `MISSING`. Open the page and decide.
- Don't add emphasis the text layer does not record because a title "ought to"
  be italic. Many are genuinely roman in print -- ONS_111 sets `Spink
  Numismatic Circular` in roman two lines above an italic `Münzen der
  Rasuliden`.
