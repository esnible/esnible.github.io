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
delete a .part file to redo that batch. Token counts and warnings for each batch are
written to DIR/DIR.<n>.log.

All output is written inside DIR itself, beside the page PNGs -- there is no separate
output directory. DIR is looked for under --root, which defaults to ~/personal/ocr-junk,
so a volume can be named on its own from any working directory.

Generation uses a sliding-window no-repeat n-gram guard, like Baidu's SGLang client
(ngram_size=35, window 1024 for multi-page batches, 128 for a single page). If the model
still derails on a page (it loops, then stops early, so later pages are never read), the
pages before it are kept, that page is redone on its own, and a new request continues
from the page after it. Requests stuck in a loop are abandoned after --loop-limit blocks.

Usage:
    uv run tools/batch_ocr.py                 # every volume under --root
    uv run tools/batch_ocr.py ONS_197 12      # only these volumes, under --root
    uv run tools/batch_ocr.py ../elsewhere/ONS_197   # an explicit path, used as given
    uv run tools/batch_ocr.py --root /some/dir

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
from collections import defaultdict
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
NGRAM_SIZE = 35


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
        mask = mx.zeros((logits.shape[-1],), dtype=mx.bool_)
        mask[mx.array(sorted(banned))] = True
        return mx.where(mask, mx.array(-mx.inf, dtype=logits.dtype), logits)


