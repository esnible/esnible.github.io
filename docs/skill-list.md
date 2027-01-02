# Project skills

This repository's `jons/` corpus is OCR'd from scanned Oriental Numismatic Society publications by `pdfmd --ocr auto` (see `scripts/build.sh`). That pipeline reads typewritten English prose well, but it has no notion of figures, tables, columns, fonts, or hand-lettered foreign script — so each class of damage it leaves behind has its own skill. The skills below live in `.claude/skills/`; they are invoked by name when the matching defect is suspected, and they are designed to compose: most structural passes are typically followed by `fix-ocr` for the remaining letter-level cleanup.

Three companion pages carry what the skill descriptions do not:
`docs/running-a-pass.md` on how to arrange a pass so it stays affordable,
`docs/ocr-conventions.md` on what a repair is supposed to look like once the
defect is found — including *The marker vocabulary*, the one page that says
for every verdict marker what it claims, how far the claim reaches and which
screens honour it — and `docs/pdf-sources.md` on which issues are born-digital
rather than scanned.

## What an entry here is for

Each entry below says what the skill owns, what its screens are called, which
`docs/screens.tsv` row each one writes, and what it must not be confused with
— the routing a pass needs to pick the right skill and no more. The argument
*behind* a screen — its thresholds, anchors and exclusions, the worked cases
that settled them, and the verdicts that retire a finding — lives in that
skill's own `SKILL.md` and `references/`, behind a trigger, and is deliberately
not repeated here: a pass that needs one is a `grep` away from it, and a pass
that does not should not pay to read it. An entry that has grown into a second
copy of its skill has outgrown this page.

What this page owns, and no individual `SKILL.md` can say, is **Order of
operations** below: which skill runs before which, and why a screen goes blind
to the damage that eats what it keys on.

## Choosing what to work on

Before any of the skills below, there is the question of which one to run and on what. That is the table's job, and reading it is a skill of its own.

- **triage-corpus** — Reads `docs/screens.tsv` and `git log`, and says where the next page read should go. Nothing else: it never renders a page, never re-measures, and never edits a file. `survey.py triage` for the corpus, `survey.py triage --file <STEM>` for one file. It leads with the count of rows their file has outrun, because a ranking drawn from rows nobody refreshed sends somebody confidently at work already done; it reports the `batch` column apart from the ranking, because a finding that needs no render has no value *per page read* and should be taken whatever its total; it ranks files by **render findings ÷ pages of scan**, since the budget being spent is a page opened and a page read settles every finding on it at once, whichever screen found them — so the screens' sharing of one render is the lever, and a file with fifteen screens reporting beats a file with one. Its last duty is the one a worklist cannot perform: naming the damage no row in the table counts, so that a clean screen is not read as a clean file. The gaps it reports are kept in its own `SKILL.md`, "What the table cannot see", each beside the command that re-measures it. `--scans` and `--digital` narrow the ranking to one half of the corpus, because scanned paper and the publisher's own PDF are different work rather than different amounts of it — see `docs/pdf-sources.md`, and `docs/pdf-sources.tsv` for which file is which. `--dpi-min` and `--dpi-max` narrow it by the scan's own resolution, a second axis of the same kind; the resolution is printed beside every ranked file and deliberately kept out of the score, for the reasons in its `SKILL.md`, "Resolution is reported, not weighted".

## Detection skills

These look at the rendered PDF page rather than (or alongside) the Markdown, catching problems that leave no trace in the text itself.

