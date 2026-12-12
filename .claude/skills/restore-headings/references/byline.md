<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a `BYLINE` finding, or a byline this screen did not report.

# The byline shape, and the two shapes next to it

Dotted initials (`# M.B.`, `# B.N.H.`) are distinctive enough to stand alone.
Bare capitals (`# GPH`, `# SLG`) have exactly the shape of a catalogue's
column heads and rarity grades, so three further tests apply, and between them
they cut the candidates by more than ten to one:

- **vocabulary** -- the column heads (`REF`, `SIZE`, `MINT`, `AH`, `RY`, ...),
  the rarity grades (`RRR`, `RR`, each set as a heading many times over), the
  bibliography sigla, and the short all-capitals strings that are words rather
  than initials (`NEWS`, `NOTE`, `COIN`).
- **uniqueness within the file** -- a byline is a signature and appears once. A
  flattened table's cell text repeats; ONS_247 sets `RRR` as a heading dozens
  of times.
- **density within the file** -- above four bare-capital candidates the file is
  a catalogue, and every candidate in it is table debris. A catalogue reports
  dozens; the two files that gave real bylines reported one each.

**What the bucket turned out to hold.** Read against the scan, every `BYLINE`
candidate in the corpus gave just **two** bylines, each
right-justified at the foot of the piece it signs. The rest were other
things entirely, and three further rejects came out of reading them:

| What it really was | Example |
|:--- |:--- |
| a cell of a flattened table, next to another short heading | ONS_201's die study runs `# AQ` into `# AQ cGl cG2 cG3`; ONS_172 puts `# OQCL` between `# MOR.2.2` and `# MOR.8.6` |
| a siglum under the paper's own key | ONS_179 sets `## Abbreviations used in the paper`, then `## BN` for `Bibliotheque Nationale catalogue` |
| a mint or province name, correctly a heading | ONS_146's `### DERA` stands over a plate of Dera rupees; ONS_205 and ONS_225 head mint catalogues with `FARS` |
| a legend quoted in the text | ONS_239's `## KUOB`, explained on the next line as `i.e. K(oronik'on) UOB (472)` |
| garble OCR'd out of a coin photograph | ONS_118's `# NGF` and ONS_197's `# PR` and `# IA` each sit between two paragraphs where the scan has figures, and appear nowhere in the PDF's text layer |

The first two are now rejected by rule (`siglum-section`, `heading-run`).
The last three need the page, and the last one needs the PDF rather than the
Markdown: absence from the text layer is what identifies it, and this screen
never opens the PDF. A `BYLINE` finding is reported, never applied, and
`fix --corroborated` writes one only when a row names it.

Two neighbouring shapes stay out of scope deliberately, because their fix is
different:

- **flattened table headers as headings** -- `# REF`, `# SIZE`, `# AH` and
  similar, concentrated in the catalogue-heavy files.
  They come from catalogue tables `pdfmd` flattened and belong to
  `restructure-flattened-md`.
- **bibliography sigla as headings** -- ONS_219 alone has eight (`HDSL`,
  `HYCD`, `MDBL`, `SHM`, `SSM`, `SZP`, `YCBS`, `YS`), the abbreviation keys of
  a reference list. Same visual shape as a byline, different fix.
