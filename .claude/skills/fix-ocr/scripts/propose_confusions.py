#!/usr/bin/env python3
r"""Propose a reading for an OCR-damaged token from the confusion matrix.

The eye read is the budget. On `ONS_176` it spent itself on 374 plain letter
confusions drawn from a handful of families, each recurring dozens of times
(#391). The same families turned up independently on `ONS_175` and `ONS_178`,
read by agents that never saw each other's output. That repetition is what
makes a table rather than a hunch.

This screen turns that table into a worklist with a pre-filled answer. It names
a candidate only where the matrix licence is narrow enough to be checkable
without pixels:

    SPELL population   cspell rejects the whole token. The gates are the ones
                       #391 measured: the edit is a known confusion in the
                       table, exactly one candidate is in the corpus lexicon,
                       and the original is not a cspell word (it is in the
                       unknown list by construction). 355 distinct words /
                       1,370 occurrences / 82 files at the measurement.

    SHAPE population   cspell cannot see the damage because it splits on it
                       before lookup (#397): `kuru5`, `kuru$`, `kuru§`, `f1g`,
                       `c0in`, `m0dern`. The gate is the token's shape, the
                       candidate's corpus attestation, and the original not
                       being attested above the lexicon floor. This is the
                       population the first design could not reach, and
                       `kuru5 -> kuruş` is its worked case.

`tifl -> till` and `karn -> kam` are expected to be wrong in the list. That is
not a defect in the screen: it is why the output is a worklist and not a
batch. A finding read and rejected retires through the vocabulary every other
screen uses -- a dictionary addition for a legitimate rare word, `source-typo`
or `glyph-ok` for a word the page really prints, `script-*` for a legend.
Those markers and `docs/exceptions.tsv` are read before a proposal is offered,
so a verdict already reached is not asked for twice.

Nothing here writes a Markdown file. `edits` reads an adjudicated TSV and
emits an `apply_edits.py` batch; the judge still runs it.

    propose_confusions.py scan ONS_202
    propose_confusions.py rows ONS_202
    propose_confusions.py corpus --out proposals.tsv
    propose_confusions.py edits ONS_202 verdicts.tsv
    propose_confusions.py calibrate

The `rows` command is `survey.py`'s dialect and is also shaped for
`crop_sheets.py` (file, label, anchor). It is not a batch: a one-character
substitution between two dictionary words is not evidence, and a case change
needs a render (`fix-ocr`'s Hard constraints) even where the candidate is
right.
"""
import argparse
import collections
import csv
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "shared"))

import confusions  # noqa: E402 -- after the path insert
import detect_rare_clusters as RC  # noqa: E402
try:
    import exceptions as exceptions_tsv  # noqa: E402
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None

MD_DIR = RC.MD_DIR
REPO = RC.REPO

# The token shape this screen reads. It is RC.WORD_RE plus the three marks
# #397 measured as standing for a letter in this corpus: `$`, `§` and `?`.
# A digit is already in RC.WORD_RE. The marks are what let `kuru5`, `kuru$`,
# `kuru§` and `kuru?` be read as one token at all; every other word screen
# splits them before cspell sees them.
TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ɏĀ-ſ'’$§?]+")

# The marks a SHAPE proposal may repair. `?` is deliberately here and its
# rule is marked weak in `confusions.tsv`: a real sentence-ending question
# mark has the same tail, and #397 measured that signature as mixed.
MARK_CHARS = set("$§?")
FENCE_RE = re.compile(r"```.*?```", re.S)
CODE_RE = re.compile(r"`[^`\n]*`")

# The lexicon floor. #391 measured 20: a token seen 20 times in this corpus is
# vocabulary, below it is a candidate for either damage or an undictionaried
# name. It is a floor on the *candidate*; the original has its own test below.
LEXICON_MIN = 20

Finding = collections.namedtuple(
    "Finding", "file line token candidate rule tier needs_render "
               "orig_count cand_count context")


def load_text(stem):
    """The file with markers, images, tags, code and attributes blanked.

    `RC.load` does the first four; code is ours and is never edited, so it is
    blanked here rather than in the shared helper. Blanking preserves newlines,
    so line numbers stay true.
    """
    text = RC.load(MD_DIR / f"{stem}.md")
    return CODE_RE.sub(RC.blank, FENCE_RE.sub(RC.blank, text))


