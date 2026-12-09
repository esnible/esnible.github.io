#!/usr/bin/env python3
"""Count what each screen has to say about each file, once, and keep it.

Running a screen is not free: `detect_figures` rasterises every page,
`detect_tables` every page again, `detect_headings` once more to probe for
underlines. Running all of them over a file to discover that three have
nothing to say is the wrong way round -- on seven newsletters measured,
`detect_tables` found nothing in any of them, because bordered grids are a
journal's habit.

So the counting happens once, across the corpus, and the answer is kept in a
table. Picking the next file is then a `sort` of that table rather than
twenty minutes of rendering, and working a file means running only the
screens the table says have something on it.

    survey.py run --all                  # fill in what is missing, resumably
    survey.py run ONS_181 --refresh      # re-measure one file
    survey.py show --screen figures      # the worklist for one screen
    survey.py show --file ONS_181        # outstanding on one file, in the
                                         #   order the skills go in
    survey.py show --stale               # rows their file has outrun
    survey.py run --stale                # re-measure just those
    survey.py show --unmeasured          # file/screen pairs with no row

The table is `docs/screens.tsv`: one row per file and screen, with the count
a render has to settle, the count a batch can write by itself, the count
already settled in `docs/exceptions.tsv` or by an in-file marker, and the date
it was measured. A screen's findings move when a file is repaired, so a row
is only as true as its date -- `--refresh` after working a file.

Read the two counts apart. `render` is the budget: a page crop and somebody's
eyes. `batch` is nearly free. The corpus-wide ratio is 29,260 to 526, so a
file whose work is mostly `batch` is worth taking first whatever its total --
and 518 of those 526 are `sections`, a screen that had no row here at all
until one was added, and so appeared in no worklist.

A row is written only where a screen actually measured something. A screen
that cannot reach its inputs -- no scan under `ONS_ARCHIVE_DIR`, no second
encoding under `ONS_SECOND_DIR` -- exits 2, and this leaves whatever row was
there alone rather than overwriting it. So `0` in this table means "measured,
nothing found", and **no row means nobody asked**; `show --unmeasured` is how
to read the second. It cost a bug to learn the difference: before #300 the
four screens that open a PDF reported a missing archive by writing nothing to
stdout, which counts as zero findings, so a run without `ONS_ARCHIVE_DIR` set
stamped `0` and the day's date across `headings`, `tables`, `figures` and
`lists` for every file it touched. 260 of 265 files read clean on all four.
ONS_183's four fresh zeroes were hiding 44, 18, 17 and 8.

Which is easy to forget, and the table does not say so on its face. `--stale`
compares each row's date against the newest commit touching that file, so the
rows nobody refreshed can be found without re-measuring anything: at the time
of writing, 129 of 264 files had been edited since they were last measured.
ONS_162's row still read `punctuation 195` three weeks after the punctuation
had been fixed; the true count was 19. Git metadata is free, and re-measuring
to discover the same thing would cost the hours `--stale` exists to save.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / ".claude" / "skills"
MD_DIR = ROOT / "jons"
TABLE = ROOT / "docs" / "screens.tsv"
PDF_DIR = Path(os.environ.get(
    "ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")).expanduser()
# The second OCR of the same scan, which `boundaries`, `words` and `script`
# are diffs against. 35 of 267 files have one, so for those three screens most
# of the table's gaps are permanent rather than a backlog, and
# `show --unmeasured` has to be able to say which.
SECOND_DIR = Path(os.environ.get(
    "ONS_SECOND_DIR", "~/personal/ocr-junk")).expanduser()
NEEDS_SECOND = ("boundaries", "words", "script")
FIELDS = ("file", "screen", "rows", "batch", "excepted", "measured")

# Each screen: the command that writes `crop_sheets.py` rows for it, and the
# command (if any) that writes an `apply_edits.py` batch instead.
SCREENS = {
    "quotes": {
        "rows": ["fix-ocr/scripts/detect_quote_pairs.py", "rows", "@md"],
        "batch": ["fix-ocr/scripts/detect_quote_pairs.py", "ordinals", "@md"],
    },
    "headings": {
        "rows": ["restore-headings/scripts/detect_headings.py", "rows", "@stem"],
    },
    # restore-headings' *second* screen, and its own row because it is a
    # different question with different economics. `headings` above opens the
    # PDF and costs minutes a file; this one never opens it, works from a
    # closed vocabulary of the heads a newsletter and an article are built
    # from, and costs milliseconds -- so it is nearly free to keep current.
    #
    # It had no row until now, and nothing else counted it either: 518
    # findings that `fix` applies with no render at all were invisible to
    # `survey.py show` and to anything reading this table, with a prose total
    # in `docs/skill-list.md` as the only record. A screen nobody has a row
    # for is a screen nobody runs, which is the reason the two cheap
    # Markdown-only screens are measured here at all.
    #
    # The two columns carry the screen's own split, and it is the sharpest
    # case of that split in the table: `rows` is the `*-OPEN` tiers and the
    # bylines, where cutting may sever a sentence and the page has to say;
    # `batch` is a standing head set off in its own emphasis run, which needs
    # nobody. 160 against 518.
    "sections": {
        "rows": ["restore-headings/scripts/detect_section_heads.py",
                 "rows", "@stem"],
        "batch": ["restore-headings/scripts/detect_section_heads.py",
                  "fixable", "@stem"],
    },
    "tables": {
        "rows": ["detect-missing-tables/scripts/detect_tables.py", "rows", "@stem"],
    },
    "figures": {
        "rows": ["detect-missing-figures/scripts/detect_figures.py", "rows", "@stem"],
    },
    "lists": {
        "rows": ["restore-lists/scripts/detect_lists.py", "rows", "@stem"],
    },
    # Boundaries `pdfmd` lost between two blocks, found by diffing our encoding
    # against a second OCR of the same PDF. It measures nothing at all on a
    # file with no second encoding, and since #300 it says so with exit 2
    # rather than an empty stdout -- so a 0 in this row is a measurement, and
    # a file with no `<stem>.ou.md` has no row here at all. It used to be the
    # one screen whose 0 had to be read twice; `detect_lost_boundaries.py scan
    # <STEM>` no longer has to be consulted to find out which it was.
    "boundaries": {
        "rows": ["clean-ocr-formatting/scripts/detect_lost_boundaries.py",
                 "rows", "@stem"],
    },
    # The other screen that needs a second encoding, and like `boundaries` it
    # now exits 2 without one rather than printing nothing, so its 0 means
    # "clean" and nothing else. Its own row rather than part of `glyphs`
    # because the oracle is different: `glyphs` is the Markdown judged against
    # a dictionary, this is the Markdown judged against a second pass over the
    # same pixels.
    "words": {
        "rows": ["fix-ocr/scripts/detect_word_disagreements.py",
                 "rows", "@stem"],
    },
    # Two more Markdown-only screens -- `sections` above is the third. They
    # need no render, so they cost milliseconds against the minutes the
    # rasterising five spend -- but they are measured here all the same,
    # because a screen nobody has a row for is a screen nobody runs. Both
    # report candidates for the rendering tools and write nothing themselves.
    "punctuation": {
        "rows": ["fix-ocr/scripts/detect_dropped_punct.py", "rows", "@md"],
    },
    "markers": {
        "rows": ["fix-ocr/scripts/detect_marker_noise.py", "rows", "@md"],
    },
    "glyphs": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem"],
    },
    # Its own row rather than part of `glyphs`, because the two mean different
    # things: `glyphs` reaches zero on a finished file, and this is a standing
    # backlog of one name spelled two ways across 138 files.
    "variants": {
        "rows": ["fix-ocr/scripts/detect_confused_glyphs.py", "rows", "@stem",
                 "--only", "VARIANT"],
    },
    # transcribe-foreign-script's two span verdicts: a legend pdfmd read as
    # Latin and printed inside a paragraph, where the screen's older LATIN and
    # CARET tests measure the whole line and are structurally blind. Only
    # these two are measured here. RAW and COMMENT are already in that
    # screen's own exit status, and LATIN and CARET have had their passes;
    # what had nobody counting it is the span population.
    #
    # Two rows, not one, and #300 is why. They are a single `rows` command
    # with two oracles behind it: INLINE reads our own Markdown and can be
    # measured on every file, SCRIPT needs a second encoding and 35 of 267
    # files have one. Counted together, a file with no `<stem>.ou.md` yielded
    # a number that was right about INLINE and silent about SCRIPT -- the same
    # partial count dressed as a total that this whole issue is about, and the
    # reason exit 2 could not simply be bolted onto the joint command: 14
    # files carry real INLINE findings with no second encoding to be had, 34
    # of them on ONS_Supplement_197 alone, and they would have gone from
    # half-counted to uncounted.
    # `detect_script_garble.py`'s own worklist -- RAW, COMMENT and UNCHECKED,
    # the three verdicts in its exit status. It went unrowed until the exit
    # status was taken for enough, and it is not: one boolean per file says
    # whether a file has script work and never how much, while this table is
    # what a pass sorts to choose the file. `ONS_222` showed the size of the
    # gap -- four rows totalling 217 findings here, 176 raw runs there, and
    # the footer below telling the reader to do script work next. 2,654
    # findings in 125 files, counted nowhere. Same shape as `sections` (#299)
    # and cheap for the same reason: no render, no second encoding, fifteen
    # seconds corpus-wide. Marker-settled findings come back as `excepted`,
    # the way the two heading screens report theirs.
    "legends": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "LEGENDS"],
    },
    "inline": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "INLINE"],
    },
    # The same screen's seventh verdict, and the one defect on that page that
    # every other verdict misses at once: Greek capitals pdfmd read as their
    # Latin lookalikes, which come out *pronounceable* and so look like clean
    # English to a codepoint test, a noise-density test and an anchor test
    # alike. #294 part 1 reached it in the 55 files with a second encoding by
    # widening `SCRIPT_BLOCKS`; this row is part 2, the same defect in the
    # 211 files with nothing to compare against. Like `inline` it reads our own
    # Markdown, so it is measurable on every file and never exits 2 -- the
    # reason it is a row beside `script` rather than inside it.
    "greek": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "GREEK"],
    },
    # The third screen needing a second encoding, with `boundaries` and
    # `words`, and like them it exits 2 without one.
    "script": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "SCRIPT"],
    },
    # `check-markers`, which until now was the one screen in the repo with no
    # row at all: 2,794 `page=` markers across 145 files, counted nowhere.
    # That is how #307 happened -- 344 markers naming the wrong page, 39 of
    # them past the last page of their own PDF, while every row here read
    # clean. `detect_section_heads.py`'s `sections` row said it first and this
    # is the second case of the same sentence: a screen nobody has a row for
    # is a screen nobody runs.
    #
    # Two rows, on `glyphs`/`variants`' model. This one is a worklist and
    # reaches zero on a finished file; every verdict in it -- OFF-BY-1,
    # DISPUTED, UNWITNESSED, RANGE -- is one a render settles.
    "marker-pages": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "MARKER-PAGES"],
    },
    # And this one is the backlog: 307 markers whose page the word score puts
    # nowhere near the top, which #307 scoped out as "a different and larger
    # defect". Separate because a file with one of these is not a file with
    # work ready to do, and because 239 of the 307 sit inside their own
    # `page-start` window -- the second witness keeps them, and whether that
    # makes them findings at all is unmeasured (#331).
    "marker-mismatch": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem", "--only", "MARKER-MISMATCH"],
    },
    # The only row here whose findings were made *visible* by a repair rather
    # than found by a test. `clean-dictionary` retires a word-list entry that
    # was really a legend -- Greek capitals an extraction read as their Latin
    # lookalikes, written down as vocabulary by the pass that fixes letters --
    # and the occurrences it had been masking are still garble afterwards.
    # Merely visible garble, to a spelling checker nobody re-runs on a file
    # whose letter pass is long done.
    #
    # That is what this row is for, and it is `sections` (#299) one step
    # further on: there the work was invisible because no row counted it, here
    # it would be invisible because the only thing that knows about it is an
    # audit of the word lists, which nobody opens while working a file. #305's
    # pass retired 23 entries and left 32 occurrences in 11 files behind it,
    # each wanting a transcription or a `glyph-ok`, and `survey.py show --file
    # <STEM>` said nothing about any of them. A repair that creates work has
    # to put that work where the next pass will look.
    #
    # Markdown-only: no render, no second encoding, seconds corpus-wide. It
    # exits 2 where the verdict table or the word lists cannot be read, since
    # without them it cannot tell a retired entry from one that was never
    # there. A `split` entry's garble side is not counted -- those occurrences
    # stay masked on purpose and belong to `greek` and `script`, which read
    # shapes rather than looking words up.
    #
    # No `batch`, and four of the first 32 findings are the reason to say so
    # rather than leave it blank: they are symbol-encoded spans that decode by
    # a font table and need no page at all, so they look batchable. `batch` is
    # a fix the screen itself can apply, and this one is forbidden to write to
    # the corpus -- the repair is `transcribe-foreign-script`'s, under its own
    # markers. Cheap to read is not the same as safe to apply unread.
    "unmasked": {
        "rows": ["clean-dictionary/scripts/audit_caps_entries.py",
                 "rows", "@stem"],
    },
    # The one screen here that compares the two sides of a file. Every other
    # row reads the Markdown, or the scan's pixels, or a second OCR of the
    # same scan -- and a *deletion* is invisible from any one side alone: it
    # removes the Markdown trigger, it leaves the pixels alone, and the second
    # encoding is only had for 35 files. This row is runs of the PDF's own
    # text layer that the Markdown's region for that page no longer holds
    # (#314).
    #
    # It needs the archive, so it exits 2 without one. It does not rasterise
    # anything -- the text layer is already there to be read -- so it costs
    # seconds a file rather than the minutes the five rendering screens spend,
    # and it is cheap to keep current.
    #
    # No `batch`, and it could never have one: the repair is a reading of the
    # page, written back under a `script-removed` marker with the rect the row
    # carries. What the row buys is the inventory, which was the expensive
    # half -- 1,025 runs in 183 files that nothing in this table counted.
    "eaten": {
        "rows": ["shared/detect_eaten_damage.py", "rows", "@stem"],
    },
}


# `# excepted N <stem>`: a screen saying how many of its findings carry a
# verdict already settled in `docs/exceptions.tsv`. Those findings are kept out
# of the worklist -- an exception that still bought a page crop would buy
# nothing -- but the number is not allowed to go missing with them, which is
# what the `excepted` column is for. A count that quietly dropped by 71 would
# be indistinguishable from 71 repairs.
EXCEPTED_RE = re.compile(r"^#\s*excepted\s+(\d+)\b")


def run_screen(spec, stem):
    """(lines, excepted, None), or (None, 0, why) when nothing was measured.

    The three exit codes a screen may hand back, and why the third one has to
    exist. `0` and `1` are both measurements: a screen exits 1 when it *has*
    findings, so 1 cannot mean failure. `2` is a screen saying it could not
    reach its inputs -- no scan under `ONS_ARCHIVE_DIR`, no second encoding
    under `ONS_SECOND_DIR`, no Markdown where the stem said.

    Until #300 there was no such code, and the four screens that open a PDF
    reported a missing archive by writing nothing to stdout. A stdout line
    count of 0 is what a clean file looks like, so the row went into the table
    as `0` with the day's date on it -- and a current date invites nobody to
    re-measure. 260 of 265 files read clean on all four rendering screens that
    way; ONS_183 alone was hiding 1145 findings behind four fresh zeroes.
    """
    cmd = [sys.executable, "-I", str(SKILLS / spec[0]), spec[1]]
    cmd.append(str(MD_DIR / f"{stem}.md") if spec[2] == "@md" else stem)
    cmd.extend(spec[3:])          # a screen may need flags, e.g. --only VARIANT
    try:
        # `cwd=ROOT`, because a screen's bare-stem argument is resolved against
        # the current directory: `detect_tables.py` and `detect_script_garble.py`
        # have always done that, and #279 put `restore-headings`' two screens
        # and `restore-italics` on the same rule. A survey run from anywhere
        # but the repo root would otherwise have measured nothing for them and
        # reported it as a measurement failure.
        out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                             timeout=900)
    except subprocess.TimeoutExpired:
        return None, 0, "timed out after 900s"
    if out.returncode != 0 and out.returncode != 1:
        # Whatever the code, the run measured nothing, and the screen's own
        # last word on stderr is the only thing that says what it wanted.
        tail = [l for l in (out.stderr or "").splitlines() if l.strip()]
        why = tail[-1].strip().lstrip("# ") if tail else "no reason given"
        return None, 0, (why if out.returncode == 2
                         else f"exit {out.returncode}: {why}")
    lines, excepted = [], 0
    for l in out.stdout.splitlines():
        if not l.strip():
            continue
        if l.startswith("#"):
            m = EXCEPTED_RE.match(l)
            if m:
                excepted += int(m.group(1))
            continue
        lines.append(l)
    return lines, excepted, None


def measure(stem, screens):
    for name in screens:
        spec = SCREENS[name]
        rows, excepted, why = run_screen(spec["rows"], stem)
        if rows is None:
            # No row is written, and any row already there keeps its old count
            # and its old date. That is the point: a stale row invites a
            # re-measure, and the zero this used to write did the opposite.
            print(f"  {stem} {name}: not measured -- {why}"
                  f" (row left as it was)", file=sys.stderr)
            continue
        batch = 0
        if "batch" in spec:
            got, _, _ = run_screen(spec["batch"], stem)
            batch = len(got) if got else 0
        yield {"file": stem, "screen": name, "rows": len(rows),
               "batch": batch, "excepted": excepted,
               "measured": time.strftime("%Y-%m-%d")}


def load():
    if not TABLE.exists():
        return {}
    with TABLE.open(encoding="utf-8") as fh:
        table = {(r["file"], r["screen"]): r
                 for r in csv.DictReader(fh, delimiter="\t")}
    # A row measured before `excepted` existed has no value for it, which is
    # not the same as zero -- nobody asked. It reads as 0 and the row is
    # stale-by-schema until it is re-measured.
    for r in table.values():
        if not r.get("excepted"):
            r["excepted"] = "0"
    return table


def save(table):
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    with TABLE.open("w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, FIELDS, delimiter="\t", lineterminator="\n")
        out.writeheader()
        for key in sorted(table):
            out.writerow(table[key])


def last_edited():
    """Commit date of the newest commit touching each jons/ file.

    One `git log` for the whole directory, not one per file: the corpus has
    264 scans and a call apiece would dominate the run.
    """
    out = subprocess.run(
        ["git", "log", "--name-only", "--format=%cs", "--", str(MD_DIR)],
        cwd=ROOT, capture_output=True, text=True).stdout
    seen, date = {}, None
    for line in (l.strip() for l in out.splitlines()):
        if len(line) == 10 and line[:2] == "20":
            date = line
        elif line.endswith(".md") and Path(line).stem not in seen:
            # git log is newest-first, so the first sighting is the newest
            seen[Path(line).stem] = date
    return seen


def stale_rows(table):
    """Rows whose file was edited after the row was measured.

    A measurement is only worth what the file has not done since. ONS_162's
    row read `punctuation 195` three weeks after the punctuation had been
    fixed -- the true count was 19. This is git metadata, so it costs
    nothing; re-measuring to find out would cost the hours it is meant to
    save.
    """
    edited = last_edited()
    return [r for r in table.values()
            if r["file"] in edited and edited[r["file"]] > r["measured"]]


def cmd_run(args):
    stems = list(args.stems)
    # Said once, up front, because the alternative is what #300 was: a run
    # that cannot see the scans measuring the five screens that do not need
    # them and reporting the other screens' silence as a count.
    if not PDF_DIR.is_dir():
        print(f"warning: PDF archive {PDF_DIR} does not exist -- set "
              f"ONS_ARCHIVE_DIR to the ons-website static/archive checkout.\n"
              f"         The screens that open a scan will report that they "
              f"could not reach it, and their rows will be left as they are.",
              file=sys.stderr)
    if args.all:
        stems = sorted(f.stem for f in MD_DIR.glob("*.md")
                       if (PDF_DIR / f"{f.stem}.pdf").exists())
        if not stems:
            # `--all` is "every file with a scan", so with no archive it is
            # every file with a scan out of none -- which used to print
            # `-- 0 file(s) measured` and exit 0.
            sys.exit(f"--all found no scan for any of "
                     f"{len(list(MD_DIR.glob('*.md')))} file(s) in {MD_DIR}: "
                     f"looked in {PDF_DIR}. Set ONS_ARCHIVE_DIR.")
    if args.stale:
        stale = sorted({r["file"] for r in stale_rows(load())})
        stems = [s for s in stems if s in stale] if stems or args.all else stale
        args.refresh = True        # a stale row is already in the table
        if not stems:
            print("nothing stale: every measurement is newer than its file")
            return 0
        print(f"-- {len(stems)} file(s) edited since they were measured")
    if not stems:
        sys.exit("give one or more stems, or --all, or --stale")
    unknown = [s for s in (args.screens.split(",") if args.screens else [])
               if s not in SCREENS]
    if unknown:
        sys.exit(f"no such screen: {', '.join(unknown)}. "
                 f"Have: {', '.join(SCREENS)}")
    screens = args.screens.split(",") if args.screens else list(SCREENS)
    table = load()
    done, asked, measured, permanent = 0, 0, 0, 0
    for stem in stems:
        todo = [s for s in screens
                if args.refresh or (stem, s) not in table]
        if not todo:
            continue
        got = []
        for row in measure(stem, todo):
            table[(row["file"], row["screen"])] = row
            got.append(row["screen"])
        save(table)                       # written as it goes: this is slow
        asked += len(todo)
        measured += len(got)
        # A `boundaries`, `words` or `script` screen on a file with no
        # `<stem>.ou.md` has no oracle and never will. It is not the same
        # absence as a scan this machine cannot find, and the two must not
        # share a diagnosis: on a re-run over a finished corpus these are the
        # *only* screens still without a row, so a bare "nothing could be
        # measured -- check ONS_ARCHIVE_DIR" would fire every time and be
        # wrong every time.
        has_second = (SECOND_DIR / stem / f"{stem}.ou.md").exists()
        if not has_second:
            permanent += sum(1 for sc in todo
                             if sc not in got and sc in NEEDS_SECOND)
        if got:
            done += 1
        # Only the screens this run actually measured. Printing the table's
        # own numbers back was how the repro in #300 came to read like a
        # measurement: four stale zeroes echoed under a line that said one
        # file had been measured.
        left = [s for s in todo if s not in got]
        print(f"{stem}: " + ("  ".join(f"{s} {table[(stem, s)]['rows']}"
                                       for s in screens if s in got)
                             or "nothing measured")
              + (f"  [{len(left)} not measured: {','.join(left)}]"
                 if left else ""), flush=True)
    print(f"-- {measured} of {asked} (file, screen) measurement(s) across "
          f"{done} file(s) written to {TABLE}"
          + (f"; {permanent} had no oracle to ask" if permanent else ""))
    if asked and not measured:
        if permanent == asked:
            # Every gap is a file with no second encoding. Nothing is wrong
            # and nothing is owed: say so and exit 0.
            print(f"-- nothing left to measure: all {asked} are "
                  f"{'/'.join(NEEDS_SECOND)} on files with no second "
                  f"encoding under {SECOND_DIR}")
            return 0
        # Nothing reached its inputs, and not because the oracle does not
        # exist. Exit nonzero so a scripted pass stops here rather than
        # reporting a successful run that changed nothing.
        print("-- nothing could be measured: check ONS_ARCHIVE_DIR and "
              "ONS_SECOND_DIR", file=sys.stderr)
        return 2
    return 0


# The order a single file is worked in. Structure first: a list whose labels
# the OCR destroyed cannot be numbered until it is split, and a footnote
# marker buried in foreign-script garble is invisible until the garble goes.
# Content last, and punctuation last of all -- punct_candidates.py --apply is
# a run-once pass, so the structure should be settled before it is spent.
ORDER = ["boundaries", "tables", "lists", "headings", "sections", "figures",
         "legends", "unmasked", "inline", "script", "marker-pages",
         "marker-mismatch", "quotes", "markers",
         "words", "punctuation"]
PHASE = {
    # First of all, where it can run: it says a heading, a list item or a
    # byline is sitting inside a paragraph, and the three structure screens
    # below all key on those being blocks of their own.
    "boundaries":  "structure -- needs a second encoding (no row: not asked)",
    "tables":      "structure",
    "lists":       "structure",
    "headings":    "structure",
    # After `headings`, which is the same skill's other screen: that one can
    # move a head the scan proves is there, and this one reads the Markdown as
    # it then stands.
    "sections":    "structure -- no render; `batch` needs nobody",
    "figures":     "structure",
    # Between structure and content, which is where docs/skill-list.md's
    # order of operations puts it: script before markers, because a footnote
    # marker inside an Arabic legend is invisible to a Markdown screen until
    # the legend around it has been cleared.
    # The worklist the other two are leads towards, and the only one of the
    # three that is in the screen's exit status.
    "legends":     "script -- before markers; no render",
    # Beside `legends`, because the repair is the same skill's -- a legend to
    # transcribe -- and unlike every other row here these findings arrive with
    # the reading already attached, from `docs/dictionary-entries.tsv`.
    "unmasked":    "script -- before markers; no render; reading known",
    "inline":      "script -- before markers; no render",
    "script":      "script -- before markers; needs a second encoding "
                   "(no row: not asked)",
    # Beside the script rows because `check-markers` is this skill's, and
    # after them because a legend that is still garble gives the word score
    # nothing to place the marker with.
    "marker-pages":    "script -- marker page numbers; needs the scan",
    "marker-mismatch": "script -- standing backlog, not a worklist",
    "quotes":      "content",
    "markers":     "content (after transcribe-foreign-script)",
    "words":       "content -- needs a second encoding (no row: not asked)",
    "punctuation": "content -- run last, --apply is run-once",
}


EXCEPTIONS = ROOT / "docs" / "exceptions.tsv"


def settled_here(stem):
    """`docs/exceptions.tsv` rows that apply to one file, as report lines."""
    if not EXCEPTIONS.exists():
        return []
    sys.path.insert(0, str(SKILLS / "shared"))
    try:
        import exceptions as exceptions_tsv
    except ImportError:
        return []
    out = []
    for screen in sorted(SCREENS):
        for r in exceptions_tsv.load(screen, stem, table=EXCEPTIONS):
            out.append(f"-- settled: {screen} {r.scope} {r.pattern} "
                       f"[{r.verdict}] ({r.where})")
            out.append(f"     {r.note}")
    return out


def unmeasured(table, stem=None, screen=None):
    """(file, screen) pairs the table has no row for.

    A screen that cannot reach its inputs leaves no row, so "no row" is the
    table's word for "never measured" and has to be readable -- otherwise the
    fix for #300 only moves the ambiguity from a 0 to an absence. It was
    already a state the table used: `boundaries` had rows for 2 of 264 files.
    """
    files = [stem] if stem else sorted(f.stem for f in MD_DIR.glob("*.md"))
    screens = [screen] if screen else list(SCREENS)
    return [(f, s) for f in files for s in screens if (f, s) not in table]


def cmd_show(args):
    table = load()
    if not table:
        sys.exit(f"nothing measured yet: run `survey.py run --all` ({TABLE})")
    if args.unmeasured:
        gaps = unmeasured(table, args.file, args.screen)
        by_screen = {}
        for f, sc in gaps:
            by_screen.setdefault(sc, []).append(f)
        for sc in sorted(by_screen, key=lambda k: -len(by_screen[k])):
            files = by_screen[sc]
            shown = ", ".join(files[:args.top])
            print(f"{sc:11} {len(files):>4} file(s)  {shown}"
                  + (f", ... (+{len(files) - args.top})"
                     if len(files) > args.top else ""))
        # Split the gaps the way a reader has to: a `boundaries` row missing
        # because the file has no `<stem>.ou.md` will never exist, and is not
        # the same kind of absence as a screen nobody has run yet.
        no_oracle = sum(1 for f, sc in gaps if sc in NEEDS_SECOND
                        and not (SECOND_DIR / f / f"{f}.ou.md").exists())
        print(f"-- {len(gaps)} (file, screen) pair(s) never measured. A gap "
              f"is not a count of 0:\n"
              f"-- a screen that could not reach its inputs leaves the row "
              f"alone rather than\n"
              f"-- writing a zero over it (#300).")
        print(f"-- of those, {no_oracle} are {'/'.join(NEEDS_SECOND)} on a "
              f"file with no second encoding\n"
              f"-- under {SECOND_DIR}: nothing to measure, now or later. "
              f"{len(gaps) - no_oracle} are a backlog.")
        return 0
    if args.stale:
        # every stale row, including those measured as clean: a file edited
        # since it was measured may have acquired findings as well as lost
        # them, and "0" from before the edit is not evidence of anything
        rows = stale_rows(table)
    else:
        rows = [r for r in table.values() if int(r["rows"]) or int(r["batch"])]
    if args.screen:
        rows = [r for r in rows if r["screen"] == args.screen]
    if args.file:
        rows = [r for r in rows if r["file"] == args.file]
    if args.file and not args.screen:
        # One file is worked in dependency order, not worst-first: structure
        # before content. An unsplit list hides its own labels from the
        # markers screen, and foreign-script garble hides the markers inside
        # it, so running fix-ocr first means doing it twice. See the "Order
        # of operations" section of docs/skill-list.md for why.
        rows.sort(key=lambda r: (ORDER.index(r["screen"]) if r["screen"] in ORDER
                                 else len(ORDER), r["file"]))
    else:
        rows.sort(key=lambda r: (-int(r["rows"]), -int(r["batch"]), r["file"]))
    print(f"{'file':22} {'screen':9} {'render':>6} {'batch':>6} {'exc':>4}"
          f"  measured")
    for r in rows[:args.top]:
        note = f"  <- {PHASE[r['screen']]}" if args.file and not args.screen \
               and r["screen"] in PHASE else ""
        print(f"{r['file']:22} {r['screen']:9} {r['rows']:>6} {r['batch']:>6}"
              f" {r['excepted']:>4}  {r['measured']}{note}")
    if args.stale:
        files = sorted({r["file"] for r in rows})
        print(f"-- {len(rows)} stale row(s) across {len(files)} file(s); "
              f"their counts predate the edits and cannot be trusted")
        print("-- refresh them with: survey.py run --stale")
        return 0
    exc = sum(int(r["excepted"]) for r in rows)
    print(f"-- {len(rows)} row(s) with work; "
          f"{sum(int(r['rows']) for r in rows)} need a render, "
          f"{sum(int(r['batch']) for r in rows)} are batchable"
          + (f"; {exc} already settled and kept out of the counts -- by an "
             f"in-file marker or an {EXCEPTIONS.name} row" if exc else ""))
    if args.file and not args.screen and rows:
        print("-- work top to bottom: structure, then script, then content "
              "(docs/skill-list.md, \"Order of operations\")")
    # Printed for one file whether or not it has work: a screen with no row
    # here has not been run, which is a different thing from a screen that
    # ran and found nothing, and the second is the only one this worklist can
    # speak for.
    if args.file and not args.stale:
        f = args.file
        gaps = [sc for _f, sc in unmeasured(table, f, args.screen)]
        has_second = (SECOND_DIR / f / f"{f}.ou.md").exists()
        # A `boundaries` gap on a file with no `<stem>.ou.md` is not a
        # backlog entry, and telling somebody to run it would waste the trip.
        runnable = [sc for sc in gaps
                    if has_second or sc not in NEEDS_SECOND]
        if gaps:
            print(f"-- never measured here ({len(gaps)}, not 0): "
                  + " ".join(sorted(gaps, key=lambda sc: (
                      ORDER.index(sc) if sc in ORDER else len(ORDER), sc))))
            if runnable:
                print(f"-- run `survey.py run {f} --screens "
                      + ",".join(sorted(runnable)) + "`")
            if len(runnable) < len(gaps):
                print(f"-- the rest need a second encoding and this file has "
                      f"none under {SECOND_DIR}")
    # The question a later pass could not ask: what was already settled here,
    # and on what grounds. Printed in full, because the point of recording a
    # verdict is that the next person can weigh it instead of re-reaching it.
    if args.file:
        for line in settled_here(args.file):
            print(line)
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="measure files into the table")
    r.add_argument("stems", nargs="*")
    r.add_argument("--all", action="store_true", help="every file with a scan")
    r.add_argument("--screens", help="comma-separated subset of "
                                     + ",".join(SCREENS))
    r.add_argument("--refresh", action="store_true",
                   help="re-measure files already in the table")
    r.add_argument("--stale", action="store_true",
                   help="only files edited since they were measured "
                        "(implies --refresh)")
    r.set_defaults(func=cmd_run)
    s = sub.add_parser("show", help="read the table")
    s.add_argument("--screen")
    s.add_argument("--file")
    s.add_argument("--stale", action="store_true",
                   help="only rows whose file was edited after measurement")
    s.add_argument("--unmeasured", action="store_true",
                   help="file/screen pairs with no row at all -- never "
                        "measured, which is not the same as measured at 0")
    s.add_argument("--top", type=int, default=25)
    s.set_defaults(func=cmd_show)
    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
