#!/usr/bin/env python3
"""Checks for `survey.py`, the script every pass consults before it picks a
file (#335).

Two defects in one week came out of it, and both were the same shape: a dict
of rows in, a count out, no corpus and no render anywhere near them.

* `triage --scans` narrowed the table to one source class and then asked
  `unmeasured()` -- which reports the pairs a table has no row for -- how many
  gaps there were, so every row the filter had removed was counted as never
  measured. 1,615 pairs printed against 275, a 1,166 "backlog" against 12, in
  the banner whose stated job is to stop somebody acting on a number that
  reads high. Found by putting the same question to `show --unmeasured` by
  hand and noticing the two disagreed.
* `run` took its stems on trust. Twenty-one of them went through an unquoted
  shell variable and arrived as a single argument -- a "file" named
  `ONS_142 ONS_160 ... ONS_202`. The screens needing an oracle said so and
  left their rows alone (#300); `sections`, `glyphs` and `variants` need only
  Markdown, so they read a path that does not exist, found nothing, and three
  rows reading `0` findings, measured that day, went into `docs/screens.tsv`.
  They were deleted by hand. `triage` would have read them as truth.

So the checks here are over a table written by hand and a corpus of three
Markdown files in a temporary directory. Nothing needs `jons/`, the PDF
archive or a second encoding:

    python3 tools/test_survey.py

Deliberately not checked here, because each already has a file:
`staleness()` and `stale_rows()` (`tools/test_staleness.py`, #365),
`scan_dpi()` and `in_dpi_band()` (`tools/test_scan_dpi.py`, #357),
`blind_share()` (`tools/test_word_coverage.py`, #362). `staleness()` is
stubbed out below wherever a subcommand would reach it, so no check here
depends on git.

Both tables are now written through `.tsv.tmp` and `replace()`, because
opening the real path truncated one of them once and lost a measurement run
(#374), and the guard on each is checked below. `survey.py` holds the
repository's only two TSV writers, so there is no third to sweep.
"""
import contextlib
import csv
import io
import pathlib
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


# --------------------------------------------------------------------------
# the three registries
# --------------------------------------------------------------------------

def check_registries():
    """Every screen is in all three, and nothing else is.

    Four lines that never need maintaining, against a failure nobody sees: a
    screen missing from `ORDER` sorts to the end of `show --file` via
    `ORDER.index(...) if ... else len(ORDER)` rather than raising, and four
    were missing once, which made that view silent about several of the
    corpus's largest rows. A screen missing from `PHASE` loses the sentence
    saying when in a pass it runs, which is the only place that order is
    written down for a reader.
    """
    print("the three registries agree")
    ck("every screen has an ORDER entry",
       sorted(set(survey.SCREENS) - set(survey.ORDER)), [])
    ck("every ORDER entry is a screen",
       sorted(set(survey.ORDER) - set(survey.SCREENS)), [])
    ck("every screen has a PHASE entry",
       sorted(set(survey.SCREENS) - set(survey.PHASE)), [])
    ck("every PHASE entry is a screen",
       sorted(set(survey.PHASE) - set(survey.SCREENS)), [])
    # `ORDER.index` takes the first, so a duplicate silently decides the
    # position of a screen somebody meant to move.
    ck("ORDER names each screen once", len(survey.ORDER),
       len(set(survey.ORDER)))
    # Each screen's spec is what `run_screen` unpacks: a `rows` command, and
    # at most a `batch` one. A third key would be read by nothing.
    ck("a screen's spec holds only rows and batch",
       sorted({k for spec in survey.SCREENS.values() for k in spec}),
       ["batch", "rows"])
    ck("every screen has a rows command",
       [n for n, spec in survey.SCREENS.items() if not spec.get("rows")], [])
    # The three that diff against `<stem>.ou.md`: `orphaned()` and the
    # backlog split in `show --unmeasured` both key on this tuple.
    ck("NEEDS_SECOND names screens", sorted(set(survey.NEEDS_SECOND)
                                            - set(survey.SCREENS)), [])


# --------------------------------------------------------------------------
# a corpus of three files, and a table over it
# --------------------------------------------------------------------------

