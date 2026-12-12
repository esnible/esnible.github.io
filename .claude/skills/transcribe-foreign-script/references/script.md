# `SCRIPT` — asking a second OCR of the same pixels

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** `screen` reporting a non-zero `SCRIPT` count, or the `script` row of `docs/screens.tsv`.

## `SCRIPT` — asking a second OCR of the same pixels

The other five verdicts read our own Markdown, and three of them are trying to
recognise script from the shape of the Latin letters `pdfmd` left where it was.
For the files that have one there is a better oracle: a second OCR at
`$ONS_SECOND_DIR/<stem>/<stem>.ou.md` (default `~/personal/ocr-junk`), the same
file `detect_lost_boundaries.py` and `detect_word_disagreements.py` align
against. Those two disagree about whether to trust it about *words*. This one
asks it about neither words nor letters, only about **script**: align the two,
and report where it has foreign codepoints and we have none.

`ONS_171`'s second encoding keeps the Arabic — as `$ \underline{\text{...}} $`,
LaTeX-wrapped and itself garbled — at six of the eight spans, including line
2705, which `INLINE` cannot see because `\\r\\` is indistinguishable from an
escape. **It is not a complete answer either**, and the two it misses say why:
the second encoding read line 1967's legend as the transliteration `(al-hahi)`
and line 2723's as the English word `said`. Both passes can read a script as
Latin, and when they both do there is no codepoint anywhere to find. `INLINE`
catches 1967; nothing catches 2723, a one-token legend with no second anchor
near it. Together the two verdicts see **all but one of its spans and all but one of
its lines**; `detect_marker_noise.py` has the remaining span, filed as a caret.

Three things about reading its output:

- **The cap that matters is on their side.** The run sits between two of their
  words, and `SCRIPT_MAX_GAP` (12) bounds how far apart the bracketing matches
  may be. Our side gets a loose cap (`SCRIPT_MAX_SPAN`, 800 characters) and no
  more: where they print eight Arabic words we print six Latin ones *and* six
  transliterations of them, so `ONS_171` line 320's span is 566 characters wide
  and entirely genuine. A tight cap there rejected all 26 of the file's runs.
- **The reported line is chosen, not computed.** A wide span covers several of
  our lines, and the bracketing word is often the last word of the sentence
  *before* the legend. The screen reports the first line of the span holding an
  `INLINE` anchor, and falls back to the span's start when there is none.
- **A substantial minority of findings land on a line with no `INLINE` anchor
  at all**, and that bucket is a mix. Some are the real prize — `ONS_168`'s catalogue of
  `Tongha (liüia)`, `Tonga (Kih)`, `Tonga (lili)` is garble `INLINE`'s alphabet
  cannot describe, since `liüia` carries a Latin-Extended `ü` and `Kih` has a
  vowel. Others are a legend `pdfmd` dropped outright, where our span is clean
  English and there is nothing on the page-side of the Markdown to anchor to.
  Both want the render; neither is a defect in the span.

Findings land across the files that have a second encoding, a few each, out of
the raw candidates left after the other five verdicts' precedence takes its
share.

Reading the Markdown is not enough to settle a `SCRIPT` finding, because the
second encoding's Arabic is garbled too — `مک` repeated six times where the
page has a fraction. It is a lead like the other three, not a verdict.


## Known limit

- **`SCRIPT` is only asked where there is a second encoding.** A minority of the corpus's files have a `<stem>.ou.md`, and `survey.py show --unmeasured` names the rest. Its `0` used to read two ways; it no longer does — `rows --only SCRIPT` exits **2** without one, so `survey.py` writes no `script` row for those files rather than a zero, and `survey.py show --unmeasured` names them. The `screen` header still prints `no second encoding` rather than `0 script span(s)`. Same convention as `boundaries` and `words` (#300).
