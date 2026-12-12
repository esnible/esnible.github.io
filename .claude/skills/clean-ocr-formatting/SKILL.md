---
name: clean-ocr-formatting
description: Repair four OCR layout artifacts in a `jons/` Markdown file -- per-word asterisks (`*word *` or `**word **`), words split with internal spaces (`Numi smat i c` → `Numismatic`), paragraphs severed mid-sentence by a stray blank line where `pdfmd` read one physical line of the scan as its own block (including the case where the continuation begins with an OCR'd dash that Markdown then renders as a bullet), and the mirror of that -- two blocks of the scan run together into one, so a section head, a signature or a list item renders mid-sentence. Use when an OCR'd file has passages wrapped in per-word emphasis marks, letter-spaced words, a sentence that breaks off mid-clause and resumes in the next paragraph (including across an unclosed bracket), a one-item bullet list that is really the middle of a sentence, or a heading or byline swallowed by the paragraph beside it. Typically followed by the `fix-ocr` skill to clean up remaining single-word OCR errors.
---

# clean-ocr-formatting

This skill handles four OCR artifacts. The first three show up together when the source PDF used letter-spaced text or per-character styling (common with title styling, italic body text, or laser-printed pre-1980 typescripts); the fourth is independent of them and needs a second encoding of the PDF to see at all:

1. **Per-word asterisks** — every word wrapped in `*word *` or `**word **` instead of one span enclosing the phrase. Merged into one span per phrase by `scripts/merge_emphasis_runs.py`, never stripped: the emphasis is the page's and the Markdown is the only record of it.
2. **Word-internal spaces** — `Numi smat i c` for `Numismatic`; `re lat i vely` for `relatively`.
3. **Severed paragraphs** — a physical line of the source PDF becomes its own Markdown "paragraph" with a `\n\n` after it, so one paragraph breaks into blocks that stop mid-clause. The tell is the line *before* the break (it ends with no terminal punctuation), not the capitalisation of what follows.
4. **Lost block boundaries** — the mirror of 3. Two blocks of the scan arrive as one, because `pdfmd` dropped the blank line between them, so a section head, a signature, a bibliography entry or a list item renders in the middle of the paragraph beside it. There is no tell *in the Markdown*: the evidence was the whitespace on the page. Found by `scripts/detect_lost_boundaries.py`, which asks a second OCR of the same PDF where the blank lines went — see step 4.

The first three usually appear together in the same passage; a heavy letter-spaced italic block produces all three at once.

## Inputs

The user names a Markdown file, usually under `jons/`. If no path is given, ask once.

## When to open a reference

Both of this skill's screens read the Markdown alone -- `detect_severed_paragraphs.py`
needs no PDF at all, and `detect_lost_boundaries.py` needs only a second
encoding already on disk -- so **run them first and read the report.** Two
pages of argument sit under `references/`, and neither is worth loading until
a finding calls for it.

| open when | reference |
|---|---|
| a `paren-split` / `paren-far`, `margin-cut`, `fake-list` or `fake-ol` label appears, or a sweep tempts you to batch `fix` | [`references/severed-paragraphs.md`](references/severed-paragraphs.md) |
| a boundary refusal you did not expect, a finding you think the screen should have reported, or a change to its guards | [`references/lost-boundaries.md`](references/lost-boundaries.md) |

## Workflow

1. **Read the file** and identify the affected line ranges. The artifact is almost always localised to one section or page — not the whole document. Quote the start and end lines back to the user before editing if the range is non-obvious.

2. **Merge per-word asterisks into one span per phrase.** Use the script;
   it is mechanical and it checks itself.

   ```
   scripts/merge_emphasis_runs.py scan ONS_185      # report, change nothing
   scripts/merge_emphasis_runs.py scan ONS_185 -v   # print every line it changes
   scripts/merge_emphasis_runs.py fix  ONS_185
   scripts/merge_emphasis_runs.py scan jons/*.md    # corpus sweep
   ```

   It moves a span's padding outside its markers (`*word *` -> `*word* `),
   drops a span with nothing in it, and joins two spans of the same marker
   that have only whitespace between them, repeating until the line settles.

   **Do not strip the asterisks.** This step used to say
   `sed -E 's/\*+//g'`, which throws the emphasis away: the page sets those
   words in italic and the Markdown is the only record of it left, since
   `pdfmd` does not re-read the fonts. Merging keeps it.

   **What the asterisks were doing to the rendered page**, before this script
   existed: CommonMark will not close a span on a space, so `*word *` renders
   as the literal text `*word *`, and **tens of thousands of asterisks reached
   the rendered corpus** that way, across most of its files. The degenerate
   spans were worse than literal -- `* *` alone on a line renders as a bullet
   list whose item is `*`, and `**  **` as a horizontal rule, so a dozen-odd
   files carried horizontal rules nobody set. A residue is left after the pass,
   and it is a different defect (a row of `***********` the newsletter really
   prints as a divider, and stray `*` standing in for a superscript footnote
   marker -- `fix-ocr`'s).

   **Why merging is safe.** `<em>a</em> <em>b</em>` and `<em>a b</em>` set the
   same words in the same face, so the merge cannot change what a reader
   sees. The only claim it adds is that the page set one phrase where it may
   have set two side by side -- two table cells, two captions in a row -- and
   that claim is invisible in the rendering. A `*` in the wrong place *inside*
   a word would not be, which is why nothing else is touched.

   Every write is checked: the line's text with all markers removed and
   whitespace collapsed has to come out identical, or the line is left alone
   and reported `REFUSED`. Over the corpus it merged thousands of lines across
   most of its files, with no refusals and no text changed.

   It will not touch a span holding `[`, `]`, `<`, `>`, `|` or a backtick
   (`*[figure]*` is `detect-missing-figures`' marker and `*Obv.* *[figure]*`
   must stay two spans), a span with a `*` inside it, an escaped `\*`, or a
   gap with anything but whitespace in it -- `*A* and *B*` are two titles with
   a roman `and` between them, and `*Gharn* ā *ta*` is a word split by a
   diacritic the OCR set in another face, which is `fix-ocr`'s.

   Run this **before** `restore-italics`: that skill refuses a file whose
   emphasis is mangled, because it cannot tell a missing italic from a
   mangled one.

3. **Collapse severed paragraphs.** Find them with the script, which reports
   a line number and a label per break:

   ```
   scripts/detect_severed_paragraphs.py scan ONS_049
   scripts/detect_severed_paragraphs.py scan jons/*.md        # corpus sweep
   scripts/detect_severed_paragraphs.py scan ONS_049 --loose  # add weak cases
   scripts/detect_severed_paragraphs.py fix  ONS_050          # safe labels only
   ```

   `scan` exits non-zero when there is something to fix. It needs no PDF, so
   it runs on the whole corpus in seconds.

   **The rule reads the line before the break, not the continuation.** It
   stops mid-clause, with no terminal punctuation. The regex this step used to
   run tested how the continuation happened to be capitalised instead, and
   matched none of the real breaks in four files --
   [`references/severed-paragraphs.md`](references/severed-paragraphs.md).
   | Label | What it means | What the fix is |
   |:--- |:--- |:--- |
   | `severed` | the line ends on a function word (`of`, `in`, `and`, `the`) or a comma, or the continuation starts lowercase — none of which can end or begin a sentence | collapse one newline; `fix` does it |
   | `severed` | the same, where the tail needed reading before it could be recognised: a function word the OCR garbled (`Kirman ot` for `of`) or a two-word tail whose last word alone proves nothing (`was not`, `do not`) | collapse one newline; `fix` does it |
   | `fake-list` | the continuation starts `- `, so Markdown renders a bullet | collapse **and** restore the dash — see below |
   | `fake-ol` | the continuation starts `1252. `, so kramdown renders an ordered list — the number is a page or a year in the citation the break cut | collapse, delete the `{: start=}` IAL, and restore the number — see below |
   | `hyphen-split` | the line ends on a hyphenated fragment (`Muzaf-`) | join into one word, no space; `fix` does it |
   | `paren-split` | the line leaves a bracket open and the continuation closes it (`...of the same date (AH` / `1200/Ry.4). The coin...`) | collapse one newline; `fix` does it |
   | `paren-far` | the same, but the bracket closes more than 250 characters from where it opened | read it — usually two unrelated paragraphs |
   | `margin-cut` | WARN: the line above runs to the column margin, so the page ended it and not its author | read it and decide by hand; `fix` never touches it |
   | `maybe-severed` | `--loose` only: no terminal punctuation but the continuation is capitalised or a bare number | read it and decide by hand |

   **Why only one newline?** In CommonMark, `\n\n` is a paragraph break but a
   single `\n` inside a paragraph is a soft break that renders as a space.
   Removing one newline preserves the file's line-by-line structure (useful in
   diffs) while letting the text reflow as one paragraph. `fix` does this;
   when editing by hand, do the same rather than joining both lines into one.

   **Four of those labels carry an argument too long to keep here**, and each
   one matters only when the label appears.
   [`references/severed-paragraphs.md`](references/severed-paragraphs.md) holds
   the unclosed bracket -- the one mechanical proof in this step, and the OCR
   debris that used to blind it -- `margin-cut`, which reads line *lengths*
   rather than English and so needs its three-test prose gate, `paren-far`,
   and `fake-list`.

   **`fake-list` needs the scan, so `fix` refuses it.** An unordered marker
   interrupts a paragraph even without the blank line, so collapsing the break
   alone leaves the bullet rendering. The dash stands in for something the OCR
   dropped -- usually an em dash or an author's initial -- and only the page
   shows which, so read it off the render and decide the break separately. **Do
   not guess the initial** from numismatic general knowledge: of five guessed
   before the page was rendered, four were right and one was not. An em dash
   restored at the start of a line is safe to leave there, since `—` is not a
   Markdown bullet marker; only `-`, `*` and `+` need moving.

   **`fake-ol` is the same bug one character over, and `fix` refuses it for a
   second reason:** the `{: start="N"}` IAL that `scripts/fix_list_starts.rb`
   stamps on the false list has to be deleted along with the break, and `fix`
   can only ever collapse a newline. Repair it by hand -- remove the IAL,
   collapse the break, put the number back as the citation printed it -- then
   rerun `fix_list_starts.rb`, which will have nothing left to stamp.

   **`grep -n '{: start=' jons/<STEM>.md` is a wider net than the rule, and
   costs nothing**, because every false list carries that IAL whether or not
   the screen could reach it. A legitimate list keeps its IAL too, so the grep
   is a **worklist, not a verdict**: the tell is the line *above* ending
   mid-clause. The four tails that count as mid-clause, the two guards that
   kept every one of these off the report until one file carried ten through
   three clean passes, and the junctions that are not this bug at all, are in
   [`references/severed-paragraphs.md`](references/severed-paragraphs.md).
   **Two findings that are not this bug.** Both look like severed paragraphs
   and belong to other skills:

   - a **glued heading** leaves the line above ending on a noun with no
     punctuation (`...Spink's NC., May 1977, 201 Books` / `1977 Lists of
     Books for sale...`). The paragraph break is real; the defect is `Books`
     being stuck to the line above → `restore-headings`.
   - a **flattened list or family tree** is full of ` - ` separators, where
     the dashes are structure, not a cut sentence → `restructure-flattened-md`
     for a tree, `restore-lists` for a list. A list `pdfmd` glued into one
     paragraph (`1A: ... 1341. 1B: ...`) or wrote as labelled lines leaves
     no severed paragraph for this script to find at all; `restore-lists`'
     screen reads it off the scan.
     The script already skips lines with two or more ` - ` runs for this
     reason; if one slips through, don't collapse it.

   **The corpus sweep is a worklist, not a batch job.** `scan jons/*.md`
   reports `severed` findings in the thousands, at a sampled precision of
   around four in five -- so `fix` run across the whole corpus would collapse
   hundreds of breaks that were never cut. Do not do it. Work file by file,
   read each finding, and collapse what you have read. Expect the rule to be
   weakest in the heaviest files, which are heavy *because* their footnote
   apparatus and bibliographies are flattened. The false positives that
   remain each belong to another skill, and the classes `is_entry_boundary`
   already suppresses are listed in
   [`references/severed-paragraphs.md`](references/severed-paragraphs.md).
   **Never** apply this pass to fenced code blocks, tables, real lists,
   headings, front matter, or verse where line breaks are semantic. The
   script skips all of these, which is the main reason to prefer it over a
   regex over the whole file.

4. **Restore lost block boundaries**, where `pdfmd` dropped the blank line
   *between* two blocks instead of inventing one inside a paragraph. This is
   step 3's defect read backwards, and it has its own script because it needs
   evidence step 3 does not have.

   ```
   scripts/detect_lost_boundaries.py scan ONS_171        # CLEAN tier only
   scripts/detect_lost_boundaries.py scan ONS_171 --all  # add the OPEN tier
   scripts/detect_lost_boundaries.py rows ONS_171        # file/class/line/anchor
   scripts/detect_lost_boundaries.py fix  ONS_171        # CLEAN tier only, always
   ```

   What it looks like. Four blocks of ONS_171 page 3 arriving as two:

   ```
   ... and he will be remembered for a long time. Joergen Clauson-Kaas

   Annual General Meeting The AGM will take place on Saturday 25 May 2002 ...
   ```

   A signature and two section heads have been swallowed by the paragraphs
   beside them. Nothing there is misspelled, no table is involved, no heading
   marker is in the wrong place, and **no screen that reads the Markdown alone
   reports a thing** — the evidence for the boundary is the whitespace on the
   page, and the whitespace is exactly what was lost. ONS_171 went through
   `restore-headings`, `restore-lists`, `detect-missing-tables` and `fix-ocr`
   with all fourteen of these in place and every screen clean.

   **Where the evidence comes from.** A second OCR of the same PDF, stored at
   `$ONS_SECOND_DIR/<stem>/<stem>.ou.md` (`ONS_SECOND_DIR` defaults to
   `~/personal/ocr-junk`). Align the two token streams with `difflib`, and
   every boundary the second encoding has and ours lacks is a finding.

   It is not being trusted about *words* -- it is wrong about plenty of them.
   It is asked one question, about layout, which it answers from the same
   pixels and which our encoding does not answer at all. That argument, the
   escaped-`\*` defect that was refusing real cuts, and why the alignment
   guard is a neighbourhood rather than an equality are in
   [`references/lost-boundaries.md`](references/lost-boundaries.md).

   `scan` prints `no second encoding` and exits **2** where there is no
   second file, so it costs nothing in a corpus sweep and nothing mistakes
   the silence for a clean file. 2 is the repo's code for "could not reach my
   inputs": 0 is a clean file and 1 is a file with findings, both of them
   measurements, and this screen has measured nothing at all without a second
   encoding. It used to exit 0, so `survey.py` recorded `boundaries 0` for
   every file that had no second encoding and the `0` had to be read twice
   (#300). Now there is no row for those files; `survey.py show --unmeasured`
   lists them. Where there *is* one, `scan` takes seconds rather than minutes
   even on the largest file here, and needs no PDF and no render.

   | Tier | What it means | What to do |
   |:--- |:--- |:--- |
   | `CLEAN` | the prose before the boundary closes a sentence. Both encodings agree where the sentence ended; they disagree only about whether a blank line follows it | act on it |
   | `OPEN` | the prose before does not close a sentence. Usually the *second* encoding is at fault, having broken a block at a line break of its own. But a real head often follows a signature with no stop (`...By T.D. Yih` / `Introduction`), so it is reported under `--all` rather than dropped | settle on the page |

   Either tier can be wrong, so either can be rejected, and a rejection has
   to be written into the file or it does not survive the next run — that is
   the `boundary-ok` marker, below.

   The class routes the repair; it does not make it. It is read off the second
   encoding's own markup, because that encoding already decided what the block
   was:

   | Class | Owner |
   |:--- |:--- |
   | `HEAD` | `restore-headings` — it knows what marker the corpus gives a head, and will check it against the scan |
   | `BYLINE` | `restore-headings`; a byline is not a heading and wants no marker |
   | `LIST` / `BIBL` | `restore-lists` |
   | `PROSE` | this skill: insert the blank line and nothing else |

   **`fix` writes the CLEAN tier and nothing else**, and `--all` does not
   widen that — an `OPEN` finding is one where the second encoding is the
   likelier of the two to be wrong, and it is settled on the page. It inserts
   a blank line and *only* a blank line: the class says a head or a list item
   is in there, but giving it a `##` or a `1.` is `restore-headings`' and
   `restore-lists`' work, done against the scan. This pass only puts the
   block on its own, which is the precondition both of those screens need and
   neither can establish.

   Three guards refuse a cut, and all three were written after a pass on
   ONS_171 did the damage they describe:

   | Refusal | Why |
   |:--- |:--- |
   | the cut lands in a table row or a fence | the blank line would destroy it |
   | no whitespace at the cut | our encoding runs two lost blocks together *with a space* — that is what losing the blank line looks like. No whitespace means the alignment is off by a token. This is what the tier test cannot see, because the markup that fooled it is blanked before tokenising: `p. 8f.<sup>2</sup>` had `2` read as a new block's first word and the cut landed inside the tag |
   | the cut falls inside an open emphasis run | it would leave the run unclosed and the rest of the file in bold. ONS_171's `*Sultans of Malwa .Muhammad Shah II (.AH 917-22)*` is one run holding a heading and the entry under it; splitting the run and re-closing both halves is a real repair, but it is a judgement about what the emphasis was for, so it goes to `restore-headings` |


   **Verify the pass with counts, never with a diff dump.** A boundary pass is
   a whitespace-only change, and that is a property you can check exactly:
   the token multiset must be identical, the asterisk count must be
   identical, and the text must be unchanged after collapsing all whitespace.
   Also count the blocks whose emphasis delimiters do not balance — it must
   not rise — and the blocks opening with a space, which must be zero. Then
   run `detect_severed_paragraphs.py`, which is the real backstop: a cut that
   severed a paragraph is precisely what it reports, so its count must not
   rise either. On ONS_171 those checks caught two bugs a diff read had
   already passed over.

   **Count the doubled blank lines too, and revert a bad cut by alignment,
   not by line number.** `fix` can insert its blank where the block already
   broke a physical line, leaving `\n\n\n` — one cut, two blank lines. The
   severed screen then reports the *first* of the pair, so deleting "the
   blank line the screen named" removes the spare and leaves the cut
   standing, and every count above still balances: `re.split(r"\n\s*\n")`
   collapses the pair, so the block count does not notice, and the token
   multiset never would. On ONS_169 that cost a revert of a cut through
   `...the five trade mission members was (sic)` / `scheduled to meet
   President Truman`, which then sat in the file through a full clean sweep
   of every screen. (That site turned out to be two defects at once -- see
   the next paragraph, which is about the other one.) Two cheap checks close
   the doubling: count `\n\s*\n\s*\n` before and after and
   require it not to rise -- **not** that it be 0, which it is not: a number
   of them predate any of this -- and audit the boundaries by aligning
   the two token streams with `difflib` and asserting that every block
   boundary of the pre-pass file is still a boundary in the new one, except
   the ones you removed on purpose. That audit is what found it.

   **A revert does not settle a finding. Write the verdict into the file.**
   ONS_169's Truman cut came back. Reverting it was the whole of the last
   pass's response, and that was not enough, because the site is not only a
   doubled blank line -- it is a `CLEAN` finding that is *wrong*, and this
   screen holds no state of its own. The next pass's `fix` re-inserted it
   immediately, which is how the second revert came to be needed.

   Why it scores `CLEAN` is `SENTENCE_END_RE`, and the reason is a good one
   almost everywhere: the prose before the cut ends `was (sic) ---`, and
   `---` is admitted there as the horizontal rule `pdfmd` leaves where a page
   break fell, which is a stronger block boundary than any full stop. Here
   the page break fell *mid-sentence* -- the continuation carries the file's
   own `<!-- page-start page=40 -->` -- so the sentence runs straight across
   the rule and a blank line severs it. Nothing mechanical separates that
   from the ordinary case; only the page does.

   So record the reading, inline, naming the two tokens either side of the
   junction -- the same pair the screen prints around its own `||`:

   ```
   ...trade mission members was (sic) --- <!-- boundary-ok sic|scheduled page=40 reason=the page break fell mid-sentence, so the rule is pdfmd's and not a block end -->
   ```

   `scan` then leaves that finding out and says so (`[1 settled by
   boundary-ok]`), and `fix` never sees it, so the file can be left in a
   state where running the pass again is safe -- which it could not be
   before. `rows` counts it into a `# excepted N <stem>` line, so the verdict
   also reaches `screens.tsv`'s `excepted` column and a count that fell by
   three can be told from three repairs; until it did, a file whose findings
   had every one of them been read and rejected was recorded `0 0 0` -- the
   row a file with no findings gets -- and the render that bought the verdict
   was invisible to the next pass. The marker is keyed on text rather than
   on a line number, so it survives every later pass that moves lines, and
   it is scoped to the block it sits in, so the same token pair elsewhere in
   the file is not silently settled with it.

   Three things worth knowing before writing one:

   - **It must be a single inline comment on a line that has text on it.**
     `load` blanks a comment to spaces of the same length and leaves its
     newlines where they were, so a marker alone on its own line, or wrapped
     over two, becomes a blank line and splits the very block it was scoping
     itself to.
   - **A marker that matches nothing is reported `STALE`**, in every mode
     including `fix`, and makes the exit status non-zero. That is the one
     failure this mechanism can have, and it covers both mistakes: the
     standalone-comment slip above, and a later edit that changes the
     junction so the verdict needs re-reading.
   - **A third thing orphans a marker, and it is not a mistake at all: the
     second encoding being rebuilt under it.** The marker is keyed on *our*
     text, which is the right choice for surviving a pass that moves lines --
     but the finding it settles is keyed on the other encoding, and that file
     is regenerated whenever its `.part`s are re-OCR'd. A verdict written
     against one OCR of a page can wake up with nothing to settle, and the
     file then fails its own screen with the Markdown untouched.

     ONS_137 carried two of these. Both rejected a finding on printed p.12
     (`shown|Peculiar`, `coin|Small`) as a forced wrap at the column measure,
     both were measured into `screens.tsv` as `boundaries 0 0 3`, and both
     were already `STALE` in the commit that added them -- the pass had been
     run against the pre-remediation `.ou.md`, and by the time it was
     committed that page had been re-OCR'd and the two findings were gone.
     A third re-OCR, the one that fixed the page's runaway `\text {  $` loop
     (issue #309), left them gone.

     Read it as corroboration rather than as a loss: the verdict said there
     is no block boundary here, and the two later encodings agree by not
     claiming one. So the repair is to **delete the marker** -- there is
     nothing left for it to suppress, and keeping it means `scan` never exits
     0 again -- and to re-measure, which takes `excepted` down with it. Put
     the reading in the commit message, where it stays findable; do not
     reword the marker to match, because there is no finding to match.
   - **There is no `boundary-deferred`.** A finding nobody could settle
     belongs on the report, which is where it already is. The marker is for a
     verdict, not for an attempt.

   **It leaves kramdown work behind, and that has to be finished.** Numbered
   bibliography and footnote entries that were mid-paragraph are now at line
   starts, where kramdown reads them as ordered-list items and renumbers them
   from 1. On the file this was worked out on the pass more than doubled
   those warnings. Run
   `scripts/fix_list_starts.rb --fix jons/<STEM>.md` afterwards and re-run
   `lint_structure.py`; it took the file to 0 errors and 1 warning.

5. **Rejoin word-internal spaces** one fragment at a time. No regex is safe across the board, because not every short token should be merged. For each broken phrase:

   - Read the surrounding sentence so you can judge what the original word should be.
   - Run cspell to surface broken fragments:
     ```
     cspell --config cspell.config.yaml --no-progress --no-summary --unique --words-only "<path>" | sort -u
     ```
   - Try joining adjacent fragments and verify the result is a real word.
   - Apply via `Edit`, quoting enough surrounding context that `old_string` is unique.

6. **Re-run cspell** when done. Remaining unknowns should be proper nouns or numismatic terms — hand those off to the `fix-ocr` skill for normal classification and dictionary updates.

## Common merge patterns

The OCR engine breaks letter-spaced words at fairly predictable points. Examples drawn from this corpus:

- `Numi smat i c` → `Numismatic`
- `re lat i vely` → `relatively`
- `Soci ety's` → `Society's`
- `News I etter` → `Newsletter` (also `I` → `l`)
- `pub I i shed` / `subsequent Iy pub I i shed` → `published` / `subsequently published`
- `chrono Iogi cal` → `chronological`
- `col Iect i on` → `collection`
- `Iect i on` → `lection` (suffix; check the word before)
- `descr i bes` → `describes`
- `domi nant` → `dominant`
- `i ncIud i ng` → `including`
- `cone Iudes` → `concludes`
- `i nfIuence` → `influence`
- `Ianguages` → `languages` (leading `I` → `l`)
- `Iogi cal` → `logical`
- `tant`, `impor` — fragments of `important`

Capital-I-for-lowercase-l is endemic in these passages — assume any leading `I` followed by a vowel is really `l` unless the word genuinely starts with `I`.

## Patterns to watch for beyond words

- **Spaces inside paired punctuation** — `( c )` → `(c)`, `Vol . I` → `Vol. I`
- **Number-letter splits** — `l 9 6 5` → `1965`, `2 9 0 p p` → `290 pp`
- **Roman numeral splits** — `x v i i` → `xvii`, `p i s` → `pis`, `5 p l s` → `5 pls`
- **Bibliographic abbreviations** — `R s . l O` → `Rs. 10` (digit confusion: `l` → `1`, `O` → `0`)
- **Mid-sentence paragraph breaks** — physical line breaks in the source PDF become `\n\n` separators. Screen for these with `scripts/detect_severed_paragraphs.py` rather than by eye; step 3 has the detail.

## What NOT to do

- Don't blanket-strip asterisks from the whole file — only the affected ranges. Legitimate `*emphasis*` or `**bold**` elsewhere must survive.
- Don't merge tokens that already form valid English (`to be` is two words, not `tobe`).
- Don't change British spellings or rare transliterations — defer those to the user or to the `fix-ocr` skill.
- Don't touch fenced code blocks, inline code, URLs, image references, or front matter.
- Don't run destructive `sed -i` without a `.bak` and a post-edit diff check — the changes are far-reaching and easy to over-apply.
- Don't collapse a break the script labelled `fake-list`, `fake-ol`, `paren-far`, `margin-cut` or `maybe-severed` without looking at it. `fake-list` needs the dash read off the scan and `fake-ol` the number; `margin-cut` says the *line* was cut, which is not yet a claim that the sentence was; `maybe-severed` is ambiguous by construction, and legitimate one-line paragraphs (table-of-contents entries, short bibliographic fields, untagged headings, masthead lines) live in both of those categories.
- Don't turn a `fake-ol` finding into a list. The number is not a label and there is no list to restore — the paragraph is cut and the marker is an accident of where the cut fell. Equally, don't reach for this rule on a list that is real but flattened: items the page prints at one left edge, with labels counting up, are `restore-lists`' business.
- Don't widen the detection by matching on what follows the break. That was the old regex's mistake: it cost the skill every real instance in ONS_047, ONS_049, ONS_050 and ONS_051, because a severed line's continuation is capitalised about as often as not.
