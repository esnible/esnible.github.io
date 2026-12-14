#!/usr/bin/env python3
"""Checks that a `<sup>N</sup>` footnote entry is a boundary, not a cut (#346).

`detect_severed_paragraphs.py`'s `is_entry_boundary` suppresses a continuation
that opens a footnote entry, because collapsing the blank line there would run
body prose into the apparatus. It read the bare numbered note (`8 For
illustrations`, `52Album 1976`) and the marker glyphs pdfmd invents (`"^`, `©`)
-- but not `<sup>N</sup>`, which is the form this repo mandates for exactly
that content (`fix-ocr/references/suspect-symbols.md`). So repairing a garbled
marker to house style blinded the suppression written for markers.

The harm is not a stray report. Such a junction fires the function-word tail
rule, `tail` is in `DEFAULT_FIX_RULES` because it is ~97% precise, and so a
plain `fix` collapsed the junction with no prompt and no refusal -- which is
the third check here, and the reason this wants a test rather than an eye.

Both directions are pinned: a `<sup>N</sup>` continuation is suppressed, and
the things that must keep firing still fire -- a lower-case continuation, and
a numeric continuation that is not a note at all (`100 pieces of ...`, with or
without the tags), which is what `NOTE_NUM_RE`'s capital test is for.

The script is self-contained -- `re`, `sys`, `pathlib`, no shared import and no
`__file__` path rebuilding -- and `resolve` honours an explicit path, so a
temporary directory and a few hand-written Markdown blocks are the whole
fixture. No `jons/`, no PDF, no second encoding:

    python3 tools/test_sup_note_boundary.py
"""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/clean-ocr-formatting/scripts"))

import detect_severed_paragraphs as sev            # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


# A body line cut at the column break, ending on the function word that proves
# it -- the shape of all twelve junctions in the corpus, and of the issue's two.
CUT = ("The anonymous coinage appears from time to time at the three mints of "
       "Kabul, Herat and Qandahar, and")

# The continuations, in the four spellings the corpus holds: the capital hard
# against the tag, past a space, past one `*` and past two.
NOTE = "<sup>213</sup>All the writers who touch on the subject repeat it."
NOTE_SPACED = "<sup>260</sup> Obverse figure similar, holding a cross."
NOTE_EMPH = "<sup>9</sup>*Ghaznayn* was the 19th century spelling of the city."
NOTE_BOLD = "<sup>1</sup>**Acknowledgments:** First of all I should thank the"

# What must keep firing. The lower-case continuation needs a line above that
# ends mid-clause without a function-word tail, or the tail rule claims it
# first and the check stops testing what it names.
CUT_PLAIN = "The engraver who cut the dies for this issue worked at Kabul"
LOWER = "facture of the dies was local, and crude by Herat's standards."
# A number continuing the sentence above rather than opening a note. The tags
# are the point of the second: `<sup>100</sup> pieces` is a note number by
# every test but the capital, which is the one test that knows better.
NUMERIC = '100 pieces of "Borneo iron bullet money" went to the museum.'
NUMERIC_SUP = '<sup>100</sup> pieces of "Borneo iron bullet money" went south.'


def write(tmp, *blocks):
    """One Markdown file, one block to a paragraph, in a temporary directory."""
    path = tmp / "T.md"
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return path


def labels(path, loose=False):
    return [(n, lab, sev.sub_rule(lab, msg))
            for n, _, lab, msg in sev.scan(path, loose=loose)]


def main():
    print("a <sup>N</sup> continuation is an entry boundary")
    for name, nxt in (("capital hard against the tag", NOTE),
                      ("a space before the capital", NOTE_SPACED),
                      ("an emphasised opening", NOTE_EMPH),
                      ("a bold run-in label", NOTE_BOLD)):
        ck(f"suppressed: {name}", sev.is_entry_boundary(CUT, nxt), True)
    # The same tag mid-line is a body reference marker, not an entry opening.
    ck("a marker inside the line does not open a note",
       sev.is_entry_boundary(CUT, "the agreement<sup>6</sup> And then he left"),
       False)
    # `NOTE_NUM_RE` stops at three digits because a four-digit number is a
    # year, not a note; the new branch is held to the same bound.
    ck("a four-digit number is not a note number",
       sev.is_entry_boundary(CUT, "<sup>2134</sup>All the writers repeat it"),
       False)

    print("\nthe tail rule no longer fires at such a junction")
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        ck("nothing is reported", labels(write(tmp, CUT, NOTE)), [])
        # `--loose` adds rules, it must not add this one back.
        ck("nothing under --loose either",
           labels(write(tmp, CUT, NOTE), loose=True), [])

        print("\nfix leaves the junction alone")
        # The defect that cost something: `tail` is in `DEFAULT_FIX_RULES`, so
        # before the fix `fix` collapsed this blank line unasked and glued the
        # body prose onto the footnote entry.
        path = write(tmp, CUT, NOTE)
        before = path.read_text(encoding="utf-8")
        rc = sev.fix(path)
        ck("nothing collapsed", path.read_text(encoding="utf-8"), before)
        ck("and nothing refused either", rc, 0)

        print("\nwhat must keep firing still fires")
        ck("a lower-case continuation",
           labels(write(tmp, CUT_PLAIN, LOWER)),
           [(2, "severed", "lower")])
        ck("a numeric continuation that is not a note",
           labels(write(tmp, CUT, NUMERIC)),
           [(2, "severed", "tail")])
        ck("a numeric continuation wearing the tags",
           labels(write(tmp, CUT, NUMERIC_SUP)),
           [(2, "severed", "tail")])

        print("\nthe suppression takes the margin rule with it")
        # `is_entry_boundary` is tested at the top of the loop, before every
        # rule, so a suppressed junction is not re-reported under another
        # label -- including `margin-cut`, which proves the cut from the shape
        # of the page rather than from the words and would otherwise still see
        # it. That is deliberate: the existing branches suppress everything at
        # their junction too. It does mean the real damage at these sites --
        # a body line truncated at the column break -- goes unreported by this
        # screen, so it is pinned here rather than left to be rediscovered.
        filler = ["The column here is sixty characters wide and no wider yes"] * 12
        margin_cut = "The sardars at Kabul summoned help from the Peshawar"
        plain = "Durrani forces moved on the city before the winter closed."
        note = "<sup>19</sup>The precise date does not seem to be recorded."

        def at_junction(nxt):
            path = write(tmp, *(filler[:6] + [margin_cut, nxt] + filler[6:]))
            return [(lab, sub) for n, lab, sub in labels(path) if n == 14]

        ck("the margin rule reports the junction on its own",
           at_junction(plain), [("margin-cut", "margin-cut")])
        ck("and reports nothing once the note is recognised",
           at_junction(note), [])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
