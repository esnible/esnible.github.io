---
name: transcribe-foreign-script
description: Find Arabic, Devanagari, or Chinese-character OCR garble in a `jons/` Markdown file — either a raw unflagged run of foreign-script noise, or an existing `<!-- OCR: ... -->` placeholder that defers to "the source PDF" without anyone having opened it — then render the corresponding PDF page and transcribe the legend by eye. Only applies to running body text: a single legend embedded in a paragraph. Inserts a corroborated reading as verified, or a plausible-but-uncorroborated reading flagged for further verification (with a cspell pass/fail note); a plate or grid of hand-drawn coin/seal facsimiles is artwork, not text, and is skipped regardless of legibility. Use when the user asks to fix, transcribe, or recover a foreign-script legend or caption, or to revisit old `<!-- OCR -->` placeholders now that the PDF can be rendered and read.
---

# transcribe-foreign-script

`pdfmd --ocr auto --lang eng+ara` reads Latin-script prose reliably enough for `fix-ocr` to patch the remainder letter by letter. It does not read hand-lettered Arabic, Devanagari, or Chinese-character legends at all reliably — the result is either a run of nonsense codepoints sitting in the Markdown (sometimes even misparsed as a heading), or, in about half the corpus's `<!-- OCR: -->` comments, a placeholder someone wrote saying the PDF is needed, without the PDF ever actually being opened.

This skill is for that second kind of failure specifically. It is not a variant of `fix-ocr`: `fix-ocr` corrects letter-level garble using the extracted text layer and cspell — a text-only, pattern-matching task. Recovering a foreign-script legend requires rendering the page as an image and reading it visually, the same "trust pixels, not the text layer" move `detect-missing-tables` makes for tables. Do not point `fix-ocr` at this kind of garble; it has no mechanism for it and will correctly refuse.

## Lessons this skill encodes

On `IS_004`, a first pass wrote `<!-- OCR: Arabic-script obverse legend; source PDF required for accurate script -->` in place of a garbled line — without opening the PDF. Once the PDF was actually rendered, the legend (`اکبر شاه بادشاه غازی سکه مبارک`) was not only legible but matched, word for word, the English transliteration already printed on the very next line (`Obv. Akbar Shah Badshah Ghazi, sikka mubarak`). The comment was not a defensible judgment call — it was an unverified excuse. **A placeholder that says "the PDF is required" is only honest once the PDF has actually been opened and found wanting.**

A later pass on the same file overcorrected in the opposite direction: it ran Tier 2 on `IS_004`'s "Coin Inscriptions"/"Copper Coins" plate — ~35 hand-drawn facsimiles of individual coins, each one a picture of a specific physical specimen, arranged in a numbered grid — and guessed a reading for each one, as if the plate were 35 short lines of body text. It isn't. A plate like this is artwork: the author's own note beside it ("I must apologise for any inaccuracies in the drawings which are entirely due to my poor draughtsmanship") says the drawings were never meant as an accurate letter-for-letter record in the first place. Legibility was never the right test for whether to transcribe it. **Only guess at running body text; treat a plate of drawings as an image, full stop, the same way `detect-missing-tables` treats artwork in a table cell.**

That same pass also invented visible structure the source doesn't have: an English methodology note above the transcriptions ("Guessed transcriptions below are best-effort readings..."), `Obv.`/`Rev.` labels on stamps that print no such labels, and a Markdown-numbered-list format that put each catalog number *before* its Arabic reading when the plate prints the number *after* the drawing. None of that belongs in visible text — a reader of the rendered Markdown should see something that looks like the page, not an annotated report about the page. **Insert only what the page shows, in the order and position it shows it; everything else — labels you inferred, reasoning, methodology — goes in an HTML comment.**

## Hard constraints

