# Project skills

This repository's `jons/` corpus is OCR'd from scanned Oriental Numismatic Society publications by `pdfmd --ocr auto` (see `scripts/build.sh`). That pipeline reads typewritten English prose well, but it has no notion of figures, tables, columns, fonts, or hand-lettered foreign script — so each class of damage it leaves behind has its own skill. The skills below live in `.claude/skills/`; they are invoked by name when the matching defect is suspected, and they are designed to compose: most structural passes are typically followed by `fix-ocr` for the remaining letter-level cleanup.

Three companion pages carry what the skill descriptions do not:
`docs/running-a-pass.md` on how to arrange a pass so it stays affordable,
`docs/ocr-conventions.md` on what a repair is supposed to look like once the
defect is found, and `docs/pdf-sources.md` on which issues are born-digital
rather than scanned.

## Detection skills

These look at the rendered PDF page rather than (or alongside) the Markdown, catching problems that leave no trace in the text itself.

- **detect-missing-figures** — Finds maps, graphs, drawings, coin photographs, and plates on a source-PDF page that the Markdown has no `figure` (or `script-*` / `table-*`) marker for. `pdfmd` either drops a drawing without a trace or OCRs its labels into garbage text; because it works from the rendered page, this skill catches what no Markdown-side screen can see. A `figure-unchecked` marker, left by another skill's pass when it had the render open and saw a figure it was not there to work, is reported as a `FLAGGED` page and never suppresses `MISSING`.
- **detect-missing-tables** — Finds bordered tables in the source PDF that `pdfmd` flattened into interleaved prose, leaving the Markdown with no table where one belongs, and can optionally rebuild the table from the existing OCR layer and insert it at the right place. The flattened result reads as garble but is not letter-level OCR damage, so `fix-ocr` must not be pointed at it.
- **flag-unruled-catalogs** — Distinguishes an isolated foreign-script legend (fine for `transcribe-foreign-script` to handle one line at a time) from a sustained, whitespace-aligned catalog table with no ruled borders, which no skill can safely process automatically. It exists to prevent a costly mistake: blindly running transcription Tier 2 over dozens of catalog rows that are really one table.

## Repair skills

Each of these rebuilds one structure or fixes one class of damage that `pdfmd` left behind.

- **fix-ocr** — The workhorse: finds and corrects letter-level OCR errors in a `jons/` Markdown file — garbled characters, real-word confusions cspell cannot see, suspect glyphs (`¥` is usually `½`), and even passages pdfmd read mirrored so every word is spelled backwards. It treats errors as mechanical OCR mistakes, not authorial typos, and is typically the final pass after a structural repair. Two of its screens need no render and so cost nothing to run — `detect_dropped_punct.py` for the issues whose text layer dropped nearly every sentence-ending period, and `detect_marker_noise.py` for the garble traces no other screen sees -- the characters and short strings pdfmd leaves standing where the scan printed something else, listed in `traces.tsv` and extended by adding a row, with `glyph-ok` / `glyph-deferred` to retire one the scan shows is really printed — and both are measured into `docs/screens.tsv` as the `punctuation` and `markers` rows. A third Markdown-only screen, `detect_confused_glyphs.py` (the `glyphs` row), finds the confusions that land *on a word* and so hide from cspell entirely: a diacritic read as a capital (`al-JalTl` for `al-Jalīl`, `MansQr` for `Mansūr` — 15,180 findings across 199 files, and the whole `ONS_16*`-`ONS_20*` run is affected), a hyphen read away (`IndoAfghan`), a digit read as a letter in a slot where only a number fits (`1010-1 Oil` is `1010-1011`, and `Oil` is in every dictionary), a lost range dash (`AD 17191748`), and a bracket standing in for a letter (`t)pe`). `glyph-ok` retires one the scan shows is really printed. Its seventh label, `PUNCT`, is the rest of the punctuation alphabet and the only one that names the word it should be — `Khari]ite` is `Kharijite`, `sei/ed` is `seized`, `ha^e` is `have`, and in ONS_171 a `/` is a `z` twenty-odd times. It is the sharpest case of the blindness this whole page is about: cspell splits on non-letters, so it reads `Ya/id` as `Ya` plus `id` and never sees the damaged word as a word at all. The test is to **join, not split** — drop the odd character, try each letter in its slot, keep the readings that spellcheck, and count them, since one or two readings is a defect and twenty is `Elephant/Bull`. 294 findings across 52 files, and a bare `/` would have been 5,035 across 266.

