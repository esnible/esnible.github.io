# `CARET` — the legends `LATIN`'s run test is too strict for

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** `screen` reporting a non-zero `CARET` count.

## `CARET` — the legends `LATIN`'s run test is too strict for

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
