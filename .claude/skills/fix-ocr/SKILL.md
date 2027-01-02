---
name: fix-ocr
description: Find and correct OCR errors in a Markdown file from the `jons/` corpus (Oriental Numismatic Society publications — `IS_###` Information Sheets, `ONS_###` newsletters and journals, `OP_###` occasional papers, and a few bare-numbered files). The text is OCR'd from English-language PDFs that often contain rare Chinese, Islamic, or Indian numismatic terms and occasional stray Arabic glyphs. Covers letter-level garble, real-word confusions cspell cannot see, suspect glyphs (`¥` is usually `½`; `€` postdates most of the corpus), and passages pdfmd read mirrored so every word came out spelled backwards. Use when the user asks to clean up, proofread, or fix OCR in a `.md` file, or when a passage reads as unrecoverable noise and you want to know whether it is garbled or merely transformed.
---

# fix-ocr

You are correcting OCR errors in a Markdown file produced by `pdfmd --ocr auto --lang eng+ara` (see `scripts/build.sh`). The text is English numismatic content. Errors are mechanical OCR mistakes, not authorial typos — treat them as such.

## Hard constraints

These override every other instruction in this skill. If a fix would violate one of them, leave the text as-is.

- **Never remove or merge line breaks.** Preserve every line break exactly as OCR'd, including hard breaks that fall mid-sentence. Never join two lines, even when a sentence is split across them.
- **Never change capitalization from context; correct a letter's case only with the page image as evidence.** Do not capitalize sentence starts or proper nouns, and do not lowercase anything, on the strength of grammar, style, or what a name "should" look like — that is inventing, and stays forbidden. But case is as legible in a render as any other glyph, so a case fix rests on the same footing as `,`→`.` below: render the source page (same command as the punctuation bullet below), see which case is actually printed, and correct to it. Rendering is not part of this skill's default loop — reach for it only for a specific candidate. If you will not render, leave the case exactly as OCR'd and list it for the user.

  This matters because the OCR engine's English language model **normalises the typist's own forms into commoner ones**, and case is one of the things it normalises. Restoring the page means writing `Trans-oxine` where the OCR produced `Trans-Oxiana`, `Al Moravids` where it produced `Almoravids`, `Arab-sassanian` where it produced `Arab-Sassanian`. A case fix often travels with a letter fix in the same token; that is fine, provided the render is what decided both.
