#!/usr/bin/env python3
"""Checks for the `fix-ocr` family's STALE marker report (#446).

`detect_headings.py` and `detect_section_heads.py` have said for a while that a
`head-ok` matching nothing is `STALE`. No screen in the `fix-ocr` family said
anything: five of them read `glyph-ok` / `source-typo` / `glyph-deferred`,
match it against the line it sits on, and failed that match in silence. A
later pass edits the token a marker names -- the ordinary outcome of a letters
pass, the token being the thing repaired -- so the verdict stops matching, the
finding comes back next run looking like one nobody ever read, and it buys a
second page read.

What is checked here is the part that would have shipped broken. #446's own
prescription was "report a marker whose token is not present on its own line",
and a marker's argument is drawn from four different sets:

| argument          | example               | whose                        |
|-------------------|-----------------------|------------------------------|
| a literal token   | `glyph-ok Farshi`     | all five                     |
| a finding label   | `glyph-ok WELD`       | `detect_confused_glyphs.py`  |
| a word tier       | `glyph-ok GLUE`       | `detect_word_disagreements`  |
| a trace name      | `glyph-ok caret`      | `detect_marker_noise.py`     |

A token-presence test calls every one of the last three stale, on files
somebody has already read -- and `glyph-ok` is shared by four of the five
screens, with no `page=` to say whose a marker is, so each would also report
its neighbours'. A report with known-false lines in it is a report readers
learn to skip. So every screen is checked twice over: that it reports the
token that is gone, and that it stays silent about the three vocabularies that
name a class rather than a token.

Pure functions over made-up text. No corpus, no PDF, no second encoding and no
spellchecker, so:

    python3 tools/test_marker_staleness.py
"""
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/fix-ocr/scripts"
sys.path.insert(0, str(SCRIPTS))

import marker_vocab as V                        # noqa: E402
import detect_rare_clusters as RC               # noqa: E402
import detect_confused_glyphs as CG             # noqa: E402
import detect_word_disagreements as WD          # noqa: E402
import detect_marker_noise as MN                # noqa: E402
import propose_confusions as PC                 # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL  {name}: got {got!r}, want {want!r}")
    else:
        print(f"  PASS  {name}")


def mark(name, arg, reason="read off the scan at 300dpi"):
    """A marker as the corpus writes one: argument, page, rect, reason."""
    return (f"<!-- {name} {arg} page=2 rect=1.0,2.0,3.0,4.0 "
            f"reason={reason} -->")


# --- the shared parse ------------------------------------------------------

def test_arguments():
    """What counts as a marker's argument, which all five answer the same way.

    The screens each match their own marker **unanchored**, so a verdict is
    honoured wherever on the line it sits. That looseness is fine for
    honouring -- a phantom settles a finding that was going to be reported
    anyway -- and wrong for reporting, which is what this parse is for.
    """
    ck("the argument, with its keywords left off",
       V.arguments(f"a word {mark('glyph-ok', 'Farshi')}"), ["Farshi"])
    ck("several arguments to one marker",
       V.arguments(mark("glyph-ok", "Fitwilliam Mueum,")),
       ["Fitwilliam", "Mueum"])
    ck("source-typo is read too",
       V.arguments(mark("source-typo", "occured")), ["occured"])
    # The failure this parse exists for: 146 of the corpus's first 160 STALE
    # lines were a word out of somebody's `reason=`.
    ck("a reason that quotes the marker's own name is not an argument",
       V.arguments(mark("glyph-ok", "tura",
                        "the page prints it; a glyph-ok elsewhere settles "
                        "the plural")),
       ["tura"])
    # `<!-- source-typo reason=... -->`: a verdict about the whole line, with
    # no argument at all. The screens' lookahead wants a space before
    # `reason=` and there is none to leave, so the reason reads as the
    # argument unless it is declined.
    ck("a marker with no argument yields none",
       V.arguments("<!-- source-typo reason=the page sets a word space "
                   "inside the plural of coin -->"), [])
    ck("a screen is asked only about the markers it reads",
       V.arguments(mark("glyph-deferred", "caret"),
                   ("glyph-ok", "glyph-deferred")), ["caret"])
    ck("and not about the ones it does not",
       V.arguments(mark("glyph-deferred", "caret"), ("glyph-ok",)), [])


