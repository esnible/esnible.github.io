# The boundary screen's oracle, its guards, and its alignment

<!-- Moved out of SKILL.md so a pass pays for it only when the label that needs it appears. Nothing here is deleted: it is the argument behind a label, the thresholds, and the files that forced them. -->

**Reached from** a refusal you did not expect from `detect_lost_boundaries.py`, a finding you think it should have reported, or any change to `inside_open_run` or the seam test.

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
