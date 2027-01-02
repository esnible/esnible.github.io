#!/usr/bin/env python3
"""Findings already settled: `docs/exceptions.tsv`, read by any screen.

A screen holds no state. A finding read against the page and *rejected* comes
back on the next run, and where the rejection is permanent the file's row can
never reach zero -- so the next person to work the file re-renders the page to
re-derive a verdict somebody already reached. `boundary-ok` closed that for one
screen (`detect_lost_boundaries.py`, commit 77f0e4f) with an in-file marker.
This is the other half: the verdict that is about a *class* rather than a site.

    in-file marker   one site. `glyph-ok`, `boundary-ok`, `script-ok`,
                     `head-ok`, `source-typo`. Strictly better than a row
                     here, because it cannot drift from the text it judges.
    exceptions.tsv   a class. 70 bibliography labels, 3 legends, a whole
                     section -- where a line-scoped marker would mean a
                     hundred markers recording one fact.

Where the file sits matters. The loader is generic and ships in
`.claude/skills/shared/`; the table is corpus data and lives in `docs/`,
resolved through `ROOT` exactly as `survey.py` resolves `docs/screens.tsv`.
A verdict reached by reading an ONS page is ONS knowledge, so another corpus
starts with no table at all -- which is not an error, just an empty list.

Four properties, each the answer to a way an ignore-list goes wrong:

1. **Keyed by file and screen**, so `survey.py show --file <STEM>` can answer
   "what was already settled here", which is the question a later pass cannot
   currently ask.

2. **A verdict vocabulary, not a flat ignore.** `ours` says our encoding is
   right and the other source is wrong; `unfixable` says the finding is
   correct about the page and no repair exists; `deferred` says it is blocked
   on something else. The in-file markers already distinguish `script-ok` from
   `script-guess` from `script-deferred`, and a table that collapsed all of
   that into "ignore" would be worse than the markers it supplements.

3. **A row matching nothing reports STALE.** Lines and tokens move under later
   passes, and a silently orphaned row is an exception granted to text that no
   longer exists. Only rows naming one file are checked: a `*` row is expected
   to match nothing on most files.

4. **The count stays as measured.** `settle()` hands back both lists and the
   caller prints `17 (3 excepted)` rather than `14`. An exceptions file that
   lowered the number would buy a clean exit by hiding the evidence, which is
   the one failure mode this must not have -- `detect_confused_glyphs.py`
   makes the case: "a clean exit means something".

## The table

Tab-separated, `#` comments, six columns:

    file     the stem the verdict was reached on, or `*` for every file
    screen   the `screens.tsv` screen name -- `words`, `headings`, `variants`
    scope    `file`, or `page:N` for a verdict that holds on one page only
             (0-based, the number an in-file `page=` marker carries)
    pattern  what the finding has to look like. A literal is matched as a
             substring; `a|b|c` is an alternation of literals, each matched
             the same way; `re:` makes the rest a regular expression, which is
             `traces.tsv`'s own convention for the same column
    verdict  `ours`, `unfixable` or `deferred`
    note     why, with the measurement and a commit or issue to chase

Extend the table as verdicts are reached -- no code change is needed. There is
deliberately no way to except a whole screen on a file: a row has to say what
it is excusing, because the next person reads the pattern to decide whether the
verdict still applies.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TABLE = ROOT / "docs" / "exceptions.tsv"
FIELDS = ("file", "screen", "scope", "pattern", "verdict", "note")
VERDICTS = ("ours", "unfixable", "deferred")


class Row:
    """One exception, with its pattern compiled once."""

    __slots__ = ("file", "screen", "scope", "pattern", "verdict", "note",
                 "where", "_tests")

    def __init__(self, raw, where):
        for f in FIELDS:
            setattr(self, f, (raw.get(f) or "").strip())
        # `path:line` of the row itself, so a STALE report names something
        # that can be opened. The real file line, not the index among the
        # non-comment rows -- this table's header is thirty lines of prose.
        self.where = where
        if self.pattern.startswith("re:"):
            try:
                self._tests = (re.compile(self.pattern[3:]).search,)
            except re.error as exc:
                raise ValueError(
                    f"{where} has a pattern that is not a regular "
                    f"expression: {self.pattern!r} ({exc})") from None
        else:
            # An alternation of literals, each a substring test. Case matters:
            # these patterns name OCR garble, where case is evidence. Use
            # `re:(?i)...` where it genuinely does not.
            self._tests = tuple(
                (lambda lit: lambda s: lit in s)(lit)
                for lit in self.pattern.split("|") if lit)

    def page(self):
        """The page this row is scoped to, or None for the whole file."""
        if self.scope.startswith("page:"):
            return int(self.scope[5:])
        return None

    def validate(self):
        """Raise on a row that would otherwise fail obscurely at match time.

        A screen's job is to report findings, not to decode a bad table, so
        every way this file can be wrong is caught here and named with the
        line it is on.
        """
        if self.verdict not in VERDICTS:
            raise ValueError(f"{self.where} has verdict {self.verdict!r}; "
                             f"expected one of {', '.join(VERDICTS)}")
        if not self.pattern:
            raise ValueError(
                f"{self.where} has an empty pattern. There is deliberately no "
                f"way to except a whole screen on a file: a row has to say "
                f"what it is excusing.")
        if self.scope != "file" and not self.scope.startswith("page:"):
            raise ValueError(f"{self.where} has scope {self.scope!r}; "
                             f"expected 'file' or 'page:N'")
        try:
            self.page()
        except ValueError:
            raise ValueError(f"{self.where} has scope {self.scope!r}; "
                             f"the N in 'page:N' must be a number") from None
        if not self.note.strip():
            raise ValueError(
                f"{self.where} has no note. A row with no evidence in it is "
                f"an exception nobody can re-check.")

    def matches(self, subject, page=None):
        if self.page() is not None and self.page() != page:
            return False
        return any(test(subject) for test in self._tests)

    def __str__(self):
        return (f"{self.file} {self.screen} {self.scope} "
                f"{self.pattern} [{self.verdict}]")


def _rows(table):
    """Every row of a table, validated, each knowing its own file line."""
    if not table.exists():
        return []
    kept = []
    with table.open(encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if line.lstrip().startswith("#") or not line.strip():
                continue
            kept.append((n, line))
    out = []
    for (n, _), raw in zip(kept, csv.DictReader(
            [l for _, l in kept], FIELDS, delimiter="\t")):
        row = Row(raw, f"{table.name}:{n}")
        if not row.file or not row.screen:
            continue
        row.validate()
        out.append(row)
    return out


def load(screen, stem=None, table=None):
    """Rows for one screen, narrowed to one file. Absent table => no rows.

    A `*` row is returned for every file. Rows are validated as they are read,
    because a typo in `verdict` would otherwise silently become an exception
    nobody can grep for.

    `table` is resolved here and not in the signature, so that a test can
    point `TABLE` at a fixture and have every caller follow -- including the
    screens that call `settle` without naming a table, which is all of them.
    A default bound at `def` time could not be redirected at all.
    """
    return [r for r in _rows(TABLE if table is None else table)
            if r.screen == screen
            and (stem is None or r.file in ("*", stem))]


def settle(findings, subject, screen, stem, page=None, table=None):
    """Split `findings` into (outstanding, excepted, stale).

    `subject(f)` is the text the row's pattern is matched against -- the
    disagreeing word, the head the scan prints, the variant spelling. `page(f)`
    is called only where a row is page-scoped, so a screen that never opens the
    PDF can leave it out.

    Nothing is dropped: the caller reports both lists, which is property 4.
    """
    rows = load(screen, stem, table)
    if not rows:
        return list(findings), [], []
    outstanding, excepted, used = [], [], set()
    for f in findings:
        pno = page(f) if page is not None else None
        hit = next((r for r in rows if r.matches(subject(f), pno)), None)
        if hit is None:
            outstanding.append(f)
        else:
            used.add(id(hit))
            excepted.append((f, hit))
    # A `*` row is meant to match nothing on most files, so it is never stale.
    stale = [r for r in rows
             if id(r) not in used and r.file != "*"]
    return outstanding, excepted, stale


def report_stale(stale, out=None):
    """Print the STALE lines. Returns how many there were.

    Printed in every mode, including a mutating one, because this is the one
    failure the mechanism can have: the text the row excused is no longer
    there, so the verdict is protecting nothing and wants re-reading.

    To **stderr**, because a screen's `rows` output is read by machine:
    `survey.py` counts every non-`#` line of it as a finding needing a page
    crop, and `crop_sheets.py` would try to crop one. A human sees it either
    way; the worklist stays a worklist.
    """
    import sys
    out = out or sys.stderr
    for r in stale:
        print(f"  STALE   exception {r.where} matches no finding: {r}",
              file=out)
    return len(stale)


def summary(excepted):
    """` [3 excepted: unfixable 3]`, or the empty string. For a report tail."""
    if not excepted:
        return ""
    counts = {}
    for _f, row in excepted:
        counts[row.verdict] = counts.get(row.verdict, 0) + 1
    tail = " ".join(f"{v} {counts[v]}" for v in VERDICTS if v in counts)
    return f"  [{len(excepted)} excepted: {tail}]"


def main():
    """`exceptions.py [SCREEN [STEM]]` -- show what the table holds."""
    import sys
    screen = sys.argv[1] if len(sys.argv) > 1 else None
    stem = sys.argv[2] if len(sys.argv) > 2 else None
    if not TABLE.exists():
        print(f"no exceptions table at {TABLE}")
        return 0
    screens = ([screen] if screen else
               sorted({r.screen for r in _rows(TABLE)}))
    for s in screens:
        for r in load(s, stem):
            print(f"{r.where}  {r}\n    {r.note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