def test_class_names():
    """The three vocabularies no screen reports, read from the screens.

    Copied here they would drift; `marker_vocab` imports `LABELS` and `TIERS`
    and reads `traces.tsv`, so a name added to any of the three is recognised
    with no edit to this file or to the four screens that must keep quiet
    about it.
    """
    names = V.class_names()
    ck("a finding label is a class", "WELD" in names, True)
    ck("so is every other one", set(CG.LABELS) <= names, True)
    ck("a word tier is a class", set(WD.TIERS) <= names, True)
    ck("a trace name is a class", "caret" in names, True)
    ck("a token is not", "Farshi" in names, False)


# --- detect_rare_clusters --------------------------------------------------

def test_rare_clusters():
    raw = [
        f"The dinar of {mark('glyph-ok', 'Tabaristan')} Tabaristan is gold.",
        f"A coin of {mark('glyph-ok', 'Ifrighids')} the Samanids is silver.",
        f"The {mark('glyph-ok', 'WELD')} AH648 dinar is gold and heavy.",
        f"The {mark('glyph-ok', 'GLUE')} AH648 dinar is gold and heavy.",
        f"The {mark('glyph-ok', 'caret')} AH648 dinar is gold and heavy.",
        f"A mint of {mark('glyph-ok', 'fig5')} Samarqand, in silver.",
    ]
    text = [RC.COMMENT_RE.sub(RC.blank, line) for line in raw]
    got = RC.stale_markers(raw, text)
    ck("a token still on the line is live", (1, "Tabaristan") in got, False)
    ck("a token the line has lost is STALE", got[:1], [(2, "Ifrighids")])
    ck("and it is the only one", len(got), 1)
    # Each of these would be a known-false line on a file somebody has read.
    ck("a finding label is not this screen's to judge",
       [a for _, a in got if a == "WELD"], [])
    ck("nor a word tier", [a for _, a in got if a == "GLUE"], [])
    ck("nor a trace name", [a for _, a in got if a == "caret"], [])
    # This screen's own rule sends a token carrying a digit to
    # `detect_confused_glyphs.py`, so it was never going to honour `fig5`.
    ck("nor an argument it could not have scored",
       [a for _, a in got if a == "fig5"], [])


# --- propose_confusions ----------------------------------------------------

def test_propose_confusions():
    """The same report, under this screen's own notion of a token.

    `TOKEN_RE` admits `$`, `§` and `?` where `RC.WORD_RE` does not, so
    `glyph-ok kuru5` is a token argument here and a digit-bearing one -- not
    this screen's business -- to the cluster screen. That the two disagree is
    why the report lives in each screen rather than in one shared matcher
    (#445 is where the vocabulary gets unified, if it does).
    """
    raw = [
        f"The {mark('glyph-ok', 'kuru5')} kuru5 of 1255 is silver.",
        f"The {mark('glyph-ok', 'kuru5')} akce of 1255 is silver.",
        f"The {mark('glyph-ok', 'WELD')} akce of 1255 is silver.",
    ]
    text = [RC.COMMENT_RE.sub(RC.blank, line) for line in raw]
    got = PC.stale_markers(raw, text)
    ck("a marked token this screen can see is live",
       (1, "kuru5") in got, False)
    ck("one it cannot is STALE", got, [(2, "kuru5")])


# --- detect_word_disagreements ---------------------------------------------