- **First, decide whether this is body text or a drawing — layout, not legibility, is the test.** A single legend embedded in a paragraph (following or preceding ordinary prose, at normal line height, one instance illustrating what the surrounding text describes) is body text: the guess-or-corroborate policy below applies. A grid of several small numbered items — a plate of hand-drawn coin facsimiles standing in for photographs, a catalog of stamps or seals, anything whose purpose is "here is a picture of specimen #N" rather than "here is a sentence to read" — is artwork, not text, no matter how clearly individual strokes can be made out. Skip transcription entirely for a drawing and mark it `script-deferred` (see Markers), the same way `detect-missing-tables` marks a `*[figure]*` cell. When unsure, look at what surrounds the item: prose paragraphs and `Obv.`/`Rev.` lines mean body text; a bare grid of catalog numbers with no sentences means a plate.
- **Corroborate when you can; guess — visibly, flagged — when you can't.** *(Body text only — see above.)* Accept a reading as verified (`script-ok`) only when something independent confirms it: a transliteration printed on the same page, a matching form elsewhere in the file, a citable reference work. When nothing corroborates it but the render still supports a plausible reading, insert that reading anyway rather than leaving the page with no attempt at all — mark it `script-guess` (see Markers) with a comment that flags it as unverified and reports whether its words pass or fail cspell (`spellcheck` subcommand). A guess is a real transcription attempt, not a shrug: read the image as carefully as you would a corroborated legend: the difference between `script-ok` and `script-guess` is what backs the reading up, not how much effort went into reading it.
- **Visible Markdown must approximate what the PDF page actually shows — nothing else.** Insert only the transcribed script itself, in the page's own order and position: a catalog number that follows the drawing in the source follows it in the Markdown too, not a Markdown-list-style number prefix. Don't add a label like `Obv.`/`Rev.` unless the source literally prints that label next to the content — most of this corpus's stray legends don't (the already-labeled Section I/IV style entries elsewhere in `IS_004` are a different case, pre-existing in the source, not something this skill adds). Every explanation belongs in an HTML comment instead, never in the visible line: which block is obverse vs. reverse when the source doesn't label it, why a reading was accepted or not, corroboration reasoning, confidence, a methodology note about the pass as a whole. A reader looking at the rendered Markdown should see something that reads like the page, not a report about the page.
- **Never delete garble without a `script-removed` marker.** Deleting a run deletes the screen's trigger: `detect_script_garble.py` reads the Markdown, so a removal leaves no trace on either side and the file screens clean forever after, with no record that anything was ever there (#314). Deletion is for strokes that are not text at all (see `script-removed` under Markers); it is never the remedy for script you merely cannot read — that is `script-deferred`. The marker quotes what stood there and carries `page=` and `rect=` so the region can be rendered again by somebody who disagrees.
- **Never leave garble standing when you can read the script.** If a crop, a tile or a render shows you legible Arabic, Devanagari, Greek or Chinese, write it in — even when you have done none of the verification Tier 2 asks for, and even when you met it in passing during another skill's pass. Mark it `script-unchecked` (see Markers) and say in the reason what you read it from and what it replaced. The reading may turn out wrong; the garble it replaces is certainly useless, and unlike the garble the marked reading is on a worklist. Only `script-deferred` is for text you genuinely cannot read.
- **`script-deferred` — no text inserted — covers two different cases; say which.** Either the content is a plate of drawings rather than body text (see above — this holds regardless of legibility), or it's body text that doesn't support even a plausible guess: genuinely illegible at the available resolution, no legible strokes to read at all. Don't conflate them in the reason — "this is artwork" and "this is text I can't read" call for different follow-up later.
- **Never delete a run of foreign-script or garbled text without a replacement**, per `fix-ocr`'s own rule — substitute a reading (verified or guessed) or an honest, specific comment.
- **A `script-deferred` comment must say what was tried.** Not "source PDF required" in the abstract — which page was rendered, what is actually on it, and why it's being skipped (a plate of drawings, or body text where not even a guess was possible). See the Markers section below for the shape.
- **Reading the render is a job for a stronger model than the rest of the workflow needs.** Misreading cursive Arabic or a smudged Devanagari numeral is easy and hard to catch later, so do the actual look-and-transcribe step as an `Agent` call with `model: "opus"`, not inline on whatever model is running the screen/render/edit mechanics. Give that agent the rendered PNG, the candidate line, and the surrounding corroborating text, and ask it to report a reading either way — confirmed, or its best plausible guess — rather than only reporting confirmed readings.
- **Mark every candidate you resolve, one way or another** (see Markers below), so a clean screen stays clean instead of re-flagging verified transcriptions, or guesses, as garble on every future run.
- Do not touch surrounding prose beyond the candidate line itself. This skill corrects one script passage at a time, like `fix-ocr` corrects one letter-level error at a time.

## Workflow

### Tier 0 — screen

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py screen IS_004 [IS_005 ...]
```

Reports seven kinds of finding, per file, and four marker states (`RESOLVED`, `GUESSED`, `UNCHECKED`, `DEFERRED`):

- **`COMMENT`** — an existing `<!-- OCR: ... -->` placeholder whose text mentions script/legend/transliteration/mirror/glyph keywords. Many of the corpus's `<!-- OCR: -->` comments match; each is a candidate for a second look now that rendering is on the table.
- **`RAW`** — a run of codepoints from any script in `RAW_BLOCKS` — Arabic, Hebrew, Devanagari, CJK, Greek, Kharoshthi, Tibetan — sitting outside any HTML comment, i.e. undocumented garble nobody has flagged yet (the `IS_004` line-92 case before it was fixed).
- **`LATIN`** — a legend `pdfmd` read as Latin letters rather than as script, so no codepoint test can see it. A lead, not a verdict: see the references below.
- **`CARET`** — a legend `pdfmd` read as a heap of carets, which `LATIN`'s consecutive-run test is blind to. Also a lead.
- **`INLINE`** — the same again, but printed *inside* a paragraph rather than on a line of its own, which defeats `LATIN` and `CARET` together because both measure the whole line. A lead.
- **`GREEK`** — Greek capitals `pdfmd` read as their *Latin lookalikes*, which every other verdict misses at once because the result is pronounceable and reads as clean English. A lead.
- **`SCRIPT`** — a span where a second OCR of the same PDF kept the script and we did not. One of the two whose evidence is not in our own Markdown (`CODES` is the other), and so one of the two that report nothing at all on a file whose witness is missing — here, no second encoding — where `rows --only SCRIPT` exits 2 rather than 0, saying it never looked. Also a lead.
- **`CODES`** — a raw display-font glyph code with **no foreign codepoint in it at all**, which every verdict above misses for a different reason at once: `##?p\pm` on `ONS_233` p23 is ArabicWeb's `?p±` and reads `عز`. The oracle is the PDF's own fonts rather than our text, so like `SCRIPT` it exits 2 where it cannot reach the witness — here, a PDF that sets no such font, which is most of the corpus. A `rows` population only: it opens every page, so it costs minutes where `screen` costs seconds. A lead.

A run under 2 characters is not reported — a single stray glyph in English prose is `fix-ocr`'s "delete as noise" case, not a transcription job.

