# The heads neither screen reports

<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a file where `scan` reports nothing and the rendered Markdown still reads wrong.

## How much of the corpus this is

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

## Working that gap by hand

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
  `OVERSET` mechanism described in [`signals.md`](signals.md), in bulk: a head neither screen can see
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