SCREENS = tuple(survey.SCREENS)
# AAA_001: four pages of markers and a scan; AAA_002: two pages, a scan;
# AAA_003: born-digital, and no page-start markers at all, so nothing can
# count its pages. Stems outside the corpus's own naming so a check that
# escapes the temporary directory fails rather than reads a real file.
PAGES = {"AAA_001": 4, "AAA_002": 2, "AAA_003": 0}
SOURCE_ROWS = {
    "AAA_001": dict(file="AAA_001", kind="scan", pages=4, scanned=4,
                    digital=0, plate=0, dpi=300, measured="2026-01-01"),
    "AAA_002": dict(file="AAA_002", kind="scan", pages=2, scanned=2,
                    digital=0, plate=0, dpi=96, measured="2026-01-01"),
    "AAA_003": dict(file="AAA_003", kind="digital", pages=9, scanned=0,
                    digital=9, plate=0, dpi=0, measured="2026-01-01"),
}
# Enough findings for a ranking to have an order, and one `batch` column so
# `free_wins` has something to print.
FINDINGS = {
    ("AAA_001", "glyphs"): (30, 0),
    ("AAA_001", "figures"): (10, 0),
    ("AAA_001", "sections"): (5, 50),
    ("AAA_001", "words"): (4, 0),
    ("AAA_002", "glyphs"): (2, 0),
    ("AAA_003", "glyphs"): (100, 0),
}


def full_table():
    """A row for every (file, screen) pair: a table with no gaps at all."""
    table = {}
    for f in PAGES:
        for sc in SCREENS:
            rows, batch = FINDINGS.get((f, sc), (0, 0))
            table[(f, sc)] = {
                "file": f, "screen": sc, "rows": str(rows),
                "batch": str(batch), "excepted": "0",
                "blind": "40/100" if (f, sc) == ("AAA_001", "words") else "",
                "measured": "2026-01-01"}
    return table


@contextlib.contextmanager
def corpus():
    """Point the module's paths at a temporary tree and yield it.

    Every path `survey.py` reads is a module-level constant, which is what
    makes this possible without a corpus -- and what makes forgetting one
    dangerous, since the forgotten one is the real repository. `TABLE`,
    `SOURCES` and `EXCEPTIONS` are all redirected, so a check that writes
    cannot reach `docs/`.
    """
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="survey-test-"))
    (tmp / "jons").mkdir()
    (tmp / "docs").mkdir()
    for stem, pages in PAGES.items():
        body = [f"Text of {stem}, line {i}." for i in range(3)]
        for p in range(1, pages + 1):
            body.append(f"Page {p} of {stem}. "
                        f"<!-- page-start page={p} -->")
        (tmp / "jons" / f"{stem}.md").write_text("\n".join(body) + "\n",
                                                 encoding="utf-8")
    # A second encoding for AAA_001 only, so `orphaned()` has both answers.
    (tmp / "second" / "AAA_001").mkdir(parents=True)
    (tmp / "second" / "AAA_001" / "AAA_001.ou.md").write_text(
        "second encoding\n", encoding="utf-8")
    saved = {k: getattr(survey, k) for k in
             ("MD_DIR", "PDF_DIR", "SECOND_DIR", "TABLE", "SOURCES",
              "EXCEPTIONS", "last_edited", "input_edited")}
    survey.MD_DIR = tmp / "jons"
    # An archive that is not there, which is the state every check but
    # `all_stems()`'s wants: `page_count` then falls back to the file's own
    # `page-start` markers, which is the path worth exercising, and no PDF is
    # opened anywhere in this file. `check_stem_guard` makes the directory
    # itself for the two checks that need one.
    survey.PDF_DIR = tmp / "archive"
    survey.SECOND_DIR = tmp / "second"
    survey.TABLE = tmp / "docs" / "screens.tsv"
    survey.SOURCES = tmp / "docs" / "pdf-sources.tsv"
    survey.EXCEPTIONS = tmp / "docs" / "exceptions.tsv"
    # Staleness is `tools/test_staleness.py`'s subject and two `git log`s
    # here. Stubbed to "nothing has been edited" so no check below depends on
    # the repository's history, or takes a second to find that out.
    survey.last_edited = lambda: {}
    survey.input_edited = lambda: {}
    try:
        yield tmp
    finally:
        for k, v in saved.items():
            setattr(survey, k, v)
        shutil.rmtree(tmp, ignore_errors=True)


def cli(*argv):
    """`survey.py <argv>` in-process: `(status, output)`.

    Through `main()` and a patched `sys.argv` rather than a hand-built
    namespace, so the parser's own defaults are what the subcommand gets: a
    flag added to the parser and not to a fixture would otherwise be tested
    with a value nobody ships.
    """
    out = io.StringIO()
    old, status = sys.argv, 0
    sys.argv = ["survey.py", *argv]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            survey.main()
    except SystemExit as exc:
        # `sys.exit("message")` is status 1 with the message on stderr; the
        # interpreter prints it, so it is collected here instead.
        if isinstance(exc.code, str):
            status, _ = 1, out.write(exc.code + "\n")
        else:
            status = exc.code or 0
    finally:
        sys.argv = old
    return status, out.getvalue()


# --------------------------------------------------------------------------
# the counts: unmeasured, orphaned, classify, rank
# --------------------------------------------------------------------------