def test_word_disagreements():
    raw = [
        f"The dinar of {mark('glyph-ok', 'Tabaristan')} Tabaristan is gold.",
        f"A coin of {mark('source-typo', 'occured')} the Samanids is silver.",
        f"The {mark('glyph-ok', 'GLUE')} Elephant/ Bull reverse type.",
        f"The {mark('glyph-ok', 'WELD')} Elephant/ Bull reverse type.",
    ]
    text = [WD.COMMENT_RE.sub(lambda m: " " * len(m.group(0)), line)
            for line in raw]
    got = WD.stale_markers(raw, text)
    ck("a token still on the line is live", (1, "Tabaristan") in got, False)
    ck("a token the line has lost is STALE", got, [(2, "occured")])
    ck("its own tier name is not a missing token",
       [a for _, a in got if a == "GLUE"], [])
    ck("nor another screen's label",
       [a for _, a in got if a == "WELD"], [])


# --- detect_confused_glyphs ------------------------------------------------

def test_confused_glyphs():
    """Substring containment, which is the weakest thing the eight tiers here
    have in common -- every tier cuts its token out of the line, and `emit`
    compares it with `tok in settled`, so an argument the line does not
    contain can never equal one. Erring weak keeps every reported line
    certain."""
    text = "\n".join([
        f"The dinar {mark('glyph-ok', 'DEPARTMENTS')} DEPARTMENTS - CALCUTTA",
        f"The dinar {mark('glyph-ok', 'DEPARTMFN')} DEPARTMENTS - CALCUTTA",
        f"A weld of {mark('glyph-ok', 'WELD')} AH648 in the margin",
        f"A trace of {mark('glyph-ok', 'caret')} AH648 in the margin",
        f"A typo of {mark('source-typo', 'occured')} AH648 in the margin",
    ])
    got = CG.stale_markers(text)
    ck("a token still on the line is live", (1, "DEPARTMENTS") in got, False)
    ck("a token the line has lost is STALE", got, [(2, "DEPARTMFN")])
    ck("its own label is live -- the §2b regression guard",
       [a for _, a in got if a == "WELD"], [])
    ck("another screen's trace is not its business",
       [a for _, a in got if a == "caret"], [])
    # `_glyph_ok` reads `glyph-ok` alone, so a `source-typo` is a verdict this
    # screen never consults and is not its to call stale.
    ck("nor a marker name it does not read",
       [a for _, a in got if a == "occured"], [])


# --- detect_marker_noise ---------------------------------------------------

def test_marker_noise():
    """Here the vocabulary inverts: a trace name is the *subject*, and a token
    is the foreign word. So the gate is positive -- an argument `traces.tsv`
    can resolve -- rather than `class_names()`, which would silence the only
    arguments this screen reads."""
    raw = "\n".join([
        f"A footnote {mark('glyph-deferred', 'caret')} of 4^0 in the margin",
        f"A footnote {mark('glyph-deferred', 'caret')} of 400 in the margin",
        f"A dinar of {mark('glyph-ok', 'Farshi')} Farshi, 400, in the margin",
        f"A dinar of {mark('glyph-ok', 'WELD')} AH648 in the margin",
    ])
    got = MN.stale_markers(raw)
    ck("a trace still on the line is live", (1, "caret") in got, False)
    ck("a trace the line has lost is STALE", got, [(2, "caret")])
    # The failure this gate exists for: `SETTLE_RE` reads every `glyph-ok` in
    # the file, token markers included, and reporting those put 126 STALE
    # lines on ONS_163 alone the first time this was asked.
    ck("a word screen's token is not this screen's to judge",
       [a for _, a in got if a == "Farshi"], [])
    ck("nor a finding label", [a for _, a in got if a == "WELD"], [])


# --- the report reaches stderr, in every mode ------------------------------