def has_damage_char(token):
    """A token carrying a letter and a digit or one of the three marks."""
    return (any(c.isalpha() for c in token)
            and any(c.isdigit() or c in MARK_CHARS for c in token))


def shape_damaged(token):
    """A letter run where a digit or odd mark stands *inside* the word.

    The difference from `has_damage_char` is position, and it is the whole
    reason the first corpus run was unusable. `kuru5`, `c0in`, `m0dern` and
    `f1g` put the damage between letters, or at the end of a word long enough
    for the mark to be a substitution. `H4`, `4f`, `E5`, `1V`, `5c` and `B1a`
    are catalogue and coin codes: a one- or two-letter stem with a number
    attached. Counting those as damage proposed 154 repairs of `a -> 4` and
    142 of `i -> 1` on `IS_015`'s legends alone. They are not the population
    #391 measured, and a matrix that reads them is a batch, not a worklist.

    `kuruş` is not damaged: `ş` is a letter. A bare number has no letter and
    is not a word.
    """
    if not has_damage_char(token):
        return False
    letters = sum(c.isalpha() for c in token)
    # A two-letter stem with a number attached is the catalogue-code shape
    # (`B1a`, `H4`, `A5a`). The measured damage words are longer: `c0in` is
    # the shortest at three letters.
    if letters < 3:
        return False
    for i, c in enumerate(token):
        if not (c.isdigit() or c in MARK_CHARS):
            continue
        before = token[:i]
        after = token[i + 1:]
        if before and after and any(x.isalpha() for x in before) \
                and any(x.isalpha() for x in after):
            return True
        if not after and sum(x.isalpha() for x in before) >= 3:
            return True
    return False


def token_is_word(token):
    """Whether a token may be trusted as vocabulary in the lexicon.

    Any token carrying a digit or a mark is excluded, whatever its shape. A
    frequent damaged form is how `clean-dictionary`'s defect (#305) would
    arrive here: it would teach the lexicon its own spelling and then defend
    it. `vv` has no damage char, which is exactly why the Russian `вв.`
    survives.
    """
    return any(c.isalpha() for c in token) and not has_damage_char(token)


def latin_token(token):
    """Whether every letter in the token is Latin.

    The matrix is Latin glyphs. A token of Arabic or Greek letters is another
    skill's finding, and is counted blind here rather than guessed at.
    """
    for c in token:
        if c.isalpha() and "LATIN" not in unicodedata.name(c, ""):
            return False
    return True


def population_of(token, unknown):
    """`SPELL`, `SHAPE` or None.

    SHAPE first, because cspell can pass `kuru5` (it sees `kuru`) and a token
    whose damage is a mark is not evidence for the SPELL gates.
    """
    if shape_damaged(token):
        return "SHAPE"
    if token in unknown:
        return "SPELL"
    return None


COUNT_CACHE = RC.CACHE / "proposal-counts.tsv"


def _read_counts(oracle):
    """The cached corpus counts, or None when the oracle or corpus moved."""
    if not COUNT_CACHE.is_file():
        return None
    counts, canon, meta = collections.Counter(), {}, {}
    for line in COUNT_CACHE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            parts = line[1:].split()
            if len(parts) == 2:
                meta[parts[0]] = parts[1]
            continue
        key, n, surface = line.split("\t")
        counts[key] = int(n)
        canon[key] = surface
    if (meta.get("oracle") != oracle
            or meta.get("corpus") != RC.corpus_hash(RC.stems())):
        return None
    return counts, canon


def _write_counts(oracle, counts, canon):
    COUNT_CACHE.parent.mkdir(parents=True, exist_ok=True)
    rows = [f"# oracle {oracle}", f"# corpus {RC.corpus_hash(RC.stems())}"]
    rows += [f"{key}\t{n}\t{canon.get(key, key)}"
             for key, n in sorted(counts.items())]
    COUNT_CACHE.write_text("\n".join(rows) + "\n", encoding="utf-8")


