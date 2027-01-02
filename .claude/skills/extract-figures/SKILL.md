---
name: extract-figures
description: Turn a `jons/` file's `<!-- figure -->` markers back into pictures — cut each illustration out of the page scan at 300 dpi, write it under `assets/figures/<STEM>/`, and put an `![](...)` into the Markdown where the `*[figure]*` placeholder is. Also covers settling the rects first (measuring the ones that have none, pulling the loose ones onto the drawing, and bounding them by catalogue row), and rebuilding a caption strip that `pdfmd` flattened into a two-row table of drawings-over-captions. Use when a file's figures are marked but not shown, when a published crop cuts a drawing or reaches into the row below, or when a figure's caption has become a sentence.
---

# extract-figures

`scripts/build.sh` ran `pdfmd` with no image handling at all — the comment at
the top of it says "Markdown without images" — so every drawing, plate and map
in the corpus survives only as a `<!-- figure -->` marker saying one was there,
with a `*[figure]*` placeholder in the text. This skill turns those markers
back into pictures.

The program is `tools/extract_figures.py`; its module docstring holds the
measured reasoning (what a figure is stored as, why 300 dpi, why a `rect=` is
not believed) and
is the reference for the flags. This page is the order to work in and the
judgement each step needs.

## The order

```
tools/extract_figures.py measure  <STEM> [--windows F]   # markers with no rect=
tools/extract_figures.py refit    <STEM> [--bands F]     # rects that do not fit
tools/extract_figures.py rects    <STEM> --from F        # splice the accepted ones
tools/extract_figures.py extract  <STEM>                 # write the image files
tools/extract_figures.py sheet    <STEM> --out F.png     # review them on one page
tools/extract_figures.py link     <STEM>                 # put ![](...) in the text
```

`measure`, `refit` and `rects` are only for settling the rects. Once they are
settled, `extract` → `sheet` → `link` is the whole job, and `link` is
idempotent: re-running it refreshes a stale `width` rather than duplicating
the image.

## Step 1 — settle the rects

