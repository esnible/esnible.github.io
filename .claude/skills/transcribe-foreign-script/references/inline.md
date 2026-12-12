# `INLINE` — the legends that are not on a line of their own

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** `screen` reporting a non-zero `INLINE` count, or the `inline` row of `docs/screens.tsv`.

## `INLINE` — the legends that are not on a line of their own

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

### Three exclusions, each of them somebody else's property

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


## Known limit

- **`INLINE` is a one-token legend's blind spot by construction.** `INLINE_MIN` is 2, because a lone `WELD` anchor is mostly a footnote caret and there are enough of them to swamp the screen. The worked file's `*^syxj^\*` is the price: one anchor, no neighbour, and the second encoding read that legend as the word `said`, so `SCRIPT` cannot reach it either. `detect_marker_noise.py` reports it as a `WRECK caret` — correctly, by its own lights, and to the skill that cannot fix it. There is no screen-side remedy here worth that many leads; the token-and-gloss sweep is the manual one.
