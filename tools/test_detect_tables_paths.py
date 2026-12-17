#!/usr/bin/env python3
"""Checks that `detect_tables.py` screens the file its argument names (#342).

`detect_tables.py` is a read-only screen, which is why it was left out of the
#279 census of `fix` commands: it writes no Markdown. But its documented loop
is "insert the table at the anchor, re-run `screen`, the finding should flip to
PRESENT", and that loop has to run against the edited copy, not the repo's
file. It rebuilt `jons/` from `__file__` and treated every argument as a bare
stem, so a rehearsal in `/tmp` reported the verdict for a file the caller had
not touched -- a quiet wrong answer, the same class #279 was filed for.

`paths(arg)` now takes its Markdown from `mdpath.resolve` and finds the PDF by
that file's stem. These checks pin the two halves separately, and pin that the
screen reads what `paths` returns rather than a module-level directory.

No PDF is opened; the archive is a temporary directory and the Markdown
fixtures are string literals:

    python3 tools/test_detect_tables_paths.py
"""
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/detect-missing-tables/scripts"))

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        archive, run = tmp / "archive", tmp / "run"
        (run / "jons").mkdir(parents=True)
        archive.mkdir()
        (run / "jons" / "ONS_176.md").write_text("the rehearsal copy\n")

        # `PDF_DIR` is read at import, so the environment has to be set first.
        os.environ["ONS_ARCHIVE_DIR"] = str(archive)
        os.chdir(run)
        try:
            import detect_tables as dt
        except (ImportError, SystemExit) as exc:      # PyMuPDF or numpy absent
            print(f"SKIP  detect_tables.py cannot import here: {exc}")
            return 0

        # --- a bare stem is read against the current directory -------------
        ck("a stem finds the copy's Markdown, not the repo's",
           dt.paths("ONS_176"), (archive / "ONS_176.pdf",
                                 pathlib.Path("jons/ONS_176.md")))
        ck("and it is the copy that exists", pathlib.Path(dt.paths("ONS_176")[1]).exists(), True)

        # --- an explicit path is honoured ----------------------------------
        explicit = run / "jons" / "ONS_176.md"
        ck("an absolute path is taken as given",
           dt.paths(str(explicit)), (archive / "ONS_176.pdf", explicit))
        ck("a relative path with a slash is honoured too",
           dt.paths("jons/ONS_176.md"), (archive / "ONS_176.pdf",
                                         pathlib.Path("jons/ONS_176.md")))
        ck("a missing path is reported as the path, not turned into a stem",
           dt.paths("elsewhere/ONS_176.md")[1],
           pathlib.Path("elsewhere/ONS_176.md"))

        # --- the PDF rides on the Markdown file's stem ---------------------
        ck("a copy under another name looks for that name's PDF",
           dt.paths("/tmp/scratch/copy.md")[0], archive / "copy.pdf")
        ck("and the archive stays anchored where the environment says",
           dt.PDF_DIR, archive)

        # --- nothing rebuilds `jons/` from `__file__` any more -------------
        ck("the module has no module-level MD_DIR",
           [n for n in vars(dt) if n == "MD_DIR"], [])
        src = (ROOT / ".claude/skills/detect-missing-tables/scripts/"
               "detect_tables.py").read_text()
        ck("no line rebuilds a jons/ path from __file__",
           [ln.strip() for ln in src.splitlines()
            if "__file__" in ln and "jons" in ln], [])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
