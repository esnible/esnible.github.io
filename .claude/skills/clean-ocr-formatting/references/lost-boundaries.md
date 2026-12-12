# The boundary screen's oracle, its guards, its alignment, and its verdicts

<!-- Moved out of SKILL.md so a pass pays for it only when the label that needs it appears. Nothing here is deleted: it is the argument behind a label, the thresholds, and the files that forced them. -->

**Reached from** a refusal you did not expect from `detect_lost_boundaries.py`, a finding you think it should have reported, any change to `inside_open_run` or the seam test, or a `CLEAN` finding you mean to reject -- before writing a `boundary-ok` marker, or when one reports `STALE`.

## Why a second OCR, and what it is not being asked

This is not an appeal to a second opinion about the text. The second
encoding is wrong about plenty — it reads `Barner` as `Earner`, promotes a
byline into the head below it, and splits a bibliography entry in half at a
line break. None of that matters, because it is not being trusted about
*words*. It is asked one question, about layout, that it answers from the
same pixels and that our encoding does not answer at all.

## An escaped `\*` used to count toward the emphasis run

**An escaped `\*` used to count toward that run, and should not have.**
The guard tests the block's asterisk parity, and `pdfmd` escapes a
literal asterisk the page prints -- so a block that was perfectly
balanced looked open and the finding was refused. ONS_169's Tibetan
bibliography marks every entry taken from Gabrisch's earlier compilation
with a leading `*`, which reaches the Markdown as `\*1.27 **Bruce II,**
...`: nearly every refusal that file reported was that one character, and
each is a real annotation block the second encoding sets on its own.

`inside_open_run` now drops escapes before counting, which is the one
line `block = re.sub(r"\\.", "", block)`. Measured over every file that
had a second encoding at the time, in a sandbox against the unpatched
script: **refusals fell by nearly two thirds, dozens of cuts were gained
and three were withheld.** Every gained cut is an escape and nothing
else: mostly an escaped `\*`, the rest an escaped
`\_`, which is the same bug one character over, since the guard tests
`block.count("_") % 2` too. The three withheld are the change earning its
keep in the other direction -- each
block holds a `\*` *and* an odd net count, so the run really is open and
the raw count was masking it. Backstops across every file:
`detect_severed_paragraphs` identical file for file, token multiset and
asterisk count preserved everywhere, doubled-blank count unmoved. On the
worst-affected file refusals fell by more than six to one.

## What one file measured, and why the alignment guard is a neighbourhood

On that same file against its `.ou.md` the screen reported a couple of
hundred `CLEAN` findings and about half as many `OPEN`, spread over all
four classes with `PROSE` much the largest. A block of
18 `LIST` findings was read against page 62 of the scan, which prints
`LIST OF THE RULERS OF THE KHĪVA KHĀNATE` as a hanging-indent list of 26
entries that our Markdown holds as one paragraph: all 18 were real.

**Why the alignment guard is a neighbourhood and not an equality.** A
boundary is only reported when the tokens around it sit in a matched run —
but the seam is exactly where two OCRs disagree, so requiring the mapping
to be one-for-one across it threw away real findings. `coins of the
Safavids. London` is `Safavidis` in the other encoding, and
`al-Malik.<sup>60</sup> References` keeps a `60` the other encoding wrote
as `⁶⁰` and did not tokenise at all. Both were invisible until the test
became "stay in order, and within `SEAM_SLACK` tokens".

Three bugs worth not reintroducing, all of which made the screen quietly
under-report rather than fail: blanking an HTML comment to spaces
**without keeping its newlines** shifts every line number below a
multi-line `<!-- source-typo -->` note; `<sup>` and `</sup>` are *words* to
a tokeniser and put phantom `sup` tokens into a seam; and the text used to
decide `CLEAN` has to run to the start of the next token, or it stops
short of the full stop that is the whole point of the test.

## A revert does not settle a finding

ONS_169's Truman cut came back. Reverting it was the whole of the last pass's
response, and that was not enough, because the site is not only a doubled
blank line -- it is a `CLEAN` finding that is *wrong*, and this screen holds
no state of its own. The next pass's `fix` re-inserted it immediately, which
is how the second revert came to be needed. That is what the `boundary-ok`
marker is for: it leaves the file in a state where running the pass again is
safe, which it could not be before.

**Why a wrong finding scores `CLEAN`** is `SENTENCE_END_RE`, and the reason is
a good one almost everywhere: the prose before the cut ends `was (sic) ---`,
and `---` is admitted there as the horizontal rule `pdfmd` leaves where a page
break fell, which is a stronger block boundary than any full stop. Here the
page break fell *mid-sentence* -- the continuation carries the file's own
`<!-- page-start page=40 -->` -- so the sentence runs straight across the rule
and a blank line severs it. Nothing mechanical separates that from the
ordinary case; only the page does.

Until the verdict reached `screens.tsv`, a file whose findings had every one
of them been read and rejected was recorded `0 0 0` -- the row a file with no
findings gets -- and the render that bought the verdict was invisible to the
next pass.

**There is no `boundary-deferred`.** A finding nobody could settle belongs on
the report, which is where it already is. The marker is for a verdict, not for
an attempt.

## Which line of a doubled pair the severed screen names

`fix` can insert its blank where the block already broke a physical line,
leaving `\n\n\n`. The severed screen then reports the *first* of the pair, so
deleting "the blank line the screen named" removes the spare and leaves the
cut standing -- and every count a boundary pass is verified with still
balances: `re.split(r"\n\s*\n")` collapses the pair, so the block count does
not notice, and the token multiset never would. On ONS_169 that cost a revert
of a cut through `...the five trade mission members was (sic)` / `scheduled to
meet President Truman`, which then sat in the file through a full clean sweep
of every screen. (That site was two defects at once; the other one is the
section above.) The `difflib` boundary audit is what found it.

## Three things orphan a marker, and one is not a mistake

- **The standalone-comment slip.** `load` blanks a comment to spaces of the
  same length and leaves its newlines where they were, so a marker alone on
  its own line, or wrapped over two, becomes a blank line and splits the very
  block it was scoping itself to. It is then `STALE`, which is the one failure
  this mechanism can have.
- **A later edit to the junction**, which changes the text the marker is keyed
  on, so the verdict needs re-reading.
- **The second encoding being rebuilt under it** -- and this one is not a
  mistake at all. The marker is keyed on *our* text, which is the right choice
  for surviving a pass that moves lines, but the finding it settles is keyed
  on the other encoding, and that file is regenerated whenever its `.part`s
  are re-OCR'd. A verdict written against one OCR of a page can wake up with
  nothing to settle, and the file then fails its own screen with the Markdown
  untouched.

  ONS_137 carried two of these. Both rejected a finding on printed p.12
  (`shown|Peculiar`, `coin|Small`) as a forced wrap at the column measure,
  both were measured into `screens.tsv`, and both were already `STALE` in the
  commit that added them -- the pass had been run against the pre-remediation
  `.ou.md`, and by the time it was committed that page had been re-OCR'd and
  the two findings were gone. A third re-OCR, the one that fixed the page's
  runaway `\text {  $` loop (issue #309), left them gone.

  Read it as corroboration rather than as a loss: the verdict said there is no
  block boundary here, and the two later encodings agree by not claiming one.
  So the repair is to **delete the marker** -- there is nothing left for it to
  suppress, and keeping it means `scan` never exits 0 again -- and to
  re-measure, which takes `excepted` down with it. Put the reading in the
  commit message, where it stays findable; do not reword the marker to match,
  because there is no finding to match.