def check_unmeasured():
    """A filtered table is not a smaller corpus.

    `unmeasured()` reads the file list off the disk and the rows out of the
    table it is handed, so the gap it reports for a filtered table includes
    every row the filter removed. That is not a defect in this function --
    it is the reading its caller has to get right, and #335 is the caller
    getting it wrong.
    """
    print("\nunmeasured: a gap is a row nobody wrote, not a row somebody hid")
    with corpus():
        table = full_table()
        ck("a complete table has no gaps", survey.unmeasured(table), [])
        ck("one screen, one file", survey.unmeasured({}, "AAA_002", "glyphs"),
           [("AAA_002", "glyphs")])
        # The shape of #335: narrow the table, and the rows that went are
        # reported as never measured.
        narrowed = {k: r for k, r in table.items() if k[0] != "AAA_003"}
        ck("a filtered table reports the filtered rows as gaps",
           len(survey.unmeasured(narrowed)), len(SCREENS))
        # And the fix, as `cmd_triage` spells it: ask the whole table for the
        # gaps, then keep the ones in view.
        in_view = {"AAA_001", "AAA_002"}
        ck("the whole table, restricted to what is in view",
           [p for p in survey.unmeasured(table) if p[0] in in_view], [])
        # The corpus is the Markdown directory, so a file with a row and no
        # Markdown is not a gap -- it is not in the corpus at all.
        ghost = dict(table)
        ghost[("AAA_404", "glyphs")] = dict(table[("AAA_001", "glyphs")],
                                            file="AAA_404")
        ck("a row for a file with no Markdown is not a gap",
           survey.unmeasured(ghost), [])


def check_orphaned():
    """Rows measured against a second encoding that is gone."""
    print("\norphaned: the oracle a row was measured against")
    with corpus():
        table = full_table()
        orph = survey.orphaned(table)
        # AAA_001 has an `.ou.md`; the other two do not.
        ck("a NEEDS_SECOND row with no encoding is orphaned",
           sorted(orph), sorted({(f, sc) for f in ("AAA_002", "AAA_003")
                                 for sc in survey.NEEDS_SECOND}))
        ck("an encoding on disk is not orphaned",
           [k for k in orph if k[0] == "AAA_001"], [])
        ck("a screen needing no encoding is never orphaned",
           [k for k in orph if k[1] not in survey.NEEDS_SECOND], [])
        # The count filter this function used to carry. `IS_019 script 0`,
        # measured against an encoding since removed, reads exactly like a
        # file with no script problems -- and the row that most needs saying
        # is the one that says nothing at all.
        ck("a row reading 0 is orphaned too",
           ("AAA_002", "words") in orph, True)
        ck("so is a row with findings", ("AAA_002", "boundaries") in orph,
           True)


def check_classify():
    """The majority rule, not the any-page rule."""
    print("\nclassify: a page is a page, not a provenance")
    # ONS_237 and ONS_239: born-digital issues carrying one full-page advert,
    # a raster with text over it. Under an any-page rule that one page in 28
    # calls the whole issue a scan.
    ck("one scanned page in a born-digital file", survey.classify(1, 27, 0),
       "digital")
    ck("one digital page in a scan", survey.classify(27, 1, 0), "scan")
    ck("no text page at all is plate-only", survey.classify(0, 0, 5),
       "plate-only")
    # Not "no pages": a file with neither kind of text page is plate-only
    # whether or not it has plates, since the verdict is about the text.
    ck("no pages at all is plate-only", survey.classify(0, 0, 0),
       "plate-only")
    ck("plates do not vote", survey.classify(3, 4, 99), "digital")
    # The rule as written is `scan if scanned > digital`, so a tie is
    # digital. Nothing in the corpus is tied; pinned so that changing the
    # comparison has to be deliberate.
    ck("a tie reads as digital", survey.classify(3, 3, 0), "digital")


