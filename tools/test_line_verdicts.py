#!/usr/bin/env python3
"""Checks for the line-scoped verdict markers (#447, #461, #445).

The failure this guards against is the one #445 is entirely about: **a marker
in the wrong shape is silently inert.** It is not rejected, not warned about,
not logged -- the screen simply does not match it, and the finding comes back
on the next pass as though nobody had looked. The cost is a re-read of a page
that has already been read, which is the most expensive thing a pass does.

So every check here is about a marker that should *not* work, and about the
screen being told so. The happy path is two checks; the rest are refusals.

Four properties #461 asked a route to have, each with its own check below:

* **line scope** -- the key is the line's content, not its number;
* **rejected told from deferred** -- `line-ok` and `line-deferred` parse
  apart, so a parked file cannot pass for a finished one;
* **a reason carried** -- "the reason is the point, since it is what the next
  reader has to trust" (`detect_tables.py`'s own comment on its markers);
* **visible to the screen that fires** -- checked here for the parser, and in
  `test_lists_line_ok.py` / the screens' own tests for the wiring.

Pure functions over made-up text. No corpus, no PDF, no spellchecker:

    python3 tools/test_line_verdicts.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/shared"))

import line_verdicts as LV                      # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def marked(text, classes="lists", marker="line-ok", reason="read at 1100 dpi"):
    """`text` with a correctly-keyed marker appended, the way a pass writes it."""
    sha = LV.line_sha(text)
    return (f"{text} <!-- {marker} sha={sha} classes={classes} "
            f"reason={reason} -->")


# --------------------------------------------------------------------------
def check_happy_path():
    print("a well-formed marker is honoured, for its own classes only")
    line = marked("410. 411. 412.", classes="lists")
    v = LV.settles(line, "lists")
    ck("it settles the class it names", bool(v and v.ok), True)
    ck("and carries the reason", v.reason if v else None, "read at 1100 dpi")
    ck("it settles no other class", LV.settles(line, "tables"), None)
    ck("and reports no fault", LV.faults(line), [])

    two = marked("410. 411. 412.", classes="lists,tables")
    ck("two classes, both honoured",
       [bool(LV.settles(two, c)) for c in ("lists", "tables")], [True, True])
    ck("and still only those two", LV.settles(two, "words"), None)


def check_the_hash_is_the_point():
    print("\nthe key is the line's content, not its position")
    text = "410. 411. 412."
    line = marked(text, classes="lists")
    ck("a marker written for this line matches it",
       bool(LV.settles(line, "lists")), True)

    # The failure a line number has: text is inserted above, the number now
    # names a different line, and the marker goes on vouching -- for the wrong
    # one. A content key cannot do this, which is the whole argument in #447.
    moved = line.replace("410.", "999.")
    v = [v for v in LV.verdicts(moved) if v.marker == "line-ok"]
    ck("an edited line goes STALE", [x.state for x in v], ["STALE"])
    ck("and is not honoured", LV.settles(moved, "lists"), None)
    ck("and the fault is reported", len(LV.faults(moved)), 1)
    ck("and the report says what to do",
       "changed" in LV.faults(moved)[0].why, True)

    # Writing the marker must not invalidate the marker: the hash is taken
    # with comments removed, not blanked in place.
    ck("the key ignores the comment carrying it",
       LV.line_sha(line), LV.line_sha(text))
    second = line + " <!-- glyph-ok Farshi reason=checked -->"
    ck("and ignores a second marker added later",
       bool(LV.settles(second, "lists")), True)
    ck("whitespace is collapsed, so a re-wrap is not an edit",
       LV.line_sha("410.   411."), LV.line_sha("410. 411."))


def check_classes_is_required():
    print("\na marker that does not say what it covers covers nothing")
    text = "410. 411. 412."
    sha = LV.line_sha(text)

    bare = f"{text} <!-- line-ok sha={sha} reason=looks fine -->"
    ck("no classes= is MALFORMED",
       [v.state for v in LV.verdicts(bare)], ["MALFORMED"])
    ck("and settles nothing",
       [LV.settles(bare, c) for c in LV.CLASSES], [None] * len(LV.CLASSES))
    ck("and is reported rather than ignored", len(LV.faults(bare)), 1)
    ck("and the message says the field is required",
       "required" in LV.faults(bare)[0].why, True)

    empty = f"{text} <!-- line-ok sha={sha} classes= reason=x -->"
    ck("an empty classes= is MALFORMED too",
       [v.state for v in LV.verdicts(empty)], ["MALFORMED"])

    typo = f"{text} <!-- line-ok sha={sha} classes=list reason=x -->"
    ck("a misspelled class is MALFORMED, not silently dropped",
       [v.state for v in LV.verdicts(typo)], ["MALFORMED"])
    ck("and the message names the closed list",
       "lists" in LV.faults(typo)[0].why, True)
    # The dangerous near-miss: one real class and one typo. Honouring the
    # real one would make the marker look like it worked.
    half = f"{text} <!-- line-ok sha={sha} classes=lists,tabels reason=x -->"
    ck("one bad name spoils the marker", LV.settles(half, "lists"), None)

    noshar = f"{text} <!-- line-ok classes=lists reason=x -->"
    ck("no sha= is MALFORMED", [v.state for v in LV.verdicts(noshar)],
       ["MALFORMED"])
    ck("and settles nothing", LV.settles(noshar, "lists"), None)

    ck("asking about a class that does not exist is an error, not a False",
       isinstance(_raises(lambda: LV.settles(bare, "nonesuch")), ValueError),
       True)


def check_rejected_told_from_deferred():
    print("\nrejected and deferred are different states (#461)")
    text = "410. 411. 412."
    ok = marked(text, classes="lists", marker="line-ok")
    deferred = marked(text, classes="lists", marker="line-deferred")
    ck("both parse", [LV.verdicts(ok)[0].marker, LV.verdicts(deferred)[0].marker],
       ["line-ok", "line-deferred"])
    ck("and a caller can tell them apart",
       [LV.settles(ok, "lists").marker, LV.settles(deferred, "lists").marker],
       ["line-ok", "line-deferred"])
    # They share the staleness rule: a deferred line that is edited is a line
    # whose deferral was about text that is gone.
    stale = deferred.replace("410.", "999.")
    ck("a deferred marker goes stale the same way", LV.settles(stale, "lists"),
       None)


def check_double_bar_is_not_a_line_verdict():
    print("\ndouble-bar-ok claims the bar and nothing else")
    line = (r"khānān \|\| khān ‘umrash bara\|\|d hazār sāl "
            r"<!-- double-bar-ok reason=the author's printed divider -->")
    v = LV.double_bar(line)
    ck("it is honoured on a line with an escaped double bar", bool(v), True)
    ck("and carries its reason", v.reason, "the author's printed divider")
    # The point of the separate spelling: it must not widen into a line
    # verdict, however much it looks like one.
    ck("it settles no class at all",
       [LV.settles(line, c) for c in LV.CLASSES], [None] * len(LV.CLASSES))
    ck("and no fault is reported for it", LV.faults(line), [])

    gone = "khanan khan umrash <!-- double-bar-ok reason=the divider -->"
    ck("with the bar gone it is STALE",
       [x.state for x in LV.verdicts(gone)], ["STALE"])
    ck("and not honoured", LV.double_bar(gone), None)
    ck("single pipe is not a double bar",
       LV.double_bar(r"I with arrow, \| pointing upwards "
                     r"<!-- double-bar-ok reason=x -->"), None)
    # It carries no hash, for `glyph-ok`'s reason, so the rest of the line may
    # be edited freely without disturbing a claim that was never about it.
    edited = line.replace("hazār sāl", "hazar sal")
    ck("editing the rest of the line does not disturb it",
       bool(LV.double_bar(edited)), True)


def check_a_screen_can_report_a_file():
    print("\nfile_faults gives a screen a report to print")
    text = "410. 411. 412."
    lines = ["untouched",
             marked(text, classes="lists"),
             f"{text} <!-- line-ok sha=deadbeef classes=lists reason=x -->",
             f"{text} <!-- line-ok sha={LV.line_sha(text)} reason=x -->"]
    got = LV.file_faults(lines)
    ck("two faults, by line number", [(n, v.state) for n, v in got],
       [(3, "STALE"), (4, "MALFORMED")])
    ck("and each says enough to act on",
       all(v.says().startswith(v.state) and v.marker in v.says()
           for _n, v in got), True)


def _raises(fn):
    try:
        fn()
    except Exception as exc:                     # noqa: BLE001 -- that is the test
        return exc
    return None


def main():
    check_happy_path()
    check_the_hash_is_the_point()
    check_classes_is_required()
    check_rejected_told_from_deferred()
    check_double_bar_is_not_a_line_verdict()
    check_a_screen_can_report_a_file()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
