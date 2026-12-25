---
name: detect-missing-tables
description: Find bordered tables that exist in a source PDF under `~/personal/src/ons-website/static/archive/` but were flattened into prose by `pdfmd`, leaving the `jons/` Markdown file with no table where one belongs — then optionally rebuild the table from the existing OCR layer and insert it at the right place. Use when the user suspects a table is missing from an OCR'd Markdown file, asks to check a file or the corpus for dropped tables, or asks to restore a table from a PDF.
---

# detect-missing-tables

`pdfmd --ocr auto` (see `scripts/build.sh`) does not emit Markdown tables for the bordered tables in this corpus. It flattens them into running prose: column headers run together on one line, then cell text interleaved across columns. The result reads as garble but is not letter-level OCR damage, so `fix-ocr` cannot help and must not be pointed at it.

This skill finds those gaps and, when asked, rebuilds the table. It is the only skill here that **adds** lines to a corpus file — the line-break invariant enforced by `fix-ocr` deliberately does not apply.

## The fact that determines the approach

**These PDFs are scans.** Every page is one full-page image plus an OCR text layer, with `page.get_drawings() == []`. Table borders exist only as pixels.

So every vector-based table finder — pdfplumber's `lines`/`lattice` strategies, Camelot lattice mode, PyMuPDF's `find_tables()` — returns **zero tables on every file in this corpus**. Do not reach for them and do not conclude from their silence that a file has no tables. Detection must work on rendered pixels, which is what the bundled script does.

## Hard constraints

- **`MISSING` and `UNKNOWN` are not the same.** `UNKNOWN` means the screen could not locate an anchor and therefore has *no opinion*; the table may well be present. Never report an `UNKNOWN` to the user as a missing table, and never rebuild one without first rendering the page and confirming by eye.
- **Never trust `rows_ruled`.** Interior horizontal rules are frequently absent in this corpus — rows are often separated by whitespace alone. Column counts come from vertical rules and are dependable; row counts must come from clustering text.
- **Never insert Tier-2 output unverified.** The reconstructed cells come from the same OCR layer that produced the garbled prose, so they carry the same errors. Render the page, read the table, and correct the cells against the image before inserting.
- **Never delete the flattened prose you are replacing without reading it first.** It sometimes holds text the OCR word layer lost — on `IS_001` page 3 it has `WEIGHT` and `Rare` right where the word layer garbles both. Prefer replacing it in the same edit that inserts the table, so nothing is silently dropped.
- **Never drop a figure annotation.** The `*[figure]*` placeholder is the only signal to a reader that artwork is missing, and the comment beside it is the only record of where that artwork is in the PDF. The text next to them is a caption, not the cell's content.
- Do not change the surrounding file. Fixing letter-level garble elsewhere is `fix-ocr`'s job, in a separate pass.

## Workflow

### Tier 0 — screen (default; start here and usually stop here)

```
python3 .claude/skills/detect-missing-tables/scripts/detect_tables.py screen IS_001 [IS_002 ...]
```

Costs ~60 ms/page. Exit status is `0` when nothing needs attention and `1` when any `MISSING` or `UNKNOWN` is found, so it scripts over the corpus:

```
python3 .../detect_tables.py screen $(ls jons/*.md | xargs -n1 basename | sed 's/\.md$//')
```

Output is per detected grid:

- `PRESENT` — a Markdown table of comparable width already follows the anchor. Nothing to do.
- `MISSING` — anchor located in the Markdown, but no table near it, **or only a narrow fragment**. This is the only positive finding.
- `UNKNOWN` — no usable caption above the grid, or the anchor did not match. Needs a human look; it is not evidence of a problem.

`PRESENT` requires the nearby table to have at least `--col-ratio` (default 0.6) of the PDF grid's columns. Mere presence is not enough: `pdfmd` often leaves a mangled two- or three-column fragment exactly where a wide table belongs. `IS_001` page 6 is an 11-column table whose Markdown holds a 6-column scrap — counting that as `PRESENT` silently ends the investigation, which is the worst failure this screen can produce.

If a file reports `MISSING 0` and you are content to leave `UNKNOWN`s alone, stop. That is the intended cheap path.

### Tier 1 — confirm before doing any work

