<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a `[shape]` finding, an `OVERSET` you doubt, or any proposal to tune a threshold.

# Why four signals

No single measurement decides. Each of these is necessary and none is
sufficient:

| Signal | What it means | Why it is not enough alone |
|:--- |:--- |:--- |
| **set apart (gap)** | clear space above *and* below, and the line stops short of the right margin | a short body line between two figures looks identical |
| **set apart (shape)** | no extra leading at all, but the three-line shape of a head: a short line, a paragraph's last line above it, a full-measure line below | about half of what it adds beyond the gap test is a head; the rest are run-in labels and closing notes |
| **underline** | a long contiguous ink run under the line's own x-extent, **minus** the same measurement taken in the margin to its right | a scan streak running clear across the page scores as high as a real underline |
| **capitals** | an all-capitals line | how these typewriters mark a head when they do not underline it (`NOTE`, `BIBLIOGRAPHY`) |
| **bold** | the OCR text layer flags the line's characters bold, end to end | some scans mis-tag a whole page's body text bold too, so this is only trusted where that is not happening (see below) |

Being set apart makes a line a *candidate*. An underline, capitals, or bold
makes a candidate a *head*. A candidate that is none of these wants the
paragraph break but no marker.

A line reaches candidacy by **either** route. The gap test is the stronger
evidence and is what `fix` acts on; the shape test exists because some heads
have no gap to find. ONS_109's `ONS News` and `Notes` sit flush in the text
block -- 9.1-11.5pt of leading against the 13.8pt the gap test wants -- on a
page whose text layer tagged nothing, so heading, body line and article title
all come back Times-Roman 9.0 with `bold=0.00`. Neither of the other signals
exists there; the shape is all that is left, and it is what a reader uses.

Because that evidence is weaker, **a candidate found only by shape is reported
but never written** without `--include-shape`. The report tags each finding
`[gap]` or `[shape]` so the difference is visible. Confirm a `[shape]` finding
against a render before applying it.

Its other effect is defensive, and is the reason to leave it on. A head the
gap test cannot see never reaches the PDF->Markdown pass, so a correct `##` in
the Markdown falls through to the Markdown->PDF pass, finds no head evidence,
and is reported `OVERSET` -- marker to be *removed*. Over six files the shape
test stopped two such removals, both verified on the page: ONS_130's
`More ONS News` (bold) and OP_017's `Class C` (underlined).

The pages carry no vector drawings (`get_drawings() == []`), so the underline is
found in pixels, the same way `detect_tables.py` finds ruling lines.

The margin control is the part that is easy to leave out and expensive to omit.
On IS_001 page 12 the line `September 1971` sits over a page-wide scan streak
and scores 0.37 under the text -- but 0.37 in the margin too. Real underlines
stop where the text stops: they score 0.90+ under the text against ~0.00 beside
it.

Bold is read straight off the span flags PyMuPDF reports for the OCR text
layer, not measured in pixels, so it needs no render and no DPI. Newsletters
from `ONS_131` on print heads in a bold proportional face with no underline at
all, which the underline test is structurally blind to -- it looks for ink
under the line, and bold prints none. Discovered the hard way: an earlier pass
ran `fix` across `ONS_130`-`139` without reading the report first, and because
every one of those headings is `OVERSET` under underline/capitals alone, `fix`
demoted nearly every section heading in all ten files to plain text before the
diff was caught and reverted. Bold closes that hole for the files it is
reliable on -- but see the reliability gate below; it is not reliable on
every file, and the discipline of reading `scan` before trusting `fix` still
applies.

Bold is not treated as self-evidently reliable, because it fails the same way
a scan streak fools the underline test: some pages' whole text layer comes
back bold, not just the heads on it. Before bold is used at all on a page, the
page's own long (10+ character), not-set-apart lines are checked -- if more
than `--bold-noise` (default 0.15) of them score over 50% bold, the page's
body text is bold too and the signal is switched off for every line on that
page, heads included, falling back to underline and capitals alone. Checked
across a sample of the archive, a sizeable minority of pages trip this
gate.
