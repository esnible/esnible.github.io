#!/usr/bin/env python3
"""Checks the self-check that proves a tile holds the word it is labelled with.

#448: `garble_tiles.py sheets` put most of a file's crops a printed line below
their word, and nothing in its own output said so. A crop that lands on *some*
other word still looks legible, so readers answered off the sheet and returned
confident verdicts about words they had never seen. Measured against an OCR
oracle, 401 of ONS_163's 517 placeable tiles were on the wrong line, and 62,
31 and 55 of ONS_175's, ONS_176's and ONS_178's.

So each cut tile is now read back by tesseract and matched against the layer's
reading of the printed line it should be sitting on. The parts tested here are
the pure ones -- the scoring and the run's verdict -- so this needs no PDF, no
scan and no tesseract:

    python3 tools/test_garble_tiles_verify.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))
sys.path.insert(0, str(ROOT / ".claude/skills/fix-ocr/scripts"))

import garble_tiles as gt                          # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


LINE = "occurs as such on several copper issues from Ujjain Jawad"


def main():
    # --- holds(): a reading of the pixels against a reading of the layer ---
    #
    # The strips here are what tesseract actually returned for ONS_163 p22,
    # where the layer reads one line and the ink holds another.
    ck("a scan read at its own pixels still matches its line",
       gt.holds("occurs aS sucn on Several copper issues from Uyjain. Jawad.",
                LINE) > gt.VERIFY_HIT, True)
    ck("the line below does not",
       gt.holds("Gwallor Fort and LaSnkar mints. It 1S alSO Seen on the rupee",
                LINE) < gt.VERIFY_HIT, True)
    ck("an empty reading scores zero rather than passing",
       gt.holds("", LINE), 0.0)
    ck("a line with too few letters is no evidence either way",
       gt.holds("anything", "a b"), None)
    ck("and neither is one that is all punctuation",
       gt.holds("anything", "-- , ."), None)
    ck("a reading matches itself",
       gt.holds(LINE, LINE), 1.0)
    ck("case and punctuation are not part of the comparison",
       gt.holds(LINE.upper() + " ...", LINE), 1.0)

    # The threshold a move must clear is stricter than the one a pass must,
    # because moving a correctly placed crop is the worse mistake.
    ck("a move is held to a higher bar than a pass",
       gt.VERIFY_MOVE > gt.VERIFY_HIT, True)
    ck("and must beat where the crop already was",
       gt.VERIFY_EDGE > 0, True)

    # --- placement_verdict(): when a sheet may not be written --------------
    lines, code = gt.placement_verdict({"ok": 486, "moved": 1, "unverified": 27})
    ck("a sound run is reported and allowed", code, 0)
    ck("and its report names every bucket",
       all(w in lines[0] for w in ("486", "1", "27")), True)

    lines, code = gt.placement_verdict({"ok": 116, "moved": 401})
    ck("a run that had to move most of its tiles is refused",
       code, gt.EXIT_MISPLACED)
    ck("and says why, with the count",
       "401 of 517" in lines[-1], True)

    ck("a run with nothing in it is not refused",
       gt.placement_verdict({})[1], 0)
    ck("nor one the check could not judge at all",
       gt.placement_verdict({"unchecked": 50})[1], 0)
    ck("nor one where everything was merely unproved",
       gt.placement_verdict({"unverified": 50})[1], 0)
    ck("a single move among many passes does not refuse a run",
       gt.placement_verdict({"ok": 50, "moved": 1})[1], 0)
    ck("but a majority of moves does",
       gt.placement_verdict({"ok": 10, "moved": 11})[1], gt.EXIT_MISPLACED)

    # --- show(): the reader is told which tiles were not simply cut --------
    base = {"id": "g28", "line": 404, "md": "Shadhurah", "pdf": "Shadhurah"}
    ck("an ordinary tile carries no note",
       show_note(dict(base, verify="ok", nudge=0.0)), "")
    ck("a moved tile says so, and by how much",
       "moved +45px" in show_note(dict(base, verify="moved", nudge=44.8)), True)
    ck("an unproved tile says that instead",
       "unverified" in show_note(dict(base, verify="unverified", nudge=0.0)), True)
    ck("a manifest from before the check reads as it always did",
       show_note(base), "")

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


def show_note(m):
    """What `show` adds beyond the line it has always printed."""
    plain_m = {k: v for k, v in m.items() if k not in ("verify", "nudge")}
    return gt.show(m)[len(gt.show(plain_m)):]


if __name__ == "__main__":
    sys.exit(main())
