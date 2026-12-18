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
them. Frequency is not the filter here; the table is. `Taban → Tabari` passes
every gate and is wrong where the line is a Persian couplet (*tābān*,
"shining"). It is adjudicated, not filtered.

Two refinements came out of the first adjudication (#391's pilot, *Measured*
below), and each is a gate rather than a verdict because each was wrong every
time it fired:

- **The lexicon may not hold damage.** A word occurring 20 times is
  vocabulary unless cspell rejects it in every file *and* the matrix would
  itself repair it: `istoni` (32 occurrences) is `istorii` under `n → ri`,
  and was being offered as the reading of `istoiii`. Nine words fail the test
  and every one is damage — `smimova`, `tndent`, `istonia`, `kanm`, `tifl`,
  `mashnq`, `fand`, `istorua`, `istoni`; the frequent unknowns no rule
  touches (`kulah`, `Klady`, `Tiurgesh`) stay.
- **A lowercase Roman numeral is not a word or damage.** `liii` ("Wroth
  (1903), liii") and `iiib` (the die `F(iiib)`) have attested candidates under
  both `ii → n` and `ii → u`, and all eight such proposals were wrong. The
  test is numeral letters only, with an `iii` in them, so `liis` (*his*) and
  `ciip` (*cup*), which are damage, still come through.

The pilot also found a token the screen could not reach. cspell reports a
possessive whole, so `Smimova's` is an unknown of its own (11 times in
`ONS_175`, 10 in `ONS_178`), and no lexicon holds `smirnova's`. A possessive
with no candidate of its own is now proposed for on its stem, provided the stem
is not itself a corpus word, and the `'s` is put back: `Smimova's →
Smirnova's`, `Kulkami's → Kulkarni's`. That added 29 findings and removed none.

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
the edit has to be written in a spelling the corpus prints. The proposer keeps
every surface form of every word, and picks one in this order:

1. the mechanical substitution, if the corpus prints exactly that —
   `Earh` under `h → ly` is **`Early`** (the line is the title *Ancient Trade
   and Early Coinage*), and `luly` under `l → J` is **`July`**;
2. failing that, the commonest form in the token's own case shape —
   `XXX1` under `1 → i` is **`XXXI`**, `kuru5` under `5 → ş` is **`kuruş`**;
3. failing that, the corpus's commonest form, whatever its case — `AM1T` is
   `Amit` when the corpus prints no `AMIT`.

The first version went straight to 3, and it rewrote the case the OCR had
kept: `westem` came back `Western` in "the western Turks", `Atter` came back
`after` at the start of a sentence, `Thev` came back `they`. Each was flagged
for a render it did not need, with the wrong candidate on it. Choosing the
token's own case first took the corpus's `NEEDS-RENDER` count from 238 to 94.

The case of the candidate decides whether the finding needs a render, and
**every letter counts, not just the first.** `luly → July` changes the token's
capitalisation; the matrix may propose it, but the edit is not appliable
without the page image, so the finding carries `NEEDS-RENDER`. So does
`AM1T → Amit`, which keeps its initial and lowercases two capitals — the first
version compared only the initial and let it through. `lournals → journals`
changes no case and is an ordinary letter fix, and `XXX1 → XXXI` none either,
because a digit has no case. This is the same line `fix-ocr`'s Hard
constraints draw: a case repair rests on a render, while a letter-level repair
(including a digit/letter swap and a mark the OCR dropped) does not need one.

## Commands

```
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py scan <STEM>
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py rows <STEM>
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py corpus [<STEM>] --out proposals.tsv
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py edits <STEM> verdicts.tsv
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py calibrate
```

`scan` writes one line per finding with the token, candidate, the direction
that fired (`[m->rn]`, OCR first), the original and candidate corpus counts,
tier, and `NEEDS-RENDER` where a case change is involved. It exits 1 while
anything is outstanding, 0 when clean, 2 when the stem has no Markdown. Its
footer gives the blind count: the population tokens in an address or carrying
a non-Latin letter, which this Latin matrix cannot judge. Those are
`clusters`' and the script screens' work, not a gap in the file.

`rows` is `survey.py`'s dialect and is also shaped for `crop_sheets.py` (file,
label, anchor). It is not a batch. The `proposals` row of `docs/screens.tsv`
is measured from it.