A fourth, `detect_word_disagreements.py` (the `words` row), is `detect_lost_boundaries.py` turned the other way round. That screen aligns our encoding against a second OCR of the same PDF and says explicitly that it does not trust the second one about *words*; this one trusts it about words, in the one direction where the disagreement is informative — where our side carries the mark of damage and theirs does not. It is the only screen that reports the confusions leaving no trace in the Markdown at all: a capital read as another capital (`Pconomically` for `Economically`), a stroke slip that leaves a plausible word standing (`thii d` for `third`, `I he` for `The`), the shattered `Æ` of a coin catalogue (`/E`, `*K.*`, `38..E`), and the e-mail addresses that lost their `@` (`albumf§sonic net`). ONS_171 reports 150 + 255 against a raw diff's useless 3,211. Only the files with a `<stem>.ou.md` are measured at all, so a `0` there means "never asked" rather than "clean", and `scan` says which.

`detect_confused_glyphs.py`'s eighth label is off by default and keeps its own `variants` row, because it is a standing backlog rather than a defect list: one name spelled two ways in one file, differing in its diacritics (`Nizamshahï` x26 beside `Nizāmshāhī` x2) — 4,355 groups across 138 files, invisible to cspell once the dictionaries hold both forms. That pair says only that the file disagrees with itself, never which form is right, so it goes to a render; two conventions in one issue are sometimes genuine.
- **clean-ocr-formatting** — Repairs four OCR layout artifacts. Three travel together: per-word asterisks from letter-spaced text (`*word *`), words split with internal spaces (`Numi smat i c`), and paragraphs severed mid-sentence by a stray blank line. The fourth is their mirror and is found by a different kind of evidence — `detect_lost_boundaries.py` (the `boundaries` row) reports the blank lines `pdfmd` dropped *between* two blocks, so that a section head, a signature, a bibliography entry or a list item ends up inside the paragraph beside it. There is no trace of that in the Markdown: the evidence was whitespace on the page, and it is recovered by aligning our encoding against a second OCR of the same PDF at `$ONS_SECOND_DIR/<stem>/<stem>.ou.md` and reading off the boundaries only the second one has. It classes each finding by which skill owns the repair (`HEAD`/`BYLINE` → restore-headings, `LIST`/`BIBL` → restore-lists, `PROSE` → itself), and scores a `CLEAN` tier where the prose before the cut closes a sentence against an `OPEN` tier where it does not. `fix` writes the `CLEAN` tier only, inserting a blank line and no marker, and refuses a cut that lands in a table, that has no whitespace at it, or that falls inside an open emphasis run. ONS_171 had 229 `CLEAN` findings after passing every other screen clean; 210 applied, and the 12 refusals plus the `OPEN` tier were settled against the scan. Follow the pass with `scripts/fix_list_starts.rb --fix`: numbered entries that were mid-paragraph are now at line starts, where kramdown renumbers them. Usually followed by `fix-ocr` for the remaining single-word errors.
- **reconstruct-scrambled-md** — Rebuilds a file whose source PDF had a two-column layout that `pdfmd` read across instead of down, interleaving the columns mid-word. This is a structural failure, not garble, and needs reconstruction rather than word-level fixes.
- **restore-headings** — Recovers section headings that `pdfmd` folded into the body text (glued to the end of a paragraph, or missing their emphasis) and removes headings it invented where the scan has none. Its second screen, `detect_section_heads.py`, needs no PDF and works from a closed vocabulary: the newsletter's standing heads (`Lists Received`, `Other News`), admitted on head-casing, and the heads an *article* is built from (`References`, `Notes`, `Bibliography`, `Conclusion`, `Introduction`), admitted only when the match is a complete emphasis run with the delimiters its own — `...(Bartold 1968, 422). *References*`. That second door is what lets ordinary English words into a vocabulary screen safely, since a prose mention is lower-case and inside its sentence and is never a span of its own; the looser shape "any emphasis run ending a paragraph" returns 3019 hits corpus-wide and is useless, because this corpus italicises a mint formula at the end of a sentence over and over. It took the screen from 31 findings corpus-wide to 666.
- **restore-lists** — Finds lists that do not render as lists — items `pdfmd` glued into one paragraph, labelled lines kramdown joins into prose (`i. ...<br>`, `a) ...`, `(1) ...`), and items whose labels the OCR dropped — by reading the scan for lines at one left edge whose labels count up. Restores them to Markdown lists, with `{: .labelled}` bullets for any label kramdown cannot number.
- **restore-italics** — Restores italic passages — book and journal titles, foreign terms, run-in masthead labels — that the source PDF's text layer records but the Markdown lost, because `pdfmd` re-OCR'd the page image and never saw the fonts.
- **transcribe-foreign-script** — Finds Arabic, Devanagari, or Chinese-character garble (or stale `<!-- OCR: ... -->` placeholders that never actually opened the PDF), renders the source page, and transcribes the legend by eye, inserting a corroborated reading as verified (`script-ok`), a plausible one for further checks (`script-guess`), or — when the script was legible in a `fix-ocr` tile but the page was never rendered — an unverified one as `script-unchecked`, which is the one marker that keeps a file off a clean screen until someone confirms it. Two of its four screens find legends that carry no foreign codepoints at all, because `pdfmd` read the script as Latin letters (`LATIN`) or as a heap of carets (`CARET`); a lone caret is a footnote marker about half the time, so `CARET` wants a cluster and leaves the singletons to fix-ocr's `markers` screen. Only applies to legends in running text; plates of facsimiles are artwork and are skipped.
- **restructure-flattened-md** — The coordinating pass for everything else `pdfmd` flattened into prose: family trees, borderless tables, hand-drawn maps, plates, and underlined bibliography titles. It owns none of the other skills' jobs and defers each hard sub-problem to the skill that does it; use it when `detect-missing-tables screen` reports flattened lines but no missing bordered tables.

