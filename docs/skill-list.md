# Project skills

This repository's `jons/` corpus is OCR'd from scanned Oriental Numismatic Society publications by `pdfmd --ocr auto` (see `scripts/build.sh`). That pipeline reads typewritten English prose well, but it has no notion of figures, tables, columns, fonts, or hand-lettered foreign script — so each class of damage it leaves behind has its own skill. The skills below live in `.claude/skills/`; they are invoked by name when the matching defect is suspected, and they are designed to compose: most structural passes are typically followed by `fix-ocr` for the remaining letter-level cleanup.

Three companion pages carry what the skill descriptions do not:
`docs/running-a-pass.md` on how to arrange a pass so it stays affordable,
`docs/ocr-conventions.md` on what a repair is supposed to look like once the
defect is found, and `docs/pdf-sources.md` on which issues are born-digital
rather than scanned.

## Choosing what to work on

Before any of the skills below, there is the question of which one to run and on what. That is the table's job, and reading it is a skill of its own.

- **triage-corpus** — Reads `docs/screens.tsv` and `git log`, and says where the next page read should go. Nothing else: it never renders a page, never re-measures, and never edits a file. `survey.py triage` for the corpus, `survey.py triage --file <STEM>` for one file. It leads with the count of rows their file has outrun, because a ranking drawn from rows nobody refreshed sends somebody confidently at work already done; it reports the `batch` column apart from the ranking, because a finding that needs no render has no value *per page read* and should be taken whatever its total; it ranks files by **render findings ÷ pages of scan**, since the budget being spent is a page opened and a page read settles every finding on it at once, whichever screen found them — so the screens' sharing of one render is the lever, and a file with fifteen screens reporting beats a file with one. Its last duty is the one a worklist cannot perform: naming the damage no row in the table counts, so that a clean screen is not read as a clean file. The gaps it reports are kept in its own `SKILL.md`, "What the table cannot see", each beside the command that re-measures it. `--scans` and `--digital` narrow the ranking to one half of the corpus, because scanned paper and the publisher's own PDF are different work rather than different amounts of it — see `docs/pdf-sources.md`, and `docs/pdf-sources.tsv` for which file is which.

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

- **fix-ocr** — The workhorse: finds and corrects letter-level OCR errors in a `jons/` Markdown file — garbled characters, real-word confusions cspell cannot see, suspect glyphs (`¥` is usually `½`), and even passages pdfmd read mirrored so every word is spelled backwards. It treats errors as mechanical OCR mistakes, not authorial typos, and is typically the final pass after a structural repair. Two of its screens need no render and so cost nothing to run — `detect_dropped_punct.py` for the issues whose text layer dropped nearly every sentence-ending period, and `detect_marker_noise.py` for the garble traces no other screen sees -- the characters and short strings pdfmd leaves standing where the scan printed something else, listed in `traces.tsv` and extended by adding a row, with `glyph-ok` / `glyph-deferred` to retire one the scan shows is really printed — and both are measured into `docs/screens.tsv` as the `punctuation` and `markers` rows. A third Markdown-only screen, `detect_confused_glyphs.py` (the `glyphs` row), finds the confusions that land *on a word* and so hide from cspell entirely: a diacritic read as a capital (`al-JalTl` for `al-Jalīl`, `MansQr` for `Mansūr` — much the largest of its labels, and a long run of consecutive issues is affected throughout), a hyphen read away (`IndoAfghan`), a digit read as a letter in a slot where only a number fits (`1010-1 Oil` is `1010-1011`, and `Oil` is in every dictionary), a lost range dash (`AD 17191748`), and a bracket standing in for a letter (`t)pe`). `glyph-ok` retires one the scan shows is really printed. Its seventh label, `PUNCT`, is the rest of the punctuation alphabet and the only one that names the word it should be — `Khari]ite` is `Kharijite`, `sei/ed` is `seized`, `ha^e` is `have`, and in ONS_171 a `/` is a `z` twenty-odd times. It is the sharpest case of the blindness this whole page is about: cspell splits on non-letters, so it reads `Ya/id` as `Ya` plus `id` and never sees the damaged word as a word at all. The test is to **join, not split** — drop the odd character, try each letter in its slot, keep the readings that spellcheck, and count them, since one or two readings is a defect and twenty is `Elephant/Bull`. A bare `/` would have been something like twenty times as many findings.