- **detect-missing-figures** — Finds maps, graphs, drawings, coin photographs, and plates on a source-PDF page that the Markdown has no `figure` (or `script-*` / `table-*`) marker for. `pdfmd` either drops a drawing without a trace or OCRs its labels into garbage text; because it works from the rendered page, this skill catches what no Markdown-side screen can see. A `figure-unchecked` marker, left by another skill's pass when it had the render open and saw a figure it was not there to work, is reported as a `FLAGGED` page and never suppresses `MISSING`.
- **detect-missing-tables** — Finds bordered tables in the source PDF that `pdfmd` flattened into interleaved prose, leaving the Markdown with no table where one belongs, and can optionally rebuild the table from the existing OCR layer and insert it at the right place. The flattened result reads as garble but is not letter-level OCR damage, so `fix-ocr` must not be pointed at it.
- **`shared/detect_eaten_damage.py`** — Not a skill but a screen no skill could own, because it is the only one that compares the **two sides** of a file: runs of a page's PDF text layer that the Markdown's region for that page no longer holds. Every other screen reads one side, and a *deletion* is invisible from either alone — it removes the Markdown trigger `detect_script_garble.py` keys on, it leaves the pixels untouched, and `detect_figures.py`'s `page_ink()` erases every text-layer word box before clustering, so wherever the OCR laid word boxes over hand-drawn artwork the strokes go with them (#314). A finding is a **contiguous** run of unmatched tokens: an isolated miss is `coms` → `coins` and `fix-ocr`'s business, a run of 26 is a column somebody deleted. The repair is `transcribe-foreign-script`'s, under a `script-removed` marker quoting what the text layer held — see `docs/ocr-conventions.md`. A finding that is **wrong** about the page is retired the other way, by a row in `docs/exceptions.tsv` under the screen name `eaten` matched against the run's text, and not by an in-file marker: with findings in the thousands a marker apiece would put scores of comment blocks about never-missing text into a single file, and the Markdown is kept small because machines read it too. The run's text comes from the PDF text layer, which no later pass rewrites, so the pattern cannot drift. The first such row is `ONS_058 page:0`, a masthead subscription line that is present in the Markdown and garbled past token matching — `fix-ocr`'s letters, not a deletion — and the class it opens (present but unmatchable) is the one a sample read should size first.

  It is measured into the `eaten` row of `docs/screens.tsv`, with its `excepted` column beside it so the settled ones stay counted — read the row for the size, and `survey.py show --screen eaten` for the heaviest files. Most files carry a couple of runs; a handful carry dozens. It opens the PDF but rasterises nothing, so the whole corpus costs about a minute and the row is cheap to keep current. `ONS_177` and `ONS_197` are refused with exit 2: they carry no `page-start` markers (their PDFs have no text layer at all, so `page_markers.py` never marked them), and with nothing to slice there is no region to compare a page against.

  **What 30 of those findings turned out to be, read against the pages.** A stratified sample — 8 runs of 20+ tokens, 10 of 10-19, 12 of 6-9, from 25 files, one run per page — went to four subagent readers with `crop_sheets.py` bands. Three were real deletions, five were the OCR making words out of a photograph or a coin plate (and in all five the Markdown already carried a `figure` marker at that spot), twenty-one were content the file holds in a form the tokens could not match, one was in the file just outside the page region. **Those verdicts are written down**: 18 rows in `docs/exceptions.tsv` under the screen name `eaten`, retiring 71 runs — the 30 read, plus the runs that share a page and a cause with them, two of which were corroborated against the Markdown rather than extrapolated (one file holds 0 CJK characters with its bibliography present as mojibake; another holds 56 lines of clean CJK). Eight of the 30 needed no row at all, having been retired by the fold below. Weighted by each tier's share of the population that is **about 5% genuinely missing text, so real deletions of the order of dozens in the whole corpus** rather than a thousand — and tier predicts it: 25% of the 20+ tier, 10% of the middle, **0 of 12** in the smallest. The two findings worth the whole exercise are `OP_029` pages 1-2, the 1976-1992 newsletter index, where the Markdown kept the subject strings and the month column and dropped **the year field on every page** (~130 years; the file has no Markdown table at all, so no table screen could have seen it), and `ONS_068` p2's printed `of Mindon Min (AD 1853 - 1878).`, which appears nowhere in that file.

  **The fold that came out of that read.** Two readers independently found the same cause behind most of the false ones: a PDF text layer stores Arabic as **presentation forms** (U+FExx) where the Markdown writes ordinary Arabic letters, so no token of a correctly transcribed legend could ever match. NFKC normalising both sides retired **303 runs (23%)** with no page opened, and took the then-worst file from 91 runs to 1 — the "catalogue-heavy issues" this entry used to name were mostly that artifact. A no-regression gate was run first and matters: folding alone *added* 19 findings on one mojibake page, because `²` folds to `2` and that was enough luck to carry the page over the match-rate floor, which is why the dead-cmap test is now control bytes and runs before any comparison. What NFKC cannot reach is the issue whose Chinese bibliography survives as Latin mojibake (`ONS_210`, zero CJK characters in the file) — mis-transcription for `fix-ocr`, not deletion, and now the single heaviest file in the row.

  **One lever left, and one measured dead.** This entry used to claim the `ARTWORK` class (~17% of findings) could be separated without a render, by asking PyMuPDF whether a run's rect falls inside an embedded image that is not the full-page scan. **It cannot.** Of the pages carrying a run, the great majority hold exactly one image and it is the page scan, a few hold none, and the rest hold hundreds to thousands of sub-1% halftone tiles (10,368 on one page). The area-fraction histogram is `{0.0: 95286, 0.1: 21, 0.5: 1, 1.0: 380}` — the figure-sized middle is empty, so there is no cutoff to find, and containment retires **2 runs in the whole corpus**, one of them a 10-token run coincidentally overlapping a tile 1.3% of the page. A photograph on a scanned page is ink inside the one big image and has no bbox of its own; separating it means reading pixels, which is `detect_figures.py`'s job. The screen's docstring carries the measurement so the next pass does not spend it again. What remains is the slicing lever: one sampled finding was in the file eight lines outside its page region, where `OP_001` has `page-start page=5` and `page=6` two lines apart — a `PAD_LINES` measurement, not a read.

  **The three thresholds, and the pages that settled them.** `MIN_MATCH` is a floor on how much of a page's text layer the region holds at all: `ONS_165` p17 is a dead font cmap whose whole text layer is mojibake, and it produced a 658-token "finding" about text that was never there — under 15%, the page is reported `UNUSABLE` and never `EATEN`, which also catches a `page-start` marker that put a page in the wrong place (a couple of dozen pages corpus-wide). A *prose* floor on the page is the guard that suggests itself and is wrong: it silences `ONS_150` pages 14-16, a drachm catalogue that is legitimately almost prose-free and matches its dates and catalogue numbers perfectly well. The two fixtures pull in opposite directions and both want keeping. `MAX_PROSE` is the same test where it does work, on the run. The letter-spacing guard is the third: a text layer reading `t h i r t e e n t h  c e n t u r i e s ,` against a Markdown that correctly has `thirteenth centuries` is the largest false class in the corpus — 83 runs and 682 tokens in `ONS_101` alone with the test defeated — and joining the run into one word is not enough, because the run spans a word boundary. The test is a substring test against the region squashed of every non-alphanumeric, and it takes that file to **2 runs, 13 tokens**.

  **`ONS_150` is deliberately left unrepaired.** It is the known-bad file: p15 holds a 26-token run at prose 0.00 with a `script-deferred` marker nearby whose prose claims to cover "every table below" on pages 14-16 and whose mechanical scope is one line. Repair it and there is no page with known-bad output left to tune a threshold against. A separate pass owns it.

  **Page slicing is the weak point, and the slack is deliberate.** About a third of the corpus's `page-start` markers carry a `word=` or `line=` sub-line offset. The screen honours neither and pads each page's region by six lines at both ends instead — more than `safe_line()`'s ±5 displacement, more than the one line a `word=` offset can split. The cost is sensitivity at the seams: a run deleted within six lines of a page boundary can match the neighbour's text and go unreported, which is a false negative and never a finding filed against the wrong page. Honouring the offsets exactly would buy sharper attribution between two adjacent pages and nothing else, since the comparison is a token *set*. Measured: padding costs about 7% of runs and *recovers* seven pages that were scoring `UNUSABLE` purely because their slice was off. Several hundred pages have no `page-start` marker of their own — a boundary `page_markers.py` skipped rather than guessed at — and are reported `UNSLICED` rather than measured against a neighbour's text.
- **flag-unruled-catalogs** — Distinguishes an isolated foreign-script legend (fine for `transcribe-foreign-script` to handle one line at a time) from a sustained, whitespace-aligned catalog table with no ruled borders, which no skill can safely process automatically. It exists to prevent a costly mistake: blindly running transcription Tier 2 over dozens of catalog rows that are really one table.

## Repair skills

Each of these rebuilds one structure or fixes one class of damage that `pdfmd` left behind.

