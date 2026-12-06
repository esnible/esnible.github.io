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
    # against a second OCR of the same PDF. Unlike every other screen here it
    # measures nothing at all on a file with no second encoding -- it reports
    # none and exits 0 -- so most rows read 0 and mean "not asked" rather than
    # "clean". Read a 0 here against `detect_lost_boundaries.py scan <STEM>`,
    # which says which of the two it is.
    "boundaries": {
        "rows": ["clean-ocr-formatting/scripts/detect_lost_boundaries.py",
                 "rows", "@stem"],
    },
    # The other screen that needs a second encoding, and it reads the same 0
    # two ways for the same reason -- `detect_word_disagreements.py scan
    # <STEM>` says whether a 0 is "clean" or "never asked". Its own row rather
    # than part of `glyphs` because the oracle is different: `glyphs` is the
    # Markdown judged against a dictionary, this is the Markdown judged
    # against a second pass over the same pixels.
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
    # transcribe-foreign-script's two span verdicts, INLINE and SCRIPT: a
    # legend pdfmd read as Latin and printed inside a paragraph, where the
    # screen's older LATIN and CARET tests measure the whole line and are
    # structurally blind. Only these two are measured here. RAW and COMMENT
    # are already in that screen's own exit status, and LATIN and CARET have
    # had their passes; what had nobody counting it is the span population.
    # SCRIPT is the third screen needing a second encoding, and reads its 0
    # the same two ways `boundaries` and `words` do.
    "script": {
        "rows": ["transcribe-foreign-script/scripts/detect_script_garble.py",
                 "rows", "@stem"],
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
    """(lines a screen emits, how many it excepted), or (None, 0) on failure."""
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
        return None, 0
    if out.returncode not in (0, 1):
        return None, 0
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
    return lines, excepted


def measure(stem, screens):
    for name in screens:
        spec = SCREENS[name]
        rows, excepted = run_screen(spec["rows"], stem)
        if rows is None:
            print(f"  {stem} {name}: screen failed", file=sys.stderr)
            continue
        batch = 0
        if "batch" in spec:
            got, _ = run_screen(spec["batch"], stem)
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
    if args.all:
        stems = sorted(f.stem for f in MD_DIR.glob("*.md")
                       if (PDF_DIR / f"{f.stem}.pdf").exists())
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
    screens = args.screens.split(",") if args.screens else list(SCREENS)
    table = load()
    done = 0
    for stem in stems:
        todo = [s for s in screens
                if args.refresh or (stem, s) not in table]
        if not todo:
            continue
        for row in measure(stem, todo):
            table[(row["file"], row["screen"])] = row
        save(table)                       # written as it goes: this is slow
        done += 1
        print(f"{stem}: " + "  ".join(
            f"{s} {table[(stem, s)]['rows']}" for s in screens
            if (stem, s) in table), flush=True)
    print(f"-- {done} file(s) measured into {TABLE}")
    return 0


# The order a single file is worked in. Structure first: a list whose labels
# the OCR destroyed cannot be numbered until it is split, and a footnote
# marker buried in foreign-script garble is invisible until the garble goes.
# Content last, and punctuation last of all -- punct_candidates.py --apply is
# a run-once pass, so the structure should be settled before it is spent.
ORDER = ["boundaries", "tables", "lists", "headings", "sections", "figures",
         "script", "quotes", "markers", "words", "punctuation"]
PHASE = {
    # First of all, where it can run: it says a heading, a list item or a
    # byline is sitting inside a paragraph, and the three structure screens
    # below all key on those being blocks of their own.
    "boundaries":  "structure -- needs a second encoding",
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
    "script":      "script -- before markers",
    "quotes":      "content",
    "markers":     "content (after transcribe-foreign-script)",
    "words":       "content -- needs a second encoding",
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


def cmd_show(args):
    table = load()
    if not table:
        sys.exit(f"nothing measured yet: run `survey.py run --all` ({TABLE})")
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
    s.add_argument("--top", type=int, default=25)
    s.set_defaults(func=cmd_show)
    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
