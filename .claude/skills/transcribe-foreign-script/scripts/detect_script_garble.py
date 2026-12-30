#!/usr/bin/env python3
"""Find foreign-script OCR garble in `jons/` Markdown files and help locate +
render the corresponding PDF page so it can be read visually.

pdfmd's `--lang eng+ara` pass reads Arabic, Devanagari, and Chinese-character
legends about as well as it reads bordered tables -- which is to say, not at
all reliably. Three failure shapes show up in this corpus:

  1. A raw run of non-Latin codepoints left sitting in otherwise-English
     prose or in a line pdfmd mistook for a heading (IS_004 line 92 before
     this was fixed: `# \\| كبر شأه em  eA  po  kj,ix`).
     Nothing marks these -- they just look like noise.
  2. A `<!-- OCR: ... -->` placeholder a previous pass already left, saying
     the source PDF is needed -- without anyone having actually opened it.
     68 of the corpus's ~148 `<!-- OCR: -->` comments mention script/legend/
     translit/mirror/glyph keywords and are candidates for a second look now
     that this skill exists.
  3. The same legend read as *Latin* letters rather than as script, so a
     codepoint test cannot see it at all (ONS_158 line 199:
     `<(^ ^,>4JU / ^\\ ^^\\y J / **diij-oooi ( o b v )**`). That is the LATIN
     verdict below -- a lead, not a verdict, and kept out of the exit status.
  4. The same again, but with the Latin letters too sparse for LATIN's
     consecutive-run test and the carets heaped up instead (ONS_159 line 442:
     `Obverse in the field AJ Ay;, *^/o^^j* AUI/ÜI AJI ^/j`). That is the
     CARET verdict -- also a lead, also out of the exit status. 145 of them
     in 35 files, against LATIN's 79 in 31.
  5. The same again, but printed *inside* a paragraph of English rather than
     on a line of its own, which defeats LATIN and CARET together because
     both of them measure the line (ONS_171 line 2715: `...with the legend
     j JJ ^ p^j j "dirhem of the highest quality"...`). That is the INLINE
     verdict -- a lead, out of the exit status. 322 spans in 43 files.
  6. The same again, found not in our Markdown at all but by asking a second
     OCR of the same PDF: where it has foreign codepoints and we have none,
     pdfmd read the script as Latin and the other pass did not. That is the
     SCRIPT verdict -- a lead, out of the exit status, and reported only for
     the files that have a `<stem>.ou.md`.
  7. Greek read as its *Latin lookalikes* -- A for Lambda and Delta, Z for
     Sigma, n for Omega and Pi -- which every verdict above misses at once
     because the result is pronounceable and looks like clean English
     (#294: a file screened exit 0 with twenty of them in it; `MENANAPOY`
     is MENANDROU). The signal is a token drawn only from `AEHIKMNOPTXYZ`
     with a Greek case ending on it or a second such token beside it. That
     is the GREEK verdict -- a lead, out of the exit status. 109 spans in
     36 files, 70 of them not reported by any other verdict.
  8. A raw display-font glyph code with no foreign codepoint in it at all --
     `##?p\\pm` on ONS_233 p23, which is ArabicWeb's `?p\u00b1` and reads
     `\u0639\u0632`. Verdicts 1-7 all read our own Markdown and all miss it
     for a different reason; this one asks the PDF which spans are set in a
     broken display font, so a token of one still standing in our text is a
     code nobody decoded. That is the CODES verdict -- a `rows` population
     only (it opens every page, so it is minutes rather than seconds and does
     not belong in `screen`), and it exits 2 where the PDF sets no such font,
     because a file it could not ask has not been measured clean. 37 findings
     in 6 files; 16 of 267 files are reachable at all (#434).

Usage:
    detect_script_garble.py screen IS_001 [IS_002 ...]     # Tier 0
    detect_script_garble.py rows ONS_171                   # survey.py `script` row
    detect_script_garble.py rows ONS_228 --only CODES      # survey.py `codes` row
    detect_script_garble.py locate IS_004 --line 92        # Tier 1a
    detect_script_garble.py render IS_004 --page 4                 # Tier 1b
    detect_script_garble.py spellcheck "اکبر شاه"           # Tier 2 helper
    detect_script_garble.py stoplist                       # regenerate GREEK_KNOWN
    detect_script_garble.py check-markers [ONS_140 ...]     # verify figure/script page=N markers

Requires PyMuPDF (no OCR/vision libraries -- reading the render is a job for
a vision-capable model, not this script) and, for `spellcheck` and
`stoplist`, `cspell` on PATH (npm install --global cspell -- see fix-ocr's own setup).
"""
import argparse
import bisect
import difflib
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import textwrap
import unicodedata

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24.3
except ImportError:  # older PyMuPDF only exposes the legacy `fitz` name
    try:
        import fitz
    except ImportError as exc:  # pragma: no cover
        sys.exit(f"missing dependency: {exc}. Needs PyMuPDF.")

# Shared with crop_sheets.py: how much DPI a scan can actually supply, and what
# a render costs once the vision budget has downscaled it. See its docstring --
# the short version is that a full page caps out far below its native DPI, so
# rendering one at 900 buys nothing, while over-rendering a *crop* pays full
# price for interpolation.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
try:
    import render_budget
except ImportError:  # pragma: no cover -- keep render usable if shared/ moves
    render_budget = None

# MuPDF writes a dead font, a broken cmap or a bad stream length to
# *stdout*, where `survey.py` counts it as one more finding (#316).
# Display off; the buffer is re-emitted on stderr, where it belongs.
from mupdf_quiet import drain, quiet     # noqa: E402 -- after the path insert
# The second witness for `check-markers`: `page-start` boundaries, written by
# word-level alignment and already in 261 of the files. Optional, because a
# checkout without them still screens for everything else.
try:
    import page_markers                 # noqa: E402 -- after the path insert
except SystemExit:                      # it exits on a missing PyMuPDF
    page_markers = None
quiet()

# ONS_ARCHIVE_DIR overrides the default checkout-relative path -- set it when
# the ons-website PDFs live somewhere else on this machine (they come from
# the private esnible/ons-website repo, not this one, so the path varies).
PDF_DIR = pathlib.Path(
    os.environ.get("ONS_ARCHIVE_DIR", "~/personal/src/ons-website/static/archive")
).expanduser()
if not PDF_DIR.is_dir():
    print(f"warning: PDF archive {PDF_DIR} does not exist -- set ONS_ARCHIVE_DIR "
          "to the ons-website static/archive checkout", file=sys.stderr)
REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
MD_DIR = REPO_ROOT / "jons"
CSPELL_CONFIG = REPO_ROOT / "cspell.config.yaml"

# Unicode blocks, in two sets, because the two codepoint verdicts have
# opposite economics and used to share one list (#294). Which set a script
# belongs in is not a question about the script but about which verdict can
# afford to be wrong about it.
#
# RAW_BLOCKS -- what `RAW` *presumes* against, reading our own text alone: a
# run of one of these is garble until a marker says otherwise. A script this
# corpus letters on coins belongs here; a script it merely quotes in a
# bibliography does not, because there the presumption is wrong every time.
# Hebrew is in it not because the corpus discusses Hebrew coins but because it
# shares blocks with Arabic in some OCR fonts' confusion tables.
#
# SCRIPT_BLOCKS -- what the `SCRIPT` verdict *compares* across. It fires only
# where the second encoding has script and we have none, so script we carry
# correctly appears in both encodings and never fires; a Russian bibliography
# cannot cost it anything, and width is close to free. It is a superset of
# RAW_BLOCKS and the two must never be swapped at a call site: see the note
# above each use.
#
# Cyrillic is the pair that forced the split. Every sample in the corpus is
# Russian bibliography, so in `RAW` it would be 2,477 runs of pure noise
# -- but `ONS_197` holds 104 Cyrillic runs against our zero, an entire Russian
# bibliography we dropped, so in `SCRIPT` it earns its place. Georgian is in
# neither yet: it is genuinely a coin-legend script here (`ONS_198`'s
# Asomtavruli table) but not one of its 16 files has a second encoding, so
# `SCRIPT` gains nothing from it today while `RAW` would cost ~2,000
# bibliography findings. Revisit if those files ever get one.
RAW_BLOCKS = {
    # Arabic + Supplement + Extended-A, and the presentation forms pdfmd
    # emits where the scan printed a ligature.
    "Arabic": "\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff",
    "Hebrew": "\u0590-\u05ff",
    "Devanagari": "\u0900-\u097f",
    "CJK": "\u4e00-\u9fff\u3400-\u4dbf",        # Unified + Extension A
    # Greek + Greek Extended. The capitals pdfmd reads as Latin lookalikes
    # are this screen's worst blindness, and Greek Extended carries the
    # polytonic forms the corpus quotes. See references/block-sets.md,
    # "Two block sets, and what one list cost".
    "Greek": "\u0370-\u03ff\u1f00-\u1fff",
    "Kharoshthi": "\U00010a00-\U00010a5f",
    "Tibetan": "\u0f00-\u0fff",
}
SCRIPT_BLOCKS = {
    **RAW_BLOCKS,
    "Cyrillic": "\u0400-\u052f",                # Cyrillic + Supplement
}
RAW_RE = re.compile("[" + "".join(RAW_BLOCKS.values()) + "]+")
FOREIGN_RE = re.compile("[" + "".join(SCRIPT_BLOCKS.values()) + "]+")

# Comments already left by a previous pass that are worth a second look now
# that rendering + a vision model are in scope. Deliberately narrower than
# "any <!-- OCR: -->" -- most of those are numeric image noise or maps/
# histograms that no amount of PDF-reading recovers as text, and are not
# this skill's problem.
COMMENT_KEYWORDS = re.compile(
    r"script|legend|translit|mirror|devanagari|nagari|"
    r"chinese charact|perso-arabic|glyph|calligra|hebrew",
    re.I,
)
OCR_COMMENT_RE = re.compile(r"<!--\s*OCR:.*?-->")
# `unchecked` is the weakest of the four, and the only one that keeps a file
# off a clean screen. See the Markers section of SKILL.md: it records a
# reading taken off a `garble_tiles.py` word crop during a `fix-ocr` pass --
# no page render, no cspell, no search for a corroborating transliteration --
# written in because garble is strictly worse than a flagged reading. Garble
# is unsearchable and tells the next reader nothing; a marked reading is both
# searchable and visibly provisional.
# `removed` is the one marker here that is not about text in the file. It
# records a run this toolchain *deleted* -- garble nobody could read, standing
# where the scan has artwork rather than words. It has to be in this screen's
# vocabulary even though it retires nothing, because
# deleting garble deletes the trigger: without the marker the file screens
# clean forever after and the deletion is unrecoverable (#314).
#
# It is the only marker this screen *requires* `page=` and `rect=` on. Every
# other marker here is anchored on a line of the Markdown, and the line is
# still there to be read; a removal marker's subject is gone, so the rect is
# the only remaining record of where it stood. The rect is also load-bearing
# elsewhere: `detect_figures.marked_pages()` treats a rectless marker as
# covering its whole page, which is what let eleven rectless photo markers
# switch the pixel screen off across three pages of a ruled catalogue whose
# legend row and numeral column had been eaten (#314). A removal marker must
# not inherit that.
MARKER_RE = re.compile(
    r"<!--\s*script-(ok|deferred|guess|unchecked|removed)\b"
    r"(?:[^>]*?reason=(.*?))?\s*-->")
# What a `script-removed` has to carry, checked against the marker's own text.
REMOVED_PAGE_RE = re.compile(r"\bpage=\d+\b")
REMOVED_RECT_RE = re.compile(r"\brect=[0-9.,+-]+")

MIN_CHARS = 2  # shorter runs are lone stray glyphs -- fix-ocr's job (delete), not a transcription job


