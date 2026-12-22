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

## The markup class: one span, cut at every diacritic

`*Al-K* ā *mil f* ī *at-T* ā *r* ī *kh*` is one italic title. `pdfmd` closed
the span at each diacritic and opened a new one after it, so the defect and
the broken markup are the same accident -- and `merge_emphasis_runs.py`, which
exists to put one span around a phrase it marked a word at a time, cannot
touch these: its rule is that **nothing but whitespace** may stand between two
spans it merges, and the diacritic is exactly what stands there. Run it over
these files and it reports nothing at all.

**The unit of repair is the group, not the word.** Joining word by word and
leaving the delimiters where they fell gives
`*Al-Kāmil fī *at-Tārīkh*,` -- which renders worse than the break did. So a
group is every span the breaks run through, plus the words that cross their
edges, and it is rewritten whole: one span around the mended phrase.

The witness is the same witness. The line is read again with its asterisks
taken out -- the only way `find_runs` sees a chain at all, since with them in
place the tokens are `Al-K*` and `*mil` -- and what comes back is mapped to
where it sits in the real line through an index the stripping keeps.

### What the group may not do

- **Reach past the word into prose.** Outside the outermost span a group may
  take only the rest of a word a break runs through: `*Isl* ā *m* ī` is
  `Islāmī`, and the `ī` is italic because the word is. A space out there means
  it is reaching into roman text, and wrapping that would invent emphasis.
- **Cross a marker this skill does not own.** A bracket, a pipe or a backtick
  inside the phrase is somebody else's structure -- a link, a table cell,
  code. Five groups, all of them bracketed translations in ONS_198.
- **Mix delimiter widths.** `*` against `**` would close a span other than the
  one it opened. Two runs in the whole corpus.
- **Close over a break it cannot repair.** A diacritic inside the group that
  no join covers is almost always #222's undecoded glyph -- `*al-sul* Ò *ān*`.
  Merging the spans around it would bury half a repair inside one span, and
  then the reader can no longer see where the damage is. The group is left
  whole, and the file keeps the finding.

### Punctuation belongs to the sentence, not the title

A token carries its punctuation -- `n*,` -- so a group that reaches the end of
one reaches past the word, and the first version wrapped the comma with it:
`*Kitāb Mu'jam al-Buldān,*` for `*Kitāb Mu'jam al-Buldān*,`. Trimming the
*extent* to its outermost letters looked like the fix and was not: it shrank
the group below the spans it had to include, so the rewrite dropped an
apostrophe out of `*'* ā *mil*` and the invariant refused the line -- taking
two good repairs on it down as well. The extent stays whole and the trailing
punctuation is emitted after the closing delimiter instead.

### The other screen is the oracle, and then the finisher

Mending the word leaves the two spans it was cut into separated by nothing but
a space, which is precisely what `merge_emphasis_runs` merges. Leaving that
for a later pass would be the worst of both: `*Islāmī* *Sikkeler Kataloğu*` is
a line this screen has half-repaired, and the half is only legible as damage
while the diacritic is still sitting in the gap. So that screen is run over
the line here and **its** answer is what gets written.

That is honest only where it had nothing to say beforehand. If the line
already held merges of its own, this pass would be writing another screen's
repair under #429's name, so the line is refused and `merge_emphasis_runs`
should be run over the file first. Across these 35 files it was already a
fixpoint on every line, which is why the class could be finished in one pass.

### One group is one finding

`*M* ā *wl* ā *y*` is reported by `find_runs` as two runs, because the markers
break the chain -- it is one word, `Māwlāy`. Counting it twice would say the
corpus holds more damage than it does, so a group already reported is not
reported again.

### Verifying it

The plain class could be checked by stripping whitespace; this one also moves
span boundaries, so the invariant is read with the asterisks out of both
sides. That is exactly the claim being made -- nothing but spacing and a span
boundary moved -- and it is enforced per line inside `fix`, where a line that
fails it is left as it was. Then: every token created is checked against a
witness, the line must be a `merge_emphasis_runs` fixpoint, and the count of
markers kramdown cannot close must fall.

Two guard bugs were caught by counts rather than by reading diffs, which is
what `docs/running-a-pass.md` asks for. One compared token offsets inside a
*slice* against absolute positions and so refused 1,054 groups as holding an
uncovered break; the other read a join's own deleted space as prose and
refused 460 more. Neither corrupted anything -- a guard that is too strict
only costs repairs -- and both showed up as a repair count far below what the
same logic scored on emphasis-stripped copies of the same files.

## What the residue turned out to be## What the residue turned out to be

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

## A second hypothesis that failed, recorded so nobody re-runs it

The residue is full of words whose *letters* the text layer agrees with and
whose *diacritics* it spells differently -- `V ā si şţ h ī putra` against a
page that may print `Vāsiṣṭhīputra`. Since a join is a claim about where the
spaces go and not about which diacritic is right (#392), folding both sides to
plain ASCII before the lookup looked like a free way to confirm them.

It is not. Folding is case-insensitive and these candidates are short, so it
matches fragments to unrelated words: `àla` to `Ala`, `mī` to `mi`, `Bā` to
`ba`, `rū` to `ru`, `ūr.` to `ur`. Of 21 folded matches over the whole
residue, 3 were real (`MUḤAMMADIYYA` to `Muḥammadiyya`, `Al-Hārūniyya`,
`gajalakşmi`) and the rest were noise. A length floor would keep the three and
drop the rest, which is three findings for a second vocabulary and a second
way to be wrong. Not worth it; those three went to a page like the others.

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

## The page-read round

What was left after the mechanical verdicts went to crop sheets and readers,
the way `docs/running-a-pass.md` prescribes: `crop_sheets.py sheets <STEM>
--rows` at about five findings a sheet, one reader per group of volumes,
replying `JOIN <the word as printed>` / `KEEP` / `?` and deciding nothing. Four
readers covered 47 findings over 22 files for about 170k tokens between them,
and no page image entered the deciding context.

Three things worth keeping from it:

- **Ask for the word, not for a verdict.** A reader who reports
  `JOIN Shāh-jī-kī-Dhēri` has given a transcription that can be checked
  against the Markdown's own letters before it is written. Six rows of ONS_193
  are three overlapping runs of that one name on two lines, and all six came
  back identical.
- **`?` is most of the value.** Ten rows came back `?` because the crop showed
  a different sentence or no band at all -- `crop_sheets.py` places a row by
  matching its words against the page's text layer, which is garbled in
  exactly the places a screen reports. Those went to a whole-page render in a
  second round rather than to a guess.
- **A reader can find a defect that is not yours.** ONS_189's `al- amr ā '`
  turned out to print `al-Ḥamrā'`: the Markdown has lost the `Ḥ` entirely, so
  joining what is left would assert the word is `al-amrā'`. The verdict is a
  `split-ok` marker naming the missing letter, and the repair belongs to #222.
  The same reading settled `General M. ü Chemiaev` (the page prints
  `M. G. Cherniaev`), `Constans ö` (the page prints `Constans II`) and a
  Cyrillic `Д.` that OCR turned into `ü` -- all `fix-ocr`'s, all recorded in
  the marker so the next pass does not pay for the page again.

**A page read is a witness like any other, and it writes the same way.** The
repair is still a space deletion, so it is still checkable by the invariant
below; what changes is who vouched for it. Where the witness is a reader
rather than the text layer, the audit of created tokens checks them against
what the reader reported, word for word.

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
