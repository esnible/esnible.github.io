# `GREEK` — the legends that read as clean English

<!-- Moved out of SKILL.md so a pass pays for it only when the verdict fires. Nothing here is deleted history: it is the argument behind the verdict, the thresholds, and the files that forced them. -->

**Reached from** `screen` reporting a non-zero `GREEK` count, or the `greek` row of `docs/screens.tsv`.

## `GREEK` — the legends that read as clean English

Both block sets ([`block-sets.md`](block-sets.md)) are codepoint sets, so both need *somebody's* encoding
to have kept the Greek. In a file with no `<stem>.ou.md` — most of the
corpus — nobody did.
`pdfmd` reads Greek capitals as their Latin lookalikes — A for Λ and Δ, Z/I/S
for Σ, n/fi/Q for Ω, O for Φ, n for Π — and the result is **pronounceable**:
`MENANAPOY` is ΜΕΝΑΝΔΡΟΥ, `ANTIOXOY` is ΑΝΤΙΟΧΟΥ, `HAIOKAEOYI` is
ΗΛΙΟΚΛΕΟΥΣ.

That is a different mechanism from every other blindness this skill screens
for. The others are a screen missing a *shape*. This is damage whose shape is
indistinguishable from clean English, and it gets past all six verdicts at
once, each for its own reason:

| verdict | why it misses |
|---|---|
| `RAW`, `SCRIPT` | no foreign codepoints on our side at all |
| `LATIN` | noise density 0 — the tokens are pronounceable |
| `CARET` | no carets |
| `INLINE` | none of the four anchors: no weld, no debris, no vowel-less stroke run, no mid-token `J`/`L` |
| `COMMENT` | nobody ever flagged it |

The signal is the one the hand-grep in #294 used: a token
of four or more characters drawn **only** from `AEHIKMNOPTXYZ`, the Latin
capitals that double as Greek capital shapes. Naively that is unusable —
hundreds of lines across most of the corpus, most of them `KHAN`, `MINT`,
`TONY GOODWIN`, `ZENO`, `XXII` — so a token qualifies a line two ways, and the
two branches have to be measured apart, because their precision is not
remotely the same:

| branch | what it keys on | how it reads |
|---|---|---|
| `SUFFIX` — a token ending `-OY`/`-OC`/`-OZ`/`-HC` | the genitive -ΟΥ, the nominative -ΟΣ: morphology, not a threshold | nearly all genuine |
| `PAIR` — two such tokens within 60 characters, ungated | `MINT MINT`, `TYPE TYPE`, `NANA NANA`, `POONA POONA`, `ZENO ZENO` | mostly false, and unusable alone |
| `PAIR`, cspell-gated | both tokens unknown to `cspell.config.yaml` | the gate is what makes the branch worth having |

Every line the composite verdict newly raised was read — from the Markdown
line, not from the scan — and all but one are
legends of the shape this verdict is for: `BAZIAEQS ANHTOY / IKAYZIOY`,
`BAZIAEfiZ METAAOY / EYKPATIAOY`, `EN TOYTO NIKA`, `KOPPANOY`, `NIKH®OPOY`,
`MEEAAOZ MENANAPOY`, `AZZOY`. The exception is a **catalogue type code**
repeated on its line, four capitals that happen to come from the set. That is
the residual false-positive class to expect, and it retires the way any other
false positive does: a `script-ok` marker on the line, which is a verdict
about one site and so belongs in the file rather than in a table.

"New" is after precedence. The rest of the composite's lines are `RAW`'s since
part 1 — the half-converted `BAΣIΛEΩΣ ANTIOXOY` shape, where the Greek that survived
raises the line and the lookalikes beside it are the same legend.

### Three exclusions, and the one that was measured and dropped

1. **Roman numerals.** `XXII`, `XIII`, `MPXXXXII` are drawn from this set by
   construction, and the corpus is full of plate and volume numbers.
2. **`cspell.config.yaml`, against `PAIR` only.** Requiring *both* tokens of
   a pair to be unknown to the corpus's own spelling config cuts `PAIR` by
   about two thirds; every one of the dropped lines that was read was a false
   positive. This is what #294's six-word hand stop-list became, on the same
   grounds `INLINE` gives for its three exclusions: a list the repo already
   maintains for another purpose beats six words chosen here.
3. **ATX headings.** A capitalised English title is drawn from this set as
   readily as a legend is, and a heading is `restore-headings`' property
   anyway.

