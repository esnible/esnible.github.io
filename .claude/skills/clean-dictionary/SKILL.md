---
name: clean-dictionary
description: Audit the project spellcheck dictionaries (`dictionaries/{chinese,islamic,indian}-numismatics.txt`) and remove entries that are OCR garble incorrectly added by earlier fix-ocr runs — corrupted words, and the all-capitals entries that are really a coin legend in another script, read as its Latin lookalikes (`MEFAAOY` for ΜΕΓΑΛΟΥ) and so written down as a word. Preserves legitimate words — terms found in online language dictionaries, numismatic specialist references, proper names of places and scholars, and the legends an article prints in Latin capitals on purpose. Use when the user asks to clean, audit, prune, or validate the dictionaries, or when a garbled word is discovered to be masked by a dictionary entry.
---

# clean-dictionary

The three dictionaries under `dictionaries/` are allowlists for cspell over the `jons/` OCR corpus. Earlier fix-ocr sessions sometimes added OCR garble to them instead of fixing the source text (e.g. `fiir` for the German `für`, `bntish` for `British`, `Tiibingen` for `Tübingen`). Every such entry permanently masks that garble corpus-wide. Your job is to find and remove those entries — and only those. This skill touches only the dictionary files; the corpus under `jons/` is read-only context here, and the garble a removal unmasks is measured for a later pass, not fixed.

## Hard constraints

- **Verify before removing.** The mechanical heuristics below only generate *candidates*. Never remove an entry on a heuristic hit alone — every removal needs a positive identification of what the garble is a corruption of, confirmed against the corpus context where the word occurs.
- **When uncertain, keep the entry** and list it in the report. A wrongly-kept garble can be caught later; the report makes it visible. A wrongly-removed legitimate term silently breaks spellcheck on files already marked done.
- **Removals are whole-line deletions.** Never edit a word in place. If the corrected form belongs in the dictionary (a legitimate specialist term the corpus uses), add it as a separate line in alphabetical order within the correct section.
- **Preserve the file structure**: `#` section comments, one word per line, existing ordering of untouched lines.
- **Never edit files under `jons/`.** Reading them for context is essential; changing them is fix-ocr's job, not this skill's. Removing an entry resurfaces its corpus occurrences as cspell errors — that is expected. Report those locations so a follow-up pass can repair them, and for a capitals removal put them in `docs/screens.tsv`'s `unmasked` row as well, since a report in a session nobody re-reads is where this work goes to die.

## What counts as invalid

An entry is garble if it is a mechanical corruption of an identifiable real word. The corpus-wide OCR confusions, written here as **garble → true form**:

- `ri` misread as `n` — `matenal` → `material`, `Smimova` → `Smirnova` (via `rn`→`m`)
- `li` misread as `h` — `pubhshed` → `published`, `Anatoha` → `Anatolia`
- `m` ↔ `rn`, `ni`; `u` ↔ `ii`, `n`; `cl` ↔ `d`; `l` ↔ `I` ↔ `1`
- **`ü` misread as `ii` or `u`** in German/Turkish/Wade-Giles words — `fiir` → `für`, `Hsiian` → `Hsüan`, `Kiirkman` → `Kürkman`, `Porzellanmiinzen` → `Porzellanmünzen`. Other dropped diacritics (`ö`→`o`, `ä`→`a`) follow the same pattern but need care: many romanizations legitimately drop diacritics (`Tubingen` appears in English text; `Tiibingen` never does). The `ii` digraph is the reliable garble signature.
- Doubled/dropped letters and merged words (two words fused into one token).

An entry is legitimate — **keep it** — if any of these holds:

1. It appears in a general language dictionary (English, or the source language for German/Dutch/Turkish/French titles quoted in the corpus). Check Wiktionary or an equivalent via WebSearch.
2. It is a numismatic specialist term: a denomination, mint name, dynasty, era name, or transliteration. Verify against numismatic references (Numista, Zeno.ru, Forum Ancient Coins glossaries, published catalogue names findable via WebSearch).
3. It is the proper name of a scholar, place, or historical figure (Wikipedia, library catalogues, journal mastheads).
4. It is a deliberate historical or archaic spelling quoted by the corpus (e.g. 17th-century Dutch coin names like `stuyver`, `rijcxdaler`). The corpus context makes these obvious: they appear inside quoted source material.

