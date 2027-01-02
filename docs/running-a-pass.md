# Running a pass over a file

`docs/skill-list.md` says which skill to reach for and in what order. This
page is about the other half: how to spend a pass's budget, because a single
file's `screens.tsv` row can cost anywhere from a few thousand tokens to well
over a million depending on how the work is arranged, and the arrangement
matters more than the number of findings does.

Two measurements frame everything below, both from `jons/ONS_171`:

- The six subagent readers on the `ll`-family pass cost **258k tokens
  between them**. The main thread cost **~1.5-1.6M**.
- Eighteen crop sheets carrying every finding on that pass came to about
  **27k image tokens**, none of it in the deciding context.

So the images were never the problem. The deciding context was, and it was
full of text that had been pulled into it for no better reason than that it
was convenient to print.

## Why the main thread is the expensive place

Cost is quadratic in transcript length, not linear in tool calls. Each
assistant turn re-reads the whole accumulated prefix, so a fat tool result in
turn 5 of a 35-turn pass is paid for thirty times, not once. A 10k-token
command output is not a 10k-token decision; it is closer to 300k.

That single fact drives the rest of this page. Everything here is a way of
keeping something out of the deciding context, or of getting it out again
once it has served its purpose.

## Load a skill's argument only when its screen fires

The pages a pass reads *before* it starts are a fixed cost: paid before any
finding exists, and paid again every time a long conversation compacts and the
skills are re-injected. Since #348 the largest skills keep their hard
constraints, marker vocabulary, verdict tables, workflow and commands in
`SKILL.md`, and hold the per-verdict argument -- the thresholds, the measured
history, the worked cases -- in a `references/` directory behind a trigger
table.

So **run the screens before reading the argument.** Every screen in the usual
cluster reads the Markdown alone, or a second encoding already on disk, so the
whole set costs no render; and each reference names the finding that should
send you to it. On a file where four verdicts report zero, four of those pages
are a cost you never pay. Reading a skill end to end, references included,
pays for every defect the file might have before knowing which ones it does.

## Eye reads go in subagents

The turns that need to look at a page are not the turns that need to hold the
file. Split them.

1. **Build one worklist with the Markdown-only screens first.** Those cost
   nothing to run and they are what decide which pages are worth opening.
2. **Turn it into stacked crop sheets** —
   `.claude/skills/shared/crop_sheets.py sheets <STEM> --rows rows.tsv`, about
   five findings to a sheet. ONS_162's 65 findings came to 11 sheets.
3. **Dispatch readers in parallel**, giving each the sheet paths, the rows
   file, and a strict reply format: `L<line> <old> => <new>`, `OK`, or `?`.
   Tell them to report pixels, not to reason from what a name "should" be,
   and that `?` beats a guess.
4. **Keep the deciding in the main context.** The reader says what the scan
   shows; the pass decides what to write.

A whole-page render goes to a subagent too, for the questions a crop cannot
answer: whether a block is complete, how a table is ruled, which footnote
digit is printed.

Their images die with them instead of riding in context for the rest of the
pass, which is the whole point: on the ONS_202 pass, routing every eye read
this way left essentially no page images in the deciding context at all.

Two readers on the same token is cheap and worth it for anything that changes
a word corpus-wide or restores a source typo. That is what settled ONS_162's
`Vosioka` and `[991AH]`.

### A reply file is not a batch

A reader's replies are evidence; turning them into edits is a second job with
its own failure modes. Four of them showed up on the writeback of `ONS_175`'s
and `ONS_178`'s reply files, and only one was caught by the checks `apply_edits.py` already makes.

- **A bare `?` is a refusal, not a reading.** It is in the reply format above
  for exactly that purpose, and a builder that treats the `new` side as text
  writes a literal question mark into the prose: `*Obve) se*` became `? se*`,
  which destroyed the emphasis around the span as well as the word. 22 of
  1,125 replies on those two files were `?`. They belong on a held list --
  a page still to read, not a verdict.