For each `MISSING`, render the page and look at it. This is not optional: it is how you learn the true row and column counts, catch a page-layout false positive, and see which cells span columns.

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py render <STEM> --page N   # then Read the path it prints
```

Never render to a fixed scratch name such as `/tmp/p.png`: parallel agents overwrite each other's image between the write and the Read, and you end up checking the wrong page. Use `render`'s default path (named for stem, page, dpi and clip) and Read the path it prints; put any other scratch file under a folder named for your stem.

`grids` prints the geometry the detector inferred, for comparison against what you see:

```
python3 .../detect_tables.py grids IS_001 --page 3
```


### The cheap path

`rows` writes `file<TAB>label<TAB>page<TAB>@x0,y0,x1,y1` for the findings a
person has to look at, and this screen measures its own regions, so the row
carries the rect rather than words to search for:

```
detect_tables.py rows ONS_181 > rows.tsv
python3 .claude/skills/shared/crop_sheets.py sheets --rows rows.tsv --out ONS_181-tables
```

One sheet of stacked bands instead of a render per finding. A band taller
than 900px is scaled down whole, which answers *is this grid in the
Markdown* but not *what does it say*; raise `--max-band`, or crop that one
region at a higher `--dpi`, when the answer needs reading.

Each sheet now reports what it is worth to look at --
`6 band(s), 1500x4186 -> 561x1567 | ~1172 tok | content at 37% of drawn size`.
A sheet much taller than twice its width is squeezed by the vision budget's
longest-edge cap, so the words shrink to a third of the size they were drawn:
fine for *is this in the Markdown*, useless for reading it. When the note
fires, take its `--per-sheet` suggestion or crop the one band you need.

It also prints `bands` — the gaps between consecutive horizontal rules — and, when the rules look incomplete, a `NOTE`. Both `grids` and `cells` take `--min-frac` for per-page tuning; **never** lower it for `screen` (see *Tuning*).

### Tier 2 — rebuild and insert

```
python3 .../detect_tables.py cells IS_001 --page 3
```

This buckets the OCR words into columns using the vertical rules, groups them into rows, and prints pipe-table lines. On `IS_001` page 3 it recovers the header and both data rows correctly.

Then:

1. Correct every cell against the rendered page. Expect residual OCR errors — that same table yields `T'/EIGHT (grains)` for `WEIGHT (grains)` and `Its re` for `Rare`.
2. **Read the flattened prose you are about to replace — it is often the better source.** On `IS_001` page 3 the prose has `WEIGHT` and `Rare` correct where the word layer garbles both, and carries the spanning row intact. Take structure from `cells`, text from whichever source is cleaner, and settle disputes against the image.
3. Repair spanning cells by hand. A cell spanning several columns smears across them; on `IS_001` page 3 the row "Quarters and eighths of type 2 exist as round coins with only one mark" arrives split across five columns. Markdown has no colspan, so put the sentence in one cell and leave the rest blank.
4. Leave the `*[figure]*` placeholders and their coordinate comments in place (see below).
5. Add the `|:--- |` separator row after the header.
6. Insert at the anchor line the screen reported, immediately after the heading, and remove the flattened prose the table replaces.
7. Re-run `screen` on the file; the finding should flip to `PRESENT`. Rehearse that check on a copy first if the table is a large one: a stem is read against the current directory's `jons/`, so `cp jons/<STEM>.md /tmp/t/jons/ && cd /tmp/t && screen <STEM>` screens the copy and not the corpus file (`docs/running-a-pass.md`, #342).

## Figures in cells

Many tables in this corpus put coin drawings in cells rather than text. Because each page is one flat scan, a figure is not an embedded image object — `page.get_images()` returns only the page scan itself. A figure is detected instead as **ink that no OCR word accounts for**: the cell is rendered, every recognised word box is masked out, and what remains is measured.

A cell holding a figure is annotated with two parts:

```
*[figure]* <!-- figure page=3 rect=441.4,373.9,520.1,405.8 -->
```

- **`*[figure]*` renders.** A reader of the Markdown sees that artwork is missing rather than silently reading a caption as if it were the whole cell.
- **The HTML comment does not render** and records where the artwork lives in the source PDF, so it never has to be located again.

