#!/usr/bin/env python3
"""Every verdict marker in the corpus is one the vocabulary page lists (#445).

`docs/ocr-conventions.md` grew a `## The marker vocabulary` table because the
rules were scattered across prose files and none of them carried all the
markers. A table is only worth writing if it cannot quietly fall behind the
corpus, so this is the half that keeps it honest.

The failure it exists to catch is the one #445 is about and that `list-ok` is
the wild instance of: **a marker in a spelling nothing reads is silently
inert.** Not rejected, not warned about, not logged. ONS_162 carries a
`list-ok` holding a full page read -- five footnotes split against the printed
list, three terminal periods restored, a source typo identified by name -- and
no script in this repository has ever matched that spelling, so none of it has
ever retired anything. Nobody noticed because nothing was looking.

What is checked:

* every verdict-shaped marker spelling in `jons/` is a row of the table, or is
  in `LEGACY` below with a reason and a replacement;
* every row of the table names a marker that at least one script reads, so a
  row cannot document a spelling nothing honours;
* `LEGACY` and the table do not overlap, which is what a half-finished
  migration looks like;
* the closed `classes=` list in `shared/line_verdicts.py` is the one the page
  prints, so the two cannot drift.

**Verdict-shaped** is a suffix test, not a list: a marker whose first word
ends in `-ok`, `-deferred`, `-unchecked`, `-guess`, `-removed`, `-typo` or
`-start`. That is how a new spelling is caught without anybody remembering to
add it here -- the point of the whole exercise. A prose comment (`<!-- the
plate is reproduced at half size -->`) does not match and is none of this
test's business.

Reads the corpus and the docs; opens no PDF and runs no screen:

    python3 tools/test_marker_vocabulary.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude/skills"
PAGE = ROOT / "docs/ocr-conventions.md"
sys.path.insert(0, str(SKILLS / "shared"))

import line_verdicts as LV                      # noqa: E402

FAILED = []

# A spelling that is in the corpus, is read by nothing, and is staying.
#
# An entry here is a claim that the marker is known-inert and that its text is
# worth more than the spelling costs -- not that nobody has got round to it.
# Each says what to write instead, because the next person to want that
# verdict needs the answer and not the history.
# name -> (why it is legacy and what to write instead, how many instances the
# corpus may still hold). The cap is a ratchet, not a budget: it is today's
# count, and the only edit it permits is downwards. Presence alone was the
# test until a pass writing ONS_165 added two fresh `list-ok` markers and the
# suite passed them, because LEGACY tolerated the spelling and nothing counted
# it -- so two page reads went into markers no script matches, which is the
# exact defect this file was written to catch, committed by the file's own
# reader. A legacy spelling is one to stop writing; this is what makes that
# enforceable.
LEGACY = {
    "list-ok": ("written before any line-scoped verdict existed, and read by "
                "nothing. The instances left carry page reads worth keeping, "
                "so they stay until somebody migrates them. "
                "Write `line-ok classes=lists`.", 7),
}

VERDICT_SUFFIXES = ("-ok", "-deferred", "-unchecked", "-guess", "-removed",
                    "-typo", "-start")
MARKER_RE = re.compile(r"<!--\s*([a-z][a-z0-9-]*)")
# A row of the vocabulary table: `| \`name\` | claims | ... |`
ROW_RE = re.compile(r"^\|\s*`([a-z][a-z0-9-]*)`\s*\|")


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def verdict_shaped(name):
    return any(name.endswith(s) for s in VERDICT_SUFFIXES)


def in_corpus():
    """Every verdict-shaped marker spelling written in `jons/`."""
    found = set()
    for path in sorted((ROOT / "jons").glob("*.md")):
        for m in MARKER_RE.finditer(path.read_text(encoding="utf-8")):
            if verdict_shaped(m.group(1)):
                found.add(m.group(1))
    return found


def legacy_counts():
    """How many times each LEGACY spelling is written in `jons/`."""
    counts = {name: 0 for name in LEGACY}
    for path in sorted((ROOT / "jons").glob("*.md")):
        for m in MARKER_RE.finditer(path.read_text(encoding="utf-8")):
            if m.group(1) in counts:
                counts[m.group(1)] += 1
    return counts


def documented():
    """The markers the vocabulary table lists, in the order it lists them."""
    text = PAGE.read_text(encoding="utf-8")
    start = text.find("## The marker vocabulary")
    if start < 0:
        return []
    # The table is the first one in the section; the section ends at the next
    # `## `, and the rows in between are what counts.
    end = text.find("\n## ", start + 1)
    body = text[start:end if end > 0 else len(text)]
    return [m.group(1) for m in (ROW_RE.match(ln) for ln in body.splitlines())
            if m]


def read_by():
    """marker -> the scripts whose source names it, under `.claude/skills`."""
    out = {}
    for path in sorted(SKILLS.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        src = path.read_text(encoding="utf-8", errors="replace")
        for name in set(documented()) | set(LEGACY):
            if name in src:
                out.setdefault(name, set()).add(path.name)
    return out


def main():
    table = documented()
    corpus = in_corpus()
    readers = read_by()

    print("the table exists and is parseable")
    ck("the vocabulary section has rows", bool(table), True)
    ck("and names each marker once", len(table), len(set(table)))

    print("\nevery marker in the corpus is documented or declared legacy")
    missing = sorted(corpus - set(table) - set(LEGACY))
    if missing:
        print("        a verdict-shaped marker nothing documents. Give it a "
              "row in docs/ocr-conventions.md's marker vocabulary, or an "
              "entry in this file's LEGACY saying what to write instead.")
    ck("no undocumented verdict spelling", missing, [])
    ck("legacy and the table do not overlap",
       sorted(set(table) & set(LEGACY)), [])
    # A legacy entry for a spelling nobody wrote is a note about nothing, and
    # it would hide the next marker to take that name.
    ck("every legacy entry is actually in the corpus",
       sorted(set(LEGACY) - corpus), [])
    ck("every legacy entry says what to write instead",
       sorted(n for n, (why, _) in LEGACY.items() if "Write `" not in why), [])
    # The ratchet. A legacy spelling may be migrated away but never written
    # afresh, and a cap that has fallen is a cap to lower here.
    counts = legacy_counts()
    over = sorted(f"{n} {counts[n]} > {cap}"
                  for n, (_, cap) in LEGACY.items() if counts[n] > cap)
    if over:
        print("        a legacy spelling gained instances. Nothing reads it: "
              "write the replacement its LEGACY entry names instead.")
    ck("no legacy spelling gained instances", over, [])
    slack = sorted(f"{n} {counts[n]} < {cap}"
                   for n, (_, cap) in LEGACY.items() if counts[n] < cap)
    if slack:
        print("        lower the cap in LEGACY to match: " + ", ".join(slack))
    ck("every legacy cap is tight", slack, [])

    print("\nevery documented marker is read by something")
    # The defect in reverse: a row that documents a spelling no script matches
    # would send a reader off to write another `list-ok`.
    unread = sorted(n for n in table if n not in readers)
    ck("no row documents a spelling nothing reads", unread, [])
    # And the legacy ones are legacy precisely because nothing reads them.
    ck("a legacy spelling is read by nothing",
       sorted(n for n in LEGACY if n in readers), [])

    print("\nthe page and the code agree about the closed class list")
    page = PAGE.read_text(encoding="utf-8")
    ck("every class in the code is named on the page",
       sorted(c for c in LV.CLASSES if f"`{c}`" not in page), [])

    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