def check_rank():
    """`render / pages`, with `batch` out of the numerator."""
    print("\nrank: findings retired per page opened")
    pages = {"AAA_001": (4, "scan"), "AAA_002": (2, "scan"),
             "AAA_003": (9, "scan")}
    real = survey.page_count
    survey.page_count = lambda stem: pages.get(stem, (None, "no page count"))
    try:
        table = full_table()
        ranked, skipped = survey.rank(table)
        ck("every file with findings is ranked",
           [f for _s, f, _t, _p, _src, _b in ranked],
           # AAA_001: (30+10+5+4)/4 = 12.25; AAA_003: 100/9 = 11.1;
           # AAA_002: 2/2 = 1.0
           ["AAA_001", "AAA_003", "AAA_002"])
        ck("the score is render over pages", ranked[0][0], 49 / 4)
        # `sections` contributes its 5 `rows` and not its 50 `batch`: a
        # batchable finding costs no page, so it has no value per page read.
        ck("batch is not in the numerator", ranked[0][2], 49)
        ck("the screens that found it are carried out",
           sorted(ranked[0][5]), ["figures", "glyphs", "sections", "words"])
        # A screen reading 0 is not a screen on the ranking.
        ck("a zero row adds no screen", len(ranked[0][5]), 4)

        # Stale rows go by key and not by file: the rest of the file's rows
        # are still measurements, and its score becomes a floor.
        ranked, _ = survey.rank(table, stale={("AAA_001", "glyphs")})
        first = {f: (s, t) for s, f, t, _p, _src, _b in ranked}
        ck("a stale row leaves the file in the ranking",
           "AAA_001" in first, True)
        ck("without the stale row's findings", first["AAA_001"], (19 / 4, 19))

        # A file whose every row is stale drops out rather than ranking 0.
        ranked, _ = survey.rank(table, stale={("AAA_002", "glyphs")})
        ck("a file with nothing left is not ranked",
           [f for _s, f, _t, _p, _src, _b in ranked], ["AAA_001", "AAA_003"])
    finally:
        survey.page_count = real

    # A page count of 0 or None divides nothing: the file is carried out in
    # `skipped`, with the reason, rather than raising or scoring infinity.
    survey.page_count = lambda stem: ({"AAA_001": (0, "scan")}.get(
        stem, (None, "no scan and no Markdown")))
    try:
        ranked, skipped = survey.rank(full_table())
        ck("a zero page count does not divide", ranked, [])
        ck("and the file is carried out with its reason",
           sorted(skipped), [("AAA_001", "scan"),
                             ("AAA_002", "no scan and no Markdown"),
                             ("AAA_003", "no scan and no Markdown")])
    finally:
        survey.page_count = real


# --------------------------------------------------------------------------
# the tables on disk
# --------------------------------------------------------------------------

