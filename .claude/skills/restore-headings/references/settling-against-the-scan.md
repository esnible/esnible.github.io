# Settling a finding against the scan

<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a `GLUED-END-OPEN` or `GLUED-BOTH-OPEN` finding, or a file whose text layer is broken.

## What the last two buckets turned out to be

**`GLUED-END-OPEN` was right every time.** Every one that survived the
text-layer and OCR routes was read on the page, across a dozen files, and
every one is a head. The verdict exists because the prose before the head does not close a sentence,
and in this corpus that turns out to mean the sentence ends in an ISBN, a
price, an e-mail address, a row of asterisks, a contributor's name or a
`---` -- not that the head is in doubt. None of them could be settled from a
text layer: a finding is `-OPEN` largely because the PDF's own text layer
glued the head too, so `locate_in_pdf` has no set-apart line to match. Crops
anchored on the finding's own words settled every one of them.

One of them was not a head at all and is now rejected by rule: ONS_112's
references list ends a line `...The Trilingual coins, ONS News-` with
`letter 85-86, Aug.-Oct. 1983` beginning the next. The head pattern already
refused `News-letter` written on one line; it now refuses the hyphen at a
line break too.

**`GLUED-HEADING-JOINED` was wrong every time, and is no longer a finding.**
Every one was `## Lists Received and Auction News`, and the scan sets exactly
that, bold, on a single line above the numbered list; another issue's text
layer has it the same way. The publisher combined the two sections under one
head in that era. The Markdown is right, so the shape is now
`reject:combined-head` rather than something for a reader to look at.

## Checking the findings against the scan

Every finding `fix` would write across an eleven-file sweep was checked
against the scan, four ways, and every one is a real head. No false positive
was found. In descending order of how many each way settled:

| How it was settled |
|:--- |
| the text layer has the head on a line of its own, marked (underlined, capitals or bold) |
| the text layer folded it the same way the Markdown did, and the head's own words are visible in the folded line (`...had ever Lists Received`, `By Nick Rhodes From the Editor`) |
| the text layer extracts as garbage, so the page was rendered and read |
| the text layer has it on a line of its own, unmarked -- a 12-to-27-character line standing alone is a head whatever the mark test says |

The second row is the reason this screen exists. Where the PDF's own text layer
lost the line break, `detect_headings.py` cannot see the head set apart in
either direction, at any threshold -- there is no set-apart line in the
geometry to find. The third row is worse: a run of these files has a
broken `ToUnicode` map, so `page.get_text()` returns control
characters and scrambled letters. Every text-layer screen in this repo is blind on those files --
`detect_headings.py`, and `crop_sheets.py`'s anchor matching with it -- while
`pdfmd --ocr auto` re-OCR'd the page image and read the words correctly. On a
file like that this Markdown-only screen is the only one that works.

`fix` only moves structure, so the word stream is the audit, the same one
`detect_headings.py` uses:

```python
w = lambda t: re.findall(r'[A-Za-z0-9]+', t)
w(old) == w(new)   # False means text was lost, duplicated, or split mid-word
```

Over the whole corpus every cut made so far preserved the word stream. It is
worth running, not a formality: it caught the
cut column being measured against the line with its `## ` stripped and then
used against the line with it still on, which turned `## ONS News Obituaries`
into `## ONS Ne` plus `### ws Obituaries` in three files.

## Settling the `-OPEN` findings against the scan

`GLUED-END-OPEN` and `GLUED-BOTH-OPEN` are refused for one reason: the prose
before the head does not close a sentence, so the cut might sever one. That
is a question about the page, and `corroborate_heads.py` answers it without a
render and without a reader:

```
corroborate_heads.py report ONS_189 ONS_191      # what the scan says
corroborate_heads.py rows   ONS_189 ONS_191 > c.tsv
detect_section_heads.py fix --corroborated c.tsv ONS_189 ONS_191
```

