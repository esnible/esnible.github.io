# The confusion matrix

`fix-ocr`'s letter work is a sequence of guesses about which two characters a
typewriter, a scanner and an English language model could have confused. The
first eye-read pass measured what that actually costs: on `ONS_176`, **374 of
452 corrections were plain letter confusions drawn from a very small set**,
each recurring dozens of times (#391):

| family | examples |
|---|---|
| `rn` → `m` | govemor, Smimova, tumed, Eastem, northem, pattem, intemal, retum |
| `ri` → `n` | nght, vanous, descnbed, tndent, countnes, wn tten, pnces, Bichunn |
| initial `I`/`J` → `l` | llisch, lapanese, luly, lndravasu, liangxi, lournals |
| `y` → `v` | vears, monev, Societv, tvpe, majonty |
| `j` ↔ `i` | obiects, proiects, Naniing |
| `ru` → `m` | mler, mlers, mled, raling |
| `f` → `t`, `fl` → `ll` | trom, tound, llan, tlan, tlnancial |

The same families turned up independently on `ONS_175` and `ONS_178`, read by
agents that never saw each other's output. That reproducibility across three
files is what makes this a table rather than a hunch.

The table is `.claude/skills/fix-ocr/confusions.tsv`. It is read by three
consumers, through `confusions.py`, rather than copied into each:

| consumer | what it asks for |
|---|---|
| `detect_word_disagreements.py` | the `words` screen's `SHAPE` tier, both directions, `scope` words/both |
| `propose_confusions.py` | the `proposals` screen, every enabled row, with `where`, `min_len` and `oneway` applied |
| `scripts/find_real_word_confusions.py` | every letter pair, for the `flagWords` review |

A row added for the proposer therefore cannot silently move the `words`
screen's count: that screen reads only the legacy rows, both directions.
`scope` says which consumer may use a row — `words`, `proposals`, `review`
(the `flagWords` tool's own pairs, such as `c ↔ e`, which no screen proposes)
or `both`; `oneway` says the proposer may use only the direction written,
while `words` still compares both spellings.

## Two populations, because cspell cannot see one of them

The matrix is not a spellchecker. It proposes only where the damage has a shape
the rest of the pipeline cannot judge, and there are two such shapes.

**SPELL.** cspell rejects the whole token. The gates are the ones #391
measured:

- the edit is a known confusion from the table;
- exactly one candidate is in the corpus lexicon;
- the original is not a cspell word (it is in the unknown list by
  construction).

A multi-character confusion is allowed even when the damaged form is frequent:
`Smimova` occurs 219 times in this corpus and is still damage. The
one-character rules the proposer reads are the specific #391 families —
`v → y`, `t → f`, `i → j`, initial `l → I/J/j` — not the generic legacy
swaps (`i → l`, `n → r`, `h → b`, `c → d`), which are `scope` `words`: the
`words` screen compares those both ways, while the proposer does not read
them. Frequency is not the filter here; the table is. `tifl → till` passes
every gate and is wrong. It is adjudicated, not filtered.

**SHAPE.** cspell cannot see the damage because it splits on the mark before
lookup (#397): `kuru5`, `kuru$`, `kuru§`, `kuru?`, `c0in`, `m0dern`. The gate
is the token's shape, the candidate's corpus attestation, and the original not
being attested above the lexicon floor. `kuru5 → kuruş` is the worked case,
and the reason the first design could not reach it: cspell passes `kuru5`
because it looks up `kuru`, so no unknown-list screen ever sees the token.

A shape is a digit or one of `$`, `§`, `?` standing *inside* a word, with at
least three letters. The position matters, and it cost a corpus run to learn:
`H4`, `4f`, `E5`, `1V`, `5c` and `B1a` are catalogue and coin codes, a one- or
two-letter stem with a number attached. Counting them as damage proposed 154
repairs of `a → 4` and 142 of `i → 1` on `IS_015`'s legends alone. The measured
damage words are longer — `c0in` is the shortest at three letters — and the
codes are the two-letter stem. A damaged form that is itself frequent is
excluded too: `vv` occurs 92 times as the Russian `вв.`, and a frequent damaged
form is how `clean-dictionary`'s defect (#305) would teach the lexicon its own
spelling and then defend it. No token carrying a digit or a mark may enter the
lexicon.

## The candidate is the corpus's own spelling

The lexicon is lowercased so that `Japanese` and `japanese` are one word, but
the edit has to be written in the spelling the corpus prints. The proposer
therefore keeps a surface map and canonicalises a candidate to the most
frequent surface form:

- `luly` under `l → J` is **`July`**, not `july`;
- `lournals` under `l → j` is **`journals`**, not `Journals`;
- `kuru5` under `5 → ş` is **`kuruş`**, the form the corpus prints 49 times.

The case of the candidate decides whether the finding needs a render. `luly →
July` changes the token's capitalisation; the matrix may propose it, but the
edit is not appliable without the page image, so the finding carries
`NEEDS-RENDER`. `lournals → journals` changes no case and is an ordinary letter
fix. This is the same line `fix-ocr`'s Hard constraints draw: a case repair
rests on a render, while a letter-level repair (including a digit/letter swap
and a mark the OCR dropped) does not need one.

## Commands

```
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py scan <STEM>
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py rows <STEM>
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py corpus --out proposals.tsv
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py edits <STEM> verdicts.tsv
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py calibrate
```

`scan` writes one line per finding with the token, candidate, rule, original
and candidate corpus counts, tier, and `NEEDS-RENDER` where a case change is
involved. It exits 1 while anything is outstanding, 0 when clean, 2 when the
stem has no Markdown. Its footer gives the blind count: the population tokens
in an address or carrying a non-Latin letter, which this Latin matrix cannot
judge. Those are `clusters`' and the script screens' work, not a gap in the
file.

`rows` is `survey.py`'s dialect and is also shaped for `crop_sheets.py` (file,
label, anchor). It is not a batch. The `proposals` row of `docs/screens.tsv`
is measured from it.

`corpus` writes the whole adjudication TSV: one row per finding, with the
columns the review page needs. `--weak` adds the `?`-mark tier, whose
precision is not measured yet; it is off by default.

`edits` reads that TSV back with a `verdict` column and prints an
`apply_edits.py` batch for the accepted rows. Verdicts are `accept`, `reject`,
`defer` and `rendered`. A row whose `needs_render` is `1` must say `rendered`,
not `accept`; a file with no `needs_render` column is treated conservatively as
needing one, so a hand-made TSV cannot slip a case change through. A token may
have one accepted candidate and one rejected one — that is how an `AMBIGUOUS`
finding is resolved — but two accepted candidates is refused as mixed. The
batch is a count per token, exactly what `apply_edits.py` verifies; no
Markdown is written by this screen.

`calibrate` prints the corpus size, the two populations, the tier split, and
the findings per rule. It is how to re-derive the counts on a newer corpus
rather than trusting the numbers here.

## The tiers

| tier | meaning | what to do |
|---|---|---|
| `PROPOSED` | one candidate survived every gate | read it; accept or reject |
| `AMBIGUOUS` | two or more candidates survived | the line, or a render for a case candidate, picks one; reject the rest |
| `WEAK` | the `?`-mark rule | behind `--weak`; a real sentence-ending `?` has the same tail |

A mark repair is preferred over a letter repair when both produce a candidate:
`kuru5` is `kuruş`, not `kurus`, because the mark is the thing that is damaged.
If several letter repairs remain, the file's own spelling is the next tiebreak:
a candidate the file already uses is preferred over one it never does. Neither
tiebreak is evidence enough to write without the read; they only decide what
the worklist puts first.

## What the eye still owns

The matrix is a proposal engine, not an oracle. These stay with the reader:

- **The page is genuinely inconsistent.** `Bhennākaṭa` / `Bheṇṇākaṭa` /
  `Bennākaṭa` / `Beṇṇākaṭa` — four spellings of one place name on one `ONS_178`
  sheet, each confirmed by zoom. Normalising them would destroy what the page
  prints.
- **The page's own typos**, preserved on purpose: `newlsetter`, `deocrated`,
  `weakend`, `ouskirts`, `athough`, `indentify`. A lexicon-valid candidate
  exists for every one and is wrong. `source-typo` or `docs/exceptions.tsv`
  is where that verdict goes.
- **Book Pahlavi** (`ONS_178` `d146`), which is not reliably encodable at all.
- **A transliteration the page genuinely prints.** `i → j` is one-way for this
  reason: it repairs `obiects`, while the reverse would normalise `Istorija`,
  `Srednej` and `nadpisej`, which are the page's own convention. `l → I`,
  `l → J` and `l → j` are one-way for the same reason: the token begins with
  `l`, and the candidate's initial is the letter the OCR lost.

A finding read and rejected retires through the vocabulary every other screen
uses: a dictionary addition for a legitimate rare word, `glyph-ok` or
`source-typo` for a word the page really prints, `script-*` for a legend, and
`docs/exceptions.tsv` for a class. The proposer reads the markers and the
exceptions table before it offers a finding, so a verdict already reached is
not asked for twice. The first seeded rows are `Tifl` (the `fl → ll` family's
wrong member, which #391 names) and `liii` (a Roman numeral in a citation,
where both `ii → n` and `ii → u` are lexicon-valid and both are wrong).

## Limits

- **The matrix is Latin.** A token with an Arabic, Greek or other non-Latin
  letter is counted blind and left to `transcribe-foreign-script`; a token in
  a web address is left to `words`/`eavesdrop` rather than guessed at.
- **A candidate must be attested at least 20 times.** A proper noun the corpus
  has never spelled right gets no proposal, however clear the damage. That is
  the price of not inventing a reading; `clusters` ranks those tokens instead.
- **Unique is not the same as right.** `tifl → till` passes every gate. The
  worklist exists because the gates narrow the read, not because they replace
  it.
- **The text layer is not a second opinion in the `ONS_172`–`ONS_185` band.**
  `docs/pdf-sources.md` says which files reused the PDF's own layer; a later
  phase can corroborate a proposal against an independent layer there, but
  this screen proposes from our text alone, which is the harder and more
  valuable case (#391).
- **No write.** `edits` prints a batch; `apply_edits.py` still has to be run,
  and its line-count invariant, count-per-token check and dry-run diff are
  what stand between a proposal and the corpus.

## Measured

At the first corpus run (264 files, 2026-12-17), the proposer reports **1,633
findings in 72 files** before exceptions; with the five `?`-mark findings
behind `--weak` and 30 findings retired by `docs/exceptions.tsv`, the
`screens.tsv` row totals **1,598 outstanding in 69 files**. That is against
#391's 1,370 SPELL occurrences in 82 files and the 452-correction `ONS_176`
read. The distribution is dominated by the families the issue named: `ri → n`
445, `rn → m` 236, `ii → u` 210, `v → y` 144, `in → m` 131, `t → f` 121,
`li → h` 106. The `ONS_176` count is 60 rather than 374 because that file's
pass has already applied most of the 374.