A fourth, `detect_word_disagreements.py` (the `words` row), is `detect_lost_boundaries.py` turned the other way round. That screen aligns our encoding against a second OCR of the same PDF and says explicitly that it does not trust the second one about *words*; this one trusts it about words, in the one direction where the disagreement is informative — where our side carries the mark of damage and theirs does not. It is the only screen that reports the confusions leaving no trace in the Markdown at all: a capital read as another capital (`Pconomically` for `Economically`), a stroke slip that leaves a plausible word standing (`thii d` for `third`, `I he` for `The`), the shattered `Æ` of a coin catalogue (`/E`, `*K.*`, `38..E`), and the e-mail addresses that lost their `@` (`albumf§sonic net`). Five tiers rank the disagreements: `ODD` and `SPELL` on an odd character or an unknown word, `SHAPE` on our span differing from theirs by one substitution out of the glyph-confusion table, `GLUE` where the two agree on the words and not on the separator, `CAPS` where theirs is in capitals and ours is not. `SHAPE` is the tier for the class every other word screen in the repo is built to miss, because they all decide by looking a token up and these confusions spellcheck clean on both sides — `m` for `in`, `ot` for `of`, `ihe` for `the`, `onh` for `only`, `pei lod` for `period`. ONS_171 reported 153 + 227 + 166 + 26 + 1 against a raw diff's useless 3,211 and has since been worked down to 77; the `words` row of `docs/screens.tsv` is where the corpus total lives. Two of its rules about retiring a finding are worth knowing before reading a count: a disagreement that is only about which kind of quote mark an engine chose is vetoed, and a `glyph-ok` marker naming a word does not settle a `GLUE` finding, which is about the separator and not the word. A verdict covering a whole *class* goes in `docs/exceptions.tsv` instead of in scores of markers — ONS_169's 71 bibliography labels are one fact about section I's Roman numeral — and the count keeps its exceptions beside it in `screens.tsv`'s `excepted` column rather than quietly shedding them. Only the files with a `<stem>.ou.md` are measured at all, and since #300 the screen says so with **exit 2** rather than an empty stdout — so a `0` in the `words` row is a measurement and a file with no second encoding has no row there at all (`survey.py show --unmeasured`).

