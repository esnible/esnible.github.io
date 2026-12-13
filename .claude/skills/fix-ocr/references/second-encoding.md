# The five tiers of a second-encoding disagreement

*A `fix-ocr` reference.* Read it when `detect_word_disagreements.py scan`
reports a tier you did not expect, when a `glyph-ok` marker turns out to have
retired more than it should, or when the second encoding corroborates a
reading and the page does not. The Hard constraints, Workflow and Verification
steps that govern every fix here are in [`../SKILL.md`](../SKILL.md) — which
is also where an *above* or a *below* in the text points, wherever this file
does not hold what it names.

The commands, the tier table, the `words` row and the one caution that must be
read before any finding is trusted are in [`../SKILL.md`](../SKILL.md), under
*The words a second OCR of the same PDF reads differently*. The script's own
module docstring has each tier at length, and is the fullest account of all:
`head -60 .claude/skills/fix-ocr/scripts/detect_word_disagreements.py`.

## Why a bare diff is not the screen

A bare diff is useless — ONS_171 yields 3,211 token disagreements, because two
engines reading a page of Russian bibliography disagree constantly and neither
is right. What is informative is a disagreement where *our* side carries the
mark of damage. Five tiers say so, and the table naming them is in
[`../SKILL.md`](../SKILL.md).

`SHAPE`, `SPELL` and `ODD` are much the largest three corpus-wide, in that
order, and `GLUE` and `CAPS` are small. A file that has been worked keeps
something like a seventh of what it first reported, and two fixes to how a
finding is *retired* account for the rest of the corpus-wide movement — both
of them about `glyph-ok`, and they pull in opposite directions.

## Retiring a finding: two fixes that pull in opposite directions

**A quote mark of a different kind is not a disagreement.** The two encodings
print `"withdrawers"` against `'withdrawers'`, `Mu’awiya` against `Mu'awiya`,
`al-Mu‘tamid` against `al-Mu'tamid`; in a corpus of transliterated Arabic
that shape is everywhere. `unquoted()` normalises the *kind* of every quote
mark before the two spans are compared and leaves the *presence* alone, so a
dropped `ayn — ours `Mut'` against their `Mut` — still reports. It silenced a
handful of findings, every one of them noise.

**A marker naming a word cannot settle a `GLUE` finding**, because a `GLUE`
finding is one where both encodings agree on the words and differ only on
what is between them. ONS_171's line 656 carries `glyph-ok 'Bull` from
another finding on the same line, and it was retiring `Elephant/ Bull` — a
question about the slash. Excluding the word names for that tier brought back
**a clutch of real defects** that markers had been quietly closing: `eight~hundned`
for `eight-hundred`, `tanga=44` for `tanga—44`, `op.cit,. p.` for `cit., p.`,
`"nine/tenths"` for `"nine tenths"`. The same pass also made `glyph-ok Farshi`
match the token `'Farshi'` that `WORD_RE` cuts with its quotes attached —
`edgeless()` strips a quote mark at a token's edge, where it is punctuation,
and never inside a word, where this corpus needs it (`al-Mada'in`).

## `SHAPE` is the tier for the damage every other screen is built to miss

Every word screen here decides by looking a token up — in cspell,
in a dictionary, in a list of odd characters — and the confusions that survive
a full pass are the ones no lookup can fail: `m` for `in`, `ot` for `of`, `bv`
for `by`, `ihe` for `the`, `onh` for `only`, `I he` for `The`, `pei lod` for
`period`. All of them spellcheck clean, on both sides. What they carry instead
is a shape: one substitution out of `CONFUSIONS`, the glyph pairs OCR actually
confuses (`e`/`f`, `t`/`i`, `r`/`i`, `a`/`4`, `rn`/`m`, `ri`/`n`, `in`/`m`,
`ly`/`h`, …), each entry either from "Common OCR error patterns" above or
measured on a file here. Two substitutions are allowed when the token counts
differ, because an English word does not divide in two and the split is
evidence of its own — that is how `Tl Ih` reaches `THE`. Only substitutions
count: a free insertion or deletion does not, which is what keeps
`tanga`/`tang` out and lets `m`/`in` in.

## `GLUE` and `CAPS` are small, narrow, and worth running

`GLUE` is the only screen in the repo that can see the shattered `Æ` of a coin
catalogue where the shards left the tokens intact — `38..E of Azilises`
tokenises exactly as their `38) E` does, so no word disagrees and the `38. Æ`
the page prints leaves no trace in any token. `CAPS` reads the one thing both
encodings take off the same ink and neither normalises.

## Two cautions before you trust a reading

Both are in the script's docstring at length too. A reading
corroborated by a second encoding is still a candidate — *both* engines being
wrong is ordinary, and ONS_171's `Accordind` comes back as `Accorded` when the
page says `According`. Where our side is a plausible English misspelling
(`beseiged`, `quarelled`, `certainely`) the second engine's language model has
probably normalised what the typist actually wrote, which is the *spelling the
engine normalised* trap in [`../SKILL.md`](../SKILL.md); the answer there is
usually `source-typo`.

The third caution — that a `SHAPE` finding on a token under four
characters has had no direction test — is in [`../SKILL.md`](../SKILL.md),
because it governs every finding the screen reports rather than only the
ones that bring you here.

## The count is about the part the oracle could see

Read the footer's second line before reading the tiers:

```
<STEM>: N of M of our tokens (P%) unscreened -- A where their encoding has no
counterpart, B in a region too wide to refine. Unscreened is not clean.
```

Where their encoding has no counterpart for a region of ours, every tier above
reports nothing — and nothing is what they report for a region both encodings
agree on. The two were indistinguishable until #362, so a `words` count read
as "this many findings, and the rest of the file is screened".

The motivating case is a bibliography footnote whose four garbled tokens are
unknown to cspell and in no project dictionary, so dictionary masking is not
the explanation: the second encoding had dropped that page's footnote
apparatus wholesale, leaving hundreds of our tokens against one of theirs. The
screen's width limit then correctly declined to read a region that wide,
because *a reading taken off one of those is a guess about a region, not a
word*. Declining was right. Declining silently was not.

What follows for a pass:

* A high blind share **raises** a file's claim on a page read rather than
  lowering it, and it is the one part of a `words` row that a better oracle
  rather than a reader could fix. Rebuilding the encoding is an option before
  reading the pages — see the note on rebuilding in `triage-corpus`.
* **Nothing here is settleable by marker.** `glyph-ok` and an
  `exceptions.tsv` row record a verdict on a finding; a blind region produced
  no finding. Writing a marker against one would be excusing text nobody has
  read.
* The figure is a lower bound. Our token compared against their one surviving
  unrelated word and rejected on shape is not counted, though it was no better
  served than one with no counterpart at all.

Not covered by this, and a different problem with a different remedy: a
passage their encoding put *somewhere else*, which is a document-level
alignment failure no tier can reach. The script's "honest limits" has it.