**`page=N` is always the 0-based PDF page index** — the same number you pass to `render --page`, so the newsletter's cover is `page=0`. Never write the folio printed on the page or a 1-based count; the scan's printed "9" is usually `page=8`. `detect_script_garble.py check-markers <STEM>` verifies `figure` and `script-*` markers. The same holds for `table-ok` / `table-deferred`: `screen` matches their `page=` against 0-based page indexes, so a 1-based marker retires the wrong page's finding — `screen` itself is the check for those, not `check-markers`.

The rect is `x0,y0,x1,y1` in **PDF points**, page-relative. Points rather than pixels deliberately: they are DPI-independent, so the stored rect stays valid no matter how the page is later rendered. Detection runs at 110 dpi, but the same rect extracts cleanly at any resolution:

```python
import pymupdf
pymupdf.open(pdf)[3].get_pixmap(dpi=350, clip=pymupdf.Rect(441.4, 373.9, 520.1, 405.8)) \
   .save("figure.png")
```

The rect hugs the artwork — ink projections are trimmed so scanner speckle does not inflate it — and the placeholder is positioned before or after the caption to match the page, since artwork usually sits above its caption but not always.

Both parts are greppable corpus-wide:

```
grep -rn "\[figure\]" jons/          # every cell awaiting artwork
grep -rn "<!-- figure page=" jons/   # with extractable coordinates
```

Leave both in the inserted table. They are the only trace that the cell held anything beyond its caption text.

Two things to know when reading them:

- **A figure decides which row a cell belongs to.** Where rows are separated by whitespace rather than a rule, a figure sitting between two rows' text lines is easy to attribute to the wrong row by eye. The detector assigns it by cell geometry — on `IS_001` page 3 the two coin symbols belong to row 2 (`Wheel-mark or bent-bar type of Gandhara`), not row 1, because they align with row 2's other cells.
- **The count is conservative, and the reason is specific.** OCR frequently hallucinates tokens *on top of* artwork — `iU`, `WW`, `Sx#x` sit over `IS_001` page 5's obverse marks. Those bogus words are masked out like any other, taking the figure's ink with them, so the cell reads as text-only. On page 5 this cost 9 of 31 figure cells their rect. Treat an unmarked cell as unconfirmed rather than proven text-only, and check dense pages against the image. Where the image shows artwork the detector missed, emit `<!-- figure page=N -->` with no rect rather than inventing coordinates.
- **Reject hairline rects.** A band that includes the table's own ruling picks the rule up as figure ink and yields a rect a point or two tall. Filter on `bbox.height`.

Tune with `min_frac` / `min_px` in `cell_has_figure()` if a particular scan needs it; raise them when speckle in a dirty scan produces marks on plainly empty cells.

## Anchors

The anchor is the text immediately above the grid, reduced to its last few words of four or more letters. It does double duty: it is how the screen decides whether a table is missing, and it is where the rebuilt table gets inserted.

A good anchor is a real caption — `['EARLY', 'JANAPADA', 'ISSUES']` for `IS_001` page 3, which resolves to the `# 1 EARLY JANAPADA ISSUES` heading. A bad anchor is the table's own header row; the script flags these as weak and refuses to match on them, because words like `REVERSE` and `NOTES` match many lines. Tables that start at the top of a page have no text above them at all and yield no anchor. Both cases surface as `UNKNOWN`.

## Tuning, and the trap to avoid

Defaults in the script: `THRESH=185`, `MIN_FRAC=0.12`, `EDGE=0.02`, `SMEAR=2`, `DPI=110`.