def check_round_trip():
    """`load`/`save` and `load_sources`/`save_sources`, both ways.

    A column renamed in one and not the other destroyed a completed
    measurement run once already: the sources table carries its verdict as
    `kind` in memory and `class` on disk, and when the mapping lived in only
    one of the pair a merging run truncated the file and then raised
    `KeyError` on the first row it had loaded.
    """
    print("\nload/save: the columns the pair agree on")
    with corpus() as tmp:
        table = full_table()
        survey.save(table)
        back = survey.load()
        ck("screens.tsv round-trips", back, table)
        header = survey.TABLE.read_text(encoding="utf-8").split("\n")[0]
        ck("the header is FIELDS", tuple(header.split("\t")), survey.FIELDS)
        ck("and FIELDS is what a row holds",
           tuple(next(iter(table.values()))), survey.FIELDS)
        # Written in key order, so two runs over the same rows give the same
        # bytes and a diff of the table is a diff of the measurements.
        got = [r["file"] + r["screen"] for r in csv.DictReader(
            survey.TABLE.open(encoding="utf-8"), delimiter="\t")]
        ck("rows are written sorted", got, sorted(got))

        # `excepted` empty reads as 0 -- a row from before the column existed
        # and a row with no exceptions both leave the worklist alone. `blind`
        # empty stays empty: zero unscreened tokens is the strongest claim
        # the screen makes and no row may make it by default (#362).
        old = dict(table[("AAA_002", "glyphs")], excepted="", blind="")
        survey.save({("AAA_002", "glyphs"): old})
        one = survey.load()[("AAA_002", "glyphs")]
        ck("an empty excepted reads as 0", one["excepted"], "0")
        ck("an empty blind stays empty", one["blind"], "")

        ck("no table at all is no rows, not an error",
           (survey.TABLE.unlink(), survey.load())[1], {})

        print("\nload_sources/save_sources: kind in memory, class on disk")
        survey.save_sources(dict(SOURCE_ROWS))
        back = survey.load_sources()
        ck("the verdict comes back as kind",
           {f: r["kind"] for f, r in back.items()},
           {f: r["kind"] for f, r in SOURCE_ROWS.items()})
        ck("the column on disk is class",
           tuple(survey.SOURCES.read_text(encoding="utf-8")
                 .split("\n")[0].split("\t")), survey.SOURCE_FIELDS)
        ck("no row carries a class key in memory",
           [f for f, r in back.items() if "class" in r], [])
        # Everything survives the trip as text, which is what the callers
        # parse it as.
        ck("the tallies round-trip",
           {f: (r["pages"], r["scanned"], r["digital"], r["plate"], r["dpi"])
            for f, r in back.items()},
           {f: tuple(str(r[k]) for k in
                     ("pages", "scanned", "digital", "plate", "dpi"))
            for f, r in SOURCE_ROWS.items()})
        # Two trips, because the second one is the one that reads its own
        # output: `kind` back out, `class` back in.
        survey.save_sources(back)
        ck("and again, through its own output", survey.load_sources(), back)

        # A row written before `dpi` existed has no such key, and the whole
        # table goes through `save_sources`. An empty field is the honest
        # value -- nobody measured -- and `scan_dpi` reads it as None.
        legacy = {f: {k: v for k, v in r.items() if k != "dpi"}
                  for f, r in back.items()}
        survey.save_sources(legacy)
        ck("a row with no dpi key writes an empty field",
           survey.scan_dpi(survey.load_sources(), "AAA_001"), None)

        print("\nsave_sources: the write that cannot truncate")
        survey.save_sources(dict(SOURCE_ROWS))
        before = survey.SOURCES.read_bytes()
        # Sorted first, deliberately: `save_sources` writes in key order, so
        # a bad row at the end truncates the file and then rewrites the same
        # leading rows, and a check reading the bytes afterwards sees
        # nothing. The row that proves the guard is the first one.
        broken = dict(SOURCE_ROWS)
        broken["AAA_000"] = {"file": "AAA_000", "kind": "scan"}
        try:
            survey.save_sources(broken)
            ck("a row it cannot serialise raises", False, True)
        except KeyError:
            ck("a row it cannot serialise raises", True, True)
        # Six and a half minutes of page-opening: opening the real path for
        # writing would have truncated it on the way to the traceback.
        ck("the measurement on disk survives",
           survey.SOURCES.read_bytes(), before)
        ck("and no half-written temporary is left behind",
           sorted(p.name for p in (tmp / "docs").iterdir()),
           ["pdf-sources.tsv"])

        print("\nsave: the same write, one table over")
        survey.save(table)
        before = survey.TABLE.read_bytes()
        # Sorted first, for the same reason and it is the same trap: `save`
        # writes in key order, so a bad row at the end truncates the file and
        # then rewrites the same leading rows, and a check reading the bytes
        # afterwards sees nothing wrong. That cost a mutation test to find.
        # The extra key is how this one goes bad in practice -- `DictWriter`
        # raises on a field not in `FIELDS`, and a screen that learns to
        # report something new is what invents one (`excepted`, then
        # `blind`), so a run is one forgotten `FIELDS` edit away from it.
        broken = dict(table)
        broken[("AAA_000", "glyphs")] = dict(
            table[("AAA_002", "glyphs")], file="AAA_000", pages="7")
        try:
            survey.save(broken)
            ck("a row it cannot serialise raises", False, True)
        except ValueError:
            ck("a row it cannot serialise raises", True, True)
        # Every render a pass has ever paid for: nothing rebuilds this table
        # but running every screen over every file again. Compared as a pair
        # and not as bytes, because the real table is thousands of rows and a
        # failure that dumps all of them buries the one number worth reading
        # -- how many rows the write left behind.
        after = survey.TABLE.read_bytes()
        ck("the measurements on disk survive",
           (after == before, after.count(b"\n")),
           (True, before.count(b"\n")))
        ck("and no half-written temporary is left behind, here either",
           sorted(p.name for p in (tmp / "docs").iterdir()),
           ["pdf-sources.tsv", "screens.tsv"])


# --------------------------------------------------------------------------
# the guard on `run`
# --------------------------------------------------------------------------

