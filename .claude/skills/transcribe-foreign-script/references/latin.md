# `LATIN` — the legends a codepoint test cannot see

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** `screen` reporting a non-zero `LATIN` count.

## `LATIN` — the legends a codepoint test cannot see

`pdfmd` does not always leave an Arabic legend as Arabic codepoints. On plenty
of pages it reads the script as Latin letters and punctuation instead, and
`RAW` is then structurally blind to it. `ONS_158` is the case that forced this:
it screened clean with five body-text legends sitting in it untranscribed, one
of them the entire subject of its article.

```
<(^ ^,>4JU / ^\ ^^\y J / **diij-oooi ( o b v )** j ^ li / sLi / *jjSi* ( r e v )
-> بسمرقند / و نواحي اين / شهر هر كه (obv) نكيرد / كناه / كا بود (rev)
```

**A bare "run of unpronounceable tokens" test is not usable**, and it is worth
knowing why before anyone loosens this one. Measured over the corpus, only a
small minority of what it flags is this skill's property — these in descending
order of size, the first two together most of the population:

| what it actually is | whose it is |
|:--- |:--- |
| already carries real codepoints | `RAW`'s |
| Latin-Extended: legitimate diacritics, or broken-cmap mojibake | `fix-ocr`'s |
| genuine candidates | this skill's |
| C0 control bytes from a dead font cmap | a different defect, a different remedy |
| Cyrillic bibliography | not a defect at all |

Three narrowings cut that to a short worklist, the great majority of it real:

- tokens of those other kinds never count towards a run, so a mojibake run
  stops qualifying while a correctly accented word merely ends a run;
- the noisy tokens must be a real share of the line (`LATIN_MIN_DENSITY`,
  0.15), not four in eighty, which ordinary prose throws up by chance;
- a side label or gloss — `Obv.`/`Rev.`, `legend`, `inscription`,
  `countermark`, `(= `, "Which means" — must sit within one content line.
  Punctuation between a legend's lines (`/`) is skipped rather than breaking
  the run, because that is how these are printed.

The gloss requirement costs recall and buys two things: precision, and the fact
that what it keeps is the legends a render can *corroborate* — so they land as
`script-ok` rather than `script-guess`.

**`LATIN` never counts towards "to review" or the exit status**, the same way
`detect-missing-figures` treats `UNCOVERED` and `RULED`. A file whose only
finding is `LATIN` still screens clean. It needs no new marker: `script-ok` /
`script-guess` / `script-deferred` retire it like any other finding.

Two things it will hand you that are not Arabic legends, both worth a look of
their own rather than a transcription: Greek legends written with LaTeX-style
escapes (`ΒΑ\SigmaΙ\LambdaΕΩ\Sigma` for ΒΑΣΙΛΕΩΣ, in `ONS_186` and
`ONS_192`), and plate labels, which are artwork and belong in
`script-deferred` under the layout test in `SKILL.md`'s Hard constraints.