# --- the LATIN verdict -------------------------------------------------------
# pdfmd does not always leave an Arabic legend as Arabic codepoints. On plenty
# of pages it reads the script as Latin letters and punctuation instead --
# ONS_158 line 199 came out `<(^ ^,>4JU / ^\ ^^\y J / **diij-oooi ( o b v )**`
# -- and a codepoint test is structurally blind to that. That file screened
# clean while five body-text legends sat in it untranscribed.
#
# A bare "run of unpronounceable tokens" test is not usable as a replacement.
# Measured across the corpus it flags 1,642 lines, and ~88% of them belong to
# somebody else: 923 already carry real codepoints (RAW has them), 336 are
# Latin-Extended -- either legitimate diacritics (`Nasir al-din Mahmud` with
# its macrons) or broken-cmap mojibake -- 133 are C0 control bytes from a dead
# font cmap (that is issue #222's defect, with a different remedy), and 53 are
# Cyrillic bibliography, which is not a defect at all.
#
# Three things narrow it to something workable:
#
#   * tokens of those other kinds never count towards a run, so a mojibake run
#     stops qualifying while a correctly accented word merely ends a run;
#   * the noisy tokens must be a real share of the line, not four in eighty,
#     which is what ordinary prose throws up by chance;
#   * a side label or a gloss -- `Obv.`/`Rev.`, `legend`, `(= `, "Which means"
#     -- must sit within one content line, because that is how a coin legend is
#     printed here, and it is also what makes a reading corroborable
#     (`script-ok`) rather than a guess.
#
# That leaves 80 lines across 32 files, around four in five of them real. It is
# a lead and never a verdict, so LATIN is reported but deliberately kept out of
# the exit status -- the same way detect_figures treats UNCOVERED and RULED.
# A file whose only finding is LATIN still screens clean.

# Characters that mark a token as some *other* defect, so it neither counts as
# noise nor is worth reporting here: C0 controls and Latin-Extended (dead font
# cmap, or a real diacritic), Cyrillic, box-drawing (a flattened table drawn in
# ASCII art), and the fraction/superscript/AE notation this corpus uses for
# denominations and metals, which is correct text.
LATIN_OTHER_RE = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\u00c0-\u024f\u1e00-\u1eff\u0400-\u04ff"
    "\u2500-\u257f\u00bc-\u00be\u00b9\u00b2\u00b3\u2070-\u209f\u2150-\u215f"
    "\u00c6\u00e6]"
)
LATIN_NOISE_CHARS = set("^\\<>\u00b1\u00ab\u00bb\u00ac\u00b0\u00b7\u2022")
LATIN_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\u2019-]*[.,;:)?!]?$")
LATIN_PUNCT_RE = re.compile(r"^[-\u2013\u2014/()\[\]{},.;:'\"*_]+$")
# The side labels and glosses a printed legend sits beside. `o b v` catches the
# letter-spaced form pdfmd produces when it reads `(obv)` off a scan.
LATIN_GLOSS_RE = re.compile(
    r"\(=\s|which means|\bobv\b|\brev\b|\bobverse\b|\breverse\b|\blegend\b|"
    r"\binscription\b|\bcountermark\b|\bo\s+b\s+v\b|\br\s+e\s+v\b",
    re.I,
)
LATIN_MIN_RUN = 4       # consecutive noise tokens, punctuation skipped over
LATIN_MIN_DENSITY = 0.15  # share of the line's countable tokens that are noise
LATIN_GLOSS_WINDOW = 1  # content lines each side that may carry the gloss

# --- the CARET verdict -------------------------------------------------------
# The LATIN run test needs four *consecutive* noise tokens, and a legend read
# as Latin does not reliably give it four: ONS_159 line 442 is
# `Obverse in the field AJ Ay;, *^/o^^j* AUI/ÜI AJI ^/j`, where `AJ` and `AJI`
# read as ordinary words and `AUI/UEI` carries a Latin-Extended `Ü`, so the run
# breaks twice and the line screens clean with an Arabic legend in it.
#
# What that line does have is carets in a heap. Measured over the corpus's
# 5,978 carets, nearest-neighbour distance is strongly bimodal: 47.1% have
# another caret within 9 characters, 34.4% sit 100+ characters from the next
# one, and the middle is nearly empty. The two humps are two different
# defects. An *isolated* caret is usually a footnote marker or a lost
# diacritic -- of ONS_158's 137 carets, resolved one by one off the page, 69
# were superscript digits, `<sup>` markers, letters or a question mark, and
# only ~56 were Arabic -- which is why this test requires a cluster and
# `fix-ocr/scripts/detect_marker_noise.py` owns the singletons.
#
# A cluster is CARET_MIN carets with no more than CARET_GAP characters between
# neighbours. The gap sits in the dead zone between the humps, so it is not a
# tuned number: 15, 25 and 40 all land within 3% of each other.
CARET_GAP = 25
CARET_MIN = 3

# --- the INLINE verdict ------------------------------------------------------
# LATIN and CARET both measure *the line*. LATIN wants the noise to be 15% of
# the line's tokens with four of them consecutive; CARET wants three carets
# inside 25 characters. Both were calibrated on a legend printed on a line of
# its own -- ONS_158 line 199, ONS_159 line 442 -- which is the only place
# where a share of a line is a meaningful statistic.
#
# A legend set *inside* a paragraph defeats both at once, and not marginally:
# it is diluted by 70 to 180 words of English. ONS_171 carries eight of them
# and screens 0 LATIN, 0 CARET.
#
#     md line  tokens  noise  longest run  density  caret cluster
#         320     102      4            2    0.039              0
#        1967     157     11            4    0.071              2
#        2700      90      7            2    0.080              1
#        2705      72      6            3    0.083              1
#        2715      37      4            2    0.111              2
#        2723     179     10            2    0.056              2
#
# Line 1967 is the row to read twice. Its longest run does reach LATIN_MIN_RUN
# and its cluster does hold two carets -- and neither number comes from the
# legend. Its "noise" tokens are `Ghazi"`, `"May`, `"Amir`, `(JL`:
# LATIN_WORD_RE allows one *trailing* mark but no leading quote or paren, so
# ordinary English counts as noise and the density ratio is noise measured
# against noise. Lowering LATIN_MIN_DENSITY would not surface these six lines.
# It would surface the lines with the most punctuated English in them.
#
# So INLINE scores a *span* rather than a line, and scores it on the
# characters inside a token rather than on how pronounceable the token is.
# Four anchors, each a thing an English word cannot contain:
#
#   WELD    a caret or backslash welded to letters -- `^jJa`, `p^j`, `sj-^`
#   DEBRIS  typographic wreckage with no word in it at all -- `»•>`, `^-^`
#   STROKE  two or more letters, all from `jJlLiI1`, no vowel -- `JL`, `JJ`
#   CASE    a mid-token capital `J` or `L` -- `UJa`, `jLuia`, `laJa`, `oLiak`
#
# Two anchors within INLINE_GAP characters are a span. One is not, and that is
# doing most of the work: lone anchors number 2,088 against the 239 spans --
# WELD 1,609 of them across 101 files, CASE 214, DEBRIS 199, STROKE 66 -- and a
# lone WELD is mostly a footnote caret or a lost diacritic, which is
# `fix-ocr/scripts/detect_marker_noise.py`'s singleton case and the same
# division of labour CARET_MIN already makes.
#
# Three exclusions got this from 2,685 spans to 322, and each one is some
# other screen's property rather than a tuned threshold:
#
#   * kramdown's own escapes. `\[Nakhshab ... Ages\]` is a bibliography
#     translation, and the backslash is our markup, not damage (-1,897).
#   * LaTeX macros. `\Lambda`, `\Sigma` are a Greek legend from a different
#     pipeline, which is a different defect with a different remedy (-466).
#   * a mid-token capital `T`, `I` or `Q`. `Mu'ayTd`, `FarwardTn`, `'AlT` are
#     a macron read as a capital -- `detect_confused_glyphs.py`'s DIACRITIC
#     label, 15,180 of them corpus-wide. Restricting CASE to `J` and `L`, the
#     two Arabic-stroke capitals, keeps ONS_171 line 320 and drops every
#     `al-Mashriq` in the corpus.
#
# That last exclusion is worth stating as a rule, because the overlap it
# leaves is deliberate. `detect_confused_glyphs.py` already reports `jLuia`,
# `jLiia`, `laJa`, `oLiak` and `jJa` one token at a time, and so does
# `detect_marker_noise.py` for five of ONS_171's six lines -- as carets. The
# evidence was never missing; it was filed under the wrong defect, where the
# owning skill fixes letters and cannot transcribe a legend. **A cluster of
# those tokens in one span is not several damaged words. It is one legend,
# and it changes owner.** That is the whole content of this verdict.
#
# No gloss window, unlike LATIN and CARET: ONS_171 line 320 has no `Obv.`,
# no `legend`, no `(= ` anywhere near it, and it is the clearest span in the
# file.
INLINE_GAP = 60
INLINE_MIN = 2
INLINE_STROKES = set("jJlLiI1")
INLINE_VOWEL_RE = re.compile(r"[aeiouyAEIOUY]")
# Our own emphasis, then LaTeX commands, then kramdown's escapes. Order
# matters: the escape has to go before the trailing punctuation is stripped,
# or `the\]` loses its `]` and the orphaned backslash reads as a weld.
INLINE_MARKUP = str.maketrans("", "", "*_`")
INLINE_TEX_RE = re.compile(r"\\[A-Za-z]{2,}")
INLINE_ESCAPE_RE = re.compile(r"\\[\[\]*_`#+\-!.()<>{}|~\"'\\]")
INLINE_TRIM = ".,;:!?()[]{}\"'\u2018\u2019\u201c\u201d "
# A token carrying one of these is some other screen's: a digit (a date or a
# weight), or a codepoint from a script whose own garble has its own remedy.
INLINE_OTHER_RE = re.compile(r"[0-9\u00c0-\u024f\u0370-\u03ff\u0400-\u04ff]")
INLINE_DEBRIS_RE = re.compile(r"[\u00ab\u00bb\u2022\u00b7\u00b0^|~]")


def _inline_core(tok):
    """A token with our own markup taken off, ready to judge on its characters."""
    t = INLINE_TEX_RE.sub(" ", tok.translate(INLINE_MARKUP))
    return INLINE_ESCAPE_RE.sub(" ", t).strip(INLINE_TRIM)


def _inline_anchor(tok):
    """The anchor kind this token is, or None if an English word could hold it."""
    t = _inline_core(tok)
    if len(t) < 2 or INLINE_OTHER_RE.search(t):
        return None
    if re.search(r"[A-Za-z]", t) and re.search(r"[\^\\]", t):
        return "WELD"
    if re.fullmatch(r"[^\w\s]{2,}", t) and INLINE_DEBRIS_RE.search(t):
        return "DEBRIS"
    letters = re.findall(r"[A-Za-z]", t)
    if (len(letters) >= 2 and all(c in INLINE_STROKES for c in letters)
            and not INLINE_VOWEL_RE.search(t)):
        return "STROKE"
    if re.search(r"[a-z][JL]", t) or re.fullmatch(r"[A-Z][JL][a-z].*", t):
        return "CASE"
    return None


# `fix-ocr`'s own marker for "the scan shows this is really printed", named
# token by token. Parsed exactly as `detect_word_disagreements.py` parses it,
# so one `glyph-ok` settles a span here and a finding there.
GLYPH_OK_RE = re.compile(r"glyph-ok\s+([^\s][^\n]*?)"
                         r"(?=\s+(?:page|rect|reason)=|\s*-->|$)")


def _glyph_ok(line):
    settled = set()
    for m in GLYPH_OK_RE.finditer(line):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part:
                settled.add(part.strip())
    return settled


def _inline_spans(stripped, settled=frozenset()):
    """(start, end) of every run of >= INLINE_MIN anchors <= INLINE_GAP apart.

    An anchor named in a `glyph-ok` on the line is dropped before the run is
    built, not after. `ONS_171` line 1042 is why: a `fix-ocr` pass had already
    taken `HaLeD or BaLaD or BiLudd` to the scan and found the article really
    does set the initial of each consonant it is reading as a capital. All
    three are `CASE` anchors and all three are printed, so this is one span
    that should never have existed -- and dropping the tokens rather than the
    finished span means a *partly* settled legend still reports, which is the
    behaviour worth having: `glyph-ok` is a claim about tokens, not lines.
    """
    anchors = [m.start() for m in re.finditer(r"\S+", stripped)
               if _inline_anchor(m.group(0))
               and _inline_core(m.group(0)) not in settled
               and m.group(0) not in settled]
    spans, run = [], []
    for off in anchors:
        if run and off - run[-1] <= INLINE_GAP:
            run.append(off)
        else:
            if len(run) >= INLINE_MIN:
                spans.append((run[0], run[-1]))
            run = [off]
    if len(run) >= INLINE_MIN:
        spans.append((run[0], run[-1]))
    return spans


