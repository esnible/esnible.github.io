# What a reading gets written back under

`docs/skill-list.md` says which skill finds which defect. This page says what
the repair is supposed to look like once it is found — the corpus conventions
that no screen can check, accumulated from files the user has taken through by
hand (`ONS_046`, `ONS_051`, `ONS_056`, `ONS_065`-`ONS_073`, `ONS_076`,
`ONS_082-083`, `ONS_164`, `IS_027`).

The governing rule is **fidelity to the page, not to correctness**. `pdfmd
--ocr auto` runs an English language model over the image, and that model
silently improves what it reads. Every rule below is a consequence.

## Fidelity

- **Restore the source's own typos.** When a render and the PyMuPDF text layer
  agree that the page prints `walikng`, `Darmstat` or `Husan Shah`, write
  that — not the OCR's cleaned-up `walking`, `Darmstadt`, `Husain`. These stay
  flagged by cspell by design; **do not add them to a dictionary**, which
  would mask the same string everywhere else in the corpus.
- **German titles in the typescript often lack umlauts** (`Goldmunzen`,
  `Falschungen`). That is the source. Don't "restore" ä/ö/ü.
- **Keep the authors' own inconsistencies**, e.g. `(contd.)` beside
  `(cont.d)` in one bibliography.
- **A divider the author printed is not table residue.** Where the source
  prints `‖` mid-translation (OCR'd as `\|\|`, e.g. "the O‖ne"), that is the
  author's typographic convention inside already-correct English. Leave it,
  even though it trips `lint_structure.py`'s stray-`\|` check forever.

### Diacritics cut both ways

The same "the engine normalised it" pattern runs in the opposite direction on
a professionally typeset page. Where the scan is not 1970s typescript and
prints scholarly diacritics, the OCR's English LM strips them: `ONS_073`'s
Hennequin article ("Denominations on contemporary Arab coinage") came out
`girsan / gurus / fulus / darahim / dananir / nisf` where the page prints
`ġiršān / ġurūš / fulūs / darāhim / danānīr / niṣf` — ġ dot-above, š caron,
ā/ū/ī macron, ṣ underdot. Restore what the page prints (render and zoom to
read the marks), including `-an` → `-ān` where the macron is there and *not*
where it isn't, then add the diacritic forms to `islamic-numismatics.txt`.

`fix-ocr`'s `detect_confused_glyphs.py` (the `glyphs` row of
`docs/screens.tsv`) covers only the case where the OCR turned a mark into a
*letter* — `ī`→`T`, `ū`→`Q`, surfacing as a capital inside a lowercase word
(`al-JalTl`, `MansQr`). It does **not** cover a mark the OCR simply dropped,
which leaves a clean real word (`gurus` for `ġurūš`) that is invisible to
every screen. Keep suspecting that in typeset Arabic/Persian transliteration.

**A mark repair is not a dropped-diacritic guess.** `propose_confusions.py`
(`proposals`) has a small set of mark rules — `5`, `$`, `§`, `?` standing for
`ş` in `kuru5`, `kuru$`, `kuru§`, `kuru?` — and those are digit/letter swaps
of the same class as `3.C.` → `B.C.`: the mark is a wrong *character* in the
token, the corpus prints `kuruş` 49 times, and the repair is a letter-level
reading, not a capitalisation or punctuation edit. It is allowed on the
matrix's evidence. The opposite case is the one this page's fidelity rule
guards: `Goldmunzen` → `Goldmünzen` is **not** allowed merely because the
German word "should" carry an umlaut, because the typescript genuinely lacks
it. The test is what the page prints, not what the word should look like; the
matrix's candidate is admissible because it is the corpus's own spelling of
the same token, and a dropped diacritic in a typescript is admissible only
from a render that shows the mark was printed.

**One issue can legitimately mix two conventions for the same names**, when a
table was typeset differently from the prose around it. `ONS_164`'s
TIRMIDH/BALKH succession table prints full macrons — Mas'ūd, Khusrūshāh,
Ibrāhīm, Arslān, Khāqān, Tafghāch — while the surrounding Fedorov article's
typed prose uses a simplified `ü`-for-ū convention (Mas'üd, Khusrüshah,
Ibrahim, Arslan) for the very same rulers. Both are what the page prints. A
pass that normalises one to the other is working from internal consistency
rather than from the render, and is wrong by this repo's own rule — one
`fix-ocr` run stripped that table's macrons to match the prose and had to be
reverted. Re-render the specific page before judging a diacritic mismatch to
be an error.

## Structures the newsletters repeat

### The masthead