def check_stem_guard():
    """A stem that names no file stops the run before any screen.

    The 21-stems-in-one-argument case is the one to read twice. The screens
    that need an oracle reported they could not reach one and left their rows
    alone, exactly as #300 arranged -- so the fix for #300 is what kept this
    from being worse, and the three screens that need only Markdown still
    wrote `0 findings, measured today` against a path that does not exist.
    """
    print("\nthe guard on run: a stem is a file in the corpus")
    with corpus():
        ck("a real stem is known", survey.unknown_stems(["AAA_001"]), [])
        ck("all three are", survey.unknown_stems(sorted(PAGES)), [])
        ck("a misspelling is not", survey.unknown_stems(["AAA_01"]),
           ["AAA_01"])
        # A scan for two of the three, and -- deliberately -- one for a stem
        # with no Markdown at all.
        survey.PDF_DIR.mkdir()
        for stem in ("AAA_001", "AAA_002", "AAA_404"):
            (survey.PDF_DIR / f"{stem}.pdf").write_bytes(b"%PDF-1.4\n")
        ck("a PDF with no Markdown is not",
           survey.unknown_stems(["AAA_404"]), ["AAA_404"])
        # The defect's own shape: an unquoted `$STEMS`.
        joined = " ".join(sorted(PAGES))
        ck("three stems in one argument", survey.unknown_stems([joined]),
           [joined])
        ck("the good ones are not held against the bad",
           survey.unknown_stems(["AAA_001", "AAA_01", "AAA_002"]),
           ["AAA_01"])
        # Not a stem whatever is on disk: `MD_DIR / "../jons/AAA_001.md"`
        # exists, and measuring it would write a row under a name no file in
        # the corpus has.
        ck("a path is not a stem",
           survey.unknown_stems(["../jons/AAA_001"]), ["../jons/AAA_001"])
        ck("nor is an empty argument", survey.unknown_stems([""]), [""])
        ck("nor a dotted one", survey.unknown_stems(["AAA_001.md"]),
           ["AAA_001.md"])

        # `--all` derives its list from the Markdown, so the guard has
        # nothing to catch there. Pinned rather than argued: the stem with a
        # PDF and no Markdown is in the archive and must not be in the list.
        ck("--all offers only files with Markdown and a scan",
           survey.all_stems(), ["AAA_001", "AAA_002"])
        ck("and the guard has nothing to say about them",
           survey.unknown_stems(survey.all_stems()), [])

    print("\n  ... and says so on the command line, writing nothing")
    with corpus():
        survey.save(full_table())
        before = survey.TABLE.read_bytes()
        status, out = cli("run", "AAA_01")
        ck("a misspelled stem exits non-zero", status, 1)
        ck("the stem is named", "AAA_01" in out, True)
        ck("and the table is untouched", survey.TABLE.read_bytes(), before)
        # Before the archive warning, which is the other thing `run` says
        # first: a quoting accident must not arrive underneath advice about
        # ONS_ARCHIVE_DIR.
        ck("nothing else is said first", "warning: PDF archive" in out, False)

        joined = " ".join(sorted(PAGES))
        status, out = cli("run", joined)
        ck("the joined argument exits non-zero", status, 1)
        ck("and is read as three stems in one", "3 stems in one" in out, True)
        ck("writing no row either", survey.TABLE.read_bytes(), before)

        # One bad stem among good ones stops the run: the alternative is a
        # partial measurement whose missing file nobody notices, since `run`
        # prints a line per stem either way.
        status, out = cli("run", "AAA_001", "AAA_01")
        ck("one bad stem stops the whole run", status, 1)
        ck("and the good stem was not measured",
           survey.TABLE.read_bytes(), before)

        # The check `--screens` has always had, beside the new one, so the
        # two stay the same kind of failure.
        status, out = cli("run", "AAA_001", "--screens", "glyphz")
        ck("an unknown screen still exits non-zero", status, 1)
        ck("naming it", "no such screen: glyphz" in out, True)


# --------------------------------------------------------------------------
# the read-only subcommands
# --------------------------------------------------------------------------