# --- the GREEK verdict -------------------------------------------------------
# The five verdicts above and the one below are all blind to the same thing at
# once. #294 is where it showed: a file screening exit 0, "nothing
# outstanding", with twenty Greek legends in it, found by a grep and by no
# verdict. `pdfmd` reads Greek capitals as their Latin
# lookalikes -- A for Λ and Δ, Z/I/S for Σ, n/fi/Q for Ω, O for Φ, n for Π --
# and the result is *pronounceable*. `MENANAPOY` is ΜΕΝΑΝΔΡΟΥ, `ANTIOXOY` is
# ΑΝΤΙΟΧΟΥ, `HAIOKAEOYI` is ΗΛΙΟΚΛΕΟΥΣ.
#
# That is a different mechanism from every other blindness on this page. The
# others are a screen missing a *shape*; this is damage whose shape is
# indistinguishable from clean English, so each verdict misses it for its own
# reason: `RAW` and `SCRIPT` find no foreign codepoints on our side, `LATIN`
# measures noise density 0 because the tokens are pronounceable, `CARET` finds
# no carets, `INLINE` finds none of its four anchors, and `COMMENT` needs
# somebody to have flagged it.
#
# #294 part 1 reached this defect in the 55 files that have a second encoding,
# by putting Greek in `SCRIPT_BLOCKS` so the comparison could see it: the
# other OCR pass kept the Greek that `pdfmd` flattened, and `SCRIPT` rose by
# 101 findings in 9 new files. This verdict is part 2 -- the same defect in
# the files with nothing to compare against, where the signal has to come out
# of our own text.
#
# The signal is the one that hand-grep used: a token
# of GREEK_MIN_LEN or more characters drawn *only* from `AEHIKMNOPTXYZ`, the
# Latin capitals that double as Greek capital shapes. Naively that is
# unusable -- 545 lines in 138 files, most of them `KHAN`, `MINT`, `TONY
# GOODWIN`, `ZENO`, `XXII` -- so a token qualifies a line two ways, and the
# two branches have to be measured apart because their precision is not
# remotely the same:
#
#   SUFFIX  a token ending `-OY`, `-OC`, `-OZ` or `-HC`: the genitive -ΟΥ and
#           the nominative -ΟΣ, which is morphology and not a threshold.
#           100 lines / 32 files. `ANTIOXOY`, `EYKPATIAOY`, `ANIKHTOY`,
#           `AIOAOTOY`, `KOPPANOY`, `NIKATOPOZ`.
#   PAIR    two such tokens within GREEK_GAP characters, `INLINE`'s own
#           reasoning: one is a word, two together are a legend.
#
# Two exclusions, and each is somebody else's property rather than a tuned
# number:
#
#   * Roman numerals. `XXII`, `XIII`, `MPXXXXII` are drawn from this set by
#     construction, and the corpus is full of plate and volume numbers.
#   * `cspell.config.yaml`, against the PAIR branch only. Ungated, PAIR is
#     74 lines of which the great majority are `MINT MINT`, `TYPE TYPE`,
#     `NANA NANA`, `POONA POONA`, `ZENO ZENO`, `KHANATE KHANATE`, `TIAN
#     ZHAO`. Requiring *both* tokens of a pair to be unknown to the corpus's
#     own spelling config takes it to 24 lines; 22 of the 48 dropped lines
#     were read and all 22 were false positives. This replaces the
#     hand-written stop-list #294 proposed, on the same grounds `INLINE`
#     gives for its three exclusions: a list the repo already maintains for
#     another purpose beats six words chosen here.
#
# **The gate is on PAIR and never on SUFFIX, because a spelling config can be
# contaminated in exactly the direction that would blind this verdict.** A
# dictionary is maintained by earlier passes of the skill that *fixes
# letters*, and a legend that skill could not read is a plausible thing for
# it to have added as vocabulary -- so the lookalike token that most needs
# finding is also the one most likely to be in the word lists already.
# Measured here: seven such entries, cspell accepting all seven, the
# commonest 38 occurrences of one legend.
#
# Six of the seven end in `-OY`, so an ungated SUFFIX branch keeps them
# whatever the dictionary says, which is the whole reason the two branches
# are gated differently rather than together. Retiring the entries is
# `clean-dictionary`'s defect and not this change's -- a blanket delete is
# wrong anyway, because an article discussing a blundered legend as letters
# prints the blundered form on purpose.
#
# #305 was that audit, and it settles the gate question with a measurement
# rather than with the caution above. Seven was a lower bound: the audit's own
# screen reaches 173 candidate entries and retires 23. Two of the seven are
# **`split`** -- printed by the author in the born-digital issues and garble
# in the scanned ones -- so the entries stay, and the commonest lookalike
# token in the corpus keeps masking its three garbled occurrences from every
# screen that decides by looking a word up, permanently and correctly. A
# contaminated spelling config was the reason to leave SUFFIX ungated; a
# config that is *right* and still accepts the token is a better one.
#
# A third exclusion #294 proposed is deliberately *not* here. Dropping a line
# whose alphabetic content is mostly uppercase was meant to remove all-caps
# display text -- a bold capitalised title, an English legend printed in
# capitals -- neither of which is a Greek legend however many set letters it
# holds. Measured, at a 0.6 uppercase share it drops *two lines in the whole
# corpus*, and one of the two is a true positive: a pipe-table row holding a
# legend the OCR converted by halves, Greek codepoints one side of the cell
# and lookalikes the other. An all-caps *line* is a bad proxy for display
# text when a row of legends is all-caps by nature.
#
# So it is all cost, because the two exclusions that cost nothing already
# cover what it was aimed at: a capitalised title is an ATX heading, and an
# English legend in capitals is made of words the spelling config knows, so
# the cspell gate takes it. Prefer an exclusion that names what something
# *is* over one that measures a property it correlates with.
#
# Composite: 109 lines in 36 files, of which **70 in 31 files** are new after
# precedence against the five Markdown-side verdicts and the `script-*`
# markers. The other 39 are lines `RAW` already owns since part 1 -- the
# half-converted `BAΣIΛEΩΣ ANTIOXOY` shape, where the Greek that survived
# raises the line and the Latin that did not sits beside it. All 70 were read
# -- from the Markdown line, not from the scan -- and **69 are legends of the
# shape this verdict is for**: `BAZIAEQS ANHTOY`, `MEFAAOY EYKPATIAOY`,
# `EN TOYTO NIKA`, `KOPPANOY`, `NIKH®OPOY`, `AZZOY`. The one that is not is a
# catalogue type code repeated on its line, four capitals that happen to come
# from the set; that is the residual false-positive class to expect, and a
# `script-ok` marker retires it like any other. Against `INLINE`'s two in
# three.
#
# A lead and not a verdict, like `LATIN`, `CARET` and `INLINE`: it reads our
# own text with no second opinion, and a file whose only findings are GREEK
# still screens clean. It is the most precise of the three leads and that is
# not a reason to promote it: precision here is measured against "is this a
# Greek legend", while the exit status would be claiming "this needs work",
# and a legend somebody has already transcribed correctly satisfies the first
# and not the second.
GREEK_SET = "AEHIKMNOPTXYZ"
GREEK_MIN_LEN = 4
# `INLINE_GAP`'s value, and for `INLINE_GAP`'s reason -- two anchors of the
# same legend, printed inside a paragraph, are rarely further apart than this.
GREEK_GAP = 60
GREEK_TOKEN_RE = re.compile(r"\b[" + GREEK_SET + r"]{%d,}\b" % GREEK_MIN_LEN)
GREEK_SUFFIX_RE = re.compile(r"(OY|OC|OZ|HC)$")
GREEK_ROMAN_RE = re.compile(
    r"^M*(CM|CD|D?C{0,4})(XC|XL|L?X{0,4})(IX|IV|V?I{0,4})$")
# Every candidate token in the corpus that `cspell.config.yaml` already
# accepts -- English, the ar/fa-ir/ru-ru/he dictionaries, and the three
# project word lists. Regenerate with `detect_script_garble.py stoplist`,
# which is one batched cspell call over the corpus's ~270 candidate tokens;
# this is a baked snapshot because the live call is ~3s per process and
# `survey.py` runs the screen once per file, which would take the `legends`
# row's fifteen seconds corpus-wide to thirteen minutes.
#
# A stale snapshot is cheap and fails safe: a word *deleted* from the
# dictionaries later stays in here and keeps suppressing its PAIR, while the
# SUFFIX branch -- which is where the contaminated entries all are -- does not
# consult this list at all.
GREEK_KNOWN = frozenset("""
    AHATA AKKI AMIN AMIT AMMAN ANAHIT ANNA ANNAM ANNEX ANNO ANTIOXOY
    ANTONIO ANZANI ATTEMPT AZAM AZIZ AZOY AZZAMAH AZZOI EMINENT EPITOME
    EXAMINE HAKIM HAMPI HANA HANNA HAPPY HATAZ HEATON HINZ HOTZ HPAK
    IAPN IATA IIIII IMAM IMAMAT IMAMATE IMITATION INION INTO ITEM
    KAKHETI KAMA KAMAN KANA KANTHA KATE KATO KEPT KHAN KHANATE KOHA
    KONKAN KOTA KOTAH KOTHAI MAATEN MAHA MAIMANAT MAIN MAMOO MANA MATH
    MEAN MEKYI MENT MENTE META MHMT MIAO MIEN MINE MINT MINTEX MINTNAME
    MIYIKA MOKA MONETA MONEY MONK MONO MONON MYTH NAHAPANA NAMAK NAME
    NANA NANAK NIKE NIKM NIKO NIMAK NOMINA NOMINE NONE NOTE OHPO OMNI
    OOOO OPEN OTTOMAN PANA PANIPAT PANNA PATAN PATI PATIKA PATNA PHITHI
    PHOTO PINT POONA POTIN PYNE TAKKA TAKPO TAKTO TANKA TATTA TAYAKAN
    TAZA TENTH TEXT TEZEEN TIAN TIME TOKEN TONK TONY TOPO TOZAI TYPE
    XIAN XIAO XXXXXX YEMEN YIOY YZIT ZAMAN ZENO ZHAO ZOZNO
""".split())


def _greek_hits(stripped):
    """(offset, token) for every lookalike-set token on the line.

    Roman numerals are out by construction, not by precision: `XXII` and
    `MPXXXXII` are drawn from this very set, and a plate number is never a
    legend.
    """
    return [(m.start(), m.group(0)) for m in GREEK_TOKEN_RE.finditer(stripped)
            if not GREEK_ROMAN_RE.match(m.group(0))]


def _greek_spans(stripped):
    """(start, end) of every lookalike legend on the line, SUFFIX then PAIR.

    One span per line at most, bracketing the first qualifying token and the
    last hit, because a Greek legend read as Latin is a run of words and not
    the scattered anchors `INLINE` tracks -- `BASIAEQS ANTIOXOY NIKATOPOS` is
    one finding, not three.
    """
    hits = _greek_hits(stripped)
    if not hits:
        return []
    starts = [off for off, tok in hits if GREEK_SUFFIX_RE.search(tok)]
    # PAIR: both tokens unknown to the corpus's spelling config. One known
    # word beside one garble token is an English line with a coincidence in
    # it; `TYPE ANTIOXOY` qualifies on the suffix anyway.
    starts += [hits[k][0] for k in range(len(hits) - 1)
               if hits[k + 1][0] - hits[k][0] <= GREEK_GAP
               and hits[k][1] not in GREEK_KNOWN
               and hits[k + 1][1] not in GREEK_KNOWN]
    if not starts:
        return []
    return [(min(starts), hits[-1][0] + len(hits[-1][1]) - 1)]


