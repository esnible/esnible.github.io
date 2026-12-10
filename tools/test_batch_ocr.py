# /// script
# requires-python = ">=3.10"
# dependencies = ["mlx-vlm==0.7.11"]
# ///
"""Checks for the loop detection batch_ocr.py grew in issue #309.

The defect #309 describes was not that the guard malfunctioned -- it fired exactly on
schedule -- but that nothing afterwards noticed what it had let through. So the pieces
that decide whether output is damaged are checked here directly, without the model: the
logits processors are pure functions of (tokens, logits), and the finished-text scan is a
pure function of text.

    uv run tools/test_batch_ocr.py
    uv run tools/test_batch_ocr.py --corpus ~/personal/ocr-junk   # also sweep real .part files

The sweep is the test that matters most, and the one that cannot live in the repository:
it needs the OCR working directory. It reports what the scan flags; with --expect it also
asserts that the named batches are among them.
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mlx.core as mx  # noqa: E402
from batch_ocr import (  # noqa: E402
    BLOCK_LABEL_RE, DEVICE_CHARS, TABLE_LABELS, CycleStop, NoRepeatNGram,
    degenerate_blocks, page_of, tail_period, tally)

FAILED = []
VOCAB = 400
NEWLINE = 201


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


# Enough of a tokenizer for the one question CycleStop asks it: what does the cycling
# tail say? 301/302 are pdfmd's escaped asterisk as the two tokens the model emits it in.
ORNAMENT = {301: "\\", 302: "*"}
RULE = [301, 302]


def decode_ids(ids):
    return "".join(ORNAMENT.get(i, "x") for i in ids)


def run_cycle_stop(generated, armed=True, newline=NEWLINE, period_max=6, min_cycles=8,
                   device_min=None, decode=None):
    """Drive CycleStop as mlx_vlm does: prompt first, then prompt plus what was generated."""
    guard = CycleStop(newline, period_max, min_cycles, device_min, decode)
    guard.armed = armed
    prompt = mx.array([5] * 10)
    guard(prompt, mx.zeros((1, VOCAB)))  # the first call only records the prompt length
    logits = guard(mx.concatenate([prompt, mx.array(generated)]), mx.zeros((1, VOCAB)))
    return guard, logits


def block(body, label="text"):
    return f"<BLOCK>{label}[1, 2, 3, 4]<FORK>{body}"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", help="an OCR working directory, to sweep its */*.part files")
    ap.add_argument("--expect", nargs="*", default=[],
                    help="batch stems the sweep must flag, e.g. ONS_182.0")
    ap.add_argument("--repeat-min", type=int, default=6)
    ap.add_argument("--device-min", type=int, default=20)
    args = ap.parse_args()

    print("== tail_period: the shortest period, and only once the cycles are there ==")
    ck("period 2 over 8 cycles", tail_period([1, 2] * 8, 6, 8), 2)
    ck("period 1 over 8 cycles", tail_period([7] * 8, 6, 8), 1)
    ck("period 3 over 8 cycles", tail_period([1, 2, 3] * 8, 6, 8), 3)
    ck("7 cycles is not 8", tail_period([1, 2] * 7, 6, 8), None)
    ck("not periodic", tail_period(list(range(40)), 6, 8), None)
    ck("periodic, then broken", tail_period([1, 2] * 8 + [9], 6, 8), None)
    ck("period beyond period_max", tail_period([1, 2, 3, 4, 5, 6, 7] * 8, 6, 8), None)

    print("== CycleStop: ends the block, and never rewrites a token ==")
    guard, logits = run_cycle_stop([1, 2] * 8)
    ck("fires on a period-2 loop", len(guard.stops), 1)
    ck("records the offset and period", guard.stops[0], (16, 2))
    ck("forces the newline", int(mx.argmax(logits[0]).item()), NEWLINE)
    others = mx.array([i for i in range(VOCAB) if i != NEWLINE])
    ck("leaves nothing else possible",
       bool(mx.all(logits[0, others] == -float("inf")).item()), True)
    # The warm-up that made the n-gram guard useless must not come back: a period-2 loop
    # has to be caught at 16 tokens, not at period_max * min_cycles.
    ck("acts at min_cycles * period, not period_max * min_cycles",
       len(run_cycle_stop([1, 2] * 8)[0].stops), 1)
    ck("disarmed in a table: no stop", len(run_cycle_stop([1, 2] * 8, armed=False)[0].stops), 0)
    ck("disarmed in a table: logits untouched",
       bool(mx.all(run_cycle_stop([1, 2] * 8, armed=False)[1] == 0.0).item()), True)
    ck("short of min_cycles: no stop", len(run_cycle_stop([1, 2] * 7)[0].stops), 0)
    guard, logits = run_cycle_stop([1, 2] * 8, newline=None)
    ck("no newline token: off, not broken",
       (len(guard.stops), bool(mx.all(logits == 0.0).item())), (0, True))

    print("== CycleStop: a rule the page prints is not a derail at eight cycles ==")
    # The ornament rule between items of the news column is a period-2 cycle of `\*`.
    # Held to min_cycles it was cut at eight asterisks, every time, in every file that
    # prints one -- and the finished-text scan, which exempts the same unit, then saw
    # nothing to report (issue #313).
    guard, logits = run_cycle_stop(RULE * 8, device_min=20, decode=decode_ids)
    ck("a printed rule x8 is held", len(guard.stops), 0)
    ck("the hold is recorded once, with its period", guard.held, [(16, 2)])
    ck("nothing is forced while it is held", bool(mx.all(logits == 0.0).item()), True)
    ck("x19 is still the page", len(run_cycle_stop(RULE * 19, device_min=20,
                                                   decode=decode_ids)[0].stops), 0)
    ck("x20 is a derail after all", len(run_cycle_stop(RULE * 20, device_min=20,
                                                       decode=decode_ids)[0].stops), 1)
    ck("a derail is still stopped at min_cycles",
       len(run_cycle_stop([1, 2] * 8, device_min=20, decode=decode_ids)[0].stops), 1)
    ck("no decoder: the device test is skipped, not assumed",
       len(run_cycle_stop(RULE * 8, device_min=20)[0].stops), 1)
    ck("device_min below cycle_min cannot lower the bar",
       len(run_cycle_stop(RULE * 8, device_min=4, decode=decode_ids)[0].stops), 1)
    # The window widened to period_max * device_min to make the re-test possible. What
    # must not widen is what the detector *requires* before it may act -- #309's defect.
    ck("widening the window did not delay the stop",
       run_cycle_stop([1, 2] * 8, device_min=20, decode=decode_ids)[0].stops, [(16, 2)])

    print("== NoRepeatNGram: unchanged, but says where it fired ==")
    guard = NoRepeatNGram(3, 64)
    prompt = mx.array([5] * 4)
    guard(prompt, mx.zeros((1, VOCAB)))
    logits = guard(mx.concatenate([prompt, mx.array([1, 2, 3, 1, 2])]), mx.zeros((1, VOCAB)))
    ck("bans the completing token", (guard.banned_steps, guard.banned_at), (1, [5]))
    ck("the ban is -inf", float(logits[0, 3].item()), -float("inf"))

    print("== page_of and tally: a count becomes a place ==")
    ck("before the first <PAGE>", page_of(5, [10, 200]), 0)
    ck("on page 1", page_of(50, [10, 200]), 1)
    ck("on page 2", page_of(500, [10, 200]), 2)
    ck("tally", tally([6, 6, 11]), "p6 x2, p11 x1")

    print("== degenerate_blocks: the block's label and the unit decide ==")
    scan = lambda t: degenerate_blocks(t, args.repeat_min, args.device_min)
    ck("an empty table row is not a derail",
       len(scan(block("</td><td>" * 18, label="table"))), 0)
    ck("the same run in prose is", len(scan(block("</td><td>" * 18))), 1)
    ck("a printed ellipsis x6", len(scan(block("AB" + "." * 6 + "CD"))), 0)
    ck("an ornament rule x8", len(scan(block("* " * 8))), 0)
    ck("a dot run x36", len(scan(block(". " * 36))), 1)
    ck("a digit run x10", len(scan(block("2" + "0" * 10))), 1)
    ck("a brace run x18", len(scan(block("  }" * 18))), 1)
    ck("every device char is punctuation or space",
       sorted(c for c in DEVICE_CHARS if c.isalnum()), [])

    # pdfmd escapes the asterisk the page prints, and a `\` is in no device. Before
    # `is_device` read through the escape, `\*` x8 was held to repeat_min and 7 of the
    # corpus run's first 36 findings were this ornament rather than a derail.
    ck("an escaped ornament rule x8 is still the page", len(scan(block("\\*" * 8))), 0)
    ck("but an escaped ornament x25 is still a derail", len(scan(block("\\*" * 25))), 1)
    ck("the escape does not make any letter a device", len(scan(block("\\X" * 8))), 1)
    ck("a run of bare backslashes is not a device", len(scan(block("\\" * 8))), 1)
    found = scan("<PAGE>" + block("ok") + "<PAGE>" + block("क." * 19))
    ck("names the page and the block", [(f.page, f.label, f.cycles) for f in found],
       [(2, "text", 19)])

    # The model writes some heads without their <BLOCK>, and some with a space before the
    # bbox. Either one used to be invisible to the scan, so the block's body was charged
    # to the block before it -- which is how IS_005's empty table rows were reported as a
    # `text` block's derail, three findings in a .suspect file that named no defect (#313).
    ck("a head with no <BLOCK> is still a head",
       len(scan("<PAGE>" + block("ok") + "<PAGE>table[0, 0, 999, 999]<FORK>"
                + "<tr>" + "</td><td>" * 18)), 0)
    ck("a head with a space before its bbox keeps its own bbox",
       [f.bbox for f in scan("<BLOCK>text [1, 2, 3, 4]<FORK>" + "क." * 19)],
       ["1, 2, 3, 4"])
    ck("<FORK> is what anchors a head, so prose cannot start one",
       len(scan(block("the table of weights " + "क." * 19))), 1)

    print("== BLOCK_LABEL_RE: what the arm tracker reads from the stream ==")
    ck("a label after <BLOCK>",
       BLOCK_LABEL_RE.findall("<PAGE><BLOCK>text[1, 2]<FORK>ab"), ["text"])
    ck("a label after <PAGE>, when <BLOCK> is missing",
       BLOCK_LABEL_RE.findall("x\n<PAGE>table[0, 0]<FORK><table>"), ["table"])
    ck("the last head in the window wins",
       BLOCK_LABEL_RE.findall("<BLOCK>table[1]<FORK>q<BLOCK>text[2]<FORK>")[-1], "text")

    if args.corpus:
        print(f"== sweep of {args.corpus} ==")
        paths = sorted(glob.glob(os.path.join(os.path.expanduser(args.corpus), "*", "*.part")))
        flagged = {}
        for path in paths:
            with open(path, errors="replace") as fh:
                hits = scan(fh.read())
            if hits:
                flagged[os.path.basename(path)[:-len(".part")]] = hits
        print(f"  {len(paths)} parts scanned, {len(flagged)} flagged")
        for stem in sorted(flagged):
            worst = max(flagged[stem], key=lambda f: f.cycles)
            print(f"    {stem:16} {len(flagged[stem])} finding(s), worst page {worst.page} "
                  f"{worst.label}[{worst.bbox}] {worst.unit!r} x{worst.cycles}")
        ck("no table block flagged",
           sorted({f.label for v in flagged.values() for f in v} & TABLE_LABELS), [])
        if args.expect:
            ck("every expected batch flagged", sorted(set(args.expect) - set(flagged)), [])

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