**The gate is on `PAIR` and never on `SUFFIX`, because a spelling config can
be contaminated in exactly the direction that would blind this verdict.** A
dictionary is maintained by earlier passes of the skill that *fixes letters*,
and a legend that skill could not read is a plausible thing for it to have
added as vocabulary — so the lookalike token that most needs finding is also
the one most likely to have been written into the word lists. Measured here:
a handful of such entries, the commonest of them dozens of occurrences of one
legend.

Nearly all of them end in `-OY`, so an ungated `SUFFIX` keeps them whatever the
dictionary says; that is the whole reason the branches are gated differently
rather than together. Retiring the entries is `clean-dictionary`'s job and not
this one's — deleting the commonest raises a fresh `fix-ocr` finding at every
occurrence, so it is a worklist and not a cleanup. **A blanket delete is also
wrong**, because an article that discusses a blundered legend as letters prints the blundered
form on purpose. #305 is the inventory, with the three classes it splits
into.

A fourth exclusion #294 proposed is deliberately **not** here, and it is the
one the issue marked as unmeasured. Dropping a line whose alphabetic content
is mostly uppercase was meant to remove all-caps display text — a bold
capitalised title, or an English legend printed in capitals, neither of which
is a Greek legend however many set letters it holds.

Measured, at a 0.6 uppercase share it drops almost nothing in the whole
corpus, and half of what it does drop is a true positive: a pipe-table row
holding a legend the OCR converted by halves, Greek codepoints on one side of the cell and
lookalikes on the other. An all-caps *line* is a bad proxy for display text
when a table row of legends is also all-caps by nature.

So it is all cost and no benefit, because the two exclusions that cost nothing
already cover what it was aimed at: a capitalised title is an ATX heading, and
an English legend in capitals is made of words the spelling config knows, so
the cspell gate takes it. **The lesson is the one this skill keeps relearning —
prefer an exclusion that names what something *is* over one that measures a
property it correlates with.**

### The one verdict `SCRIPT` does not yield to

`SCRIPT`'s precedence rule is that a line any Markdown-side verdict already
owns is not a `SCRIPT` finding too, because what makes the second encoding
worth running is the lines no amount of staring at our own Latin can reach.
`GREEK` is the one Markdown-side verdict left out of that set, so some lines
are in both rows.

The rule was written when every verdict on our own text was weaker evidence
than the comparison — a guess about a shape, against a fact about two
encodings. `GREEK` makes the same claim as `SCRIPT` from one oracle where
`SCRIPT` has two, and the second oracle is what makes the reading recoverable
by alignment instead of by opening the page. Suppressing `SCRIPT` on the
strength of it would throw the better evidence away. A line in both rows is
better evidenced, not twice the work — the same deliberate overlap `INLINE`
keeps with `detect_confused_glyphs.py`. `GREEK` does still yield to `INLINE`
and `COMMENT`, where `INLINE` yields only to the three above it: `INLINE`'s
lines are visibly damaged and worth two labels, while `GREEK`'s whole
population is lines that read as clean English, so a second label on one only
inflates the count.

### `GREEK_KNOWN` is a snapshot, and `stoplist` regenerates it

```
python3 .claude/skills/transcribe-foreign-script/scripts/detect_script_garble.py stoplist
```

One batched cspell call over the corpus's candidate tokens, printing the ones
it accepts, ready to paste over the constant; it says on stderr how many
would be added and dropped. Baked rather than live because cspell costs ~3s a
process and `survey.py` runs this screen once per file — live gating would add
that to every file in the corpus. A stale
snapshot is cheap and fails safe: a word deleted from the dictionaries later
stays in the list and keeps suppressing its `PAIR`, while `SUFFIX` — where
every contaminated entry found so far sits — never consults the list at all.


## Known limit

- **`GREEK` cannot tell half-converted Greek from correct lunate typesetting, and neither can `RAW`.** Tokens that mix the two alphabets — `IΛEWC`, `ATTAMBHΛOV`, `TMΘ`, `δNI` — are a population comparable in size to the pure-Greek one. A run-based test fragments on those, and **mixed is not automatically wrong.** An article transcribing a coin's lunate letterforms prints `BACIΛ` with a Latin B, A, C and I and a Greek lambda on purpose, and keeps it distinct from the expanded Βασιλεωσ a line or two later; #294 records the worked case. Partially-converted Greek and correct lunate typesetting are the same shape, so nothing short of the page separates them — the lesson that a clean screen is weaker evidence than it looks, once more.