Exit status is `0` only when nothing is outstanding, so it scripts over the corpus the same way `detect-missing-tables screen` does. Pass `--no-raw` to judge only the comment backlog, and `--no-latin`, `--no-caret`, `--no-inline`, `--no-greek` or `--no-script` to drop a class of lead.

`rows` emits five populations as `shared/crop_sheets.py` rows, one per `--only`: the screen's own worklist (`LEGENDS` = `RAW` + `COMMENT` + `UNCHECKED`), the three span leads (`INLINE`, `GREEK`, `SCRIPT`) and `CODES`. Bare, it emits the `INLINE`/`SCRIPT` pair, which is what a crop sheet is usually built from — `GREEK` is out of that default because a lookalike legend needs the page read and not a word crop. `LATIN` and `CARET` stay out of all of them: both have had their passes, and neither is in the exit status.

**`--only LEGENDS` / `INLINE` / `GREEK` / `SCRIPT` / `CODES`, and why `survey.py` always passes one.** `LEGENDS` is the screen's own worklist — `RAW`, `COMMENT` and `UNCHECKED`, the three verdicts in its exit status. It was left out of the table for as long as the exit status was taken for enough, which it is not: one boolean per file says *whether* a file has script work and never *how much*, while the table is what a pass sorts to pick the file. The case that settled it was a file whose four table rows between them showed fewer findings than this screen reported raw runs on that file alone, while the table's own footer told the reader to do script work next. It is the `sections` row again (#299), and cheap for the same reason: no render, no second encoding, and fast enough to run over the whole corpus. Findings a marker has already answered come back as `excepted` rather than vanishing, on the two heading screens' model. The other two verdicts have different oracles. `INLINE` reads our own Markdown, so it can be asked of any file; `SCRIPT` needs `$ONS_SECOND_DIR/<stem>/<stem>.ou.md`, which a minority of files have. Asked together, this command answers a file with no second encoding with the `INLINE` count alone and no way to say that half the question went unasked — a partial count dressed as a total, which is #300's shape. `GREEK` reads our Markdown too, so it is `INLINE`-shaped and never exits 2. So the table carries **five rows**, `legends`, `inline`, `greek`, `script` and `codes`, each run with `--only`: `--only SCRIPT` exits 2 ("could not reach my inputs") where there is no second encoding, while `--only INLINE` still answers. It matters by more than tidiness — real `INLINE` findings sit in files that have no second encoding to be had, concentrated in a handful of them, and folding exit 2 into the joint command would have taken those from half-counted to uncounted. `survey.py show --unmeasured` sizes it.

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py rows ONS_171
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py rows ONS_171 --only INLINE
```

### The per-verdict references

Six of the eight verdicts are **leads rather than verdicts**, and each one's
argument — what it keys on, what it deliberately leaves out, and the file that
forced it into existence — is a page of its own under `references/`. **Run
`screen` first: six of the eight verdicts read the Markdown alone and the
seventh reads a second encoding already on disk, so all seven together cost no
render — and open a reference only when its verdict has something to say.** On
a file reporting zero for four of them, four of these are pages you never pay
for.

| non-zero in `screen` | open | what it holds |
|---|---|---|
| `LATIN` | [`references/latin.md`](references/latin.md) | why a bare "run of unpronounceable tokens" test is not usable, the three narrowings that make one, and the two things it hands you that are not Arabic legends |
| `CARET` | [`references/caret.md`](references/caret.md) | the bimodal caret distribution behind `CARET_MIN` and `CARET_GAP`, why a lone caret is `detect_marker_noise.py`'s and not this skill's, and where its recall stops |
| `INLINE` | [`references/inline.md`](references/inline.md) | why lowering `LATIN`'s thresholds is not the fix, the four anchor kinds, the three exclusions that each belong to somebody else, and why it honours `fix-ocr`'s `glyph-ok` |
| `GREEK` | [`references/greek.md`](references/greek.md) | the `SUFFIX`/`PAIR` split and why only `PAIR` is cspell-gated, the three exclusions, the fourth that was measured and dropped, and why `SCRIPT` does not yield to it |
| `SCRIPT` | [`references/script.md`](references/script.md) | what the second encoding is and is not good for, the two caps and which side they bind, how the reported line is chosen, and the finding bucket with no `INLINE` anchor in it |
| a `RAW` or `SCRIPT` finding on a script you did not expect | [`references/block-sets.md`](references/block-sets.md) | `RAW_BLOCKS` against `SCRIPT_BLOCKS`: why one list could not serve both, where each script landed, the Cyrillic pair that proves the split, and the Greek backlog it was designed to accept |

`COMMENT` and `RAW` have no reference: a placeholder nobody opened, and a run
of genuine foreign codepoints, are both self-describing, and Hard constraints
above already govern what may be written in their place. What `RAW` presumes
*against* is the one thing worth reading up on — that is `block-sets.md`.

### The token-and-gloss sweep, for what `LATIN` and `CARET` still miss

`LATIN` and `CARET` between them left **dozens of legends** in a file that
screened clean at exit 0. What found them was a grep, not a screen:

- a token of 2-12 characters containing any of `^ \ { } | ; = ~ < >`
- on a line that *also* holds a gloss word —
  `legend|mint-?name|inscription|means|reads?|letters|titulage|obverse|reverse`

That flagged a dozen lines, most of them genuine foreign script and the
rest letter-level garble in English words (`>ear`, `(\|ust`, `^H 531` for
`AH 531`). It is far cheaper than `LATIN`'s four-consecutive-noise-token run
test, and it reaches what that test cannot: a Latin-read Arabic word is often
a *single* short token sitting in ordinary English, which breaks the run
requirement by construction.

`INLINE` has since turned the two-or-more case of this into a measured screen,
so the sweep's remaining value is the **singletons** it deliberately excludes
(`INLINE_MIN` is 2) and the gloss window that makes a single token worth
looking at. Run it on a file where `INLINE` reports nothing and you still
doubt the verdict.

Two of them were the valuable negative kind, and they are the reason to
render before transcribing every time: `^a/has` was not script at all but the
italic romanised letter-name `*qaf*` with "has" fused onto it, and `\|3-zhu\|`
was the Latin gloss `[3-zhu]` with eroded bracket serifs.

**Cross-check with `fix-ocr`'s `detect_marker_noise.py scan`**, which counts
the same garble independently — over that pass both its trace and wreck counts
fell by about a quarter. It also reports "N hidden in comments", which rose
over the same pass, and that is by design: quoting the replaced garble in a marker's
`reason` is the documented convention here, and that counter is what stops a
trace from leaving the screen by being quoted rather than fixed.

### The file's own survivors, for a transliteration read as Latin

`GREEK` is about a legend set in Greek capitals. The same blindness has a
second shape: an article that **transliterates** a language prints Greek
letters and carons in running prose — γ, β, δ, š, č — and `pdfmd` writes the
Latin letters they look like, `y`/`Y`, `p`/`P`/`B`, `S`/`5`/`s`, `c`. What is
left is a plausible-looking transliteration, so nothing reports it: a
dictionary, a cluster screen and a word-disagreement screen all accept it, and
a file can be repaired from end to end with the class untouched.

`tools/latin_twins.py <STEM>` finds it without opening a page, because the
damage is rarely total. The same word usually survives correctly elsewhere in
the file, and those survivors are a dictionary of exactly what the damaged ones
should have been. It expands every Greek-bearing token back through the
lookalike mapping and reports an expansion the file also holds:

    tools/latin_twins.py <STEM>
    tools/latin_twins.py <STEM> --seed <OTHER> --verbose

Three things to know before trusting it.

**It is a claim about spelling, not a reading.** `S` stands for δ as often as
for š, and nothing in the token decides which. Where a damaged token expands to
two survivors both are printed, and the page settles it — the reading goes back
under `script-ok` with `page=` and `rect=`, like any other.

**Silence is ambiguous, so ask for `--verbose`.** The screen needs a survivor
to match against. Where an article's transliterations were damaged *uniformly*
there is none, and it reports nothing — which is not the same as clean, and
`--verbose` says which of the two a file is. `--seed` lends another file's
survivors to such a file; the vocabulary is small and shared between articles
on one subject, so a file already read is worth seeding from. A seeded hit is
the weaker claim of the two and is printed apart.

**It also reports a half-repaired token**, as `(part-repaired)`: one whose
caron survived a pass and whose beta did not. That is its own defect — a
half-done class is the thing `docs/running-a-pass.md` says leaves a file the
next pass cannot read — and it needs a much smaller reading than the rest.

An Aramaic ideogram is never a hit: it is set in Latin capitals on purpose,
and an all-capital token is excluded by construction.

### Tier 1 — locate and render

For each candidate, find which PDF page it came from, then look at it:

```
python3 .../detect_script_garble.py locate IS_004 --line 92
python3 .../detect_script_garble.py render IS_004 --page 4              # then Read the path it prints
python3 .../detect_script_garble.py render IS_004 --page 4 --clip 300 470 570 630   # to actually read it
```

**Run `locate` per candidate even when you think you already know the page.**
On `ONS_164` a page was guessed from context as 16 and was really 17 —
`locate` scored 17 at 120/140 against 16's 46/140. A marker with the wrong
`page=` is caught later by `check-markers`' page-vs-content mismatch test, but
only after someone has rendered the wrong page.

**Leave `--dpi` off.** It now defaults to about 2x what the scan holds, capped
where more pixels stop being used, and prints what you are really getting. When
a legend is hard to read the answer is almost always `--clip`, not a bigger
`--dpi` -- see *Crop; don't scale* under Known limits.

**Text set sideways is not unreadable -- it is unrotated.** A marginal legend
running up the side of a coin's central legend, or a rotated column head,
renders as glyph soup and reads as exactly the damage this skill defers. Turn
the clip upright and it is ordinary script:

```
ONS_ARCHIVE_DIR=... tools/render_upright.py ONS_201 --page 30 --grid   # read the rects off
ONS_ARCHIVE_DIR=... tools/render_upright.py ONS_201 --page 30 \
    --strip 54,188,64,224 --strip 168,186,184,229
```

Three things that cost a pass on ONS_201 p30 before the tool existed. **The two
margins of one block turn opposite ways**, so it writes a `-ccw.png` and a
`-cw.png` and you take the readable tile from each -- a strip turned the wrong
way looks like garble, which is indistinguishable from the fault you are
chasing. **Clip each strip separately**: two rotated texts usually sit side by
side in the gap between the obverse and reverse blocks, a few points wide each,
and one clip spanning both returns one line and a cut one. And a reading taken
this way is a reading like any other -- `script-ok` only if something
corroborates it, `script-unchecked` if you simply read it off the sheet.

Never render to a fixed scratch name such as `/tmp/p.png`: parallel agents overwrite each other's image between the write and the Read, and you end up checking the wrong page. Use `render`'s default path (named for stem, page, dpi and clip) and Read the path it prints; put any other scratch file under a folder named for your stem.

`locate` pulls the alphabetic words of 5+ letters from a few lines around the candidate and ranks PDF pages by how many appear in that page's text layer — the same trick as manually grepping the PDF for a distinctive nearby phrase, generalized. It is a ranking, not a certainty: garbled surrounding text yields fewer usable words, so widen `--window` or check the runner-up page if the top match's score looks weak. `render` takes an optional `--clip x0 y0 x1 y1` (PDF points) to zoom into just the legend once you know roughly where it sits on the page.

**Before doing anything else with the render: is this body text or a drawing?** (See Hard constraints.) A plate or grid of numbered hand-drawn facsimiles goes straight to `script-deferred` — skip Tier 2 entirely, no matter how legible it looks. Only proceed to Tier 2 for an item that reads as running text: a legend inline with surrounding prose, at normal paragraph scale.

### Tier 2 — transcribe, corroborate or guess, insert

*(Body text only — a plate of drawings was already routed to `script-deferred` in Tier 1 and doesn't reach this step.)*

1. Spawn an `Agent` call with `model: "opus"` carrying the rendered image, the candidate line, and enough surrounding Markdown to show any nearby gloss. Ask it for a reading and, separately, whether anything corroborates it — a transliteration on the page, a matching form elsewhere in the file, a citable reference. Ask it to still report its best plausible reading even when nothing corroborates it, and to say explicitly when the image doesn't support even a guess.
2. **Confirmed** (something corroborates it): replace the candidate line's content with the corrected reading — Unicode script text only, positioned and labeled exactly as the page shows it (see the visible-Markdown constraint above), not a transliteration and not an invented `Obv.`/`Rev.` label the source doesn't print. Mark `script-ok`.
3. **Plausible but uncorroborated**: insert the guessed reading the same way, then run it through spellcheck:
   ```
   python3 .../detect_script_garble.py spellcheck "اکبر شاه بادشاه غازی سکه مبارک"
   ```
   Mark `script-guess`, with the spellcheck result in the marker (see Markers) — `pass` doesn't make a guess correct (a wrong-but-real word still passes), and `fail` doesn't make it wrong (real corpus vocabulary is still missing from the dictionaries sometimes), but both are useful signal for whoever verifies it next.
4. **No plausible reading at all**: leave the line as-is (or the run being replaced), and write a `script-deferred` comment naming what was tried and why even a guess wasn't possible (see Hard constraints above) — not a generic "source PDF required."

**Arriving here from somewhere else.** A reading that reaches you without Tier 1 or Tier 2 — typically a `garble_tiles.py` tile during a `fix-ocr` pass, where the word crop is legible but the page was never rendered — still goes in. Write it, mark it `script-unchecked`, and name the tile and the span it replaced in the reason. It then shows up in this screen's `UNCHECKED` count until somebody runs Tier 2 on that line and promotes it.
5. Re-run `screen`; the finding should move to `RESOLVED`, `GUESSED`, or `DEFERRED`. Unlike `RESOLVED`/`DEFERRED`, `GUESSED` lines print on every `screen` run (not just `-v`) — they're unverified content sitting in the corpus, not settled business.

## Markers

**`page=N` is always the 0-based PDF page index** — the same number you pass to `render --page`, so the newsletter's cover is `page=0`. Never write the folio printed on the page or a 1-based count; the scan's printed "9" is usually `page=8`. `detect_script_garble.py check-markers <STEM>` verifies `figure` and `script-*` markers.

**`check-markers` judges on two witnesses, and you should not act on one.**
The word score — pages ranked by distinctive words near the marker — is right
most of the time on its own and wrong often enough to matter: working #307's
corpus half, **a sizeable minority of the repairs it asked for were wrong**,
because a bag of words misreads a page that
is mostly artwork, a text-poor page, and a page whose body quotes the caption.
The second witness is the file's own `<!-- page-start page=N -->` boundaries,
written by word-level alignment against the PDF text layer, so the page a line
came from is already recorded in nearly every file. The verdicts say which
witnesses spoke:

| verdict | what to do |
| --- | --- |
| `OFF-BY-1` | both say `N-1`. Render it anyway — see the shared blind spot below. |
| `DISPUTED` | the words say `N-1`, the boundaries disagree. **Render the page.** Do not sweep it. |
| `UNWITNESSED` | the words say `N-1` and nothing corroborates (no boundaries in the file, or a boundary that admits both pages). Render it. |
| `BOUNDARY` | the words are content, the boundaries are not. A lead, out of the exit status. |
| `MISMATCH` | some other page wins — a larger, separate defect. |

**Both witnesses share one blind spot.** A plate at the top of page N is
referred to by text that ends page N-1, and the marker goes with the text, so
the words score N-1 and the boundary says N-1 and both are wrong at once. On
this corpus that is every surviving `OFF-BY-1`, each settled by a
render — one marker named a six-photograph plate, and the page the words
preferred held the type descriptions while the plate sat on the next page,
where the marker already pointed.
So the pair's worth is the great many demands it stopped making, not a verdict
to apply unseen.

`check-markers` is measured into `docs/screens.tsv` as two rows,
`marker-pages` (the worklist: `OFF-BY-1`, `DISPUTED`, `UNWITNESSED`, `RANGE`)
and `marker-mismatch` (the standing `MISMATCH` backlog), run by
`rows --only MARKER-PAGES|MARKER-MISMATCH`. `BOUNDARY` is in neither, being a
lead. Both need the scan and exit **2** without it, so a `0` is a measurement
and a missing row is not a zero (#300).

`--no-boundaries` falls back to the word score alone. Two things the output
will not do any more: it prints the **target**, not `max(scores)`, which is
the first page attaining the top score and can name a page nowhere near the
marker; and it prints the **tie set**, because a tie is what makes a verdict
weak.

Same shape as `detect-missing-tables`' `table-ok` / `table-deferred`, and read by `find_candidates()` in the script — a marker comment applies to the nearest preceding non-blank content line. That line must be the foreign-script line itself: when a legend is followed by its printed transliteration, put the marker between the two, not after the transliteration, or the legend stays `RAW`:

```
اکبر شاه بادشاه غازی سکه مبارک
<!-- script-ok reason=transcribed from PDF p.5 hand-lettered legend; confirmed against the "Obv." transliteration on the same page -->

طلسم نامعلوم كلمة غريبة
<!-- script-guess page=9 rect=60,410,520,460 spellcheck=fail:طلسم reason=body-text legend in the reign-summary paragraph, no adjacent transliteration on this page to check it against; read directly from strokes at 400dpi -->

خاقان
<!-- script-unchecked page=7 reason=read off a garble_tiles word crop at native pixels during a fix-ocr pass (tile a67, md line 369); replaces `field:,jtil\>-.`; the page was never rendered and nothing was checked against it -->

<!-- OCR: Arabic-script coin legends; source PDF plate required for accurate transcription -->
<!-- script-deferred page=6 rect=80,150,540,780 reason=not body text -- a plate of ~35 hand-drawn coin facsimiles arranged as a numbered catalog grid, each a picture of a specimen rather than a sentence; the author's own note calls the drawings imprecise ("poor draughtsmanship"), so treat as artwork regardless of how legible individual strokes are -->

<!-- script-removed page=6 rect=100,520,540,700 reason=artwork, not body text -- a short Arabic-and-Latin run stood here, at the tail of what pdfmd had flattened out of footnotes 1-16 ... pdfmd read the strokes engraved on the photographed talisman and appended the result to the preceding text block. Deleted here rather than left in the footnote list, which it was never part of -->
```

- **`script-ok`** — transcribed and verified. Counted as `RESOLVED`.
- **`script-guess`** — body text, transcribed, plausible, but **not** independently confirmed. The `spellcheck=` field records the `spellcheck` subcommand's verdict: `pass` (all words recognized by the corpus's Arabic/Persian/numismatic dictionaries — not proof of correctness, a wrong-but-real word still passes) or `fail:<words>` (the listed words are unrecognized — not proof of error, real corpus vocabulary is sometimes still missing from the dictionaries, and Devanagari/CJK aren't meaningfully spellcheckable at all so expect `fail` there regardless of quality). Counted as `GUESSED` — printed on every `screen` run, not just `-v`, since it is unverified content, not settled business.
- **`script-unchecked`** — body text, transcribed, **and not put through Tier 2 at all**: no page render, no cspell, no search for a corroborating transliteration. This is the marker for a reading taken off a `garble_tiles.py` word crop during a `fix-ocr` pass, where the Arabic is legible in the tile but the surrounding legend was never worked. It exists because **garble is strictly worse than a flagged reading**: `\<(^ ^,>4JU` is unsearchable, unreadable and tells the next person nothing, while خاقان with a marker on it is searchable, readable, and visibly provisional. Counted as `UNCHECKED`, and **the only marker that keeps a file off a clean screen** — see below.
- **`script-removed`** — the run was **deleted**, not transcribed and not deferred. The one case for it: strokes that are not text at all on a page where they stand in the Markdown as text — `pdfmd` reading the inscription engraved on a photographed object, or the hatching of a drawing, and appending the result to a neighbouring text block. Counted as `REMOVED`. **It must carry both `page=` and `rect=`**, and the screen reports it as outstanding work if it does not: every other marker here is anchored on a line still in the file, while this marker's subject is gone, so the rect is the only record of where it stood — and `detect_figures.py` treats a rectless marker as covering its whole page, which would switch the pixel screen off over the very region the deletion emptied. Unlike the other four it retires nothing: the garble it excuses is not in the file, so there is no line for it to settle and it never silences its neighbours.
- **`script-deferred`** — no text inserted. Two distinct reasons land here (say which in the comment): the content is a plate of drawings rather than body text (see Hard constraints — the `IS_004` coin-inscriptions plate above), or it's body text illegible at any available resolution. Counted as `DEFERRED`, the standing worklist of what's left.

**`UNCHECKED` counts towards the exit status; `GUESSED` does not.** That asymmetry is the whole point of having a fourth marker rather than reusing `script-guess`. A guess has been through Tier 2 — the page was rendered, the strokes were read at a chosen dpi, cspell was run and its verdict recorded — so it is a finished reading somebody may yet revise. An unchecked reading has been through none of that; it is a word-sized crop read in passing. Leaving it out of the exit status would make "a later pass will confirm it" a hope rather than a worklist entry, and the file would screen clean with unverified script sitting in it. Promote it by doing Tier 2 on the line: `script-ok` if something corroborates the reading, `script-guess` if nothing does.

Without a marker, an inserted reading (verified or guessed) is indistinguishable from unverified garble to the screen — it is still a run of foreign-script codepoints — so it re-flags as `RAW` forever. Always mark what you resolve, guess, or defer. The same markers retire a `LATIN` or `CARET` lead, which is the only way to tell the screen that a noisy-looking line has been read and settled.

**When the transcribed content is a reconstructed table (columns like image/native script/transliteration), leave a blank line between the table's last row and its marker.** GitHub's renderer needs a table set off by blank lines on *both* sides — `detect-missing-tables`' own governors-table fix on `IS_005` covered the "comment directly before a table" direction; a marker directly after a table with no blank line is the same bug from the other side, and `IS_006`'s 14 reconstructed tables hit it. `find_candidates()` in the script tolerates exactly one blank line here — a marker separated from its table by a blank still resolves every row in it, not just the last one — so this costs nothing but the blank line itself.

**A caption counts as content, and a caption below the table will eat the marker.** The blank-line tolerance is exactly one blank; any real content line between table and marker clears `last_table_block`, and the marker then resolves the caption instead of the rows. `ONS_165`'s genealogy tables print their caption *below* the table, and an earlier pass had put `script-guess` and `table-ok` after that caption — so both attached to the caption and all nine Arabic table rows kept screening `RAW` forever, while the file looked finished to a human reader. That is the worst of both. **Put the marker between the last row and the caption**, with a blank line on each side.

**Use the inline marker form when the paragraph is severed.** A great many of this corpus's paragraphs are split across two source lines with no blank between them, and an own-line marker dropped into that gap splits one rendered paragraph into two. `find_candidates()` explicitly supports a marker appended to the end of a content line — it marks its own line — which costs nothing and renders identically. Check whether the next line is blank before choosing the form.

**After writing any marker, re-run `screen` and check that the row count moved**, not merely that the finding left one bucket. A marker on the wrong line is invisible to the screen *and* looks done, so the count is the only thing that distinguishes a resolution from a disguise.

### `rect=` — recording where on the page, not just which page

`page=N` alone is ambiguous when several deferred regions share one page — `IS_005` page 12 (0-based) holds four catalog sections *and* an unrelated already-`table-deferred` distribution table below them. Add `rect=x0,y0,x1,y1` (PDF points, page-relative, same convention as `detect-missing-tables`' `*[figure]*` rects) so a later pass can jump straight to `render`'s `--clip` instead of re-deriving the region:

```
<!-- script-deferred page=12 rect=0,352,596,425 reason=page rendered and inspected while building the Type/Governor/Reign skeleton; ... -->
```

This is a **coarse bounding region for the whole deferred section**, not a tight or exact box — generous enough that `render --page N --clip x0 y0 x1 y1` reliably shows the full section with a little margin on either side, not a claim of pixel-perfect boundaries. Getting it right takes real verification, not a one-shot estimate:

1. Search the page for a distinctive anchor unique to the section — a full section-title word (`page.search_for("JIRM")`) works far better than a 2-3 letter row-code prefix like `"KB"` or `"AN"`, which matches dozens of false positives elsewhere on the page.
2. Expect most such searches to fail outright on this corpus. Backfilling one file's catalogue sections found a clean, unique hit for only a couple of the section-title searches attempted (`JIRM`, `BAMIYAN`) — this corpus's embedded PDF text layer is unreliable even for printed English words (see Known Limits), so most rects had to come from row-level anchors (e.g. `"KS 1"`, `"W 1"`) or from interpolating between two confirmed neighbors' positions.
3. **Render the resulting clip and look at it before trusting it.** Interpolated estimates can be wrong in a way that isn't a rounding error: on `IS_005`, two interpolated rects (`BAMIYAN`, `GHARJISTAN`) landed 90-190pt off and rendered the *wrong section's content entirely* (the unrelated distribution table) rather than just cropping tight. A rect that hasn't been rendered and checked is a guess, not a coordinate.

## Known limits

- **A clean screen is weaker evidence than it looks.** `RAW` sees codepoints, and `LATIN` and `CARET` see one printed shape each — a noisy run, or a caret cluster, with a gloss beside it. None of them sees a legend `pdfmd` dropped entirely, a plate whose labels OCR'd as plausible English, or a Latin-rendered legend with no `Obv.`/`Rev.` or gloss anywhere near it. `ONS_158` is the standing warning: it screened clean, twice, with work in it. The token-and-gloss sweep above is the cheapest way to go past the screens; run it before calling a file done. `INLINE` and `SCRIPT` narrow this gap without closing it — `ONS_171` screened 0 `LATIN` / 0 `CARET` with eight legends in it, and the one they still both miss is a single garble token in a paragraph where the second encoding also read the script as English.
- **`check-markers` and `locate` both misread a legend that sits in a paragraph spanning a page break** — `check-markers` now reports this shape as `DISPUTED` rather than asking for a repair, because the boundary catches it, but `locate` has no second witness and still gets it wrong. Both rank pages by the words *around* the candidate, so when the legend sits in a paragraph that spans a page break, they score the page the paragraph *starts* on. `ONS_171`'s four page-72 legends are the worked case: `locate` ranked page 71 first for md line 2700, the file's own `page-start` marker reads `page=72 line=+1` (i.e. the next line), and `check-markers` reports `OFF-BY-1 ... page 72 scored 5, best page 71 scored 16` for the markers written there. All of it is wrong. Page 71 holds no Arabic at all and its text layer ends mid-sentence at "the standard of fineness of"; page 72's holds `given as`, `defined as`, `amiri` and `Ishankhanov`. Only the render settled it. Two cheap checks before believing either tool on one of these: read the two pages' text layers for a phrase that brackets the legend (`page.get_text()`, no render needed), and look at the `rect=` the read gives you — a y of 60 or 92 points is the *top* of a page, which is where a continued paragraph's legend lives. The same report's other two complaints were score noise, `page 72 scored 1, best page 32 scored 2`; the skill already says to check the runner-up when the top score looks weak, and 1-against-2 is as weak as it gets.
- **A `script-*` marker for a script in `RAW_BLOCKS` must sit where the script is.** Inline, it resolves
  its own line; on a line of its own, the previous content line. Before #294 this was slack for Greek,
  Kharoshthi and Tibetan — no finding was raised for them, so a marker placed a block below the legend
  resolved nothing and cost nothing — and this page used to say so. It is now load-bearing, and `ONS_169`
  paid for the correction: six readings that were right, verified and marked still screened as fresh
  `RAW` findings because their markers sat one block too low. Keeping the printed paragraph intact is
  still right; append the marker to the legend's own line to do it.
- **cspell needs both `@cspell/dict-ar` and `@cspell/dict-fa-ir` installed globally, and both wired into `cspell.config.yaml`'s `import:` and `dictionaries:` lists, to clear a correct transcription.** This corpus's legends are Mughal-era Perso-Arabic, not Modern Standard Arabic: `ar` alone recognized `عالم` but not `غازی`/`مبارک`/`اکبر` (Persian KEHEH `ک` and FARSI YEH `ی` letterforms instead of Arabic `ك`/`ي`) or `بادشاه` (a Persian word, absent from any Arabic dictionary regardless of letterform). Adding `fa-ir` closed the letterform gap; `بادشاه` itself still needed adding to `islamic-numismatics.txt` as corpus vocabulary, same as any other recurring proper term. Devanagari and CJK are not meaningfully spellcheckable by cspell at all — don't expect a dictionary fix there.
- **A render cannot show more than the scan holds, and a few files hold very
  little.** The page raster's own resolution is the ceiling: where a 599x840pt
  page carries a 599x840px image the scan is **72 dpi**, so `render --dpi 900`
  on that file returns an interpolated blur while the Latin beside it stays
  sharp -- that Latin is the embedded OCR font layer, not the scan. The scans
  here vary by a factor of four or more, and a handful sit at or below 100 dpi;
  `render` prints each file's own figure (`scan 150 dpi`), so there is nothing
  to remember and no list here to go stale. On a file that low, extract the
  raster once (`pdfimages -f N -l N -png`) and upscale the line region rather
  than asking `render` for a DPI the page cannot supply. Resolution does not
  predict how bad a file's punctuation is, though -- some of the
  lowest-resolution scans have better text layers than scans at twice the
  resolution.
- **Crop; don't scale. `--dpi` is mostly not the lever it looks like.** An
  image is downscaled to about 1.15 megapixels (longest edge 1568) before it
  is charged for, at roughly `pixels / 750` tokens, so cost tracks *pixel
  count up to that cap*, not the DPI asked for. Two consequences, and neither
  is the intuitive one:
  - **A full page saturates the cap far below its own resolution.** A
    593x840pt page caps at ~109 dpi, so rendering it at 150, 240 or 900
    returns an identical 900x1276 view at an identical ~1530 tokens. On
    a 150 dpi scan that means *every* full-page render shows less
    than the scan holds, and a bigger `--dpi` cannot fix it. Only `--clip` can.
  - **A tight crop sits under the cap, so there DPI does drive cost** -- and
    over-rendering one pays full price for interpolation. A 270x160pt crop of
    that scan costs 249 tokens at 150 dpi and 1533 at 450: six times the
    price, for blur. A thin strip is worse: 55 tokens at 300 dpi against 268
    at 900.

  So **stop at about 2x native**. Some upscale earns its keep -- a vision
  encoder's patch grid is fixed, so 8px glyphs read better at 16px even
  though no information is added -- but 3-6x is spending tokens on
  interpolation. `render` now does this for you: with no `--dpi` it picks
  ~2x native capped at the saturation point, prints what the render is really
  worth (`898x1271 | ~1522 tok | scan 150 dpi`), and tells you when an
  explicit `--dpi` will not pay off. `.claude/skills/shared/render_budget.py`
  holds the arithmetic.
- **`locate`'s page ranking degrades with the surrounding text's own OCR quality.** If the words immediately around a candidate are themselves garbled, there may be too few distinctive tokens to rank pages confidently — widen `--window`, or fall back to manually searching the PDF for a phrase you can read cleanly.
- **The embedded PDF text layer (what `page.search_for()`/`page.get_text()` read) is a separate, generally worse OCR pass than the one that produced the `.md` file**, and this applies to English words too, not just foreign script — searching one file's pages for a dozen-odd printed section-title words found a clean match for only two of them. Don't expect `search_for()` on an exact phrase to succeed; if it fails, that's the corpus, not a typo in your query.
- **Corroboration is not always available for body text.** Many legends in this corpus have no adjacent transliteration (unlike the `IS_004` Section I/IV cases, which happened to). That's the normal `script-guess` case, not a reason to defer — see Hard constraints. Reserve `script-deferred` for body text that doesn't support a plausible reading, or for content that isn't body text at all (a plate of drawings — see the layout test in Hard constraints, which comes first and is not about corroboration).
- **`spellcheck` pass/fail is weak evidence, not a verdict.** It only tells you whether the guessed words are already-known vocabulary in the corpus's dictionaries — a real word used in the wrong place still passes, and correct-but-rare corpus vocabulary can still fail. Treat it as one more data point for whoever reviews a `script-guess` later, not as a promotion path to `script-ok` on its own.
- **Mirrored/reversed text** (several existing `<!-- OCR: ... mirrored ... -->` comments describe sideways-printed or right-to-left-flipped page content) is a layout problem as much as a script problem; render the page and check whether flipping the clip horizontally before reading it helps, rather than trying to read it as printed.