Expect the keep-tests above to be asked more often than they used to be.
`fix-ocr`'s `detect_rare_clusters.py` ranks the spellchecker's unknown list by
each token's rarest letter cluster, and a finding it reports that turns out to
be a real word retires **by a dictionary addition** rather than by a marker —
that is the cheapest route and the right one. It is also the route that puts
the entry here. Two of its standing false positives are already named above: a
consonantal skeleton quoted off a legend, and an archaic spelling the corpus
quotes from its source (`stuyver`, `rijcxdaler`), both of which score as
clusters the corpus never produces. An entry arriving from that screen is an
entry nobody has applied test 1-4 to yet.

**Beware of OCR-echo false positives in web results.** A garbled token often gets search hits because *other* OCR'd scans online contain the same garble. A hit only validates a word if the source is edited text (a dictionary, an article, a catalogue), not a scanned document. `bntish` has plenty of Google hits; it is still garble.

## Legend garble in capitals, where a blanket delete is wrong

The entries above are corrupted *words*, and the test for them is a word test.
There is a second population that the heuristics in step 1 cannot see at all:
**a coin legend in capitals, whose letters are Latin and whose language is
not.** A Greek legend is the common case -- an extraction reads the capitals as
their Latin lookalikes, A for Lambda and Delta, Z and C for Sigma, W and Q for
Omega, F for Gamma -- and the result is *pronounceable*, so it passes for a
word and was written down as one. Every screen that decides by looking a word
up then goes blind to that garble corpus-wide, which is the whole cost of this
defect.

`scripts/audit_caps_entries.py` is the screen for it; its docstring carries the
measurements and the branch-by-branch reasoning. Run `screen` first, `read
ENTRY --fonts` on each candidate, and record every verdict in
`docs/dictionary-entries.tsv`, which is where the audit keeps its state.

**A removal is only half the repair, so finish by measuring it:**

```bash
python3 .claude/skills/shared/survey.py run --all --screens unmasked --refresh
```

The occurrences a removal stops hiding are still garble, and a spelling
checker is not re-run on a file whose letter pass is long done -- so without
that row the work exists only in this audit's own `unmask` output, which is a
question nobody working a file would think to ask. The row puts it in
`survey.py show --file <STEM>` beside every other screen's, and it falls to
zero as the readings are made.

**Three mechanisms put Latin capitals where Greek belongs, and only one of them
is a defect in the Markdown.** Telling them apart is the whole job:

1. **An extraction reading shapes.** The scan prints Greek, the text we hold is
   Latin lookalikes. A defect: the entry goes, and the occurrence needs a
   transcription.
2. **A symbol-encoded font.** The text was never OCR'd at all; the span's font
   maps Latin codepoints onto Greek glyphs, and the extraction reported the
   codepoints. `BASILEWS SWTHROS` is not somebody's transliteration, it is
   Sigma-Omega-Tau-Eta-Rho-Omicron-Sigma with the font's own table applied --
   and applying that table back is a *decode*, so the repair needs no render
   and no judgment. The entry goes.
3. **An author typing lookalikes on purpose.** Numismatists write a legend in
   Latin capitals as a matter of course, reaching for Greek only where the
   shape has no Latin twin, and an article discussing a blundered die prints
   the blundered form deliberately -- "the L becoming an I ... so that it
   reads AZZOI". **The entry stays.** A removal here is worse than the garble
   it was aimed at, because it invites the next letter-fixing pass to
   "correct" what the page shows.

**The evidence that separates them is the span's font, not its letters.** The
tempting test is the letters: a spelling that keeps the Greek word's *sound* --
D for Delta, L for Lambda, R for Rho, a PH or TH digraph -- cannot have come
from an extraction that reads shapes, so somebody must have typed it. The
instinct is good and the test is not safe, because mechanism 2 produces
sound-preserving Latin with nobody in the loop. So ask the PDF, which
`read --fonts` does for every occurrence at once:

- **a symbol-encoded font** -- mechanism 2. Decode it.
- **a Latin text font on a page carrying no image** -- mechanism 3. The page is
  typeset text, the letters are the author's, the Markdown is faithful.
- **a page that is one full-page image** -- mechanism 1 or 3, and the font says
  nothing, because what we hold is a reading of the picture. Greek surviving
  inside the same legend settles it as garble; prose discussing the token *as
  letters* settles it as the author's. With neither, the page is needed and the
  verdict is `deferred` until somebody opens it.

Two consequences worth knowing before the first removal:

- **An entry can be right in one file and garble in another** (`split`), and
  then no decision about the entry is right everywhere. Keep it -- and
  understand that keeping it hides the garble side from every look-it-up screen
  permanently. That is not a reason to delete: it is the reason the screens
  that read *shapes* rather than words exist, and a lookalike screen gated on
  the spelling config has to leave at least one branch ungated for exactly
  this.
