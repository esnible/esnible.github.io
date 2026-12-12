# Two block sets, and what one list cost

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** a `RAW` or `SCRIPT` finding on a script you did not expect, or any proposal to widen either set.

## Two block sets, and what one list cost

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
the rest of this skill. `pdfmd` reads Greek capitals as Latin lookalikes —
Λ→A, Σ→Z/I/S, Ω→n/fi/Q, Φ→O, Δ→A, Π→n — and the result is *pronounceable*.
`MENANAPOY` is ΜΕΝΑΝΔΡΟΥ, `ANTIOXOY` is ΑΝΤΙΟΧΟΥ, `HAIOKAEOYI` is
ΗΛΙΟΚΛΕΟΥΣ. Every other blindness this skill screens for is a screen missing a *shape*;
this is damage that leaves a shape indistinguishable from clean English. It
has no codepoint for `RAW`, no caret for `CARET`, a noise density of zero for
`LATIN`, and none of `INLINE`'s four anchors.

### Why the one list could not simply be widened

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

### Where each script landed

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

### What it moved, and the two surprises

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

### The marker-placement rule this reverses

`SKILL.md`'s Known limits used to say that because no finding is ever raised for an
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

### What the backlog actually looks like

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

### A third defect class, which neither test can reach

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
is the other thing neither set reaches. That is the `GREEK` verdict, in [`greek.md`](greek.md) —
#294 part 2.


## Known limit

- **The two block sets still leave Georgian, and every script in neither, out of reach.**
  `RAW_BLOCKS` holds Arabic, Hebrew, Devanagari, CJK, Greek, Kharoshthi and Tibetan; `SCRIPT_BLOCKS`
  adds Cyrillic. A Georgian legend is flagged by neither verdict, and so is any script that turns up in
  this corpus for the first time — see the rest of this file for where each one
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
