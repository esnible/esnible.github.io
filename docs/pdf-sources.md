# What the source PDFs actually are

Most of this repo's tooling assumes a scanned page: a raster image of 1970s
typescript with an OCR text layer laid over it, where a defect in the
Markdown is an OCR misread and the scan is the authority. For a sizeable
minority of the corpus that assumption is wrong. Those files are born-digital, their
defects are extraction damage rather than misreads, and the screens that key
on garble mean something different there.

Measured over every PDF in `$ONS_ARCHIVE_DIR`, page by page. A
page counts as scanned when a full-page raster image carries the page's text
on top of it. How many files fell each way, and when that was measured, is in
the table below rather than here.

That measurement is now a table as well as prose: **`docs/pdf-sources.tsv`**,
one row per file with its class and its per-page tallies, written by
`survey.py sources --all`. The table is what `survey.py triage --scans` reads;
this page is what to read for *what changes* once a file is classified.

## The scan's own resolution

The table carries one measurement that is not about class: **`dpi`**. For each
page whose covering raster clears the image floor it is that image's pixel
area over the area it is drawn into, and the file's figure is the median over
those pages -- so an issue carrying one advert at another resolution still
reads as itself. A `0` is a measurement like any other here: no page had such
an image, which is what a born-digital file looks like from this angle.

It is the ceiling and not just a property of the file. The page images a
second encoding is built from are extracted at the embedded resolution, so
this figure is every pixel that anything -- `pdfmd`, the `.ou.md` oracle, a
crop sheet, an eye -- will ever have of that page. Tesseract's LSTM wants
something like 30 pixels of x-height, which small type on a low-resolution
scan does not come close to; resampling the page recovers some of it and
cannot invent what was never scanned.

So the figure is a prior on every screen that reads pixels, which is why it
belongs beside the class. It says how much of a file's remaining damage a
machine reading could ever have found, and therefore which files have to go
to a page read however clean their rows look. Measured over every page, for
the reason the class is.

**Do not classify from a sample.** `fix-ocr/scripts/classify_source.py`
used to answer the same question off the first three pages, and on a
born-digital issue whose early pages are image-only plates that is wrong:
measured page by page, `ONS_188`, `ONS_205`, `ONS_206`, `ONS_207`, `ONS_226`
and `ONS_232` have **zero** scanned pages between them — `ONS_207` is digital
text throughout, with a long run of plates — and all six read as `SCAN` from
three pages.
That script now reads the table above, and measures every page of anything
the table has no row for.

**And weigh the pages rather than counting one as decisive.** The Spink
adverts below are the counter-example to the obvious rule: `ONS_237` and
`ONS_239` each carry exactly **one** raster-with-text page in the whole issue,
so "a file with any scanned page is a scan" calls both issues scans on the
strength of an advertisement. The verdict is whichever kind of text page there are more of;
the tallies stay in the table so a mixed file reads as mixed.

## The boundary

- **Born-digital: `ONS_186` – `ONS_252`**, plus `ONS_Supplement_193` and
  `ONS_Supplement_205`. Zero scanned pages in any of them.
- **Three exceptions inside that range.** `ONS_197` is image pages
  throughout with **no text layer at all**; `ONS_201` and `ONS_202` are full scans
  with an OCR layer, like the older issues.
- **Everything `ONS_185` and below is scanned**, as are all `IS_*`, all
  `OP_*`, and the bare-numbered files `12`–`20` (image-only, no text layer).
  `ONS_177` also has no text layer.
- **`ONS_172` – `ONS_185`: scanned, but the text layer is not a second
  opinion.** Unbroken across those fourteen issues, pdfmd kept the PDF's own
  text layer rather than re-OCRing the page, so the text layer is largely the
  reading the Markdown already holds: the two agree on most of the words
  either of them finds suspect, and tesseract sees almost no weak pages. These
  are scans and a by-eye render is still the authority — but agreement between
  the Markdown and the text layer here is one document read twice and proves
  nothing, so a screen keyed on disagreement goes nearly blind, on some of the
  largest files in the corpus. `ONS_160`, `ONS_163`, `ONS_167`, `ONS_168` and
  `ONS_170` are the same case individually; the rest of `ONS_161`–`ONS_171`
  is not, and behaves like the older scans. `ONS_177` and `ONS_197` are the
  opposite case: with no text layer at all the fallback re-OCR is genuinely
  independent, and its agreement *is* evidence. Counts per file in `tiles-skip`
  sweeps; see #380.