- **fix-ocr** — The workhorse: letter-level OCR errors in a `jons/` Markdown file — garbled characters, real-word confusions cspell cannot see, suspect glyphs (`¥` is usually `½`), and passages pdfmd read mirrored so every word is spelled backwards. It treats errors as mechanical OCR mistakes, not authorial typos, and is typically the final pass after a structural repair. Most of its screens need no render and so cost almost nothing to run (a *case* proposal still needs one): `detect_dropped_punct.py` (the `punctuation` row) for the issues whose text layer dropped nearly every sentence-ending period, with `detect_eaten_decimals.py` (`decimals`) for the other half of that same damage — the decimal point eaten out of a measurement, `weighed 2 52 grams` — which neither that screen nor its repair tool can reach, because both take the PDF's text layer for an oracle and the layer lost those marks too; it anchors instead on the unit after the digits, which is what separates a lost point from a telephone number or an ISBN, and it proposes nothing, the mark being the page's to say; `detect_marker_noise.py` (`markers`) for the garble traces no other screen sees, the characters and short strings pdfmd leaves standing where the scan printed something else, listed in `traces.tsv` and extended by adding a row; `detect_confused_glyphs.py` (`glyphs`) for the confusions that land *on a word* and so hide from cspell entirely — a diacritic read as a capital (`MansQr` for `Mansūr`), a hyphen read away, a digit read as a letter, a bracket standing in for a letter; and `detect_word_disagreements.py` (`words`), which aligns our encoding against a second OCR of the same PDF and is the only screen that reports the confusions leaving no trace in the Markdown at all (`Pconomically`, `thii d`, the shattered `Æ` of a coin catalogue). It is `detect_lost_boundaries.py` turned the other way round and needs a `<stem>.ou.md`, so it exits **2** without one. `detect_rare_clusters.py` (`clusters`) is the other way to read a spellchecker's unknown list and the one screen here with no oracle outside the corpus: it scores each unknown token by the rarest character trigram in it against a profile of the vocabulary the word lists already vouch for, so it can rank the tokens *nobody has dictionaried* — a scholar's name, a place name, a romanised title — which is most of what an unknown list holds. `Rcjoim` and `inscnption` carry clusters the corpus never produces; `Qarakhanidskikh` and `Peddabunkur` are just as unknown and look wrong to nobody. Its tier tail is the capitalisation, which is the cheapest discriminator in the set and roughly doubles precision for free: a proper noun is capitalised, so a lowercase unknown has no "it's a name" defence, while capitals throughout usually mean a legend another script's letters were read into and belong to `transcribe-foreign-script`. The row is the `ZERO` tiers; `RARE` stays behind a flag, with its ceiling *derived* rather than chosen — `detect_rare_clusters.py calibrate` builds a null from the corpus's own accepted vocabulary (types occurring once, scored without their own witness) and reports how far the unknown list is enriched over it band by band, so the ceiling goes at the knee of that curve and moves with the corpus rather than with anybody's taste. It needs no PDF and no second encoding, so unlike `boundaries`, `words` and `script` it can be asked of every file and never exits **2** — and where a file's second encoding is blindest is where this screen fires alone (#363). `propose_confusions.py` (`proposals`) is the matrix's worklist (#391): it reads `confusions.tsv` and proposes only where the matrix edit is the unique corpus-attested candidate, so `Smimova` → `Smirnova` and `kuru5` → `kuruş` arrive with the reading already attached. It has two populations because cspell cannot see both — the unknown list for multi-character damage, and the digit/mark damage cspell splits before lookup (`kuru5`, `c0in`, `m0dern`). A letter proposal is a reading to accept or reject; a case proposal carries `NEEDS-RENDER` and the Hard constraints still demand the page; a mark repair like `kuru5` → `kuruş` is a digit/letter swap, not a case or punctuation edit. It writes nothing: `corpus` emits the adjudication TSV and `edits` turns accepted rows into an `apply_edits.py` batch. `detect_quote_pairs.py` (`quotes`) is on the quote marks the OCR left unpaired, with an `ordinals` batch mode for `<sup>th</sup>`. The last is `detect_mirrored_text.py` (the `mirrored` row, #476), on a page scanned flipped, which the OCR read in the right word order with every word's glyphs reversed (`dehsilbup` for `published`) — the one defect here that is invisible to every other screen in the list rather than merely missed by some of them: the letter screens see unknown tokens, correctly judge them unguessable under the Hard constraints, and report residual garble, and a file has gone through a whole pass that way and stayed broken. It needs no PDF, so every file can be asked, and it runs **before** the letter rows for that reason. All `rows` and no `batch`: the decode is mechanical, but which run on the page it belongs to, and whether `pdfmd` dropped a clause while it was there, are not. `glyphs` keeps five further rows. `variants` is off by default, because one name spelled two ways in one file is a standing backlog rather than a defect list. `vowels` is on, and is a row of its own for the opposite reason — so that a narrow new tier can be measured against the rule it sits beside instead of vanishing into its count: it is `CAPITAL` with the case reversed, a macron that turned its own letter into a capital (`DTn` for `Dīn`, `YQsuf` for `Yūsuf`), which `CAPITAL` cannot see because it needs a lowercase letter *before* the capital, and which cspell cannot see because it splits the token at the case change and books the halves as vocabulary (#413, #439). It fires only where the corpus itself attests the reading, and that reading is a lead for a page read, never a batch. `elisions` is on for `vowels`' reason and fires on a narrower thing still — the `l'` of an elided French article read as a capital `I` (`I'Islam` for `l'Islam`), which `CAPITAL` cannot see because the apostrophe breaks the adjacency it keys on and cspell cannot see because it splits there and books `Islam` as a word. It is the one label of the screen whose finding carries its own reading, the shape being the whole oracle; a digit (`I'A` for `1¼`) and a machine address (`I'Sisan.rr.com` for an e-mail's lost `@`) wear the same shape and are refused by it rather than by name. `allcaps` is the fourth, and the only one of them whose precision is not near-total: a capital at the *end* of an all-capital token, read as the lowercase letter it resembles (`pi. XVIl` for `pl. XVII`, `BENGAl` for `BENGAL`), which `CAPITAL` misses because the capital it keys on has to follow a lowercase letter. It is also where a standing ambiguity got settled: the three-character shape `[A-Z][A-Z][li]` carries this defect and `vowels`' at once and neither row used to report it, so the two are now split by asking whether the token completes as a Roman numeral — `VIl` to `VII` is `allcaps`', `KUl` to `KUI` is not and stays `vowels`' defect. What that row reports wrongly is another screen's finding rather than correct prose, which is what keeps it reachable. `opaque` is the fifth and the only one of them that is a worklist rather than a defect list: it is `vowels`' own shape where the corpus attests no reading, so there is nothing to propose and every hit needs a page — the two rows partition that shape between them and nothing falls through. A sample read off the scans is what fixed what the label is allowed to say: every hit read was damage, but only about three fifths were a marked vowel, the rest being a split capital `U`, digit zeros in a die axis, an at-sign, a Cyrillic citation and an Arabic legend wearing the same shape. So the finding is "a capital here cannot be settled from the Markdown" and no reading is offered. A script guard cannot help, because those lines carry no non-Latin character on our side at all — which is why the row is off by default, like `variants`, and why its `rows` output is shaped for `crop_sheets.py`. The rule that puts each of these on a row of its own also puts a `--skip` for it on `glyphs` when the label is in the default gate, which otherwise absorbs the new tier silently — it runs with no `--only`, so it takes whatever the default gate holds. A finding the scan shows is really printed is retired by `glyph-ok` / `glyph-deferred`; a verdict covering a whole *class* goes in `docs/exceptions.tsv` instead of in scores of markers; and a whole **line** read against the page is retired by `line-ok` with `classes=` naming `words`, `glyphs` or `clusters` (#447) — the scope a human actually reads at, which cost one `glyph-ok` per suspect token until it existed. A line verdict retires a `GLUE` finding and a word marker does not, because the reader had the separators in front of them too. `clusters` adds a third route, and for it the commonest one: its findings are unknowns, so a legitimate rare word retires by a dictionary addition — which costs nothing to write and is the entry `clean-dictionary` then has to audit, since an entry admitted to cover garble masks it corpus-wide (#305). The labels, the five disagreement tiers, the class every other word screen is built to miss, and the rules about which marker settles which finding are in `fix-ocr/SKILL.md` and its `references/`.
- **clean-ocr-formatting** — Repairs four OCR layout artifacts. Three travel together and are read off the Markdown alone: per-word asterisks from letter-spaced text (`*word *`), words split with internal spaces (`Numi smat i c`), and paragraphs severed mid-sentence by a stray blank line (`detect_severed_paragraphs.py`, the `severed` row and a `batch` column beside it, #476 — `batch` is what its `fix` writes unasked, a function-word tail or a hyphen cut or a bracket left open, and `rows` what it refuses and sends to the page). The second of those has a one-letter-wide form that needs a witness rather than a dictionary — `B ā k ū ya` for `Bākūya`, a space on each side of a diacritic — and it has its own screen, `detect_split_words.py` (the `splits` row, and a `batch` column beside it). cspell cannot reach that form at all: the break leaves no fragment long enough to be a misspelling, which is how 4,540 of them crossed a corpus that had been spellchecked. Each join is confirmed against the PDF's own text layer before it is written, so the repair costs no render, and a diacritic standing alone on purpose is retired with a `split-ok` marker. Where the break sits inside emphasis the two defects are one accident -- `pdfmd` closed the span at the diacritic, which is why `merge_emphasis_runs.py` reports nothing there: its rule is that only whitespace may stand between the spans it merges. So the screen mends the word and rewrites the whole fragmented group as one span, calling that screen over the result to settle it, and refusing any line that screen would still rewrite on its own. The fourth is their mirror and is found by a different kind of evidence — `detect_lost_boundaries.py` (the `boundaries` row) reports the blank lines `pdfmd` dropped *between* two blocks, so that a section head, a signature, a bibliography entry or a list item ends up inside the paragraph beside it. There is no trace of that in the Markdown — the evidence was whitespace on the page — so it is recovered by aligning our encoding against a second OCR at `$ONS_SECOND_DIR/<stem>/<stem>.ou.md` and reading off the boundaries only the second one has; it exits **2** where there is none. It classes each finding by which skill owns the repair (`HEAD`/`BYLINE` → restore-headings, `LIST`/`BIBL` → restore-lists, `PROSE` → itself), and a finding read against the page and *rejected* is retired by a `boundary-ok` marker naming the two tokens either side of the junction. Its safety argument is that a boundary inserted wrongly breaks a paragraph in half — the defect its sibling screen exists to find, "so a mistake here lands in another screen's lap rather than disappearing" — and that only holds while somebody reads the other lap: re-measure `severed` **after** applying a `boundaries` finding and not only before, which is what #476 found nobody doing. Follow the pass with `scripts/fix_list_starts.rb --fix`: numbered entries that were mid-paragraph are now at line starts, where kramdown renumbers them. Usually followed by `fix-ocr` for the remaining single-word errors. The tiers, what `fix` will and will not write, and the case for the marker are in `references/severed-paragraphs.md` and `references/lost-boundaries.md`.
- **reconstruct-scrambled-md** — Rebuilds a file whose source PDF had a two-column layout that `pdfmd` read across instead of down, interleaving the columns mid-word. This is a structural failure, not garble, and needs reconstruction rather than word-level fixes.
- **restore-headings** — Recovers section headings that `pdfmd` folded into the body text (glued to the end of a paragraph, or missing their emphasis) and removes headings it invented where the scan has none. `detect_headings.py` reads the scan, writes the `headings` row, and owns the markers carrying a `page=`. `detect_section_heads.py` needs no PDF and works from a closed vocabulary — the newsletter's standing heads (`Lists Received`, `Other News`) and the heads an *article* is built from (`References`, `Notes`, `Bibliography`) — and writes the `sections` row of `docs/screens.tsv`, the sharpest case in the table of the split between work that needs a render and work that does not: nearly the whole row is batchable, and `detect_section_heads.py fixable` counts what `fix` would cut without cutting it. Its batch column was for a long time larger than every other screen's put together — which was the standing argument for giving a screen a row, since none of those findings was in any worklist until this one had one. It is not the largest any more, and not because it shrank: #476 registered three more screens, two of them carrying a batch column of their own. Read the column, not this sentence. The screen never opens a PDF, so re-measuring the whole corpus costs seconds. Both screens can record a finding they have read and **rejected**, with a `head-ok` marker keyed on the head's text and never on a line number, reported `STALE` when it matches nothing; `detect_headings.py` also reads the `script-ok` family, because a transcribed legend is not a lost heading. `batch` means "needs no render", not "safe to apply blind": rehearse a `fix` on a copy before trusting it on the corpus (`docs/running-a-pass.md`) and measure the result, since `scan` prints verdicts rather than a diff. The vocabulary's two doors, the three defects rehearsal found, and the repairs the screen refuses are in `references/{vocabulary,signals,rehearsal,refused-repairs,settling-against-the-scan}.md`. A third screen, `detect_wordless_heads.py`, asks the opposite question of the Markdown alone: not what became of a line the scan set apart, but which `#` headings have **no word in them at all** -- four or more tokens and not one alphabetic run of three characters. Those are a vertically-set column header read horizontally one glyph at a time, a ruled grid arriving a cell at a time, or the labels under a plate of drawings. `detect_headings.py`'s `UNMATCHED` tier covers some of it, but as a Markdown-against-PDF comparison it is blind wherever `pdfmd` reused the PDF's own OCR text layer -- both sides then agree on the garble -- which is where this damage concentrates (#380). Its two gates, a four-token floor and a foreign-script test, are the ones #416 earned with a page read, and findings are grouped into runs because one destroyed grid emits a heading per cell. It opens no PDF, and since #476 it writes the `wordless` row of `docs/screens.tsv` — it was held back from the table on the rule that a screen earns a row once its verdicts have been settled on real files (#399), and #416's census is that settling. The row counts **runs, not lines**, and it is all `rows` and no `batch`: the screen says a heading has no word in it and has no opinion about what the page has there, so every finding wants the page.
- **restore-lists** — Finds lists that do not render as lists — items `pdfmd` glued into one paragraph, labelled lines kramdown joins into prose (`i. ...<br>`, `a) ...`, `(1) ...`), and items whose labels the OCR dropped — by reading the scan for lines at one left edge whose labels count up. Restores them to Markdown lists, with `{: .labelled}` bullets for any label kramdown cannot number. Since #461 it honours a line verdict — `<!-- line-ok sha=… classes=lists reason=… -->` on any line of the run's own Markdown range — and counts what it retires into `# excepted n`, so a finding read and rejected stops coming back. It honoured no marker at all before that: `DROP_RE` blanks every comment before the run detection, so a verdict was invisible to it by construction and there was no spelling to write even if it had looked.
- **restore-italics** — Restores italic passages — book and journal titles, foreign terms, run-in masthead labels — that the source PDF's text layer records but the Markdown lost, because `pdfmd` re-OCR'd the page image and never saw the fonts. `detect_italics.py` writes two rows of `docs/screens.tsv`, split apart in #479 because they do not mean the same thing. `italics` is the worklist: `batch` is `MISSING`, the one verdict `fix` writes, and `rows` is `PARTIAL`, `UNSAFE`, `OVERLONG` and `LOST`, which the skill's verdict table calls "for a human with the page open" — readings a page settles, so the row reaches zero on a finished file. `italics-ambiguous` is the standing backlog: `AMBIGUOUS` alone, where the layer has an italic run and the matcher cannot say which Markdown line carries it, because it matches text and never position (#449). Opening the page does not retire one, so that row does not reach zero; pooled, it held the worklist off zero and made `triage` rank a file for findings nobody could act on. Read that `batch` column more carefully than the others: it rests on the premise that the font layer is evidence about what was italic, and #477 measured that premise failing on short runs — judged by ink alone, most of a sample of one-to-four-character **bold** runs on one file were wrong in the layer, several invented outright. That was bold rather than italic and a different writer, so the column is not narrowed on its account yet. It needs the PDF and exits **2** without one.
- **transcribe-foreign-script** — Finds Arabic, Devanagari, Chinese or Greek legends that `pdfmd` garbled (or stale `<!-- OCR: ... -->` placeholders that never actually opened the PDF), renders the source page, and transcribes the legend by eye, inserting a corroborated reading as verified (`script-ok`), a plausible one for further checks (`script-guess`), or — when the script was legible in a `fix-ocr` tile but the page was never rendered — an unverified one as `script-unchecked`, which is the one marker that keeps a file off a clean screen until someone confirms it. Only legends in running text: a plate of facsimiles is artwork, not text, and is skipped. Six of its eight verdicts find legends that carry no foreign codepoints at all, because `pdfmd` read the script as Latin letters — `ΗΛΙΟΚΛΕΟΥΣ` arrives as the pronounceable `HAIOKAEOYI`, which is the screen's worst recorded blindness and why `GREEK` exists. `detect_script_garble.py rows --only <VERDICT>` writes five rows of `docs/screens.tsv`: `legends` is the screen's own worklist and is exactly what its exit status counts, so the row and the screen can never disagree, while `inline`, `greek`, `script` and `codes` are the leads, kept in rows of their own because they have different oracles — `INLINE` and `GREEK` read our own Markdown and can be asked of any file, `SCRIPT` compares against a second encoding and exits **2** without one, and `codes` asks the PDF which spans are set in a broken display font, exiting **2** where there is none, which is most of the corpus. `check-markers` adds `marker-pages`, a worklist, and `marker-mismatch`, a standing backlog kept separate so it cannot hold a file's worklist off zero for years. A lead is not a verdict: around two in three `INLINE` spans are genuinely foreign script. Each verdict's anchors, thresholds and exclusions, the economics that stop `RAW` and `SCRIPT` sharing one list of scripts, and where a `script-*` marker has to sit are in `references/{inline,greek,block-sets,caret,latin,script}.md`. `GREEK`'s blindness has a second shape no row covers — an article that **transliterates** prints Greek letters and carons in running prose (γ, β, δ, š, č) and `pdfmd` writes the Latin lookalikes `y`/`p`/`S`/`c`, leaving a plausible transliteration that every dictionary, cluster and disagreement screen accepts. `tools/latin_twins.py` reaches it with no page and no second encoding, by matching a file's damaged transliterations against the ones in the same file that survived; it has **no `screens.tsv` row**, because a screen earns one once its verdicts have been settled on real files (#399), and the hunt is #456. It is blind wherever a file's transliterations were damaged uniformly, so read its silence with `--verbose`, which tells a clean file from one it could not ask.
- **extract-figures** — Turns a file's `figure` markers back into pictures: cuts each illustration out of the page scan at 300 dpi into `assets/figures/<STEM>/` and puts an `![](...)` where the `*[figure]*` placeholder is. `scripts/build.sh` ran `pdfmd` with no image handling at all, so until this runs a drawing exists only as a comment saying one was there. Most of the work is settling the rects, not cutting them: a `rect=` was recorded to say *a figure is here*, which is weaker than *this is where to cut*. `tools/extract_figures.py refit` pulls a loose rect onto the ink, but it cannot by itself pull one off the row below — a rect already too deep holds the intruder *whole*, so the share test counts it as part of the figure — and that is what `--bands` is for, a per-page table of catalogue row boundaries under `docs/figure-windows/`. Those bands are read by eye and the skill says why: the ink projection merges rows wherever the drawings touch, and the printed row numbers are in the text layer only where tesseract read them. `--skip` protects a figure whose own drawing *is* a long thin frame, a map or a bordered plate, which the rule mask removes and `refit` would then crop away. It also owns the caption strip — a row of drawings with their names set underneath, which `pdfmd` leaves as one wide figure plus a sentence of run-together captions — rebuilt rotated, one row per symbol, because rotating is what keeps a figure and its caption together in the Markdown. Review on `sheet`, never on a directory listing: a rule inside a crop and a crop spanning a divider are invisible to every count. Where the marker itself is missing, that is `detect-missing-figures`, which works from the render; this skill starts once the marker exists. It writes no `docs/screens.tsv` row — a screen earns one once its verdicts have been settled on real files (#399) — and the alt-text gap it leaves where a marker carries no description is #506.
- **restructure-flattened-md** — The coordinating pass for everything else `pdfmd` flattened into prose: family trees, borderless tables, hand-drawn maps, plates, and underlined bibliography titles. It owns none of the other skills' jobs and defers each hard sub-problem to the skill that does it; use it when `detect-missing-tables screen` reports flattened lines but no missing bordered tables.

## Maintenance skills

- **clean-dictionary** — Audits the project spellcheck allowlists (`dictionaries/{chinese,islamic,indian}-numismatics.txt`) and removes OCR garble that earlier fix-ocr runs incorrectly added, since every such entry permanently masks that garble corpus-wide. It preserves legitimate numismatic terms and proper names, and only removes entries — the unmasks get reported for a later fix-ocr run.

  Its second population is a different defect in the same place, and the one this page's own blindness pattern predicts: **a coin legend that an extraction read as Latin, and a letter-fixing pass then wrote down as vocabulary.** `pdfmd` reads Greek capitals as their Latin lookalikes, the result is pronounceable, and an allowlist is the one place where that costs something permanently — every screen in `fix-ocr`'s family, and `detect_word_disagreements.py`'s `SPELL` tier by name, decides by looking a word up and so cannot see the garble at all. `clean-dictionary/scripts/audit_caps_entries.py` is the screen (#305): the population is the dictionaries' all-capitals entries, several hundred of them, and five branches make candidates of about a third. Four test the entry's own shape; the fifth, `SECTION`, tests nothing about it and is worth more than the other four together, because these entries are *written* a section at a time — a pass works one issue and adds that issue's unreadable tokens together. 7 of the 23 removals are reachable by no shape test at all.

  **The verdict is a question about fonts, and three of its seven answers keep the entry.** `#304`'s `BACIΛ` problem is here one level down: a legend an article prints in Latin capitals on purpose looks exactly like the same legend mangled, and the letters cannot tell you which. The source can. A symbol-encoded span is Greek *encoded* as Latin and decodes by the font's own table with no render (`docs/pdf-sources.md`, "Symbol-font Greek decodes rather than re-OCRs"); a Latin text font on a page carrying no image is the author's own typing, and the Markdown is faithful; a full-page image is a reading of a picture, where only surviving Greek inside the legend or prose discussing the token *as letters* settles it. The first pass: 10 `garble`, 12 `stale`, 1 `fragment` removed, against 30 `printed`, 2 `split`, 5 `deferred` and 113 `cleared` kept — and the 32 occurrences the removals unmasked are a worklist (`audit_caps_entries.py unmask`), derived from the Markdown rather than stored, so it empties itself as they are read. **A removal creates work, so it also gets a row**: `unmasked` in `docs/screens.tsv`, because the occurrences a removal stops hiding are still garble and nothing re-runs a spelling checker over a file whose letter pass is done — `survey.py show --file <STEM>` is where the next pass looks, and the audit's own output is not. Verdicts live in `docs/dictionary-entries.tsv`, on `exceptions.tsv`'s model and for its reason: without them all 113 cleared candidates are read again on the next run.

  Two of its findings are about the rest of this page rather than about the dictionaries. The commonest lookalike entry in the corpus, 38 occurrences, turned out to be `split` — the author's own typing in the born-digital issues (one Times New Roman span mixing Greek Σ Λ Ω with the Latin lookalikes) and garble in the two scanned ones — so **no decision about that entry can be right for every occurrence**, and the garble side stays invisible to every look-it-up screen however the audit decides. That is the measured case for `detect_script_garble.py`'s `GREEK` verdict keeping its `SUFFIX` branch ungated. And the `stale` class is this defect's fingerprint: 12 entries the corpus no longer uses at all, three of them the ΗΛΙΟ/ΚΛΕΟΥΣ/ΒΑΣΙΛΕΩΣ of one article a transcription pass had already repaired, leaving the vocabulary standing behind it where the next issue's identical garble would land on it silently.

## Order of operations

Letter-level garble is the damage a reader spots unaided in the bare
Markdown; structural damage is not, which is why `fix-ocr` is the skill most
often asked for and why it is the easiest one to run too early. Run it first
and much of its work has to be done twice, because **three of the screens
cannot see damage that another kind of damage is hiding.**

Work a single file in this order. `survey.py show --file <STEM>` prints its
outstanding screens in it, and `survey.py triage --file <STEM>` prints the same
thing with the staleness of each row settled first and the phases read out.

0. **Block boundaries, where a second encoding exists** —
   `clean-ocr-formatting`'s `detect_lost_boundaries.py`. It belongs ahead of
   everything, for the reason the rest of this section is about: it says a
   heading, a list item or a byline is sitting *inside* a paragraph, and
   `restore-headings`, `restore-lists` and `detect-missing-tables` all key on
   those being blocks of their own. Skip it on a file with no
   `<stem>.ou.md`; it reports none and exits **2** there — "could not reach my
   inputs", which is what keeps `survey.py` from recording the silence as a
   count of 0 (#300).
1. **Structure, read off the page** — `reconstruct-scrambled-md` (column
   order first; nothing below is meaningful if the text is interleaved), then
   `detect-missing-tables` / `restructure-flattened-md`, `restore-headings`,
   `restore-lists`, `detect-missing-figures`, and once its markers are
   there `extract-figures` — which goes here rather than later because a
   figure split out of a caption strip adds markers, and the names are
   positional, so every later pass on that page would be reading stale ones.
2. **Eaten damage** — `shared/detect_eaten_damage.py screen <STEM>`. It wants
   the structural work above already done, because a table somebody rebuilds
   from the text layer stops being eaten, and it wants the `page-start`
   markers, which are what it slices the Markdown by. It goes *before* the
   script pass because that is where its findings are repaired: each
   surviving run is read off the page and written back under a
   `script-removed` marker with the rect the row carries, so the inventory is
   worth having in hand before the renders start. The `eaten` row of
   `docs/screens.tsv`; exit **2** where the archive or the markers are
   missing, like `boundaries` and `words` (#300).
3. **Script** — `transcribe-foreign-script`. Its `rows` command is the
   `legends`, `inline`, `greek`, `script` and `codes` rows of
   `docs/screens.tsv`, selected with `--only`. `legends` is the screen's own worklist and the one
   to read first: `RAW` + `COMMENT` + `UNCHECKED`, exactly what its exit
   status counts, so the row and the screen can never disagree. The other
   four are the leads. `script` needs a second encoding and exits 2
   without one, like `boundaries` and `words`, so a `0` there means "clean"
   and a file that could not be asked has no row — `survey.py show
   --unmeasured` lists them. `codes` is the same shape with a different
   witness: it asks the source PDF's own fonts, so it exits 2 where the PDF
   sets no display font, and most of the corpus is in that state. `legends`,
   `inline` and `greek` read our own Markdown and are measurable on every
   file.

   The same skill's `check-markers` adds two more, `marker-pages` and
   `marker-mismatch`, and until #332 it had **no row at all** — `page=`
   markers in the thousands across the corpus, counted nowhere. That is how
   #307 happened: hundreds of markers naming the wrong page, dozens of them
   past the last page of their own
   PDF, while every row in `screens.tsv` read clean. It is the `sections`
   row's sentence a second time, a screen nobody has a row for is a screen
   nobody runs. `marker-pages` is the worklist and reaches zero on a finished
   file; `marker-mismatch` is the standing backlog #307 scoped out, kept
   separate so it cannot hold a file's worklist off zero for years. Both need
   the scan and exit **2** without it. The `BOUNDARY` lead is in neither row:
   an uncalibrated verdict must not put a file on a worklist.
   Inside `clean-ocr-formatting`, `merge_emphasis_runs.py` comes before
   `detect_split_words.py` (the `splits` row and its `batch`): the merge
   settles where the emphasis markers are, and the split screen refuses any
   join that would cross one. Both come before `restore-italics`, which
   refuses a file whose emphasis is mangled. The `splits` `batch` column is
   the cheapest repair in the table -- the publisher's own text layer
   confirms each join, so a file's whole mechanical share is written without
   a page being opened -- and it is worth taking before any eye read of that
   file, because it removes thousands of broken tokens the letter pass would
   otherwise read one at a time.
4. **Content** — `clean-ocr-formatting`, then `fix-ocr`: letters, then
   markers, then punctuation. Where the file has a `<stem>.ou.md`, run
   `detect_word_disagreements.py` with the letters: it proposes a reading for
   each finding, so it is worth having in hand before the eye read rather
   than after it. Run `detect_rare_clusters.py` with the letters too, and on
   every file — it needs no second encoding, it ranks the cspell list the
   letter pass is about to read anyway, and much of what it reports settles
   from the line without a page at all. Then run
   `propose_confusions.py` (`proposals`): it is the matrix's worklist, and it
   pre-fills the reading for the families the eye would otherwise re-derive
   one token at a time. Letters proposals are adjudicated in its TSV; a case
   proposal is one of the few letter findings that still wants a render, and
   the finding says so.
5. **Re-measure** — `survey.py run <STEM> --refresh`. Structural work moves
   line numbers and exposes findings that were not visible before.

### Why that order, from ONS_162

Each of these cost a second pass over the same pages:

- **Script before markers.** Five footnote markers in the Chaghatayid article
  sat *inside* Arabic garble. `detect_marker_noise.py` works on the Markdown,
  so it could not see them until `transcribe-foreign-script` had cleared the
  legends around them.
- **Lists before markers.** The supplement's footnote block has 64 entries.
  A marker inventory run on the unsplit block found **four** — the rest were
  mid-line, glued behind the previous entry's text, where a scan for a trace
  at a token's end cannot reach. `restore-lists` puts every label at a line
  start first.
- **Tables before everything.** A "Literature" block had been turned into a
  spurious three-row pipe table by an earlier pass, with two of its items
  also left duplicated as prose underneath. `fix-ocr` read the table's
  contents as ordinary prose and corrected words inside a structure that
  should not have existed.
- **Punctuation last.** `punct_candidates.py --apply` is explicitly a
  run-once pass — it keeps no record of a candidate you looked at and
  rejected, so a second run restores every mark you removed. Spend it after
  the structure is settled, not before.

### The one genuine cycle

Numbering the footnote list needs the body's footnote markers, which is
`fix-ocr`'s work; splitting the list needs the page, which is
`restore-lists`'. Neither can finish alone.

They are the same evidence read twice. One careful read of the note pages
yields the body markers *and* the list labels together, and the two
cross-check each other — in ONS_162 the body markers ran 1-64 with no gaps,
which is what confirmed the split was right. When a file has footnotes, read
the note blocks and the body markers in a single pass and let both skills
consume the result.

### The pattern worth remembering

A screen cannot report damage that destroys the feature it keys on.
`restore-lists` anchors on labels (`1.`, `i.`, `a)`) and so is blind to a list
whose labels the OCR destroyed; `fix-ocr`'s post-apply sweeps filter out
`www|http|@` and so are blind to the e-mail addresses that lost their periods
along with the prose. Both are open issues. When a screen calls a file clean
that you have reason to doubt, ask what it keys on and whether the damage
eats it.

The purest instance of it, and the one that took longest to see, is a word
screen against damage that eats the *word boundary*. Every one of them —
cspell included — tokenises on non-letters, so a letter read as punctuation
takes the token apart before any dictionary gets a look: `Ya/id` arrives as
`Ya` plus `id`, `^vaz` as `vaz`, `38..E` as `E`, and every fragment is either
short or a real word. cspell reports 713 unknowns in ONS_171 and not one of
them is any of those. The two screens added for it key on something a
dictionary cannot destroy — `glyphs`/`PUNCT` on the odd character itself, with
the dictionary consulted only afterwards to name the word, and `words` on a
second OCR of the same pixels.

The same lesson has a mirror image, and #363 is it: a screen that decides by
**looking a token up** cannot speak for a token that is unknown because nobody
has dictionaried it. That is not a gap in the word lists to be closed — a
specialist corpus's scholars, places and romanised titles are endless, and
admitting garble to a list to quiet a screen is the defect `clean-dictionary`
exists to undo (#305) — so the unknown list stays mostly vocabulary, and the
damage in it stays unranked. `clusters` keys on the one thing a dictionary
cannot have an opinion about and a reader does not need one for: the token's
rarest letter cluster, measured against the vocabulary the lists already
accept. Two discriminators measured against the same list and rejected say
what the test is worth — unknown *density* and bare unpronounceability both
report mostly other skills' defects, while this one's misses are legitimate
rare words. A screen whose misses are somebody else's worklist is noise; a
screen whose misses are its own subject is ranked.

### Its sibling: a screen that sees, and files it under the wrong defect

`transcribe-foreign-script`'s `INLINE` is the other half of the lesson, and it
is the cheaper failure to miss because nothing looks wrong. ONS_171's eight
Latin-read Arabic legends were *reported* all along — five of the six lines by
`markers` as stray carets, two by `glyphs` as diacritics read as capitals —
and every report went to `fix-ocr`, which fixes letters and cannot transcribe
a legend. Three features of the evidence make this happen:

- **The owning screen measures the wrong unit.** `LATIN` and `CARET` ask what
  share of *a line* is noise, which is meaningless when the legend is four
  tokens inside a 180-word paragraph.
- **The screens that do see it measure one token.** A damaged word and a
  legend look identical one token at a time. Only the *cluster* says which.
- **The noise counter is polluted by the thing it screens.** `LATIN` counted
  `Ghazi"` and `"May` as noise, so its threshold was already being met by
  English, and relaxing it would have surfaced the most-punctuated prose in
  the corpus rather than any legend.

So the question to ask of a screen is not only "can the damage eat what it
keys on" but **"is anyone already reporting this, to the wrong skill?"** Where
two screens disagree about what a finding *is*, the one that sees more of it
at once is usually right about the owner.

### Its third sibling: a screen that ran, was right, and had nowhere to be told so

The fourth way a file's row lies, and the only one where the screen is not at
fault. #521: a screen holds no state, so a finding read against the page and
**rejected** comes back on every later run looking exactly like work, and the
next pass re-renders the page to re-derive a verdict somebody already reached.
Most screens have somewhere to put that verdict — an in-file marker, a row in
`docs/exceptions.tsv`, for `clusters` a dictionary entry. Seven did not:
`tiles`, `italics`, `italics-ambiguous`, `punctuation`, `severed`, `figures`
and `quotes`, a third of the whole table's findings and its largest screen
among them, and the dormant `mirrored` with them. `figures` is the partial
case that shows the shape of it: it honours `script-*`, `table-ok` and
`figure-unchecked`, every one of which answers *is there artwork on this
page*, and none of which retires a rejected `MISSING` — which is what its row
counts.

So a finished file could not reach zero however many times its pages were
opened, and the evidence of that work was written into `exceptions.tsv`
anyway, by passes that knew the screens could not read it. `garble_tiles.py`
is the sharp end: it compares our corrected reading against the garble it was
corrected from, so a file's repairs come back as its defects, and on a
typewritten file whose text layer has no spaces to give the row can never be
honest at all. They read the table now, and `garble_tiles.py` also honours a
`glyph-ok`, `glyph-deferred` or `source-typo` naming the token on its line —
that check existed but sat inside `if foreign(tok):`, so on a Latin-script
file every finding it produced reached no route.

The generalisation, beside the two above: ask not only whether a screen can
see the damage and whether it can say it never looked, but **whether a reader
who has answered it can write the answer down where it will be read.** The
second half of that sentence is the load-bearing one. Two screens had a
verdict written on the line in a spelling (`quote-ok`, and a `page:N` scope on
a screen that reads no page) that nothing in the repository matches, which is
the same silence wearing the face of an answer.

### Its other sibling: a screen that never ran, counted as a screen that found nothing

The third way a file reads clean when it is not. `#300`: the four screens that
open a scan report a missing `$ONS_ARCHIVE_DIR` by writing nothing to stdout,
and nothing on stdout is exactly what a clean file looks like. `survey.py`
counted the lines, got zero, and wrote `0` into `docs/screens.tsv` **with that
day's date**. Nearly every file in the corpus read clean on `headings`,
`tables`, `figures` and `lists` simultaneously; `ONS_183`'s four fresh zeroes
stood in for 44, 18, 17 and 8, and six other screens on the same file for
another 1,058.

What makes it the worst of the three is the date. A stale row carries an old
one and invites re-measuring; this row was current, and a current row invites
nobody. The same silence was already documented for `boundaries`, `words` and
`script` — "a `0` here can mean *not asked*" — and that caveat was the clue
nobody followed: an ambiguity worth a sentence in three places is an
ambiguity the table cannot express, not a quirk of three screens.

The fix is a vocabulary rather than a check. A screen now has three things it
can say, and `survey.py` believes two of them:

- **exit 0** — ran, found nothing.
- **exit 1** — ran, found something. (Which is why 1 could never have carried
  failure: it is the normal result.)
- **exit 2** — could not reach its inputs: no scan under `$ONS_ARCHIVE_DIR`,
  no second encoding under `$ONS_SECOND_DIR`, no Markdown where the stem
  said. `survey.py` writes no row and leaves any existing row at its old
  count and old date.

So in `screens.tsv` a `0` is a measurement and **a missing row is not a zero**
— read the gaps with `survey.py show --unmeasured`, which separates the
permanent ones (`boundaries`/`words`/`script` where the file has no
`<stem>.ou.md`) from the backlog. The generalisation of the two patterns
above: ask not only whether the damage eats what a screen keys on, but
**whether the screen can tell you it never looked.**

And the same question again one level in, which #362 is: a row that exists
still cannot say which *parts* of the file its oracle could reach. The `words`
screen reports nothing where the second encoding has no counterpart for a
region of ours, and nothing is also what it reports where both encodings
agree. So the screen now measures its own blind spot and `screens.tsv` carries
it in a `blind` column beside `rows`, as `unscreened/total` tokens, with an
empty column meaning the row predates the measurement rather than meaning
zero. Those tokens are not a worklist and no marker settles them — there is no
finding to settle — but a file whose count covers a fraction of its text is a
file whose pages are worth opening, which is the opposite of what a low count
used to say. `survey.py show --file <STEM>` prints it; `docs/running-a-pass.md`
has the habits that follow.

And once more at the level of the *date*, which #365 is: a row that exists,
whose oracle covered the whole file, can still have been measured against
inputs that have since moved. `survey.py` asked git only when the Markdown
last changed, so a row went stale when its own text moved and at no other
time — while a word added to a dictionary changes what cspell knows for the
whole corpus, a row added to or removed from `docs/exceptions.tsv` changes
which findings are retired everywhere it applies, and an edit to a screen's
own source changes what it reports about every file. `--stale` now compares a
row's date against all of those as well, names the input that moved in an
`outrun by` column, and `survey.py run --stale` re-measures the rows an edit
outran rather than every screen of their files. The two kinds are reported
apart because they are different claims — text that moved leaves a count
unbounded, an input that moved leaves it wrong by what the change was worth —
and `docs/running-a-pass.md` has the habits that follow from that.