`detect_confused_glyphs.py`'s eighth label is off by default and keeps its own `variants` row, because it is a standing backlog rather than a defect list: one name spelled two ways in one file, differing in its diacritics (`Nizamshahï` x26 beside `Nizāmshāhī` x2) — thousands of groups across most of the corpus, invisible to cspell once the dictionaries hold both forms. That pair says only that the file disagrees with itself, never which form is right, so it goes to a render; two conventions in one issue are sometimes genuine. Where a render has already settled that — ONS_164's succession tables are typeset with macrons the Fedorov prose around them does not use — the verdict goes in `docs/exceptions.tsv`, because a marker inside a pipe-table row would add a column to the table.
- **clean-ocr-formatting** — Repairs four OCR layout artifacts. Three travel together: per-word asterisks from letter-spaced text (`*word *`), words split with internal spaces (`Numi smat i c`), and paragraphs severed mid-sentence by a stray blank line. The fourth is their mirror and is found by a different kind of evidence — `detect_lost_boundaries.py` (the `boundaries` row) reports the blank lines `pdfmd` dropped *between* two blocks, so that a section head, a signature, a bibliography entry or a list item ends up inside the paragraph beside it. There is no trace of that in the Markdown: the evidence was whitespace on the page, and it is recovered by aligning our encoding against a second OCR of the same PDF at `$ONS_SECOND_DIR/<stem>/<stem>.ou.md` and reading off the boundaries only the second one has. It classes each finding by which skill owns the repair (`HEAD`/`BYLINE` → restore-headings, `LIST`/`BIBL` → restore-lists, `PROSE` → itself), and scores a `CLEAN` tier where the prose before the cut closes a sentence against an `OPEN` tier where it does not. `fix` writes the `CLEAN` tier only, inserting a blank line and no marker, and refuses a cut that lands in a table, that has no whitespace at it, or that falls inside an open emphasis run. A finding read against the page and *rejected* is retired by a `boundary-ok` marker naming the two tokens either side of the junction, because the screen holds no state and a rejection left out of the file comes back on the next run — ONS_169's `was (sic) ---` / `scheduled to meet President Truman` was reverted twice before that existed, the second time after a full clean sweep had passed the file with the bad cut in it. A marker matching nothing is reported `STALE`. ONS_171 had 229 `CLEAN` findings after passing every other screen clean; 210 applied, and the 12 refusals plus the `OPEN` tier were settled against the scan. Follow the pass with `scripts/fix_list_starts.rb --fix`: numbered entries that were mid-paragraph are now at line starts, where kramdown renumbers them. Usually followed by `fix-ocr` for the remaining single-word errors.
- **reconstruct-scrambled-md** — Rebuilds a file whose source PDF had a two-column layout that `pdfmd` read across instead of down, interleaving the columns mid-word. This is a structural failure, not garble, and needs reconstruction rather than word-level fixes.
- **restore-headings** — Recovers section headings that `pdfmd` folded into the body text (glued to the end of a paragraph, or missing their emphasis) and removes headings it invented where the scan has none. Its second screen, `detect_section_heads.py`, needs no PDF and works from a closed vocabulary: the newsletter's standing heads (`Lists Received`, `Other News`), admitted on head-casing, and the heads an *article* is built from (`References`, `Notes`, `Bibliography`, `Conclusion`, `Introduction`), admitted only when the match is a complete emphasis run with the delimiters its own — `...(Bartold 1968, 422). *References*`. That second door is what lets ordinary English words into a vocabulary screen safely, since a prose mention is lower-case and inside its sentence and is never a span of its own; the looser shape "any emphasis run ending a paragraph" returns thousands of hits corpus-wide and is useless, because this corpus italicises a mint formula at the end of a sentence over and over. It multiplied the screen's corpus-wide findings more than twentyfold.

  It now has its own `sections` row in `docs/screens.tsv`, which it had gone without: a few hundred findings that `fix` applies with no render at all were counted nowhere, so neither `survey.py show` nor anything else reading that table could see this screen's work, and the prose total in this file was the only record. The row carries the screen's own split, and it is the sharpest case of that split in the table -- the batchable half is several times the half that needs a page, and larger on its own than every other screen's batchable work put together. `detect_section_heads.py fixable` is what the batchable half counts: what `fix` would cut, without cutting it. The screen never opens a PDF, so re-measuring the whole corpus costs seconds and the row is cheap to keep current.

  **`batch` means "needs no render", not "safe to apply blind".** Rehearsing `fix` on the 23 heaviest files -- `cp` the files into a scratch `jons/`, `cd` there, run, measure -- found three defects that no `scan` or `fixable` listing reveals: an article head inside an emphasis run crashed `apply` outright (nearly every `GLUED-RUNHEAD` finding in the corpus, discarding a whole file's worth of good repairs with them and killing a multi-file run at the first affected file); the cut stranded the head's own closing delimiter after a sentence stop (`**Abstract.**` -> `## Abstract` over `.** This article...`); and `prose_after` counted only `[A-Za-z0-9]`, so a Georgian continuation read as "nothing but markup follows" and was swept into the heading. All three are fixed and the same 23 files now rehearse with 0 problems. See `restore-headings/SKILL.md`, "Three defects that rehearsal found".

  That rehearsal used to mean backing up and restoring the repo's own files, because six of the nine scripts that write a `jons/` file could not be pointed at a copy: they rebuilt the Markdown path from `__file__`, so a run from a scratch directory wrote `jons/` anyway (#279, which named three of the six). All nine now resolve the same way -- an explicit path is honoured, a bare stem and `--all` are read against the current directory. The rule and the reasoning are in `.claude/skills/shared/mdpath.py`. **Rehearse a `fix` in a scratch `jons/` before trusting it on the corpus**, and measure the result; `scan` prints verdicts, not a diff, and none of those three defects showed up in a verdict.

  Both heading screens can now record a finding they have read and **rejected**, which neither could before: a `head-ok` marker, on `boundary-ok`'s model, keyed on the head's text and never on a line number, reported `STALE` when it matches nothing. `detect_headings.py` also reads the `script-ok` family the way `detect_figures.py` always has — a transcribed legend is not a lost heading — which is what retires ONS_169's three Indo-Greek legends, genuinely capitalised, correctly encoded as Greek, and read by the text layer as the Latin lookalikes `HAIOKAEOYI`/`BAZIAEOZ`/`BACIA`. A `rect=` is required there: a rectless marker covering its whole page is right for the figures screen and would blind this one to every head beside the legend. `detect_section_heads.py` gained a second thing in the same pass — it now blanks inline HTML comments before classifying, without which a `head-ok` naming `Bibliography` would report itself as a fresh finding. That removed the false positives whose only "prose after the head" was a `page-start` comment, and bounding the contents-entry rule by line length (it was the only rule firing on almost every line it fired on) recovered **a batch of genuine folded heads** it had been rejecting because a long paragraph happened to end in a footnote number.
- **restore-lists** — Finds lists that do not render as lists — items `pdfmd` glued into one paragraph, labelled lines kramdown joins into prose (`i. ...<br>`, `a) ...`, `(1) ...`), and items whose labels the OCR dropped — by reading the scan for lines at one left edge whose labels count up. Restores them to Markdown lists, with `{: .labelled}` bullets for any label kramdown cannot number.
- **restore-italics** — Restores italic passages — book and journal titles, foreign terms, run-in masthead labels — that the source PDF's text layer records but the Markdown lost, because `pdfmd` re-OCR'd the page image and never saw the fonts.
- **transcribe-foreign-script** — Finds Arabic, Devanagari, or Chinese-character garble (or stale `<!-- OCR: ... -->` placeholders that never actually opened the PDF), renders the source page, and transcribes the legend by eye, inserting a corroborated reading as verified (`script-ok`), a plausible one for further checks (`script-guess`), or — when the script was legible in a `fix-ocr` tile but the page was never rendered — an unverified one as `script-unchecked`, which is the one marker that keeps a file off a clean screen until someone confirms it. Five of its seven screens find legends that carry no foreign codepoints at all, because `pdfmd` read the script as Latin letters.

  `LATIN` and `CARET` were the first two, and both measure the *line*: a share of its tokens that are unpronounceable, or three carets inside 25 characters. `ONS_171` is what showed the cost of that denominator — it screened **0 `LATIN`, 0 `CARET`** with eight legends in it, every one of them printed *inside* a paragraph, where 2 to 6 garble tokens are diluted by 70 to 180 words of English (densities 0.039 to 0.111 against a 0.15 threshold). Lowering the threshold is not the remedy and line 1967 shows why: its longest noise run does reach 4, and the tokens making it up are `Ghazi"`, `"May`, `"Amir` — `LATIN_WORD_RE` allows one trailing mark but no leading quote, so ordinary English counts as noise and the ratio is noise measured against noise.

  So `INLINE` scores a **span** instead, on characters inside a token rather than on pronounceability: a caret or backslash welded to letters (`^jJa`, `sj-^`), typographic debris (`»•>`), a vowel-less all-stroke token (`JL`, `JJ`), or a mid-token capital `J` or `L` (`UJa`, `jLuia`, `laJa`). Two anchors within 60 characters are a span; one is not, because lone anchors outnumber spans by an order of magnitude and a lone weld — most of them — is mostly `detect_marker_noise.py`'s footnote caret. Three exclusions got it from thousands of raw spans to a usable few hundred, and each is another screen's property rather than a tuned number: kramdown's own `\[…\]` escapes, LaTeX `\Lambda` Greek macros, and the mid-token capital `T`/`I`/`Q` of `Mu'ayTd` and `FarwardTn`, which is `detect_confused_glyphs.py`'s `DIACRITIC` label and its largest class. It is a lead and not a verdict, like `LATIN` and `CARET` and for the same reason, and it is noisier than both — around two in three is genuinely foreign script.

  `SCRIPT`, the sixth, is the third screen to need a second encoding, and it asks it the one question the other two do not: not about words or letters but about **script** — where `$ONS_SECOND_DIR/<stem>/<stem>.ou.md` has foreign codepoints and we have none; the `script` row of `docs/screens.tsv` carries its size. Like `boundaries` and `words` it exits **2** where there is no second encoding, so its `0` means "clean" and the files it could not ask have no `script` row (`survey.py show --unmeasured`); the `screen` header still prints `no second encoding` rather than a bare zero. It gets six of `ONS_171`'s eight, `INLINE` gets five, and together they get **all but one of its spans and all but one of its lines**. Neither gets line 2723, because both OCR passes read that legend as Latin — the second one as the English word `said`.

  Which scripts either verdict can see at all was, until #294, one constant shared by both, and that is the screen's worst recorded blindness: `ONS_169` screened **exit 0, "nothing outstanding"** with twenty Greek legends in it, because `pdfmd` reads Greek capitals as *pronounceable* Latin lookalikes (`HAIOKAEOYI` for ΗΛΙΟΚΛΕΟΥΣ) and the one list held Arabic, Hebrew, Devanagari and CJK. The two verdicts could not share a list because their economics are opposite — `RAW` **presumes** a listed script is garble, reading our text alone, while `SCRIPT` **compares** and fires only where theirs has script and ours has none — so a Russian bibliography is thousands of findings of noise to the first and a real dropped-text report to the second. Splitting the constant settles every script separately: `RAW_BLOCKS` gained Greek, Kharoshthi and Tibetan, `SCRIPT_BLOCKS` gained Cyrillic as well, and Georgian is in neither until one of the files holding it has a second encoding to compare against. Measured corpus-wide, `SCRIPT` and `RAW` both rose — the second by the Greek backlog the split was designed to let us accept — and `LATIN` **fell**, because a five-letter Greek token used to be counted as Latin gibberish on its own line. One consequence reaches the files rather than the screens — a `script-*` marker for a script now in `RAW_BLOCKS` has to sit on the script's own line, where before it could sit a block below and cost nothing.

  `ONS_171` has since been worked off the two verdicts and screens clean at exit 0 (`RESOLVED 15`). What the pass is worth recording for: the renders found **three more legends than the screens did** — a فلس and a نصفية that are single anchors below `INLINE_MIN`, and the امیری of line 2723 — so a page read is still worth more than a clean screen, which is the `ONS_158` lesson again. And clearing the legends took the file's `markers` row from 30 caret findings to 21: nine of its thirty carets were never footnote markers at all, which is the sharpest evidence yet for this page's "script before markers" rule.

  **The lesson worth carrying out of it is about routing, not recall.** `detect_confused_glyphs.py` already reported `jLuia`, `laJa` and `oLiak` one token at a time, and `detect_marker_noise.py` already reported five of the six lines as carets. The evidence was never missing; it was filed under the wrong defect, where the owning skill fixes letters and cannot transcribe a legend. A cluster of those tokens in one span is not several damaged words but one legend, and it changes owner. That is this page's blindness pattern running the other way: not a screen going blind, but a screen seeing and misrouting. `survey.py` measures the two span verdicts in **two** rows of their own, `inline` and `script` — beside `legends`, the screen's own worklist — because they have different oracles: `INLINE` reads our own Markdown and can be asked of any file, `SCRIPT` needs a second encoding and a minority of files have one. Counted together, a file with no `<stem>.ou.md` yielded a number that was right about `INLINE` and silent about `SCRIPT` — #300's shape exactly, and worth 34 findings on `ONS_Supplement_197` alone. `detect_script_garble.py rows --only INLINE|SCRIPT` is what each row runs. The four older verdicts are already in the screen's exit status or have had their passes.

  `GREEK`, the seventh, is #294 part 2 and the one defect on this page that every other verdict misses **at once**. `pdfmd` reads Greek capitals as their Latin lookalikes — A for Λ and Δ, Z for Σ, n for Ω and Π — and the result is *pronounceable*, so `RAW` and `SCRIPT` find no codepoints, `LATIN` measures noise density 0, `CARET` finds no carets and `INLINE` finds none of its four anchors. `ONS_169` screened exit 0 with twenty of them in it. Part 1 reached the defect in the files that have a second encoding, by widening `SCRIPT_BLOCKS` so the comparison could see Greek; this verdict reaches the files that have none, out of our own text: a token of four or more characters drawn only from `AEHIKMNOPTXYZ`, qualified either by a Greek case ending (`-OY`/`-OC`/`-OZ`/`-HC`, the genitive -ΟΥ and nominative -ΟΣ) or by a second such token within 60 characters. The naive form is hundreds of lines of `KHAN`, `MINT`, `ZENO` and `XXII` across most of the corpus; three exclusions, each another file's property rather than a tuned number, take it to **a little over a hundred lines, most of them reported by nothing else** — Roman numerals, ATX headings, and `cspell.config.yaml` against the pair branch only. That last gate is on pairs and never on the suffix, because a handful of lookalike-garble tokens are *already in* `dictionaries/`, written there by earlier `fix-ocr` passes, `ANTIOXOY` among them at dozens of occurrences: the dictionaries are contaminated in exactly the direction that would blind this verdict, and nearly all of those entries end in `-OY`. A fourth exclusion #294 proposed was measured and dropped — excluding all-caps display lines costs two lines in the whole corpus, one of them a true positive. Every new line was read and all but one is a genuine lookalike legend — the one that is not is `ONS_212`’s Sung coin-type code `XPYP` — which makes it the most precise of the three leads and is no reason to promote it: that precision answers "is this a Greek legend", where the exit status would be claiming "this needs work", and a legend already transcribed correctly satisfies the first and not the second. Only applies to legends in running text; plates of facsimiles are artwork and are skipped.
- **restructure-flattened-md** — The coordinating pass for everything else `pdfmd` flattened into prose: family trees, borderless tables, hand-drawn maps, plates, and underlined bibliography titles. It owns none of the other skills' jobs and defers each hard sub-problem to the skill that does it; use it when `detect-missing-tables screen` reports flattened lines but no missing bordered tables.

## Maintenance skills

- **clean-dictionary** — Audits the project spellcheck allowlists (`dictionaries/{chinese,islamic,indian}-numismatics.txt`) and removes OCR garble that earlier fix-ocr runs incorrectly added, since every such entry permanently masks that garble corpus-wide. It preserves legitimate numismatic terms and proper names, and only removes entries — the unmasks get reported for a later fix-ocr run.

  Its second population is a different defect in the same place, and the one this page's own blindness pattern predicts: **a coin legend that an extraction read as Latin, and a letter-fixing pass then wrote down as vocabulary.** `pdfmd` reads Greek capitals as their Latin lookalikes, the result is pronounceable, and an allowlist is the one place where that costs something permanently — every screen in `fix-ocr`'s family, and `detect_word_disagreements.py`'s `SPELL` tier by name, decides by looking a word up and so cannot see the garble at all. `scripts/audit_caps_entries.py` is the screen (#305): the population is the dictionaries' all-capitals entries, several hundred of them, and five branches make candidates of about a third. Four test the entry's own shape; the fifth, `SECTION`, tests nothing about it and is worth more than the other four together, because these entries are *written* a section at a time — a pass works one issue and adds that issue's unreadable tokens together. 7 of the 23 removals are reachable by no shape test at all.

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
   `restore-lists`, `detect-missing-figures`.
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
   `legends`, `inline`, `greek` and `script` rows of `docs/screens.tsv`,
   selected with `--only`. `legends` is the screen's own worklist and the one
   to read first: `RAW` + `COMMENT` + `UNCHECKED`, exactly what its exit
   status counts, so the row and the screen can never disagree. The other
   three are the span leads. `script` needs a second encoding and exits 2
   without one, like `boundaries` and `words`, so a `0` there means "clean"
   and a file that could not be asked has no row — `survey.py show
   --unmeasured` lists them. `legends`, `inline` and `greek` read our own
   Markdown and are measurable on every file.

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
4. **Content** — `clean-ocr-formatting`, then `fix-ocr`: letters, then
   markers, then punctuation. Where the file has a `<stem>.ou.md`, run
   `detect_word_disagreements.py` with the letters: it proposes a reading for
   each finding, so it is worth having in hand before the eye read rather
   than after it.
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