- **The cheapest removals are the entries nothing uses** (`stale`). They mask
  nothing today and would mask the same garble tomorrow, they cost no repair
  work at all, and they are this defect's own fingerprint: a transcription pass
  repaired the text and left the vocabulary standing behind it.

## Workflow

1. **Generate candidates mechanically.** Run all of these; union the results.

   The capitals audit (its own population, its own verdict table -- see
   "Legend garble in capitals" above; this is the only one of these commands
   that keeps state, and the only one whose candidates must each end in a
   verdict rather than in a judgement call):

   ```bash
   python3 .claude/skills/clean-dictionary/scripts/audit_caps_entries.py screen
   ```

   Reverse-confusion scan (fast; uses the system word list as a first-pass oracle — its hits still need judgment, and it misses proper-noun garble):

   ```bash
   python3 - <<'EOF'
   import re, glob
   eng = {w.strip().lower() for w in open('/usr/share/dict/words')}
   subs = [('n','ri'),('h','li'),('rn','m'),('m','rn'),('ii','u'),('u','ii'),('ni','m'),('cl','d')]
   for path in sorted(glob.glob('dictionaries/*.txt')):
       for line in open(path):
           w = line.strip()
           if not w or w.startswith('#') or w.lower() in eng: continue
           for a,b in subs:
               for mo in re.finditer(a, w.lower()):
                   v = w.lower()[:mo.start()] + b + w.lower()[mo.end():]
                   if len(v) > 4 and v in eng:
                       print(f"{path}: {w} -> {v}"); break
   EOF
   ```

   Diacritic-drop signature (every hit is a strong candidate):

   ```bash
   grep -n "ii" dictionaries/*.txt | grep -v "^[^:]*:#"
   ```

   Cross-dictionary duplicates (not garble, but misfiled per fix-ocr's one-dictionary rule — report or consolidate):

   ```bash
   grep -hv "^#" dictionaries/*.txt | grep -v "^$" | sort | uniq -d
   ```

2. **Verify each candidate.** In order of cost:
   - **Corpus context first**: `grep -rn "\b<word>\b" jons/` and read the surrounding sentence. This usually settles it — garble reads as a broken English/German word in context; a legitimate term reads as a name or denomination.
   - **`cspell trace`** to learn why a word currently passes: `cspell --config cspell.config.yaml trace "<word>"` shows which dictionary carries it. (Run checks of raw words from a directory *without* the project config in scope, or cspell will auto-discover `cspell.config.yaml` and consult the very dictionaries you are auditing.)
   - **WebSearch** for anything corpus context doesn't settle, per the legitimacy tests above.

3. **Remove confirmed garble.** Delete the entry's line with `Edit` (quote the neighbouring lines to make `old_string` unique). If the corrected form is a legitimate specialist term the corpus uses and it isn't already in a dictionary (`grep -inx "<word>" dictionaries/*.txt`), add it alphabetically to the correct section.

4. **Report** in three groups, terse: (a) entries removed, each with its identified true form and the `jons/` files (with line numbers) where the now-unmasked garble occurs, so a follow-up fix-ocr run can repair them; (b) entries kept despite heuristic hits, with the verification that cleared them; (c) entries left in place as uncertain, for human review. Include cross-dictionary duplicates found in (b) or their consolidation in (a). A final `cspell --config cspell.config.yaml --no-progress "jons/*.md"` run is useful for compiling (a)'s locations — but do not edit those files.

## What NOT to do

- Don't remove an entry just because it looks strange — the dictionaries exist precisely because the corpus is full of strange-but-real words.
- Don't remove an all-capitals entry on its shape. A legend an article prints in Latin capitals deliberately looks exactly like the same legend an extraction mangled, and only the source page or the span's own font tells them apart (see "Legend garble in capitals"). Removing one of those is worse than leaving it: the next letter-fixing pass is then invited to "correct" text the page really prints.
- Don't trust search-engine hit counts; check that hits come from edited text, not other OCR scans.
- Don't "normalize" legitimate romanization variants (`Maurya`/`Mauryan`, `Karshapana`/`Kārṣāpaṇa`, diacritic-less `Tubingen` in English prose) — variant spellings are not garble.
- Don't reorder or reformat dictionary sections beyond the specific removals and insertions.
- Don't edit any file under `jons/` — read them for context only. Resurfaced cspell flags belong in the report, not in this skill's diff.
- Don't batch unrelated removals into one `Edit` call — one entry per edit so the diff is auditable.
