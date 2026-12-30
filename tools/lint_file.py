#!/usr/bin/env python3
"""Gate one `jons/` file before a pass calls it done.

A pass ends when somebody decides it has ended, and that decision has been
wrong more than once: a screen row left standing at 20 and read as "residue",
a `STALE` scan run over four scripts when six emit one, a verdict marker
written for a trace no screen reports. Each was visible at the time. None was
looked at, because looking meant remembering a different command for every
class.

This is that list of commands, in one place, with a verdict. It measures
almost nothing itself -- `survey.py` owns the screen counts and
`docs/screens.tsv` keeps them -- so it is seconds, not minutes, and can be run
after every commit of a pass rather than once at the end.

    lint_file.py ONS_167              # the gate
    lint_file.py ONS_167 --test       # ... and `make test` as well
    lint_file.py ONS_167 --quiet      # only what is outstanding

Exit status is 0 when every gate is clear, 1 when any is not, and 2 when the
file or the table cannot be read -- the same three-way convention the screens
use, so a caller can tell "clean" from "could not ask".

### The five gates

1. **Freshness.** Every `docs/screens.tsv` row for this file measured at or
   after the file's own last change. A count taken before the last edit is not
   evidence about the file as it now stands, and this is the gate that catches
   a pass that repaired something and never re-measured.
2. **Outstanding rows.** Any screen whose `rows` column is not 0. These are
   not errors -- a file can legitimately ship with `tiles` in the hundreds --
   but each one has to be *named* in the pass's own account of itself, which
   is what stops a class being left half-done and called residue.
3. **Stale markers.** Every script that emits `STALE`, not the four anybody
   remembers. A `STALE` marker is a verdict whose subject the file no longer
   holds, which means a previous repair rewrote text inside a marker.
4. **Structure.** `lint_structure.py`, whose errors have no `screens.tsv` row
   and so are invisible to `survey.py`.
5. **Unscreened residue.** Classes no screen owns. Each entry below says why
   it is here rather than in a screen; an entry that grows a screen should
   leave this list.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".claude" / "skills"
TABLE = ROOT / "docs" / "screens.tsv"

# Every script that can print `STALE`. Found with
#     grep -rl STALE .claude/skills/*/scripts/*.py .claude/skills/shared/*.py
# rather than from memory, which is how this list came to have six entries
# where passes had been running four.
STALE_SCANS = [
    ("boundaries", "clean-ocr-formatting/scripts/detect_lost_boundaries.py"),
    ("splits", "clean-ocr-formatting/scripts/detect_split_words.py"),
    ("glyphs", "fix-ocr/scripts/detect_confused_glyphs.py"),
    ("markers", "fix-ocr/scripts/detect_marker_noise.py"),
    ("clusters", "fix-ocr/scripts/detect_rare_clusters.py"),
    ("words", "fix-ocr/scripts/detect_word_disagreements.py"),
    ("headings", "restore-headings/scripts/detect_headings.py"),
    ("sections", "restore-headings/scripts/detect_section_heads.py"),
]

COMMENT = re.compile(r"<!--.*?-->", re.S)
SUPERSCRIPT = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"


def _prose_lines(text: str):
    """Yield (lineno, line) for lines that are prose, comments stripped.

    A pipe-table row is skipped: its cells are catalogue columns, where a
    bare `|` is structure and a run of digits is a column, so three of the
    residue checks below would fire on every row of every table.
    """
    for n, raw in enumerate(text.split("\n"), 1):
        if raw.lstrip().startswith("|"):
            continue
        yield n, COMMENT.sub(" ", raw)


def residue(text: str) -> list[tuple[str, int, str, list[int]]]:
    """The classes no `screens.tsv` row covers.

    Returns (name, count, why-no-screen, example line numbers).
    """
    out = []

    # A caret is `traces.tsv`'s first trace and `detect_marker_noise` does
    # report it -- but only the ones outside a marker, and the `markers` row
    # mixes it with seven other traces. Pulled out on its own because it is
    # the first thing a reviewer of this corpus looks for.
    hits = [n for n, s in _prose_lines(text) if "^" in s]
    out.append(("bare-caret", len(hits),
                "reported inside the markers row, mixed with 7 other traces",
                hits[:6]))

    # `traces.tsv` has no row for the pipe, so no screen reports one. The only
    # trace of it is `lint_structure`'s structural error, which has no verdict
    # route -- so a `\|` that has been read off the page cannot be recorded as
    # read, and is reported forever.
    hits = [n for n, s in _prose_lines(text) if "\\|" in s]
    out.append(("escaped-pipe", len(hits),
                "no traces.tsv row; no way to record one as eye-read",
                hits[:6]))

    # `fix-ocr/SKILL.md` says a footnote marker is `<sup>N</sup>` and that a
    # Unicode superscript digit is never used in new work. Nothing enforces
    # it, and `docs/ocr-conventions.md` illustrates footnotes with the
    # Unicode form, so a pass that reads only the conventions page gets it
    # wrong.
    hits = [n for n, s in _prose_lines(text)
            if any(c in s for c in SUPERSCRIPT)]
    out.append(("unicode-superscript", len(hits),
                "house style is <sup>N</sup>; nothing enforces it",
                hits[:6]))

    # A decimal point eaten out of a measurement. No screen sees it: cspell
    # does not tokenise numbers, and the bare shape `\d \d` is dominated by
    # telephone numbers, postcodes and ISBNs. Anchoring on a following unit
    # is what makes it precise.
    pat = re.compile(r"(?<![\d.\-/])\d{1,3} \d{1,3}(?![\d])"
                     r"(?=[ ,]*(?:g\b|gm\b|gms\b|grams?\b|mm\b|%))")
    hits = [n for n, s in _prose_lines(text) if pat.search(s)]
    out.append(("dropped-decimal", len(hits),
                "no screen: cspell skips numbers, and the bare shape is "
                "mostly phone numbers", hits[:6]))

    # Emphasis over one to four characters inside running prose. The source
    # PDFs' text layers mark short runs `Times-Bold` where the ink is roman,
    # and `restore-italics` reproduces that faithfully; the emphasis marks
    # then split a year or a page range into separate tokens.
    pat = re.compile(r"(?<!\*)\*\*[^*\s][^*]{0,3}\*\*(?!\*)")
    hits = [n for n, s in _prose_lines(text)
            if not s.lstrip().startswith("#") and pat.search(s)]
    out.append(("short-bold", len(hits),
                "the text layer invents bold on short runs; "
                "restore-italics copies it", hits[:6]))

    return out


def table_rows(stem: str) -> list[dict]:
    if not TABLE.exists():
        return []
    with TABLE.open(encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh, delimiter="\t")
                if r.get("file") == stem]


def last_changed(md: Path) -> str:
    """The file's last change, as a date, preferring git over the filesystem."""
    if subprocess.run(["git", "diff", "--quiet", "--", str(md)],
                      cwd=ROOT).returncode != 0:
        return "WORKING-TREE"
    out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(md)],
                         cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip() or "?"