def batches(doc_dir):
    """{batch number: [page paths in order]} grouped by the tens digit of the page number."""
    groups = defaultdict(list)
    for p in doc_dir.iterdir():
        m = PAGE_RE.match(p.name)
        if m:
            groups[int(m.group(1)) // 10].append(p)
    return {n: sorted(pages) for n, pages in sorted(groups.items())}


class OCR:
    def __init__(self, max_tokens, loop_limit):
        self.max_tokens = max_tokens
        self.loop_limit = loop_limit
        self.model = self.processor = None

    def run(self, pages):
        """OCR pages in one request. Returns (text, last GenerationResult, guard, looped).

        Generation is abandoned as soon as the n-gram guard has had to block a repeat more
        than loop_limit times: by then the model is stuck in a loop it is only varying.
        """
        if self.model is None:  # load lazily, so a run with nothing to do starts instantly
            print(f"Loading {MODEL} ...", flush=True)
            self.model, self.processor = load(MODEL)
        guard = NoRepeatNGram(NGRAM_SIZE, 1024 if len(pages) > 1 else 128)
        prompt = apply_chat_template(self.processor, self.model.config, PROMPT, num_images=len(pages))
        tokenizer = getattr(self.processor, "tokenizer", self.processor)
        tokenizer.stopping_criteria.reset(self.model.config.eos_token_id)  # as generate() does

        text, last, looped = "", None, False
        for response in stream_generate(
            self.model,
            self.processor,
            prompt,
            image=[str(p) for p in pages],
            max_tokens=self.max_tokens,
            temperature=0.0,
            logits_processors=[guard],
        ):
            if response.is_draft:
                continue
            text += response.text
            last = response
            if guard.banned_steps > self.loop_limit:
                looped = True
                break
        clean_output = getattr(self.processor, "clean_output", None)
        if callable(clean_output):
            text = clean_output(text)
        return text, last, guard, looped


def split_pages(text):
    """Split OCR output into per-page chunks, each starting with its <PAGE> marker."""
    head, *rest = text.split("<PAGE>")
    pages = ["<PAGE>" + r for r in rest]
    if pages and head.strip():
        pages[0] = head + pages[0]
    return pages


def ocr_pages(ocr, pages, log):
    """OCR pages in as few requests as possible, recovering from pages that derail the model.

    When a request returns fewer pages than it was given (the model looped and then stopped,
    or the loop was cut off), the pages before the failure are kept, the failed page is
    redone on its own, and a new request starts at the page after it.
    Returns (text, number of pages flagged as bad).
    """
    out, bad, i = [], 0, 0
    while i < len(pages):
        chunk = pages[i:]
        text, last, guard, looped = ocr.run(chunk)
        got = split_pages(text)
        span = f"{chunk[0].name} .. {chunk[-1].name}" if len(chunk) > 1 else chunk[0].name
        tokens = last.generation_tokens if last else 0
        log.append(
            f"request {span} ({len(chunk)} pages): {len(got)} pages returned, "
            f"prompt {last.prompt_tokens if last else 0} / generated {tokens} tokens, "
            f"guard blocked {guard.banned_steps}, "
            + ("abandoned as a loop" if looped else f"finish {last.finish_reason if last else None}")
        )
        hit_max = tokens >= ocr.max_tokens
        if len(got) >= len(chunk) and not looped and not hit_max:
            out.extend(got)
            break

        if len(chunk) == 1:
            # The page already ran on its own; keep what there is and flag it.
            out.extend(got or [text])
            bad += 1
            reason = "looped" if looped else "hit max tokens" if hit_max else "no <PAGE> marker"
            log.append(f"  WARNING: {chunk[0].name} {reason} on its own; kept anyway, check it by hand")
            i += 1
            continue

        # The last page returned is where things went wrong (or never started), so drop it.
        good = max(len(got) - 1, 0)
        out.extend(got[:good])
        failed = i + good
        log.append(f"  kept {good} pages, redoing {pages[failed].name} on its own")
        text, last, guard, looped = ocr.run([pages[failed]])
        got = split_pages(text)
        tokens = last.generation_tokens if last else 0
        ok = len(got) == 1 and not looped and tokens < ocr.max_tokens
        log.append(
            f"request {pages[failed].name} (1 page): {'ok' if ok else 'FAILED'}, "
            f"generated {tokens} tokens, guard blocked {guard.banned_steps}"
        )
        if not ok:
            bad += 1
            log.append(f"  WARNING: {pages[failed].name} also failed on its own; kept anyway, check it by hand")
        out.extend(got or [text])
        i = failed + 1
    return "".join(out), bad


def run_batch(ocr, doc_dir, n, pages):
    name = doc_dir.name
    part = doc_dir / f"{name}.{n}.part"
    if part.exists() and part.stat().st_size > 0:
        print(f"  {part.name}: exists, skipping", flush=True)
        return

    print(f"  {part.name}: OCR {pages[0].name} .. {pages[-1].name} ({len(pages)} pages)", flush=True)
    log = [f"pages: {pages[0].name} .. {pages[-1].name} ({len(pages)})"]
    text, bad = ocr_pages(ocr, pages, log)
    found = text.count("<PAGE>")
    if found != len(pages):
        log.append(f"WARNING: {found} <PAGE> markers for {len(pages)} pages")
    (doc_dir / f"{name}.{n}.log").write_text("\n".join(log) + "\n")
    for line in log:
        if "WARNING" in line or line.startswith("  kept"):
            print(f"  {part.name}: {line.strip()}", file=sys.stderr, flush=True)

    # Write to a temp file and rename, so an interrupted run never leaves a partial .part.
    tmp = part.with_suffix(".part.tmp")
    tmp.write_text(text)
    os.replace(tmp, part)


def process_dir(ocr, doc_dir):
    print(f"{doc_dir.name}:", flush=True)
    groups = batches(doc_dir)
    for n, pages in groups.items():
        run_batch(ocr, doc_dir, n, pages)
    parts = [doc_dir / f"{doc_dir.name}.{n}.part" for n in groups]
    out = doc_dir / f"{doc_dir.name}.ou.txt"
    out.write_text("".join(p.read_text() for p in parts))
    print(f"  {out.name}: joined {len(parts)} parts", flush=True)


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
    args = ap.parse_args()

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

    ocr = OCR(args.max_tokens, args.loop_limit)
    for d in dirs:
        process_dir(ocr, d)


if __name__ == "__main__":
    main()