def enclosing_blocks(src, needle):
    """The `if`/`for`/`try` headers a line sits inside, outermost first.

    Walks up from the line, keeping every header at a strictly smaller
    indentation than the last one kept. That is what tells "printed in every
    mode" from "printed in one of them" without running five screens over a
    corpus, five modes apiece.
    """
    lines = src.split("\n")
    at = next(i for i, ln in enumerate(lines) if needle in ln)
    depth = len(lines[at]) - len(lines[at].lstrip())
    out = []
    for i in range(at - 1, -1, -1):
        ln = lines[i]
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        indent = len(ln) - len(ln.lstrip())
        if indent >= depth:
            continue
        depth = indent
        head = ln.strip()
        if head.split(" ")[0].rstrip(":") in (
                "if", "elif", "else", "for", "while", "with", "try",
                "except", "def"):
            out.append(head)
        if indent == 0:
            break
    return list(reversed(out))


SCREENS = (("clusters", "detect_rare_clusters.py"),
           ("glyphs", "detect_confused_glyphs.py"),
           ("words", "detect_word_disagreements.py"),
           ("markers", "detect_marker_noise.py"),
           ("proposals", "propose_confusions.py"))


def test_every_mode():
    """stderr, and in every mode -- the other half of the design.

    stdout is read by machine: `survey.py` counts every non-`#` line of a
    `rows` run as a finding needing a page crop, and `crop_sheets.py` would
    try to crop one. A STALE line on stdout would move a `docs/screens.tsv`
    count, which is the one thing this change may not do. And a mode that
    writes the file is the one that most wants the warning, since it is about
    to rewrite the text a dead verdict is attached to.
    """
    for name, filename in SCREENS:
        src = (SCRIPTS / filename).read_text(encoding="utf-8")
        ck(f"{name}: the report is emitted", "STALE   marker" in src, True)
        line = next(ln for ln in src.split("\n") if "STALE   marker" in ln)
        where = src[src.index(line):]
        ck(f"{name}: to stderr",
           "file=sys.stderr" in where[:len(line) + 200], True)
        guards = [b for b in enclosing_blocks(src, "STALE   marker")
                  if b.startswith(("if ", "elif ")) and
                  ("cmd" in b or "mode" in b)]
        ck(f"{name}: under no mode test", guards, [])


def test_end_to_end():
    """Two of the five run for real, in every mode each has.

    `detect_confused_glyphs.py` and `detect_marker_noise.py` take a path, so
    they can be run over a made-up file with nothing stubbed -- no corpus, no
    second encoding, no profile. The other three read `jons/` by stem and a
    cached oracle, and are checked above at the one place a mode could be
    attached. What is proved here is the whole claim end to end: the STALE
    line is on stderr, stdout is untouched, and the mode makes no difference.
    """
    body = "\n".join([
        f"A footnote {mark('glyph-deferred', 'caret')} of 400 in the margin",
        f"The dinar {mark('glyph-ok', 'DEPARTMFN')} DEPARTMENTS - CALCUTTA",
        "",
    ])
    tmp = pathlib.Path(tempfile.mkdtemp()) / "T.md"
    tmp.write_text(body, encoding="utf-8")
    runs = (("glyphs", "detect_confused_glyphs.py",
             ("scan", "rows"), ["--skip", "PUNCT", "--skip", "VARIANT"]),
            ("markers", "detect_marker_noise.py", ("scan", "rows"), []))
    for name, filename, modes, extra in runs:
        for mode in modes:
            p = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / filename), mode,
                 str(tmp)] + extra,
                capture_output=True, text=True)
            ck(f"{name} {mode}: STALE on stderr",
               "STALE   marker" in p.stderr, True)
            ck(f"{name} {mode}: and nothing on stdout",
               "STALE" in p.stdout, False)


def main():
    test_arguments()
    test_class_names()
    test_rare_clusters()
    test_propose_confusions()
    test_word_disagreements()
    test_confused_glyphs()
    test_marker_noise()
    test_every_mode()
    test_end_to_end()
    print()
    if FAILED:
        print(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