A `rect=` in this corpus was recorded to say *a figure is here*, which is a
weaker claim than *this is where to cut* (`docs/ocr-conventions.md`: "a rect
is not an oracle"). Expect to spend most of the pass here, and expect five
shapes of trouble.

**A marker with no rect at all.** `measure` finds the ink. Where it cannot —
a symbol in a dense catalogue cell, a mark among its neighbours — give it a
search window in `docs/figure-windows/<STEM>.tsv`, one `name<TAB>x0,y0,x1,y1`
line apiece, read off a render.

**A rect that is loose.** `refit` relabels the ink inside the rect plus a
little padding, keeps the component that already holds most of the rect's ink
(the *anchor*) and anything with a large enough share of itself inside, and
reports rather than proposes a shrink past `--floor`. Review every held-back
proposal: `--floor 0` prints them all, and a side-by-side of now-against-
proposed answers each one in a glance.

**A rect that reaches into the next row.** `refit` alone cannot fix this, and
the reason is worth knowing: a rect that is already too deep contains the
intruder *whole*, so the share test counts it as part of the figure. Supply
the row boundaries with `--bands` (`docs/figure-windows/<STEM>.bands.tsv`,
`page<TAB>y0,y1`). The window is then clipped to the band the rect's middle
falls in, so a figure may be as tall as its row and no taller.

**A heading set directly above the figure.** The mirror of the case above,
and `--bands` is no help for it: the intruder is above the drawing, not
below, so a band wide enough for the one is wide enough for the other. A
plate that heads each column (`FIG. II`, `FIG. III`) puts a rule-underlined
line two or three points over the drawing, and an estimated rect holds it
whole, so the share test keeps it. Watch the right edge as well as the top —
a heading wider than the drawing it names drags the rect out sideways with
it. Hand-set these in `<STEM>.fixed.tsv`, with the top edge in the blank band
between the underline and the ink. Note that a heading already written into
the Markdown — a table's column header, a `##` line — would be said twice if
the crop held it too.

**A drawing whose outermost element is faint and detached.** `refit` keeps
the anchor component and whatever overlaps it, and `Scan.blob` joins strokes
only within about a point. So an element drawn separately and lightly — the
pencilled circle outside a coin's dotted border, a sketched frame, a shadow
line — is its own component, does not overlap the anchor, and is dropped.
The rect comes back a few points inside the drawing, which reads as a flat
chord across a curve at reading size and is invisible on a contact sheet.
Suspect it whenever `refit` proposes a *shrink* on a side where you can see
ink: measure the ink extent yourself and hand-set the rect. Do not blame the
threshold first — on the plate this was found on, the masked page and the raw
page agreed on the extent to a tenth of a point.

### Reading the bands

Expect to read them by eye, and say so in the file's header comment. Two
automatic sources look promising and are not reliable:

- **The ink projection.** Cutting the page's horizontal ink profile at its
  blank lines works on a ruled table. It fails wherever the drawings of
  adjacent rows touch, which in a hand-set catalogue is common — and it fails
  silently, returning several rows as one deep band.
- **The printed row numbers.** The text layer has them where tesseract read
  them, which can be a minority of the rows.

Set each boundary midway between the foot of one row's drawings and the top of
the next, and **check the rows that nearly touch**: a taller figure in the row
below can reach up past where a glance at the row would put the line.

### What `refit` must not touch

`--skip` a figure whose own drawing *is* a long thin frame — a map, a bordered
plate. The rule mask exists to keep table rules out of a crop, and it removes
exactly that frame, after which `refit` crops the figure down to its contents.
Such a rect is hand-set; keep it in `docs/figure-windows/<STEM>.fixed.tsv`,
which is the `rects --from` format, so re-running the pass restores it.

## Step 2 — review the sheet, not the files

`sheet` lays every crop on one page with its name under it. A box round the
wrong thing is obvious there and invisible in a directory listing. Two faults
the sheet shows and no count will:

- **A rule or a cell divider inside the crop.** The rule mask keys on a long
  thin run; a divider the scan has broken into dashes does not qualify, so a
  rect can come to rest on one and keep a dark column at its edge.
- **A crop that spans a divider down its middle.** That is a *table* fault,
  not a crop fault — `pdfmd` gave the row one cell where the page prints two —
  and it belongs with the table work, not here.

## Step 3 — the caption strip

Where a page sets a row of drawings with their names underneath, `pdfmd`
produces one wide figure plus a sentence of run-together captions, and
sometimes a 2-row Markdown table around them. Rebuild it **rotated**: one row
per symbol, the drawing in the first column and its printed name in the
second. Rotating is what keeps a figure and its caption together in the
Markdown, where the printed layout separates them by a row.

Split the composite on its column gaps, merging groups a few points apart —
a symbol with an internal gap (a balance, a railing) otherwise splits in two
— and check each sub-rect against its caption on a sheet before writing
anything. Then write the table with an **empty header row** and the
`no-head` class, and run `link`:

```
| | |
|---|---|
| *[figure]* <!-- figure page=2 rect=107.0,480.7,133.0,511.7 -- sun --> | 1, sun |
{: .no-head}
```

The header row is empty because the source prints no column headings, and it
is *present* because a table without one is kramdown-only syntax. Kramdown
accepts a leading `|---|---|` and gives a table with no `<thead>` at all,
which is tidier and looks right on the site -- and under GFM or CommonMark
that block is not a table at all: it falls through as a paragraph of literal
pipes. The corpus is read in ordinary Markdown previewers as well as built by
Jekyll, so the portable form wins and `table.no-head thead` is hidden in
`assets/main.scss`. A printed row label (`Obverse:`) stays as a line above the
table; it is on the page and belongs in the text.

**Adding markers renumbers the page.** Names are `p<page>-<nth marker on the
page>`, so a figure split into five shifts every later name on that page.
`extract` deletes an image no marker names, which is what keeps the old names
from staying served and linked from nothing. It sweeps every extension the
program has ever written, not just the one in use, so changing the stored
format cannot leave a directory half converted.

## The margin round a cut, and what the file is stored as

Two choices `extract` makes that nothing else in the order does.

**The margin is cut from the page, except on a side a rule runs down.** A
rect is measured to the ink, so cutting on it exactly puts the outermost
stroke in the boundary pixel; the margin is the room that stops that. Where
it comes from matters. In a ruled catalogue the nearest thing a few points
outside a cell is the separator between two cells, and cutting wide puts a
black bar down the edge of the picture — so a side with a rule in its margin
gets a painted white band instead, which is what `extract` used to do on all
four sides at once. Everywhere else the white band hid nothing and erased
something: a rect is the ink extent *at a threshold*, so an element of the
drawing fainter than that threshold lies outside it by construction, and the
band painted it out. The decision is per side, and `rules()` makes it.

Two consequences to expect on a file's first extract under this:

* a rect that **undershoots** its drawing stops being hidden. The white band
  used to cut the overhang flat and make the rect look right; the page's own
  pixels show the stroke carrying on. That is the faint-and-detached fault
  above, it is now visible rather than new, and it is a rect to fix, not a
  margin to restore.
* a figure whose neighbour sits within a margin's reach picks up a speck of
  it — the descender of a caption line, the edge of the next cell's mark.
  Look on the `sheet`; it is a reason to re-measure that one rect.

**What a figure is stored as is one choice per file, and it is recorded.**
The default needs no review: the crop as cut, in a better container. The
flags that quantise — few grey levels, or ink-and-paper — are opt-in, because
the first thing a threshold erases is the faintest element of a drawing, and
in this corpus that is sometimes the very element a rect was widened to take
in. They cannot be chosen from a size table, only on a `sheet`, and only for
a file whose figures somebody has looked at. `sheet` applies the same choice
`extract` does, so what is reviewed is what is published. The choice lives in
`docs/figure-render.tsv`, one row per file, which is not where the rects live
— a file can have figures and no window table at all.

Everything published so far is pen drawing. A coin **photograph** is
continuous tone and neither flag would survive it; most of the corpus's
figure markers are unexamined, so neither flag is a corpus-wide setting.

## Alt text

`link` copies the marker's description into the `alt`. A marker with no
description gets an empty `alt`, which is correct for a decorative image and
wrong for these: the corpus names its own symbols in the surrounding text.
See issue #506. When splitting a composite, write the name into the marker —
that is the one moment the name is in front of you.

## Checks

```
make test                                   # the suite, incl. this tool's test
python3 -B tools/test_extract_figures.py    # hermetic, no PDF needed
make lint FILE=<STEM>
```

and three counts that should agree: `*[figure]*` remaining (0), `<!-- figure
page=` markers, `{: .figure` images, and files in `assets/figures/<STEM>/`.
`link` is idempotent, so running it twice must leave the file's checksum
unchanged — that is the cheapest proof the pass is reproducible.

For a figure that is only *suspected* missing — on the page but with no marker
at all — that is `detect-missing-figures`, which works from the render; this
skill starts once the marker exists.

**Run that screen first, before this skill, not after.** A pass here leaves
every count agreeing — placeholders zero, markers, images and files all equal
— on a file that is still missing most of its artwork, because every count is
taken over the markers and says nothing about the ones that are absent. The
pages this skill opens are the pages that already have markers, so what it
notices about the rest is a by-product of where it happened to look. On
ONS_150 that came to sixteen figures cut and twenty-four left on the page,
with a clean set of counts over the sixteen.