The ONS newsletter masthead is a **flattened two-column table**: Secretary
General / Newsletter Editor / Annual Subscription down the left, Regional
Secretaries (General Section / Europe / UK. and Eire / North America) down the
right. The whole `ONS_042`–`ONS_070`+ run leaves it as two or three run-on
prose lines. Rebuilt (done on `ONS_066`, `ONS_069`, matching the `ONS_065`
layout), it is:

- the `Newsletter number NN — Month Year` line (em dash) pulled out above
  everything;
- two headerless `|  |  |` pipe tables, label | name, colons stripped from the
  right-hand labels;
- `Regional Secretaries:` as a plain line between the two tables;
- every section and article heading the mash buried split out
  (`## New Regional Secretary`, `## Members news`, `## <article title>` +
  `*by Author*`).

Render PDF page 0 to disentangle it. Two letter-level fixes recur:
`Mr. -  -  Broome` → `Mr. M. R. Broome`, and `H.F1.` → `H.Fl.` (clean forms
confirmed in `ONS_047`, `ONS_049`, `ONS_060`).

Two interactions to expect, neither a defect:

- `restore-headings scan` will report the rebuilt bold-only heads as
  `OVERSET`. That is its documented false positive for heads with no underline
  or capitals, not a signal to revert.
- **A rebuilt masthead's run-in label italics go.** The page sets the
  left-hand labels bold-italic and the right-hand ones bold roman, but once
  the two pipe tables encode that distinction the cells are written plain
  (confirmed on `ONS_051` and `ONS_056`). So a `restore-italics` pass run
  *before* the rebuild adds a `*Newsletter Editor*` the rebuild then removes.
  Do the restructure first, or expect to drop it.

### "Some recent publications" bibliographies

These flatten into run-on prose. The early newsletters rebuild as a bulleted
list, one entry per line, per `ONS_065`:

```
- *Surname, Init.*, title, venue, date, pages
```

with `*Papers*` / `*Books*` as bold-italic sub-labels. Author names are
italic in the source. Restore initials the OCR word-layer drops (`Hebert,` →
`*Hebert, J.*`, confirmed by render).

Later newsletters keep the list as flowed paragraphs with no bullets — one
entry per blank-line-separated line. There the `restore-italics` job is to
wrap **the attribution span through the comma before the title**:
`*Auge, C., Curiel, R. and Le Rider, G.,*`, `*Morris, G. B. (editor),*`,
corporate authors and all. Italic is the default; `ONS_071` was left
non-italic to match its file, `ONS_073` had them restored. Ask only if the
file is a mess.

The OCR routinely **merges two entries onto one physical line**
(`… London 1980 Becht, G. H., …`). Split at the point the render shows a new
flush-left author, and do it in the `restructure` pass — `fix-ocr`'s
line-break invariant forbids it later.

A reference-key list (`References:`, then `Y. …` `1. …` `2. …`) rebuilds as
the `Y.` line as a paragraph followed by a blank-line-separated ordered list
with 3-space-indented continuations — the same shape as a footnote list.

### Numbered specimen catalogues

`ONS_076`'s Wiggins catalogue of seven Qandahar rupees set the shape: the same
blank-line-separated `1.`–`n.` ordered list with 3-space-indented continuation
lines. A per-entry hand-lettered Arabic margin legend becomes a 3-space-
indented headerless `|  |  |` pipe table nested in the list item, followed
immediately — no blank line — by its `<!-- script-guess … -->`.
`lint_structure.py` tolerates the indented table. Keep the page's own
lowercasing (`illustrated as Fig. I`).

### Coin-description blocks

In the Islamic and Indian articles (`ONS_071` Deyell & Goron is the model) a
catalogue entry flattens into: a dimension line read as a bogus heading
(`## AV, 31 mm …`), a `# Reverse.` / run-on `Obverse.` label pair, a wall of
reversed Arabic interleaved with clean printed transliteration, a
`## Margins: …` line, then the footnotes. Rebuild as:

- a plain dimension line;
- `*[figure]*` for the coin drawings;
- the legend as a label line (`Reverse.`) plus a headerless `|  |` pipe table
  of `| <arabic> | <transliteration> |`.

Use `script-ok` when the page prints the transliteration right beside the
hand-lettering, as Deyell does; `script-guess` otherwise, and `script-guess`
even on a side-by-side block when **one** Arabic word is missing from the
printed transliteration (on `ONS_073`, جلوس / *julus*). An author's
hand-lettered legend reproduction with no printed transliteration at all
(Speight and Goron on `ONS_071` p3) is still body text to transcribe, not a
plate — `script-guess spellcheck=fail` — and visible divider strokes stay as
`|` on the non-table line.