def corpus_counts(oracle, want=None):
    """`(counts, canon, cached)`: lowercased counts, surface spellings, cache.

    The counts are lowercased and include damaged forms, because the SHAPE
    gate needs to know that `kuru5` occurs once while `kuruş` occurs 49 times.
    The surface map keeps the spelling the corpus actually prints, so a
    lowercased lexicon hit for `july` does not turn `luly` into `july` when the
    page spells it `July`. The canonical spelling is the most frequent surface
    form; ties keep the first met.

    The aggregate is cached because `survey.py` invokes the screen once per
    file. Rebuilding it from 267 cache files on every invocation cost ten
    seconds a row; the corpus hash is what makes the one-file cache safe.
    """
    want = RC.stems() if want is None else list(want)
    cached = RC.ensure_cached(want, oracle)
    got = _read_counts(oracle)
    if got is not None:
        return got[0], got[1], cached

    everything = (cached if want == RC.stems()
                  else RC.ensure_cached(RC.stems(), oracle))
    counts = collections.Counter()
    surfaces = collections.Counter()
    for known, unknown in everything.values():
        for token, n in known.items():
            counts[token.lower()] += n
            surfaces[token] += n
        for token, n in unknown.items():
            counts[token.lower()] += n
            surfaces[token] += n
    canon, canon_n = {}, {}
    for token, n in surfaces.items():
        key = token.lower()
        if n > canon_n.get(key, 0):
            canon[key] = token
            canon_n[key] = n
    _write_counts(oracle, counts, canon)
    return counts, canon, cached


def lexicon_of(counts, min_count=LEXICON_MIN):
    """The words a candidate may be validated against."""
    return {word: n for word, n in counts.items()
            if n >= min_count and token_is_word(word)}


def rule_is_weak(rule):
    """`?` is the one mark whose tail a real sentence also has (#397)."""
    return rule.frm == "?" or "weak" in rule.source.lower()


def rule_allowed(rule, frm, to, population):
    """Whether a rule may fire in this population at this direction.

    The one-character rules the proposer still reads are the specific #391
    families (`v -> y`, `t -> f`, `i -> j`, initial `l -> I/J/j`), not the
    generic legacy swaps (`i -> l`, `n -> r`, `h -> b`), which are `scope`
    `words` in the table. That is why there is no length filter here: the
    table, not a frequency guess, is what keeps the noisy one-character rules
    out. `obiects -> objects` is a one-character repair and is exactly what
    the issue asked for.
    """
    if population == "SPELL":
        return rule.kind != "mark"
    # SHAPE: the substituted characters have to be the damage cspell missed.
    return any(c.isdigit() or c in MARK_CHARS for c in frm)


def candidates_for(token, rules, lexicon, canon, min_count, population):
    """`{candidate: rule}` for one token, before the uniqueness test.

    The candidate is written in the corpus's canonical surface spelling, not
    the mechanical substitution. Both matter: `luly` under `l -> J` is `July`,
    and `lournals` under `l -> j` is `journals`; without the surface lookup the
    lexicon (which is lowercased) would offer `july` for both.
    """
    out = {}
    for rule in rules:
        if len(token) < int(rule.min_len):
            continue
        for frm, to in confusions.substitutions(rule):
            if not rule_allowed(rule, frm, to, population):
                continue
            start = 0
            while True:
                i = token.find(frm, start)
                if i < 0:
                    break
                if rule.where == "start" and i != 0:
                    start = i + 1
                    continue
                if rule.where == "end" and i + len(frm) != len(token):
                    start = i + 1
                    continue
                candidate = token[:i] + to + token[i + len(frm):]
                candidate = canon.get(candidate.lower(), candidate)
                if (candidate != token
                        and not has_damage_char(candidate)
                        and lexicon.get(candidate.lower(), 0) >= min_count):
                    out.setdefault(candidate, rule)
                start = i + 1
    return out


def changes_case(token, candidate):
    """Whether the repair changes the token's capitalisation.

    `fix-ocr`'s Hard constraints make a case change a render question. The
    matrix may *propose* `luly -> July`, but the edit is not appliable without
    the page image, so the finding carries `needs_render`.
    """
    return token[:1].isupper() != candidate[:1].isupper()


