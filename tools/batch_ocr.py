# /// script
# requires-python = ">=3.10"
# dependencies = ["mlx-vlm==0.7.11"]
# ///
"""OCR page images in batches of 10 with mlx_vlm, then join the batches per document.

Pages in a document directory DIR are grouped by their tens digit:

    batch 0: page_000?.png  (pages 1-9)
    batch 1: page_001?.png  (pages 10-19)
    batch 2: page_002?.png  ...

Each batch is OCR'd into DIR/DIR.<n>.part, and the parts are then concatenated into
DIR/DIR.ou.txt. Existing .part files are kept, so re-running resumes where it left off;
--redo is what overrides that, batch by batch (see below). Token counts and warnings for
each batch are written to DIR/DIR.<n>.log.

All output is written inside DIR itself, beside the page PNGs -- there is no separate
output directory. DIR is looked for under --root, which defaults to ~/personal/ocr-junk,
so a volume can be named on its own from any working directory.

Three mechanisms watch for the model derailing into a loop (see issue #309):

  * A cycle detector ends the block. It watches the tail of the generated tokens for a
    period-p repetition (p <= --cycle-period-max) sustained over --cycle-min cycles and
    forces a newline, so the block stops there and the model starts a new <BLOCK>. It is
    disarmed inside table blocks, where an empty row genuinely is a short repeating unit
    (`</td><td>` eighteen times over) and truncating it would destroy the table -- which
    means the block head has to be read as the model writes it, `<BLOCK>` dropped and all
    (see BLOCK_HEAD_RE). A cycle whose repeating unit is something the page *prints* -- a
    rule of ornament asterisks, a row of leader dots -- is held to --device-stop cycles,
    which is deliberately more than the --device-min the finished-text scan gives it: a
    run the scan would accept must never be cut at the length that makes it a finding
    (issues #313, #354).
  * A sliding-window no-repeat n-gram guard, as before, like Baidu's SGLang client
    (ngram_size=35, window 1024 for multi-page batches, 128 for a single page). It is a
    backstop only: it cannot act until 35 generated tokens are in the window, and it
    bans the token that *completes* the match, which forces a different token in its
    place -- so what it leaves behind is falsified rather than truncated. The cycle
    detector exists because that is the wrong trade for scanned prose.
  * A scan of the finished text, per <BLOCK> rather than per page. Any non-table block
    whose body contains a unit repeated --repeat-min times or more is a derail the other
    two let through; the page is redone, and a batch that still has one when the retries
    run out is recorded in DIR/DIR.<n>.suspect instead of being reported clean.

Redoing a batch that already has a part (issue #323). The corpus accumulates parts
written by every vintage of this script, and the fixes above change what the same pages
come back as -- but deleting the parts wholesale would throw away good inference to
re-buy it at a dozen seconds a page, and nothing declares most of them wrong. So --redo
asks which parts carry the signature of a defect this script no longer has, and redoes
those:

    --redo none    keep every part that exists (the default, and what every run did
                   before this flag existed)
    --redo stale   redo the parts whose own output says a fixed defect damaged them
    --redo all     redo every batch of the volumes named; refused without volumes, since
                   that is the whole corpus

A part is stale on either of two signatures, both read off the text with no inference:

  * A device run cut at --cycle-min. Until issue #313 the cycle detector ended the block
    on a printed rule of asterisks or a row of leader dots, so the block body stops at
    exactly --cycle-min cycles of it and the rest of the block is missing. The text says
    where; the batch's .log corroborates with a `cycle stops` entry, which a run since the
    fix writes as `devices held` instead (see stop_recorded).
  * A degenerate block that no .suspect file records. Since issue #312 a derail surviving
    every retry is written to DIR/DIR.<n>.suspect, so a finding in the text with no
    .suspect beside it means the part predates that rule and has never been retried.

A derail that *is* recorded in a .suspect is deliberately not stale: three temperatures
have already failed on that page, so a redo buys nothing. --dry-run lists what a redo
would do, those included, and loads no model. The part a redo displaces is kept as
DIR/DIR.<n>.part.prev, so replacing good inference with worse is reversible.

Rebuilding a volume's output orphans any `boundary-ok` verdict written against it -- the
finding such a marker excuses lives in the other encoding, so a fresh one can retire the
finding and leave the marker stale. A redo of a volume whose jons/<STEM>.md holds one is
therefore refused; --allow-orphans accepts the consequence, and the repair is the
documented one: delete the orphaned marker, put the reading in the commit message, and
re-measure the file's row.

A page that derails is redone on its own, up to --attempts times, each attempt sampling
differently from the last (see RETRY_TEMPERATURES) -- a deterministic retry of a
deterministic failure is a no-op. The pages before it are kept and a new request
continues from the page after it. Requests are abandoned once the n-gram guard has
blocked --loop-limit times or the cycle detector has fired --cycle-limit times.

Usage:
    uv run tools/batch_ocr.py                 # every volume under --root
    uv run tools/batch_ocr.py ONS_197 12      # only these volumes, under --root
    uv run tools/batch_ocr.py ../elsewhere/ONS_197   # an explicit path, used as given
    uv run tools/batch_ocr.py --root /some/dir
    uv run tools/batch_ocr.py --cycle-min 6 ONS_137   # stop a cycle sooner
    uv run tools/batch_ocr.py --redo stale --dry-run  # what a redo would do; no model loaded
    uv run tools/batch_ocr.py --redo stale            # redo only the parts a fix invalidated
    uv run tools/batch_ocr.py --redo all ONS_190      # redo every batch of one volume

Dependencies are declared in the PEP 723 header above, so uv builds the environment on
the first run. Nothing needs installing by hand, and no virtualenv is created inside the
repo -- the packages are hardlinked out of uv's shared cache. Add --locked to hold the
resolution to the committed batch_ocr.py.lock:

    uv run --locked tools/batch_ocr.py ONS_197

The pin is exact, and the lock is committed, because this script drives mlx_vlm through
internals that are not stable public API: tokenizer.stopping_criteria.reset(),
processor.clean_output(), the logits_processors argument, response.is_draft, and
temperature=0.0 being honoured as argmax. Regenerate the lock after changing the pin:

    uv lock --script tools/batch_ocr.py

The model weights are a separate prerequisite, not covered by the lock. HF_HUB_OFFLINE is
set below, so Unlimited-OCR-2-8bit (~3.7 GB) must already be in the Hugging Face cache;
a run on a fresh machine fails rather than downloading it. Fetch it once with the offline
flag off:

    HF_HUB_OFFLINE=0 hf download mlx-community/Unlimited-OCR-2-8bit
"""