`corpus` writes the adjudication TSV: one row per finding, settled against
`docs/exceptions.tsv` exactly as `rows` is, so its total is the `proposals`
total in `screens.tsv` and a verdict already reached is not handed back. A
stem narrows the rows to that file; the lexicon is still the whole corpus's.
`rule` is the table row and `edit` the direction that fired — the two
directions of one row are separate claims with separate precision —
`occurrences` the sites on that line. `--weak` adds the `?`-mark tier, which
is off by default (see *Measured*).

`edits` reads that TSV back with a `verdict` column and prints an
`apply_edits.py` batch for the accepted rows. Verdicts are `accept`, `reject`,
`defer` and `rendered`. A row the screen now says needs a render — a case
change, or a `WEAK` `?` the page may really print — must say `rendered`, not
`accept`, whatever the TSV's own `needs_render` column says; a TSV with no such
column is treated as needing one, so a hand-made file cannot slip a case
change through. A token may have one accepted candidate and one rejected one —
that is how an `AMBIGUOUS` finding is resolved — but two accepted candidates
is refused. So is a verdict on a row that is no longer a finding, and one
whose token has moved.

**The count on each batch line is the screen's, never the file's.**
`apply_edits.py` checks that the text occurs exactly as often as the batch
says; the first version took that number from a raw count of the same file,
so the check could not fail. `kuru§` occurs four times in `ONS_202` and the
screen reports three: the fourth is `100kuru§`, which nobody adjudicated. A
raw-count batch rewrites it anyway, and would rewrite a token inside a longer
word, a `glyph-ok` marker or a settled line the same way. Where the raw count
and the screen's agree the line is `token => candidate => n`; where they do
not, each reported line gets its own edit with enough of the line around it to
be unique in the file, and the other occurrences are left alone. No Markdown
is written by this screen.

`calibrate` prints the corpus size, the two populations, the tier split, the
excepted count, and the findings per row and direction. It is how to re-derive
the counts on a newer corpus rather than trusting the numbers here.

## The tiers

| tier | meaning | what to do |
|---|---|---|
| `PROPOSED` | one candidate survived every gate | read it; accept or reject |
| `AMBIGUOUS` | two or more candidates survived | the line picks one, or a render does for a case or diacritic choice; reject the rest |
| `WEAK` | the `?`-mark rule | behind `--weak`, because a real sentence-ending `?` has the same tail; always a render, recorded `rendered` |

A mark repair is preferred over a letter repair when both produce a candidate:
`kuru5` is `kuruş`, not `kurus`, because the mark is the thing that is damaged.
If several letter repairs remain, the file's own spelling is the next tiebreak:
a candidate the file already uses is preferred over one it never does. Neither
tiebreak is evidence enough to write without the read; they only decide what
the worklist puts first.

A **diacritic choice** gets no tiebreak. `ii` is how this OCR reads a `ü` as
often as a `u`, because the umlaut's two dots become the two i-dots. So
`ii → ü` and `ii → ū` sit beside `ii → u` in the table, and a token whose
candidates differ only by a mark (`Miinzen` → `Münzen` / `Munzen`) stays
`AMBIGUOUS` and needs a render. The file's own spelling would settle it
wrongly: `ONS_183` prints `Munzen` at a site where the page has `Münzen`, the
OCR having dropped the dots outright. A letter row that writes a mark needs the
page even as the only candidate (`Ciineyt → Cüneyt`, `Ayyiib → Ayyūb`), since
the corpus's spelling cannot say whether this page set the mark. A `mark` row
is not like that. The `5` in `kuru5` is itself the damaged `ş`.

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
not asked for twice.