def file_findings(stem, cached_entry, lexicon, counts, canon, rules,
                  min_count=LEXICON_MIN, with_weak=False):
    """`(findings, blind, total)` for one file.

    A finding is one `(line, token, candidate)`. `total` is the SPELL+SHAPE
    population; `blind` is the part of it the screen could not judge because
    it sits in an address or carries a non-Latin letter.
    """
    _known, unknown = cached_entry
    raw = RC.md_lines(stem)
    text = load_text(stem).split("\n")

    # The file's own spellings, used to settle an ambiguity the corpus cannot:
    # `kuru5` has two corpus-valid candidates, but ONS_202 spells it `kuruş`
    # 49 times and `kurus` never. That is the check SKILL.md already mandates
    # for a proper noun, applied to a candidate list.
    file_counts = collections.Counter()
    for line in text:
        for m in TOKEN_RE.finditer(line):
            file_counts[m.group(0).lower()] += 1

    findings, blind, total = [], 0, 0
    for lineno, (rawline, line) in enumerate(zip(raw, text), 1):
        settled = RC.settled(rawline)
        script_marked = bool(RC.SCRIPT_OK_RE.search(rawline))
        per_line = collections.OrderedDict()
        for m in TOKEN_RE.finditer(line):
            token = m.group(0)
            if not any(c.isalpha() for c in token):
                continue
            population = population_of(token, unknown)
            if population is None:
                continue
            total += 1
            if RC.in_address(line, m.start()) or not latin_token(token):
                blind += 1
                continue
            # A marker is a verdict already reached. `source-typo` is the one
            # that matters most here: it says the page prints the typo and the
            # matrix's plausible repair is wrong.
            if (token in settled or token.strip(RC.QUOTES) in settled
                    or RC.bare(token) in settled):
                continue
            if script_marked and (token.isupper() or not token.isascii()):
                continue
            # A SHAPE original attested above the floor is vocabulary, not a
            # damaged form (`vv` is the measured case). It is skipped here,
            # not proposed and then rejected.
            if population == "SHAPE" and counts.get(token.lower(), 0) >= min_count:
                continue
            candidates = candidates_for(
                token, rules, lexicon, canon, min_count, population)
            if len(candidates) > 1:
                # A mark repair is more specific than a letter repair: `kuru5`
                # is `kuruş`, not `kurus`, and the file's own `kuruş` count
                # says so. If several letter repairs remain, the file's own
                # spelling is the next tiebreak.
                marked = {c: r for c, r in candidates.items()
                          if r.kind == "mark"}
                if len(marked) == 1:
                    candidates = marked
            if len(candidates) > 1:
                in_file = [c for c in candidates
                           if file_counts.get(c.lower(), 0)]
                if len(in_file) == 1:
                    candidates = {in_file[0]: candidates[in_file[0]]}
            for candidate, rule in candidates.items():
                key = (token, candidate)
                if key not in per_line:
                    per_line[key] = [rule, len(candidates), 0]
                per_line[key][2] += 1

        for (token, candidate), (rule, n_candidates, occurrences) in per_line.items():
            if n_candidates > 1:
                tier = "AMBIGUOUS"
            elif rule_is_weak(rule):
                tier = "WEAK"
            else:
                tier = "PROPOSED"
            if tier == "WEAK" and not with_weak:
                continue
            findings.append(Finding(
                stem, lineno, token, candidate, rule, tier,
                changes_case(token, candidate),
                counts.get(token.lower(), 0),
                lexicon.get(candidate.lower(), 0),
                context_around(rawline, token)))
    return findings, blind, total


def all_findings(oracle, min_count=LEXICON_MIN, with_weak=False):
    """`(findings, lexicon, counts, blind, total)` over the corpus."""
    counts, canon, cached = corpus_counts(oracle)
    lexicon = lexicon_of(counts, min_count)
    rules = confusions.proposal_rules()
    findings, blind, total = [], 0, 0
    for stem in RC.stems():
        got, b, t = file_findings(stem, cached[stem], lexicon, counts, canon,
                                  rules, min_count, with_weak)
        findings.extend(got)
        blind += b
        total += t
    return findings, lexicon, counts, blind, total


def settle(findings, stem):
    """`(outstanding, excepted, stale)` against `docs/exceptions.tsv`."""
    if exceptions_tsv is None:
        return findings, [], []
    return exceptions_tsv.settle(
        findings, lambda f: f.token, "proposals", stem)