import argparse
import os
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict, namedtuple
from pathlib import Path

# The model is already in the Hugging Face cache; don't contact the Hub to re-check it.
# This has to run before mlx_vlm pulls in huggingface_hub, hence the imports below it.
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import mlx.core as mx  # noqa: E402
from mlx_vlm import load, stream_generate  # noqa: E402
from mlx_vlm.prompt_utils import apply_chat_template  # noqa: E402

DEFAULT_ROOT = "~/personal/ocr-junk"  # where the page PNGs live, and where output is written
MODEL = "mlx-community/Unlimited-OCR-2-8bit"
PROMPT = "Multi page parsing."
PAGE_RE = re.compile(r"^page_(\d{4})\.png$")
NGRAM_SIZE = 35  # a backstop; --cycle-min is what acts in time to matter

# Repetition inside a table block is an empty row, not a derail, so the cycle detector
# is disarmed there and the finished-text scan ignores it.
TABLE_LABELS = frozenset({"table", "append_table", "cross_table"})

# A row of these is a printed device -- an ellipsis for letters the die lost, a rule of
# asterisks between entries -- so it is repeated on purpose and needs a far higher count
# before it reads as a derail. `MO .ARG .PRO .CON ......` and `* * * * * * * *` are the
# page, not the model; `. ` x36 and ` *` x36 are the model.
DEVICE_CHARS = frozenset(". *-_\u00b7\u2026\t\n")


def is_device(unit):
    r"""Is this repeating unit a device the page prints, rather than the model looping?

    Read through the Markdown escape first. Half of a device's characters are also
    Markdown delimiters, so pdfmd writes the page's rule of asterisks as `\*` -- and a
    `\` is not in DEVICE_CHARS, so the escape alone used to defeat this test and hold a
    printed ornament to repeat_min instead of device_min. 7 of the first 36 findings the
    corpus run reported were that one character.

    The backslash is dropped and what it escapes is kept, which is the opposite of
    `detect_lost_boundaries.py`'s `inside_open_run` -- that one counts delimiters, so it
    drops the pair; this one asks what the page prints, which is the escaped character.
    So `\X` is still not a device, and neither is a run of bare backslashes, which is
    why an emptied unit answers no rather than vacuously yes.
    """
    bare = unit.replace("\\", "")
    return bool(bare) and set(bare) <= DEVICE_CHARS


# A block head, anchored on <FORK> rather than on <BLOCK>. The model does not always
# write the head the way the format describes it: of the 120,451 <FORK> tokens the corpus
# run has produced, three carry no `<BLOCK>` at all (`<PAGE>table[bbox]<FORK>`, all in
# IS_005) and three put a space before the bbox (`<BLOCK>text [bbox]<FORK>`). A head the
# regex cannot see is worse than a missing block: its content is charged to the block
# *before* it, and the detector's arming reads the wrong label. <FORK> appears nowhere but
# a head, so anchoring there is what makes the optional <BLOCK> safe.
BLOCK_HEAD_RE = re.compile(
    r"(?:<BLOCK>)?([a-zA-Z_]+)\s*(?:<LEVEL\d*>)?\s*(?:\[([^\]]*)\])?(?:<LEVEL\d*>)?<FORK>")
# What the streaming arm tracker reads: a label is only a label at the start of a head, and
# a head starts after <BLOCK> or, when that is missing, after <PAGE>. Kept short on purpose
# -- it has to match inside a 32-character overlap, which a whole head does not fit.
BLOCK_LABEL_RE = re.compile(r"(?:<BLOCK>|<PAGE>)\s*([a-zA-Z_]+)")

# Each attempt at a page samples differently from the last; the first is greedy, as
# every run of this script has been.
RETRY_TEMPERATURES = (0.0, 0.3, 0.6)
SEED = 20260309  # recorded in the log, so a retry is different but still reproducible

Finding = namedtuple("Finding", "page label bbox unit cycles")
Run = namedtuple(
    "Run", "text got tokens prompt_tokens finish banned_at stops held looped seed temperature")