# --- the SCRIPT verdict ------------------------------------------------------
# The four verdicts above all read our own Markdown, and three of them are
# trying to recognise script by the shape of the Latin letters pdfmd left
# where it was. There is a better oracle for the files that have one: a second
# OCR of the same PDF, at `$ONS_SECOND_DIR/<stem>/<stem>.ou.md`, the same file
# `detect_lost_boundaries.py` and `detect_word_disagreements.py` align against.
#
# Those two screens disagree about whether to trust the second encoding about
# *words*. This one asks it about neither words nor letters, only about
# script: where it has foreign codepoints and we have none at the same place,
# pdfmd read a legend as Latin and the other pass did not. ONS_171's second
# encoding keeps the Arabic (as `$ \underline{\text{...}} $`, LaTeX-wrapped
# and itself garbled) at six of the eight spans, including line 2705, which
# INLINE misses because `\\r\\` is indistinguishable from an escape.
#
# It is not a complete answer either, and the two spans it misses say why: the
# second encoding read ONS_171 line 1967's legend as the transliteration
# `(al-hahi)` and line 2723's as the English word `said`. Both passes can read
# a script as Latin, and when they both do there is no codepoint anywhere to
# find. INLINE catches 1967; nothing here catches 2723, which is a one-token
# legend with no second anchor near it. Together the two verdicts see 7 of the
# 8, and 5 of the 6 lines.
#
# The reading still has to come off the page -- the second encoding's Arabic is
# garbled too -- so SCRIPT is a lead like the other three, not a verdict.
SECOND_DIR = pathlib.Path(
    os.environ.get("ONS_SECOND_DIR", "~/personal/ocr-junk")).expanduser()
# The word shape `detect_word_disagreements.py` aligns on, so the three
# second-encoding screens agree about what a token is.
SECOND_WORD_RE = re.compile(r"[0-9A-Za-z\u00c0-\u024f'\u2019]+")
SECOND_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
SECOND_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# Line-bounded: a `<` in OCR garble must not blank everything down to the next
# `>` (#407; see fix-ocr's detect_rare_clusters.TAG_RE). `_flatten` runs on our
# Markdown as well as the second encoding.
SECOND_TAG_RE = re.compile(r"</?[a-zA-Z][^<>\n]*>")
SECOND_ATTR_RE = re.compile(r"\{:?[^{}\n]*\}")
# The second encoding wraps a legend in LaTeX math. The commands and the
# delimiters have to go -- left in, `underline` and `text` are words on their
# side and nowhere on ours, and every legend becomes a misalignment -- but the
# *content* must stay, because the content is the Arabic this screen is for.
SECOND_TEX_RE = re.compile(r"\\[A-Za-z]+|[${}]")
# How far the alignment may be stretched to bracket a run. Past this the two
# encodings have drifted over a table or a plate caption, and a span taken off
# that is a guess about a region rather than about a legend -- the same reason
# `detect_word_disagreements.py` caps its replace runs at MAX_RUN.
#
# The cap that matters is the one on *their* side, because that is the side the
# run sits on and the side the two bracketing matches are adjacent on. Our side
# gets a loose cap and no more: where they print eight Arabic words we print six
# Latin ones and six transliterations of them, so ONS_171 line 320's span is
# 566 characters wide and entirely genuine. A tight cap on our side rejected
# all 26 of this file's runs.
SCRIPT_MAX_GAP = 12     # their words between the two bracketing matches
SCRIPT_MAX_SPAN = 800   # characters of ours between them


def _blank(match):
    """Spaces of the same length, newlines kept, so offsets and lines stay true."""
    return re.sub(r"[^\n]", " ", match.group(0))


def _flatten(text, tex=False):
    # The LaTeX pass has to come *first* on the second encoding's side.
    # `SECOND_ATTR_RE` is kramdown's `{: .labelled}`, and it matches the
    # `{مک}` of `\underline{\text{مک}}` just as happily -- run in the other
    # order it blanks the Arabic this screen exists to find, which cost
    # ONS_171 19 of its 64 runs and every finding but one.
    if tex:
        text = SECOND_TEX_RE.sub(_blank, text)
    for pattern in (SECOND_COMMENT_RE, SECOND_IMAGE_RE, SECOND_TAG_RE,
                    SECOND_ATTR_RE):
        text = pattern.sub(_blank, text)
    return text


def _fold(word):
    """Lowercased and stripped of diacritics -- `Qunghrat` must match `Qunghrāt`."""
    d = unicodedata.normalize("NFKD", word.lower())
    return "".join(c for c in d if not unicodedata.combining(c))


def second_encoding(stem):
    path = SECOND_DIR / stem / f"{stem}.ou.md"
    return path if path.exists() else None


def script_candidates(stem, lines):
    """Spans where the second encoding has script and we have none.

    None -- not the empty list -- when there is no second encoding, so a
    caller can tell "never asked" from "clean". `boundaries` and `words` read
    their own zeroes the same way; see survey.py's note on both.
    """
    path = second_encoding(stem)
    if path is None:
        return None
    ours = _flatten("\n".join(lines))
    theirs = _flatten(path.read_text(encoding="utf-8"), tex=True)
    ow = [(_fold(m.group(0)), m.start(), m.end())
          for m in SECOND_WORD_RE.finditer(ours)]
    tw = [(_fold(m.group(0)), m.start()) for m in SECOND_WORD_RE.finditer(theirs)]
    if not ow or not tw:
        return []
    sm = difflib.SequenceMatcher(None, [w for w, _, _ in ow],
                                 [w for w, _ in tw], autojunk=False)
    pairs = [(b + k, a + k)
             for a, b, n in sm.get_matching_blocks() for k in range(n)]
    if not pairs:
        return []
    their_match = [t for t, _ in pairs]
    their_off = [o for _, o in tw]
    starts = [0] + [i + 1 for i, c in enumerate(ours) if c == "\n"]

    def text_of(k):
        return ours[starts[k]:
                    starts[k + 1] if k + 1 < len(starts) else len(ours)]

    out, seen = [], set()
    for run in FOREIGN_RE.finditer(theirs):
        if len(run.group(0)) < MIN_CHARS:
            continue
        # The run sits between their words j-1 and j; walk out to the nearest
        # word on each side that we and they actually agree on, and read our
        # own text off the pair.
        j = bisect.bisect_left(their_off, run.start())
        lo = bisect.bisect_right(their_match, j - 1) - 1
        hi = bisect.bisect_left(their_match, j)
        if lo < 0 or hi >= len(pairs):
            continue
        if their_match[hi] - their_match[lo] > SCRIPT_MAX_GAP:
            continue
        a, b = pairs[lo][1], pairs[hi][1]
        if b < a:
            continue
        s, e = ow[a][1], ow[b][2]
        # "We kept the script too" first, then the width cap. A legend we also
        # hold in Arabic is RAW's finding whatever the span's width, and
        # testing width first files it under the wrong rejection.
        #
        # FOREIGN_RE, the wide set, is what makes widening `SCRIPT` free: a
        # Greek legend or a Russian bibliography we carry correctly is script
        # on both sides and is suppressed right here. Narrowing this to
        # RAW_BLOCKS would report every correctly-encoded Cyrillic run in the
        # corpus as a lost one.
        if FOREIGN_RE.search(ours[s:e]):
            continue
        if e - s > SCRIPT_MAX_SPAN:
            continue
        # A wide span may cover several of our lines, and the bracketing word
        # is often the last word of the sentence *before* the legend. Report
        # the line the legend is actually on: the first line of the span that
        # holds an INLINE anchor, since whatever pdfmd put where the script
        # was is the thing those anchors recognise. No anchor anywhere in the
        # span still leaves a usable lead, so fall back to the span's start.
        first = bisect.bisect_right(starts, s) - 1
        last = bisect.bisect_right(starts, e - 1) - 1
        i = first
        for k in range(first, last + 1):
            if any(_inline_anchor(t) for t in text_of(k).split()):
                i = k
                break
        # The span is bracketed by the nearest words the two encodings agree
        # on, and a legend printed right at the edge of that bracket can sit
        # just outside it -- so the span can test clean while the line it
        # resolves to holds the script after all. Test the line, which is the
        # unit actually being reported. The wide set again, and for the same
        # reason as the span test above: the question is whether we kept the
        # script, not who owns the repair. For a script in RAW_BLOCKS the
        # answer also hands the line to RAW; for one outside it -- Cyrillic --
        # it means the two encodings simply do not disagree here.
        if FOREIGN_RE.search(text_of(i)):
            continue
        if i in seen:
            continue
        seen.add(i)
        out.append((i, " ".join(text_of(i).split())[:100]))
    return out

# --- the CODES verdict -------------------------------------------------------
# Raw display-font glyph codes still standing in our Markdown, found by asking
# the PDF rather than by looking at our own text (#434).
#
# Every other verdict on this page reads the Markdown and decides from its
# shape whether a run is garble. That is why all of them missed `##?p\\pm` on
# `ONS_233` p23: it is the ArabicWeb codes `?p±` with the `±` mangled into a
# LaTeX `\pm` by pdfmd, and it reads `عز`. RAW keys on Arabic codepoints and
# there is not one in it; LATIN wants four noise tokens and this is one;
# CARET wants a caret; INLINE wants two anchored tokens inside a paragraph and
# this is a seven-character line of its own; SCRIPT wants a second encoding
# that disagrees and `ONS_233` has none. The line screened clean in every pass
# and was found only because a human happened to be reading that page.
#
# The oracle here is outside our Markdown: the PDF says which spans are set in
# a display font, so a token in one of those spans that is *still in our text*
# is a code nobody decoded. That is the same shape as SCRIPT -- an external
# witness -- and it is why this exits 2 rather than 0 when it cannot reach it
# (#300). A file whose PDF has no display font has not been measured clean;
# it has not been measured.
#
# The font list is normalised to letters only, so a subset prefix
# (`KFOANT+ArabicWeb`), a hyphen (`Arabic-Web`) and a space (`Arabic Web`) are
# one name. The issue proposed matching three literal names; the archive
# actually spells them nine ways across 16 files, and `WL-ArabicNaskh`,
# `ArabicTypesetting` and `AdobeArabic-Italic` would all have answered 0.
CODES_FONT_STEMS = ("arabicweb", "persianweb", "arabicnaskh",
                    "arabictypesetting", "adobearabic")
CODES_FONT_SPLIT = re.compile(r"[^a-z]")
# The high-Latin glyph slots a broken cmap dumps into: the ç Ç Æ Ë ö Ü Û ±
# the Family A table decodes.
#
# C0 control characters are *not* in here, and the reason is measured rather
# than chosen. #430 found 2,370 of them across 19 files -- the same undecoded
# debris, in the families (B/C/D, `ONS_195/198/199/228`) #222 has not reached.
# Adding C0 to this class changes this screen's corpus answer by exactly
# nothing: 84 findings in 6 files either way. Those 19 files are in the 251
# this verdict cannot reach at all, because their PDFs set no display font of
# any name below -- the gate is the font, not the character class. A C0 screen
# is therefore a different screen, reading our own Markdown, and it is still
# owed. Offering a `--c0` switch here would be worse than not having one: it
# would answer 0 on all 19 and read as a clean bill.
CODES_CODEISH = re.compile(r"[\u00a1-\u024f\u02b0-\u02ff]")
# pdfmd writes a few of the slots as LaTeX. Three entries because three were
# observed; this is a patch over a pdfmd behaviour and the real fix is
# upstream of the Markdown.
CODES_LATEXISH = {r"\pm": "\u00b1", r"\times": "\u00d7", r"\div": "\u00f7"}
CODES_ESCAPE_RE = re.compile(r"\\([!-/:-@\[-`{-~])")
CODES_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
CODES_TRIM = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
CODES_PLAIN_WORD_RE = re.compile(r"[A-Za-z][a-z]*\Z")


def _codes_is_display(font):
    """True for the broken Arabic/Persian display fonts, however spelled."""
    name = CODES_FONT_SPLIT.sub("", font.split("+")[-1].lower())
    return any(stem in name for stem in CODES_FONT_STEMS)


def _codes_deescape(text):
    """Our Markdown as the glyph codes would appear in it, lines preserved.

    Two details that are easy to get backwards and both cost a silent zero:

    *Punctuation before LaTeX.* pdfmd writes `±` as `\\\\pm` -- an **escaped
    backslash** and then `pm`, not a LaTeX macro -- so the escape has to be
    collapsed first for the macro to exist at all. Run the other way round,
    `\\\\pm` becomes `\\±`, the token `?p±` no longer matches, and the screen
    reports nothing while looking like a clean result.

    *Comments blanked, not deleted.* A marker quoting the garble it replaced
    is this corpus's documented convention; counting it would make every
    repaired legend a finding. Blanked with `_blank` so line numbers survive.
    """
    text = CODES_COMMENT_RE.sub(_blank, text)
    text = CODES_ESCAPE_RE.sub(r"\1", text)
    for macro, char in CODES_LATEXISH.items():
        text = text.replace(macro, char)
    return text