def check_subcommands():
    """Every view of the table runs, over a table with three files in it.

    The sweep that used to be run by hand after every change. It proves
    little about any one number and quite a lot about the twenty-odd format
    strings underneath them, which read columns by name from rows the table
    may or may not carry.
    """
    print("\nthe read-only subcommands, over the synthetic table")
    with corpus():
        survey.save(full_table())
        survey.save_sources(dict(SOURCE_ROWS))
        table = survey.TABLE.read_bytes()
        for argv in (("show",),
                     ("show", "--top", "1"),
                     ("show", "--screen", "glyphs"),
                     ("show", "--file", "AAA_001"),
                     ("show", "--file", "AAA_001", "--screen", "words"),
                     ("show", "--file", "AAA_003"),
                     ("show", "--stale"),
                     ("show", "--unmeasured"),
                     ("show", "--unmeasured", "--file", "AAA_002"),
                     ("triage",),
                     ("triage", "--top", "1"),
                     ("triage", "--scans"),
                     ("triage", "--digital"),
                     ("triage", "--dpi-max", "150"),
                     ("triage", "--dpi-min", "200"),
                     ("triage", "--file", "AAA_001"),
                     ("triage", "--file", "AAA_003")):
            status, out = cli(*argv)
            name = "survey.py " + " ".join(argv)
            if status:
                ck(name, out.strip().split("\n")[-1], 0)
            else:
                ck(name, status, 0)
        ck("and none of them wrote to the table",
           survey.TABLE.read_bytes(), table)

        # The opposites, which are an error rather than an empty ranking.
        status, out = cli("triage", "--scans", "--digital")
        ck("--scans with --digital is refused", status, 1)
        status, out = cli("triage", "--dpi-min", "200", "--dpi-max", "100")
        ck("an impossible band is refused", status, 1)

        # #335 itself, at the number it shipped wrong. The gap count is a
        # count of pairs with no row, and a class filter must not add to it:
        # AAA_003 below has no rows at all and `--scans` leaves it out of
        # view, so the honest answer under that filter is 0 while the honest
        # answer without it is one per screen. The printed line is what is
        # pinned, rather than which of the two things `cmd_triage` now does
        # produces it -- asking the unfiltered table for the gaps and keeping
        # those in view are each enough on their own, and that redundancy is
        # the point.
        def gap_line(*argv):
            _status, out = cli("triage", *argv)
            return [l for l in out.split("\n")
                    if "have no row at all" in l][0]

        ck("a complete table shows no gaps under --scans",
           gap_line("--scans"),
           "-- 0 (file, screen) pair(s) have no row at all, 0 of them "
           "a backlog")
        survey.save({k: r for k, r in full_table().items()
                     if k[0] != "AAA_003"})
        ck("an unmeasured file out of view is not a gap in view",
           gap_line("--scans"),
           "-- 0 (file, screen) pair(s) have no row at all, 0 of them "
           "a backlog")
        ck("and is every pair of it when nothing is out of view",
           gap_line(), f"-- {len(SCREENS)} (file, screen) pair(s) have no "
           f"row at all, {len(SCREENS) - len(survey.NEEDS_SECOND)} of them "
           f"a backlog")
        survey.save(full_table())

        # And the reading of a gap, which is the other half of the same
        # banner: a `words` gap on a file with a second encoding is a
        # backlog, the same gap on a file without one is not work at all.
        for stem in ("AAA_001", "AAA_002"):
            survey.save({k: r for k, r in full_table().items()
                         if k != (stem, "words")})
            _status, out = cli("triage", "--scans")
            line = [l for l in out.split("\n")
                    if "have no row at all" in l][0]
            ck(f"a words gap on {stem} "
               + ("with" if stem == "AAA_001" else "without")
               + " an encoding",
               line.split(" all, ")[1],
               ("1 of them a backlog" if stem == "AAA_001"
                else "0 of them a backlog"))

    # `sources --reclass` writes, but opens no PDF: it re-applies `classify()`
    # to the tallies already in the table. Which makes it the end-to-end
    # round-trip -- load, classify, save -- and on a table whose verdicts are
    # already right it must come back byte-identical.
    print("\nsources --reclass: the tallies judged again, no PDF opened")
    with corpus():
        survey.save_sources(dict(SOURCE_ROWS))
        before = survey.SOURCES.read_bytes()
        status, out = cli("sources", "--reclass")
        ck("it runs", status, 0)
        ck("nothing moved", "3 row(s) reclassified" in out and "0 changed"
           in out, True)
        ck("and the table is byte-identical",
           survey.SOURCES.read_bytes(), before)
        # A verdict that disagrees with its own tallies is corrected, and the
        # move is printed: this is the only thing that re-reads `class`.
        wrong = {f: dict(r) for f, r in SOURCE_ROWS.items()}
        wrong["AAA_003"]["kind"] = "scan"
        survey.save_sources(wrong)
        status, out = cli("sources", "--reclass")
        ck("a verdict against the tallies is corrected",
           "AAA_003 scan -> digital" in out, True)
        ck("leaving the table as the tallies say",
           survey.SOURCES.read_bytes(), before)

    print("\nand with no table at all, each view says to measure first")
    with corpus():
        for argv in (("show",), ("show", "--unmeasured"), ("triage",),
                     ("sources", "--reclass")):
            status, out = cli(*argv)
            ck("survey.py " + " ".join(argv) + " on an empty table",
               (status, "nothing" in out), (1, True))


# --------------------------------------------------------------------------
# the weighted ranking and the published report (#398)
# --------------------------------------------------------------------------