class NoRepeatNGram:
    """Ban any token that would repeat an n-gram already generated within the last `window` tokens.

    A port of the sliding-window no-repeat n-gram processor from Baidu's reference code.
    mlx_vlm calls it as processor(tokens, logits), where tokens holds the prompt followed
    by the tokens generated so far; only generated tokens are considered.
    """

    def __init__(self, ngram_size, window):
        self.n = ngram_size
        self.window = window
        self.prompt_len = None
        self.banned_steps = 0
        self.banned_at = []  # generated-token offset of each ban, so a warning can name the page

    def clone(self):
        return NoRepeatNGram(self.n, self.window)

    def __call__(self, tokens, logits):
        total = tokens.size
        if self.prompt_len is None:
            self.prompt_len = total  # first call: nothing generated yet
        start = max(self.prompt_len, total - self.window)
        if total - start < self.n:
            return logits
        seq = tokens[start:].tolist()
        prefix = seq[-(self.n - 1):]
        first = prefix[0]
        banned = {
            seq[i + self.n - 1]
            for i in range(len(seq) - self.n + 1)
            if seq[i] == first and seq[i:i + self.n - 1] == prefix
        }
        if not banned:
            return logits
        self.banned_steps += 1
        self.banned_at.append(total - self.prompt_len)
        mask = mx.zeros((logits.shape[-1],), dtype=mx.bool_)
        mask[mx.array(sorted(banned))] = True
        return mx.where(mask, mx.array(-mx.inf, dtype=logits.dtype), logits)


def tail_period(seq, period_max, min_cycles):
    """The shortest p <= period_max such that seq ends in min_cycles repeats of its last p
    tokens, or None. Called once per generated token, so it stays O(period_max * min_cycles)."""
    for p in range(1, period_max + 1):
        span = p * min_cycles
        if len(seq) < span:
            return None  # longer periods need even more tokens; none can match
        if all(seq[-i] == seq[-i - p] for i in range(1, span - p + 1)):
            return p
    return None


class CycleStop:
    r"""End the block as soon as the model starts cycling on a short unit.

    The n-gram guard cannot act until NGRAM_SIZE generated tokens exist, and it acts by
    banning the token that completes the repeat -- which forces a *different* token out,
    so the damage it leaves is a silently rewritten word rather than a short block. For a
    2-token unit that is ~18 cycles of junk before anything happens (issue #309).

    This processor watches the tail of the generated tokens instead, and when it finds a
    period-p repetition over min_cycles cycles it forces the newline token: the block ends
    there, the model opens a fresh <BLOCK>, and no token is replaced by a wrong one. A
    truncated block is recoverable and, at min_cycles >= the finished-text scan's
    threshold, always visible to it -- so a stop can never pass as clean.

    `armed` is set from the label of the block being generated: inside a table an empty
    row really is a short repeating unit, and truncating it would destroy the table.

    A unit the *page* prints is held to device_stop cycles rather than min_cycles. #313
    gave it the finished-text scan's own threshold, device_min, so that the two halves
    of the guard agreed about what typography is -- and the agreement was itself the
    defect: the hold lapses at exactly the count the scan calls a derail, so a printed
    rule longer than device_min was cut at device_min and the scan then reported the cut
    as damage. Every device finding measured in the corpus was exactly device_min cycles
    long, which is the detector's signature rather than the page's (#354). The ceiling
    is now its own number, above the scan's, so a run the scan would accept is never cut
    at the length that makes it a finding. A cut at device_stop is still damage and is
    still reported: a device cycle that long is no longer a printed rule. `decode` is
    what turns the cycling tail back into text to ask the question; without one the
    device test is skipped and every cycle is held to min_cycles, as before.
    """

    def __init__(self, newline_id, period_max, min_cycles, device_min=None,
                 device_stop=None, decode=None):
        self.newline_id = newline_id
        self.period_max = period_max
        self.min_cycles = min_cycles
        # A device is never *easier* to stop than anything else, whatever the flags say.
        self.device_min = max(min_cycles, device_min or min_cycles)
        # ... and its ceiling is never at or below the scan's threshold, or the collision
        # #354 describes is back: the detector would cut exactly where the scan finds.
        self.device_stop = max(self.device_min + 1, device_stop or self.device_min * 2)
        self.decode = decode
        self.prompt_len = None
        self.armed = True
        self.stops = []  # (generated-token offset, period) of each stop
        self.held = []   # (offset, period) of each device cycle allowed to go on
        self._held_to = None  # the last offset held, so a run records one entry, not one per token

    def clone(self):
        return CycleStop(self.newline_id, self.period_max, self.min_cycles,
                         self.device_min, self.device_stop, self.decode)

    def _is_device_cycle(self, seq, period):
        """A device the page prints, not yet long enough to be a derail even for a device.

        Asked only once a cycle has been found, so the decode costs a handful of calls per
        request rather than one per token. Only `period` has to be re-tested at the higher
        count: a shorter period would already have been returned at min_cycles. The count
        is the detector's own ceiling, device_stop, not the scan's device_min -- holding a
        run only until the scan would flag it is what made every device finding exactly
        device_min cycles (#354).
        """
        if self.decode is None:
            return False
        if not is_device(self.decode(seq[-period:])):
            return False
        return tail_period(seq, period, self.device_stop) is None

    def __call__(self, tokens, logits):
        total = tokens.size
        if self.prompt_len is None:
            self.prompt_len = total
            return logits
        if not self.armed or self.newline_id is None:
            return logits
        # Hand over as much of the tail as the longest period could need at the *device*
        # ceiling and let tail_period decide. This widens what the detector may look at;
        # it does not raise what it requires. Demanding period_max * min_cycles tokens
        # before acting would rebuild the very warm-up window that makes the n-gram guard
        # useless here: a period-2 loop is already eighteen cycles old by then.
        start = max(self.prompt_len, total - self.period_max * self.device_stop)
        if total - start < self.min_cycles:  # too early for even a period-1 cycle
            return logits
        seq = tokens[start:].tolist()
        period = tail_period(seq, self.period_max, self.min_cycles)
        if period is None:
            return logits
        offset = total - self.prompt_len
        if self._is_device_cycle(seq, period):
            if self._held_to != offset - 1:  # a new run, not the one still going
                self.held.append((offset, period))
            self._held_to = offset
            return logits
        self.stops.append((offset, period))
        # Force the newline outright rather than masking around the other processor: if
        # the n-gram guard has banned the newline itself, masking would leave nothing.
        forced = mx.full(logits.shape, -float("inf"), dtype=logits.dtype)
        forced[..., self.newline_id] = 0.0
        return forced


