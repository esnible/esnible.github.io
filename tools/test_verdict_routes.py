#!/usr/bin/env python3
"""The verdict routes #521 gave the screens that had none.

Seven screens could not record a finding read against the page and rejected:
`tiles`, `italics`, `italics-ambiguous`, `punctuation`, `severed`, `figures`,
`quotes`, and the dormant `mirrored`. Each now reads `docs/exceptions.tsv`.

What is checked here is not that the plumbing runs -- `make lint` on a worked
file says that -- but the four ways this kind of wiring goes wrong silently:

1. **The subject does not match the rows the corpus already holds.** A screen
   offers `settle` one string per finding, and the verdicts in the table were
   written by readers looking at whatever the screen printed. Offer the wrong
   string and every row for that screen reports STALE while its findings come
   back untouched -- the failure looks like a measurement bug three steps
   later. `severed` is the sharp case: its rows name the line above the break
   (`ONS_042`) *and* the continuation (`ONS_238`), so a subject holding one
   side would report the other half of the table stale.

2. **Two rows of `screens.tsv` sharing one exceptions namespace.**
   `detect_italics.py` drives `italics` and `italics-ambiguous`, and a verdict
   about a span the matcher could not place is not a verdict about one a
   reader settled against the page.

3. **A screen that reads the table without declaring it.** `survey.py`'s
   `READS` is what makes a row stale when a verdict is added, and #365
   measured what its absence costs: counts that moved with no edit to their
   Markdown, under dates that invited nobody to re-measure.

4. **A token marker matched too loosely.** `garble_tiles.py` now honours
   `glyph-ok`/`glyph-deferred`/`source-typo` on a Latin token. A marker names
   a token; it is not a verdict about the rest of the line, and `pdfmd`
   flattens a printed paragraph onto one of those.

Pure: no PDF, no archive, no corpus file. The table each screen is asked
about is a fixture written to a temporary directory.
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
for d in ("shared", "fix-ocr/scripts", "restore-italics/scripts",
          "clean-ocr-formatting/scripts"):
    sys.path.insert(0, str(SKILLS / d))

import exceptions as EX                              # noqa: E402
import detect_dropped_punct as PUNCT                 # noqa: E402
import detect_severed_paragraphs as SEV              # noqa: E402
import detect_mirrored_text as MIR                   # noqa: E402
import detect_italics as IT                          # noqa: E402
import detect_quote_pairs as QUOTES                  # noqa: E402
import garble_tiles as GT                            # noqa: E402
import marker_vocab                                  # noqa: E402
import survey                                        # noqa: E402

FAILED = []


def ck(name, got, want):
    if got == want:
        print(f"  PASS  {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL  {name}\n        got  {got!r}\n        want {want!r}")


def table(*rows):
    """A fixture table, pointed at by `EX.TABLE` for the duration.

    Six tab-separated columns, and a header comment so the fixture exercises
    the same skipping the real file needs.
    """
    fh = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False,
                                     encoding="utf-8")
    fh.write("# a fixture\n\n")
    for r in rows:
        fh.write("\t".join(r) + "\n")
    fh.close()
    EX.TABLE = pathlib.Path(fh.name)
    return EX.TABLE


def md(text, stem="X"):
    """`text` as `<stem>.md` on disk, returned as a Path.

    The stem matters: a screen handed a path derives the `file` column of the
    table from it, so a `NamedTemporaryFile`'s random name would match no row
    and every check below would pass for the wrong reason.
    """
    path = pathlib.Path(tempfile.mkdtemp()) / f"{stem}.md"
    path.write_text(text, encoding="utf-8")
    return path


def main():
    real_table = EX.TABLE

    # --- 1. the table can be redirected at all ----------------------------
    #
    # `load` resolves `TABLE` inside the call rather than in its signature, so
    # a fixture reaches every caller -- including the screens that call
    # `settle` without naming a table, which is all of them. A default bound
    # at `def` time could not be redirected, and every check below would then
    # be reading the corpus's own verdicts.
    print("the fixture reaches the callers")
    table(("X", "words", "file", "anything", "ours", "a note"))
    ck("a fixture row is loaded through the module default",
       [r.pattern for r in EX.load("words", "X")], ["anything"])
    ck("and a screen it does not name gets nothing",
       EX.load("tiles", "X"), [])

    # --- 2. `severed` reads both sides of the break -----------------------
    #
    # #1 above. `ONS_042`'s row is anchored on the line above
    # (`re:^- P\. N\. Kawthekar`) and `ONS_238`'s names the continuation
    # (`al-sultan bin sultan`). One subject has to answer both.
    print("\nsevered -- the subject is the break, not a line")
    lines = ["para one,", "", "- P. N. Kawthekar, *Origin of coins*,", "",
             "*Far East*", "", "last"]
    ck("the line above and the line below, joined as the report joins them",
       SEV.subject(lines, 4), "- P. N. Kawthekar, *Origin of coins*, + *Far East*")
    ck("a `^` anchor reaches the line above",
       SEV.subject(lines, 4).startswith("- P. N. Kawthekar"), True)
    ck("and a bare literal reaches the line below",
       "*Far East*" in SEV.subject(lines, 4), True)
    # Two blank lines in the gap: `gap_line` is still `e1 + 2`, so the line
    # above is `lines[n - 2]` and the line below is the next non-blank one.
    ck("a second blank line below is read through to the next block",
       SEV.subject(["a,", "", "", "b", ""], 2), "a, + b")
    ck("a finding at the top of the file has no line above",
       SEV.subject(["a", "b"], 1), "")

    table(("S", "severed", "file", r"re:^- P\. N\. Kawthekar", "ours", "above"),
          ("S", "severed", "file", "*Far East*", "ours", "below"))
    findings = [(4, "ERROR", "severed", "line ends mid-clause on a comma: ...")]
    out, exc, stale = SEV.settle(findings, lines, "S")
    ck("both rows settle the one finding between them", (len(out), len(exc)),
       (0, 1))
    ck("... and the row that did not match it is STALE, not silent",
       len(stale), 1)

    # The other direction: a verdict about some other break does not reach
    # this one just because it is on the same file.
    table(("S", "severed", "file", "a different sentence,", "ours", "elsewhere"))
    out, exc, stale = SEV.settle(findings, lines, "S")
    ck("an unrelated row leaves the finding outstanding",
       (len(out), len(exc), len(stale)), (1, 0, 1))

    # A page-scoped row cannot match a screen that reads the Markdown alone,
    # and says so rather than widening to the whole file.
    table(("S", "severed", "page:48", "*Far East*", "ours", "page-scoped"))
    out, exc, stale = SEV.settle(findings, lines, "S")
    ck("a `page:N` row does not quietly become a file-wide one",
       (len(out), len(exc), len(stale)), (1, 0, 1))

    # --- 3. `punctuation` keys on the anchor ------------------------------
    #
    # `ONS_165`'s rows are `Perevod s`, `Monety s` -- the shape itself, which
    # sits at the anchor's end because `anchor_at` stops at the candidate.
    print("\npunctuation -- the subject is the anchor the rows mode prints")
    # The second candidate sits in its own paragraph and its 170-character
    # anchor reaches back over the break into the first one's -- which is why
    # the subject is the anchor's tail. Matched against the whole anchor,
    # `Perevod s` settles both, and the second was never read by anybody.
    text = ("Ivanov, Perevod s arabskogo, Moscow.\n\n"
            "the museum s department of coins\n")
    found = PUNCT.findings(text)
    ck("the fixture has both candidates", len(found), 2)
    table(("P", "punctuation", "file", "Perevod s", "ours", "a preposition"))
    out, exc, stale = PUNCT.settle(found, text, "P")
    ck("the Russian preposition is settled and the possessive is not",
       (len(out), len(exc), len(stale)), (1, 1, 0))
    ck("and what is left is the other one",
       PUNCT.anchor_at(text, out[0][1]).endswith("museum s"), True)
    ck("the whole anchor would have crossed the paragraph break",
       "Perevod s" in PUNCT.anchor_at(text, found[1][1]), True)
    ck("... and the tail the subject uses does not",
       "Perevod s" in PUNCT.anchor_at(text, found[1][1])[-PUNCT.SUBJECT_TAIL:],
       False)

    # --- 4. `mirrored` keys on the reversed tokens ------------------------
    print("\nmirrored -- the subject is the reversed words, not the line")
    path = md("eht snioc erew dnuof edisni eht revoc\n", "M")
    try:
        found = MIR.scan(path)
        ck("the fixture line is reported", len(found), 1)
        table(("M", "mirrored", "file", found[0][1][0], "ours", "Italian"))
        out, exc, stale = MIR.settle(found, "M")
        ck("a row naming one reversed word settles the line",
           (len(out), len(exc), len(stale)), (0, 1, 0))
    finally:
        path.unlink()

    # --- 5. the two italics rows do not share a namespace -----------------
    #
    # #2 above.
    print("\nitalics -- two rows of screens.tsv, two namespaces")
    ck("every reported verdict has a screen", sorted(IT.SCREEN),
       sorted(set(IT.WORKLIST + IT.BACKLOG + IT.FIXABLE)))
    ck("the worklist is `italics`",
       {IT.SCREEN[v] for v in IT.WORKLIST}, {"italics"})
    # The one that was missed the first time: `MISSING` is the `batch` column
    # of the same `italics` row, and what `fix` writes. Left out of the map,
    # a verdict cleared the row while `fix` went on wrapping the very spans
    # the reader had rejected.
    ck("and so is MISSING, the batch half of the same row",
       {IT.SCREEN[v] for v in IT.FIXABLE}, {"italics"})
    ck("the backlog is `italics-ambiguous`",
       {IT.SCREEN[v] for v in IT.BACKLOG}, {"italics-ambiguous"})
    ck("and PRESENT is in neither -- it is not a finding",
       "PRESENT" in IT.SCREEN, False)
    ck("nor is NOISE", "NOISE" in IT.SCREEN, False)
    ck("every verdict the report orders is a finding or is QUIET",
       [v for v in IT.ORDER if v not in IT.SCREEN], list(IT.QUIET))

    missing = {"verdict": "MISSING", "text": "Regional Secretaries",
               "run": {"page": 0}}
    table(("I", "italics", "page:0", "re:^Regional Secretaries$", "ours",
           "a rebuilt masthead writes its run-in labels plain"))
    out, exc, stale = IT.settle([missing], "I")
    ck("a row settles the span `fix` would otherwise wrap",
       (len(out), len(exc), len(stale)), (0, 1, 0))

    run = {"page": 0}
    lost = {"verdict": "LOST", "text": "General Secretary", "run": run}
    amb = {"verdict": "AMBIGUOUS", "text": "General Secretary", "run": run}
    table(("I", "italics", "page:0", "re:^General Secretary$", "ours", "masthead"))
    out, exc, stale = IT.settle([lost, amb], "I")
    ck("an `italics` row settles the LOST run", [f["verdict"] for f, _ in exc],
       ["LOST"])
    ck("... and leaves the identically-worded AMBIGUOUS one standing",
       [f["verdict"] for f in out], ["AMBIGUOUS"])
    ck("no row is stale: the one row matched something", len(stale), 0)

    # The same in reverse, which is the check that matters: a verdict about a
    # span nobody could place must not retire one a reader settled.
    table(("I", "italics-ambiguous", "file", "re:^General Secretary$", "ours",
           "unplaceable"))
    out, exc, stale = IT.settle([lost, amb], "I")
    ck("an `italics-ambiguous` row settles only the AMBIGUOUS run",
       [f["verdict"] for f, _ in exc], ["AMBIGUOUS"])
    ck("... and the LOST run is still outstanding",
       [f["verdict"] for f in out], ["LOST"])

    # A page-scoped row is checked against the run's own page.
    table(("I", "italics", "page:3", "re:^General Secretary$", "ours", "p3"))
    out, exc, stale = IT.settle([lost], "I")
    ck("a row scoped to another page does not reach this run",
       (len(out), len(exc), len(stale)), (1, 0, 1))

    # --- 6. `quotes` settles both halves of its row in one call -----------
    #
    # The screen drives two columns of one `screens.tsv` row -- `rows`, the
    # findings a render has to settle, and `ordinals`, the batch that writes
    # -- over two disjoint populations under one screen name. Settled where
    # each is printed, every mode reported the other mode's rows STALE: a row
    # live in one half and orphaned in the other, which is not a thing a
    # verdict can be.
    print("\nquotes -- one screen name, two populations, one settling")
    path = md('A legend reading "kbst MLK\'" in the annotation, and the 19"" '
              'century beside it.\n', "Q")
    try:
        rows, ordinals, exc, stale = QUOTES.settle(path)
        ck("both halves have a finding", (len(rows) > 0, len(ordinals)),
           (True, 1))
        # A row about the quoted legend: it must not report stale merely
        # because the ordinal half does not match it.
        table(("Q", "quotes", "file", "kbst MLK", "ours", "the page prints it"))
        rows, ordinals, exc, stale = QUOTES.settle(path)
        ck("the row settles the quote finding", [f[0] for f, _ in exc], ["row"])
        ck("... and does not report itself stale against the other half",
           len(stale), 0)
        # The ordinal sits in the same paragraph, so its 160-character anchor
        # reaches back over the quoted legend. Matched against the whole
        # anchor this row retires it too -- a finding nobody read.
        ck("... and the ordinal is untouched", len(ordinals), 1)
        # And the mirror: a verdict about the ordinal retires the batch edit
        # without leaving the row half calling it orphaned.
        table(("Q", "quotes", "file", 'and the 19""', "ours", "a real ordinal"))
        rows, ordinals, exc, stale = QUOTES.settle(path)
        ck("a row naming the ordinal settles the batch half",
           [f[0] for f, _ in exc], ["ordinal"])
        ck("... and nothing is stale", (len(stale), len(ordinals)), (0, 0))
        table(("Q", "quotes", "page:2", "kbst MLK", "ours", "page-scoped"))
        rows, ordinals, exc, stale = QUOTES.settle(path)
        ck("a `page:N` row reaches neither half: this screen has no page",
           (len(exc), len(stale)), (0, 1))
    finally:
        path.unlink()

    # --- 7. the tiles marker route is token-scoped ------------------------
    #
    # #4 above. `md_tokens` cuts on whitespace, so the token carries the
    # page's punctuation with it; the marker names a word.
    print("\ntiles -- a marker names a token, not a line")
    ck("edge quotes come off, as they do for the word screens",
       GT.edgeless("'Farshi'"), "Farshi")
    ck("a word's own apostrophe stays",
       GT.edgeless("al-Mada'in"), "al-Mada'in")
    ck("and nothing else is stripped: a verdict about a word is not one "
       "about the marks beside it",
       GT.edgeless("illus.)."), "illus.).")
    ck("the three marker names, and no more", GT.MARKER_NAMES,
       ("glyph-ok", "glyph-deferred", "source-typo"))
    line = ("the shelf mark 380452 and AD320 beside it "
            "<!-- glyph-ok 380452, AD320 page=2 reason=read at 300dpi -->")
    args = {GT.edgeless(a) for a in marker_vocab.arguments(line, GT.MARKER_NAMES)}
    ck("both tokens of one marker are read", args, {"380452", "AD320"})
    ck("a token the marker does not name is not settled", "beside" in args,
       False)
    ck("a marker this screen does not read settles nothing",
       marker_vocab.arguments("x <!-- head-ok page=2 -->", GT.MARKER_NAMES), [])
    ck("a `source-typo` with no token names nothing, so it silences nothing",
       marker_vocab.arguments("x <!-- source-typo reason=the page is wrong -->",
                              GT.MARKER_NAMES), [])
    # A class label settles a *kind* of finding on its line, not a word, and a
    # tile is a word. `class_names()` is the filter, as in
    # `detect_confused_glyphs.stale_markers`.
    ck("and a class label is held back from the token route",
       "WELD" in marker_vocab.class_names(), True)

    # --- 8. the two columns of a screen's row do not overlap --------------
    #
    # `survey.py` adds the `batch` run's `# excepted n` to the same column as
    # the `rows` run's, because a finding excepted in the batch half would
    # otherwise fall out of both columns -- a count lowered silently. That is
    # only safe while the two halves are disjoint populations, each reporting
    # its own exceptions and no others.
    print("\na screen's two columns are disjoint, so the counts can be summed")
    ck("italics: the worklist and what `fix` writes share no verdict",
       sorted(set(IT.WORKLIST) & set(IT.FIXABLE)), [])
    ck("... and the backlog shares none with either",
       sorted(set(IT.BACKLOG) & (set(IT.WORKLIST) | set(IT.FIXABLE))), [])
    # `severed` splits on its fix rules: a finding is in `batch` when its rule
    # is one `fix` takes and in `rows` when it is not, never in both.
    ck("severed: the default fix rules are a subset of its sub-rules",
       [r for r in SEV.DEFAULT_FIX_RULES
        if r not in ("tail", "hyphen-split", "paren-split")], [])

    # --- 9. every wired screen declares the table it reads ----------------
    #
    # #3 above. The screens of #521's population, by name in `screens.tsv`.
    print("\nsurvey.py knows these screens read the verdict table")
    wired = ("tiles", "italics", "italics-ambiguous", "punctuation", "severed",
             "figures", "quotes", "mirrored")
    for name in wired:
        ck(f"{name} declares docs/exceptions.tsv",
           "docs/exceptions.tsv" in survey.READS.get(name, ()), True)
    ck("and every one of them is a screen survey.py runs",
       [n for n in wired if n not in survey.SCREENS], [])

    EX.TABLE = real_table
    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED
          else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