- **Plate pages are not scanned pages.** `ONS_204`, `ONS_206`, `ONS_207` and
  `ONS_209` are born-digital text with many image-only plates — most of
  `ONS_204`'s pages are plates. The file is born-digital; the plates are
  artwork, and `docs/pdf-sources.tsv`'s `plate` column counts them.

## What it changes

On `ONS_186` and up, don't reach for a by-eye render first. The PDF's own
text layer is authoritative there, and it is usually enough to settle a
finding on its own — which is a different workflow from the scanned half,
where the text layer is usually a second, generally worse OCR pass (see
`transcribe-foreign-script`'s Known limits), and on `ONS_172`–`ONS_185`
is not a second pass at all.

A `glyphs` or `markers` finding on a born-digital file is therefore a
question about extraction, not about reading. `ONS_191`'s `CAPITAL` hits are
the two shapes that question takes: lost line-break hyphens (`alIkhshid` is
`al-Ikhshid`) and real Georgian transliteration in the
`qarTuli`/`javaxiSvili` convention, where the capital is the author's. Both
are `glyph-ok` cases, not fixes.

`propose_confusions.py` puts the same rule into code. On a born-digital
file, a token the text layer prints verbatim is never offered as a
confusion. #391's pilot read the letter proposals on these files, and none
in 17 was OCR damage.

## The Spink adverts decode rather than re-OCR

The full-page Spink adverts — `ONS_237` p27, `ONS_239` p27, `ONS_251` p35 and
others like them — embed fonts with no usable `ToUnicode` map. Their text
extracts as a **+31 character shift**: `$0/4*(/` is `CONSIGN`. That is
decodable, not garble, and re-OCRing the page to recover it is wasted work.

## Symbol-font Greek decodes rather than re-OCRs

The same shape, one font over, and it reaches *legends* rather than adverts.
Where a born-digital author set a Greek legend in **Symbol**, the text extracts
as the Latin letters that font's encoding sits on, and our Markdown carries
them: `BASILEWS SWTHROS DIONUSIOU` is ΒΑΣΙΛΕΩΣ ΣΩΤΗΡΟΣ ΔΙΟΝΥΣΙΟΥ, letter for
letter, through Symbol's own table (A→Α, S→Σ, W→Ω, U→Υ, Q→Θ, R→Ρ, C→Χ, X→Ξ,
Y→Ψ, V→ς). Like the Spink shift it is decodable, so **the repair is a table
lookup and not a render** — and unlike the Spink shift it is invisible, because
the result is pronounceable Latin that passes for a transliteration.

Surveyed over every PDF in `$ONS_ARCHIVE_DIR` by font name, **three files**
carry Latin-text Symbol spans at all, and they are named here because the
list is the knowledge -- not because three is the count today. `ONS_232` has 8, every
one of them a king's titulature (`BASILEWS SWTHROS ZWILOU`,
`APOLLOFANO[U]`, `STRATWNOS`, `KAI FIL STRATWNOS`); `ONS_239` has 3
(`SATR]APOU`, `SATRA(POU)`, `ZIWNISOU`, which is ΖΙΩΝΙΣΟΥ, Zeionises);
`ONS_241`'s 3 are dingbats and decode to nothing. All seven legends decode to
ordinary Greek, which is what makes the table a decoder rather than a guess.

Two things follow. `ONS_239` line 126 shows the first: one legend, split
across a Times New Roman italic span the author typed in lookalikes
(`MANIΓOΛOY YIO[Y`) and a Symbol span they set in Greek (`SATR]APOU
ZIWNISOU`) — so *within a single legend* two of the three mechanisms in
`clean-dictionary`'s "Legend garble in capitals" are at work, and only the
second decodes. And four of #305's word-list removals are Symbol spans:
`audit_caps_entries.py read ENTRY --fonts` is what names the font, which is why
that screen opens the PDF at all.
