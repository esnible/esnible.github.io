# Words the extractor broke around a diacritic

The argument behind `detect_split_words.py` (#429). Open it when a finding
reports `UNCONFIRMED` or `MARKUP`, when a `split-ok` marker goes `STALE`, or
before changing what the screen will write.

## Why a spellchecker cannot have this one

`clean-ocr-formatting`'s step 5 used to hand word-internal spaces to cspell.
For a break one letter wide that cannot work, and the reason is structural
rather than a matter of tuning. A spellchecker flags a fragment that is not a
word; `B ā k ū ya` leaves `B`, `ā`, `k`, `ū` — single characters, which cspell
ignores — and `ya`, which is a word. Nothing survives the break to be flagged.

Run on the sentence #429 opens with, cspell flags `Lach`, `Warth`, and misses
`B ā k ū ya`, `K ī r ā n`, `Nakhjaw ā n`, `Tabr ī z`, `Tifl ī s` — four of the
nine mints in one sentence, in a file that had passed a cspell pass. `Lach`
and `Warth` were caught for an accidental reason: they happen to be two or
more letters and not words. **The macron is not what defeats the checker** —
both of those were flagged with their macrons intact.

That is why this screen keys on the shape of the break and never on a
dictionary, and why its row is in `docs/screens.tsv`: a defect no screen
reports is a defect nobody is measuring.

## The witness, and the lexicon that looked like one

`pdfmd` inserted the spaces; the publisher's text is whole and still in the
PDF's own text layer, so a join can be confirmed without opening a page. Two
foldings earn most of the confirmations: closing the hyphen the publisher
broke a word on at a line end, and folding curly apostrophes to straight.
Together they took ONS_190 from 267 confirmations to 342.

**The corpus Markdown is not a second witness.** Building a lexicon from
`jons/*.md` and joining to the longest attested form truncates the word
instead of repairing it, because the *broken prefix* is itself attested
elsewhere in the corpus — `Mahā`, `Shā`, `Atā`, `Unā`, `Musā` are all whole
tokens somewhere. Measured against the PDF's answer on four files it gave 24
wrong joins: `al-Nā sir` for `al-Nāsir`, `Musā firids` for `Musāfirids`. The
pooled *text layers* carry what the publisher set, and that is the only
vocabulary that can answer this question. The pooled witness is also the
smaller half of the job — 57 joins corpus-wide against 3,350 — so a `LEXICON`
verdict is a convenience, not the mechanism.

Two guards on it, both the result of a bug found in rehearsal:

- **An attestation floor of 2.** A run whose chain is a single `ā` matched the
  bare `ā` that some issue's text layer holds, scored `LEXICON`, and "joined"
  one token — a no-op that reported as a repair and came back on the next
  scan. ONS_190 had 16.
- **The pool is anchored to the repo's corpus, not to the working directory.**
  Rehearsing `fix` on a one-file copy pooled that one file and turned 14 real
  findings back into `UNCONFIRMED`, so the rehearsal disagreed with the scan it
  was rehearsing. Only the Markdown side moves for a rehearsal
  (`shared/mdpath.py`); the witness stays where it is.

## The cache is not an optimisation

`survey.py run --all --screens splits` invokes this screen twice a file, in a
fresh process each time, and a cold pooled build is 25 seconds: four hours of
PDF parsing to write one number per file. Each PDF's word list and the
affected-file listing are therefore kept under `$XDG_CACHE_HOME/ons-split-words`,
keyed by a digest of what the answer depends on — the PDF's size and mtime, or
the corpus listing. A stale cache cannot happen: a changed input is a
different key and a different file. Warm, a scan is 0.3 seconds instead of 20.

Repairing a file changes its size, so the affected listing is rebuilt exactly
when the affected set can have shrunk.

**The temporary file is named per process.** `survey.py` runs screens in
parallel, and a shared temporary meant two processes writing one cache file
while a third read it: ONS_058 measured 1 finding during the corpus run and 0
a few minutes later, because a truncated vocabulary cannot confirm a join. The
direction of that failure is benign — a short vocabulary confirms less, never
more, so no wrong join can come of it — but a measurement nobody can reproduce
is not a measurement, which is the whole point of the table it feeds.

## How far a run reaches

A run is an alternating chain — fragment, diacritic, fragment — widened by up
to three tokens on each side. Both halves of that are load-bearing.

The chain is what stops the run. The first version extended over any
single-space gap, and in running prose every gap is a single space, so it
swallowed whole clauses (`The decisive battle between the Khazars and
Sa' ī d al-Harash ī took place...`).

The window is what lets the right word be proposed. `Kharo ṣṭ h ī` carries
two of its diacritics in one token, so the chain starts at `ī` and the word
begins three tokens to its left; `'At ā -Malik` continues across a token that
opens with a hyphen. Widening is safe **because the witness arbitrates** — a
window that reaches too far proposes a string no PDF contains, and the
candidate is discarded.

One run is not always one word. `'Al ā al-d ī n` is two (`Alā`, `al-dīn`), and
`Al ī ibn` is one word plus a word that was never broken. So the screen covers
the run with non-overlapping confirmed extents, longest first, and writes
**nothing unless every break in the run is covered**. A run half-rejoined is
worse than an untouched one, for the reason #429 gives about files: the
survivors stop looking systematic.

## The markup class is not started here

`*Kit* ā *b Mu'jam al-Buld* ā *n*` is the same defect inside emphasis, and a
blind join corrupts the italics — which `pdfmd` did not re-read from the fonts,
so the Markdown is the only record of them. Those runs are counted `MARKUP`
and left. `touches_markup()` reads the chain and its immediate neighbours, not
the whole window: keyed on the window it deferred nine runs in ONS_190 whose
own break is plain prose and whose only sin was standing three tokens from an
italic title. A join is separately forbidden to contain a markup character, so
nothing crosses a marker even when the window reaches one.

## What the residue turned out to be

The first pass left 363 UNCONFIRMED findings, and sending a reader to a page
for each would have been the wrong answer to most of them. Measured, they were
four populations, and only one needs a page:

- **99 `CMAP`.** The word is broken by a codepoint `pdfmd` could not decode --
  `Gharn ā  a` for `Gharnāta`, ` abar ī` for `Ṭabarī`, ` afaw ī`
  for `Ṣafawī`. The PDF holds the same character (`Fatābād`,
  `Safawī`): it is a subsetted font's own cmap, which is #222's work.
  Joining here repairs half a word and leaves the half that carries the
  meaning, so the screen defers instead.
- **101 `WORD`.** The publisher set the diacritic as a word: `trouvé à
  Umm-Hajarah`, `marca de sello ó de estampilla`, `the long a and e vowels are
  represented by ā and ē`. The text layer settles these with no page and no
  marker, which is better than a marker -- there is no file edit to go stale.
- **37 `ISOLATED`.** Nothing adjacent to join.
- **126 UNCONFIRMED.** What is actually left: a hyphenated compound
  (`Sh ā h-j ī -k ī -Dh ē ri`), a name with an `ʿayn` the text layer spells
  differently (`Ism ā ' ī l ī`), `Gajalak ṣ m ī`, and on scanned files the
  letter-level garble that only a page can settle.

The 12 `stands-alone` findings on *scanned* files stay in that last group on
purpose. `General M. ü Chemiaev` is `M. G. Cherniaev` and `Constans ö
(641-668)` is `Constans II`: both encodings read the same pixels and made the
same mistake, so their agreement is not a witness. That is the whole reason
`stands_alone()` asks `docs/pdf-sources.tsv` first.

## What an UNCONFIRMED finding usually is

About 7% of findings, and on a repaired file they are most of what is left.
Three kinds, and only the third is a repair:

- **A diacritic that is standing alone on purpose** — `the retroflex ' Ļ ' for
  normal 'L'`, a letter being discussed as a letter; or a French title,
  `Troisème lettre à M.F. Soret`, where `à` is a word. Settle these with a
  marker; they are not breaks.
- **A word the Markdown has already been edited to carry**, where the text
  layer and the Markdown have diverged for a good reason.
- **A real break the text layer does not hold** — a scanned page, a word only
  the image has. That one needs the page, and it is a crop-sheet job like any
  other (`docs/running-a-pass.md`).

A marker is a single inline comment on a line that has text on it, keyed on
the run's own tokens:

```
<!-- split-ok Troisème|lettre|à|M.F|Soret|sur reason=a French title; the à is a word -->
```

The key is the run, not a line number, so it survives a pass that moves lines.
Two identical runs in one file share one verdict — the same claim made twice.
A key that matches no run anywhere in the file reports `STALE`, in every mode
including `fix`, and makes the exit status non-zero: the text it was judging
has gone, so the verdict is protecting nothing.

## Two runs, one line

The window is three tokens wide on each side, so two runs in the same line can
reach the same tokens — and applying both joins edits text rather than
whitespace. On the first corpus run `Ab ū 'lQ ā sim Sharmazan` came out
`Abū'lQāsimrmazan`, three letters gone, and `Mad ā 'in ī and Ibn` came out
`Madā'inīd Ibn`. Two files out of nineteen; the other seventeen were correct,
which is exactly why the check has to be mechanical.

Two guards now, deliberately redundant. A join whose characters another join
on that line has already claimed is `REFUSED` at scan time, so the count stays
honest; and `apply()` rebuilds each line, tests the whitespace invariant on
*that line*, and throws the line away if it fails. The second is the one that
makes the failure impossible rather than unlikely.

## Run `fix` to a fixpoint

A pass can expose a join the pass before it could not see: a run that was
refused for overlapping another, or one whose window only reaches the right
word once a neighbour has been closed up. `ONS_Supplement_205` gave up two
more joins on a second run. Re-run `fix` until `batch` prints nothing.

## Verifying a pass

This repair only ever deletes spaces, which makes it exactly checkable rather
than approximately: **the file with all whitespace stripped must be
byte-identical**. Then the bytes removed must equal the space count `fix`
printed, the newline and blank-line-run counts must not move, the asterisk,
comment and pipe counts must not move, and `detect_severed_paragraphs.py` must
report what it reported before. On ONS_190 all of those held and two bugs had
already been caught by re-running `scan` on the output — the right last step,
because a written join must not still be a finding.

**Audit the words the pass created, not only the whitespace.** The invariant
proves no character was lost; it cannot prove the spaces were deleted in the
right places, because a wrong join preserves every character too. So diff the
token multisets against the pre-pass file and require every token the pass
*created* to be attested in a text layer. Over the first 19 files that was
3,909 new tokens, 0 unattested:

```python
before = Counter(key_of(t) for t in old_text.split())
after  = Counter(key_of(t) for t in new_text.split())
for tok in (after - before):
    assert tok in pdf_words(stem) or pooled.count(tok)
```

**cspell's unknown count rises, and that is the pass working.** On ONS_190 it
went 548 → 578: `Akhl`, `Ardab`, `Bishk` and their fellows left the list, and
`Akhlāt`, `Ardabīl`, `Bishkīn` joined it — whole words, now visible to a
checker that could not see the fragments. Classifying those is `fix-ocr`'s
job and the entries are `clean-dictionary`'s; do not treat the rise as damage.
