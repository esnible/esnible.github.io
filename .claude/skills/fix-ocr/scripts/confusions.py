#!/usr/bin/env python3
"""Load the OCR confusion matrix from `fix-ocr/confusions.tsv`.

One table, three consumers: `detect_word_disagreements.py` (the `words`
screen), `propose_confusions.py` (the `proposals` screen), and
`scripts/find_real_word_confusions.py` (the `flagWords` review tool). Each
asks the table a different question, so the filters live here rather than
being re-derived in three places:

    word_subs()      what the `words` screen's SHAPE tier matches. The
                     legacy rows only -- `scope` words/both, `where` any,
                     `kind` letter -- so widening the table for the proposer
                     does not silently move that screen's count.
    letter_pairs()   every letter substitution the row licenses, for the
                     real-word review tool. It does not care about position.
    proposal_rules() every row the proposer may use, with `where` and
                     `min_len` left for the caller to enforce.

`letter` and `case` rows are tried in both directions unless the row is
marked `oneway`; a `mark` row only in the direction written. See the TSV's
header for why, and for the rule that a one-character substitution between
two dictionary words is not evidence.

This module has no dependencies beyond the stdlib, so `scripts/` can import
it without pulling in a skill's cspell machinery.
"""
import collections
import pathlib

FIELDS = ("frm", "to", "where", "min_len", "kind", "scope", "source", "note",
          "oneway")
WHERE = ("any", "start", "end")
KIND = ("letter", "case", "mark")
SCOPE = ("words", "proposals", "review", "both")
ONEWAY = ("", "1", "yes", "true")
PATH = pathlib.Path(__file__).resolve().parent.parent / "confusions.tsv"

Rule = collections.namedtuple("Rule", FIELDS)


def load(path=None):
    """Every enabled row, in file order. Comments and blank lines are skipped."""
    path = pathlib.Path(path or PATH)
    rules = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split("\t")
        # `note` and `oneway` are optional: a row whose worked word is not
        # worth writing down ends after `source`, or after `note` with the
        # direction flag left off. Everything before `note` is required, so a
        # missing `where` or `scope` still fails loudly.
        while len(parts) < len(FIELDS):
            parts.append("")
        if len(parts) != len(FIELDS):
            raise SystemExit(
                f"{path}:{n}: expected {len(FIELDS)} tab-separated columns, "
                f"got {len(parts)}: {raw!r}")
        rule = Rule(*parts)
        if rule.where not in WHERE:
            raise SystemExit(f"{path}:{n}: where must be one of {WHERE}, "
                             f"got {rule.where!r}")
        if rule.kind not in KIND:
            raise SystemExit(f"{path}:{n}: kind must be one of {KIND}, "
                             f"got {rule.kind!r}")
        if rule.scope not in SCOPE:
            raise SystemExit(f"{path}:{n}: scope must be one of {SCOPE}, "
                             f"got {rule.scope!r}")
        if rule.oneway not in ONEWAY:
            raise SystemExit(f"{path}:{n}: oneway must be one of {ONEWAY}, "
                             f"got {rule.oneway!r}")
        try:
            int(rule.min_len)
        except ValueError:
            raise SystemExit(f"{path}:{n}: min_len must be an integer, "
                             f"got {rule.min_len!r}")
        if not rule.frm or not rule.to:
            raise SystemExit(f"{path}:{n}: from and to may not be empty")
        rules.append(rule)
    return rules


def _both(rule):
    """Both directions, for the consumers that are not proposing an edit."""
    yield rule.frm, rule.to
    if rule.kind != "mark":
        yield rule.to, rule.frm


def substitutions(rule):
    """`(from, to)` pairs the proposer may use, honouring `oneway`."""
    yield rule.frm, rule.to
    if rule.kind != "mark" and not rule.oneway:
        yield rule.to, rule.frm


def word_subs(rules=None):
    """`[(from, to)]` for `detect_word_disagreements.py`'s SHAPE tier.

    Exactly the legacy table: `kind` letter, `where` any, `scope` words or
    both, both directions. A row added for the proposer is invisible here, and
    `oneway` is a proposer instruction, so it does not narrow this count.
    """
    rules = load() if rules is None else rules
    return [(a, b) for r in rules
            if r.kind == "letter" and r.where == "any"
            and r.scope in ("words", "both")
            for a, b in _both(r)]


def letter_pairs(rules=None):
    """`[(from, to)]` for the real-word review tool, every letter row."""
    rules = load() if rules is None else rules
    return [(a, b) for r in rules
            if r.kind == "letter" and r.where == "any"
            for a, b in _both(r)]


def proposal_rules(rules=None):
    """Rows the proposer may use, positions and lengths still to be enforced."""
    rules = load() if rules is None else rules
    return [r for r in rules if r.scope in ("proposals", "both")]
