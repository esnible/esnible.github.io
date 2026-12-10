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
- **`RAW`** — a run of Arabic, Hebrew, Devanagari, or CJK codepoints sitting outside any HTML comment, i.e. undocumented garble nobody has flagged yet (the `IS_004` line-92 case before it was fixed).
- **`LATIN`** — a legend `pdfmd` read as Latin letters rather than as script, so no codepoint test can see it. A lead, not a verdict: see below.
- **`CARET`** — a legend `pdfmd` read as a heap of carets, which `LATIN`'s consecutive-run test is blind to. Also a lead: see below.
- **`INLINE`** — the same again, but printed *inside* a paragraph rather than on a line of its own, which defeats `LATIN` and `CARET` together because both measure the whole line. A lead: see below.
- **`GREEK`** — Greek capitals `pdfmd` read as their *Latin lookalikes*, which every other verdict misses at once because the result is pronounceable and reads as clean English. A lead: see below.
- **`SCRIPT`** — a span where a second OCR of the same PDF kept the script and we did not. The only one of the seven whose evidence is not in our own Markdown, and so the only one that reports nothing at all on a file with no second encoding — where `rows --only SCRIPT` exits 2 rather than 0, saying it never looked. Also a lead: see below.

A run under 2 characters is not reported — a single stray glyph in English prose is `fix-ocr`'s "delete as noise" case, not a transcription job.

Exit status is `0` only when nothing is outstanding, so it scripts over the corpus the same way `detect-missing-tables screen` does. Pass `--no-raw` to judge only the comment backlog, and `--no-latin`, `--no-caret`, `--no-inline`, `--no-greek` or `--no-script` to drop a class of lead.

`rows` emits four populations as `shared/crop_sheets.py` rows, one per `--only`: the screen's own worklist (`LEGENDS` = `RAW` + `COMMENT` + `UNCHECKED`) and the three span leads (`INLINE`, `GREEK`, `SCRIPT`). Bare, it emits the `INLINE`/`SCRIPT` pair, which is what a crop sheet is usually built from — `GREEK` is out of that default because a lookalike legend needs the page read and not a word crop. `LATIN` and `CARET` stay out of all of them: both have had their passes, and neither is in the exit status.

