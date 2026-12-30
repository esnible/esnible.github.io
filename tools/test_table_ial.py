#!/usr/bin/env python3
"""Checks that `lint_structure` lets a kramdown attribute list touch a table.

The "pipe table touches a non-blank line" rule is right about prose and a
comment: kramdown ends the table there and the block renders as pipes. It was
wrong about one line, kramdown's own attribute list (`{: .figure-table}`),
which attaches to the block directly above it and would attach to nothing
with a blank line between -- so the rule demanded the one edit that breaks
what it is written as.

The pair matters more than either half: a narrowing that stops the real
finding firing is the failure this guards against, so the prose case is
checked alongside.

Hermetic -- `lint_structure.lint` over a temporary file; no PDF, no corpus:

    python3 tools/test_table_ial.py
"""

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/restructure-flattened-md/scripts"))

import lint_structure as LS                      # noqa: E402

FAILED = []

TABLE = "| | |\n|---|---|\n| ![a](/x.jpg) | 1, sun |"


def ck(label, got, want):
    if got == want:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label}: got {got!r}, want {want!r}")
        FAILED.append(label)


def main():
    print("lint_structure: an attribute list may touch a table")
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "fixture.md"

        path.write_text(f"Prose.\n\n{TABLE}\n{{: .figure-table}}\n\nMore.\n",
                        encoding="utf-8")
        findings, _s, _f = LS.lint(path)
        ck("an IAL under a table is not a finding",
           [m for _n, _s2, m in findings if "pipe table touches" in m], [])

        # The rule still has to fire where kramdown really does end the table.
        path.write_text(f"Prose.\n\n{TABLE}\nglued paragraph\n\nMore.\n",
                        encoding="utf-8")
        findings, _s, _f = LS.lint(path)
        ck("a paragraph under a table still is",
           len([m for _n, _s2, m in findings if "pipe table touches" in m]), 1)

        # An IAL belongs to the block above it. Standing alone after a blank
        # line it attaches to nothing, and the rule is not what reports that,
        # so the exception must not be keyed on the line's shape alone.
        path.write_text(f"Prose.\n\n{TABLE}\n\n{{: .figure-table}}\n",
                        encoding="utf-8")
        findings, _s, _f = LS.lint(path)
        ck("a detached IAL is not silently blessed as adjacency",
           [m for _n, _s2, m in findings if "pipe table touches" in m], [])

    print("\nall checks passed" if not FAILED
          else f"\n{len(FAILED)} check(s) FAILED")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