def check_damage():
    """`damage()` weighs by #392's tiers; `rank()` is left weighing 1."""
    print("\ndamage: the tier-weighted ranking, beside rank() not over it")
    ck("every screen has a tier",
       sorted(set(survey.SCREENS) - set(survey.TIER)), [])
    ck("no tier names a screen that is gone",
       sorted(set(survey.TIER) - set(survey.SCREENS)), [])
    ck("every tier has a weight",
       sorted(set(survey.TIER.values()) - set(survey.TIER_WEIGHT)), [])
    ck("and a description", sorted(set(survey.TIER_WEIGHT)
                                   - set(survey.TIER_SAID)), [])
    # The derivation written beside TIER_WEIGHT: #392's own comparison, that
    # 40 unread legends are worse than 600 diacritic findings. If an edit to
    # the weights breaks this, the comment above them has stopped being true.
    ck("the weights satisfy #392's worked example",
       40 * survey.TIER_WEIGHT[1] > 600 * survey.TIER_WEIGHT[4], True)
    ck("an unplaced screen weighs as the middle tier",
       survey.tier_of("no-such-screen"), 3)

    pages = {"AAA_001": (4, "scan"), "AAA_002": (2, "scan"),
             "AAA_003": (9, "scan")}
    real = survey.page_count
    survey.page_count = lambda stem: pages.get(stem, (None, "no page count"))
    try:
        table = full_table()
        got = survey.damage(table, (), SOURCE_ROWS)
        w = survey.TIER_WEIGHT
        # AAA_001: glyphs 30 and words 4 are tier 3, figures 10 and
        # sections 5 are tier 2. AAA_003: 100 glyphs, tier 3.
        one = 34 * w[3] + 15 * w[2]
        ck("the score is the tier-weighted total",
           {d["file"]: d["score"] for d in got},
           {"AAA_001": one, "AAA_002": 2 * w[3], "AAA_003": 100 * w[3]})
        ck("worst first, and it does not divide by pages",
           [d["file"] for d in got],
           sorted(["AAA_001", "AAA_002", "AAA_003"],
                  key=lambda f: -{"AAA_001": one, "AAA_002": 2 * w[3],
                                  "AAA_003": 100 * w[3]}[f]))
        # `sections` carries 5 `rows` and 50 `batch`; only the 5 is scored,
        # because a batchable finding costs no page.
        mine = {d["file"]: d for d in got}["AAA_001"]
        ck("batch is out of the score, as in rank()",
           mine["screens"].get("sections"), 5)
        byv = survey.damage(table, (), SOURCE_ROWS, by_value=True)
        ck("--by-value divides by pages",
           [d["file"] for d in byv][0],
           max(("AAA_001", "AAA_002", "AAA_003"),
               key=lambda f: {"AAA_001": one / 4, "AAA_002": 2 * w[3] / 2,
                              "AAA_003": 100 * w[3] / 9}[f]))
        ck("no file is dropped by the other ordering",
           sorted(d["file"] for d in byv), sorted(d["file"] for d in got))
        # A stale row is held out of the score and counted for the page, so
        # the score can be shown as a floor -- `rank()`'s rule, kept.
        held = survey.damage(table, {("AAA_001", "glyphs"): {}}, SOURCE_ROWS)
        first = [d for d in held if d["file"] == "AAA_001"][0]
        ck("a stale row is out of the score", first["score"], one - 30 * w[3])
        ck("and counted so the score reads as a floor", first["held"], 1)
    finally:
        survey.page_count = real


def check_markdown_page():
    """`--markdown` is a document and nothing else is on stdout."""
    print("\nthe published report: one document, no prose beside it")
    with corpus() as tmp:
        survey.save(full_table())
        survey.save_sources(SOURCE_ROWS)
        status, out = cli("triage", "--markdown")
        ck("it runs", status, 0)
        ck("it opens with front matter so Jekyll renders it",
           out.splitlines()[:2], ["---", "layout: page"])
        ck("it carries a generation date",
           "Generated " in out and time.strftime("%Y-%m-%d") in out, True)
        # The whole point of the mode: every file, not a top-10.
        for f in PAGES:
            ck(f"{f} has a row", f"`{f}`" in out, True)
        ck("one column per screen with findings",
           all(f"| {sc} |" in out.replace(" |", " |")
               for sc in ("glyphs", "figures", "sections", "words")), True)
        ck("the source class is a column, not only a filter",
           "| scan |" in out and "| digital |" in out, True)
        ck("both orderings are reachable",
           ("## Worst first" in out), True)
        ck("and the second one is a lookup table", "## By volume" in out, True)
        # Nothing but the document: a `!!` or `--` banner here would be
        # neither valid Markdown nor a warning anybody reads.
        strays = [l for l in out.splitlines()
                  if l.startswith("!!") or l.startswith("-- ")]
        ck("no terminal banner leaks into the document", strays, [])

        status, byv = cli("triage", "--markdown", "--by-value")
        ck("--by-value runs", status, 0)
        ck("and says which ordering it is",
           "## Best next page read first" in byv, True)
        ck("still one document", [l for l in byv.splitlines()
                                  if l.startswith("!!")], [])

        # A filter prints a banner before the document is built, so this is
        # the case that regressed once: it must go to stderr, not into the
        # page. `cli()` merges the two streams, so assert on the file.
        dest = tmp / "out" / "status.md"
        status, _ = cli("triage", "--scans", "--markdown", "--out", str(dest))
        ck("--out writes the file", (status, dest.exists()), (0, True))
        written = dest.read_text(encoding="utf-8")
        ck("and a filter's banner is not in it",
           [l for l in written.splitlines() if l.startswith("-- ")], [])
        ck("the file is the document",
           written.splitlines()[0], "---")

        status, msg = cli("triage", "--markdown", "--file", "AAA_001")
        ck("--markdown and --file refuse each other", status, 1)
        ck("and say why", "Pick one" in msg, True)


def main():
    check_registries()
    check_unmeasured()
    check_orphaned()
    check_classify()
    check_rank()
    check_damage()
    check_markdown_page()
    check_round_trip()
    check_stem_guard()
    check_subcommands()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
