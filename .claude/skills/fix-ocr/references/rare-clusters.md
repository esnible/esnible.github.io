# Ranking a spellchecker's unknown list by letter cluster

*A `fix-ocr` reference.* Read it when `detect_rare_clusters.py scan` reports a
tier you did not expect, when a finding turns out to be a word and you are
deciding whether it wants a dictionary entry or a marker, or when you are about
to move `--rare-max`. The Hard constraints, Workflow and Verification steps
that govern every fix are in [`../SKILL.md`](../SKILL.md) — which is also where
an *above* or a *below* points, wherever this file does not hold what it names.

The commands, the tier table and the two false-positive classes to expect are
in [`../SKILL.md`](../SKILL.md), under *The unknown words whose letter clusters
this corpus never produces*. The script's own module docstring is the fullest
account: `head -200 .claude/skills/fix-ocr/scripts/detect_rare_clusters.py`.

## Why a lookup cannot rank its own output

Every other word screen in this skill decides by looking a token **up** — the
spellchecker against the word lists, or a second encoding of the same scan
against ours. A lookup has exactly one failure that no amount of care fixes: it
cannot speak for a token that is unknown *because nobody has dictionaried it*.
In a specialist corpus that is most of the unknown list — scholars, places,
romanised titles — so the list is mostly vocabulary, the damage inside it is
unmarked, and "run the spellchecker and read what it says" is a day's work for
an afternoon's findings.

