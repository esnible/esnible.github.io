#!/usr/bin/env python3
"""Which Markdown file a screen's argument names, so a `fix` can be rehearsed.

**Nine** scripts write a `jons/` Markdown file, and they resolved which file
two different ways. #279 names five of them and three as broken; the census was
short. Grepping every `write_text` in `.claude/skills/`:

    already rehearsable          clean-ocr-formatting/detect_severed_paragraphs
                                 clean-ocr-formatting/merge_emphasis_runs
                                 fix-ocr/punct_candidates  (takes a path outright)

    rebuilt the path from        restore-headings/detect_headings          #279
    `__file__`, so a `fix`       restore-headings/detect_section_heads     #279
    rehearsed on a copy          restore-italics/detect_italics            #279
    wrote the repo instead       clean-ocr-formatting/detect_lost_boundaries
                                 fix-ocr/detect_presentation_forms
                                 shared/page_markers

The first three honoured an explicit path and fell back to `jons/<stem>.md`
*relative to the current directory*. The other six built `MD_DIR` from
`__file__` and read the argument as a bare stem and nothing else.

The second shape cannot be rehearsed. `cp jons/ONS_171.md /tmp/t/jons/ && cd
/tmp/t && detect_headings.py fix ONS_171` reported `wrote
/Users/.../esnible.github.io/jons/ONS_171.md` -- it rewrote the real file from
a scratch directory, and on that file `fix` left 14 of the ruler-list labels
with unbalanced emphasis. `restore-headings/SKILL.md` is emphatic that `fix`
must not be trusted unread and offers `scan` as the defence, but `scan` prints
verdicts, not a diff, and those verdicts said nothing about the emphasis.
Rehearsal is the missing half of that defence, and three of the five scripts
could not offer one.

So the rule lives here, once, and all six adopt it:

* an explicit path is honoured, whatever it points at;
* a bare stem becomes `jons/<stem>.md` **relative to the current directory**,
  which is what makes `cp` + run + `diff` work;
* `--all` enumerates that same directory, because `fix --all` is the most
  dangerous of these commands and so is the one that most needs rehearsing.

`detect_tables.py` (#342) is a tenth adopter that writes nothing: `screen` only
reads, but its check is "edit the anchor, re-run, the finding should flip", so
it has to see the copy for that check to mean anything. The rule belongs to
any screen whose documented loop edits the Markdown, not only to the ones that
edit it for you.

`PDF_DIR` is deliberately left anchored to the script. The archive genuinely is
a fixed external location, `ONS_ARCHIVE_DIR` already overrides it, and a
rehearsal wants the real scans read against a copy of the Markdown. Only the
Markdown side moves.

The three that were already right are left alone. `punct_candidates.py` takes
a path and needs nothing; the `clean-ocr-formatting` pair keep their own
four-line `resolve()`, since neither has a `shared/` import today and the point
of the issue was the scripts that behaved differently, not the duplication.
Their version is this one, test for test, which is why it could be lifted here
unchanged.

`page_markers.py` is also the one script that already had what #279 asked for
as the better fix: its `apply` is a dry run unless given `--write`. Worth
copying into the other five.
"""
from pathlib import Path

JONS = "jons"


def md_dir():
    """The `jons/` directory to work in: cwd-relative, so a copy can be used."""
    return Path(JONS)


def resolve(arg):
    """The Markdown file `arg` names -- an explicit path, or `jons/<stem>.md`.

    The condition is the one `detect_severed_paragraphs.py` and
    `merge_emphasis_runs.py` have had all along, kept test-for-test so that all
    five `fix` commands answer to the same argument:

    * a path that exists is taken as given, in the current directory or
      anywhere else;
    * so is anything holding a `/`, or ending `.md`, even when it does not
      exist -- the caller clearly meant a path, and a missing one should be
      reported as the path they wrote rather than silently become a stem;
    * everything else is a stem.

    The returned path may not exist. Callers report that themselves, naming the
    path, which is what made #279 visible in the first place.
    """
    path = Path(arg)
    if not path.exists() and "/" not in str(arg) and not str(arg).endswith(".md"):
        path = md_dir() / f"{arg}.md"
    return path