- **`MIN_FRAC` must stay low.** It is the fraction of the *page* a rule must span to be a candidate. A table often covers well under half its page — the `IS_001` JANAPADA table spans about 38% of its page height — so a threshold of, say, 0.40 makes it *impossible* for that table's vertical rules to ever qualify, and the page silently reports zero tables. Grid coherence is enforced by the extent-overlap test in `find_tables()`, not by this threshold. Lower it, don't raise it.
- **`THRESH` around 185 is stable.** At 160 page-edge scan artifacts survive edge-filtering and inflate the rule count.
- **`DPI` 110 and 150 find the same grids** on the files tested; 110 is 2.5× cheaper, so screen at 110.
- **`SMEAR`** ORs each row/column with its ±2 neighbours so a slightly skewed scan still yields one long run instead of many short ones. Heavily skewed scans need deskewing first.
- **`--min-cols` defaults to 3** to suppress multi-column *page layouts* being read as tables — the `ONS_246` contents page is a 2-column layout that would otherwise register. Pass `--min-cols 2` when you specifically want genuine two-column tables, and expect layout noise.
- **`--min-frac` is a Tier 1/2 flag only.** `grids` and `cells` accept it; `screen` deliberately does not. Lowering it globally does not mainly find new tables — it inflates column counts on real ones and manufactures grids from line artwork. Measured across the four verified files: at 0.06 `IS_005` page 8's hand-verified 7-column governors table reads as **14 columns**, and `7 < 0.6 × 14` flips a correct `PRESENT` into a false `MISSING`; at 0.08 `IS_007` page 9 yields a phantom 3-column grid that is two hand-drawn coin sketches, which the ink-density filter misses because line drawings are sparse where halftone photos are dense. A screen that unions several thresholds inherits every false positive from the loosest one.

### When rules are missing but `--min-frac` will not help

`grids` and `cells` print a `NOTE` when more horizontal ink runs sit inside a grid than became rules. It is advisory — it never changes a verdict — and it exists because nothing in the default output reveals this: the rule count simply looks plausible.

`IS_007` page 6 is the case to understand. It is a 12×10 character chart with 25 rules; the default finds 21, silently merging four label/glyph band pairs, so `bands` reports one 134px band where four bands belong. **Lowering `--min-frac` does not fix it.** The four rules are detected even at the default — as 79–159px fragments, because the handwritten glyphs cross and break them — and `find_tables()` then rejects them for spanning under 0.35 of a 765px-wide table. The threshold that rejects them is the *overlap* test, not `min_frac`.

So when the `NOTE` fires, do not reach for a flag. Read the rule positions off the raw detection and pass them in yourself:

```python
h, v, dims = page_grid(page, min_frac=0.08)
hy = sorted({r[0] for r in h if y0 <= r[0] <= y1})   # extents ignored on purpose
```

Then check the count against the rendered page before using it. This is what page 6's 120 cells required.

Do not confuse the `NOTE` with a defect: it fires on 9 of the 22 grids in the four verified files, and on all 9 the band data genuinely is incomplete. It makes the documented untrustworthiness of `rows_ruled` visible per grid instead of as a blanket warning.

## Several tables on one page

`find_tables()` clusters the vertical rules on their y-extents and returns one entry per cluster, so stacked tables are reported separately.

This matters more than it sounds. Treating a page as a single grid fails in **both** directions, and one of them is silent:

- Two tables whose spans happen to overlap merge into one grid with a blended, meaningless column count — `IS_001` page 7 reported "9 cols" for two tables that are both 10.
- Two tables whose spans do not overlap **cancel out entirely**, because the combined y-span is so tall that no single rule covers half of it. `IS_001` page 4 holds `2 KINGDOM OF KOSALA` and `3 EMPIRE OF MAGADHA` and reported *no table at all*.

If you ever split tables by hand, cluster on the **vertical** rules. Splitting on the largest horizontal-rule gap is wrong: that gap falls inside a table whose rows are tall, not between the two tables.

**Landscape pages are often two logical pages side by side**, which confuses the anchor as well as the geometry. `IS_005` page 8 carries three tables on its left half and a seventh-column governors table on its right; the detector reports one grid covering the left half but pairs it with the *right* half's caption, because both captions sit at the top of the same physical page. Treat a landscape page as two pages and check each half against the render before believing either the column count or the anchor.

A short second table can still be missed when its dividers are only partial-height, as on page 7, where no `min_frac` finds them. Re-run rule detection on a clip of that band alone, with the threshold taken against the **band** height rather than the page:

```python
pm = page.get_pixmap(dpi=150, colorspace=pymupdf.csGRAY, clip=band)
# ... then require runs >= 0.35 * pm.height
```

That recovered its 9 rules and showed it shares the first table's column grid exactly, with two cells merged.

## Flattened prose is a second failure mode

The grid screen asks whether a table sits near an anchor. It never asks whether the surrounding prose is intelligible, so a file can be 260 lines of interleaved garbage and still report `nothing outstanding` — `IS_003` did exactly that, because its `table-deferred` markers suppressed the pages while the flattened text between them stayed in the file, including five bogus 2–4 column Markdown tables built from noise. A reader sees `| 6.3 | 29.3 |` and has no way to know it is not data.