## Maintenance skills

- **clean-dictionary** — Audits the project spellcheck allowlists (`dictionaries/{chinese,islamic,indian}-numismatics.txt`) and removes OCR garble that earlier fix-ocr runs incorrectly added, since every such entry permanently masks that garble corpus-wide. It preserves legitimate numismatic terms and proper names, and only removes entries — the unmasks get reported for a later fix-ocr run.

## Order of operations

Letter-level garble is the damage a reader spots unaided in the bare
Markdown; structural damage is not, which is why `fix-ocr` is the skill most
often asked for and why it is the easiest one to run too early. Run it first
and much of its work has to be done twice, because **three of the screens
cannot see damage that another kind of damage is hiding.**

Work a single file in this order. `survey.py show --file <STEM>` prints its
outstanding screens in it.

0. **Block boundaries, where a second encoding exists** —
   `clean-ocr-formatting`'s `detect_lost_boundaries.py`. It belongs ahead of
   everything, for the reason the rest of this section is about: it says a
   heading, a list item or a byline is sitting *inside* a paragraph, and
   `restore-headings`, `restore-lists` and `detect-missing-tables` all key on
   those being blocks of their own. Skip it on a file with no
   `<stem>.ou.md`; it reports none and exits 0 there.
1. **Structure, read off the page** — `reconstruct-scrambled-md` (column
   order first; nothing below is meaningful if the text is interleaved), then
   `detect-missing-tables` / `restructure-flattened-md`, `restore-headings`,
   `restore-lists`, `detect-missing-figures`.
2. **Script** — `transcribe-foreign-script`.
3. **Content** — `clean-ocr-formatting`, then `fix-ocr`: letters, then
   markers, then punctuation. Where the file has a `<stem>.ou.md`, run
   `detect_word_disagreements.py` with the letters: it proposes a reading for
   each finding, so it is worth having in hand before the eye read rather
   than after it.
4. **Re-measure** — `survey.py run <STEM> --refresh`. Structural work moves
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