A short side-by-side `Obv.`/`Rev.` legend pair rebuilds as a three-column
headerless table, `| Obv. | <translit> | <arabic> |`.

Two-column footnote lists (`1 2 5 6 7 | 3 4`) flatten to one logical `1.`–`n.`
sequence.

### Footnotes

Body reference markers are superscript-digit glyphs appended to the word
(`Kappelhof⁷`, `specimen²`), which the OCR turns into a stray `'`, `?` or
`\*`. The footnote list is numbered paragraphs, `1. …` `2. …`, and the OCR
drops the marginal numbers entirely. Both halves have to be read off a render
of the page — the superscripts in the body and the left-margin numbers in the
list. See `ONS_046` and `IS_027`.

## Foreign script inside a rebuilt structure

- **An inline hand-drawn legend set mid-sentence** (the Nagari coin legends in
  `ONS_082-083`'s Dhar prose) gets the standard script transcribed inline for
  the author's own romanised reading, plus a `<!-- script-guess -->`. Because
  the marker's target is the previous content line, split the sentence into its
  own one-line paragraph with the comment immediately after it and no blank
  line between. `lint_structure.py` then WARNs "non-Latin glyph in an English
  prose line"; that WARN is expected here.
- **Hand-lettered CJK legend rows**, which `pdfmd` tends to emit as bogus
  `# ` Arabic headings, get standard Han in a headerless `|  |` pipe table
  plus `script-guess`.
- **`spellcheck=` by script.** `spellcheck=n/a` for a verifiable CJK idiom
  (状元及第, 江山共老), `spellcheck=fail` for an unverifiable string. cspell
  ignores CJK entirely; Devanagari tokens (संवत, सरकार) do flag, and that is
  expected — don't dictionary-add them.

### An underline is apparatus, not decoration

Some articles underline the graphemes their authors reconstructed from an
effaced original, and say so in a footnote -- `ONS_201`'s endnote 6 reads "The
effaced fragments of the Arabic text reconstructed by us are indicated by
underlining." That is the author's apparatus and it carries meaning the reader
needs, so it is transcribed, not dropped. `<u>` is the notation; three files
already use it.

**Underline a whole word only.** Where the page underlines part of one --
`ONS_201` page 16 rules the first four letters of `الامر` and leaves the final
`ر` clear -- record the extent in the marker instead. An inline tag inside an
Arabic word breaks its letter joining in the rendered HTML, and a word that
renders disjoined is a worse loss than a missing rule.

### `check-markers` cannot score an Arabic-only line

The page-matcher scores a marker against the scan's **text layer**, and in
this corpus a page carrying Arabic typically has no Arabic in that layer at
all -- `ONS_201` pages 15 and 16 and `ONS_202` page 12 each hold a few
thousand characters and not one Arabic codepoint. So a correct transcription
*removes* the ASCII the matcher was scoring on, and the marker beside it goes
`MISMATCH`.

It has happened twice: writing the reverse stack over `# UOY`, and adding a
central legend the OCR had dropped. Both times `page=` was right and the
heuristic was wrong. Confirm the page the other two ways -- the `page-start`
markers, and what the reader actually rendered -- and say so in the marker, so
the next person does not re-render the page to reach the same answer.

## Pages are counted from 0

**Every page number in this corpus is 0-based**: every `page=` in a marker,
every `--page` and `--clip` argument, every `page` column in a `rows` file, and
every `pN` a screen prints. The first page of a PDF is `page=0` and prints as
`p0`. There are no exceptions, so a number copied out of a screen's output can
be pasted into a marker, or handed to `render --page`, without arithmetic.

The rule was not always kept, and #307 closed the two gaps.
`detect_headings.py` used to store pages 1-based and subtract 1 at each of the
four places that consumed the number, so the only value reaching a reader
unconverted was the `pN` label in `scan` — which therefore disagreed with that
script's own `rows` column and with the `head-ok page=` a reader then had to
write. `detect_italics.py` was 1-based end to end: self-consistent, and it
writes no marker, but its `pN` handed to `render --page` landed a page early.
Both now count from 0, as `corroborate_heads.py` and every other screen do.

Note that a **Markdown line** number is 1-based, as an editor shows it, and
that is deliberate: `md line 363` and `p13` in the same row of output are
counted differently because they are read in different tools.

The printed folio on the page is a third number again, and matches neither —
an article may open on printed p.8 while sitting on 0-based page 8 of a PDF
that also holds a cover. Where a reason string needs the printed number, say
which it means, as `printed p.8, pdf page 8` does.

## Where a marker goes

A marker's *line* is what the screens read. `detect_marker_noise.py` and
`detect_confused_glyphs.py` both match `glyph-ok` with a line-scoped regex, so
a marker settles only the traces on the line it sits on. Where in that line it
sits is free — **except on a pipe-table row**.

**On a table row a `glyph-ok` marker goes inside the last cell, before the
closing pipe.** Appended past the closing pipe, the way it is written on a
prose line, kramdown reads it as one more cell and then pads every other row
in the table to match, so the table renders with a blank extra column and a
blank extra header:

```
| 29 | 63 | AU 1.53 | 12:00 | Milne (1930) | … above bust | <!-- glyph-ok … -->   ← 7 columns
| 29 | 63 | AU 1.53 | 12:00 | Milne (1930) | … above bust <!-- glyph-ok … --> |   ← 6, correct
```

The comment itself is invisible in HTML, so the damage shows only as a band of
empty space, and nothing in the toolchain reports it: `lint_structure.py`
checks a table's separator row, the blank lines around it and the line it
touches, but never that its rows agree on a column count. `ONS_171`'s
`Table 1: The Collection` rendered seven columns under six headers this way,
and its two Qarakhanid regnal tables five under four.

`script-ok` and `script-guess` on a table are the other convention and stay
that way: own line, immediately after the table, no blank line between (see
Numbered specimen catalogues and Coin-description blocks above). Sitting
outside the table, they add no cell.

**In prose, a `script-*` marker goes on the legend's own line, appended
inline.** `detect_script_garble.py` resolves an inline marker against the line
it sits on and a stand-alone one against the previous *content* line, so a
marker one block below the script it documents resolves the wrong line. This
was slack until #294 — Greek, Kharoshthi and Tibetan raised no `RAW` finding
at all, so a marker for one of them could sit anywhere and resolve nothing
without anybody noticing — and `ONS_169` is what it cost: six legends that
were read, transcribed and marked in #297 came back as fresh findings the
moment those scripts entered `RAW_BLOCKS`. Appending the marker to the
legend's line keeps the printed paragraph intact just as well as putting it
after the paragraph does, and it is the placement that survives a widening of
the screen.

## The marker vocabulary

A marker in the wrong vocabulary is **silently inert**. It is not rejected, not
warned about, not logged — the screen simply does not match it, and the finding
returns on the next pass as though nobody had looked. The cost of that is a
re-read of a page that has already been read, which is the most expensive thing
a pass does. The matching rules are not guessable from the markers themselves,
so they are written down here, once (#445).

This table is the reference. Each skill's own page keeps its worked examples
and the argument behind its markers; what is here is what a marker claims, how
far the claim reaches, and what makes it fail.

**Scope** is the question "what does this verdict cover?", and it is the column
to read first — the commonest mistake is writing a marker whose scope is
narrower or wider than the thing you settled.

| marker | claims | scope | required | honoured by |
|---|---|---|---|---|
| `page-start` | this is where a PDF page begins in the Markdown. **Not a verdict** — it is structure, and the thing every `page=` is counted against | a page boundary | `page=` | `shared/page_markers.py`, and through it the screens that place a finding on a page |
| | page 0's marker is the exception, written rather than found: its boundary is the top of the file, which a start-only scheme records nowhere, and an index entry citing that page has nothing else to be keyed to (`tools/add_page_anchors.py`) | | | |
| `script-ok` | a foreign-script legend, transcribed and corroborated | the span, or the page where no `rect=` is given | `page=`; `rect=` where a screen needs the place | `detect_script_garble.py`; also read by `detect_figures.py`, `detect_headings.py`, `detect_rare_clusters.py` |
| `script-guess` | a plausible reading nobody has corroborated | as `script-ok` | as `script-ok` | as `script-ok` |
| `script-deferred` | real foreign script, transcription declined | as `script-ok` | as `script-ok` | as `script-ok` |
| `script-unchecked` | legible in a `fix-ocr` tile, but the page was never rendered. **The one marker that keeps a file off a clean screen** until somebody confirms it | the span | `page=` | `detect_script_garble.py`, `detect_figures.py` |
| `script-removed` | a run the PDF's text layer has and our Markdown lost | the span | `page=`, `rect=` | `detect_script_garble.py` counts it `REMOVED`; `detect_eaten_damage.py` and `detect_figures.py` read it |
| `glyph-ok` | the token is what the page prints | the named token, wherever it occurs **on this line** | the token | `detect_confused_glyphs.py`, `detect_word_disagreements.py`, `detect_rare_clusters.py`, `detect_marker_noise.py`, `propose_confusions.py`, `garble_tiles.py` (#521) |
| `glyph-deferred` | the token is wrong, the repair is declined | as `glyph-ok` | the token | `detect_confused_glyphs.py`, `detect_marker_noise.py`, `detect_rare_clusters.py`, `detect_word_disagreements.py`, `garble_tiles.py` |
| `source-typo` | the **page** is wrong and the file is faithful to it | as `glyph-ok`, or the line when it carries no token | the token, or nothing | as `glyph-ok` |
| `table-ok` | the grid on this page was reviewed and there is nothing to do | the page | `page=`, `reason=` | `detect_tables.py` |
| `table-deferred` | a real table, transcription declined | the page | `page=`, `reason=` | `detect_tables.py` |
| `head-ok` | a heading finding read and rejected. **Which screen it answers is decided by a field it does not have** — see below | the head, or the line | the quoted head; `page=` *only* for `detect_headings.py` | `detect_headings.py` **or** `detect_section_heads.py`, never both |
| `figure-unchecked` | a figure somebody noticed in passing and nobody has looked at | the figure | `page=` | `detect_figures.py`, `detect_wordless_heads.py` |
| `boundary-ok` | a lost-boundary finding read and rejected | the join, keyed `before+after` | the key | `detect_lost_boundaries.py` |
| `split-ok` | a split-word run read and rejected | the run, keyed on its own tokens, **file-wide** | the key | `detect_split_words.py` |
| `line-ok` | this line was read against the page and is right | the line, keyed by content hash | `sha=`, `classes=` | whichever of `words`, `glyphs`, `clusters`, `lists`, `tables`, `other` the marker names |
| `line-deferred` | this line was read; the work is real and declined | as `line-ok` | as `line-ok` | as `line-ok` |
| `double-bar-ok` | the escaped double bar on this line is ink the author printed, not residue from a flattened table. **Claims nothing else about the line** | the double bar alone | `reason=` | `detect_tables.py`, `lint_structure.py` |

### No pipe in a marker, ever

A marker is an HTML comment and must compile to one. **`|` is a table
delimiter**, and kramdown decides table-ness per block: a one-line paragraph
containing a pipe is read as a table row, so a marker appended to such a line
is cut in half at the pipe, its `<!--` escaped, and both halves printed on the
published page. That is how 30 markers came to be rendered as body text across
20 pages (#503) — pass verdicts, subagent reading notes and dpi, shown to
readers.

So, in a marker body:

* where the marker names **several things** — `split-ok`, `head-ok`,
  `boundary-ok` — they are separated by **`+`**, which no Markdown construct
  claims. The readers still accept `|` so that no marker written before #503
  goes `STALE`, but nothing writes one.
* where a pipe is **prose** — a `reason=` describing a two-column layout —
  write `/` or spell it out. A divider stroke the page prints is still `|` in
  the *text*; this rule is about the inside of a comment.

The second half of that defect is indentation. kramdown reads a four-space
indented block as code and escapes everything in it, markers included — the
trap `tools/add_page_anchors.py` already records for anchors. A marker must
not sit on an indented line.

Prove it after a build, not by reading:

```sh
bundle exec jekyll build --destination /tmp/site
grep -c '&lt;!--\|&lt;!–' /tmp/site/jons/*.html | grep -v ':0'   # must print nothing
```

Match the **comment opener**, not `&lt;!`: three files print a `<!` the OCR
left in the body text (`fi <!- (in/at)` on `ONS_153`), which kramdown escapes
correctly and which a looser gate reports as a leak. And match `–` as well as
`--`: kramdown turns a double hyphen into an en dash, so a leaked marker
arrives as `&lt;!– split-ok …`.

and before one, over the Markdown alone:

```sh
python3 -B tools/check_marker_render.py --all
```

### Four rules that are in the code and in no marker

1. **`script-*` needs a `rect=` for one screen and not for another.**
   `detect_headings.py` honours a `script-ok` only as `page=N rect=…`; a bare
   `script-ok page=29` it ignores deliberately, because `detect_figures.py`
   lets a rectless marker cover its whole page, and honouring that here would
   blind the heading screen to every head on that page. The same marker is
   live for one screen and dead for another, by design, and nothing in the
   marker says so.
2. **`head-ok` is told from its sibling by the *absence* of a field.**
   `detect_section_heads.py` matches `head-ok` with a negative lookahead for
   `page=`. A `page=` makes the marker `detect_headings.py`'s; no `page=`
   makes it `detect_section_heads.py`'s. Write the field you did not mean and
   the marker silently changes owner.
3. **A word marker does not settle a `GLUE` finding.** That tier of
   `detect_word_disagreements.py` is about the separator between two words
   both encodings agree on, so a verdict about a word is not a verdict about
   it.
4. **Token edges.** `glyph-ok Farshi` did not match its own finding
   `'Farshi'` until `edgeless()` was added, which strips a quote at a token's
   edge and never inside one, because `al-Mada'in` needs the inside one.

### What `classes=` reaches, where it is not obvious

Three of the six names answer questions #447 raised and asked to have settled
out loud rather than left to fall out of an implementation.

**`glyphs` is one screen, not one row.** `detect_confused_glyphs.py` drives
six rows of `screens.tsv`, and `classes=glyphs` settles the line for all of
them. A reader who says the letters on this line are right has settled the
letters; asking them to name six rows would be asking them about the table
rather than about the page.

**`words` retires a `GLUE` finding, and a word marker does not.** The word
marker does not because it names a word and `GLUE` is about the separator
beside it — the whole reason `glyph-ok 'Bull` must not retire
`Elephant/ Bull`. A line verdict is not about a word: the reader had the line
in front of them, separators and all. If it did not reach `GLUE` it would be
a `glyph-ok` with extra fields.

**`other` has to be asked for by name.** It is the bucket for a check in no
screen family — `lint_structure.py` is the one that exists — and its scope
cannot be enumerated, so nobody should get it by default.

A verdict does **not** compose with a token marker on the same line. A line
marked checked that also carries a `glyph-ok` is two markers saying
overlapping things, and the narrower one is then doing nothing; write one or
the other.

### The two scopes that were missing, and the one spelling that reads as neither

Everything above `line-ok` scopes a verdict to a **token** or to a **page**,
and `docs/exceptions.tsv` scopes one to a **class**. A human reads none of
those: a person with a crop sheet in front of them reads a *line*. `line-ok`
and `line-deferred` are that scope (#447, #461), and they are the only markers
here keyed by a **content hash** rather than by the thing they name — a line
number would not stop matching when text is inserted above it, it would start
vouching for a different line.

`double-bar-ok` is the other new one and is deliberately **not** a line
verdict. It exists because the claim it makes is narrow and a `line-ok` would
have been a lie: the reader settled the bar, not the line.

**`list-ok` is in this corpus and is read by nothing.** One marker, carrying a
full page read — five footnotes split against the printed list, three terminal
periods restored, a source typo identified by name. Nothing in the repository
has ever matched that spelling, so none of it has ever retired a finding.
It is the defect at the head of this section, in the wild, and it is left in
place because its prose is worth more than the spelling costs. Write
`line-ok classes=lists` instead. `tools/test_marker_vocabulary.py` now fails
on any new verdict-shaped spelling that this table does not list, so the next
one is caught at the point it is written.

### When a marker is doing nothing, the screen says so

A marker whose key no longer matches is **`STALE`**; one in a shape the screen
cannot read is **`MALFORMED`**. Both are reported rather than ignored, because
a verdict that quietly does nothing is indistinguishable from one nobody ever
wrote. A screen that honours a marker and does not report its faults is the
silent-inertness defect with an extra step.

Not every screen manages this yet. The letters family reports `STALE` since
#446; the two heading screens always have; `line-ok`'s readers do. Where a
screen is silent, a marker it cannot read is still inert and still costs a
page.

## Recording a finding you have read and rejected

A screen holds no state. A finding read against the page and **rejected** comes
back on the next run with nothing to say it was ever settled, so the file's row
in `screens.tsv` never reaches zero and the next pass re-renders the page to
re-derive a verdict somebody already reached. That render is the budget, so
writing the verdict down is not bookkeeping — it is the saving.

Which marker, and what it covers, is *The marker vocabulary* above; this
section is about choosing between them and about the fourth route, which is
not a marker at all.

`detect_rare_clusters.py` reads two of those rows and is the one screen here
with a *fourth* way to retire a finding, which is worth knowing because it is
the commonest one: its findings are spellchecker unknowns, so **a legitimate
rare word retires by being added to a dictionary**, with no marker at all —
the token stops being unknown and is never scored again. Reach for `glyph-ok`
or `source-typo` there only where the page really prints what the file holds,
and for the `script-*` family only on its all-capitals tier, where the finding
is a legend rather than a word. The dictionary route has its own cost and its
own screen: an entry admitted to cover garble masks that garble corpus-wide
(#305, `clean-dictionary`).

`head-ok` is the newest and splits by whether it carries a page:

```
... a *Bibliography* a list of *Collections*.  <!-- head-ok Catalogue+Bibliography reason=prose naming a CD-ROM's own sections, not folded heads -->
... <!-- head-ok BACIA page=20 reason=a legend, already encoded as Greek at md 909 -->
```

**With `page=`** (0-based — see *Pages are counted from 0* above) it answers
`detect_headings.py`, whose findings are anchored on a line of the scan.
**Without** it, it answers `detect_section_heads.py`, whose findings are
anchored on a line of the Markdown. The two share the name and the `headings`
row, and that is how each knows which markers are its own; several heads to one
marker, separated by `+`. The text is the head **as the screen prints it** —
the scan's `BACIA`, not our `ΒΑΣΙΛ` — because that is what the finding is about.
Either marker may be appended to the line it excuses, as above, or set on its
own line just before it: both screens blank every comment to spaces before they
read a line, so neither can change the text it is a verdict about. The
page-bearing one could not, until #343 — appending it there deleted the finding
it names instead of settling it, and then reported itself `STALE` for good.

`script-removed` is the odd one in the table, and the only marker here that
**must** carry `page=` and `rect=` -- every other one *may*, and the section
below is about why it should. Every other marker records a verdict about
text that is still in the file, so the line it sits on is the record. This one
records a run a pass **deleted** — strokes `pdfmd` read as words where the scan
has none, the inscription on a photographed object appended to a neighbouring
paragraph (`jons/ONS_109.md:194`). Its subject is gone, so the rect is all that
is left to render again, and a reader who thinks the deletion was wrong has
nothing else to go on. The rect is load-bearing a second way:
`detect_figures.marked_pages()` reads a **rectless** marker as covering its
whole page, and eleven rectless photo markers blanketing `ONS_150` pages 14-16
is how a three-page eaten catalogue went unreported (#314). A removal marker
must not inherit that, so `detect_script_garble.py screen` reports one without
both fields as outstanding work. It retires no line: the garble it excuses is
not in the file, so it has no finding to settle and must not silence the
content beside it.

A marker that matches no finding is reported `STALE`, on stderr, in every mode
including `fix`. That is the one way this fails: the text it excused is gone, so
the verdict guards nothing and wants re-reading.

### Say where it was read: `page=` and `rect=`

A verdict is a claim that somebody looked at a place on the page, and until
#450 the markers recorded everything about that claim except the place. What
they recorded instead was a token and the Markdown line it sat on -- and
`pdfmd` flattens a whole printed paragraph onto one line, so on this corpus
that line can be two columns of print. #449 measures the cost: break ONS_163's
paragraphs into printed lines and **126 of its 154** `glyph-ok`/`source-typo`
markers are left on a line that no longer holds their token. A coordinate
survives that; a token-and-line anchor does not.

So a verdict marker carries where it was read:

    <!-- glyph-ok Harrisons page=0 rect=42.5,643.8,107.5,658.4 reason=... -->

* **`page=` is 0-based**, as every page number in this corpus is -- see *Pages
  are counted from 0* above. A number out of a screen's `pN` goes in without
  arithmetic; a number out of a reader's prose does not, because the crop-sheet
  briefs print `p<n+1>`.
* **`rect=` is PDF points, `x0,y0,x1,y1`**, the frame
  `detect_headings.SCRIPT_RECT_RE` already parses and `script-*` already uses.
* **One box per token, not per line.** A box over every token on a Markdown
  line is a box over the flattened paragraph, which is the anchor this is
  replacing. Where a marker names several tokens the box is the first of them,
  and the rest want markers of their own: the cost of the convention is the
  marker count, and ONS_163's backfill went from 120 grouped markers to 152 for
  exactly that reason.
* The box is tight on the token -- the text layer's own word box -- except on
  ONS_163, whose rects were read off the tiles the letters pass cut, and a tile
  is the span with one word either side. Both are in the same frame and both
  name the site; the second is simply wider.

**A class subject carries no box, and must not be given one.** `glyph-ok WELD`
and `glyph-ok quote-star` settle every occurrence of that class on their line
(`detect_confused_glyphs._glyph_ok` consults a subject as `tok in settled or
label in settled`), so there is no one site to point at. Giving such a marker
the line's box would quietly reinstate the per-line anchor; narrowing it to a
literal token would change what it settles, which is a decision for a pass that
has run the screen. `tools/verdict_rects.py scan` counts them.

#### A `rect=` is not an oracle

The coordinate comes from the PDF's own text layer, so handing it back to
PyMuPDF as a clip proves only that the layer agrees with itself. Where the
layer is unregistered to its own page image -- #448's exact failure, and
#417's nine drifted boxes in seventy-one -- the clip returns the token and the
box is still a printed line off the word. **Do not use a `rect=` as ground
truth for any screen that also reads the text layer**, which is all of them.

Two programs check a box against something the layer has no say in:

* `tools/render_rect_overlay.py` draws every marker's box on the page it names
  and writes a PNG. Until it existed no rect in this corpus was checkable by
  eye at all.
* `tools/check_rect_band.py` crops the band at native dpi and reads it with
  tesseract. The reading does not come from the layer, so it tests the geometry
  and the token together, and it is CPU rather than tokens -- the crop is
  thrown away and only the verdict kept.

Run the second after any backfill, and the first on what it reports.

### When the verdict is about a class: `docs/exceptions.tsv`

A marker is line-scoped, and some verdicts are not. `ONS_169`'s bibliography
labels are 71 findings of a single fact — the second encoding reads section I's
Roman numeral as the digit 1 — and 71 markers recording it would be worse than
the one row that does. Some cannot be written at all: a comment inside a pipe
table row adds a column (above), which is why `ONS_164`'s macron convention is
a row and not a marker.

So `docs/exceptions.tsv` holds the per-class verdicts, keyed by file and screen,
with a verdict vocabulary (`ours`, `unfixable`, `deferred`) rather than a flat
ignore-list. The loader is `.claude/skills/shared/exceptions.py` and is generic:
the table is ONS knowledge and stays on the `docs/` side, so another corpus
starts with none. Read the table's own header for the columns.

**One screen inverts that preference, and it is a decision about the corpus
rather than about the mechanism.** `detect_eaten_damage.py`'s rejected
findings go in the table even though each is a single site a marker would fit,
because there are over a thousand of them (#314): a marker apiece would put scores of
comment blocks into some files, every one of them about text that was *never
missing*. The `jons/` Markdown is read by machines as well as people now, and
a file is a better input to the next reader — human or otherwise — with the
rejections beside it rather than inside it. Two things make the trade cheap
here: the screen's findings key on the **PDF text layer**, which no later pass
rewrites, so the pattern cannot drift the way a Markdown-keyed one could; and
the other half of that screen's vocabulary still writes to the file, because
`script-removed` records a deletion that really happened and a repair belongs
in the file it repairs.

**Every screen in `screens.tsv` can now be told.** Until #521 seven could not:
`tiles`, `italics`, `italics-ambiguous`, `punctuation`, `severed`, `figures`
and `quotes` read neither this table nor any marker, so a third of the table's
findings had nowhere to send a rejection and those rows could never reach zero
— whatever the verdict beside them in this file said. Each reads the table
now, and `garble_tiles.py` also honours a `glyph-ok`, `glyph-deferred` or
`source-typo` naming the token on its line, which it previously did only
inside `if foreign(tok):` — so on a Latin-script file every finding it
produced reached no route at all. What each screen matches a row's `pattern`
against differs, because a finding differs: our own reading for `tiles`, the
italic run's text for the two `italics` rows, both sides of the break for
`severed`, the anchor's tail for `punctuation` and `quotes`, the row label
for `figures`. Each screen's `settle` docstring says which, and says
whether it has a page to check a `page:N` scope against — `punctuation`,
`severed`, `quotes` and `mirrored` read the Markdown alone and have none, so a
page-scoped row reports `STALE` there rather than quietly widening to the file.

New markers for these — `severed-ok`, `italic-ok`, `punct-ok` — were
considered and **declined**, not missed. They would be more faithful to how
this corpus records a reading, since the verdict would sit beside the text, and
they are a bigger change: a row each in *The marker vocabulary* above, and the
trap `restore-headings/SKILL.md` records, that a screen must blank
`<!-- ... -->` before classifying or the marker changes the text it is a
verdict about. The route they would open is open; whoever wants the verdict
beside the text can still add them.

Prefer a marker every time one will do — it cannot drift from the text it
judges. And note what neither mechanism does: **the count is not reduced
silently.** `screens.tsv` carries an `excepted` column beside `rows`, and
`survey.py show --file <STEM>` prints each settled verdict with its reasoning,
so a number that fell by 71 can be told from 71 repairs.

There is one thing neither mechanism may be used for, and it is worth stating
beside them: **a region no screen reported cannot be excused.** Both a marker
and an `exceptions.tsv` row record a verdict on a finding, and a verdict is a
claim that somebody read the page. Where the `words` screen's second encoding
has no counterpart for a stretch of our text, it reports nothing there — see
the `blind` column of `screens.tsv` (#362) — and that silence is not a finding
to settle but a part of the file nobody has screened. Writing a marker against
one would be excusing text no one has read, which is the single thing this
whole apparatus exists to prevent.

## Figures

When `pdfmd` emits no marker at all for a plate, the chosen form is a bare
marker with no coordinates, leaving the rect for a later pass:

```
*[figure]* <!-- figure page=N -- caption -->
```

`ONS_082-083` was done that way. `ONS_081` used estimated `rect=` values
instead; ask which the file should get.