`screen` therefore also reports `FLATTENED n line(s)`. The signal is an **escaped pipe in a non-table line**: `pdfmd` escapes pipes when it renders a bordered table as running prose, so `\|` outside a table row is a direct signature of the conversion failing. Lines that are themselves pipe-table rows are excluded — `cells_by_column()` escapes pipes inside cell text, so a correctly rebuilt table legitimately contains them.

**A pipe that is not residue now has an answer** (#461). Until then this was a pure text test consulting no marker and no exceptions row — `md_markers()` reads `table-ok`, but it is keyed by page and was never shown to this function — so a `\|` the author meant had no route and came back on every pass forever. Two verdicts answer it, and they are different claims. `<!-- double-bar-ok reason=... -->` says the escaped **double** bar is ink the author printed, `docs/ocr-conventions.md`'s notation for the divider a coin legend breaks around, and claims nothing else about the line. A `line-ok`/`line-deferred` naming `classes=tables` says a reader settled this line's pipe some other way — the countermark an author describes as a bar and an arrow is the worked case. Settled lines are reported as `SETTLED n line(s)` rather than dropped, and a marker that has gone `STALE` or is `MALFORMED` is printed in every mode.

It separates cleanly. On `IS_003` before repair: 53 hits inside the corrupt region, **0** in the entire rest of the file; after repair, 0. It also finds residue in files the grid screen calls clean — `IS_001` kept 2 such lines and `IS_005` 11 after every missing table in them was restored. Corpus-wide it fires on about half the files. No figure for it is written here, and it is not in `screens.tsv` either -- `rows` emits only the grid findings a crop has to settle, so the escaped-pipe count lives nowhere but the `screen` output: run `screen` over the corpus and read the `FLATTENED` tail.

A non-zero count makes the file count as outstanding. Pass `--no-flat` to judge on grid findings alone.

## Photographs are not tables

A scanned press photograph has strong rectangular edges and readily yields enough rules to look like a grid — `ONS_146` page 0 is two photos that registered as a 9-column table.

`page_tables()` filters these on **ink density**, rejecting a grid that is more than 35% ink. A halftone photo is dark almost everywhere — that page measures **73%** — while a table is mostly white with thin rules, **6.7% to 12.7%** across this corpus. `grids` deliberately skips the filter, so it still shows raw geometry for debugging.

Text density looks like the obvious test and is the wrong one. It works until you meet a table whose figures OCR could not read: `IS_005` page 12 is a real 13-column table of dense numerics yielding **0.8 words per column**, which a text-density test discards. That silently hides a real table — the same class of failure as a false `PRESENT`, and harder to notice because nothing is reported at all.

## Retiring a finding the screen cannot settle

Some findings are permanent: a continuation page has no caption to anchor, and a correctly flattened multi-up layout can never match the PDF's column count. Left alone they keep a finished file reporting `UNKNOWN`/`MISSING` forever, which trains you to ignore the output — the failure mode this screen exists to avoid.

Write a marker into the Markdown and the screen honours it:

```
<!-- table-ok page=10 reason=continuation of the page-9 table; its rows are in the table above -->
<!-- table-deferred page=14 reason=dense two-up catalogue, ~150 rows of 6pt numerics; not transcribed -->
```

- **`table-ok`** — reviewed, nothing to do. Counted as `RESOLVED`.
- **`table-deferred`** — work is possible but declined. Counted as `DEFERRED`.

They are deliberately **not** the same count. A file that is genuinely finished must not be confusable with one that has merely been parked, and `DEFERRED` is the standing list of work someone could still pick up.

Both suppress every finding on that page, so a page holding two tables needs one marker. The summary then ends with `-- nothing outstanding` or `-- N to review`, and the exit status is `0` only when no `MISSING` or `UNKNOWN` remains — with **2** reserved for "could not reach the scan or the Markdown", so a missing `$ONS_ARCHIVE_DIR` is never counted as a file with no missing tables (#300):

```
IS_003: 9 bordered table(s) >= 3 cols | MISSING 0  UNKNOWN 0  PRESENT 1 | RESOLVED 3  DEFERRED 5  -- nothing outstanding
```

`-v` prints each marker's reason. **The reason is the substance of the marker** — it is what the next reader has to trust instead of re-deriving the judgement, so make it say why, not that.

## Outer borders

A table's outermost verticals often fail vertical-rule detection while every interior divider is found — `IS_003` pages 9-12 each reported 4 columns against a true 6. `find_tables()` recovers them automatically: the horizontal rules span the whole table, so the median of their x-extents gives the missing edges.

A border is only added when the space beyond the outermost detected rule is a plausible column, at least 30% of the typical column width. That stops a page margin becoming a spurious column, and where the borders *were* detected the gap is ~0 and nothing is added — so pages that were already correct stay correct.

If a column count still looks short, the cause is usually the opposite problem: interior dividers too faint to detect, as on `IS_001` page 4's `EMPIRE OF MAGADHA` (7 found against a true 12). Trust the page, and use band-level detection.

## Multi-up print layouts

Some tables are printed several-up to fit a page: `IS_003` page 12 is three side-by-side `No. | Description` pairs, and the detector reasonably reports 6 columns. Reproducing that as a 6-column Markdown table would be wrong — it would pair entry `1a` with `24` and `40`, which have nothing to do with each other. The layout is typographic, not structural.

Flatten these into the logical shape instead (there, a single 2-column list of 72 entries). Continuation pages are the same idea across pages rather than across columns: `IS_003` pages 9-11 are one 67-row table, best written as one Markdown table.

**Both choices make the screen misreport, permanently.**

- A flattened multi-up table trips the `--col-ratio` fragment check, because 2 columns against a 6-column grid looks exactly like the mangled scraps that check exists to catch. `IS_003` page 12 reports `MISSING` even though its table is complete and correct.
- Continuation pages have no caption of their own, so they stay `UNKNOWN` forever — `IS_003` pages 10 and 11 hold rows that live in the page-9 table.

Neither is a defect to fix by loosening the checks; the guards are earning their keep elsewhere. Retire those findings with a `table-ok` marker (see above) so the file can still reach a clean state, and say in the reason why the mismatch is expected.

## When to restore the skeleton instead of the table

`IS_003` TABLE 3 is the case: 673 entries × 11 columns of 6pt numerics, printed two-up on a skewed scan. At 420 dpi the digit pairs 3/5 and S/8 are still not separable, and unlike the `IS_005` page-8 tables there are no column totals to check a transcription against. Transcribing it would mean inventing roughly 7,000 cells nobody could verify.

But the catalogue is not all that was lost. Interleaved through the garbage were the table's **narrative headings** — emperor sections, reign titles, and two prose notes — all in 10pt type, all perfectly legible, and all recoverable. Restoring those and marking each catalogue block with the entry range it stands for turns 263 lines of noise into an accurate document, without inventing a digit:

```
## EMPEROR. KAO TSUNG 1127-1162.

Reign Titles: Chien Yen 1127-1130. Shao Hsing 1131-1162.

*[table: entries 1-14 — PDF page 13, left column]*
```

Read the structure off the page images, not the text layer: the `EMPEROR`/`Reign Title` bands are large enough to OCR badly but recognisably, and the entry ranges come from the first and last `List No.` visible in each column. Getting the boundaries right matters — on page 13 the Kingdom of Ch'i interlude is a **single entry** (15), after which the numbering returns to Kao Tsung's Shao Hsing reign at 16, which the flattened text gives no way to see.

## Known limits

- **Recall is not complete.** A clean screen is evidence, not proof. Known gaps: a table whose dividers are only partial-height (`IS_001` page 7's second table), and one whose column count comes out short because its sub-column dividers are too faint — page 4's `EMPIRE OF MAGADHA` reports 7 columns against a true 12. When the reported column count disagrees with the page, trust the page.
- **A grid needs only one horizontal rule.** The vertical rules already bound the table, and bottom borders are frequently lost at the page edge, so demanding two dropped real tables. This is what lets photographs in, which is why the word-density filter above exists.
- **Dense, noisy scans defeat Tier 2.** `IS_003` page 14 is a catalogue page whose reconstructed cells are unusable. Reconstruct by hand from the rendered image in those cases.
- The screen only knows about *bordered* tables. Tables laid out with whitespace alone have no rules to find and are invisible to it.