**`--only LEGENDS` / `INLINE` / `GREEK` / `SCRIPT`, and why `survey.py` always passes one.** `LEGENDS` is the screen's own worklist — `RAW`, `COMMENT` and `UNCHECKED`, the three verdicts in its exit status. It was left out of the table for as long as the exit status was taken for enough, which it is not: one boolean per file says *whether* a file has script work and never *how much*, while the table is what a pass sorts to pick the file. The case that settled it was a file whose four table rows between them showed fewer findings than this screen reported raw runs on that file alone, while the table's own footer told the reader to do script work next. It is the `sections` row again (#299), and cheap for the same reason: no render, no second encoding, and fast enough to run over the whole corpus. Findings a marker has already answered come back as `excepted` rather than vanishing, on the two heading screens' model. The other two verdicts have different oracles. `INLINE` reads our own Markdown, so it can be asked of any file; `SCRIPT` needs `$ONS_SECOND_DIR/<stem>/<stem>.ou.md`, which a minority of files have. Asked together, this command answers a file with no second encoding with the `INLINE` count alone and no way to say that half the question went unasked — a partial count dressed as a total, which is #300's shape. `GREEK` reads our Markdown too, so it is `INLINE`-shaped and never exits 2. So the table carries **four rows**, `legends`, `inline`, `greek` and `script`, each run with `--only`: `--only SCRIPT` exits 2 ("could not reach my inputs") where there is no second encoding, while `--only INLINE` still answers. It matters by more than tidiness — real `INLINE` findings sit in files that have no second encoding to be had, concentrated in a handful of them, and folding exit 2 into the joint command would have taken those from half-counted to uncounted. `survey.py show --unmeasured` sizes it.

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py rows ONS_171
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py rows ONS_171 --only INLINE
```

### `LATIN` — the legends a codepoint test cannot see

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
`script-deferred` under the layout test below.

### `CARET` — the legends `LATIN`'s run test is too strict for

`LATIN` needs four *consecutive* noise tokens, and a Latin-read legend does not
reliably give it four. `ONS_159` line 442 is the case that forced this:

```
Taraz AH 45x ... Obverse in the field AJ Ay;, *^/o^^j* AUI/ÜI AJI ^/j
```

`AJ` and `AJI` read as ordinary words, and `AUI/ÜI` carries a Latin-Extended
`Ü` that counts as `clean`, so the run breaks twice. The line screened clean
with an Arabic legend sitting in it, beside the plainest possible gloss.

What it does have is carets in a heap, and that is a shape worth testing on its
own. Over the corpus's carets, nearest-neighbour distance is sharply bimodal:

| share | nearest other caret |
|:--- |:--- |
| about half | within 9 characters |
| a third | 100+ characters away |
| the remainder | everything in between |

The two humps are two different defects, which is why **a naked caret on its
own is not evidence of script**. One file's carets were resolved one by
one off the page: around half were superscript footnote digits, `<sup>` markers,
lost letters or a question mark, and only the rest were Arabic. Isolated carets belong to
`fix-ocr/scripts/detect_marker_noise.py`, which reports every one of them —
caret, guillemet and the rest of its `traces.tsv` — wherever it sits, and
classifies it `MARKER`, `GLYPH` or `LOOSE` by position.

So `CARET` requires a *cluster* — `CARET_MIN` (3) carets with no more than
`CARET_GAP` (25) characters between neighbours — plus the same gloss window
`LATIN` uses, and it never reports a line `RAW` or `LATIN` already has. The gap
sits in the dead zone between the humps, so it is not a tuned number: 15, 25
and 40 all land in much the same place.

That gives more findings than `LATIN`, in more files, and a hand-checked
sample is cleaner still — nearly all of it genuinely foreign script
(Arabic and Persian mostly, plus Kharoshthi, Telugu and Georgian). The misses
are footnote-reference runs in a bibliography or a catalogue — `^^^Hamidi
1995a`, `*^'^^'^^^* 108 180 Ref: BM` — which is the `detect_marker_noise`
class again, reaching the gloss window by accident.

Unlike a `LATIN` line, which is noise end to end, a caret cluster is often a
short burst a long way into a paragraph of ordinary English, so the snippet is
centred on the cluster rather than taken from the start of the line.

**Recall is deliberately short of the caret population.** Clusters exist that
this verdict does not report: a few are already `RAW` or `LATIN`, and the gloss
window drops around half of the rest. Those are not all clean — a good number
sit on a line `pdfmd` turned into an ATX heading or a flattened figure row
(`# U 4 j \> i V »JAJ 5 I ^ t j^UjAliail ^^J^JPAII jxal`), where the structural
pass comes first and `restructure-flattened-md` owns it; the others are prose
with no gloss in reach, and a cluster with no gloss is the shape that lands as
`script-guess` rather than `script-ok`. `CARET` keeps the corroborable ones for the same
reason `LATIN` does.

### `INLINE` — the legends that are not on a line of their own

`LATIN` and `CARET` both measure *the line*. That is a reasonable thing to
measure when the legend is printed on a line by itself, which is how
`ONS_158` line 199 and `ONS_159` line 442 — the two cases that produced those
tests — are set. It is the wrong denominator entirely when the legend is
printed mid-paragraph, and then both tests fail together and not narrowly.
`ONS_171` **carried eight such legends and screened 0 `LATIN`, 0 `CARET`** --
the numbers below are that file as it stood before this verdict existed; it
has since been worked and screens clean at exit 0, so re-running the screen
will not reproduce them:

| md line | tokens | noise | longest run | density | caret cluster |
|---|---|---|---|---|---|
| 320 | 102 | 4 | 2 | 0.039 | 0 |
| 1967 | 157 | 11 | 4 | 0.071 | 2 |
| 2700 | 90 | 7 | 2 | 0.080 | 1 |
| 2705 | 72 | 6 | 3 | 0.083 | 1 |
| 2715 | 37 | 4 | 2 | 0.111 | 2 |
| 2723 | 179 | 10 | 2 | 0.056 | 2 |

`LATIN_MIN_DENSITY` is 0.15 and `LATIN_MIN_RUN` is 4; `CARET_MIN` is 3.

Line 1967 is the row to read twice, because it shows that **lowering the
thresholds is not the fix.** Its longest run does reach 4 and its cluster does
hold 2 carets, and neither number comes from the legend: its "noise" tokens
are `Ghazi"`, `"May`, `"Amir`, `(JL`. `LATIN_WORD_RE` admits one *trailing*
mark but no leading quote or paren, so ordinary English counts as noise and
the density ratio is noise measured against noise. Relaxing it would surface
the lines with the most punctuated English in them, not these six.

So `INLINE` scores a **span**, and scores it on the characters inside a token
rather than on how pronounceable the token is. Four anchor kinds, each a thing
an English word cannot hold:

| kind | what it is | ONS_171 |
|---|---|---|
| `WELD` | a caret or backslash welded to letters | `^jJa`, `p^j`, `sj-^` |
| `DEBRIS` | typographic wreckage with no word in it | `»•>` |
| `STROKE` | ≥2 letters, all from `jJlLiI1`, no vowel | `JL`, `JJ` |
| `CASE` | a mid-token capital `J` or `L` | `UJa`, `jLuia`, `laJa`, `oLiak` |

Two anchors within `INLINE_GAP` (60) characters are a span; one is not, and
that requirement is doing most of the work. Lone anchors outnumber the spans by
an order of magnitude — mostly `WELD`, then `CASE`, `DEBRIS`, `STROKE` — and a
lone `WELD` is mostly a footnote caret or a lost
diacritic, which is `detect_marker_noise.py`'s singleton case and the same
division of labour `CARET_MIN` already makes. There is **no gloss window**, unlike `LATIN`
and `CARET`: `ONS_171` line 320 has no `Obv.`, no `legend` and no `(= `
anywhere near it and is the clearest span in the file.

For the current size of this verdict against the other two, run `screen` over
the corpus and read its three counts; `LATIN` and `CARET` are in no table row,
and a count written here would only be the day it was measured. It is noisier
than either: a substantial minority of a sample is not foreign script at all,
and that remainder is other structural damage that the verdict describes wrongly but still points a
reader at — a flattened figure of dot patterns (`ooo – ••• – ooo`), a
letter-spaced advertisement (`K Ā RB Ā LL Ā TEA`), dead-cmap mojibake, and the
deliberate mid-word capitals of a Brahmi transliteration
(`RaJiio MaHaKSatrapasa`), which is real printed text. `ONS_171` line 1042 is
the clean example of that last kind — `HaLeD or BaLaD or BiLudd` is the
article discussing an ambiguous reading, and it retires with a marker rather
than a rule change.

`INLINE` also runs on lines `LATIN` and `CARET` skip for carrying an HTML
comment. A figure marker's prose reads as noise to a whole-line test, which is
why they skip it; but a paragraph with a `<!-- page-start -->` at the end is
still a paragraph, and two of `ONS_171`'s legends are in one. Blanking the
comment is enough here, because the test scores a span and not the line.

**`INLINE` honours `fix-ocr`'s `glyph-ok`, and is the only verdict here that
reads another skill's marker.** That follows from what the anchors are: three
of the four are also shapes `detect_confused_glyphs.py` reports, so a `fix-ocr`
pass that already took those tokens to the scan has already answered this
screen's question. `ONS_171` line 1042 is the worked case — `HaLeD or BaLaD or
BiLudd` is three `CASE` anchors in eleven characters, and an earlier pass had
established on the page that the article really does set the initial of each
consonant it is reading off the die as a capital. The tokens are dropped
*before* the run is built, not after, so a **partly** settled legend still
reports: `glyph-ok` is a claim about tokens, not about lines. Retiring a span
this way needs no `script-ok` beside it, and double-marking it would be worse
than leaving it — two markers saying the same thing, each of which a later pass
has to re-derive.

It retires barely any spans corpus-wide today, so this is not a recall
story. Its value is forward: `glyph-ok` is the marker a `fix-ocr` pass
writes whenever it settles one of these shapes on the scan, and without this
every such settlement would come back as an `INLINE` lead on the next run.
`ONS_171` is the file that made it visible because it has had the most
`fix-ocr` passes.

#### Three exclusions, each of them somebody else's property

Getting from the raw span population to a usable number took three, and not
one of them is a tuned threshold:

| excluded | why | cost |
|---|---|---|
| kramdown's own escapes — `\[Nakhshab … Ages\]` | a bibliography translation; the backslash is our markup, not damage | the bulk of the raw population |
| LaTeX macros — `\Lambda`, `\Sigma` | a Greek legend from a different pipeline: a different defect with a different remedy | a large block of the remainder |
| a mid-token capital `T`, `I` or `Q` — `Mu'ayTd`, `FarwardTn`, `'AlT` | a macron read as a capital: `detect_confused_glyphs.py`'s `DIACRITIC` label, which it reports in the thousands | restricts `CASE` to `J`/`L` |

That last one is worth stating as a rule, because the overlap it leaves behind
is deliberate. `detect_confused_glyphs.py` already reports `jLuia`, `jLiia`,
`laJa`, `oLiak` and `jJa`, one token at a time; `detect_marker_noise.py`
already reports most of the lines in the worked file above, as carets. **The evidence was
never missing. It was filed under the wrong defect**, where the owning skill
fixes letters and cannot transcribe a legend. A cluster of those tokens in one
span is not several damaged words — it is one legend, and it changes owner.
That is the whole content of this verdict, and it is `docs/skill-list.md`'s
blindness pattern running the other way: not a screen going blind, but a
screen seeing and misrouting.

### `SCRIPT` — asking a second OCR of the same pixels

The other five verdicts read our own Markdown, and three of them are trying to
recognise script from the shape of the Latin letters `pdfmd` left where it was.
For the files that have one there is a better oracle: a second OCR at
`$ONS_SECOND_DIR/<stem>/<stem>.ou.md` (default `~/personal/ocr-junk`), the same
file `detect_lost_boundaries.py` and `detect_word_disagreements.py` align
against. Those two disagree about whether to trust it about *words*. This one
asks it about neither words nor letters, only about **script**: align the two,
and report where it has foreign codepoints and we have none.

`ONS_171`'s second encoding keeps the Arabic — as `$ \underline{\text{...}} $`,
LaTeX-wrapped and itself garbled — at six of the eight spans, including line
2705, which `INLINE` cannot see because `\\r\\` is indistinguishable from an
escape. **It is not a complete answer either**, and the two it misses say why:
the second encoding read line 1967's legend as the transliteration `(al-hahi)`
and line 2723's as the English word `said`. Both passes can read a script as
Latin, and when they both do there is no codepoint anywhere to find. `INLINE`
catches 1967; nothing catches 2723, a one-token legend with no second anchor
near it. Together the two verdicts see **all but one of its spans and all but one of
its lines**; `detect_marker_noise.py` has the remaining span, filed as a caret.

Three things about reading its output:

- **The cap that matters is on their side.** The run sits between two of their
  words, and `SCRIPT_MAX_GAP` (12) bounds how far apart the bracketing matches
  may be. Our side gets a loose cap (`SCRIPT_MAX_SPAN`, 800 characters) and no
  more: where they print eight Arabic words we print six Latin ones *and* six
  transliterations of them, so `ONS_171` line 320's span is 566 characters wide
  and entirely genuine. A tight cap there rejected all 26 of the file's runs.
- **The reported line is chosen, not computed.** A wide span covers several of
  our lines, and the bracketing word is often the last word of the sentence
  *before* the legend. The screen reports the first line of the span holding an
  `INLINE` anchor, and falls back to the span's start when there is none.
- **A substantial minority of findings land on a line with no `INLINE` anchor
  at all**, and that bucket is a mix. Some are the real prize — `ONS_168`'s catalogue of
  `Tongha (liüia)`, `Tonga (Kih)`, `Tonga (lili)` is garble `INLINE`'s alphabet
  cannot describe, since `liüia` carries a Latin-Extended `ü` and `Kih` has a
  vowel. Others are a legend `pdfmd` dropped outright, where our span is clean
  English and there is nothing on the page-side of the Markdown to anchor to.
  Both want the render; neither is a defect in the span.

Findings land across the files that have a second encoding, a few each, out of
the raw candidates left after the other five verdicts' precedence takes its
share.

Reading the Markdown is not enough to settle a `SCRIPT` finding, because the
second encoding's Arabic is garbled too — `مک` repeated six times where the
page has a fraction. It is a lead like the other three, not a verdict.

### Two block sets, and what one list cost

`detect_script_garble.py` carries two codepoint constants, not one:

```python
RAW_BLOCKS    = {Arabic, Hebrew, Devanagari, CJK, Greek, Kharoshthi, Tibetan}
SCRIPT_BLOCKS = {**RAW_BLOCKS, Cyrillic}
RAW_RE     = ...   # what `RAW` presumes against -- our own text, no second opinion
FOREIGN_RE = ...   # what `SCRIPT` compares across, and what suppresses a span
```

Until #294 one list of four scripts stood behind both verdicts, and `ONS_169`
is what showed the price. That file screened **exit 0, "nothing
outstanding"**, with 25 legends in it across seven pages: two Arabic, one
Kharoshthi, and **twenty Greek**. A grep found the Greek; no verdict did.

The reason is worth stating exactly, because it is a different mechanism from
the rest of this page. `pdfmd` reads Greek capitals as Latin lookalikes —
Λ→A, Σ→Z/I/S, Ω→n/fi/Q, Φ→O, Δ→A, Π→n — and the result is *pronounceable*.
`MENANAPOY` is ΜΕΝΑΝΔΡΟΥ, `ANTIOXOY` is ΑΝΤΙΟΧΟΥ, `HAIOKAEOYI` is
ΗΛΙΟΚΛΕΟΥΣ. Every other blindness on this page is a screen missing a *shape*;
this is damage that leaves a shape indistinguishable from clean English. It
has no codepoint for `RAW`, no caret for `CARET`, a noise density of zero for
`LATIN`, and none of `INLINE`'s four anchors.

#### Why the one list could not simply be widened

The two verdicts' economics are opposite, which is what made "should we add
Greek" unanswerable while they shared a constant:

- **`RAW` presumes.** Any run of a listed script in our own text is garble
  until a marker says otherwise. A script this corpus letters on coins
  belongs there; one it only quotes in a bibliography does not, because then
  the presumption is wrong every time.
- **`SCRIPT` compares.** It fires only where the second encoding has script
  and we have none, so script we carry correctly is script on both sides and
  is dropped by the "we kept it too" test. Width is close to free.

Cyrillic is the pair that proves it, and the reason the split exists rather
than a wider list. Every sample in our own text is Russian bibliography, which
in `RAW` would be pure noise — but one file's second encoding holds a hundred-odd
Cyrillic runs against our none, an entire Russian bibliography we dropped, so
in `SCRIPT` it earns its place. No single list holds both answers.

#### Where each script landed

No size is written for any of these; to size a script's presence in the corpus
today, grep its block in `jons/` and in `$ONS_SECOND_DIR`.

| script | `RAW` | `SCRIPT` | why |
|---|:-:|:-:|---|
| Arabic, Hebrew, Devanagari, CJK | ✓ | ✓ | unchanged |
| Greek + Greek Extended | ✓ | ✓ | the lookalike defect of #294; coin legends throughout |
| Kharoshthi | ✓ | ✓ | free |
| Tibetan | ✓ | ✓ | free |
| Cyrillic + Supplement | — | ✓ | bibliography in our text, dropped bibliography in theirs |
| Georgian | — | — | genuinely a legend script here (an Asomtavruli table), but not one of the files holding it has a second encoding, so `SCRIPT` gains nothing today while `RAW` would cost a whole bibliography's worth of findings. Revisit when one gets a `.ou.md` |

"Wide" was measured rather than argued. Putting Georgian, Myanmar, Tamil,
Telugu, Kannada, Thai, Kana and Hangul into `SCRIPT_BLOCKS` as well — eight
scripts, every one of them measured as present in one encoding or the other —
moves `SCRIPT` by a handful of findings in two files, and nothing else by
anything. Georgian contributes none of them, which is the inventory's
claim confirmed: no Georgian file has a second encoding to disagree with.
What the handful is made of is a few Tamil characters and some Hangul, and
Hangul in a newsletter of this period is the second OCR's own noise
rather than anything the page printed. So the wide set is wide on principle
and short in practice: a script goes in when something will ask it a
question, and a block that no encoding holds is not free, it is just quiet.

#### What it moved, and the two surprises

The split raised `RAW` by the Greek backlog it was designed to let us accept,
raised `SCRIPT` by rather less, moved `CARET` and `INLINE` not at all — and
moved `LATIN` *down*. Current sizes are in `docs/screens.tsv`; what is worth
keeping here is the two effects that were not the point of the change.

**`LATIN` fell, which was not the point of the change.** `_latin_token_kind`
consults the wide set to decide a token is *not* Latin gibberish, and Greek
was not in any set, so a short Greek token — `Ζιρος`, five letters — fell
through to the length test at the bottom and counted as **noise**. A
correctly transcribed Greek legend was pushing its own line towards a `LATIN`
finding. That is the whole of the fall.

**`SCRIPT` gained less than the inventory promised, and that is the screen
working.** The second encodings hold several times more Greek runs where we
hold none than the change produced findings. The difference is every suppression in
`script_candidates`: one finding per *line* rather than per run, spans the two
encodings do not bracket on agreed words, spans wider than `SCRIPT_MAX_SPAN`,
and lines a Markdown-side verdict already owns. What is left is what survives
all of it. Count runs to size a defect; count findings to size a worklist.

**Not one of the new `RAW` findings is raised by Cyrillic, which is the
split's whole claim.** Attributing every newly-visible `RAW` finding to the
script in it: almost all Greek, a couple of Tibetan, and a couple on a line
that holds both Greek and Cyrillic and is raised by the Greek. Zero from a
Cyrillic run, in a corpus holding thousands of them. That is the test to
re-run if either set is ever touched again.

#### The marker-placement rule this reverses

Known Limits used to say that because no finding is ever raised for an
unlisted script, a `script-*` marker for one did not have to sit on the
script's own line to make a screen resolve — "put it after the paragraph and
keep the printed paragraph intact". **That is now wrong for Greek, Kharoshthi
and Tibetan,** and `ONS_169` is where it showed. The file had been worked
clean in #297 with its markers written one block below the legends they
documented, and the split raised fresh `RAW` findings on readings that
were already correct and already verified. All but one were repaired by moving
the marker inline onto the legend's own line; the exception, `ΒΑΣΙΛΕΩΣ /
ΕΥΘΥΔΗΜΟΥ`, had been transcribed in that pass with no marker at
all, and needed its page opened again to record evidence for a reading nobody
disputed.

A marker resolves **the line it sits on** when it is inline, and the previous
content line when it is on a line of its own. For any script in `RAW_BLOCKS`
that is load-bearing: put the marker where the script is.

#### What the backlog actually looks like

The new `RAW` backlog is the cost the split was designed to let us accept, not
a list of errors. The representative file took a file's worth of new findings,
every one of them **correctly encoded Greek** — `Ολυμποι`, the heading
`ΔΗΜΟΓΕΡΟΝΤΙΑ ΤΟΥ ΧΩΡΙΟΥ ΖΙΡΟΣ`, a Greek-language bibliography entry. `RAW` is
a backlog and not a gate, so this blocks nothing, but retiring a file's worth of correct
Greek one `script-ok` at a time is a poor use of the marker. Whether a
whole-file verdict belongs in `docs/exceptions.tsv` instead is still open —
but the obstacle named here is gone: `RAW` now has a `screens.tsv` row, as
part of `legends`, so the `excepted` column can hold the answer when there is
one, and already holds a large number of them from in-file markers.

#### A third defect class, which neither test can reach

Counting tokens that mix the two alphabets turns up a population of mixed
Latin+Greek tokens comparable in size to the pure-Greek one — `IΛEWC`,
`ATTAMBHΛOV`, `TMΘ`, `δNI`. A
run-based test fragments on those. Worse, **mixed is not automatically
wrong**: one page prints `BACIΛ` with a Latin B, A, C and I and a
Greek lambda, deliberately, because the article is transcribing the coin's
lunate letterforms and keeps that distinct from the expanded Greek word
Βασιλεωσ two lines later. Partially-converted Greek and correct
lunate-capital typesetting are the same shape, so nothing short of the page
separates them — the `ONS_158` lesson once more.

Greek that *neither* encoding kept, still standing as its Latin lookalikes,
is the other thing neither set reaches. That is the `GREEK` verdict below —
#294 part 2.

### `GREEK` — the legends that read as clean English

Both block sets above are codepoint sets, so both need *somebody's* encoding
to have kept the Greek. In a file with no `<stem>.ou.md` — most of the
corpus — nobody did.
`pdfmd` reads Greek capitals as their Latin lookalikes — A for Λ and Δ, Z/I/S
for Σ, n/fi/Q for Ω, O for Φ, n for Π — and the result is **pronounceable**:
`MENANAPOY` is ΜΕΝΑΝΔΡΟΥ, `ANTIOXOY` is ΑΝΤΙΟΧΟΥ, `HAIOKAEOYI` is
ΗΛΙΟΚΛΕΟΥΣ.

That is a different mechanism from every other blindness on this page. The
others are a screen missing a *shape*. This is damage whose shape is
indistinguishable from clean English, and it gets past all six verdicts at
once, each for its own reason:

| verdict | why it misses |
|---|---|
| `RAW`, `SCRIPT` | no foreign codepoints on our side at all |
| `LATIN` | noise density 0 — the tokens are pronounceable |
| `CARET` | no carets |
| `INLINE` | none of the four anchors: no weld, no debris, no vowel-less stroke run, no mid-token `J`/`L` |
| `COMMENT` | nobody ever flagged it |

The signal is the one the hand-grep in #294 used: a token
of four or more characters drawn **only** from `AEHIKMNOPTXYZ`, the Latin
capitals that double as Greek capital shapes. Naively that is unusable —
hundreds of lines across most of the corpus, most of them `KHAN`, `MINT`,
`TONY GOODWIN`, `ZENO`, `XXII` — so a token qualifies a line two ways, and the
two branches have to be measured apart, because their precision is not
remotely the same:

| branch | what it keys on | how it reads |
|---|---|---|
| `SUFFIX` — a token ending `-OY`/`-OC`/`-OZ`/`-HC` | the genitive -ΟΥ, the nominative -ΟΣ: morphology, not a threshold | nearly all genuine |
| `PAIR` — two such tokens within 60 characters, ungated | `MINT MINT`, `TYPE TYPE`, `NANA NANA`, `POONA POONA`, `ZENO ZENO` | mostly false, and unusable alone |
| `PAIR`, cspell-gated | both tokens unknown to `cspell.config.yaml` | the gate is what makes the branch worth having |

Every line the composite verdict newly raised was read — from the Markdown
line, not from the scan — and all but one are
legends of the shape this verdict is for: `BAZIAEQS ANHTOY / IKAYZIOY`,
`BAZIAEfiZ METAAOY / EYKPATIAOY`, `EN TOYTO NIKA`, `KOPPANOY`, `NIKH®OPOY`,
`MEEAAOZ MENANAPOY`, `AZZOY`. The exception is a **catalogue type code**
repeated on its line, four capitals that happen to come from the set. That is
the residual false-positive class to expect, and it retires the way any other
false positive does: a `script-ok` marker on the line, which is a verdict
about one site and so belongs in the file rather than in a table.

"New" is after precedence. The rest of the composite's lines are `RAW`'s since
part 1 — the half-converted `BAΣIΛEΩΣ ANTIOXOY` shape, where the Greek that survived
raises the line and the lookalikes beside it are the same legend.

#### Three exclusions, and the one that was measured and dropped

1. **Roman numerals.** `XXII`, `XIII`, `MPXXXXII` are drawn from this set by
   construction, and the corpus is full of plate and volume numbers.
2. **`cspell.config.yaml`, against `PAIR` only.** Requiring *both* tokens of
   a pair to be unknown to the corpus's own spelling config cuts `PAIR` by
   about two thirds; every one of the dropped lines that was read was a false
   positive. This is what #294's six-word hand stop-list became, on the same
   grounds `INLINE` gives for its three exclusions: a list the repo already
   maintains for another purpose beats six words chosen here.
3. **ATX headings.** A capitalised English title is drawn from this set as
   readily as a legend is, and a heading is `restore-headings`' property
   anyway.

**The gate is on `PAIR` and never on `SUFFIX`, because a spelling config can
be contaminated in exactly the direction that would blind this verdict.** A
dictionary is maintained by earlier passes of the skill that *fixes letters*,
and a legend that skill could not read is a plausible thing for it to have
added as vocabulary — so the lookalike token that most needs finding is also
the one most likely to have been written into the word lists. Measured here:
a handful of such entries, the commonest of them dozens of occurrences of one
legend.

Nearly all of them end in `-OY`, so an ungated `SUFFIX` keeps them whatever the
dictionary says; that is the whole reason the branches are gated differently
rather than together. Retiring the entries is `clean-dictionary`'s job and not
this one's — deleting the commonest raises a fresh `fix-ocr` finding at every
occurrence, so it is a worklist and not a cleanup. **A blanket delete is also
wrong**, because an article that discusses a blundered legend as letters prints the blundered
form on purpose. #305 is the inventory, with the three classes it splits
into.

A fourth exclusion #294 proposed is deliberately **not** here, and it is the
one the issue marked as unmeasured. Dropping a line whose alphabetic content
is mostly uppercase was meant to remove all-caps display text — a bold
capitalised title, or an English legend printed in capitals, neither of which
is a Greek legend however many set letters it holds.

Measured, at a 0.6 uppercase share it drops almost nothing in the whole
corpus, and half of what it does drop is a true positive: a pipe-table row
holding a legend the OCR converted by halves, Greek codepoints on one side of the cell and
lookalikes on the other. An all-caps *line* is a bad proxy for display text
when a table row of legends is also all-caps by nature.

So it is all cost and no benefit, because the two exclusions that cost nothing
already cover what it was aimed at: a capitalised title is an ATX heading, and
an English legend in capitals is made of words the spelling config knows, so
the cspell gate takes it. **The lesson is the one this page keeps relearning —
prefer an exclusion that names what something *is* over one that measures a
property it correlates with.**

#### The one verdict `SCRIPT` does not yield to

`SCRIPT`'s precedence rule is that a line any Markdown-side verdict already
owns is not a `SCRIPT` finding too, because what makes the second encoding
worth running is the lines no amount of staring at our own Latin can reach.
`GREEK` is the one Markdown-side verdict left out of that set, so some lines
are in both rows.

The rule was written when every verdict on our own text was weaker evidence
than the comparison — a guess about a shape, against a fact about two
encodings. `GREEK` makes the same claim as `SCRIPT` from one oracle where
`SCRIPT` has two, and the second oracle is what makes the reading recoverable
by alignment instead of by opening the page. Suppressing `SCRIPT` on the
strength of it would throw the better evidence away. A line in both rows is
better evidenced, not twice the work — the same deliberate overlap `INLINE`
keeps with `detect_confused_glyphs.py`. `GREEK` does still yield to `INLINE`
and `COMMENT`, where `INLINE` yields only to the three above it: `INLINE`'s
lines are visibly damaged and worth two labels, while `GREEK`'s whole
population is lines that read as clean English, so a second label on one only
inflates the count.

#### `GREEK_KNOWN` is a snapshot, and `stoplist` regenerates it

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py stoplist
```

One batched cspell call over the corpus's candidate tokens, printing the ones
it accepts, ready to paste over the constant; it says on stderr how many
would be added and dropped. Baked rather than live because cspell costs ~3s a
process and `survey.py` runs this screen once per file — live gating would add
that to every file in the corpus. A stale
snapshot is cheap and fails safe: a word deleted from the dictionaries later
stays in the list and keeps suppressing its `PAIR`, while `SUFFIX` — where
every contaminated entry found so far sits — never consults the list at all.

### The token-and-gloss sweep, for what both of them still miss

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
- **`INLINE` is a one-token legend's blind spot by construction.** `INLINE_MIN` is 2, because a lone `WELD` anchor is mostly a footnote caret and there are enough of them to swamp the screen. The worked file's `*^syxj^\*` is the price: one anchor, no neighbour, and the second encoding read that legend as the word `said`, so `SCRIPT` cannot reach it either. `detect_marker_noise.py` reports it as a `WRECK caret` — correctly, by its own lights, and to the skill that cannot fix it. There is no screen-side remedy here worth that many leads; the token-and-gloss sweep is the manual one.
- **`GREEK` cannot tell half-converted Greek from correct lunate typesetting, and neither can `RAW`.** Tokens that mix the two alphabets — `IΛEWC`, `ATTAMBHΛOV`, `TMΘ`, `δNI` — are a population comparable in size to the pure-Greek one. A run-based test fragments on those, and **mixed is not automatically wrong.** An article transcribing a coin's lunate letterforms prints `BACIΛ` with a Latin B, A, C and I and a Greek lambda on purpose, and keeps it distinct from the expanded Βασιλεωσ a line or two later; #294 records the worked case. Partially-converted Greek and correct lunate typesetting are the same shape, so nothing short of the page separates them — the lesson that a clean screen is weaker evidence than it looks, once more.
- **`SCRIPT` is only asked where there is a second encoding.** A minority of the corpus's files have a `<stem>.ou.md`, and `survey.py show --unmeasured` names the rest. Its `0` used to read two ways; it no longer does — `rows --only SCRIPT` exits **2** without one, so `survey.py` writes no `script` row for those files rather than a zero, and `survey.py show --unmeasured` names them. The `screen` header still prints `no second encoding` rather than `0 script span(s)`. Same convention as `boundaries` and `words` (#300).
- **`check-markers` and `locate` both misread a legend that sits in a paragraph spanning a page break** — `check-markers` now reports this shape as `DISPUTED` rather than asking for a repair, because the boundary catches it, but `locate` has no second witness and still gets it wrong. Both rank pages by the words *around* the candidate, so when the legend sits in a paragraph that spans a page break, they score the page the paragraph *starts* on. `ONS_171`'s four page-72 legends are the worked case: `locate` ranked page 71 first for md line 2700, the file's own `page-start` marker reads `page=72 line=+1` (i.e. the next line), and `check-markers` reports `OFF-BY-1 ... page 72 scored 5, best page 71 scored 16` for the markers written there. All of it is wrong. Page 71 holds no Arabic at all and its text layer ends mid-sentence at "the standard of fineness of"; page 72's holds `given as`, `defined as`, `amiri` and `Ishankhanov`. Only the render settled it. Two cheap checks before believing either tool on one of these: read the two pages' text layers for a phrase that brackets the legend (`page.get_text()`, no render needed), and look at the `rect=` the read gives you — a y of 60 or 92 points is the *top* of a page, which is where a continued paragraph's legend lives. The same report's other two complaints were score noise, `page 72 scored 1, best page 32 scored 2`; the skill already says to check the runner-up when the top score looks weak, and 1-against-2 is as weak as it gets.
- **The two block sets still leave Georgian, and every script in neither, out of reach.**
  `RAW_BLOCKS` holds Arabic, Hebrew, Devanagari, CJK, Greek, Kharoshthi and Tibetan; `SCRIPT_BLOCKS`
  adds Cyrillic. A Georgian legend is flagged by neither verdict, and so is any script that turns up in
  this corpus for the first time — see *Two block sets, and what one list cost* above for where each one
  landed and why. **Only Greek has a verdict that works without a codepoint anywhere**, and `GREEK` is
  it; a Georgian or Devanagari legend `pdfmd` read as Latin lookalikes is reachable by no screen here,
  because nothing analogous to `AEHIKMNOPTXYZ` and the genitive -ΟΥ exists for those alphabets. **It does not affect the marker tally:** `RESOLVED`, `GUESSED`, `UNCHECKED` and
  `DEFERRED` are counted from `marker_bucket` by scanning for the marker strings, with no reference to
  either regex, so a `script-ok` on a Georgian legend does count. What an unlisted script cannot do is be
  *found*; the limit is recall, not bookkeeping. `ONS_051`'s forged 7.5 skar is the worked case: the word
  below the lion, ཕྱོར against ཕྱོག, OCR'd as the Latin junk `BX`/`BF` — Tibetan is in both sets since
  #294, but cspell has no Tibetan dictionary either, so `spellcheck=pass` there means only that every
  word was ignored. This is the `ONS_158` lesson one level up — it is not only mojibake the screen
  misses, it is whole scripts.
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