def run_stale(stem: str) -> list[tuple[str, int]]:
    found = []
    for name, rel in STALE_SCANS:
        script = SKILLS / rel
        if not script.exists():
            continue
        proc = subprocess.run([sys.executable, "-B", str(script), "scan", stem],
                              cwd=ROOT, capture_output=True, text=True)
        n = len([l for l in (proc.stdout + proc.stderr).splitlines()
                 if "STALE" in l])
        if n:
            found.append((name, n))
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem", help="a jons/ file stem, e.g. ONS_167")
    ap.add_argument("--test", action="store_true", help="also run `make test`")
    ap.add_argument("--quiet", action="store_true",
                    help="print only what is outstanding")
    args = ap.parse_args()

    md = ROOT / "jons" / f"{args.stem}.md"
    if not md.exists():
        print(f"lint_file: no such file: {md}", file=sys.stderr)
        return 2
    text = md.read_text(encoding="utf-8")
    rows = table_rows(args.stem)
    if not rows:
        print(f"lint_file: no rows in {TABLE.name} for {args.stem} -- "
              f"run `survey.py run {args.stem}` first", file=sys.stderr)
        return 2

    bad = []
    say = (lambda *a: None) if args.quiet else print

    changed = last_changed(md)
    say(f"{args.stem}: {len(text.splitlines())} lines, last changed {changed}")

    # 1. freshness
    if changed == "WORKING-TREE":
        bad.append("uncommitted edits -- the table cannot be fresher than the file")
        print("  FRESHNESS  outstanding: the file has uncommitted edits; "
              "re-measure after committing")
    else:
        stale = sorted(r["screen"] for r in rows
                       if r.get("measured") and r["measured"] < changed)
        if stale:
            bad.append(f"{len(stale)} row(s) measured before the last change")
            print(f"  FRESHNESS  outstanding: measured before {changed}: "
                  f"{', '.join(stale)}")
        else:
            say("  FRESHNESS  clear")

    # 2. outstanding screen rows
    work = [(r["screen"], int(r["rows"] or 0)) for r in rows
            if (r.get("rows") or "").isdigit() and int(r["rows"]) > 0]
    if work:
        bad.append(f"{len(work)} screen row(s) not at zero")
        print("  SCREENS    outstanding: "
              + ", ".join(f"{s} {n}" for s, n in sorted(work, key=lambda x: -x[1])))
        print("             name each in the pass's account, or finish it "
              "(docs/skill-list.md)")
    else:
        say("  SCREENS    clear")

    # 3. stale markers
    stale_markers = run_stale(args.stem)
    if stale_markers:
        bad.append(f"{sum(n for _, n in stale_markers)} STALE marker(s)")
        print("  MARKERS    outstanding: "
              + ", ".join(f"{s} {n} STALE" for s, n in stale_markers))
    else:
        say(f"  MARKERS    clear ({len(STALE_SCANS)} scans)")

    # 4. structure
    lint = SKILLS / "restructure-flattened-md" / "scripts" / "lint_structure.py"
    if lint.exists():
        proc = subprocess.run([sys.executable, "-B", str(lint), args.stem],
                              cwd=ROOT, capture_output=True, text=True)
        tail = [l for l in proc.stdout.splitlines() if l.startswith("--")]
        errs = [l for l in proc.stdout.splitlines() if " ERROR " in l]
        if errs:
            bad.append(f"{len(errs)} structure error(s)")
            print(f"  STRUCTURE  outstanding: {tail[-1][3:] if tail else len(errs)}")
            for l in errs[:4]:
                print(f"             {l.strip()[:110]}")
        else:
            say(f"  STRUCTURE  clear{' -- ' + tail[-1][3:] if tail else ''}")

    # 5. markers that would be printed on the published page (#503)
    render = ROOT / "tools" / "check_marker_render.py"
    if render.exists():
        proc = subprocess.run([sys.executable, "-B", str(render), args.stem,
                               "--verbose"], cwd=ROOT,
                              capture_output=True, text=True)
        hits = [l for l in proc.stdout.splitlines() if "\t" in l]
        if hits:
            bad.append(f"{len(hits)} marker(s) would render")
            print(f"  RENDER     outstanding: {len(hits)} marker(s) "
                  "kramdown would print")
            for l in hits[:4]:
                print(f"             {l.strip()[:110]}")
        else:
            say("  RENDER     clear")

    # 6. unscreened residue
    res = [(n, c, why, ex) for n, c, why, ex in residue(text) if c]
    if res:
        bad.append(f"{len(res)} unscreened residue class(es)")
        print("  RESIDUE    outstanding:")
        for name, count, why, ex in res:
            where = ", ".join(f"md {n}" for n in ex)
            print(f"             {name} {count} ({where}) -- {why}")
    else:
        say("  RESIDUE    clear")

    # 7. the suite
    if args.test:
        proc = subprocess.run(["make", "test"], cwd=ROOT,
                              capture_output=True, text=True)
        if proc.returncode:
            bad.append("make test failed")
            print("  SUITE      outstanding: make test failed")
        else:
            say("  SUITE      clear")

    if bad:
        print(f"-- {len(bad)} gate(s) outstanding: " + "; ".join(bad))
        return 1
    print(f"-- {args.stem}: every gate clear")
    return 0


if __name__ == "__main__":
    sys.exit(main())