def _codes_token_ok(tok):
    """Does this display-font token look like an undecoded code?

    Both arms need the digit/punctuation filter: `...`, `(?)`, `10` and
    `10301` all appear in display-font spans as separators and in English
    prose as themselves.
    """
    if len(tok) < 2 or RAW_RE.search(tok):
        return False                      # real script: already decoded
    if CODES_CODEISH.search(tok):
        return True
    # The ASCII arm -- `DL`, `sP`. Needs a letter, and must not be an English
    # word: `dr.` on ONS_221 and `"A` on ONS_214 are display-font spans whose
    # tokens also occur in ordinary prose, and without this they match there
    # and report a finding the page does not have.
    core = tok.strip(CODES_TRIM)
    if len(core) < 2 or not core.isascii() or not core.isalpha():
        return False
    return not CODES_PLAIN_WORD_RE.match(core)


def codes_candidates(stem, lines):
    """Lines holding a token the PDF sets in a display font.

    `None` -- not `[]` -- when the PDF is missing or sets no display font, so
    `cmd_rows` can exit 2. `boundaries`, `words` and `script` read their own
    zeroes the same way; see survey.py's note on all three.
    """
    pdf_path, _md = resolve(stem)
    if not pdf_path.exists():
        return None
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:                            # pragma: no cover
        print(f"{stem}: cannot open {pdf_path}: {exc}", file=sys.stderr)
        return None
    pages, saw_font = {}, False
    try:
        for pno, page in enumerate(doc):
            for block in page.get_text("dict").get("blocks", ()):
                for line in block.get("lines", ()):
                    for span in line.get("spans", ()):
                        if not _codes_is_display(span.get("font", "")):
                            continue
                        saw_font = True
                        for tok in span.get("text", "").split():
                            if _codes_token_ok(tok):
                                pages.setdefault(tok, set()).add(pno)
    finally:
        doc.close()
        # Drained here, per file, and not left to the atexit backstop:
        # `survey.py` takes a screen's *last* stderr line as the reason a
        # measurement is missing, so noise emitted after the refusal below
        # becomes the explanation and "no display font" is never seen.
        drain(stem)
    if not saw_font:
        return None
    text = "\n".join(lines)
    starts = (page_markers.boundaries(text)
              if page_markers is not None else [])
    flat = _codes_deescape(text).split("\n")
    out, seen = [], set()
    for tok, tok_pages in pages.items():
        pattern = re.compile(r"(?<![0-9A-Za-z])" + re.escape(tok)
                             + r"(?![0-9A-Za-z])")
        for i, line in enumerate(flat):
            match = pattern.search(line)
            if match is None or i in seen:
                continue
            # The page gate. A short code can occur innocently elsewhere in
            # the same file -- `dr.` is an abbreviation on ONS_221 as well as
            # a legend -- so an occurrence counts only where the file's own
            # `page-start` boundaries put it on a page the span came from.
            # Files without boundaries are ungated rather than unmeasured:
            # 261 of the corpus have them, and a missing one is not a reason
            # to drop the other witness.
            if starts:
                win = page_markers.window(starts, i + 1, match.start())
                if win is not None:
                    lo, hi = win
                    hi = len(doc) - 1 if hi is None else hi
                    if not any(lo <= p <= hi for p in tok_pages):
                        continue
            seen.add(i)
            out.append((i, " ".join(lines[i].split())[:100]))
    return sorted(out)



def _latin_token_kind(tok):
    t = tok.strip("*_`")
    if not t or LATIN_PUNCT_RE.match(t):
        return "skip"  # a `/` between a legend's lines must not break the run
    # The wide set: a token of any real script is not Latin gibberish,
    # whoever owns the repair. Before #294 a short Greek token fell through to
    # the length test at the bottom and counted as *noise*, so a correctly
    # transcribed legend of 5-letter Greek words pushed its own line towards a
    # LATIN finding.
    if LATIN_OTHER_RE.search(t) or FOREIGN_RE.search(t):
        return "clean"
    if any(c in LATIN_NOISE_CHARS for c in t):
        return "noise"
    if LATIN_WORD_RE.match(t) or re.search(r"\d", t):
        return "clean"
    return "noise" if len(t) <= 6 else "clean"


def _latin_line_is_noisy(stripped):
    """True when the line carries a dense run of Latin gibberish."""
    tokens = stripped.split()
    if len(tokens) < LATIN_MIN_RUN:
        return False
    run = best = noisy = counted = 0
    for tok in tokens:
        kind = _latin_token_kind(tok)
        if kind == "skip":
            continue
        counted += 1
        if kind == "noise":
            run += 1
            noisy += 1
        else:
            run = 0
        best = max(best, run)
    if counted < LATIN_MIN_RUN or best < LATIN_MIN_RUN:
        return False
    return noisy / counted >= LATIN_MIN_DENSITY


def _caret_cluster(stripped):
    """(size, start, end) of the longest run of carets <= CARET_GAP apart."""
    offs = [i for i, c in enumerate(stripped) if c == "^"]
    best = (0, 0, 0)
    run = []
    for k, off in enumerate(offs):
        run = run + [off] if k and off - offs[k - 1] <= CARET_GAP else [off]
        if len(run) > best[0]:
            best = (len(run), run[0], run[-1])
    return best