A whole **direction** that reads mostly wrong is a third route, and the
cheapest: retire it in the table, so it is never proposed anywhere, rather
than read and reject it site by site. That is what became of the two first
seeded rows. `Tifl` (#391's expected wrong proposal) was 20 of the 21
`fl → ll` findings, and the row is now one-way `ll → fl`; its exceptions row
stays only as a guard. `liii` is the Roman-numeral gate's now, and its row is
gone.

## Limits

- **The matrix is Latin.** A token with an Arabic, Greek or other non-Latin
  letter is counted blind and left to `transcribe-foreign-script`; a token in
  a web address is left to `words`/`eavesdrop` rather than guessed at.
- **A candidate must be attested at least 20 times.** A proper noun the corpus
  has never spelled right gets no proposal, however clear the damage. That is
  the price of not inventing a reading; `clusters` ranks those tokens instead.
- **Unique is not the same as right.** `Chii → Chu` in `ONS_176` passes every
  gate, and the page prints `Chji` (Gao Sian Chji, the governor of East
  Turkestan). The worklist exists because the gates narrow the read, not
  because they replace it.
- **A lone `ii → u` was the weakest proposal that asked for no render.** It
  was right at 55 of 73 sites read to the end. The wrong ones were mostly a
  mark the page prints and the corpus spells plain: `Münstersche`, `Türk`,
  `Kül`, `yüan`, `daūla`, `mānūs`. It now keeps its no-render line read only
  where cspell, matching case and accents, knows the plain candidate and
  knows no `ü` or `ū` at the same position (`lone_u_gate`). Otherwise it
  carries `NEEDS-RENDER`. cspell is the right tool for *whether there is a
  choice*, never for *which mark the page printed*: a typescript may lack the
  umlaut (`docs/ocr-conventions.md`, "Diacritics cut both ways").
- **On a born-digital file the publisher's text layer is the page.**
  `docs/pdf-sources.md` names these files (`class` `digital` in
  `docs/pdf-sources.tsv`). They were never OCR'd, so an unknown there is
  usually a real rare word, and the matrix "repairs" it into a common one. A
  token the PDF's own text layer prints verbatim is therefore not offered. The
  layer's tokens are cached per PDF. A born-digital file whose PDF is not
  under `ONS_ARCHIVE_DIR` is not judged at all: `scan` exits 2 and survey
  leaves the row alone, and `corpus`/`calibrate` say how many they left out.
  The gate does not reach the scanned `ONS_172`–`ONS_185` band, whose text
  layer is the Markdown's own reading and corroborates nothing.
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

### The pilot: four files read to the end (#391)

The pilot took four files:
- `ONS_202`, whose five mark repairs prove the write path;
- `ONS_176` and `ONS_195`, the remaining worklists of files whose pass is
  otherwise done;
- `ONS_183`, the most varied file in the `ONS_172`–`ONS_185` band.

All four were adjudicated whole through the TSV:
- every finding got a verdict;
- every case, mark and `?` question was settled on a crop of the page at the
  scan's own resolution (150 dpi for all three scans);
- every write went through `edits` and `apply_edits.py --write`.

Of the 171 final findings, 23 needed the page: 18 marked `NEEDS-RENDER` and
the five `WEAK` ones. They were read from five crop sheets and three single
crops.

**Baseline.** The four files held 161 findings (`--weak` excluded). Read
against the page:

| baseline finding | n |
|---|---|
| right as offered | 133 |
| right word, wrong spelling (`Atter → after`, `AM1T → Amit`, `Earh → early`); the case check sent each to a render | 13 |
| wrong, and since retired by a row or a gate (`Deyi → Devi`, `istoiii → istoni`, `Salj → Sam`) | 3 |
| wrong, read and rejected | 10 |
| the page cannot settle it | 2 |

Six of the ten rejected were the most dangerous kind: `Miinzen → Munzen`,
`fiir → fur`, `Miinzkabinett → Munzkabinett`. They were offered `PROPOSED`,
with no render asked for, at sites where the page prints the umlaut.

**Refined.** The refinements are:
- the corpus's own spelling (`surface_for`);
- the lexicon-damage and Roman-numeral gates;
- the retired directions below;
- `ii → ü` / `ū` with the diacritic choice;
- the possessive gate.

After them the same files hold 171 findings. The 13 are respelled and the 3
are gone, and six `ü` readings and two possessives were added. The verdicts,
by the direction that fired:

| direction | right | rejected | page cannot say |
|---|---|---|---|
| `m → rn` | 40 | 0 | |
| `n → ri` | 33 | 1 (`Taban`) | |
| `t → f` | 19 | 0 | |
| `m → in` | 12 | 0 | |
| `h → li` | 12 | 0 | |
| `v → y` | 7 | 0 | |
| `ii → ü` | 6 | 0 | |
| `ii → u` | 5 | 8 | |
| the mark rows (`5`, `$`, `§`, `?` → `ş`) | 10 | 0 | |
| `l → I` | 2 | 0 | 2 |
| nine others (`l → J`, `1 → i`, `m → ru`, `f → t`, `li → h`, …) | 13 | 1 (`XXX1`) | |
| **all** | **159** | **10** | **2** |

That is 183 of 194 sites. Six of `ii → u`'s eight rejections are the plain
twin of a right `ü` reading offered beside it, so the proposer had the right
reading on offer at 159 of the 163 token-lines the page settles.

The four without one:
- `Chii → Chu`: the page prints `Chji`;
- `Taban → Tabari`: the Persian *tābān*, now marked `glyph-ok`;
- `Miinstersche → Munstersche`: the page prints `Münstersche`, a spelling the
  corpus never prints;
- `XXX1 → XXXI`: `ONS_195` is born-digital, and the publisher's text layer
  sets the volume with the digit one. It is the author's slip, now marked
  `source-typo`.

Of the 148 decided findings that ask for no render, 144 were right (97%). The
mark rows were right at all ten sites, five of them the `WEAK` `kuru?`. That is
the whole of the `WEAK` tier corpus-wide, now repaired. It stays behind
`--weak`, because one word in one file says nothing about a sentence-ending
`?`.

The two the page cannot say are `lslamic` and `llisch` at `ONS_183`:49 and :727,
where an italic `I` and `l` are the same strokes at 150 dpi. They stay
outstanding rather than be guessed. The same token, `llisch`, was `Ilisch` on
the page at :1568 and :1574, which is why a verdict holds for its own line.

**Retired on measured precision.** These directions were sampled corpus-wide
before the pilot and taken out of the proposer:

| direction | right / read | what it was proposing |
|---|---|---|
| `fl → ll` | 0 / 21 | `Tifl` (Tiflīs) → `Till`, 20 of them |
| `nm → m` | 0 / 18 | either way; now `words` only |
| `ri → n` | 1 / 15 | only `Toghari → Toghan` was right; the row is now `n → ri` one-way |
| `y → v` | 2 / 7 | `mery`, `Deyi`, `Waye` wrong; `Pakhomoy` right |
| `ru → m` | 0 / 4 | |
| `lj → m` | 0 / 4 | all the Saljūq `Salj ū q` split; `words` only |
| `ij → m` | 0 / 2 | `words` only |
| `ly → h` | 0 / 1 | the reverse `h → ly` was 7 / 7 and stays |

**Born-digital.** `ONS_195`'s two findings were both wrong (`Salj`, `XXX1`).
That sent the pilot to the other born-digital files. Fifteen letter findings
outside the `ii` family remained on them, and none was OCR damage:
- real words: `Karnal` (the battle, 1739), the Persian `taban`, the Hindi
  `charhe`, the Russian `inoka`, `Mihr-farn`, `I.s.takhr`, the early modern
  `coine`;
- names and abbreviations: `Qatan`, `Salia`, `mscr.`;
- legend text: `liha`, `lasa`;
- a footnote number: `coinage5`;
- the authors' own typos, which the publisher's layer prints: `Heidernann`,
  `unde`.

The text-layer gate removed exactly those 15 and nothing else. The 54 `ii`
findings in `ONS_203` and `ONS_210` stay, because the layer does not print
`Mansiir` or `juliis`: those pages' Markdown did not come from it.

`ii → n` stays. It was right three times (`Eiider → Ender`, `Moniiaies →
Monnaies`, `Srediiei → Srednei`), and its eight wrong proposals were all Roman
numerals, which the numeral gate now removes.

**The corpus after the pilot** (2026-12-18): 1,512 findings in 41 files,
against the first run's 1,598 in 69. The difference comes from:
- the pilot's repairs;
- the retired directions;
- the lexicon-damage, Roman-numeral and born-digital gates;
- less what the `ü`/`ū` rows and the possessive gate found in addition.

The largest remaining families are `n → ri` 400, `m → rn` 214, `ii → u` 143,
`v → y` 130 and `m → in` 106. `docs/screens.tsv`'s `proposals` rows hold the
same count per file. Re-run `calibrate` rather than trust either.

### The worklist read down: 27 more files (#391)

After the pilot the pass took the rest of the worklist, largest first:
- the `ONS_172`–`ONS_185` band and `ONS_160`, `163`, `167`, `168`, `170`, where
  the text layer is our own Markdown and corroborates nothing;
- the scans `ONS_125`, `158`, `164`, `165`, `166`, `201` and
  `Supplement_197`;
- the plate-only `ONS_177` and `ONS_197`, read from paragraph crops cut on the
  second encoding's block boxes, since a plate has no text layer to anchor on;
- the born-digital `ONS_203` and `ONS_210`, where the publisher's layer is
  the page.

Every site was adjudicated: the letters-only findings from their own line,
and the case, mark and diacritic questions on a crop at the scan's own dpi.
That is 1,374 sites, from 1,481 finding rows. The corpus went from 1,512
findings in 41 files to 29 outstanding in 14. Two are `ONS_183`'s open pair
(below), and 27 are in thirteen small files the pass did not reach.

| the finding | right reading on offer | no right candidate |
|---|---|---|
| no `NEEDS-RENDER` (a line read) | 1,193 | 27 |
| `NEEDS-RENDER` (a crop) | 111 | 42 |

Site by site, that is 97.8% without a render and 72.5% with one. Some of the
27 were settled on a crop after all: `Tiirk`, `Kiil` and `yiian`, where the
line reader declined to guess at a mark. By the
direction that fired, every direction with ten or more decided reads:

| direction | right | wrong | twin lost |
|---|---|---|---|
| `n → ri` | 386 | 3 | |
| `m → rn` | 213 | 0 | 1 |
| `v → y` | 130 | 0 | |
| `m → in` | 105 | 0 | |
| `h → li` | 72 | 0 | |
| `t → f` | 50 | 0 | |
| `u → ii` | 46 | 2 | |
| `m → ru` | 33 | 0 | |
| `li → h` | 16 | 1 | |
| `n → ii` | 13 | 1 | |
| `ii → u` | 52 | 29 | 60 |
| `f → t` | 38 | 9 | |
| `ii → ü` | 34 | 13 | 20 |
| `ii → ū` | 32 | 13 | |
| `l → I` | 32 | 13 | |
| `l → J` | 12 | 6 | |
| `i → j` | 11 | 3 | |

A *twin lost* is the plain candidate of an AMBIGUOUS pair whose marked
sibling was right. The pair did its job, so it is not counted as wrong.

Seven directions are below 90%. All but one of them are rows that already
carry `NEEDS-RENDER`, and their misses share one shape: **the damaged letter
was right, and the page prints a mark that no candidate carried**, because the
corpus spells the word plain more often than it spells it marked.
- All 13 `l → I` misses are the right capital: `Īlek`, `Īlāq`, `Islām`,
  `Ilyās`, `Ilāhī`.
- Six of `f → t`'s nine misses are `Ṭ` with a dot below: `Ṭoghrul`, `Ṭarāz`,
  `Ṭafghāch`, `Ṭabaristān`.
- Four of `l → J`'s six misses are `Jamāl`.
- All 13 `ii → ū` misses had the right vowel in a word with another mark:
  `Hārūn`, `Manṣūr`, `Maḥmūd`, `Balāsāghūn`.

The render that the case or the mark already demanded read the whole word,
and the page's reading went in by hand. Retiring these rows would lose the
45 of 45 capitals `l → I` placed right, for no saving. So none is retired: the
candidate is a pointer to the damage, and the crop writes the reading.

The exception was the **lone `ii → u`**, the one weak case that asked for no
render. With the pilot included, it was right at 55 of 73 sites (75%). The
18 wrong:
- 15 were a mark the page prints: `Münstersche`, `Türk` (twice),
  `Nümismatik`, `Kül`, `yüan` (twice), `daūla`, and seven `mānūs`;
- three were not words at all: `Chji`, and `jiil` and `ciip`, which sit
  inside Arabic-script noise.

It is refined, not retired: `lone_u_gate` keeps the no-render read only where
accent-matching cspell knows the plain candidate and no `ü`/`ū` twin. On the
same 73 sites:
- 45 right and 3 wrong stay line reads (`yuan` for a Wade-Giles `yüan`,
  `Chu`, `cup`). That is 94%.
- 25 go to the page: 15 of the 18 wrong ones, and 10 right ones.

**cspell decides whether there is a choice, not the choice.** The tempting
rule runs the other way: offer `u`, `ü` and `ū`, keep the ones cspell knows,
and read the page only when two survive. Measured on the 67 crop-read `ii`
sites, it fails in three ways:
- **The repo's config cannot see the question at all.** cspell matches case-
  and accent-insensitively by default, so `Abü`, `Harün` and `fūr` all pass.
  It also skips words under four letters, so `für` and `Abū` are never looked
  up. `lone_u_gate` uses an overlay with `caseSensitive: true` and
  `minWordLength: 2` for exactly this reason.
- **Even strict, "exactly one is a word" was wrong 8 times in 27.** It was
  right 19 times, every one of them a site where only the marked form is a
  word: `Münzen`, `Tübingen`, `Cüneyt`. It was wrong 8 times, every one a site
  where only the plain form is: `Abu` for `Abū` (4), `Ayyub` for `Ayyūb`,
  `fur` for `für` (2), `yuan` for `yüan`. Dictionaries hold the plain
  spelling far more often than the marked one, and no German or Turkish
  dictionary is loaded.
- **The 19 right ones are not admissible either.** A typescript may lack the
  umlaut. `Goldmunzen` stays `Goldmunzen` unless a render shows the dots
  (`docs/ocr-conventions.md`). The Fedorov articles also print `ü` for `ū` by
  convention (`Mas'üd`), so `Harün` and `julüs` in the project dictionaries
  can be the page's own spelling. Which spelling is valid says nothing about
  which one this page printed.

And at 42 of the 153 crop-read sites the reading was none of the candidates.
`Manṣūr`, `Maḥmūd` and `Ṭoghrul` carry a mark no `ii` rule can write.

**Two things the pass found and left.**
- A quoted word is invisible to every cache-based screen (#408).
  `ensure_cached` matches cspell's bare-word answer against the token with
  its quotes, so `'juliis'` is booked as known. Corpus-wide that is 1,407
  distinct words, 1,934 occurrences in 102 files. Most are the page's own
  (`'Azīm`, with ʿayn as an apostrophe), but `juliis`, `Manoos` and `Munbai`
  are among them. ONS_210's 11 quoted `'juliis'`/`'jultis'` were repaired
  against the layer by hand. The cache itself is unchanged, because fixing it
  moves every `clusters` and `proposals` row.
- `ONS_183`:49 `lslamic` and :727 `llisch` are still open (#409). The crop
  cannot tell italic `I` from `l` at 150 dpi, and neither `l` spelling is a
  word.

**`survey.py` keeps the proposals screen out of `batch`.** `batch` means a
repair written with no read at all. Of the no-render findings, 27 had no
right candidate, and a batch would have written each of them:
- misreadings: `Tnal → Trial`, `tainga → tamga`, `lasa → jasa`,
  `sfan → stan`, `fig5 → figs`, `Jlia → Jha`;
- the Portuguese `maior → major`, and
  `Politicheskaua → Politicheskaiia`;
- 15 lone `ii → u`s whose page prints a mark, `manus` for `mānūs` among
  them.

Almost every one would be a real word or a corpus spelling once written, so no
later screen would see it.
A 98% line read is cheap. A 2% silent corruption is not.

### What a line-bounded tag pattern surfaced, and the small files (#407)

The blanking pattern five screens share could cross a line. So 20 stray `<`s
in OCR garble hid 35,064 words in 12 files from this screen, 700 lines of
ONS_173 among them (#407). Bounding it at the line turned up 57 proposals in 7
files that had read clean. The newly visible text then lifted `Inventarnyi`
and `Kirgiziia` to the 20-occurrence floor, which added 5 more in ONS_168, 178
and 181. That made 91 findings with the 29 already outstanding. Leaving out
ONS_183's pair, they read down as follows (83 sites; ambiguous rows counted
once):

| population | sites | how settled | right candidate on offer |
|---|---:|---|---:|
| line read, accepted as proposed | 63 | the line | 63 (not page-checked) |
| line read, rejected from the line | 1 | `neaf`, an acronym in a Sydney address: `ours` | 0 |
| line read, sent to the page as doubtful | 6 | crop at native dpi | 1 |
| `NEEDS-RENDER` | 13 | crop at native dpi | 8 |

The six doubtful line reads were picked for a reason the line *does* show.
Five had no right candidate:

- `Shah5` is `Shah<sup>5</sup>`, a footnote marker.
- `lournal` is lowercase `journal`.
- `Pan-Mirn` and `Khri-Mirn` print `Mirn`, which is now an `ours` exception.
- `Governmenfs` is `Government's`.

The sixth, `chiian → chuan`, came through the lone `ii → u` gate and the page
agrees: plain `chuan`, not Wade-Giles `chüan`.

Of the five render misses, two are the familiar kind and three are new:

- `lani` is `Jānī` (×2), the right letters with marks no `l → J` rule writes.
- `qaTan` is `qaγan` (×2), a transliteration letter no table can know.
- ONS_144 prints `Miinzkabinett`: two dotted `i`s at 300 dpi. That is the
  typesetter's error, kept as printed with a `source-typo` marker.

The proposals screen now has 2 findings corpus-wide, both #409.