Closing the gap by adding the words is not the answer either, and the reason is
measured elsewhere in this repo: an entry admitted to a word list to quiet a
screen masks that garble corpus-wide, which is the defect `clean-dictionary`
exists to undo (#305).

What a reader actually does with `Rcjoim` is not a lookup. `rcj` is not a
cluster English or any of this corpus's transliteration systems produces, while
`Qarakhanidskikh` and `Peddabunkur` are just as undictionaried and look wrong
to nobody. **The discriminator is the cluster, not the token** — and a cluster
profile is free, because the corpus's own accepted vocabulary is a sample of
exactly the thing the test needs to know.

## The profile

Tokenise the corpus, drop every token the spellchecker rejects, pad what is
left with `^`/`$`, and count trigrams. Four decisions inside that sentence are
worth knowing, because each costs something if it goes the other way:

- **Weighted by occurrence, not by type.** The question is "how often does a
  reader of this corpus meet this cluster", not "how many headwords contain
  it". No `ZERO` finding changes either way — a cluster nothing witnesses has
  count 0 however it is counted — but it is what makes a `RARE` ceiling mean
  something.
- **Diacritics folded first** (NFD, combining marks dropped). A macron is
  typography, not a cluster. Unfolded, every properly accented word scores as
  garble on the two clusters its accent sits in, which in a transliterating
  corpus is most of the vocabulary.
- **The scanned file's own accepted tokens are subtracted** before its unknowns
  are scored, so a file whose garble the spellchecker happens to accept cannot
  teach the profile its own clusters and then vouch for them. `--keep-self`
  turns that off. It costs the opposite case, and the cost is real: a
  legitimate rare word witnessed only by the file it sits in no longer defends
  its own clusters.
- **Tokens with a digit or an odd mark are not scored at all**, nor are tokens
  below the spellchecker's own four-character floor. The first belong to
  `detect_confused_glyphs.py`, which reads the mark itself rather than guessing
  from the letters around it; about the second, nothing in the pipeline has an
  opinion.

Asking the spellchecker about a whole corpus costs the better part of a minute,
far too much to pay per file, so the profile is cached and keyed on two
fingerprints: the spellchecker's config and word lists, and each file's own
bytes. Either moving refreshes what moved and nothing else. `profile` prints
both with the date, and that date is the only thing that makes a count
re-readable later.

One wrinkle is worth knowing before you chase a count that moved by one: the
spellchecker reads its input as a document and splits camelCase, so a word list
asked whole and the same list asked a file at a time can disagree about a
token. Measured, it is about one in a thousand. Asking per file throughout
would cost minutes rather than a minute and buy a reproducibility nothing
downstream needs.

## Where `--rare-max` comes from

`calibrate` is the derivation, and it is meant to be re-run rather than
believed:

```
python3 .claude/skills/fix-ocr/scripts/detect_rare_clusters.py calibrate
```

The idea is one sentence. A cluster count is evidence only in so far as the
unknown list is **enriched** in that count against vocabulary that is known not
to be damage; so build a null from vocabulary that is known not to be damage,
and read the enrichment off it band by band. Where the enrichment stops
falling, the count has stopped being evidence, and the ceiling belongs at the
knee.

Two corrections make that null honest, and it is worth nothing without either:

- **Leave each token's own occurrences out of the profile when scoring it.** An
  accepted token witnesses its own clusters, so scored against the whole
  profile it can never be rare — and the null would report that legitimate
  words are never rare at all.
- **Keep only the types that occur once.** The accepted vocabulary is mostly
  ordinary English, whose clusters are common because its words are. The
  population this screen's misses actually come from is undictionaried names
  and transliterations, which occur once or twice. A hapax type is the closest
  proxy a corpus holds, and it is the conservative one: an all-accepted null
  makes every band look cleaner than it is.

What that measured here: the enrichment falls by half within the first few
counts and then flattens for two orders of magnitude — so the evidence is in
the lowest counts, and the ceiling this screen ships with sits just past them.
Anything further out buys findings at little better than chance, which is
exactly how a tier turns into a backlog nobody works. Run `calibrate` for the
figures on the corpus in front of you; none are written here, because a figure
in prose is a figure nobody re-measures.

**On a frequency rank instead of a raw count.** A rank is the right shape — the
median rarest cluster of a legitimate word falls several-fold between a short
token and a long one, so one raw ceiling is not one standard across lengths.
But at the percentile that matters the two coincide: the length-matched 5th
percentile lands within a count or two of the flat ceiling at every length with
enough null to cut on, and selects nearly the same tokens. `calibrate` prints
both tables side by side, so a corpus where they diverge will say so, and that
is the signal to switch.

## Reading a finding

The tier tail is the capitalisation and it is the cheapest discriminator in the
set, because a proper noun is capitalised: a lowercase unknown has no "it is a
name" defence, and capitals throughout usually mean a legend another script's
letters were read into rather than a word at all. `-WORD` first, then `-NAME`,
and `-LEGEND` to `transcribe-foreign-script` before it is read as English.

Much of this tier settles with no render, which is unusual in this repo and is
the reason the screen pays for itself. A productive confusion repeats, so the
evidence is usually in the file: the same word spelled correctly a few
paragraphs away, a sibling list entry, or the right reading four words along in
the same sentence. `ri` read as `n` is the family to know, because the clusters
it produces (`cnp`, `cnb`) are ones the profile never sees at all: `inscnption`,
`descnption`, `transcnption`, `manuscnpts`, `overstnke`, `stnking`, and a
scholar's name mangled the same way. The mechanical form of that check is
*apply the substitution, then ask whether the result spellchecks and whether
the corpus already holds it* — which is `../SKILL.md`'s step 3 rule, and the
only evidence the Hard constraints need for a letter fix of this kind.

Two classes of miss are worth expecting, because both are *supposed* to look
like garble:

- **A consonantal skeleton quoted off a legend** (`nwb'nt`, `rwdh`). It is the
  article's own transliteration convention, not damage.
- **An archaic spelling the corpus quotes from its source.**
  `clean-dictionary` lists `stuyver` and `rijcxdaler` among the entries to
  *keep*, and this screen scores both as clusters the corpus never produces.
  Check that skill's keep-tests before calling a lowercase oddity damage.

## Where a verdict goes

Three routes, and which one is right depends on what the reading turned out to
be. `docs/ocr-conventions.md` has the marker grammar; what is particular here
is that the commonest route writes no marker at all:

| the reading is | the verdict is |
|---|---|
| a legitimate rare word | a **dictionary addition** — the token stops being unknown and is never scored again. No marker, and the finding retires at the spellcheck step. Subject to `clean-dictionary`'s bar, and #305 is what happens when that bar slips |
| a word the page really prints | `glyph-ok` or `source-typo` naming the token, line-scoped, as for the other word screens here |
| a legend already read | the `script-*` marker on its line — and **only** in the `-LEGEND` tier, because a verdict about a legend says nothing about a word beside it |
| a whole class of them | a row in `docs/exceptions.tsv` under the screen name `clusters`, matched against the token. Nothing is subtracted from the count; excepted findings are reported beside it |

## What it cannot see

- **A shape-clean token.** Where a footnote reads `Post Rcjoim Umanad Coim`,
  this screen reports the `Rcjoim` and says nothing about the `Umanad` beside
  it, which only the page or a second encoding can convict. That is tolerable
  because the finding is really the **span**: one token is enough to send a
  reader to the line, and the line is what they read.
- **A token the word lists vouch for**, including garble that was admitted to
  one. This screen ranks the unknown list and has no opinion about a known
  word; `clean-dictionary`'s `unmasked` row is where that blindness is counted.
- **Its own unscorable unknowns**, which it does count: `scan`'s footer and the
  `blind` column report them. The denominator there is the file's **unknown
  occurrences**, not its tokens, because the unknown list is the whole of what
  this screen screens — measured over tokens the column would read the same on
  every row in the corpus, which distinguishes nothing. So a share here and a
  share on the `words` row are not the same claim; `docs/running-a-pass.md`
  says so where the column is documented.