- **The span may sit inside a longer word.** `Tegi` is a reading of `Tegī` and
  also the first four letters of `Tegin`; `SPnpnwh` sits inside `nnSPnpnwh`.
  A line-level replace rewrites the longer token too, and nobody read that
  one. Test both edges of every occurrence against the line before batching
  it, and hold what fails for per-site anchoring -- 18 replies on those two
  files.
- **The line numbers go stale.** A reply records the line the span was on when
  it was read, and commits land on the file afterwards. Re-anchor by searching
  the current text for the span; where the span is on several lines, the
  recorded number is the tiebreak and not the answer.
- **Two readers on one span may disagree**, which is the point of asking two.
  The batch has to notice, rather than let whichever reply sorts last win.

The check that catches the first of those is neither a match count nor a line
count, because the replacement is well-formed and lands on a single line. It
is the **emphasis balance per line** -- the number of lines carrying an odd
count of asterisks, from *Rehearse a mutating `fix` on a copy* below. On that
writeback it moved by exactly one line, and that was the whole of the signal.

## A proposal is cheaper than a tile

Before turning a letter finding into a crop, ask whether the answer is already
in the corpus. `propose_confusions.py scan <STEM>` (#391) reads
`confusions.tsv`, scores each candidate against the corpus lexicon and offers
a reading only where the matrix edit is the unique attested one — `Smimova` →
`Smirnova`, `tndent` → `trident`, `kuru5` → `kuruş`. On `ONS_176` the first
eye read found **374 of 452 corrections were these families**, so a proposal
list is the largest single saving available on the remaining files.

Read the list in the ordinary way — the deciding context, one token per line,
no image — and send only the candidates the matrix could not settle to a sheet.
**Do not tile a letters-only proposal.** The matrix has already read the
letters; a tile spent on `Smimova` is a tile not spent on the token no screen
could name. A **case** proposal is the exception: `luly` → `July` and `llisch`
→ `Ilisch` carry `NEEDS-RENDER`, because the Hard constraints require the page
image for a capitalisation change, and that is a crop-sheet job.

Adjudicate in the TSV `corpus <STEM> --out` writes, not in a hundred edits:
`edits` turns the accepted rows into an `apply_edits.py` batch, and
`apply_edits.py` still does the dry run and the line-count check. The count
on each batch line is the screen's own, so `apply_edits.py`'s count check is
a real second opinion: where the file holds the token somewhere the screen
did not report it (`100kuru§`, a marker, a longer word), the batch anchors
each reported line instead of replacing every occurrence. A rejection retires through the usual vocabulary — dictionary,
`glyph-ok`/`source-typo`, `script-*`, or `docs/exceptions.tsv` for a class —
so the next pass does not re-read it.

## Rehearse a mutating `fix` on a copy

Nine scripts write a `jons/` Markdown file. Before letting one touch the
corpus, run it somewhere else and measure what it did:

```sh
mkdir -p /tmp/t/jons && cp jons/ONS_183.md /tmp/t/jons/ && cd /tmp/t
.../detect_section_heads.py fix ONS_183        # writes ./jons/ONS_183.md
```

All nine resolve their argument the same way: an explicit path is honoured, and
a bare stem -- or `--all` -- is read against the current directory. Six of them
did not until #279; they rebuilt the path from `__file__`, so a rehearsal in
`/tmp` rewrote `jons/` and the "wrote ..." line named a path under the repo.
The rule, the census, and why `PDF_DIR` and `ONS_SECOND_DIR` stay anchored to
the script, are in `.claude/skills/shared/mdpath.py`.

The rule is not only for scripts that write. A read-only screen whose check is
"edit the anchor, re-run me, the finding should flip" needs it just as much:
`detect_tables.py` kept rebuilding `jons/` from `__file__` and could not verify
a table rebuild before it was applied (#342). If a screen's documented loop
edits the Markdown, rehearse it on a copy the same way, and expect a refusal
rather than a verdict if it resolved the repo's file.

This is not belt-and-braces over `git checkout`. `scan` prints verdicts, not a
diff, and the three defects in `detect_section_heads.py`'s cut (one of them a
crash that discarded a whole file's repairs) showed up in none of them --
only in the rehearsed output. Verify that output by the section below: counts
and tallies, not a diff dump. The ones worth measuring on a `fix` that moves
emphasis or structure are the word count, the emphasis balance per line, and
the number of headings.

## Splice by index, not by a string literal

On a file whose damaged spans carry backslashes -- an escaped `\*` or `\[`,
which `pdfmd` leaves wherever the page printed the character literally -- do
not write the span as a literal in Python, Ruby or a shell quote and match on
it. Every layer between the file and the match has its own opinion about a
backslash, and the failure mode is the expensive one: the script echoes a few
hundred tokens of itself plus a traceback into the deciding context, and the
rewrite echoes both again.

Locate the span by an anchor containing no backslash, slice by index, and make
the script prove the slice before it writes. The bytes come from the candidate
inventory, which is the other reason to build one (*Build the inventory once*,
below):

```python
old = inventory[1418]["span"]       # the exact bytes, read from the inventory
i   = text.index("an anchor with no backslash in it")
j   = i + len(old)
assert text[i:j] == old             # prove the slice before writing anything
text = text[:i] + new + text[j:]
```

The signal arrives at the first failure, not the third; on ONS_202 three
rewrites were paid for before the switch. Start here whenever the inventory
shows a backslash in the span.

## Verify with counts, never with a diff dump

A diff is the most expensive way to prove a change and among the weakest.
The worst single call on the ONS_171 pass was a closing
`git diff --word-diff`: **10.8k tokens** to display two-letter changes buried
inside 2,000-character prose lines, after a line invariant and a substitution
tally had already proved the same thing for about 400.

Use these instead:

```sh
# the line invariant: structure did not move
git diff --no-index --numstat old.md new.md

# the substitution tally: every edit reconciled against its expected count
git diff -U0 | grep -aoE "\[-[^]]*-\]\{\+[^}]*\+\}" | sort | uniq -c
```

The tally is not merely cheaper, it is better evidence. It reconciles each
class of edit against the count the worklist predicted, so the thing to read
in prose is the handful of sites where the count disagrees — not the whole
diff, which tells you only that something changed somewhere.

The same applies to a screen: measure the `screens.tsv` row with `rows`,
and check that the count moved rather than that one finding vanished from one
bucket.

This is not only the cheaper proof, it is the one that works. On ONS_202 the
line invariant, a word multiset and the screen deltas between them caught two
real bugs that a reading of the diff had already passed over.

### When what changed is a cutter, the counts come from the ink

The same rule reaches past the Markdown. `garble_tiles.py` spent an unknown
number of passes placing most of its crops a printed line below the word they
were labelled with, and no count in any of the above would have shown it: the
file was untouched, the screens all agreed, and the sheets looked fine, because
a crop that lands on some other word looks like a legible tile of that word
(#448). Four readers found it; nothing in the toolchain did.

So a change to anything that cuts pixels is verified the same way a change to
the text is -- with a program and a tally, not by looking:

```sh
ONS_ARCHIVE_DIR=... tools/measure_tile_placement.py <STEM> --verbose
```

It takes its answer from the ink rather than from the text layer, because a
`get_text(clip=box)` check proves only that the box agrees with the layer, and
a layer unregistered to its own page image is the condition the calibration
exists for -- it would pass a tile whose pixels are a line away. Reading its
output, and why the oracle is built the way it is, are in the script's own
docstring. The oracle does not depend on the cutter, so it is cached per file:
the first run on a file costs about a minute and every run after it seconds.

The generator now makes the cheap half of this check itself, on every `sheets`
run, and refuses to write a sheet when more tiles had to be moved onto the
right line than were already on it. **A `sheets` run that reports tiles
`moved`, or many `unverified`, is saying something about the file and is worth
reading before the sheets are.**

### Count with `git grep` or `rg`, never with plain `grep`

A single NUL byte anywhere in a file makes plain `grep` treat the whole of it
as binary and report **nothing** for it, whatever you search for -- no match,
no warning, exit 1. It does not fail loudly so that a pass notices. It fails
exactly the way a clean file does:

```sh
$ grep -c 'Lashkar' jons/ONS_190.md     # the word occurred 6 times
$ echo $?
1
```

The form that actually bites is the corpus-wide sweep, because the answer
looks complete:

```sh
$ grep -rl 'Lashkar' jons/              # 15 files, and ONS_190 silently absent
```

`grep -a`, `git grep` and `rg` all answer correctly, as does reading the file
in Python -- so the repo's own screens were never affected. What is affected
is the ad-hoc verification typed at a shell during a pass, which is precisely
where "0 lines still hold X" gets established. This is
[a `0` is a measurement](#a-0-is-a-measurement-a-missing-row-is-not) with the
measurement removed: a count nobody took, wearing the face of a count of zero.

`jons/` holds no NUL today, and the `control-code` trace in
`.claude/skills/fix-ocr/traces.tsv` now reports one as a finding if it comes
back. Neither is a reason to type `grep`: the trap costs nothing to avoid and
leaves no trace when it springs (#430).

### Running the repo's own tests

    make test

That is the whole suite, and since there is no CI it is also the only thing
that runs it. It takes seconds and needs no environment: no test reaches the
PDF archive, and the two that name `ONS_ARCHIVE_DIR` set it themselves, at a
fixture. Each test prints its verdict on its last line and that is what the
run shows; a failure prints everything the failing test said and stops the
suite there.

`make test-plain` and `make test-uv` run the two halves, which exist for one
reason. Every test under `tools/` takes a plain interpreter except
`tools/test_batch_ocr.py`, which carries a PEP 723 header naming `mlx-vlm`:
run that one with `python3` and it raises `ModuleNotFoundError: No module
named 'mlx'` -- which looks exactly like a real failure, and has twice been
written into a merged pull request description as one. Under `uv run`, which
reads the header and builds the environment, it passes. It is not a known
failure and it is not pre-existing damage. The `Makefile` reads that header
off the files rather than naming the one file, so a second PEP 723 test
cannot quietly join the plain half and fail there.

Running one test by hand is fine -- that is how you read a failure -- but
keep `python3 -B`: a stale bytecode cache has masked a check before.

## Build the inventory once

Put the candidate inventory in a `scratchpad/` file and address it by line
range from then on. The ONS_171 pass printed the same site list four
different ways — inventory, rows file, "exact spans", tally — about 8k tokens
of near-duplicate, all of it resident for every turn afterwards.

**Then read the bytes from the inventory, not from the corpus file.** Give it a
column for the exact span as well as the line number, fill it in one sweep at
the start, and have every later step read that. Re-fetching a line to look at
it again is the single biggest avoidable cost on a pass, and it is easy to
underestimate, because this corpus's lines are not line-sized: `pdfmd`
flattens a whole printed paragraph onto one line, so "just grab a few lines to
check" is a paragraph-sized read, repeated once per step that touches the
site. The ONS_202 pass pulled the same half-dozen lines back several times
each, for want of one place holding line number and exact bytes together.

Batch exploratory greps, and batch the verification screens, into single
calls for the same reason.

## Write down every verdict of *no*

A render is the budget, and the cheapest render is the one nobody pays twice.
Every screen holds no state, so a finding you read against the page and
**reject** comes back on the next run looking exactly like work — and the next
person crops the page again to reach the verdict you already reached. Before a
pass is finished, each rejection has somewhere to go:

- one site -> an in-file marker (`glyph-ok`, `boundary-ok`, `script-ok`,
  `head-ok`, `source-typo`);
- a whole class -> a row in `docs/exceptions.tsv`.

Since #521 **every** screen in the table can be told. Seven could not --
`tiles`, `italics`, `italics-ambiguous`, `punctuation`, `severed`, `figures`
and `quotes`, a third of the table's findings -- so on those rows a rejection
had nowhere to go at all, and the verdicts passes wrote into `exceptions.tsv`
for them sat there unread. Two consequences for a pass. **A row in one of
those screens is worth re-measuring before trusting it**, because it may be
carrying rejections somebody already made: `survey.py run --stale` is the
command, and it names the input that moved. And **write the pattern from what
the screen prints**, which differs screen by screen -- `docs/exceptions.tsv`'s
own header lists what each of the seven matches a pattern against, and which
of them have no page and so cannot honour a `page:N` scope.

`docs/ocr-conventions.md`, "Recording a finding you have read and rejected",
has the table of which marker answers which screen. Two habits that go with it:

- **`survey.py show --file <STEM>` before starting** prints what was already
  settled on that file and why, which is the question a later pass could not
  previously ask. Read it instead of re-deriving it.
- **Watch for `STALE`.** A marker or row matching nothing means the text it
  excused has gone, so the verdict guards nothing. It is printed on stderr in
  every mode, `fix` included.

The counts stay honest either way: `screens.tsv` carries an `excepted` column
beside `rows`, so a row that fell by 71 can be told from 71 repairs.

### And write down *where* you read it

A marker without a coordinate records the verdict and loses the place. That
sounds like bookkeeping and is not: the anchor it falls back on is the Markdown
line, `pdfmd` flattens a printed paragraph onto one of those, and #449 measures
what happens when the paragraphs are broken back into printed lines --
**126 of ONS_163's 154** `glyph-ok`/`source-typo` markers end up on a line that
no longer holds their token. The whole apparatus is then verdicts nobody can
find again.

So a verdict marker carries `page=` and `rect=` the way `script-*` does;
`docs/ocr-conventions.md`, *Say where it was read*, has the frame and the
per-token convention. Three commands, and the order matters:

```sh
tools/verdict_rects.py scan <STEM> --verbose   # which markers have no box, and why not
tools/verdict_rects.py fix  <STEM> --write     # write the ones the alignment settles
tools/check_rect_band.py    <STEM> --verbose   # read the ink inside each box back
```

**The third is not optional, and it is not the same check as the second.**
`verdict_rects` takes its boxes from the PDF's text layer, so every check that
also reads the layer -- a `get_text(clip=...)`, a page search, the alignment
itself -- proves only that the layer agrees with itself. `check_rect_band`
renders the page at native dpi and hands the band to tesseract, which is the
same *the counts come from the ink* rule the section above states for a cutter,
applied to a coordinate. It is CPU rather than tokens: about four seconds a
file, and no image reaches anybody's context.

It earns its keep immediately. Run over ONS_163's 152 existing rects -- every
one of which passed #450's clip check, 147 of 152 returning the token it named
-- it reports five confident disagreements, and
`tools/render_rect_overlay.py ONS_163 --page 22` shows why: on that page the
text layer sits a printed line above its own ink, so two boxes that the layer
vouches for are drawn round *seen on the rupees of* rather than round
`Shadhurah` and `Seorha`. That is #417's drift, found by reading pixels and
invisible to everything else in the toolchain.

### A `0` is a measurement; a missing row is not

Three states, and only two of them are in the table:

| in `screens.tsv` | means |
| --- | --- |
| a count | the screen ran and found that many |
| `0` | the screen ran and found nothing |
| no row at all | nobody asked, or the screen could not reach its inputs |

There is a fourth state the table cannot hold at all, because it is about the
table rather than in it: **a screen that has no row for any file**. Nothing
distinguishes that from a screen that does not exist, which is how six of them
went uncounted at once (#476) -- a file reads clean because the screens with
something to say about it were in no worklist. `python3
tools/test_screen_registry.py` is the check; it fails if a `detect_*.py` under
any skill is in neither `survey.py`'s `SCREENS` nor its `UNREGISTERED`.

A screen that cannot reach its inputs -- no scan under `$ONS_ARCHIVE_DIR`, no
second encoding under `$ONS_SECOND_DIR`, no Markdown where the stem said --
exits **2**, and `survey.py` leaves whatever row was there untouched: same
count, same old date. `0` and `1` are both measurements, 1 being a screen
with findings, so neither could ever have carried this.

Read the gaps with `survey.py show --unmeasured`, or per file at the foot of
`survey.py show --file <STEM>`. It separates the permanent gaps -- `boundaries`,
`words` and `script` on a file with no `<stem>.ou.md` -- from the backlog. That
split used to put most of the corpus on the permanent side and no longer does:
nearly every file has a second encoding now, so read the command rather than
this sentence.

**This is why a pass sets `ONS_ARCHIVE_DIR` before it measures anything.**
Issue #300 is what the alternative looked like: the four rendering screens
used to report a missing archive by writing nothing to stdout, `survey.py`
counted the empty output as zero findings, and the row went in as `0` with
that day's date. Nearly every file in the corpus read clean on `headings`,
`tables`, `figures` and `lists` at once. ONS_183's four fresh zeroes were
standing in for 44, 18, 17 and 8 -- and a current date is the one thing that stops anybody
re-measuring. A stale row at least invites the trip.

### And a count is only about the part the oracle could see

The same distinction one level down, issue #362: the three states above are
about whether a *row* exists, and they say nothing about whether the row's
screen could see the whole file. Where a second encoding has no counterpart
for a region of ours, every tier of the `words` screen reports nothing there
-- and nothing is also what it reports for a region both encodings agree on.
A `words` count therefore read as "this many findings, and the rest of the
file is screened", when on the worst files a large share of the text had never
been compared against anything. The share is per file and the spread is wide,
so read the column rather than assuming a corpus average applies.

So the screen now reports its own blind spot, and `screens.tsv` carries it in
a `blind` column beside `rows`, written `unscreened/total` in our tokens:

```sh
survey.py show --file <STEM>      # the `-- words:` line at the foot
```

Three habits follow from it:

* **A low `words` count on a file with a high blind share is not a clean
  file.** It is a clean sample of unknown size. Say which when reporting one.
* **No marker settles a blind token**, because there is no finding to settle.
  `glyph-ok` and an `exceptions.tsv` row both record a verdict on something a
  screen reported; this is a region nothing reported. Only a page read or a
  better encoding reaches it.
* **An empty `blind` column is not a zero**, for exactly the reason the
  section above gives: the row predates the measurement. Zero unscreened
  tokens is the strongest claim the screen makes and no row makes it by
  default.

The share is a lower bound by construction -- it counts our tokens whose want
of a counterpart follows from the pairing arithmetic, and not the ones that
were compared against the wrong token and rejected. `disagreements()` in
`detect_word_disagreements.py` is where that is reasoned out.

**Read the column within a screen's rows, not across two screens'** (#363).
The `clusters` row reports a blind share too, and its denominator is the
file's spellchecker unknowns rather than its tokens, because the unknown list
is the whole of what that screen screens -- measured over tokens it would put
the same forty-odd per cent on every row in the corpus, which is a constant
and not a measurement. So a 2% there and a 2% on the `words` row of the same
file are not the same claim, and `triage`'s loud flag deliberately reads only
the `words` row. Each screen says which population it measured in its `scan`
footer.

### A screen's stdout is rows, and nothing else

The same defect with the sign reversed, issue #316: `run_screen()` counts
every non-blank, non-`#` line of a screen's **stdout** as one finding, and
MuPDF writes its own diagnostics -- a dead font, a broken cmap, a bad stream
length -- to stdout too. So a screen that opened a PDF with a production
fault in it recorded one phantom row. #300 wrote a `0` where the screen had
not run; this wrote an `n+1` where it ran and found `n`.

`ONS_058` is the worked case. One MuPDF line, four screens that open the PDF,
and four inflated rows: `figures` 2 for 1, `headings` 3 for 2, `tables` 1 for
0, `lists` 1 for 0. Nothing in the table could show it -- a row of 2 is
indistinguishable from a row of 1 plus a font warning without re-running the
screen.

The screen's own courtesies count too, which is what #476 added to this: a
`{path}: clean` line is a stdout line, so a screen that says so reads as one
finding on every clean file; a per-file header above a list of findings reads
as one more than there are; a report that prints two lines per finding reads as
twice as many. Three of the four screens registered in #476 had one of those
shapes, which is why each got a `rows` mode of its own rather than a flag on
the mode a person runs. The worst of the four printed its own **docstring to
stdout** on a usage error -- 60-odd lines, exit 2 -- and a count taken off it by
hand went into a commit message as evidence that a pass had not made anything
worse. `survey.py` would not have been fooled, because exit 2 means *not
measured* whatever is on stdout; a person reading the same output was.

So anything a screen has to say that is not a finding goes on **stderr**,
where `survey.py` reads it only to explain a refusal. A mode written for the
table prints findings or nothing at all: no header, no total, no `clean`, and
no help text. Every screen that opens
a PDF calls `shared/mupdf_quiet.py`'s `quiet()` after its own `import fitz`,
which turns MuPDF's stdout display off and re-emits the accumulated buffer on
stderr -- more of it than the display ever showed, since ONS_058 displays one
message and accumulates six. A new screen that opens a scan wants that call
too, and `quiet()` is idempotent, so a screen that imports another one's
module does not have to care who called it first.

### And a row is only as fresh as the inputs behind it

The three states above are about whether a row exists, and the section before
them about how much of the file its oracle could see. This one is about the
date. `--stale` used to ask git a single question -- when did
`jons/<STEM>.md` last change? -- so a row went stale when its Markdown moved
and at no other time. But a screen compares that Markdown against something,
and the something moves too: the project dictionaries and `cspell.config.yaml`
behind every screen that asks cspell whether a word is a word,
`docs/exceptions.tsv` behind every screen that retires a settled verdict, and
the screen's own source. Issue #365 is the third route to #300's defect -- in
#300 a screen that could not reach its inputs wrote a `0`, in #316 a screen's
own diagnostics were counted as findings, and here a row's inputs moved while
the file held still.

A word added to a dictionary during one file's pass is the clearest case, and
the one nobody thinks to look for: cspell knows that word corpus-wide from
then on, so every count drawn from a spelling question is lower than the table
says, on files nobody has touched. An `exceptions.tsv` row cuts the same way,
and narrowing or removing one cuts the other. An edit to a screen's own source
changes what it reports about every file at once -- `restore-headings`'
SKILL.md used to carry that case in prose, because nothing in the table could.

So `--stale` reads both kinds now, and says which:

```sh
survey.py show --stale    # the `outrun by` column: which input, and its date
survey.py run --stale     # re-measures the stale rows, not their whole files
```

Three habits go with it:

* **Read the footer before planning the refresh.** It groups the stale rows by
  what moved, and one edit to one screen's source routinely accounts for most
  of them -- which puts the re-measure a `--screens` away rather than a
  corpus-wide re-run of everything.
* **`run --stale` is scoped to rows, not to files.** A file whose dictionary
  moved refreshes the rows that read a dictionary; its rendering screens are
  left alone. Spend the renders where an edit actually landed. A screen with
  no row at all is still filled in, in either mode.
* **A shared-input row stays in `triage`'s ranking and a file-stale row does
  not**, because they differ in how wrong the count can be: a file edit leaves
  it unbounded in either direction, a dictionary word or a verdict row moves
  it by what that change was worth. `triage` prints a line for each kind, so
  read which one it is before deciding the number is unusable.

## Group readers per article cluster, not per page range

Every reader carries a fixed startup cost: its own system prompt, plus a
brief that ran 1-1.8k tokens on that pass. Three of ONS_171's six readers
reached an identical verdict about the same article's typographic
conventions, which is three startups paid for one answer.

Cut the *number* of readers, not the detail of the brief. The long per-site
briefs earned their keep — they are what produced per-site verdicts and
caught a wrong reading that the worklist had carried forward.

The same arithmetic applies to *questions* and not only to page ranges, and
that is the easier one to get wrong. A reader spawned to settle one question
about one page re-pays the entire briefing — the file's conventions, the render
commands, the reply format, the "report what you can see and nothing else"
discipline — to return one line of answer. The ONS_202 pass spawned readers by
the dozen for exactly that reason. Brief one reader for several pages, or for
several questions about one page, and hand it the same images: same isolation,
a fraction of the briefings.

## Ask which page a line is on; never count it out by hand

A reader given the wrong page cannot say so cheaply: it reads a whole page
image, finds nothing, and the only honest answer left is `?`. On the #429
residue every page that had been worked out by hand from the Markdown's own
`<!-- page-start page=N -->` markers was wrong.

**Not because the markers count in some other unit.** `page-start page=N` is
already the 0-based PDF page index -- the number every other in-file marker in
this corpus carries, and the one `align` computes by matching the Markdown's
words against the PDF's. There is no front-matter offset to apply, and a pass
that works one out has invented the bug it was trying to avoid. (If you go to
re-measure that, read the text *after* the marker's own column: a marker is
appended where the break falls, so what precedes it on its line belongs to the
page before. Take the whole line and you will manufacture an off-by-one that
looks exactly like a units error.)

What goes wrong is **coverage**. The markers do not reach every page: `align`
reports rather than guesses where the words do not line up, `place` skips a
boundary it cannot put on a safe line, and a file can stop being marked well
before its last page. Counting on from the last marker is what drifts.

So do not derive a page by hand in either direction -- ask:

```python
import page_markers
answer = page_markers.page_for(stem, line)   # opens the scan
# or page_at(boundaries(text), line, phrase=..., page_text=..., npages=...),
# which is pure, and the one to hold open across many lines of one file
```

It takes the markers where they pin the line to a single page, falls back to
the line's own words where they only give a range -- normalised to bare
letters, because the text layer breaks words where the printed line does --
and **says it cannot tell you** rather than carrying the last page forward.
`answer.page` is the 0-based index or `None`; `answer.pages` holds the
candidates to hand a reader when it is `None`; `answer.how` names the witness
that answered, so a placement resting on the markers alone can be seen to be
resting on the markers alone.

When the words are on no page at all, that has told you something too.
`ONS_209`'s `al-Mā'mūn` is on the page in plain sight and nowhere in its
text layer,
because the file's font cmap is undecoded (#222) -- the same reason the
finding had no witness and needed a reader at all. Fall back to a neighbouring
ASCII-only phrase from the same paragraph (`"came the"`, `"rebellion"`) to pin
the page, and hand the reader the two or three candidates with the sentence to
look for. One reader checking three images still costs less than one wrong
image.

None of this reaches `crop_sheets.py`, which never looks at the markers: it
places a band by matching a row's words against the page's text layer. Where
its page and the markers' range disagreed over three files' worklists, the
line's own words backed the cropper every time, so a disagreement is the range
to doubt and not the band. What the cropper does do is **decline** -- "no page
matches the words before the mark", "matches 2 pages equally well" -- and
disproportionately on the rows whose own line is garbled, which is the
population every screen reports. A sheet that locates six rows of ten is not a
failed sheet: send the remainder to a whole page.

Each placement also carries `share`, how much of its anchor actually matched.
Print it beside a row by all means, but **do not filter on it**: measured for
#438, the wrong-page rate is flat across that number and highest where the
match is perfect. What it weakly tracks is whether the anchor itself was
garbled, which is a different question from whether the page is right.

## A handback is a claim, not a result

A subagent's summary is evidence about what it says it did, and nothing more.
On `ONS_164`'s `fix-ocr` pass a first background fork "completed" in about
three seconds with zero tool calls and an empty diff, reporting nothing wrong.
The retry did run — ~110 real edits and ~400 dictionary additions — and still:

- missed 3 of ~19 `coin`→`com` instances, including the book-title case
  `Com Finds`, which cspell cannot catch and only a manual
  `git grep -noE '\b[Cc]oms?\b'` sweep turns up;
- claimed to have saved two findings to a memory file that was never touched;
- left a duplicate dictionary word (`Jotiswaroopa`) and unsorted stragglers
  from its second batch;
- "fixed" a diacritic mismatch in the wrong direction (see
  `docs/ocr-conventions.md`).

None of that was visible from the fork's own summary. Each needed cspell,
`git grep`, `git diff --numstat` or a spot render re-run independently. Check the
counts after a handback, the same way you would check your own work — the
tally is cheap and the summary is free, which is exactly the problem.

## What is irreducible

The Hard constraints in `transcribe-foreign-script` and the fidelity rules in
`docs/ocr-conventions.md` mean an apostrophe, a macron or a footnote digit
cannot be written without someone having seen it printed. A defect class
spread over a dozen pages therefore needs per-site page evidence, and no
arrangement of the work makes that part cheaper. Roughly a third of the
ONS_171 spend was avoidable and it was concentrated in four or five calls;
the rest was the job.