def context_around(line, token, width=60):
    """The line trimmed around `token` for a crop anchor."""
    i = line.find(token)
    if i < 0:
        return line.strip()[:width]
    start = max(0, i - width)
    end = min(len(line), i + len(token) + width)
    return ("..." if start else "") + line[start:end].strip() \
        + ("..." if end < len(line) else "")


def show(finding):
    rule = f"{finding.rule.frm}->{finding.rule.to}"
    flag = " NEEDS-RENDER" if finding.needs_render else ""
    return (f"{finding.file}:{finding.line}  {finding.token} => "
            f"{finding.candidate}  [{rule}]  orig {finding.orig_count}, "
            f"cand {finding.cand_count}  {finding.tier}{flag}")


def cmd_scan_or_rows(args, oracle):
    stem = pathlib.Path(args.stem).stem
    if not (MD_DIR / f"{stem}.md").is_file():
        print(f"no such file: {MD_DIR / (stem + '.md')}", file=sys.stderr)
        return 2
    counts, canon, cached = corpus_counts(oracle, want=[stem])
    lexicon = lexicon_of(counts, args.min_count)
    rules = confusions.proposal_rules()
    found, blind, total = file_findings(
        stem, cached[stem], lexicon, counts, canon, rules,
        args.min_count, args.weak)
    found, excepted, stale = settle(found, stem)

    if args.cmd == "rows":
        for f in found:
            label = (f"line {f.line} {f.token} => {f.candidate} "
                     f"[{f.rule.frm}->{f.rule.to}]")
            print(f"{f.file}\t{label}\t{f.context.replace(chr(9), ' ')}")
        if excepted:
            print(f"# excepted {len(excepted)} {stem}")
        print(f"# blind {blind} of {total} {stem}")
    else:
        for f in found:
            print(show(f))
        summary = collections.Counter(f.tier for f in found)
        print(f"\n{stem}: "
              + (" ".join(f"{k} {v}" for k, v in sorted(summary.items()))
                 or "clean")
              + (exceptions_tsv.summary(excepted) if exceptions_tsv else ""))
        print(f"{stem}: {blind} of {total} population tokens were not judged "
              f"(an address or a non-Latin token). A token with no candidate "
              f"is the `clusters` screen's worklist, not a blind spot.")
    if stale and exceptions_tsv is not None:
        exceptions_tsv.report_stale(stale)
    return 1 if found else 0


def cmd_corpus(args, oracle):
    findings, lexicon, counts, blind, total = all_findings(
        oracle, args.min_count, args.weak)
    out = open(args.out, "w", encoding="utf-8", newline="") if args.out else sys.stdout
    try:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["file", "line", "token", "candidate", "rule", "tier",
                         "needs_render", "orig_count", "cand_count",
                         "context"])
        for f in findings:
            writer.writerow([f.file, f.line, f.token, f.candidate,
                             f"{f.rule.frm}->{f.rule.to}", f.tier,
                             int(f.needs_render), f.orig_count, f.cand_count,
                             f.context.replace("\t", " ")])
    finally:
        if args.out:
            out.close()
    print(f"# lexicon {len(lexicon)} words at >={args.min_count}; "
          f"{len(findings)} findings; {blind} of {total} population tokens "
          f"blind", file=sys.stderr)
    return 1 if findings else 0


def cmd_calibrate(args, oracle):
    findings, lexicon, counts, blind, total = all_findings(
        oracle, args.min_count, with_weak=True)
    by_tier = collections.Counter(f.tier for f in findings)
    by_rule = collections.Counter(f"{f.rule.frm}->{f.rule.to}"
                                  for f in findings)
    files = len({f.file for f in findings})
    print(f"corpus lexicon   {len(lexicon)} words at >={args.min_count}")
    print(f"population       {total} tokens ({blind} blind)")
    print(f"proposals        {len(findings)} findings in {files} files")
    print("by tier          " + "  ".join(
        f"{k} {v}" for k, v in sorted(by_tier.items())))
    print("by rule")
    for rule, n in by_rule.most_common():
        print(f"  {rule:12s} {n}")
    return 0