def _caret_snippet(stripped, start, end, width=100):
    """The line around the cluster, not its first `width` characters.

    A LATIN line is noise end to end, so its first 100 characters are a fair
    sample of it. A caret cluster is often a short burst a long way into a
    paragraph of ordinary English, and the first 100 characters of that line
    show the reviewer nothing at all.
    """
    pad = max(0, (width - (end - start + 1)) // 2)
    lo, hi = max(0, start - pad), min(len(stripped), end + 1 + pad)
    return (("..." if lo else "") + stripped[lo:hi]
            + ("..." if hi < len(stripped) else ""))


def resolve(stem):
    return PDF_DIR / f"{stem}.pdf", MD_DIR / f"{stem}.md"


def _strip_fenced(lines):
    """Yield (index, line, in_code) so callers can skip fenced code blocks."""
    in_code = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
            yield i, line, True
            continue
        yield i, line, in_code


def find_candidates(lines):
    """Return (comment_candidates, raw_candidates, latin_candidates,
    caret_candidates, inline_candidates, greek_candidates, resolved,
    deferred, guessed, unchecked, removed, removed_bad) as lists/sets of
    0-based line indices, each with a reason string.

    `removed` and `removed_bad` split the `script-removed` markers by whether
    they carry the `page=` and `rect=` the marker requires; see MARKER_RE.
    Neither retires a line -- see the loop below."""
    comment_candidates, raw_candidates = [], []
    latin_pre = []   # noisy lines, before the gloss-window test below
    caret_pre = []   # caret clusters, likewise
    inline_pre = []  # anchor spans, before the LATIN/CARET precedence below
    greek_pre = []   # lookalike spans, before the precedence below
    content = []     # (index, stripped) for every non-blank, non-marker line
    resolved, deferred, guessed, unchecked = set(), set(), set(), set()
    removed, removed_bad = set(), set()
    marker_bucket = {"ok": resolved, "deferred": deferred, "guess": guessed,
                     "unchecked": unchecked}
    prev_content_idx = None
    # table_block: the run of pipe-table-row indices actively being built (a
    # genuine gap -- a blank line or other content -- ends it, same as real
    # GFM table syntax). last_table_block: the most recently *finished* run,
    # kept around through blank lines so a marker separated from its table by
    # one (GitHub's renderer wants that separation -- see the rect= note)
    # still resolves every row in it, not just the last one. Real new content
    # (not blank, not a marker) clears both, so a marker further down the
    # file can't reach back past unrelated lines to an old table.
    table_block = []
    last_table_block = []
    for i, line, in_code in _strip_fenced(lines):
        stripped = line.strip()
        if not stripped:
            if table_block:
                last_table_block = table_block
                table_block = []
            continue
        # A kramdown attribute list (`{: .no-head}`) is a rendering
        # instruction about the block above it, not a line of the page. Every
        # test below already skips one; the attribution above must skip it
        # too, or an IAL between a table and its `script-ok` marker becomes
        # `prev_content_idx` and the marker settles the IAL instead of the
        # table's rows. That is how IS_002's four Persian legend tables --
        # 17 settled lines -- reopened the moment the tables were classed.
        # Transparent, not a gap: it must not end `table_block` either, since
        # in kramdown it belongs to the table it follows.
        if stripped.startswith("{:") and stripped.endswith("}"):
            continue
        m = MARKER_RE.search(line)
        if m and m.group(1) == "removed":
            # A removal marker retires nothing. The text it excuses is not in
            # the file, so the only line it could reach -- `prev_content_idx`,
            # or the table block above it -- is somebody else's content, and
            # silencing that is how a removal marker would hide a second
            # defect behind the first. It is counted, reported, and read by
            # `detect_figures.py` and `detect_eaten_damage.py`; it is never
            # in `handled`.
            text = m.group(0)
            ok = (REMOVED_PAGE_RE.search(text) and REMOVED_RECT_RE.search(text))
            (removed if ok else removed_bad).add(i)
            if not MARKER_RE.sub("", stripped).strip():
                continue            # a marker on its own line is not content
            m = None                # written inline: screen the line as usual
        if m and MARKER_RE.sub("", stripped).strip():
            # An inline marker -- a reading written into a prose line, with
            # its marker right after it -- marks its own line. The line is
            # still content, and still screened for anything else in it.
            marker_bucket[m.group(1)].add(i)
            m = None
        if m:
            target = prev_content_idx
            if target is not None:
                bucket = marker_bucket[m.group(1)]
                if table_block and table_block[-1] == target:
                    bucket.update(table_block)
                elif last_table_block and last_table_block[-1] == target:
                    bucket.update(last_table_block)
                else:
                    bucket.add(target)
            continue
        content.append((i, stripped))
        if in_code:
            prev_content_idx = i
            table_block = []
            last_table_block = []
            continue

        is_table_row = stripped.startswith("|")
        if is_table_row and table_block and table_block[-1] == prev_content_idx:
            table_block.append(i)
        elif is_table_row:
            table_block = [i]
        else:
            table_block = []
            last_table_block = []

        oc = OCR_COMMENT_RE.search(line)
        if oc and COMMENT_KEYWORDS.search(oc.group(0)):
            comment_candidates.append((i, oc.group(0)[:100]))

        # Foreign-script runs *outside* any HTML comment on the line -- an
        # OCR comment already documents the ones inside comments; a run
        # sitting bare in rendered prose is the undocumented case.
        #
        # RAW_RE, the narrow set: this is the presuming verdict, and it reads
        # our own text with no second opinion to check it against. A script
        # the corpus only quotes -- Cyrillic bibliography -- would be
        # thousands of findings here and is deliberately out of reach.
        visible = re.sub(r"<!--.*?-->", "", line)
        has_foreign = False
        for run in RAW_RE.findall(visible):
            if len(run) >= MIN_CHARS:
                raw_candidates.append((i, stripped[:100]))
                has_foreign = True
                break

        # A line RAW already owns is not a LATIN finding -- reporting it twice
        # would just inflate the count. Nor is a pipe-table row, an IAL, or a
        # line carrying a marker comment: a figure marker's prose reads as
        # noise to this test and is not a legend.
        reportable = (not has_foreign and not is_table_row
                      and not stripped.startswith("{:")
                      and "<!--" not in stripped)
        if reportable and _latin_line_is_noisy(stripped):
            latin_pre.append((i, stripped[:100]))
        # A line LATIN already has is not reported twice; the whole point of
        # this test is the legends its consecutive-run requirement drops.
        elif reportable:
            size, lo, hi = _caret_cluster(stripped)
            if size >= CARET_MIN:
                caret_pre.append((i, _caret_snippet(stripped, lo, hi)))
        # INLINE runs on every content line, including the ones `reportable`
        # excludes. A line carrying an HTML comment is out of LATIN's and
        # CARET's reach on purpose -- a figure marker's prose reads as noise
        # to a whole-line test -- but a paragraph with a `<!-- page-start -->`
        # at the end of it is still a paragraph, and two of ONS_171's six
        # legends are in one. Blanking the comment is enough here, because
        # this test scores a span and not the line around it. One line may
        # carry two legends far apart, so it reports spans, not lines.
        if not is_table_row and not stripped.startswith("{:"):
            blanked = re.sub(r"<!--.*?-->", _blank, stripped)
            for lo, hi in _inline_spans(blanked, _glyph_ok(stripped)):
                inline_pre.append((i, _caret_snippet(blanked, lo, hi)))

            # GREEK, on the same blanked line and with the same table-row
            # and IAL skips, plus one of its own: an ATX heading. A
            # capitalised English title is drawn from this set as readily as
            # a legend is -- an all-caps article title was one of #294's two
            # measured false positives -- and a heading is
            # `restore-headings`' property anyway.
            if not stripped.startswith("#"):
                for lo, hi in _greek_spans(blanked):
                    greek_pre.append((i, _caret_snippet(blanked, lo, hi)))

        prev_content_idx = i

    # The gloss may be on the legend's own line (`Obv. ... Rev. ...`) or in the
    # paragraph beside it -- a legend set on its own line with "Which means ..."
    # under it is the commonest shape in this corpus.
    at = {idx: k for k, (idx, _) in enumerate(content)}

    def with_gloss(pre):
        out = []
        for i, why in pre:
            k = at.get(i)
            if k is None:
                continue
            lo = max(0, k - LATIN_GLOSS_WINDOW)
            hi = min(len(content), k + LATIN_GLOSS_WINDOW + 1)
            if any(LATIN_GLOSS_RE.search(content[j][1]) for j in range(lo, hi)):
                out.append((i, why))
        return out

    latin_c, caret_c = with_gloss(latin_pre), with_gloss(caret_pre)
    # Precedence against what LATIN and CARET actually *report*, not against
    # what they considered. Both drop a line whose gloss window is empty, and
    # suppressing INLINE on the strength of a finding that was itself dropped
    # loses the span entirely -- which is how ONS_171 line 1042 went missing.
    owned = {i for i, _ in raw_candidates + latin_c + caret_c}
    inline_candidates = [(i, why) for i, why in inline_pre if i not in owned]
    # GREEK yields to every Markdown-side verdict that reports, INLINE and
    # COMMENT included, where INLINE yields only to the three above it. The
    # asymmetry is the populations, not politeness: INLINE's lines are visibly
    # damaged and worth reporting twice under two labels, while GREEK's whole
    # population is lines that read as clean English. If any other verdict
    # already names such a line, the legend on it is already on somebody's
    # worklist, and a second label on it only inflates the count. 39 of the
    # 109 lines this test finds are `RAW`'s since #294 part 1 -- the
    # half-converted `BAΣIΛEΩΣ ANTIOXOY` shape, where the Greek that survived
    # raises the line and the lookalikes beside it are the same legend.
    greek_owned = owned | {i for i, _ in inline_candidates + comment_candidates}
    greek_candidates = [(i, why) for i, why in greek_pre
                        if i not in greek_owned]
    return (comment_candidates, raw_candidates, latin_c, caret_c,
            inline_candidates, greek_candidates, resolved, deferred, guessed,
            unchecked, removed, removed_bad)


def cmd_screen(args):
    needs_attention = False
    for stem in args.stems:
        pdf_path, md_path = resolve(stem)
        if not md_path.exists():
            print(f"{stem}: no Markdown at {md_path}")
            continue
        lines = md_path.read_text(encoding="utf-8").splitlines()
        (comment_c, raw_c, latin_c, caret_c, inline_c, greek_c,
         resolved, deferred, guessed, unchecked, removed,
         removed_bad) = find_candidates(lines)
        script_raw = None if args.no_script else script_candidates(stem, lines)
        has_second = script_raw is not None
        # A line any Markdown-side verdict already owns is not a SCRIPT
        # finding too. The second encoding is a different oracle, not a
        # second opinion, and what makes it worth running is the lines no
        # amount of staring at our own Latin can reach.
        #
        # GREEK is deliberately *not* in this set, and it is the one
        # Markdown-side verdict that is not. The rule above was written when
        # every verdict on our own text was weaker evidence than the
        # comparison -- a guess about a shape, against a fact about two
        # encodings. GREEK makes the same claim as SCRIPT, from one oracle
        # where SCRIPT has two, and the second oracle is what makes the
        # reading recoverable by alignment instead of by opening the page.
        # Suppressing SCRIPT on the strength of it would throw the better
        # evidence away. 17 lines in 7 files are in both, and a line in both
        # is better evidenced rather than twice the work -- the same
        # deliberate overlap INLINE keeps with `detect_confused_glyphs.py`.
        taken = {i for i, _ in raw_c + latin_c + caret_c + inline_c}
        script_c = [(i, why) for i, why in (script_raw or [])
                    if i not in taken]
        # An `unchecked` line carries real script, so it must not re-flag as
        # RAW -- but unlike the other three it is not settled, so it is added
        # back into the count below.
        handled = resolved | deferred | guessed | unchecked

        def open_items(cands):
            return [(i, why) for i, why in cands if i not in handled]

        open_comment = open_items(comment_c)
        open_raw = [] if args.no_raw else open_items(raw_c)
        open_latin = [] if args.no_latin else open_items(latin_c)
        open_caret = [] if args.no_caret else open_items(caret_c)
        open_inline = [] if args.no_inline else open_items(inline_c)
        open_greek = [] if args.no_greek else open_items(greek_c)
        open_script = open_items(script_c)
        # LATIN and CARET are leads, not verdicts -- around one in five and
        # around one in eight respectively is something else -- so neither
        # ever counts towards "to review" or the exit status. A file whose
        # only findings are leads still screens clean. INLINE and GREEK are
        # leads for the same reason: both read our own Markdown with no
        # second opinion to check them against, at around two in three and
        # nineteen in twenty respectively.
        # UNCHECKED counts. A `script-guess` has been through Tier 2 -- the
        # page was rendered, the strokes read, cspell run -- so it is a
        # finished reading somebody may yet revise. A `script-unchecked` has
        # been through none of that: it is a word crop read in passing, and
        # leaving it out of the exit status would make "a later pass will
        # confirm it" a hope rather than a worklist entry.
        # A `script-removed` missing its `page=`/`rect=` is outstanding work,
        # not a settled verdict: it is the one marker whose subject is gone,
        # so an unanchored one records a deletion nobody can go back and
        # check, and a rectless one blankets its page in `detect_figures.py`.
        n_open = (len(open_comment) + len(open_raw) + len(unchecked)
                  + len(removed_bad))
        if n_open:
            needs_attention = True
        status = "nothing outstanding" if not n_open else f"{n_open} to review"
        leads = ""
        if latin_c and not args.no_latin:
            leads += f", {len(latin_c)} latin run(s)"
        if caret_c and not args.no_caret:
            leads += f", {len(caret_c)} caret cluster(s)"
        if inline_c and not args.no_inline:
            leads += f", {len(inline_c)} inline span(s)"
        if greek_c and not args.no_greek:
            leads += f", {len(greek_c)} greek lookalike(s)"
        # "no second encoding" and "0 script span(s)" are different facts and
        # are printed differently, the way `boundaries` and `words` do it: a
        # bare 0 here would read as "clean" when it means "never asked".
        if not args.no_script:
            leads += (f", {len(script_c)} script span(s)" if has_second
                      else ", no second encoding")
        print(
            f"{stem}: {len(comment_c)} flagged comment(s), {len(raw_c)} raw run(s){leads} | "
            f"RESOLVED {len(resolved)}  GUESSED {len(guessed)}  "
            f"UNCHECKED {len(unchecked)}  DEFERRED {len(deferred)}  "
            f"REMOVED {len(removed) + len(removed_bad)} -- {status}"
        )
        # GUESSED lines are content-added-but-unverified -- surface them every
        # run, not just under -v, so a "plausible guess" doesn't quietly
        # become the permanent reading nobody double-checks.
        for i in sorted(guessed):
            print(f"  GUESS    md line {i + 1}: {lines[i].strip()[:100]!r}")
        for i in sorted(unchecked):
            print(f"  UNCHECKED md line {i + 1}: {lines[i].strip()[:100]!r}")
        for i in sorted(removed_bad):
            print(f"  REMOVED  md line {i + 1}: {_removed_why(lines[i])} -- "
                  f"{lines[i].strip()[:80]!r}")
        for i, why in open_comment:
            print(f"  COMMENT  md line {i + 1}: {why!r}")
        for i, why in open_raw:
            print(f"  RAW      md line {i + 1}: {why!r}")
        for i, why in open_latin:
            print(f"  LATIN    md line {i + 1}: {why!r}")
        for i, why in open_caret:
            print(f"  CARET    md line {i + 1}: {why!r}")
        for i, why in open_inline:
            print(f"  INLINE   md line {i + 1}: {why!r}")
        for i, why in open_greek:
            print(f"  GREEK    md line {i + 1}: {why!r}")
        for i, why in open_script:
            print(f"  SCRIPT   md line {i + 1}: {why!r}")
    sys.exit(1 if needs_attention else 0)


def _removed_why(line):
    """Which half of a `script-removed` marker's anchor is missing."""
    missing = [name for name, rx in (("page=", REMOVED_PAGE_RE),
                                     ("rect=", REMOVED_RECT_RE))
               if not rx.search(line)]
    return "script-removed with no " + " and no ".join(missing)


def cmd_rows(args):
    """`file<TAB>label line N<TAB>anchor`, the form `shared/crop_sheets.py` takes.

    Three populations, one per `--only`, because `survey.py` wants one row for
    each and they do not share an oracle or a unit.

    `LEGENDS` is the screen's own worklist: `RAW`, `COMMENT` and `UNCHECKED`,
    the three verdicts its exit status counts. It used to be left out of the
    table on the grounds that the exit status already carried it -- which is
    true and is not enough. The exit status is one boolean per file, so it
    says *whether* a file has script work and never *how much*, and the table
    exists precisely so that picking the next file is a sort rather than a
    run of every screen. `ONS_222` is the case that settled it: the table
    showed 217 findings across four rows while this screen reported 176 raw
    runs on the same file, and the table's own footer told the reader to do
    script work next. 2,654 findings in 125 files were counted nowhere. It is
    `detect_section_heads.py`'s `sections` row again (#299), and cheap for the
    same reason -- no render, no second encoding, fifteen seconds corpus-wide.

    `INLINE` and `SCRIPT` are the two span leads, measured per span.

    `--only` exists because the two have different oracles and so different
    failure modes. INLINE reads our own Markdown and can be measured on any
    file; SCRIPT needs a second encoding, and not every file has one. Asked
    together on a file with none, this command answers with the INLINE count
    alone and no way to say that half the question went unasked -- which is
    the shape of #300. Asked one at a time, `--only SCRIPT` can exit 2 ("could
    not reach my inputs") where `--only INLINE` still answers.

    The third field is a line in the Markdown, not a page of the scan. Find
    the page from the nearest `<!-- page-start -->` above it.
    """
    only = getattr(args, "only", None)
    # The two marker populations need the scan and share none of the
    # Markdown-only machinery below, so they go to their own reader rather
    # than paying for `find_candidates` on every file.
    if only in ("MARKER-PAGES", "MARKER-MISMATCH"):
        _marker_rows(args.stems, only)
    rows, unreachable = [], 0
    for stem in args.stems:
        _pdf, md_path = resolve(stem)
        if not md_path.exists():
            print(f"{stem}: no Markdown at {md_path}", file=sys.stderr)
            unreachable += 1
            continue
        lines = md_path.read_text(encoding="utf-8").splitlines()
        (comment_c, raw_c, latin_c, caret_c, inline_c, greek_c,
         resolved, deferred, guessed, unchecked, removed,
         removed_bad) = find_candidates(lines)
        handled = resolved | deferred | guessed | unchecked
        # GREEK is out of this set on purpose; see the note in `cmd_screen`.
        taken = {i for i, _ in raw_c + latin_c + caret_c + inline_c}
        found = []
        if only == "LEGENDS":
            # `cmd_screen`'s `n_open`, in rows. An `unchecked` line is in
            # `handled` -- it carries real script, so it must not re-flag as
            # RAW -- and is still open work, which is the one place this
            # cannot reuse the filter below.
            open_raw = [(i, why) for i, why in raw_c if i not in handled]
            open_com = [(i, why) for i, why in comment_c if i not in handled]
            work = ([("RAW", i, why) for i, why in open_raw]
                    + [("COMMENT", i, why) for i, why in open_com]
                    + [("UNCHECKED", i, lines[i].strip()[:100])
                       for i in sorted(unchecked)]
                    # In `n_open` above, so in the rows too, or `screens.tsv`
                    # and the screen disagree about the same file.
                    + [("REMOVED", i, _removed_why(lines[i]))
                       for i in sorted(removed_bad)])
            for label, i, why in sorted(work, key=lambda r: (r[1], r[0])):
                rows.append(f"{stem}\t{label} line {i + 1}\t{why.strip('. ')}")
            # A finding a marker has already answered, on the two heading
            # screens' model: kept out of the worklist, because a rejection
            # that still buys a page crop is not a rejection, but not allowed
            # to vanish with it either. `unchecked` is not in here -- it is a
            # reading nobody has confirmed, and it counts as work.
            settled = ((len(raw_c) - len(open_raw))
                       + (len(comment_c) - len(open_com)))
            if settled:
                print(f"# excepted {settled} {stem}")
            continue
        if only == "CODES":
            # Its own branch rather than a line in `found`, because the
            # filter below drops a finding whose line is already `handled`
            # and a CODES finding on a marked line is the one this verdict
            # most wants to report: a `script-ok` over a line that still
            # holds raw codes is a marker overstating what was decoded,
            # which is how #430's half-decoded legend passed every screen.
            spans = codes_candidates(stem, lines)
            if spans is None:
                pdf_path, _ = resolve(stem)
                why = ("no PDF at " + str(pdf_path) if not pdf_path.exists()
                       else "no display font in " + pdf_path.name)
                print(f"{stem}: {why} -- CODES not measured", file=sys.stderr)
                unreachable += 1
            else:
                for i, snippet in spans:
                    rows.append(f"{stem}\tCODES line {i + 1}\t"
                                f"{snippet.strip('. ')}")
            continue
        if only in (None, "INLINE"):
            found += [("INLINE", i, why) for i, why in inline_c]
        # GREEK reads our own Markdown, so like INLINE it is measurable on
        # every file and never exits 2. It is not in the `None` default: that
        # default is the crop-sheet pair, and a lookalike legend needs the
        # page read rather than a word crop.
        if only == "GREEK":
            found += [("GREEK", i, why) for i, why in greek_c]
        if only in (None, "SCRIPT"):
            spans = script_candidates(stem, lines)
            if spans is None:
                # `script_candidates` returns None, not [], for exactly this:
                # no second encoding, so nothing was asked. The INLINE rows
                # above are still printed -- they are a real measurement of a
                # different population -- but the exit code says this run is
                # not an answer about SCRIPT.
                print(f"{stem}: no second encoding "
                      f"(looked in {SECOND_DIR / stem})", file=sys.stderr)
                unreachable += 1
            else:
                found += [("SCRIPT", i, why) for i, why in spans
                          if i not in taken]
        for label, i, why in sorted(found, key=lambda r: (r[1], r[0])):
            if i in handled:
                continue
            # The screen's snippet is centred on the span and marks the trim
            # with `...`. That is for a reader; `crop_sheets.py` searches the
            # page for this string, and a leading ellipsis matches nothing.
            rows.append(f"{stem}\t{label} line {i + 1}\t{why.strip('. ')}")
    print("\n".join(rows))
    # 2 before 1: a run that could not reach one of its oracles has not
    # measured what it was asked about, whatever it found with the other.
    sys.exit(2 if unreachable else (1 if rows else 0))


# A kramdown block attribute list, which is a whole line and this toolchain's
# own: `{: start="27"}` over a renumbered list, `{: #art-...}` naming an
# article's anchor.  Its words are not on the scan, so a probe set that holds
# them scores every page of the PDF at zero for them -- and an article anchor's
# slug is seven such words at a stroke.  Line-anchored for the reason
# `garble_tiles.ATTR_RE` gives: the unanchored form also matches a brace the
# page printed, and the corpus has those.
ATTR_LINE_RE = re.compile(r"^[ \t]*\{:[^{}\n]*\}[ \t]*$")


def _distinctive_words(lines, center, window=4, min_len=5):
    lo, hi = max(0, center - window), min(len(lines), center + window + 1)
    words = set()
    for line in lines[lo:hi]:
        if ATTR_LINE_RE.match(line):
            continue
        for w in re.findall(r"[A-Za-z]{%d,}" % min_len, line):
            words.add(w.lower())
    return words


def cmd_locate(args):
    pdf_path, md_path = resolve(args.stem)
    lines = md_path.read_text(encoding="utf-8").splitlines()
    idx = args.line - 1
    words = _distinctive_words(lines, idx, window=args.window)
    if not words:
        sys.exit("no distinctive words found near that line -- widen --window")
    doc = fitz.open(pdf_path)
    scores = []
    for pno, page in enumerate(doc):
        text = page.get_text().lower()
        hits = sum(1 for w in words if w in text)
        if hits:
            scores.append((hits, pno))
    scores.sort(reverse=True)
    print(f"searched {len(words)} distinctive word(s): {', '.join(sorted(words))}")
    for hits, pno in scores[:5]:
        print(f"  page {pno} (0-based): {hits}/{len(words)} words matched")
    if not scores:
        print("  no page matched -- the surrounding text may itself be OCR garble; widen --window")


# The `page=N` markers check-markers verifies -- figure and script-ok/guess/
# deferred. N is the 0-based PDF page index (what `render --page` takes),
# never the printed folio or a 1-based count. table-ok/deferred use the same
# convention but are skipped: they sit after the table they retire, beside the
# next page's text, so nearby words point at the wrong page. detect_tables.py
# `screen` is the check for those.
PAGE_MARKER_RE = re.compile(
    r"<!--\s*(figure|script-ok|script-guess|script-unchecked|script-deferred)"
    r"\s+page=(\d+)")


def marker_findings(stem, window=4, max_pages=3, min_hits=2,
                    use_boundaries=True):
    """Every `page=` marker in one file, with its verdict and its evidence.

    `None` where the inputs could not be reached -- no Markdown, or no scan
    to check the Markdown against. That is #300's rule: a screen that could
    not ask the question must not answer `0`, because a zero with today's
    date on it invites nobody to look again.

    Shared by `check-markers`, which prints this for a person, and `rows`,
    which prints it for `survey.py`. One implementation, so the table and the
    screen can never disagree about what a finding is -- which is the whole
    reason the table exists.
    """
    pdf_path, md_path = resolve(stem)
    if not pdf_path.exists() or not md_path.exists():
        return None
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    marks = [(i, m.start(), m.group(1), int(m.group(2)))
             for i, line in enumerate(lines)
             for m in PAGE_MARKER_RE.finditer(line)]
    if not marks:
        return []
    starts = (page_markers.boundaries(text)
              if use_boundaries and page_markers is not None else [])
    doc = fitz.open(pdf_path)
    texts = [page.get_text().lower() for page in doc]
    out = []
    for i, col, kind, n in marks:
        words = _distinctive_words(lines, i, window=window)
        words = {w for w in words
                 if 0 < sum(w in t for t in texts) <= max_pages}
        scores = [sum(w in t for w in words) for t in texts]
        top = max(scores) if scores else 0
        ties = [p for p, s in enumerate(scores) if s == top]

        # Witness one: the words.
        if n >= len(texts):
            said = "RANGE"
        elif top < min_hits:
            said = "weak"
        elif scores[n] >= top:
            said = "ok"
        elif n >= 1 and scores[n - 1] == top:
            said = "OFF-BY-1"
        else:
            said = "MISMATCH"

        # Witness two: the file's own page-start boundaries.
        win = page_markers.window(starts, i + 1, col) if starts else None
        lo = hi = None
        if win is not None:
            lo, hi = win
            hi = len(texts) - 1 if hi is None else hi
        keeps_n = win is not None and lo <= n <= hi
        keeps_target = win is not None and 0 <= n - 1 and lo <= n - 1 <= hi

        verdict, target = said, None
        if said == "OFF-BY-1":
            if win is None or (keeps_n and keeps_target):
                verdict = "UNWITNESSED"      # one witness, or a window
            elif keeps_target:               # that admits both pages
                target = n - 1               # both witnesses agree
            else:
                verdict = "DISPUTED"
        elif said == "RANGE":
            target = n - 1 if keeps_target else None
        elif said in ("ok", "weak") and win is not None and not keeps_n:
            verdict = "BOUNDARY"

        out.append(dict(row=i + 1, kind=kind, page=n, verdict=verdict,
                        target=target, here=(scores[n] if n < len(texts)
                                             else None),
                        top=top, ties=ties, win=(None if win is None
                                                 else (lo, hi))))
    return out


def _marker_detail(f):
    """The evidence behind one finding, as one line a person can act on."""
    # The target, never `max(scores)`: that is the *first* index attaining the
    # top score, so a tie names a page nowhere near the marker (IS_004:260
    # would print 3 for a marker whose OFF-BY-1 verdict is about page 5). The
    # tie set is printed instead, because a tie is what makes a verdict weak.
    where = ", ".join(str(p) for p in f["ties"][:4])
    if len(f["ties"]) > 4:
        where += ", ..."
    win = f"[{f['win'][0]},{f['win'][1]}]" if f["win"] else "none"
    here = f["here"] if f["here"] is not None else "-"
    return (f"{f['kind']} page={f['page']} -> "
            f"{f['target'] if f['target'] is not None else '?'}  "
            f"(scored {here}; top {f['top']} on "
            f"{'pages' if len(f['ties']) > 1 else 'page'} {where}; "
            f"page-start {win})")


# What `marker-pages` counts: a marker somebody has to settle. `MISMATCH` is
# deliberately not here -- see `marker-mismatch` in survey.py. `BOUNDARY` is
# not either: it is an uncalibrated lead, and a lead must not put a file on a
# worklist. `weak` and `ok` are not findings at all.
MARKER_WORK = ("OFF-BY-1", "DISPUTED", "UNWITNESSED", "RANGE")


def _marker_rows(stems, only):
    """The `marker-pages` and `marker-mismatch` rows `survey.py` asks for.

    Two rows rather than one, on `glyphs`/`variants`' model -- that split is
    justified in `survey.py` as "the two mean different things: `glyphs`
    reaches zero on a finished file, and this is a standing backlog". Same
    here:

    * `marker-pages` is a worklist. Every verdict in it is one somebody can
      settle with a render, and a finished file reaches 0.
    * `marker-mismatch` is the 307-marker backlog #307 put out of scope, where
      the words put the marker's page nowhere near the top. Nobody has scoped
      it, and it must not hold a file's worklist off zero for years.

    `BOUNDARY` is in neither: an uncalibrated lead must not put a file on a
    worklist, the rule this screen already applies to LATIN, CARET and GREEK.
    `ok` and `weak` are not findings.

    The third field names a line in the Markdown, not a page of the scan --
    the same convention as the rows above it.
    """
    want = MARKER_WORK if only == "MARKER-PAGES" else ("MISMATCH",)
    rows, unreachable = [], 0
    for stem in stems:
        found = marker_findings(stem)
        if found is None:
            print(f"{stem}: no scan to check the markers against",
                  file=sys.stderr)
            unreachable += 1
            continue
        rows.extend(f"{stem}\t{f['verdict']} line {f['row']}\t"
                    f"{_marker_detail(f)}"
                    for f in found if f["verdict"] in want)
    print("\n".join(rows))
    sys.exit(2 if unreachable else (1 if rows else 0))


def cmd_check_markers(args):
    """Check that each `page=N` marker sits next to text found on PDF page N.

    **Two witnesses, because one is not enough.** The first is the word
    score: pages ranked by distinctive words (5+ letters) from the marker
    line and a few lines around it, counting only words that occur on at most
    --max-pages pages so boilerplate doesn't vote. Working #307's corpus half
    measured how good that is on its own, and the answer is 81%: of 289
    repairs it asked for, **56 were wrong**. It is a bag of words, so it
    misreads a page that is mostly artwork (ONS_123's monogram tables), a
    text-poor page, and a page whose body quotes the words of the caption.

    The second witness is in the file already. `page_markers.py` wrote a
    `<!-- page-start page=N -->` at every page boundary in 261 files by
    aligning the Markdown against the PDF text layer word by word, so the
    page a line came from can be read off its own file for nothing. Where the
    two agree the repair is mechanical; where they disagree this says so and
    names no target, which is exactly the set that needs somebody to look.

    Verdicts:
      ok           both witnesses are content with page N
      OFF-BY-1     both say N-1: the marker was written 1-based or from the
                   printed folio, and N-1 is the repair
      DISPUTED     the words say N-1, the boundaries say otherwise -- render
                   the page and decide; do not sweep it
      UNWITNESSED  the words say N-1 and nothing corroborates: the file has no
                   boundaries, or the boundary admits both pages
      BOUNDARY     the words are content and the boundaries are not. Reported
                   as a lead and kept out of the exit status: it is new
                   signal, nobody has yet looked at a sample of it, and an
                   uncalibrated verdict must not fail somebody's pass
      MISMATCH     some other page wins (a larger defect; out of #307's scope)
      RANGE        N is past the last page -- certainly not 0-based
      weak         too little matching text for the words to judge

    A boundary is the stronger witness, never an infallible one: ONS_122:199
    sits in the window for page 5 and its figure really is on page 6. That is
    why DISPUTED reports and refuses to name a target.

    **The two witnesses share one blind spot, so OFF-BY-1 is not a licence to
    sweep either.** A plate at the top of page N is referred to by text that
    ends page N-1, and the marker goes with the text: the words score N-1
    because that is where the prose is, and the boundary says N-1 for the same
    reason. Both are then wrong together. On this corpus that is *every*
    surviving OFF-BY-1 -- 3 of them, each rendered: OP_026:150 is the worked
    case, where page 1 holds the GROUP B type descriptions and the "plate of
    six photographs" the marker names is on page 2, where the marker already
    pointed. The pair's worth is the 306 demands it stopped making, not a
    verdict you can apply unseen.
    """
    stems = args.stems or sorted(
        p.stem for p in MD_DIR.glob("*.md")
        if (PDF_DIR / f"{p.stem}.pdf").exists())
    counts = {}
    flagged = unreachable = 0
    for stem in stems:
        found = marker_findings(stem, args.window, args.max_pages,
                                args.min_hits, not args.no_boundaries)
        if found is None:
            print(f"{stem}: no scan to check the markers against",
                  file=sys.stderr)
            unreachable += 1
            continue
        for f in found:
            verdict = f["verdict"]
            counts[verdict] = counts.get(verdict, 0) + 1
            if verdict in MARKER_WORK or verdict in ("MISMATCH", "BOUNDARY") \
                    or (args.verbose and verdict == "weak"):
                flagged += verdict in MARKER_WORK or verdict == "MISMATCH"
                print(f"{verdict:11} {stem}:{f['row']}  {_marker_detail(f)}")
    print("summary: " + "  ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    # 2 before 1, as everywhere else: a run that could not reach its inputs
    # has not measured what it was asked about, whatever it found elsewhere.
    sys.exit(2 if unreachable else (1 if flagged else 0))


def cmd_stoplist(args):
    """Reprint `GREEK_KNOWN`: every candidate token in the corpus that
    `cspell.config.yaml` already accepts.

    One batched call over the ~270 candidate tokens corpus-wide, not one call
    per file -- cspell costs about three seconds a process, and the PAIR gate
    is wanted inside a screen that `survey.py` runs 266 times. Paste the
    output over the constant and say in the commit what moved.
    """
    tokens = set()
    for md in sorted(MD_DIR.glob("*.md")):
        for line in md.read_text(encoding="utf-8").splitlines():
            tokens.update(t for _, t in _greek_hits(line))
    if not tokens:
        sys.exit(f"no candidate tokens under {MD_DIR} -- nothing to measure")
    # Same scratch-file dance as `cmd_spellcheck`, and for the same reason:
    # cspell reports "0 files checked" for a path outside the repo.
    fd, tmp_path = tempfile.mkstemp(suffix=".md", dir=str(MD_DIR),
                                    prefix=".stoplist_scratch_")
    with open(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(tokens)))
    try:
        result = subprocess.run(
            ["cspell", "--config", str(CSPELL_CONFIG), "--no-progress",
             "--words-only", "--unique", tmp_path],
            capture_output=True, text=True,
        )
    except FileNotFoundError:
        # #300's exit 2: a screen that could not reach its inputs says so.
        print("cspell not found on PATH -- npm install --global cspell "
              "(see fix-ocr's own setup)", file=sys.stderr)
        sys.exit(2)
    finally:
        pathlib.Path(tmp_path).unlink(missing_ok=True)
    unknown = {w.strip().upper() for w in result.stdout.splitlines() if w.strip()}
    known = sorted(t for t in tokens if t not in unknown)
    print(textwrap.fill(" ".join(known), 72,
                        initial_indent="    ", subsequent_indent="    "))
    print(f"# {len(known)} known of {len(tokens)} candidate tokens",
          file=sys.stderr)
    was = sorted(GREEK_KNOWN)
    if known != was:
        print(f"# GREEK_KNOWN is stale: "
              f"{len(set(known) - set(was))} to add, "
              f"{len(set(was) - set(known))} to drop", file=sys.stderr)


def cmd_spellcheck(args):
    """Check a guessed reading against the corpus's cspell config (ar/fa-ir
    dictionaries + islamic/chinese/indian-numismatics word lists). Used to
    fill in a script-guess marker's `spellcheck=` field -- this does not
    decide whether a guess is *correct*, only whether its words are already
    known vocabulary, which is one input to how much to trust the guess."""
    text = " ".join(args.text) if args.text else sys.stdin.read()
    # cspell silently reports "0 files checked" for a path outside the repo
    # (e.g. the system /tmp) -- the scratch file has to live inside the repo
    # tree for cspell to see it at all.
    fd, tmp_path = tempfile.mkstemp(suffix=".md", dir=str(MD_DIR), prefix=".spellcheck_scratch_")
    with open(fd, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        result = subprocess.run(
            ["cspell", "--config", str(CSPELL_CONFIG), "--no-progress", tmp_path],
            capture_output=True, text=True,
        )
    except FileNotFoundError:
        sys.exit("cspell not found on PATH -- npm install --global cspell (see fix-ocr's own setup)")
    finally:
        pathlib.Path(tmp_path).unlink(missing_ok=True)
    unknown = re.findall(r"Unknown word \((.+?)\)", result.stdout + result.stderr)
    if unknown:
        print(f"fail:{','.join(unknown)}")
        sys.exit(1)
    print("pass")
    sys.exit(0)


def default_render_path(stem, page, dpi, clip):
    """Name a render after exactly what it shows, so parallel agents never share
    a path unless they want the identical image -- in which case sharing it is
    harmless. A fixed name like /tmp/p.png lets one agent's page overwrite
    another's between the write and the Read."""
    name = f"p{page}-{dpi}"
    if clip:
        name += "-" + "_".join(str(round(v)) for v in clip)
    return pathlib.Path(tempfile.gettempdir()) / "ons-render" / stem / f"{name}.png"


def cmd_render(args):
    pdf_path, _ = resolve(args.stem)
    doc = fitz.open(pdf_path)
    page = doc[args.page]
    clip = fitz.Rect(*args.clip) if args.clip else None

    # No --dpi: take the cheap path -- about 2x what the scan holds, never above
    # the point where the vision budget throws the extra pixels away again.
    dpi = args.dpi
    chosen = False
    if dpi is None:
        dpi = render_budget.suggest_dpi(page, clip) if render_budget else 300
        chosen = True

    out = pathlib.Path(args.out) if args.out else default_render_path(args.stem, args.page, dpi, args.clip)
    out.parent.mkdir(parents=True, exist_ok=True)
    page.get_pixmap(dpi=dpi, clip=clip).save(str(out))

    line = f"saved {out} (page {args.page}, dpi {dpi}{' auto' if chosen else ''}{', clipped' if clip else ''}"
    if render_budget:
        line += f" | {render_budget.summary(page, clip, dpi)})"
    else:
        line += ")"
    print(line)
    if render_budget:
        # Explicit --dpi is always honoured; say so when it will not pay off.
        note = None if chosen else render_budget.advise(page, clip, dpi)
        if note is None:
            # Either way, say when the budget -- not the DPI -- is what is
            # limiting the view, because then the fix is --clip, not --dpi.
            note = render_budget.crop_hint(page, clip, dpi)
        if note:
            print(note)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("screen")
    p.add_argument("stems", nargs="+")
    p.add_argument("--no-raw", action="store_true", help="skip raw foreign-run detection, comment-flagged only")
    p.add_argument("--no-latin", action="store_true",
                   help="skip the LATIN leads (script pdfmd read as Latin gibberish)")
    p.add_argument("--no-caret", action="store_true",
                   help="skip the CARET leads (script pdfmd read as a heap of carets)")
    p.add_argument("--no-inline", action="store_true",
                   help="skip the INLINE leads (a legend printed inside a paragraph)")
    p.add_argument("--no-greek", action="store_true",
                   help="skip the GREEK leads (Greek capitals pdfmd read as "
                        "their Latin lookalikes)")
    p.add_argument("--no-script", action="store_true",
                   help="skip the SCRIPT leads (script the second encoding kept and we lost)")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("rows", help="INLINE + SCRIPT spans as crop_sheets.py rows")
    p.add_argument("stems", nargs="+")
    p.add_argument("--only", choices=("LEGENDS", "INLINE", "GREEK", "SCRIPT",
                                      "CODES",
                                      "MARKER-PAGES", "MARKER-MISMATCH"),
                   help="one population only. LEGENDS is the screen's own "
                        "worklist -- RAW, COMMENT and UNCHECKED, what the "
                        "exit status counts. The two span leads have "
                        "different oracles: INLINE reads our Markdown, "
                        "SCRIPT needs a second encoding and exits 2 without "
                        "one. `survey.py` always passes this, so each "
                        "population gets a row of its own and none can hide "
                        "another's silence. GREEK reads our Markdown too and "
                        "never exits 2. Without it: INLINE and SCRIPT, "
                        "the crop-sheet pair, unchanged. CODES asks the "
                        "PDF which spans are set in a broken display font "
                        "and exits 2 where there is none")
    p.set_defaults(func=cmd_rows)

    p = sub.add_parser("locate")
    p.add_argument("stem")
    p.add_argument("--line", type=int, required=True, help="1-based md line number of the candidate")
    p.add_argument("--window", type=int, default=4, help="md lines each side to pull distinctive words from")
    p.set_defaults(func=cmd_locate)

    p = sub.add_parser("check-markers", help="verify figure/script-* page=N markers point at the right 0-based PDF page")
    p.add_argument("stems", nargs="*", help="default: every jons/*.md")
    p.add_argument("--window", type=int, default=4, help="md lines each side to pull distinctive words from")
    p.add_argument("--max-pages", type=int, default=3, help="ignore words found on more PDF pages than this")
    p.add_argument("--min-hits", type=int, default=2, help="best page needs this many hits to judge")
    p.add_argument("-v", "--verbose", action="store_true", help="also list weak (unjudgeable) markers")
    p.add_argument("--no-boundaries", action="store_true",
                   help="judge on the word score alone, ignoring page-start "
                        "markers; every OFF-BY-1 then reports as UNWITNESSED, "
                        "which is what a one-witness verdict is")
    p.set_defaults(func=cmd_check_markers)

    p = sub.add_parser("stoplist",
                       help="regenerate GREEK_KNOWN from cspell.config.yaml")
    p.set_defaults(func=cmd_stoplist)

    p = sub.add_parser("spellcheck")
    p.add_argument("text", nargs="*", help="the guessed reading (or pipe it via stdin)")
    p.set_defaults(func=cmd_spellcheck)

    p = sub.add_parser("render")
    p.add_argument("stem")
    p.add_argument("--page", type=int, required=True, help="0-based PDF page index")
    p.add_argument("--dpi", type=int, default=None,
                   help="default: about 2x the scan's own resolution, capped at the point "
                        "where the vision budget stops using the extra pixels. An explicit "
                        "value is always honoured, with a note when it will not pay off")
    p.add_argument("--clip", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--out", help="default: $TMPDIR/ons-render/<STEM>/p<PAGE>-<DPI>[-<CLIP>].png -- read the path it prints")
    p.set_defaults(func=cmd_render)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