It asks the PDF text layer whether the head stands on a short line of its
own -- `CONFIRMED` when it is also marked, `OWN-LINE` when it is not, and an
8-to-27 character line standing alone is a head whatever the mark test says.
`rows` emits those two and nothing else; `fix --corroborated` then cuts the
named head on the named line, and only that.

Measured over the corpus, this route settles a little under half of the
`-OPEN` findings. Roughly as many again sit in the run of files whose text
layer is broken, some match no line at all, and the rest need a page.

Three things to know before trusting it:

- **The match can land on the wrong page.** `locate_in_pdf` takes the best
  ratio anywhere in the file, so a head that also appears in the issue's own
  contents listing can match that instead. ONS_189's `Other News` matched
  `Other news 4` on page 32 while the real head sits on page 4. A match whose
  line ends in a page number is reported `SUSPECT-CONTENTS`; read the report
  rather than piping `rows` straight into `fix`.
- **The rows go stale between passes.** They name a line number, and the
  first cut on a line moves everything below it, so a line carrying two heads
  needs the rows regenerated before the second pass. ONS_189's line 42 holds
  both `Other News` and `Auction News` and took two rounds.
- **No underline probe.** No pixmap is taken, so on the pre-ONS_131 issues --
  which underline their heads rather than printing them bold -- `NO-LINE` and
  `UNMARKED` mean "not settled here", not "not a head".

A row names the head as well as the line, because settling one head says
nothing about another on the same line.

**What it cannot settle, and why.** The question it asks is whether the
head's text is set apart *somewhere in the PDF* -- not whether *this
occurrence* is a head. For an `-OPEN` finding the two coincide, because
that finding already sits where a head would sit. For `GLUED-MID` they come
apart, and the answers are worse than useless: run against the `GLUED-MID`
findings it returned `CONFIRMED` or `OWN-LINE` on several, every one of which
is a citation or a contents entry whose words also appear as a real head
elsewhere in the same issue. One of those matches even named the wrong
page -- the real line is on page 1, the match reported page 2.

What settles a `GLUED-MID` is a crop anchored on the finding's *own*
surrounding words, which is what `crop_sheets.py` does, or the page read
directly:

```
detect_section_heads.py rows ONS_151 > rows.tsv
python3 .claude/skills/shared/crop_sheets.py sheets --rows rows.tsv --out mid
```

Read against the scan, the `GLUED-MID` findings came out about half real.
Do not take a rate from a sample of this bucket: an earlier sample gave four
in five, because it was drawn while the compound `**ONS NEWS
<Head>**` shape was still in it and `GLUED-PAIR` has since taken that out.

### When the text layer is broken

A run of consecutive issues carries a broken `ToUnicode` map:
`page.get_text()` returns control characters and scrambled letters, and every
text-layer screen in this repo is blind on them -- `detect_headings.py`,
`crop_sheets.py`'s anchor matching, and the check above. Those files hold
something like a third of all `-OPEN` findings, so they are not a corner case.

The fallback reads the page image with tesseract, through PyMuPDF's
`get_textpage_ocr`. Two things follow from that:

- **OCR reports no bold**, so the mark test is reduced to capitals and the
  verdict is almost always `OWN-LINE-OCR`. That is the signal Phase A found
  decisive anyway. Checked against a render: one such page sets
  `New and Recent Publications` bold on a line of its own, exactly where the
  OCR placed it, and the OCR called it `plain`.
- **OCR is slow**, about seven seconds a page, so re-reading a fifty-page
  issue for one finding is not worth it. The search starts from where the
  finding sits in the Markdown instead: both files run in the same order, so
  the row's position scales to a page estimate, and only a window either side
  of it is read, widening once if the head is not found. A finding the window
  misses reports `NO-LINE-OCR` and wants a render.

An OCR verdict is weaker evidence than a clean text layer, but not by much
for this question: a false positive would need tesseract to invent the head's
exact wording on a short line of its own.
