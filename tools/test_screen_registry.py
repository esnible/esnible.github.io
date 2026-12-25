#!/usr/bin/env python3
"""Checks that every screen in the skills has a row, or says why not (#476).

`docs/skill-list.md` says it twice -- "a screen nobody has a row for is a
screen nobody runs" -- once about `sections` and once about `marker-pages`,
both of which were written, used, and counted nowhere until somebody noticed.
It was then true a third time, of six more scripts at once. Three strikes is a
test, not a sentence in a document, which is what this file is.

The population is every `detect_*.py` under a skill's `scripts/` directory and
under `shared/`. Each one has to be in `survey.SCREENS` or in
`survey.UNREGISTERED` with a reason. Nothing heuristic decides which: the first
is a worklist, the second is a claim that there is no worklist here, and a
script in neither is the defect this test exists to name.

Three smaller things go with it, each a way a row can exist and measure
nothing:

* a path in `SCREENS` that is no longer on disk. `run_screen` would report
  that as "not measured" per file, which is survivable but silent -- the row
  keeps its old count and old date, and the table looks merely stale.
* a subcommand `SCREENS` names that the script does not know. Same symptom.
  Checked by looking for the word as a string literal in the source, which is
  as far as a static check can honestly go; it catches a rename and a typo,
  not a subcommand that parses and does something else.
* a path in both registries at once, which is what a half-finished
  registration looks like: the screen gets a row and keeps the note saying it
  deliberately has none.

Hermetic: it reads the skills' source and runs nothing.

    python3 tools/test_screen_registry.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude/skills"
sys.path.insert(0, str(SKILLS / "shared"))

import survey                                  # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def screen_scripts():
    """Every `detect_*.py` a skill ships, repo-relative to `.claude/skills/`."""
    found = set()
    for path in sorted(SKILLS.glob("*/scripts/detect_*.py")):
        found.add(path.relative_to(SKILLS).as_posix())
    for path in sorted(SKILLS.glob("shared/detect_*.py")):
        found.add(path.relative_to(SKILLS).as_posix())
    return found


def registered():
    return {cmd[0] for spec in survey.SCREENS.values() for cmd in spec.values()}


def check_population():
    print("every screen-shaped script is registered or exempted")
    missing = sorted(screen_scripts() - registered() - set(survey.UNREGISTERED))
    # The message a failure prints is the whole value of this check, so it says
    # what to do rather than only what is wrong.
    if missing:
        print("        a screen with no row and no reason. Give it a row in "
              "survey.py's SCREENS, or an entry in UNREGISTERED saying what "
              "it has instead of a worklist.")
    ck("no detect_*.py is in neither registry", missing, [])
    # An exemption for a script that is not there any more is a note about
    # nothing, and it would hide the next screen to take that path.
    ck("every exemption names a script that exists",
       sorted(n for n in survey.UNREGISTERED
              if not (SKILLS / n).is_file()), [])
    ck("no script is registered and exempted at once",
       sorted(registered() & set(survey.UNREGISTERED)), [])
    ck("every exemption gives a reason",
       sorted(n for n, why in survey.UNREGISTERED.items()
              if not (why or "").strip()), [])


def check_commands():
    print("every registered command can be run")
    ck("every path in SCREENS is on disk",
       sorted({cmd[0] for spec in survey.SCREENS.values()
               for cmd in spec.values()
               if not (SKILLS / cmd[0]).is_file()}), [])
    unknown = []
    for name, spec in survey.SCREENS.items():
        for kind, cmd in spec.items():
            path = SKILLS / cmd[0]
            if not path.is_file():
                continue
            src = path.read_text(encoding="utf-8", errors="replace")
            if f'"{cmd[1]}"' not in src and f"'{cmd[1]}'" not in src:
                unknown.append(f"{name}.{kind} -> {cmd[0]} {cmd[1]}")
    ck("every subcommand appears in its script", sorted(unknown), [])
    # `run_screen` reads exactly these three positions: script, subcommand, and
    # `@md` or `@stem` for what the file argument looks like. A fourth spelling
    # would be passed to the screen as the file.
    ck("every command says how the file is named",
       sorted({cmd[2] for spec in survey.SCREENS.values()
               for cmd in spec.values()} - {"@md", "@stem"}), [])


def main():
    check_population()
    print()
    check_commands()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
