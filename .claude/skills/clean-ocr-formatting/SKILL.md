---
name: clean-ocr-formatting
description: Repair four OCR layout artifacts in a `jons/` Markdown file -- per-word asterisks (`*word *` or `**word **`), words split with internal spaces (`Numi smat i c` → `Numismatic`, and the one-letter-wide form `B ā k ū ya` → `Bākūya` where a space landed on each side of a diacritic, which no spellchecker can flag), paragraphs severed mid-sentence by a stray blank line where `pdfmd` read one physical line of the scan as its own block (including the case where the continuation begins with an OCR'd dash that Markdown then renders as a bullet), and the mirror of that -- two blocks of the scan run together into one, so a section head, a signature or a list item renders mid-sentence. Use when an OCR'd file has passages wrapped in per-word emphasis marks, letter-spaced words, a word broken around its own macron or diacritic, a sentence that breaks off mid-clause and resumes in the next paragraph (including across an unclosed bracket), a one-item bullet list that is really the middle of a sentence, or a heading or byline swallowed by the paragraph beside it. Typically followed by the `fix-ocr` skill to clean up remaining single-word OCR errors.
---

# clean-ocr-formatting

This skill handles four OCR artifacts, and the second of them has two forms. The first three show up together when the source PDF used letter-spaced text or per-character styling (common with title styling, italic body text, or laser-printed pre-1980 typescripts); the fourth is independent of them and needs a second encoding of the PDF to see at all:

1. **Per-word asterisks** — every word wrapped in `*word *` or `**word **` instead of one span enclosing the phrase. Merged into one span per phrase by `scripts/merge_emphasis_runs.py`, never stripped: the emphasis is the page's and the Markdown is the only record of it.
2. **Word-internal spaces** — `Numi smat i c` for `Numismatic`; `re lat i vely` for `relatively`; and the one-letter-wide form, `B ā k ū ya` for `Bākūya`, where the extractor put a space on each side of a diacritic. The letter-spaced form is surfaced with cspell (step 5); the diacritic form **cannot be**, because a break one letter wide leaves no misspelling to flag, so it has its own screen — `scripts/detect_split_words.py`, which keys on the shape of the break and confirms every join against the PDF's own text layer (step 6).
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
| a boundary refusal you did not expect, a finding you think the screen should have reported, a change to its guards, or a `CLEAN` finding you mean to reject or a `boundary-ok` marker gone `STALE` | [`references/lost-boundaries.md`](references/lost-boundaries.md) |
| an `UNCONFIRMED` or `MARKUP` split word, a `split-ok` marker gone `STALE`, or a change to what `detect_split_words.py` will write | [`references/split-words.md`](references/split-words.md) |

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
   diacritic (#429). That gap is not whitespace, so this screen leaves it --
   but it is one accident with the split, and `detect_split_words.py` in step
   6 now repairs both halves at once, calling this screen over the mended line
   to settle the spans. It is not `fix-ocr`'s, as this line used to say.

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

   Since #476 it also writes the `severed` row of `docs/screens.tsv`, through
   two modes `survey.py` calls and you need not: `batch` is what `fix` writes
   unasked and `rows` what it refuses, so the two columns are this table's own
   split, measured rather than estimated. The row matters most **after** a
   `detect_lost_boundaries.py` pass, not only before one -- see below.

   **A break you read and rejected goes in `docs/exceptions.tsv`** under the
   screen name `severed` (#521). No in-file marker is honoured -- `severed-ok`
   was considered with that issue's option 2 and declined -- and the table is
   read in every mode, `fix` included, which is the point rather than a side
   effect: a break a reader has called a real block boundary is one `fix`
   would otherwise collapse, pulling the next section's run-in sub-label into
   the last item of the list above it. A row's `pattern` is matched against
   **both sides of the break**, the line above and the line below joined by
   ` + ` exactly as the reports print them, because a finding here is about
   the break and not about a line -- and the rows already written name
   whichever side the reader was looking at. This screen reads the Markdown
   alone and has no page, so a row scoped `page:N` matches nothing and reports
   `STALE` rather than widening to the file.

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

   `scan` prints `no second encoding` and exits **2** where there is none, so a
   `0` in the `boundaries` row is a measurement and a missing row is not a zero
   (#300); `survey.py show --unmeasured` lists them. Where there *is* a second
   encoding, `scan` takes seconds rather than minutes even on the largest file
   here, and needs no PDF and no render.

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
   broke a physical line, leaving `\n\n\n` -- one cut, two blank lines -- and
   every count above still balances, so the doubling needs two checks of its
   own: count `\n\s*\n\s*\n` before and after and require it not to rise --
   **not** that it be 0, which it is not -- and audit the boundaries by
   aligning the two token streams with `difflib`, asserting that every block
   boundary of the pre-pass file is still a boundary in the new one, except
   the ones you removed on purpose.

   **A revert does not settle a finding. Write the verdict into the file**,
   inline, naming the two tokens either side of the junction -- the same pair
   the screen prints around its own `||`:

   ```
   ...trade mission members was (sic) --- <!-- boundary-ok sic|scheduled page=40 reason=the page break fell mid-sentence, so the rule is pdfmd's and not a block end -->
   ```

   It has to be **a single inline comment on a line that has text on it**: a
   marker alone on its own line, or wrapped over two, becomes a blank line and
   splits the very block it was scoping itself to. `scan` then leaves the
   finding out and says so (`[1 settled by boundary-ok]`), `fix` never sees
   it, and `rows` counts it into a `# excepted N <stem>` line, so the verdict
   also reaches `screens.tsv`'s `excepted` column and a count that fell by
   three can be told from three repairs. The marker is keyed on text rather
   than on a line number, so it survives a pass that moves lines, and it is
   scoped to its own block. **A marker that matches nothing is reported
   `STALE`**, in every mode including `fix`, and makes the exit status
   non-zero.

   Before writing one, or when one reports `STALE`, read
   [`references/lost-boundaries.md`](references/lost-boundaries.md): why a
   revert alone brings the cut back, what makes a wrong finding score `CLEAN`,
   the three things that orphan a marker -- one of them not a mistake at all
   -- which line of a doubled pair the severed screen names, and why there is
   no `boundary-deferred`.

   **It leaves kramdown work behind, and that has to be finished.** Numbered
   bibliography and footnote entries that were mid-paragraph are now at line
   starts, where kramdown reads them as ordered-list items and renumbers them
   from 1. On the file this was worked out on the pass more than doubled
   those warnings. Run
   `scripts/fix_list_starts.rb --fix jons/<STEM>.md` afterwards and re-run
   `lint_structure.py`; it took the file to 0 errors and 1 warning.

5. **Rejoin letter-spaced words** one fragment at a time. No regex is safe across the board, because not every short token should be merged. This step is for the `Numi smat i c` form; the diacritic form is step 6 and is not done by hand. For each broken phrase:

   - Read the surrounding sentence so you can judge what the original word should be.
   - Run cspell to surface broken fragments:
     ```
     cspell --config cspell.config.yaml --no-progress --no-summary --unique --words-only "<path>" | sort -u
     ```
   - Try joining adjacent fragments and verify the result is a real word.
   - Apply via `Edit`, quoting enough surrounding context that `old_string` is unique.

6. **Rejoin the words broken around a diacritic** with the screen, which
   confirms each join against the PDF and needs no render:

   ```
   scripts/detect_split_words.py scan ONS_190       # report, change nothing
   scripts/detect_split_words.py scan ONS_190 -v    # every class, not only
                                                    #   the ones needing a page
   scripts/detect_split_words.py rows  ONS_190      # what needs a page read
   scripts/detect_split_words.py batch ONS_190      # what the text layer settles
   scripts/detect_split_words.py fix   ONS_190      # write CONFIRMED + LEXICON
   ```

   `B ā k ū ya` for `Bākūya`, `Lach ī n` for `Lachīn`: `pdfmd` put a space on
   each side of the diacritic, and the word is now unfindable by search and
   unreadable as a word. **cspell is structurally blind to it** — the break is
   one letter wide, so no misspelling survives it — which is why this never
   showed up in the dictionary pass, and why 4,540 of them reached the
   rendered corpus.

   | Verdict | What it means | What happens |
   |:--- |:--- |:--- |
   | `CONFIRMED` | the join is a whole word in this file's own PDF text layer | `fix` writes it |
   | `LEXICON` | not there, but attested twice or more in the pooled text layers of the affected files | `fix` writes it |
   | `UNCONFIRMED` | no witness — often a diacritic standing alone on purpose (`the retroflex ' Ļ '`, a French `à`) | read the page, then repair or write a `split-ok` |
   | `SPAN` | the break sits inside emphasis `pdfmd` cut at the diacritic (`*Al-K* ā *mil f* ī *at-T* ā *r* ī *kh*`) | `fix` mends the word and rewrites the group as one span: `*Al-Kāmil fī at-Tārīkh*` |
   | `MARKUP` | emphasis this screen may not rewrite: it would reach into roman prose, cross a `[`, `|` or backtick, mix `*` with `**`, or close over a break it cannot repair | left alone |
   | `CMAP` | the word is broken by a codepoint nobody has decoded (`Gharn ā \x08 a`) | left for #222: a join would repair half the word |
   | `WORD` | the publisher set the diacritic as a word, and the text layer says so (`trouvé à Umm-Hajarah`) | settled, no marker needed |
   | `ISOLATED` | no word token on either side (`# ë` alone on a line) | nothing to join |
   | `REFUSED` | the join would land in an HTML comment or a fenced block | left alone |

   `fix --all` is not offered. A file is either finished or untouched (#429),
   and one typo should not be able to rewrite the corpus.

   **Run `fix` until `batch` prints nothing.** A pass can expose a join the
   one before it could not see, so the file is finished at the fixpoint, not
   after one run.

   **Verify by counts, not by a diff.** The pass deletes spaces, and on a
   `SPAN` line the delimiters it closes over, so the file must come out
   byte-identical with whitespace *and* asterisks stripped -- that is the
   whole claim, that nothing but spacing and a span boundary moved. Every
   repaired line must also be a `merge_emphasis_runs` fixpoint, and the count
   of markers kramdown cannot close (`\*\s` or `\s\*`) must fall. `scan` re-run
   must report no `CONFIRMED` or `LEXICON` left. Then audit the *words* the
   pass created -- the whitespace invariant cannot tell a join in the right
   place from one in the wrong place -- by requiring every token new since the
   pre-pass file to be attested in a text layer
   ([`references/split-words.md`](references/split-words.md)). That last check is what
   caught the two bugs a diff read had passed over. **Expect cspell's unknown
   count to rise** — `Akhl` and `Ardab` leave the list and `Akhlāt` and
   `Ardabīl` join it, which is the repair working.

   Run it **after** `merge_emphasis_runs.py`, which settles where the emphasis
   markers are, and before `restore-italics`. The order is not a convenience:
   a `SPAN` repair is refused on any line that screen would still rewrite on
   its own, so a file it has not been run over keeps findings this one could
   otherwise have closed.

7. **Re-run cspell** when done. Remaining unknowns should be proper nouns or numismatic terms — hand those off to the `fix-ocr` skill for normal classification and dictionary updates.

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