def degenerate_blocks(text, repeat_min, device_min):
    """Blocks of finished output whose body is a degenerate repeat: the derails that leave
    no trace in any of the signals ocr_pages used to check (issue #309).

    Scans per <BLOCK>, not per page, so the block's own label does the work a whitelist of
    repeating units would otherwise have to: in the corpus as measured, 295 of 315 repeat
    runs sit inside table blocks and are empty cells, and the rest sit in prose. A unit of
    nothing but DEVICE_CHARS has to clear device_min instead of repeat_min, because a short
    row of dots or asterisks is typography rather than damage -- see `is_device`, which
    reads through pdfmd's Markdown escapes before deciding.
    """
    repeat_re = re.compile(r"(.{1,12}?)\1{%d,}" % (min(repeat_min, device_min) - 1), re.S)
    heads = list(BLOCK_HEAD_RE.finditer(text))
    out = []
    for i, m in enumerate(heads):
        if m.group(1) in TABLE_LABELS:
            continue
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        page = text.count("<PAGE>", 0, m.start())
        for r in repeat_re.finditer(body):
            unit = r.group(1)
            cycles = len(r.group(0)) // len(unit)
            if cycles < (device_min if is_device(unit) else repeat_min):
                continue
            out.append(Finding(page, m.group(1), m.group(2) or "", unit, cycles))
    return out