def read_verdicts(path):
    """Rows of an adjudication TSV, keyed by (file, token, candidate)."""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        wanted = {"file", "token", "candidate", "verdict"}
        if not wanted <= set(reader.fieldnames or []):
            raise SystemExit(f"{path}: needs columns {sorted(wanted)}")
        for n, row in enumerate(reader, 2):
            verdict = (row.get("verdict") or "").strip().lower()
            if verdict not in ("accept", "reject", "defer", "rendered", ""):
                raise SystemExit(
                    f"{path}:{n}: verdict must be accept, reject, defer or "
                    f"rendered; got {verdict!r}")
            rows.append(row)
    return rows


def cmd_edits(args):
    stem = pathlib.Path(args.stem).stem
    path = MD_DIR / f"{stem}.md"
    if not path.is_file():
        print(f"no such file: {path}", file=sys.stderr)
        return 2
    rows = [r for r in read_verdicts(args.verdicts)
            if pathlib.Path(r.get("file", "")).stem == stem]
    accepted = collections.defaultdict(set)
    by_token = collections.defaultdict(set)
    for r in rows:
        verdict = (r["verdict"] or "").strip().lower()
        if verdict in ("accept", "rendered"):
            # Conservative default when the column is absent: a hand-made
            # verdicts file that does not say `needs_render=0` is treated as
            # a case/diacritic proposal, and `accept` is refused. The review
            # page copies the column from `corpus`, so this only bites a file
            # written from scratch.
            needs_render = str(r.get("needs_render", "1")).strip() != "0"
            if needs_render and verdict != "rendered":
                print(f"{r['token']} => {r['candidate']}: needs a render; "
                      f"record `rendered`, not `accept`", file=sys.stderr)
                return 2
            accepted[(r["token"], r["candidate"])].add(verdict)
            by_token[r["token"]].add(r["candidate"])
        elif verdict in ("reject", "defer"):
            accepted.setdefault((r["token"], r["candidate"]), set()).add(verdict)
            by_token[r["token"]].add(r["candidate"])
    mixed = [t for t, c in by_token.items() if len(c) > 1]
    if mixed:
        print(f"mixed candidates accepted or rejected for {', '.join(mixed)}; "
              f"split the verdicts file", file=sys.stderr)
        return 2
    for key, verdicts in list(accepted.items()):
        if len(verdicts) > 1:
            print(f"{key[0]} => {key[1]}: conflicting verdicts "
                  f"{sorted(verdicts)}", file=sys.stderr)
            return 2
    data = path.read_text(encoding="utf-8")
    for (token, candidate), verdicts in sorted(accepted.items()):
        if not (verdicts & {"accept", "rendered"}):
            continue
        n = data.count(token)
        if not n:
            print(f"{token}: no longer in {path}", file=sys.stderr)
            return 2
        print(f"{token} => {candidate} => {n}")
    if not any(v & {"accept", "rendered"} for v in accepted.values()):
        print(f"# no accepted rows for {stem}", file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd",
                    choices=("scan", "rows", "corpus", "edits", "calibrate"))
    ap.add_argument("stem", nargs="?")
    ap.add_argument("verdicts", nargs="?")
    ap.add_argument("--min-count", type=int, default=LEXICON_MIN,
                    help=f"corpus occurrences a candidate needs (default "
                         f"{LEXICON_MIN})")
    ap.add_argument("--weak", action="store_true",
                    help="include the `?`-mark tier, whose precision is not "
                         "measured yet")
    ap.add_argument("--out", help="corpus: write the TSV here")
    args = ap.parse_args()

    if args.cmd == "edits":
        if not args.stem or not args.verdicts:
            print("edits needs a stem and a verdicts TSV", file=sys.stderr)
            return 2
        return cmd_edits(args)
    if args.cmd == "calibrate":
        return cmd_calibrate(args, RC.oracle_hash())
    if args.cmd == "corpus":
        return cmd_corpus(args, RC.oracle_hash())
    if not args.stem:
        print(f"{args.cmd} needs a stem", file=sys.stderr)
        return 2
    return cmd_scan_or_rows(args, RC.oracle_hash())


if __name__ == "__main__":
    sys.exit(main())