- **Never punctuate from context; add, change, or remove a mark only with the page image as evidence.** Do not touch punctuation on the strength of grammar, sentence flow, or what the sentence "needs" — inventing a mark the page does not show stays forbidden, and hallucinated sentence-ending periods are the exact failure this rule exists to stop. But a mark is as legible in a render as any other glyph. Once you have rendered the source page and seen the mark actually printed there, you may **insert** it (a dropped comma, the lost hyphen in `1-4`, the period in `B.C.`), **substitute** it (`.`↔`,`, `;`↔`:` — real glyph confusions, the shapes differ by a pixel or two), or **delete** it (a mark not on the page that is clearly OCR noise). From the render, each of these is a glyph fix like `rn`→`m`; from grammar or sentence flow alone it is inventing structure, and stays forbidden. Rendering is not part of this skill's default loop — reach for it only for a specific punctuation candidate (`python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py render <STEM> --page N [--clip x0 y0 x1 y1]`, then Read the path it prints — never a fixed name like `/tmp/p.png`, which parallel agents overwrite; `N` is the 0-based PDF page index, not the printed folio; `locate <STEM> --line N` ranks which page a line came from; write the four `--clip` numbers out literally — zsh does not word-split `$CLIP` into four arguments). If you will not render, leave the punctuation exactly as OCR'd and list it for the user. A punctuation fix may change a line's character count but must never change the number of lines — it is still an in-line edit.
- **Never delete a run of more than 12 consecutive characters.** A pure deletion — replacing text with nothing — may span at most 12 characters. To remove a longer run (OCR'd image digits, page-break garbage, a corrupted passage), you must substitute something in its place: a corrected reading, or an HTML comment such as `<!-- OCR: ... -->`. If you cannot supply a replacement, leave the run as-is and list it for the user.

Within these limits, still fix letter-level OCR garble: wrong letters, doubled or dropped letters, digit/letter swaps, and stray non-Latin glyphs. A digit/letter swap includes `5` standing for `ş` in `kuru5`; that is a letter-level reading the confusion matrix can propose, not a case or punctuation edit, and the corpus's own `kuruş` is the evidence. A diacritic the *typesetting* never printed is a different question: see `docs/ocr-conventions.md`, *Diacritics cut both ways*.

## Inputs

The user names a Markdown file, usually under `jons/`. If no path is given, ask once.

## Reading the scan without paying for it twice

Every image this skill asks for — a tile sheet, a crop sheet, a page render —
is read once and then rides along in the conversation for every turn that
follows. On a long file that compounding is the pass's largest cost: ONS_157
took thirty-six images, and most of them were still being carried at the end
of a job they had finished contributing to.

Two habits keep it down, and neither costs accuracy.

**Send the eye-work to a subagent.** Dispatch a worker with the sheet paths
and the question, and have it reply with a verdict list — tile ID, line, the
reading — rather than with the pictures. The images land in the worker's
context and are discarded with it, so a page costs what it costs once. Keep
the deciding here: the worker reports what the scan shows, this pass decides
what to write.

**Put the page's native dpi in the brief, and never ask for more than about
twice it.** The scans are images, so a page's own raster resolution is the
ceiling: rendering above it interpolates and resolves nothing, and on a tight
crop it is charged for at up to six times the price of the native read.
`shared/render_budget.py` computes both numbers — `native_dpi(page)` and
`suggest_dpi(page, clip)` — and `detect_script_garble.py render` already
takes that path when no `--dpi` is given. Call it before writing the brief;
`crop_sheets.py` defaults to `--dpi 300`, which is above native for much of
this corpus.

A brief that says "re-crop at high resolution" or names a number out of the
air invites a worker to upsample to 600 or 2400 dpi and report letter shapes
that the raster never held. **Ask for the dpi the module gives you, and ask
for integer nearest-neighbour enlargement** — the same rule the tiles below
follow, for the same reason. Some upscale genuinely helps, because a vision
encoder's patch grid is fixed and an 8px glyph reads better at 16px, but that
is perception, not evidence.

This matters beyond cost, because **a marker inherits whatever the brief
claimed.** ONS_159 is a 72dpi file, one pixel per point, where a letter is
four or five pixels across; a run of its `source-typo` markers recorded
readings "at 600dpi", including a stem count distinguishing one `l` from two,
which nothing in that raster can support. So: cite the scan's own dpi in a
marker, never the dpi you asked the renderer for, and when the reading rests
on something sturdier than letter shapes — printed ink extent measured
against neighbouring words, or the PDF's own independent text layer — say
that instead, because at these resolutions it is usually what actually
settled it.

**Stack the findings before looking.** `shared/crop_sheets.py` cuts five or
six findings onto one labelled sheet, and `garble_tiles.py` does the same for
disputed words. Reaching for a render per finding is the habit to break —
`detect_script_garble.py render` is for the one candidate a sheet could not
place, not for the first forty.

A whole-page render still beats a stack of crops when the question is about
the page rather than a word — which footnote number is printed, how a table
is ruled, whether a legend is type-set or drawn. Reach for it then, and for a
file-wide question read the page at half scale, which is legible for body
text at a quarter of the tokens.

## Workflow

1. **Read the target file** in full so you have the surrounding context for every change, and **snapshot it** (`cp <path> <scratchpad>/<STEM>.before.md`) — the Verification step compares against this snapshot, not against git, because an earlier pass (e.g. `restructure-flattened-md`) may have left the file with uncommitted changes.

2. **Run cspell** against the file using the project config. Use the positional output as your working list — it gives `line:col` for every occurrence, so you can jump straight to each one and you won't miss repeats:

   ```
   cspell --config cspell.config.yaml --no-progress "<path>"
   ```

   For the summary at the end, the deduplicated form is handy:

   ```
   cspell --config cspell.config.yaml --no-progress --no-summary --unique --words-only "<path>" | sort -u
   ```

   The project dictionaries (`dictionaries/{chinese,islamic,indian}-numismatics.txt`) already cover most legitimate terms, so anything that surfaces is either an OCR error or a numismatic term that should be dictionary-added. Occurrence count is a useful signal: a token that appears several times spelled identically is probably a legitimate term; a one-off is more likely garble.

   This same pass also surfaces `Forbidden word (<word>) fix: (<correction>)` hits from `cspell.config.yaml`'s `flagWords` list — real English words (so the ordinary dictionary pass can't catch them) that are nonetheless never the intended reading anywhere in this corpus, e.g. `modem` for `modern` (OCR's `rn`↔`m` confusion, applied to a real word). Apply the suggested fix directly; these have already been verified corpus-wide, so they don't need the per-occurrence judgment step 3 describes. See "Known real-word OCR confusions" below for how the list is maintained.

3. **Classify each unknown word** by re-reading the line it appears on:
   - **A proposal from the confusion matrix** — run
     `propose_confusions.py scan <STEM>` before reading the list. Where it
     names a unique corpus-attested candidate, the work is to accept or reject
     that reading, not to derive one; `Smimova` → `Smirnova` and `kuru5` →
     `kuruş` are the two populations. A case candidate still needs a render
     (Hard constraints), and the finding says so.
   - **OCR garble** — fix it via `Edit`. See "Common OCR error patterns" below.
   - **Legitimate numismatic term** — append to the appropriate dictionary (see "Dictionary updates").
   - **Proper noun the dictionaries don't cover** (modern scholar, place name, etc.) — also append to the closest-matching dictionary.
   - **Genuinely ambiguous** — leave it, and list it at the end for the user.

   **Before skipping a name or term as unverifiable, grep the file for a correctly-spelled variant.** A proper noun you can't confirm from outside knowledge can often be confirmed from inside the file: the same name spelled correctly elsewhere (OCR quality varies page to page) settles the question. Apply the common substitution patterns (`ri`↔`n`, `rn`↔`m`, etc.) to the suspect token and grep for the candidates — e.g., `Fredenc Soret` is confirmed garble when `Frederic Soret` appears two paragraphs later. Also check parallel constructions (sibling headings, list entries) for the intended reading — e.g., a heading `Collections between LOOO and 5 000` is confirmed as `1000` by the sibling headings `Collections with more than 10,000` and `Collections with less than 1,000` in the same file. This check is mandatory for every token headed for the "left alone" bucket that occurs more than once or names a person or place; only after it comes up empty may the token be skipped.

   **Rank that list before you read it.** `detect_rare_clusters.py scan <STEM>` scores each unknown by its rarest letter cluster against the corpus's own accepted vocabulary, which is the one test that separates damage from the undictionaried vocabulary filling most of a specialist corpus's unknown list (`Rcjoim` from `Peddabunkur`). It costs a tenth of a second on a warm profile and needs no PDF, so it belongs before step 3's read rather than after it — see *The unknown words whose letter clusters this corpus never produces* below. The ranking does not replace the read: a token it scores as ordinary can still be garble, which is why the rest of step 3 stands.

   Classify by the **article or paragraph the word appears in**, not the file as a whole. Single-topic files (most `IS_###` information sheets) have one subject throughout, but `ONS_###` newsletters mix Chinese, Islamic, and Indian articles in a single issue — a word from the Chinese-cash article and a word from the Mughal-mints article in the same file belong to different dictionaries. The surrounding article's subject is the signal; the file's numbering is not.

4. **Also scan for OCR errors cspell will NOT catch.** Spellcheck only flags non-words. Many OCR errors are real words used wrongly, or punctuation/whitespace glitches. Do a targeted re-read for the patterns in "Beyond spellcheck" below.

   Three of those classes have screens, and all three read the Markdown alone — no render, no PDF, milliseconds each. Run them before the re-read, because each is invisible to cspell *and* to the five rendering screens in `docs/screens.tsv`:

   ```
   python3 .claude/skills/fix-ocr/scripts/detect_dropped_punct.py scan "<path>"
   python3 .claude/skills/fix-ocr/scripts/detect_marker_noise.py scan "<path>"
   python3 .claude/skills/fix-ocr/scripts/detect_presentation_forms.py scan <STEM>
   ```

   The first says whether this file is one of those that lost their sentence-ending periods wholesale (see `references/dropped-punctuation.md`); the second finds the bare `^` the quote screen cannot match. Neither writes anything: both report candidates for a render to settle, which is the only evidence Hard constraints allow.

   The third is different, and is the one screen in this skill allowed to write on its own evidence. It folds Arabic Presentation Forms — `U+FB50–FDFF`, `U+FE70–FEFF` — back to ordinary Arabic. Those codepoints encode a letter together with its contextual shape, which correct Arabic never needs; the publisher's typesetting software emits them into the PDF text layer and `pdfmd` copies them faithfully. **This is not OCR**: every affected file is born-digital, and no scanned-era file has one. `apply` changes no word and makes no judgement — it replaces a letter's compatibility encoding with the letter, and asserts that the text with all Arabic removed is byte-identical before and after. Because every new issue is born-digital, new issues are the ones that keep producing these, so run it on each new file rather than treating the corpus sweep as finished:

   ```
   python3 .claude/skills/fix-ocr/scripts/detect_presentation_forms.py apply <STEM>
   ```

   Do **not** reach for `unicodedata.normalize("NFKC", text)` instead. It folds the same characters correctly and also turns `½` into `1⁄2` — which `references/suspect-symbols.md` exists to *restore* — and the corpus's Unicode superscripts into digits.

   **Read the suspects off the scan, all at once.** The PDF's own text layer is a second OCR of the same page, independent of `pdfmd`'s, and where the two disagree is where the garble is. `garble_tiles.py` cuts every such word, plus a word of context either side, out of the page image at the scan's own pixels and packs the tiles onto one or two labelled sheets, so a whole file is two or three thousand image tokens instead of a render per word:

   ```
   python3 .claude/skills/fix-ocr/scripts/garble_tiles.py sheets <STEM>     # Read each sheet it prints
   python3 .claude/skills/fix-ocr/scripts/garble_tiles.py edits <STEM> replies.txt > edits.txt
   python3 .claude/skills/fix-ocr/scripts/apply_edits.py <path> edits.txt   # dry run, then --write
   ```

   A tile is a cspell hit the two OCRs do not spell alike, or a real word in the Markdown against a different real word in the text layer (the `modem`/`modern` class cspell cannot see). A non-word both OCRs read identically is left out as probably printed, and so is a correct Markdown word whose text-layer counterpart is a non-word. Pages whose text layer is font-encoded noise fall back to tesseract's boxes from `locate_on_page.py`'s cache, built on first use. Born-digital files are refused.

   **Run a second round with `--agreed --only-spell` on the files that want it, and only those.** On some scans `pdfmd` kept the PDF's own text layer rather than re-OCRing, so the two "OCRs" are one and their agreement proves nothing. On the rest the two readings are independent, their agreement is evidence, and the second round **costs more than it recovers** -- `--only-spell` discards the bare disagreements that are most of what the first round found. Across a corpus the flags help a minority of scanned files and take tiles away from the rest, some of them down to none, so this is a per-file decision and never a default to flip. ONS_159's first round tiled 158 words, and the second found 260 more lines of plain garble (`surpnsmg`, `stmck`, `wntten`) that both readings shared. **`candidates` tells you which kind of file you have, so you do not have to judge it:** whenever it skipped anything as `both OCRs agree` it prints a warning beside the stats line giving that count as a share of the words the round had an opinion about, and says in so many words either to run the second round or that it would cost more than it recovers here. Take the advice rather than the flags: the share is what separates the two populations, and it is already measured for every file in the `blind` column of `docs/screens.tsv`'s `tiles` row. and it exits 3 when those words -- or the ones it could not place on the page -- outweigh the tiles: the first round looked at under half the words it could, so do not read its sheets as the file. A `text layer garbled` bucket bigger than the tiles is warned about but does not set the status; on a scanned file that is the ordinary state.

   Tiles are the scan's own pixels: cut straight from the embedded image when it is placed square, or rendered at the scan's own dpi when it is deskewed, and never enlarged unless `--zoom n` asks (each pixel drawn as an exact n-by-n block, at n² the image tokens). A 72-dpi scan gives 72-dpi tiles. Any crop you cut for yourself follows the same rule: no `resize` without `Image.NEAREST` and a whole-number factor, and no image over 1568 pixels on a side, which the API would shrink with interpolation before you see it. The manifest on stdout gives each tile's ID, line, the Markdown span between «», and the text layer's reading when it differs. Write replies only for the tiles whose print differs from the Markdown span. Silence accepts the span:

   ```
   a7 Sasaman
   a12 iam. => Diam.      # echoing the span makes `edits` refuse a reply written against an older manifest
   a30 ?                  # unreadable: left as OCR'd, listed for the user
   ```

   The reading replaces the whole span, so carry over any markup in it (`*`, `<sup>6</sup>`). A reply may also name a line instead of a tile, `L486 ^jJï => قلوغ`, for a reading the eye found beside a tile; its `old` must be on that line once. `edits` applies every reply to a copy and writes one whole-line edit per changed line, so several readings on one line cannot collide. Every Hard constraint still applies: a case or punctuation fix is allowed because the tile is the render. Check that the tile shows the same words as the context in the manifest. The cutter calibrates the text layer to the page image once per page and snaps each crop onto the ink band (#389), and then **reads each tile back with tesseract to prove it holds the word it is labelled with** (#448), because a crop placed a line off its word looks like a legible tile of some other word and cannot be told from one by eye. The manifest marks any tile it moved onto its own line, and any it could not prove either way (`[unverified: ...]`); `sheets` refuses to write a sheet at all when more tiles had to be moved than were already right. A tile that still plainly shows some other word than the `pdf:` reading means the check was one of the few that abstained, so report it and name the tile rather than reading it off.

   **Write in everything you read; never leave a legible tile for another skill to look at again.** A foreign-script legend (Arabic, Persian, Greek, Pahlavi) goes in as its real codepoints, a superscript or footnote marker as `<sup>…</sup>` (never a Unicode superscript digit in new work), and **a symbol the page draws rather than sets** — a tamgha, a mint device, a punch-mark, a trident beside a coin type — as `*[symbol]*` followed by `<!-- figure-unchecked page=N -- what it shows -->`, the breadcrumb `detect-missing-figures` defines for a figure another skill's pass saw but was not there to work. Inline artwork is the third thing a junk run commonly turns out to be, and the one most easily left as garble, because it is the one that is not text — so this rule reads as though it does not apply to it. It does. `glyph-ok` and `glyph-deferred` are both wrong for a drawing: the first says the page really prints those characters, and the second says you could not resolve it, when in fact you did. Unmarked foreign-script tokens are tiled for this reason, and a tile of a few glyphs is the cue to crop the whole legend at native pixels and read it. A reading nothing on the page corroborates still goes in, followed on the same line by an inline marker, so `transcribe-foreign-script`'s screen lists it for checking. Which marker depends on what you actually did, and from a tile it is almost always the third:

- `script-ok` when the article's own gloss or transliteration confirms the
  reading;
- `script-guess page=N spellcheck=… reason=…` when you rendered the page, read
  the strokes and ran `detect_script_garble.py spellcheck` on the result, and
  nothing corroborated it;
- **`script-unchecked page=N reason=…` when all you had was the tile** — no page render, no cspell, no corroboration search. That is the normal case here, and it is the right answer rather than a lesser one: a tile that plainly shows خاقان where the Markdown has `field:,jtil\>-.` has told you something, and leaving the garble in place throws it away. Name the tile and the span it replaced in the reason. `UNCHECKED` counts towards that screen's exit status, so the line stays on a worklist until somebody runs Tier 2 on it. Only a glyph the scan genuinely cannot resolve stays as OCR'd: reply `?`, or write `script-deferred` saying what was tried. The marker goes inline because an edit may not add a line, and the screen counts an inline marker against its own line.

   **A tile you read and rejected has somewhere to go** (#521). Three routes,
   and `garble_tiles.py` honours all three before it cuts anything, so a tile
   is never offered to a reader twice: a `script-*` marker for a foreign-script
   token; a `glyph-ok`, `glyph-deferred` or `source-typo` naming the token on
   its line, for any token -- that check used to sit inside the foreign-script
   branch, so a Latin token reached no route at all; and a row in
   `docs/exceptions.tsv` under the screen name `tiles` for a verdict about a
   class, matched against our own reading of the tile and scopeable to one
   page. The class route is the one to reach for where the *text layer* is the
   problem rather than a word: a layer that garbles every overtyped heading
   underline, or has no spaces to give after a full stop, disagrees with a
   correct reading forever. Note what the screen compares -- our reading
   against the layer's -- and what follows from it: **a repair this skill
   writes comes back as a tile**, because the layer still holds the garble it
   was corrected from. The `marked` bucket of the stats line counts the marker
   skips and a `# excepted n` line counts the table's, so neither lowers the
   count silently.


5. **Apply edits with the `Edit` tool**, one logical fix at a time. For each edit:
   - Quote enough surrounding context that `old_string` is unique.
   - When the **same misreading recurs identically** (e.g., a name misread the same way ten times), fix all occurrences in one call with `replace_all` — the audit trail is identical either way. Unrelated fixes still go one per call.
   - **Before using `replace_all`, check that `old_string` isn't a substring of a different, already-correct word** (e.g. `Burges` is a substring of `Burgess`) — `replace_all` will silently corrupt every such occurrence into a doubled letter (`Burgess` → `Burgesss`). Run `grep -n "<old_string>"` first and eyeball every hit, or add enough surrounding context to `old_string` that it can't match inside the longer word.
   - Never change quoted historical spellings or transliterations you cannot verify — when unsure, leave it. **This applies with extra force to any proper noun** — a person's name, a place or mint name, a dynasty or era name, a ruler's regnal name. Transliterated proper nouns routinely have more than one legitimate English spelling (`Kavad`/`Kawad`, `Karzi`/`Karsin`, `Maurya`/`Mauryan`), and archival material (correspondence, official records, mint-official rosters) can genuinely spell the same person or place inconsistently (clerks, transliteration drift, editorial variance). Two different spellings of a proper noun are therefore not on their own evidence of OCR error — including when one spelling is far more frequent, or "sounds more like" the expected name or place. Only merge two spellings of a proper noun when there's an actual visual-confusion mechanism (see "Common OCR error patterns" — e.g. `rn`↔`m`, `cl`↔`d`) tying the *specific* letters that differ, and even then prefer confirming against a bibliography entry, caption, or other independent occurrence in the same file over reasoning about which spelling is more plausible. Default to leaving both spellings exactly as OCR'd when that confirmation is absent.
   - Do not edit inside fenced code blocks, inline code (`` ` ``), URLs, or image references. The corpus rarely contains these, but check before editing.
   - For a large batch of confirmed fixes (typically the dropped-punctuation pass below), use `scripts/apply_edits.py` instead of hundreds of `Edit` calls. It takes a file of `old => new` lines (optionally `old => new => COUNT`), requires each `old` to match exactly the expected number of times, refuses any change to the line count, prints a word-level diff per edit, and writes nothing unless every edit passes and `--write` is given:

     ```
     python3 .claude/skills/fix-ocr/scripts/apply_edits.py <path> <scratchpad>/edits1.txt           # dry run
     python3 .claude/skills/fix-ocr/scripts/apply_edits.py <path> <scratchpad>/edits1.txt --write
     ```

     Keep each batch to one page or article so the dry-run diff stays reviewable.

6. **Update dictionaries** for legitimate terms (see "Dictionary updates" section).

7. **Report a diff-style summary** at the end: grouped lists of (a) corrections applied, (b) dictionary additions, (c) words left alone with the reason. Keep it terse.

## Common OCR error patterns

The OCR engine confuses visually similar characters. When deciding what an unknown token should be, prefer the substitution that makes sense in the surrounding sentence.

### Letter ↔ letter confusions
- `amd`, `ard`, `aud` → `and`
- `tbe`, `tne` → `the`
- `ot`, `oi` → `of` (in context)
- `0wing`, `Owiing` → `Owing`
- `cifference` → `difference`; `c` ↔ `d` in general
- `nm` ↔ `m`; `rn` ↔ `m`; `ii` ↔ `n` or `u`
- `cl` ↔ `d`; `vv` ↔ `w`
- `ijauryan` → `Mauryan`; `M` often degrades to `ij`, `lj`, or `1j`
- Word-final `e` becoming `ee` or `es` (e.g., `coinagee` → `coinage`, `dependenciese` → `dependencies`)

### Letter ↔ digit confusions
- `3.C.` → `B.C.` (capital B misread as 3)
- `5)` / `5l` → `54` or similar (digits and lowercase letters confuse)
- `lth` → `4th`; `l` and `4` swap
- `40O` → `400`; `O` ↔ `0`

### Punctuation and stray glyphs
- Random Arabic / Hebrew glyphs in English paragraphs (e.g., `ف`, `(٠`) — delete. These come from `--lang eng+ara`. **Only delete a non-Latin glyph when it is clearly noise inside English prose.** If the file is discussing Arabic legends or transliterations and the glyph belongs there, leave it.
- Stray pipe characters (`|`, `\|`) inside running prose — usually delete.
- `—`, `~`, `--` runs left over from page breaks — delete the stray run. Don't replace it with an em dash or any other mark unless a render of that spot shows one printed there.
- Sentence-initial garbage tokens like a lone `nem` at the top of a file — delete.
- A backtick printed for *ʿayn* (`` Sa`id ``, `` `Ali ``) — write it as `'` (`Sa'id`, `'Ali`). A bare backtick in Markdown opens inline code and swallows the text up to the next one.

### The classes with their own screen and their own reference

The classes below are each large enough to carry their own screen, and most
their own reference file. **Run the screens first — not one of them renders a
page, so together they cost milliseconds — and open a reference only when its
screen has something to say.** Every screen that reports zero is a reference
page you never pay for.

| screen | what it finds | open when non-zero |
|---|---|---|
| `detect_mirrored_text.py scan <STEM>` | a page pdfmd read mirrored, every word transcribed backwards: `dehsilbup` is `published`. Reads as unrecoverable noise and is not. The `mirrored` row of `docs/screens.tsv` (#476), which `survey.py` fills from a `rows` mode; run `scan` by hand | [`references/mirrored-text.md`](references/mirrored-text.md) |
| the `¥`, `€` and `®` grep under *Beyond spellcheck* | a symbol standing in for a shape the typewriter had: `¥` is usually `½`, `®` is always a footnote digit, `€` cannot predate 1999 | [`references/suspect-symbols.md`](references/suspect-symbols.md) |
| `detect_quote_pairs.py scan "<path>"` | one printed `"` read as two or three; a `''` that closes nothing and is a `?`; a quote run after a digit that is an ordinal or a footnote marker | [`references/quote-pairs.md`](references/quote-pairs.md) |
| `detect_marker_noise.py scan <STEM>` | the characters pdfmd leaves standing where the scan printed something else — `^` for a superscript, `«`, `¬`, a `\>` for a letter | [`references/garble-traces.md`](references/garble-traces.md) |
| `detect_dropped_punct.py scan <STEM>` | the files whose text layer dropped nearly every sentence-ending period, and the ones carrying an isolated handful | [`references/dropped-punctuation.md`](references/dropped-punctuation.md) |
| `detect_eaten_decimals.py scan <STEM>` | the decimal point an extraction ate out of a measurement — `weighed 2 52 grams`, `weigh 9 2, 9 3 and 10 2 g`. The one punctuation screen whose oracle cannot be the text layer, because on these pages the layer lost the same marks and reads `2 52` itself | — (the screen's own docstring: the anchor, the three verdicts, and why there is no batch) |
| `detect_confused_glyphs.py scan <STEM>` | the confusions that land *on a word* and so hide from cspell: a diacritic read as a capital (`MansQr`), a digit read as a letter (`K6ln`), a welded range (`AD 17191748`), a bracket for a letter (`t)pe`), punctuation standing in for a letter with the word it should be (`sei/ed` → `seized`) | [`references/confused-glyphs.md`](references/confused-glyphs.md) |
| `detect_rare_clusters.py scan <STEM>` | the cspell unknowns whose rarest letter cluster the corpus's own accepted vocabulary never produces — `Rcjoim`, `daikncss`, `inscnption` — ranked out of an unknown list that is mostly undictionaried vocabulary. No render, no second encoding | [`references/rare-clusters.md`](references/rare-clusters.md) |
| `propose_confusions.py scan <STEM>` | a reading the confusion matrix can pre-fill, scored against the corpus lexicon: `Smimova` → `Smirnova`, `kuru5` → `kuruş`. Two populations, one for cspell unknowns and one for digit/mark damage cspell splits before lookup | [`references/confusion-matrix.md`](references/confusion-matrix.md) |
| `detect_word_disagreements.py scan <STEM>` | the words a second OCR of the same PDF reads differently where ours is the damaged side — `Pconomically` for `Economically`, `thii d` for `third`, `/E` for `Æ`, and the shape confusions no word list has an opinion about: `m` for `in`, `ot` for `of`, `I he` for `The`, `38..E` for `38. Æ`. Needs a `<stem>.ou.md` | — |

Only one of them settles anything from the Markdown by itself — a cluster
confusion repeats, and a repeat convicts itself on its own line. For the rest,
each reference says what its screen's findings mean and what evidence can
settle them; the Hard constraints above still decide what you are allowed to
write.

**And every one of them can be told a finding is wrong.** `punctuation`,
`quotes` and `mirrored` honour no in-file marker — `punct-ok` and a
`quote-ok` were both considered with #521's option 2 and declined — so their
route is a row in `docs/exceptions.tsv` under the screen's own name, matched
against **the tail** of the anchor for `punctuation` and `quotes`, where the
candidate's own shape sits, and against the reversed tokens for `mirrored`.
The tail and not the whole anchor, because the anchor is a hundred-odd
characters of lead-in for `crop_sheets.py` to place the words with, and a
literal matched against all of it reaches back past a block boundary into
another finding's lead-in and settles a finding nobody read. All three read
the Markdown alone and have no page, so a row scoped `page:N` matches nothing
there and reports `STALE` rather than quietly widening to the file. `quotes`
settles its two halves -- the `rows` worklist and the `ordinals` batch -- in
one call, so neither can report the other's rows stale.
The verdict and the rate a `punctuation` scan prints stay as measured over
every candidate, WHOLESALE included: both of its thresholds were calibrated on
that population, and a table that moved the rate would change what WHOLESALE
means file by file.

### Numbers that look like words
- Long runs of digits in the middle of a sentence (e.g., `511868515 that the first two`) are OCR'd images or stamps. Replace with `[illegible]` only if the user has asked for that style; otherwise leave a HTML comment `<!-- OCR: 511868515 -->` near the spot and remove the noise from the prose.

## Files that lost their punctuation wholesale

Some issues' PDF text layers dropped nearly every sentence-ending period (and
many colons and decimal points): the file reads `…types Whereas…`, `17 30` for
`17.30`. Rendering each spot by hand does not scale to hundreds of marks, and
the PDF text layer cannot help because it is missing them too.

`detect_dropped_punct.py scan <STEM>` says whether this is such a file, and
the verdict is reliable — the shape fires 0.01 times per 1000 words where the
punctuation survived and 4-6 times where it did not. **WHOLESALE** sends you
to `punct_candidates.py`; **ISOLATED** is a handful of
spots that crop sheets settle one at a time. About as many files fall in each
verdict; `detect_dropped_punct.py scan --all` says which, today.

The whole procedure — the second OCR and the alignment, what `--apply` may
place by itself, why it must be run only once, and the three sweeps that have
to come back empty before the pass is done — is in
[`references/dropped-punctuation.md`](references/dropped-punctuation.md).

**The decimal points are a separate pass, and `punct_candidates.py` cannot
make it.** That tool aligns our Markdown against the PDF's text layer, and the
layer lost the decimal points along with the sentence periods — it reads
`17 30` too, so the alignment has nothing to restore from.
`detect_eaten_decimals.py` (the `decimals` row) is the screen for that half:
it anchors on the unit that follows (`g`, `gm`, `gms`, `grams`, `mm`, `%`),
which is what tells a lost decimal point from a telephone number, a postcode,
an ISBN or a list of regnal years. It proposes nothing — the mark is written
from the page, under the third Hard constraint, and a site read and rejected
is retired with `<!-- glyph-ok 452 453 page=N rect=... -->` naming the two
groups.

## Beyond spellcheck

After cspell-driven fixes, re-scan the file for patterns cspell cannot detect because the tokens are valid English words or punctuation. Start with a mechanical grep pass — these are known corpus confusions, and grep is more reliable than re-reading:

```
grep -nE ' amd | tbe | tne | arid | Mc\. [A-Z]| am [aeiou]| 1n | 0f ' "<path>"
grep -nE '[a-z] m [a-z]{2,}' "<path>"
grep -nE '\b(ot|ol|tor)\b' "<path>"
grep -nE '(^|[^@.[:alnum:]])com([^.[:alnum:]/]|$)' "<path>"
grep -nE '\bcorns\b' "<path>"
```

(`arid` for `and`, `Mc.` for `Mr.` before a surname, `1n`/`0f` for `in`/`of`.)

**`f` read as `t` or `l`: `ot`/`ol` for `of`, `tor` for `for`.** The single
largest real-word class in this corpus and invisible to cspell, which has all
four in its bundled dictionaries -- `tor` is a rocky peak, `com` an
abbreviation. ONS_162 carried 37 `ot`, 11 `ol` and 12 `tor` through a full
fix-ocr pass without one of them surfacing. Every instance in that file was
`of` or `for`.

`com` belongs with them -- it is `coin` -- but only away from an address:
ten of ONS_162's twenty were `.com` or `@...com`. Match it as
`(?<![@.\w])\bcom\b(?![.\w/])`.

**`corns` is `coins`** -- the same `i`-read-as-`r` slip one word longer, and
cspell has `corns` too. It turns up across a couple of dozen files and all
but two are
`coins`: titles (`The Corns of the Sikhs`, `BMC Corns of Ancient India`) as
well as prose. It stays in this grep list rather than going into `flagWords`
because of those two -- `two Barley-Corns (Yavas)` and `three barley-corns one
krishnala`, where the subject really is a grain of barley. Check the word
either side: a weight standard or a measure is real, anything about struck
metal is `coins`.

**A digit inside a short word.** `f1g` for `fig`. cspell skips any token
containing a digit, so a one-character substitution inside a word is silent
however obvious it looks. Cheap to screen:

```
grep -nE '\b[a-z]{1,4}[0-9][a-z]{1,4}\b' "<path>"
```

ONS_162 had two hits and both were real. Expect few, and expect them to have
survived everything else.

**A standalone `m` between two words is `in`.** It is the corpus's commonest
real-word confusion after `modem`, and it hides from everything: cspell has
no opinion on a one-letter token, and `rn`/`m` substitution never enters into
it. It runs into the hundreds corpus-wide; ONS_162 alone had 13 -- `a brief pause m
the campaign`, `diamond mines m its territories`, `the name selim m the last
line`.

The grep above wants a lowercase letter before the `m`, so it does not see
`168 (m F-nglish)` or `(m cartouche or without cartouche)`, where the `m`
opens a parenthesis. Those add more across the corpus and every one of them
is `in`:

```
grep -nE '[([]m [[:alpha:]]{2,}' "<path>"
```

It stays in this grep list rather than going into `flagWords` because two of
those 13 were genuine and a blanket rule would have destroyed both: `the
uncial m with two dots within it`, where the letter itself is the subject,
and `situated at 2457 m above sea level`, where it is metres. Check what sits
either side -- a unit or a quoted letterform is real, anything else is `in`. Every hit needs judgment — `arid` is also a real word — so check each in context before editing. Extend this list when a new real-word confusion surfaces in the corpus.

Run the currency grep too, excluding the HTML comments that quote bad OCR on purpose:

```
grep -nE '¥|€|®' "<path>" | grep -v '<!--'
```

Write the alternation, not a bracket class: `grep -nE '[¥€]'` matches these
multi-byte glyphs a byte at a time and reports every line holding a `£`,
which gave 14 false hits on a file carrying neither symbol.

Every `¥` hit needs checking and most resolve to `½`; a `€` hit in a
pre-1999 issue is certainly wrong; every `®` is wrong, but what replaces it
varies. `references/suspect-symbols.md` has what each one usually stands
for.

Also run this one on its own — it needs no judgment on whether the backslash itself is garble, only on what to do with it:

```
grep -nE '\\[a-z]+' "<path>"
```

A backslash immediately before a lowercase letter is never a valid Markdown escape (CommonMark only allows escaping punctuation, e.g. `\*`, `\_`, `\|`) and never occurs elsewhere in this corpus, so every hit is OCR noise — commonly a misread diacritic, broken italic/reference marker, or part of a longer garbled run of letters and punctuation. Delete the backslash itself outright. Judge the token(s) it's embedded in the same way as any other garble: fix what you can read, and if the surrounding run is garbled beyond repair, leave it and report it (subject to the 12-character deletion limit in Hard constraints) rather than inventing a reading.

**A word split in two, where both halves are innocent.** `Bacharach, J L and
Aw ad H E` is `Bacharach, J.L. and Awad, H.E.` -- and nothing above sees it.
cspell passes `Aw` and `ad` because both are words; the split leaves no
trace character; and the surrounding reference reads plausibly enough that a
re-read slides over it. `clean-ocr-formatting` owns the obvious form
(`Numi smat i c`), but not the two-token case.

What does find it is the test this skill already mandates for unknown
proper nouns -- *does the file spell it correctly somewhere else?* -- applied
to pairs rather than to cspell's hit list. ONS_162 spells `Awad` correctly
sixty lines earlier.

```
python3 - "<path>" <<'EOF'
import re, sys
body = re.sub(r'<!--.*?-->', '', open(sys.argv[1]).read(), flags=re.S)
known = {w.lower() for w in re.findall(r'\b[A-Za-z]{4,}\b', body)}
seen = set()
for m in re.finditer(r'(?=\b([A-Za-z]{1,4}) ([A-Za-z]{1,4})\b)', body):
    a, b = m.groups()
    if len(a + b) >= 4 and (a + b).lower() in known and (a, b) not in seen:
        seen.add((a, b))
        print(f"{a} {b}  ->  {a+b}")
EOF
```

**The lookahead is load-bearing.** With an ordinary consuming match, `and Aw`
is tested first, eats the boundary, and `Aw ad` is never considered at all --
which is exactly how this was missed the first time. Zero-width matching lets
the candidate pairs overlap.

Expect around twenty candidates a file and only a handful real: `may be`,
`can not`, `web site`, `a part` are ordinary English that happens to join
into another word, and `The re` fires on every `The reading`. Judge each.
ONS_162's real hits were `Aw ad` -> `Awad` and `T his` -> `This`.

Then re-read for the patterns grep can't pin down:

- **Doubled trailing letter** — `coinagee` → `coinage`, `dependenciese` → `dependencies`. Remove the spurious letter; don't replace it with a period because the sentence looks unfinished — only if a render shows the period.
- **Doubled lowercase `e` after a name** — `Ashoka'se`, `Mauryans'e` → `Ashoka's`, `Mauryans'`.
- **Trailing `e` that is really a dropped period** — tokens like `B.Ce` or `(ce` where the `e` is a misread `.`. Leave these untouched by default: removing the `e` leaves an incomplete token, and supplying a period from context alone is forbidden. Only if you render the page (see Hard constraints) and it plainly shows `B.C.` is correcting `e`→`.` allowed — it is then the same glyph fix as `,`→`.`.
- **`am` vs. `an`** when followed by a vowel — `am other` → `an other` or `another` per context.
- **Comma (or semicolon) where a sentence plainly ends** — `…both obverse and reverse, The meaning of…`. Do **not** fix these from context. Collect them, then resolve each by rendering that page (see the render command in Hard constraints): a printed period → correct the `,` to `.`; a printed comma → it is the authors' own typo, leave it and note it in the report. A page render is the only reliable evidence here, and the swap is 1-for-1 so it does not disturb the line-count invariant.
- **A spelling the engine normalised** — the OCR's English language model rewrites the typist's forms into commoner ones, in letters and in case alike, and cspell cannot flag the result because the result is a real word. `supereeded` comes back as `superseded`, `Ghengis` as `Genghis`, `Muhammaden` as `Muhammadan`, `Trans-oxine` as `Trans-Oxiana`, `Al Moravids` as `Almoravids`. Suspect it wherever a 1970s typescript reads *too* cleanly — a correctly-spelled modern form in an otherwise idiosyncratic document. Resolve exactly as above: render, and restore what the page prints, typos included. This is the pattern that makes the render worth reaching for on a file cspell calls clean.

### A diacritic read as a capital, a digit read as a letter

```
python3 .claude/skills/fix-ocr/scripts/detect_confused_glyphs.py scan <STEM>
python3 .claude/skills/shared/survey.py show --screen glyphs      # the worklist
```

Eleven shapes with one cause: the OCR read a diacritic, a digit, a bracket, a
dash or a letter as something else, and landed somewhere no spellcheck can
follow — `al-JalTl` for `al-Jalīl`, `DTn` for `Dīn`, `K6ln` for `Köln`,
`1010-1 Oil` for `1010-1011`, `AD 17191748` for `AD 1719-1748`, `t)pe` for
`type`, `sei/ed` for `seized`, `I'Islam` for `l'Islam`, `pi. XVIl` for
`pl. XVII`. This is the `glyphs` row of `docs/screens.tsv` — except `VOWEL`,
`ELISION`, `ALLCAPS` and `OPAQUE`, which keep their own `vowels`,
`elisions`, `allcaps` and `opaque` rows; it needs no render, and it exits non-zero while
anything is outstanding, which is why Verification leans on it as the gate.
It is one of the largest screens in the repo by finding count -- read the row
rather than a figure here -- and the shape of it is what matters: on ONS_162,
a file that had already
been through a full fix-ocr pass, 61 of its 67 `CAPITAL` hits were real
defects every other screen had walked past.

What each of the eleven labels means, which digit decodes to which letter, how
to tell a systematic diacritic confusion from a few spots, and how to retire a
finding the scan shows is really printed:
[`references/confused-glyphs.md`](references/confused-glyphs.md).

**A marker on a table row goes inside the last cell, before the closing
pipe.** On a prose line a `glyph-ok` comment is appended at the end, and that
is correct; do the same on a pipe-table row and kramdown reads it as one more
cell, then pads every other row in the table to match — the table renders with
a blank extra column and a blank extra header, invisibly, because the comment
produces no ink. No screen here reports it: `lint_structure.py` checks a
table's separator row and its neighbours, not that its rows agree on a column
count. Write `| … above bust <!-- glyph-ok … --> |`, not
`| … above bust | <!-- glyph-ok … -->`. The marker stays on the same line
either way, which is all the line-scoped marker regexes require. See
`docs/ocr-conventions.md`, *Where a marker goes*.

**`PUNCT` is the one label that proposes a word, and the one that shells out.**
A letter whose ink survived but whose letterhood did not — `Khari]ite` for
`Kharijite`, `ha^e` for `have`, `gi\en` for `given`, and in ONS_171 a `/` that
is a `z` twenty-odd times (`Khwari/m`, `Chingi/id`, `A/raqites`). This is the
sharpest case of the blindness the whole screen is about: every word screen in
the repo splits on non-letters, so cspell never sees the damaged word *as a
word* — it reads `Ya/id` as `Ya` plus `id`, `^vaz` as `vaz`. Measured on
ONS_171, cspell reports 713 unknowns there and not one of them is `Ya`, `Gha`,
`vaz`, `onh`, `pei` or `tratarasa`.

The test is to **join, not split**: drop the odd character, try each letter in
its slot, keep the readings that spellcheck — and count them, because the count
is the confidence. One or two readings is a defect; twenty is a legitimate
slash between two words, since cspell splits camelCase and passes
`VenadTravancore`. Splitting instead was measured and fails: `Gha`, `Khwari`
and `Chingi` all spellcheck alone, so a both-fragments-unknown test found 1 of
ONS_171's 20 slashes. cspell is the oracle,
so this label runs a subprocess; the whole run asks once rather than once per
file, and `--skip PUNCT` gives a pass that touches nothing but the Markdown.

### The words a second OCR of the same PDF reads differently

```
python3 .claude/skills/fix-ocr/scripts/detect_word_disagreements.py scan <STEM>
python3 .claude/skills/shared/survey.py show --screen words      # the worklist
```

`clean-ocr-formatting`'s `detect_lost_boundaries.py` aligns our encoding
against a second OCR of the same scan and says in as many words that it does
*not* trust that second encoding about words, only about layout. This is the
other half: trust it about words, in the one direction where the disagreement
is informative. It finds the confusions whose evidence is not in the Markdown
at all — a capital read as another capital, a stroke slip that leaves a
plausible word standing:

```
Pconomically                    -> Economically            (E read as P)
The thii d (Qunghi at) pei lod  -> The third (Qunghrat) period
168 (m F-nglish)                -> 168 (in English)
albumf§sonic net                -> album@sonic.net
35. *IE* / 36. /E / 37. *K.*    -> Æ
```

What is informative is a disagreement where *our* side carries the mark of
damage — a bare diff is not, since ONS_171 yields 3,211 token disagreements
and two engines reading a page of Russian bibliography disagree constantly.
Five tiers say so:

| tier | our side | ONS_171 |
|---|---|---|
| `ODD` | holds a character no English word has, a digit theirs lacks, or lacks the `Æ` theirs has | 29 |
| `SPELL` | holds a cspell unknown where every word of theirs is known | 8 |
| `SHAPE` | differs from theirs by one substitution out of the glyph-confusion table | 27 |
| `GLUE` | agrees on the words and not on the separator between them | 13 |
| `CAPS` | is not in capitals where theirs is | 0 |

The sizes live in the `words` row of `docs/screens.tsv` with the date they
were taken; the ONS_171 column above is what is *left* on a file that has been
worked, out of the 573 it first reported. The row needs a `<stem>.ou.md` and
the screen exits **2** without one, so a `0` is a measurement and a missing
row is not a zero (#300); `survey.py show --unmeasured` lists them.

One caution governs every finding the screen reports, so it is here rather
than in the reference below: **a `SHAPE` finding on a token under four
characters has had no direction test** — cspell has a four-character floor and
never looked at `onh`, `Tl`, `bv` or `ot`, so nothing vetoes the case where
*theirs* is the damaged side (ONS_171 offers `Prr` for our `Pir` five times,
and ours is right each time).

A second caution governs the count rather than any one finding, so it is also
here: **the count is only about the part of the file the second encoding could
speak for.** `scan`'s footer says how much that was, and `screens.tsv`'s
`blind` column keeps it as `unscreened/total` tokens. Where their encoding has
no counterpart for a region of ours, every tier reports nothing — which is what
they also report for a region both encodings agree on (#362). So a low count
beside a high blind share is a clean *sample*, not a clean file, and nothing in
the blind part is settleable by a marker: there is no finding to settle.

Why a bare diff is not the screen, what each tier is keyed on, the two
`glyph-ok` fixes that changed which findings are retired, the two cautions
about trusting a corroborated reading, and what a blind share means for a
pass: [`references/second-encoding.md`](references/second-encoding.md).

### The unknown words whose letter clusters this corpus never produces

```
python3 .claude/skills/fix-ocr/scripts/detect_rare_clusters.py scan <STEM>
python3 .claude/skills/shared/survey.py show --screen clusters   # the worklist
```

Step 2's cspell list is not a worklist, and the reason is not its length: it
is that **every screen above decides by looking a token up**, and a token can
be unknown simply because nobody has dictionaried it — a scholar's name, a
place name, a romanised Russian title. A specialist corpus is full of those,
so most of that list is vocabulary rather than damage and the damage in it is
unranked.

A reader does not look `Rcjoim` up. `rcj` is not a cluster English or any of
this corpus's transliteration systems produces, while `Qarakhanidskikh` and
`Peddabunkur` are unknown to every dictionary here too and neither looks wrong
for a second. **The discriminator is the cluster, not the token.** This screen
scores each cspell-unknown token by the rarest character trigram in it,
measured against a profile built from the corpus's own accepted vocabulary —
so it needs no new reference data, no PDF and no second encoding, and can be
asked of every file.

| tier | what it is | what to expect |
|---|---|---|
| `ZERO-WORD` | a cluster the accepted vocabulary never produces, lowercase-initial | the tier to work: a proper noun is capitalised, so a lowercase unknown has no "it's a name" defence, and most of these are this skill's own letter confusions (`cenmry`, `diflcrcnt`, `pcrsianiscd`). Some are real damage belonging elsewhere — a page of mojibake, a marker trace in a table cell — so read before routing |
| `ZERO-NAME` | the same, capitalised | about half the precision — capitalisation is the cheapest discriminator in the set |
| `ZERO-LEGEND` | the same, capitals throughout | usually not a word at all: a legend another script's letters were read into, or a page of mojibake. Route it to `transcribe-foreign-script` before reading it as English |
| `RARE-*` | rarest cluster at or under `--rare-max` | off by default and unrowed. The ceiling is *derived*, not chosen — `detect_rare_clusters.py calibrate` reads it off the corpus's own vocabulary and prints the derivation; re-run it rather than trusting the default |

Two classes of miss are worth knowing before you read the tier, because both
are *supposed* to look like garble: a consonantal skeleton quoted off a legend
(`nwb'nt`), and an archaic spelling the corpus quotes from its source —
`clean-dictionary` names `stuyver` and `rijcxdaler` among the entries to keep,
and this screen scores both as `ZERO`. Check that skill's keep-tests before
calling a lowercase oddity damage.

Much of this is settled from the line alone, with no render at all: a
productive confusion repeats, and the right reading is often a few words away
in the same sentence — a line reporting `smkers` says "die-sinkers" four words
later. `ri` read as `n` is the family worth knowing, because `cnp` and `npt`
are both clusters the profile never sees: `Scnpt`, `inscnption`, `descnption`,
`transcnption`, `manuscnpts`. `flagWords` handles that class one literal at a
time, which cannot scale to a productive confusion.

A finding read and rejected retires three ways, and **which one depends on
what the reading turned out to be**:

- a **legitimate rare word** is a dictionary question, and a dictionary
  addition (see *Dictionary updates*) retires it at the spellcheck step with
  no marker at all — the token stops being unknown and is never scored again.
  This is the common case.
- a **word the page really prints** gets `glyph-ok` or `source-typo` naming
  the token, like the other word screens here.
- a **legend already read** is settled by the `script-*` marker on its line,
  and only in the `ZERO-LEGEND` tier.

Two limits govern every finding, so they are here rather than in the script:
**a shape-clean token is invisible to this screen by construction** — where a
footnote reads `Post Rcjoim Umanad Coim` it reports the `Rcjoim` and says
nothing about the `Umanad` beside it, which only the page or a second encoding
can convict — and **the finding is really the span**: one token is enough to
send you to the line, and the line is what you read.

Why a lookup cannot rank its own output, what the profile is built from and
what each of its four decisions costs, how `calibrate` derives `--rare-max`
from an enrichment curve rather than a round number, where each of the three
verdicts goes, and what the `blind` column's denominator means here:
[`references/rare-clusters.md`](references/rare-clusters.md).

### The reading the confusion matrix can pre-fill

```
python3 .claude/skills/fix-ocr/scripts/propose_confusions.py scan <STEM>
python3 .claude/skills/shared/survey.py show --screen proposals   # the worklist
```

The screens above rank the damage; this one proposes the repair. `ONS_176`'s
first eye-read pass made the case better than any estimate: **374 of its 452
corrections were a handful of letter confusions recurring dozens of times**
(#391), and the same families turned up independently on `ONS_175` and
`ONS_178`. The table those families live in is `confusions.tsv`, and the
proposer offers a candidate only where the matrix edit is the unique
lexicon-valid reading:

```
ONS_176:342  Smimova => Smirnova  [m->rn]  orig 219, cand 144  PROPOSED
ONS_176:367  tndent => trident  [n->ri]  orig 30, cand 392  PROPOSED
ONS_202:212  kuru5 => kuruş  [5->ş]  orig 1, cand 54  PROPOSED
ONS_183:676  Taban => Tabari  [n->ri]  orig 12, cand 113  PROPOSED
```

The bracket is the direction that fired, OCR first. The first three are the
worklist; the fourth is why it is a worklist. `Taban` there is the Persian
*tābān*, "shining", in a coin couplet -- *sikka mubārak tābān mihr-o-māh* --
and the candidate passes every gate. `Tabari` is the right reading of the same
token elsewhere, so no dictionary entry can settle it; the site's marker does.
A direction that is mostly this is retired from the table rather than read
site by site: `ri -> n`, `ru -> m`, `fl -> ll` and five others were, on
measured precision (`references/confusion-matrix.md`, *Measured*).

**What a proposal licenses you to write, and what it does not.** A letter
proposal is a reading of a damaged token, and it may be applied from the
matrix's evidence when the candidate is the corpus's own spelling. A *case*
proposal (`luly` → `July`, `llisch` → `Ilisch`, `AM1T` → `Amit`) is one where
any letter outside the edit changes case. So is a *mark* the matrix would write
from a letter (`ii` → `ü`), and a choice between a marked and a plain reading
(`Miinzen` → `Münzen` / `Munzen`). So, too, is a lone plain `ii` → `u` whose
position also spells a word with `ü` or `ū` (`Tiirk` → `Turk` beside `Türk`),
or whose plain reading no dictionary holds (`Kiil` → `Kul`, where the page has
`Kül`): cspell, matching accents, says only whether there is a choice, never
which mark the page printed. Those findings say `NEEDS-RENDER`, and the
Hard constraints still require the page image. When the render shows marks no
candidate carried, write the page's reading by hand. `l` → `I` was right at
all 45 of its capitals, but 13 of those pages printed `Īlāq` or `Islām`. This is the line the skill has always drawn: the
matrix can propose a case, but the render decides it. A digit/letter swap
(`5` → `ş`) is not a case change and not a "restore the diacritic" guess; it
is the same class as `3.C.` → `B.C.`, and `kuru5` → `kuruş` is the worked
case. `docs/ocr-conventions.md`'s "Diacritics cut both ways" still governs a
mark the page's typesetting dropped: do not invent one without the page, and
do not normalize a German typescript's missing umlaut.

**Adjudicate in the corpus TSV, not in a hundred edits.** `corpus --out`
writes one row per finding with a `verdict` column; `edits` turns the accepted
rows into an `apply_edits.py` batch. Read the `AMBIGUOUS` ones against the
line, and a case or diacritic candidate against a render. A verdict holds for
the line it is recorded on. A rejection retires through the
ordinary vocabulary -- a dictionary addition for a real rare word, `glyph-ok`
or `source-typo` for a page's own spelling, `script-*` for a legend,
`docs/exceptions.tsv` for a class -- and the proposer reads all of them before
offering the finding again. Do **not** put a letters-only proposal on a crop
sheet: the matrix already read the letters, and a tile spent on `Smimova` is a
tile not spent on the token the matrix could not name. Case proposals are the
exception, because the render is what the Hard constraints ask for.

The table's columns, the two populations, the measured negative results
(`H4` and the catalogue codes, `Smimova`'s 219 occurrences, `vv`, the
one-way `i → j`), and the counts:
[`references/confusion-matrix.md`](references/confusion-matrix.md).

## Known real-word OCR confusions

Some OCR errors land on a real English word, so no dictionary addition will ever make cspell flag them — the token spellchecks clean every time, in every file, forever. `modem` for `modern` is the corpus's clearest case: it recurs throughout, always the `rn`↔`m` letter confusion (see "Common OCR error patterns" above), never the telecommunications device.

`cspell.config.yaml`'s `flagWords` list is where these go, as `wrong->right` entries. cspell then reports every occurrence as `Forbidden word (wrong) fix: (right)` in the ordinary step-2 pass, case-insensitively and with the found token's own capitalization echoed in the suggestion (`Modem` → `Modern`). This is a corpus-wide, context-free correction — the opposite of the "Beyond spellcheck" grep list below, whose entries (`arid`, `tbe`, `am [aeiou]`, ...) are patterns that still need per-occurrence judgment because the matched string is sometimes correct as printed.

Only add an entry here once you've checked every single occurrence in `jons/*.md` and confirmed none of them is a legitimate use of the word — the same bar as a dictionary addition below, just inverted (there it's "confident this spelling is always right"; here it's "confident this spelling is always wrong"):

```
grep -rhoE '.{30}\b<word>\b.{30}' jons/*.md | less     # read a sample of every hit in context
```

If even one occurrence turns out to be a genuine use, the word belongs in the "Beyond spellcheck" grep list instead (or nowhere), not here. After adding an entry, re-run cspell on an affected file to confirm it now reports as forbidden, then apply the fix the same way as any other confirmed batch (`replace_all` for a single file, or `apply_edits.py` — see step 5).

## Dictionary updates

Three dictionaries live under `dictionaries/`:

- `chinese-numismatics.txt` — Wade-Giles romanized place names, dynasty/era names, scholars (e.g., `Hangchow`, `Tsung`, `Reischauer`).
- `islamic-numismatics.txt` — Arabic transliterations, mint names, rulers.
- `indian-numismatics.txt` — Sanskrit/Prakrit terms, dynasties, scholars (e.g., `Karshapana`, `Magadha`).

When a surfaced word is a legitimate term:

1. **Only add a word you are confident is correct**, not merely plausible. A dictionary entry permanently masks that spelling corpus-wide — if a garbled token gets added, every future occurrence of the same garble sails through spellcheck. Borderline cases go in the "left alone" report instead.
2. **Check it isn't already there.** The dictionaries are large enough that duplicates — including a copy in the *wrong* dictionary — won't be caught by eye:

   ```
   grep -inx "<word>" dictionaries/*.txt
   ```

   If it's already in another dictionary, don't add a second copy; mention it in the report if it looks misfiled.
3. Pick the dictionary that matches the subject of the article the word appears in. If the article is about Indian punchmarked coinage, terms go to `indian-numismatics.txt`. A scholar named in passing in a Chinese-numismatics article still goes into `chinese-numismatics.txt`.
4. Find the right section comment in the file (`# Chinese place names`, `# Scholars of...`, etc.) and append the new word **in alphabetical order within its section**. If no section fits, append it under a new comment heading at the end.
5. Preserve case as it appears in the text (e.g., `Karshapana` not `karshapana`), and add a lowercase variant too if the text uses it both ways.
6. Do not add transliterated glyphs that contain only non-Latin characters — cspell's `ar` dictionary handles Arabic.
7. After appending, re-run cspell to confirm the term no longer surfaces.

## Verification

After all edits and dictionary updates:

1. **Check the line-break invariant mechanically.** Every fix is an in-line edit — even one that inserts or deletes a punctuation mark — so the diff against the step-1 snapshot must not change the file's line *structure*:

   ```
   git diff --no-index --numstat <scratchpad>/<STEM>.before.md "<path>"
   ```

   Added lines must equal deleted lines. If they differ, a line break was merged or a line was deleted — find and undo that change before anything else. (Plain `git diff --numstat` is only equivalent when the file had no uncommitted changes before this pass.)

2. **Run cspell once more** and account for every remaining unknown word
   *individually*. For each one, say which it is:

   - a foreign-language gloss, or a proper noun left out of the dictionary
     deliberately — fine, name it in the summary;
   - garble you could not read even from the render — fine, but it must
     carry an `<!-- OCR: ... -->` marker at that spot saying so;
   - anything else — not fine. Go back and fix it.

   **Do not call the file done while an unknown is merely "residual garble"
   you looked at once and gave up on.** That judgment is what let ONS_100
   through: its `dehsilbup`/`liated`/`taerg` run was flagged by cspell, read
   as unrecoverable noise, reported, and signed off — when the passage
   was mirrored text that reverses straight back into English. Before
   writing a word off, run `detect_mirrored_text.py` over the file, and ask
   whether the run is garbled *or* merely transformed. Transformed text is
   recoverable; garble is not, and the two look identical until you test.

   That screen had no `docs/screens.tsv` row until #476, which is the same
   failure one level up: the defect is invisible to every other screen here,
   and the screen that can see it was in no worklist, so nothing put it in
   front of the next pass either. It has the `mirrored` row now, and it comes
   **before** the letter rows -- an undecoded run is what every one of them
   reports as residual garble.

3. **Run the mechanical screens** that catch what cspell structurally
   cannot, and resolve or explain each hit:

   ```
   scripts/detect_mirrored_text.py scan "<path>"
   scripts/detect_quote_pairs.py scan "<path>"
   scripts/detect_confused_glyphs.py scan <STEM>
   grep -nE '¥|€|®' "<path>" | grep -v '<!--'
   ```

   `detect_confused_glyphs.py` exits non-zero while anything is outstanding,
   so it doubles as the gate: a clean exit means no mid-word capital, no
   letter-for-digit, no welded range, no bracket-for-a-letter and no
   punctuation-for-a-letter is left unsettled, either fixed or carrying a
   `glyph-ok` marker that says the scan prints it. Where the file has a
   `<stem>.ou.md`, add `detect_word_disagreements.py scan <STEM>`: it is the
   only screen that reports the confusions leaving no trace in the Markdown
   at all, and it proposes the word. It is the one screen here that catches defects cspell cannot
   see *because they are words* — see `references/confused-glyphs.md`.

   `detect_quote_pairs.py` reports five kinds of hit and none is settled
   from the text: a `QUOTES` span says the opener and closer disagree, a
   `SUPERSCRIPT` run says a quote run after a digit is an ordinal or a
   footnote marker, a `QUESTION` hit says a `''` closing nothing is probably
   a `?`, a `MARKER` hit says there are more marks after a period than
   the page prints -- a footnote marker folded into the closer, or a doubled
   closer, and only the render says which -- and a `QMARK` hit says a `?`
   that cannot end its sentence is a closing mark the scan misread. All five
   need the render before anything is edited — see
   `references/quote-pairs.md`.

   `SUPERSCRIPT ordinal` is the one hit the screen can also write: the
   `ordinals` subcommand emits an `apply_edits.py` batch for every run whose
   proving word it recognises (`16''' century`, `22"''July`, `3'" ed`,
   `May 31"`, `the early 6\\* century`), each edit carrying that word so it
   fires only where the evidence is. The `\\*` form is the same superscript
   set as an escaped asterisk rather than as quote marks; the screen reads
   it only where it resolves to an ordinal, because a `\\*` after a digit is
   as often a footnote marker, and those are settled one page at a time. Confirm a sample against a render, then apply the batch
   instead of rendering each one.

## What NOT to do

- Don't remove or merge line breaks — preserve every line break, including mid-sentence ones.
- Don't change a letter's case from context — not to start a sentence, not to make a proper noun look the way you expect. Correcting case is allowed only when you have rendered the page and seen the case actually printed (see Hard constraints).
- Don't punctuate from context — not to finish a sentence, not to restore a mark the OCR "should" have kept. Adding, changing, or removing a mark is allowed only when you have rendered the page and seen what is actually printed (see Hard constraints).
- Don't delete a run of more than 12 consecutive characters without supplying a replacement — leave it and report it instead.
- Don't rewrite prose for style — only fix OCR errors.
- Don't change British spellings to American or vice versa.
- Don't "correct" historical or transliteration variants (e.g., `Maurya` vs. `Mauryan`, `Karshapana` vs. `Kārṣāpaṇa`).
- Don't touch headings, image alt text, or front matter unless they contain obvious OCR garble.
- Don't batch many unrelated edits into a single `Edit` call — one logical fix per call so the user can audit the diff. (`replace_all` on one recurring identical misreading is fine, and so is `apply_edits.py`, which keeps one line per fix and prints each one's diff.)
- Don't add words to multiple dictionaries to be safe — pick the right one.
- Don't append a `glyph-ok` marker past a table row's closing pipe — it becomes an extra column in every row of the table. Put it inside the last cell (see above).