def tail_device_cycles(s, cycles, unit_max=12):
    r"""Does s end in exactly `cycles` repeats of a unit the page prints? The unit, or None.

    The text counterpart of `tail_period`, asked of a finished block rather than of the
    tokens as they stream, and asked for one exact count: `cycles` and not one more. A
    longer run is not an answer, because what is being looked for is a run something
    *stopped* -- a run of twenty is a rule the page prints, and a run of nine is a run
    nothing cut at eight.

    Every unit length is tried, not only the shortest. `tail_period` can take the shortest
    and be right, because distinct tokens make the period unambiguous; in text a row of
    leader dots is ` ...` repeated, whose shortest repeating tail is the `.` inside one
    group -- which answers 3 where the question is 8.

    Trying them all is what makes the primitive test necessary. Any run of 8n units is
    also exactly 8 units of n of them, so without it a 16-asterisk rule that the model
    wrote out in full answers yes to `\*\*` x8 -- which is how ONS_212 and ONS_216 came to
    be nominated for a redo by a rule that neither was damaged by.
    """
    for p in range(1, unit_max + 1):
        if len(s) < cycles * p:
            return None  # longer units need even more text; none can match
        unit = s[-p:]
        if s[-cycles * p:] != unit * cycles:
            continue
        if len(s) >= (cycles + 1) * p and s[-(cycles + 1) * p:] == unit * (cycles + 1):
            continue  # the run goes on past `cycles`, so nothing ended it here
        if any(unit == unit[:q] * (p // q) for q in range(1, p) if p % q == 0):
            continue  # the unit is itself a repeat; the shorter one was already asked about
        if is_device(unit):
            return unit
    return None


def cut_devices(text, cycle_min):
    r"""Lines a cycle of printed typography ends at exactly cycle_min cycles (issue #313).

    The cycle detector ends a block by forcing a newline, and until #313 it did that to
    anything repeating, the page's own typography included: every rule of ornament
    asterisks and every row of leader dots in reach was cut to exactly --cycle-min cycles,
    and whatever the block was going on to say was lost with it. The finished-text scan
    cannot see this -- it exempts the same unit as typography, which at that length is
    what it is -- so the only trace is the length itself, at the end of a block.

    What is looked at is the end of every line of a non-table block, not only the end of
    the block. Forcing the newline is meant to end the block, and usually does -- but the
    model is free to carry straight on inside the same one, and in ONS_094-095 batch 0 it
    did: two sentences break off at eight leader dots and the next paragraph follows them
    in the same block, so a test anchored on the block's end saw nothing. Table blocks are
    skipped because the detector is disarmed inside one, so no cut there is its doing.

    pdfmd's escape is why a trailing `\` is dropped first: the newline was forced between
    the ninth pair's escape and its asterisk, so the line ends on a backslash escaping
    nothing.

    A line that is nothing but the run is not reported, and this is the one place the
    question asked is narrower than "was this cut": a block holding only a rule of
    asterisks loses nothing when the rule is cut but the rest of the rule, while a line
    with prose in front of the run was interrupted in the middle of saying something and
    what it was going to say is gone. The first is a shorter ornament, the second is
    missing text, and only the second is worth a batch of inference. ONS_191's `* * * ...`
    is the case: nine asterisks in a block of their own, written after the fix, which the
    run-length test alone cannot tell from a rule stopped at eight.
    """
    heads = list(BLOCK_HEAD_RE.finditer(text))
    out = []
    for i, m in enumerate(heads):
        if m.group(1) in TABLE_LABELS:
            continue
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        page = text.count("<PAGE>", 0, m.start())
        for line in body.split("\n"):
            tail = line[:-1] if line.endswith("\\") else line
            unit = tail_device_cycles(tail, cycle_min)
            if unit is None:
                continue
            kept = tail[:len(tail) - len(unit) * cycle_min]
            if not kept.strip() or is_device(kept):
                continue
            out.append(Finding(page, m.group(1), m.group(2) or "", unit, cycle_min))
    return out


CYCLE_STOP_RE = re.compile(r"cycle stops (\d+)")


def stop_recorded(log_path):
    """Did this batch's log record a cycle stop -- what a cut device leaves there?

    Corroboration, because the length alone is ambiguous: before #313 the detector cut
    every printed rule to --cycle-min cycles, and after it a rule the page really does
    print that long reads identically. A run since the fix holds such a unit and writes
    `devices held`, so a `cycle stops` entry is evidence of the vintage as much as of the
    event. A batch with no log cannot corroborate anything, and that is not held against
    it -- the text is then the whole of what there is to go on.
    """
    if not log_path.exists():
        return True
    return any(int(n) > 0 for n in CYCLE_STOP_RE.findall(log_path.read_text(errors="replace")))


def stale_reason(doc_dir, n, cycle_min, repeat_min, device_min):
    """Why the part kept for batch n is stale, as a line to print, or None to keep it.

    Both signatures are read off the part's own text (issue #323); neither consults a
    timestamp or a version, because the parts outlived the runs that wrote them and the
    file dates say when a volume was last touched, not which script touched it.
    """
    name = doc_dir.name
    text = (doc_dir / f"{name}.{n}.part").read_text(errors="replace")
    cuts = cut_devices(text, cycle_min)
    if cuts and stop_recorded(doc_dir / f"{name}.{n}.log"):
        return (f"{len(cuts)} device run(s) cut at {cycle_min} cycles "
                f"({tally(f.page for f in cuts)})")
    derails = degenerate_blocks(text, repeat_min, device_min)
    if derails and not (doc_dir / f"{name}.{n}.suspect").exists():
        return (f"{len(derails)} degenerate block(s) no .suspect records "
                f"({tally(f.page for f in derails)})")
    return None


JONS_DIR = Path(__file__).resolve().parent.parent / "jons"
MARKER_RE = re.compile(r"<!--\s*boundary-ok\b")


def markers_at_risk(dirs, jons=JONS_DIR):
    """{volume: marker count} for the volumes a redo would leave holding an orphaned verdict.

    A `boundary-ok` marker sits in our Markdown but excuses a finding that lives in the
    other encoding of the same pages, so rebuilding that encoding can retire the finding
    and leave the marker stale -- which is not a mistake, and not something to discover
    later from a lint. Cheap to check: a grep of two files today, and of as many as carry
    a verdict tomorrow.
    """
    if not jons.is_dir():
        print(f"WARNING: no {jons}, so boundary-ok markers were not checked",
              file=sys.stderr, flush=True)
        return {}
    at_risk = {}
    for d in dirs:
        f = jons / f"{d.name}.md"
        if not f.exists():
            continue
        found = len(MARKER_RE.findall(f.read_text(errors="replace")))
        if found:
            at_risk[d.name] = found
    return at_risk


def batches(doc_dir):
    """{batch number: [page paths in order]} grouped by the tens digit of the page number."""
    groups = defaultdict(list)
    for p in doc_dir.iterdir():
        m = PAGE_RE.match(p.name)
        if m:
            groups[int(m.group(1)) // 10].append(p)
    return {n: sorted(pages) for n, pages in sorted(groups.items())}


class OCR:
    def __init__(self, max_tokens, loop_limit, cycle_limit, period_max, cycle_min,
                 repeat_min, device_min, device_stop, attempts):
        self.max_tokens = max_tokens
        self.loop_limit = loop_limit
        self.cycle_limit = cycle_limit
        self.period_max = period_max
        self.cycle_min = cycle_min
        self.repeat_min = repeat_min
        self.device_min = device_min
        self.device_stop = device_stop
        self.attempts = attempts
        self.model = self.processor = self.tokenizer = self.newline_id = None

    def findings(self, text):
        return degenerate_blocks(text, self.repeat_min, self.device_min)

    def _find_newline(self):
        """The id of the lone token that decodes to a newline, or None if there isn't one.

        CycleStop ends a block by forcing this token. Without it the detector cannot act,
        which is worth saying out loud rather than silently falling back to the n-gram
        guard's 18 cycles of junk.
        """
        tokenizer = self.tokenizer
        try:
            ids = tokenizer.encode("\n", add_special_tokens=False)
        except TypeError:
            ids = tokenizer.encode("\n")
        ids = [i for i in ids if tokenizer.decode([i]) == "\n"]
        if len(ids) != 1:
            print("WARNING: no single newline token; the cycle detector is off",
                  file=sys.stderr, flush=True)
            return None
        return ids[0]

    def run(self, pages, attempt=0):
        """OCR pages in one request, sampling differently on each later attempt.

        Generation is abandoned once the n-gram guard has blocked more than loop_limit
        times, or the cycle detector has ended more than cycle_limit blocks: by then the
        model is stuck in a loop it is only varying.
        """
        if self.model is None:  # load lazily, so a run with nothing to do starts instantly
            print(f"Loading {MODEL} ...", flush=True)
            self.model, self.processor = load(MODEL)
            self.tokenizer = getattr(self.processor, "tokenizer", self.processor)
            self.newline_id = self._find_newline()
        ngram = NoRepeatNGram(NGRAM_SIZE, 1024 if len(pages) > 1 else 128)
        cycle = CycleStop(self.newline_id, self.period_max, self.cycle_min,
                          self.device_min, self.device_stop, self.tokenizer.decode)
        temperature = RETRY_TEMPERATURES[min(attempt, len(RETRY_TEMPERATURES) - 1)]
        seed = SEED + attempt
        mx.random.seed(seed)  # so a retry differs from the attempt before but still repeats
        prompt = apply_chat_template(self.processor, self.model.config, PROMPT, num_images=len(pages))
        # as generate() does
        self.tokenizer.stopping_criteria.reset(self.model.config.eos_token_id)

        text, last, looped, pending, page_at = "", None, False, "", []
        for response in stream_generate(
            self.model,
            self.processor,
            prompt,
            image=[str(p) for p in pages],
            max_tokens=self.max_tokens,
            temperature=temperature,
            logits_processors=[ngram, cycle],
        ):
            if response.is_draft:
                continue
            text += response.text
            last = response
            # Whether the cycle detector may fire depends on the block being written, so
            # track the last block label as the text streams. A small overlap carries
            # across chunks, since a label can straddle two of them. A head whose <BLOCK>
            # the model dropped has to count here: IS_005 page 12 lost a table row to the
            # detector because `<PAGE>table[bbox]<FORK>` left the last label `text`, and
            # the guard stayed armed inside the table it was about to write (issue #313).
            window = pending + response.text
            labels = BLOCK_LABEL_RE.findall(window)
            if labels:
                cycle.armed = labels[-1] not in TABLE_LABELS
            for _ in range(window.count("<PAGE>") - pending.count("<PAGE>")):
                page_at.append(response.generation_tokens)
            pending = window[-32:]
            if ngram.banned_steps > self.loop_limit or len(cycle.stops) > self.cycle_limit:
                looped = True
                break
        clean_output = getattr(self.processor, "clean_output", None)
        if callable(clean_output):
            text = clean_output(text)
        return Run(
            text=text,
            got=split_pages(text),
            tokens=last.generation_tokens if last else 0,
            prompt_tokens=last.prompt_tokens if last else 0,
            finish=last.finish_reason if last else None,
            banned_at=[(o, page_of(o, page_at)) for o in ngram.banned_at],
            stops=[(o, p, page_of(o, page_at)) for o, p in cycle.stops],
            held=[(o, p, page_of(o, page_at)) for o, p in cycle.held],
            looped=looped,
            seed=seed,
            temperature=temperature,
        )


def page_of(offset, page_at):
    """Which page a generated-token offset fell on, 1-based; 0 before the first <PAGE>."""
    return bisect_right(page_at, offset)


def tally(pages):
    """'p6 x3, p11 x1' -- where something happened, not merely how often (issue #309 fix 3)."""
    return ", ".join(f"p{p} x{n}" for p, n in sorted(Counter(pages).items()))


def describe(run, span, n_pages):
    bits = [f"request {span} ({n_pages} page{'' if n_pages == 1 else 's'}): "
            f"{len(run.got)} of {n_pages} returned",
            f"prompt {run.prompt_tokens} / generated {run.tokens} tokens",
            f"temp {run.temperature} seed {run.seed}",
            f"guard blocked {len(run.banned_at)}"
            + (f" ({tally(pg for _, pg in run.banned_at)})" if run.banned_at else "")]
    if run.stops:
        where = ", ".join(f"p{pg} period {per}" for _, per, pg in run.stops)
        bits.append(f"cycle stops {len(run.stops)} ({where})")
    if run.held:
        # Worth a line of its own: it is the only evidence in the log that a printed rule
        # reached the page intact rather than being silently cut at --cycle-min.
        bits.append(f"devices held {len(run.held)} ({tally(pg for _, _, pg in run.held)})")
    bits.append("abandoned as a loop" if run.looped else f"finish {run.finish}")
    return ", ".join(bits)


def note_findings(log, findings, indent):
    for f in findings:
        log.append(f"{indent}degenerate page {f.page} {f.label}[{f.bbox}]: "
                   f"{f.unit!r} x{f.cycles}")


def split_pages(text):
    """Split OCR output into per-page chunks, each starting with its <PAGE> marker."""
    head, *rest = text.split("<PAGE>")
    pages = ["<PAGE>" + r for r in rest]
    if pages and head.strip():
        pages[0] = head + pages[0]
    return pages


def ocr_one(ocr, page, log, done=None):
    """OCR one page alone, resampling until it comes back clean or the attempts run out.

    `ok` deliberately does not consult the guard's ban count: 18 bans on a page can be an
    empty table row, and in the corpus as measured `banned_steps > 0` misfires on 107 of
    275 clean parts. What it consults is the finished text (issue #309 fix 5).

    Each attempt samples differently from the last, because a deterministic retry of a
    deterministic failure returns the same bytes (fix 4). `done` carries in a result the
    caller already has, so attempt 0 is not repeated. Returns (text, surviving findings).
    """
    attempts = ocr.attempts
    best, start = None, 0
    if done is not None:
        run, findings = done
        best, start = (run.text, findings), 1
    for attempt in range(start, attempts):
        run = ocr.run([page], attempt)
        findings = ocr.findings(run.text)
        ok = (len(run.got) == 1 and not run.looped
              and run.tokens < ocr.max_tokens and not findings)
        log.append("  " + describe(run, page.name, 1) + f" -> {'ok' if ok else 'FAILED'}")
        note_findings(log, findings, "    ")
        if ok:
            return run.text, []
        if best is None or len(findings) < len(best[1]):
            best = (run.text, findings)
    if best[1]:
        log.append(f"  WARNING: {page.name} still has {len(best[1])} degenerate block(s) "
                   f"after {attempts} attempt(s); kept the least damaged, check it by hand")
    else:
        log.append(f"  WARNING: {page.name} failed on its own; kept anyway, check it by hand")
    return best


def ocr_pages(ocr, pages, log):
    """OCR pages in as few requests as possible, recovering from pages that derail the model.

    A request is accepted only if it returned every page, was not abandoned, did not hit the
    token cap, and has no degenerate block in its finished text. Otherwise the pages before
    the bad one are kept, that page is redone on its own, and a new request starts after it.
    Returns (text, pages flagged as bad, findings that survived every retry).
    """
    out, bad, residual, i = [], 0, [], 0
    while i < len(pages):
        chunk = pages[i:]
        span = f"{chunk[0].name} .. {chunk[-1].name}" if len(chunk) > 1 else chunk[0].name
        run = ocr.run(chunk)
        findings = ocr.findings(run.text)
        hit_max = run.tokens >= ocr.max_tokens
        log.append(describe(run, span, len(chunk)))
        note_findings(log, findings, "  ")
        if len(run.got) >= len(chunk) and not run.looped and not hit_max and not findings:
            out.extend(run.got)
            break

        if len(chunk) == 1:
            text, left = ocr_one(ocr, chunk[0], log, done=(run, findings))
            out.extend(split_pages(text) or [text])
            if left:
                bad += 1
                residual.extend(left)
            i += 1
            continue

        # Where it went wrong: the page a degenerate block sits on, else the last page
        # returned -- that is where the model looped and stopped, or was cut off.
        if findings:
            failed_rel = min(max(f.page - 1, 0) for f in findings)
        else:
            failed_rel = max(len(run.got) - 1, 0)
        failed_rel = min(failed_rel, len(chunk) - 1)

        out.extend(run.got[:failed_rel])
        failed = i + failed_rel
        log.append(f"  kept {failed_rel} pages, redoing {pages[failed].name} on its own")
        text, left = ocr_one(ocr, pages[failed], log)
        out.extend(split_pages(text) or [text])
        if left:
            bad += 1
            residual.extend(left)
        i = failed + 1
    return "".join(out), bad, residual


def run_batch(ocr, doc_dir, n, pages, redo="none", dry_run=False):
    """OCR one batch, unless a part for it is already there and --redo does not displace it.

    Returns the number of pages OCR'd, or that a --dry-run would have OCR'd.
    """
    name = doc_dir.name
    part = doc_dir / f"{name}.{n}.part"
    suspect = doc_dir / f"{name}.{n}.suspect"
    if part.exists() and part.stat().st_size > 0:
        if redo == "all":
            why = "--redo all"
        elif redo == "stale":
            why = stale_reason(doc_dir, n, ocr.cycle_min, ocr.repeat_min, ocr.device_min)
        else:
            why = None
        if why is None:
            if suspect.exists() and dry_run:
                # Named rather than passed over in silence: a surviving derail is the one
                # thing here a redo cannot fix, and the reason it is being left alone is
                # worth seeing beside what is being redone (issue #323). Whether the text
                # still shows it is worth saying too: a .suspect written by an older scan
                # can name blocks that scan was wrong about -- IS_005's table rows, which
                # #313 stopped reporting -- and that file is now the only thing saying so.
                left = ocr.findings(part.read_text(errors="replace"))
                print(f"  {part.name}: exists, kept -- " + (
                    f"{len(left)} degenerate block(s) {suspect.name} records; three "
                    f"temperatures already failed there" if left else
                    f"{suspect.name} is left over from a scan since retired, and the text "
                    f"has no derail in it now"), flush=True)
            elif not dry_run:
                print(f"  {part.name}: exists, skipping", flush=True)
            # A dry run over the whole corpus says nothing about the hundreds of parts it
            # would leave alone; what it would do is the point, and has to be readable.
            return 0
        print(f"  {part.name}: {'would redo' if dry_run else 'redoing'} -- {why}", flush=True)
        if dry_run:
            return len(pages)
        # The part being displaced is kept: a redo is the model's second word on these
        # pages, not necessarily its better one, and #323's whole premise is that good
        # inference is not to be thrown away.
        part.replace(part.with_suffix(".part.prev"))
    elif dry_run:
        print(f"  {part.name}: absent, would OCR {len(pages)} page(s)", flush=True)
        return len(pages)

    print(f"  {part.name}: OCR {pages[0].name} .. {pages[-1].name} ({len(pages)} pages)", flush=True)
    log = [f"pages: {pages[0].name} .. {pages[-1].name} ({len(pages)})"]
    text, bad, residual = ocr_pages(ocr, pages, log)
    found = text.count("<PAGE>")
    if found != len(pages):
        log.append(f"WARNING: {found} <PAGE> markers for {len(pages)} pages")

    # The pages that did come back are worth keeping, so the .part is still written -- but
    # a batch with a surviving derail says so in a file, not only in a line of a log nobody
    # reads. `ls */*.suspect` is then the whole corpus's answer.
    if residual:
        suspect.write_text("".join(
            f"{name}.{n}\t{f.page}\t{f.label}[{f.bbox}]\t{f.unit!r}\tx{f.cycles}\n"
            for f in residual))
        log.append(f"WARNING: {len(residual)} degenerate block(s) survived every retry; "
                   f"recorded in {suspect.name}")
    elif suspect.exists():
        suspect.unlink()
    (doc_dir / f"{name}.{n}.log").write_text("\n".join(log) + "\n")
    for line in log:
        if "WARNING" in line or line.startswith("  kept"):
            print(f"  {part.name}: {line.strip()}", file=sys.stderr, flush=True)

    # Write to a temp file and rename, so an interrupted run never leaves a partial .part.
    tmp = part.with_suffix(".part.tmp")
    tmp.write_text(text)
    os.replace(tmp, part)
    return len(pages)


def process_dir(ocr, doc_dir, redo="none", dry_run=False):
    """Returns (batches OCR'd, pages OCR'd) -- or what a --dry-run would have done."""
    print(f"{doc_dir.name}:", flush=True)
    groups = batches(doc_dir)
    done = [run_batch(ocr, doc_dir, n, pages, redo, dry_run) for n, pages in groups.items()]
    if dry_run:
        # No join: the .ou.txt downstream reads must keep matching the parts on disk.
        return sum(1 for d in done if d), sum(done)
    parts = [doc_dir / f"{doc_dir.name}.{n}.part" for n in groups]
    out = doc_dir / f"{doc_dir.name}.ou.txt"
    out.write_text("".join(p.read_text() for p in parts))
    print(f"  {out.name}: joined {len(parts)} parts", flush=True)
    return sum(1 for d in done if d), sum(done)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="*",
                    help="document directories to process, named under --root or given as paths "
                         "(default: all under --root)")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help=f"where the document directories live (default: {DEFAULT_ROOT})")
    ap.add_argument("--max-tokens", type=int, default=32768, help="output token cap per request (default: 32768)")
    ap.add_argument("--loop-limit", type=int, default=50,
                    help="abandon a request once the n-gram guard has blocked this many repeats (default: 50)")
    ap.add_argument("--cycle-min", type=int, default=8,
                    help="cycles of a short repeating unit that end the block (default: 8); "
                         "the n-gram guard alone allows about 18")
    ap.add_argument("--cycle-period-max", type=int, default=6,
                    help="longest repeating unit the cycle detector looks for, in tokens (default: 6)")
    ap.add_argument("--cycle-limit", type=int, default=3,
                    help="abandon a request once the cycle detector has ended this many blocks (default: 3)")
    ap.add_argument("--repeat-min", type=int, default=6,
                    help="repeats of a unit in a finished non-table block that count as a derail "
                         "(default: 6)")
    ap.add_argument("--device-min", type=int, default=20,
                    help="repeats of a unit made only of dots, asterisks, dashes or spaces "
                         "that the finished-text scan counts as a derail; a short row of them "
                         "is printed typography (default: 20)")
    ap.add_argument("--device-stop", type=int, default=40,
                    help="the cycle detector's own ceiling for such a unit, in repeats. Must "
                         "be above --device-min: a run the scan accepts must never be cut at "
                         "the length that makes it a finding, which is what made every device "
                         "finding in the corpus exactly --device-min cycles (#354). A cut at "
                         "this ceiling is real damage and is reported as such (default: 40)")
    ap.add_argument("--attempts", type=int, default=3,
                    help="attempts at a page that derails, each sampling differently (default: 3)")
    ap.add_argument("--redo", choices=("none", "stale", "all"), default="none",
                    help="which batches that already have a .part to OCR again: none (default), "
                         "stale (only those whose text carries a fixed defect's signature -- a "
                         "device run cut at --cycle-min, or a derail no .suspect records), or "
                         "all (every batch of the volumes named)")
    ap.add_argument("--dry-run", action="store_true",
                    help="say what would be OCR'd and stop; loads no model")
    ap.add_argument("--allow-orphans", action="store_true",
                    help="redo a volume even though a boundary-ok marker in its jons/ file is "
                         "written against the output being replaced")
    args = ap.parse_args()
    if args.attempts < 1:
        sys.exit("--attempts must be at least 1")
    if args.device_stop <= max(args.cycle_min, args.device_min):
        sys.exit(f"--device-stop ({args.device_stop}) must be above --device-min and "
                 f"--cycle-min ({max(args.cycle_min, args.device_min)}): at or below the "
                 "scan's own threshold, the detector cuts a printed rule at exactly the "
                 "length the scan calls a derail (#354)")

    root = Path(args.root).expanduser()
    if args.dirs:
        # A bare name like ONS_197 means root/ONS_197; an explicit path is used as given.
        dirs = [p if p.is_absolute() else root / p for p in (Path(d).expanduser() for d in args.dirs)]
        missing = [str(d) for d in dirs if not (d / "page_0001.png").exists()]
        if missing:
            sys.exit(f"No page_0001.png in: {', '.join(missing)}")
    else:
        if not root.is_dir():
            sys.exit(f"No such directory: {root}")
        dirs = sorted(d for d in root.iterdir() if d.is_dir() and (d / "page_0001.png").exists())
        if not dirs:
            sys.exit(f"No subdirectories with page_0001.png in {root}")

    if args.redo == "all" and not args.dirs:
        sys.exit("--redo all needs the volumes named: unnamed, it is the whole of --root")
    at_risk = markers_at_risk(dirs) if args.redo != "none" and not args.allow_orphans else {}
    if at_risk:
        named = ", ".join(f"{v} ({n} marker{'' if n == 1 else 's'})"
                          for v, n in sorted(at_risk.items()))
        note = (f"a redo would orphan a boundary-ok verdict in: {named}\n"
                f"Those markers excuse a finding in the output being replaced, so a fresh one "
                f"can retire the finding and leave the marker stale. Leave the volume out, or "
                f"pass --allow-orphans and then delete the orphaned marker, put the reading in "
                f"the commit message, and re-measure the file's row.")
        # A dry run changes nothing, so it reports the risk rather than refusing to look.
        if args.dry_run:
            print("WARNING: " + note, file=sys.stderr, flush=True)
        else:
            sys.exit(note[0].upper() + note[1:])

    ocr = OCR(args.max_tokens, args.loop_limit, args.cycle_limit, args.cycle_period_max,
              args.cycle_min, args.repeat_min, args.device_min, args.device_stop,
              args.attempts)
    n_batches = n_pages = 0
    for d in dirs:
        b, pg = process_dir(ocr, d, args.redo, args.dry_run)
        n_batches += b
        n_pages += pg
    if args.dry_run:
        print(f"\n{n_batches} batch(es), {n_pages} page(s) to OCR across "
              f"{len(dirs)} volume(s)", flush=True)


if __name__ == "__main__":
    main()
