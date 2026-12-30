#!/usr/bin/env python3
"""Find the newsletters' standing section heads glued into a neighbouring block,
and author bylines that `pdfmd` promoted to headings.

Companion to `detect_headings.py`, and deliberately a separate screen, because
it asks a different question and needs no PDF.

`detect_headings.py` starts from the scan: it finds a line *set apart on the
page* and asks whether the Markdown has it as a heading. Two common defects sit
outside that question, and it reports neither:

  1. A standing section head (`Lists Received`, `Other News`, `Auction News`,
     `From the Editor`, ...) glued either to the tail of the preceding paragraph
     or to the head of the following bold run-in. The screen misses these
     because the Markdown line it folds into matches the page's own line only
     in part, and the fuzzy match lands on the paragraph rather than the head.
     Measured over the corpus: 100 of them across 56 files, none reported.

  2. An author's initials promoted to a heading -- `# GPH`, `# M.B.`. The page
     *does* set those apart (they are right-justified at the foot of an
     article), so the screen matches them against the Markdown's `# GPH`, finds
     a heading, and reports `OK`. It has no test for the reverse error: a line
     correctly identified as set apart, but which is a byline rather than a
     head.

Both are decidable from the Markdown alone, which is what this screen does. A
closed vocabulary is the evidence: in this corpus these phrases, written
head-cased, are section heads and not prose. Three rules keep that from turning
into coincidence -- head-casing, which is what separates the head `Book
Reviews` from the prose `several book reviews, mainly in Dutch`; the reject
rules below, which drop quotations and contents listings; and the position
rules, which apply a cut only where there is exactly one place to put it.

Usage:
    detect_section_heads.py scan ONS_152 [ONS_153 ...]  # report, change nothing
    detect_section_heads.py scan --all                  # sweep jons/
    detect_section_heads.py scan ONS_152 -v             # show rejects too
    detect_section_heads.py rows ONS_152                # crop_sheets.py rows
    detect_section_heads.py fix  ONS_152                # rewrite the Markdown

`scan` exits non-zero when there is something to fix. Needs no PDF, no
PyMuPDF, and no numpy.
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
# Not wrapped in a try/except the way `exceptions` below is, and deliberately:
# the table is optional, but where a `fix` writes is structural. If `shared/`
# moves, this screen should fail loudly rather than quietly fall back to the
# repo-anchored path that #279 is about.
from mdpath import md_dir, resolve          # noqa: E402 -- after the path insert
try:
    import exceptions as exceptions_tsv
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None

# --- the vocabulary -------------------------------------------------------
# The newsletters' standing section heads, taken from the corpus's own heading
# lines rather than invented: every entry here appears as a `#` heading
# somewhere in jons/ (`ONS News` 58 times, `New and Recent Publications` 42,
# `Other News` 39, `Lists Received` 17, `Auction News` 16, ...).
#
# Deliberately NOT in this list, though they are also common heads:
# `Articles`, `Notes`, `References`, `Introduction`, `Bibliography`,
# `Conclusion`, `Obverse`, `Reverse`. Each is an ordinary English word that
# turns up in running prose ("the articles in this issue", "see notes below"),
# so the head-casing test cannot separate head from mention and the screen
# would be mostly false positives.
SECTION_HEADS = (
    "ONS News",
    "Other News",
    "Members News",
    "Members' News",
    "From the Editor",
    "Lists Received",
    "Auction News",
    "Book Reviews",
    "New and Recent Publications",
    "Some Recent Publications",
    "Obituary",
    "Obituaries",
)

# The trailing guard refuses a hyphen that continues the word, whether the
# rest follows on the same line or over a line break: ONS_168 cites
# `*ONS News-letter* 158, Winter 1998/99`, and ONS_112's references list
# ends a line `...The Trilingual coins, ONS News-` with `letter 85-86,
# Aug.-Oct. 1983` beginning the next. Neither is a section head.
HEAD_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(re.escape(h).replace(r"\ ", r"\s+") for h in SECTION_HEADS)
    + r")(?![A-Za-z0-9]|-[A-Za-z]|-\s*$)",
    re.IGNORECASE,
)

# The heads an *article* is built from, as against the ones a newsletter issue
# is built from. These are the words the list above refuses, and for the reason
# it gives: each is ordinary English, each turns up in running prose, and
# head-casing cannot tell `References` the head from `...with references to the
# Kufic series`. A vocabulary match alone would be mostly false positives.
#
# What lets them in is a second piece of evidence the standing heads do not
# need: the match must BE a complete emphasis run, by itself, with the
# delimiters its own. `...(Bartold 1968, 422). *References*` is a head glued to
# the paragraph above it. A mention in prose is lower-case and inside the
# sentence; it is never a `*References*` span that is the whole of a run. So
# the run shape stands in for the casing test, and these are admitted only
# through `article_head_matches` below, never through `head_matches`.
#
# Measured over `jons/` before being added: 106 of these sit at a block edge
# with the prose before them closing a sentence, and reading all 106 found no
# mention among them -- every one is a head the Markdown appended to the
# paragraph above or ran into the paragraph below. The looser shape they were
# tested against first, `any emphasis run ending a paragraph`, returns 3019
# hits and is useless: the corpus italicises a mint formula at the end of a
# sentence over and over (`sikka zad bar haft kishwar`, 40 times).
#
# The corrigendum family joined last (#464), on the same standard: these are
# `#` headings 17 times across `jons/` already -- `## Corrigenda` in ONS_219,
# `# SLG Corrigenda` in ONS_170, `## Corrigendum` in ONS_213 -- and the lone
# emphasis run they were missing from is glued to a paragraph in 9 files. The
# word was absent for no stated reason while `Addendum` and `Postscript`, which
# do the same job in the same place, were in from the start.
ARTICLE_HEADS = (
    "References", "Notes", "Bibliography", "Acknowledgements",
    "Acknowledgement", "Introduction", "Conclusions", "Conclusion",
    "Catalogue", "Articles", "Reviews", "Comments", "Discussion",
    "Appendix", "Summary", "Abstract", "Postscript", "Addendum",
    "Corrigendum", "Corrigenda", "Erratum", "Errata",
)
ARTICLE_HEAD_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(re.escape(h) for h in ARTICLE_HEADS)
    + r")(?![A-Za-z0-9]|-[A-Za-z]|-\s*$)",
    re.IGNORECASE,
)

# Words inside a head that a typesetter leaves lower-case. Everything else in a
# head-cased phrase starts with a capital; that is the whole test.
MINOR_WORDS = {"and", "the", "of", "to", "for", "from", "in", "on", "a", "an"}

# --- the byline shape -----------------------------------------------------
# A heading whose entire content is two to four capitals, or dotted initials:
# `# GPH`, `# M.B.`, `# B.N.H.`, `# SLG`. Two neighbouring shapes look
# identical and are excluded by vocabulary, because their fix is different:
#
#   table headers  -- `# REF`, `# SIZE`, `# MINT`, `# AH`, `# RY` and friends,
#                     around 120 of them, the column heads of catalogue tables
#                     `pdfmd` flattened. They belong to
#                     `restructure-flattened-md`.
#   reference sigla -- `# HDSL`, `# HYCD`, `# SHM`, ..., the abbreviation keys
#                     of a bibliography. ONS_219 alone has eight.
#
# Neither vocabulary can be recognised by shape, so both are listed.
DOTTED_RE = re.compile(r"^(?:[A-Z]\.){2,4}$|^(?:[A-Z]\.){1,3}[A-Z]$")
PLAIN_RE = re.compile(r"^[A-Z]{2,4}$")
ROMAN_RE = re.compile(r"^(?:X{0,3})(?:IX|IV|V?I{0,3})$")
TABLE_HEAD_WORDS = {
    "REF", "SIZE", "MINT", "AH", "RY", "AD", "AE", "AR", "AV", "WT", "DIE",
    "OBV", "REV", "NO", "TYPE", "DATE", "YEAR", "WGT", "DIAM", "DEN", "KM",
    "CAT", "PL", "FIG", "VAR", "QTY", "MM", "GM", "GR", "ND", "NM", "ILL",
    # Rarity grades, which are a catalogue's densest column by far: 77 `RRR`
    # and 57 `RR` headings across the corpus, nearly all of them in the
    # ONS_174-ONS_247 catalogue files.
    "R", "RR", "RRR", "S", "VF", "EF", "VG", "UNC", "FDC", "GF", "GVF",
}
SIGLA_WORDS = {"HDSL", "HYCD", "MDBL", "SHM", "SSM", "SZP", "YCBS", "YS"}
# Short all-capitals strings that are words or abbreviations in their own
# right, and read as a legitimate heading rather than anyone's initials.
NOT_BYLINES = {
    "ONS", "EIC", "VOC", "BMC", "CE", "BCE", "NEWS", "NOTE", "NOTES", "LIST",
    "MAP", "MAPS", "TEXT", "PLATE", "OK", "AND", "THE", "OF", "SEE", "ADD",
    "ERR", "NB", "PS", "PP", "VOL", "NOS", "IBID", "ETC", "MS", "MSS",
    "BY", "COIN", "LINE", "ITEM", "PAGE", "FROM", "NEW",
}
# Above this many bare-capital candidates, the file is a flattened catalogue
# and the whole class belongs to `restructure-flattened-md`. ONS_247 reports
# 54 and ONS_245 52, almost all of them rarity grades and column heads;
# ONS_152 and ONS_153 reported one each, and both were real bylines.
MAX_PLAIN_PER_FILE = 4
# The heading a candidate sits under, when it names the paper's own key.
SIGLA_SECTION_RE = re.compile(r"abbreviation|siglum|sigla|\bkey\b", re.I)
# A neighbouring heading short enough to be a flattened table's cell.
SHORT_HEAD_RE = re.compile(r"^#{1,6}\s+[^\n]{0,14}$")

SKIP_LINE = ("|", "<!--", "> ", "```", "    ")
# Longest a line may be and still read as a contents entry. See `rejected`.
CONTENTS_ENTRY_LEN = 70
MARKER_RE = re.compile(r"^(#{1,6})\s+")
EMPH_RE = re.compile(r"^[*_]+|[*_]+$")
# An emphasis delimiter closing the text before the head / opening the text
# after it. `[*_]{1,3}` covers `*`, `**` and `***`, all three of which the
# corpus uses on these run-in labels.
OPEN_EMPH_RE = re.compile(r"([*_]{1,3})\s*$")
# A delimiter closing the run immediately after the head -- **with the
# sentence's own stop allowed inside it**. `***Introduction.***` closes right
# after `Introduction`; the `.` is punctuation the typesetter put inside the
# emphasis, not text the head runs on into. Without the `[.:]?` this read as
# "the run opens with the head and carries on", which is `GLUED-RUNHEAD`, and
# `apply` then crashed trying to split a run that has nothing to split (see
# `apply`'s own note). `[.:]` and not a wider class because that is the pair
# `classify_line`'s own `bare` already strips: `.strip().rstrip(".:")`.
CLOSE_EMPH_RE = re.compile(r"\s*[.:]?\s*[*_]{1,3}")
# A complete emphasis run: `**...**`, `*...*`, `***...***`. Used to find the
# pair shape below, where the run's own boundaries say exactly where the
# heads begin and end.
EMPH_RUN_RE = re.compile(r"(?<![*_])([*_]{1,3})([^*_\n]+?)\1(?![*_])")

# --- verdicts -------------------------------------------------------------
#
# Where the head sits on the line decides the verdict, because it decides how
# many cuts the repair needs and whether there is any doubt about where they
# go. `prose` below means alphanumeric text outside the markup.
#
# GLUED-END       prose before, nothing after: the head was appended to the
#                 tail of the paragraph above it, and the prose closes a
#                 sentence, so the one cut needed is not in doubt.
#                 `...notes, a glossary and a bibliography. **Lists Received**`
# GLUED-RUNIN     nothing before, prose after: the head opens the line and the
#                 section's first paragraph follows it on the same line.
#                 `**Lists Received** Stephen Album (PO Box 7386, ...`
# GLUED-BOTH      prose both sides, and the head is set off in an emphasis run
#                 of its own -- so it is a head between two paragraphs `pdfmd`
#                 ran together, not a phrase inside one. Two cuts.
#                 `...mostly provenanced coins. **Lists Received** 5. Volume 28`
# GLUED-HEADING   the line is already a heading and holds a second head after
#                 the first, or a marked run after it.
#                 `## ONS News **From the Editor**`
# GLUED-RUNHEAD   an emphasis run opens with a standing head and carries on
#                 with something that is not another standing head -- the
#                 subject of an obituary, the title of a meeting report:
#                 `**Obituary David Sellwood** (23 July 1925 - 7 April 2012)
#                 To be the bearer of sad news ...`. The head becomes a
#                 heading and the remainder keeps the run it was wearing, on
#                 a block of its own. Nothing is re-delimited, so none of the
#                 markup can come apart.
# GLUED-RUNHEAD-WHOLE
#                 the same, except that a colon, a dash or a conjunction
#                 joins the head to what follows, which makes the whole run
#                 one head: `**Obituary: Omer Diler (1945-2005)**`,
#                 `**MEMBERS' NEWS AND REQUESTS**`.
# GLUED-PAIR      one emphasis run holds two standing heads, the first at the
#                 run's start, and the later JONS issues open a section this
#                 way over and over: `**ONS NEWS Obituary: Terry Hardaker**
#                 Terry Hardaker, the most significant contributor ...`. The
#                 run's own boundaries say exactly where the heads begin and
#                 end, so unlike the `-OPEN` shapes there is no doubt about
#                 the cut, whatever precedes the run -- ONS_191's masthead
#                 line `Editor: Mr S. Goron, **ONS News From the Editor**
#                 Members in continental Europe ...` cuts correctly even
#                 though the masthead ends in a comma. Checked against the
#                 scan: `ONS News` and `From the Editor` are both set apart
#                 there, at two sizes, which is why the second becomes a
#                 sub-head. Three cuts.
# BYLINE          a heading whose whole content is initials.  `# GPH`
#
# Reported, never applied:
# GLUED-END-OPEN  GLUED-END / GLUED-BOTH, but the prose before the head does
# GLUED-BOTH-OPEN not close a sentence, so cutting there may sever one. A real
#                 head often follows the previous contributor's initials with
#                 no stop (`...will be badly missed JL **Members News**`), and
#                 a mid-sentence mention reaches here too, so a render decides.
# GLUED-COMPOUND  the head shares an emphasis run with the text after it, so
#                 the repair has to re-close the emphasis on both sides of the
#                 cut and then decide what the remainder is. Sometimes the
#                 remainder is a sub-head that wants promoting rather than
#                 un-emphasising: `**OBITUARY Dr Jarmila Stepkova (1926-1997)**`
# GLUED-RUNIN-PREFIX
#                 the head opens the line, but something that is not its own
#                 emphasis run sits in front of it, and the run-in repair
#                 drops what it finds there. `*.* **Auction News** Spink will
#                 be offering ...` would lose the full stop.
# GLUED-END-INRUN the head ends the line, but the delimiter after it closes a
#                 run that opened earlier, not one of the head's own. Taking
#                 it with the heading leaves that run unclosed:
#                 `**New Members** *UK Region European Region* **Revised
#                 Addresses Obituary**`.
# GLUED-MID       prose both sides and no emphasis run around the head, so
#                 nothing on the line says it is a head at all. This is where
#                 the remaining false positives collect -- a bibliography entry
#                 (`...issued 1984) KM Obituary Nun Pere, NI 17, 73 (1984)...`)
#                 or a contents listing whose page numbers the reject rules did
#                 not catch.
FIXABLE = ("GLUED-END", "GLUED-RUNIN", "GLUED-BOTH", "GLUED-HEADING",
           "GLUED-PAIR", "GLUED-RUNHEAD", "GLUED-RUNHEAD-WHOLE")
REVIEW = ("GLUED-END-OPEN", "GLUED-BOTH-OPEN", "GLUED-COMPOUND",
          "GLUED-RUNIN-PREFIX", "GLUED-END-INRUN", "GLUED-MID", "BYLINE")
# Longest run of prose that may precede a head inside a heading line before the
# line is read as a flattened contents page rather than a heading.
HEADING_PROSE = 40
ORDER = FIXABLE + REVIEW
# BYLINE is review-only on purpose. Dropping the marker is a one-character
# edit, but deciding it IS a byline needs the page: `# AV` is as likely to be
# the metal as anyone's initials, and only a render separates them.


def head_cased(text):
    """True when every significant word of `text` starts with a capital.

    This is the test that does the most work. The vocabulary alone matches the
    prose `he wrote many articles and several book reviews, mainly in Dutch`
    and `a short obituary was published by K. M. MacKenzie`; requiring the
    match to be written the way a head is written drops both. ALL CAPS passes
    trivially, which is what `MEMBERS' NEWS` needs.
    """
    words = [w for w in re.split(r"[^A-Za-z']+", text) if w]
    if not words:
        return False
    for i, w in enumerate(words):
        if i and w.lower() in MINOR_WORDS:
            continue
        if not w[0].isupper():
            return False
    return True


def prose_of(text):
    """The letters and digits in `text`, in any script.

    `[^A-Za-z0-9]` was stripping Georgian, Cyrillic, Arabic and Chinese along
    with the punctuation, so a non-Latin continuation read as "no prose after
    the head" and the head was cut as `GLUED-END` -- which means "nothing but
    markup follows", and sweeps whatever followed into the heading. ONS_228's
    `**References** 1 Even the Odishi principality...` produced a heading with
    a whole Georgian bibliography entry inside it. This corpus is half
    non-Latin; the test has to be about letters, not about ASCII.
    """
    return "".join(c for c in text if c.isalnum())


def rejected(line, m):
    """Why this match is not a folded head, or None.

    Three shapes account for nearly all of what head-casing alone lets
    through, and all three are quotation rather than section head.
    """
    before, after = line[: m.start()], line[m.end():]
    # A head named in prose rather than used: `found under "Members News" on
    # page 2 of this newsletter`.
    if before.rstrip().endswith(('"', "'", "“", "‘", "(", "[")):
        return "quoted"
    if after.lstrip().startswith(('"', "”", "’")) and '"' in before:
        return "quoted"
    # A bibliography's own sub-head, which is a heading but not this
    # screen's kind of heading. ONS_152's `## Bibliography` runs seven of
    # them, each with the colon inside the emphasis run -- `**Numismatic
    # Monographs:**`, `**Editorial work:**`, `**Obituaries:**` -- and on the
    # page each is bold on a line of its own, exactly as `Bibliography`
    # itself is. They belong at `###` under the section they divide, which
    # is `detect_headings.py`'s job and a reader's; promoting one to the
    # newsletter's own section level would say that the issue has an
    # Obituaries section here, when what it has is a list of obituary
    # notices published elsewhere. The colon is the tell: a standing section
    # head never carries one.
    if re.match(r"\s*:\s*[*_]{1,3}", after) and OPEN_EMPH_RE.search(before):
        return "runin-label"
    # A reference to a section rather than the section's own head. A head
    # never follows a preposition or an article: `In the New and Recent
    # Publications section of Newsletter 153 we mentioned ...`, `see note
    # under New and Recent Publications`, `which are detailed in ONS News.`,
    # `In our ONS News, we provide ...`.
    if re.search(r"\b(in|under|see|our|the|its|this|that|from|within)\s*$",
                 before, re.IGNORECASE):
        return "cross-reference"
    # The head sits inside an emphasis run that opened before it, so the run
    # is a title and the head a word inside it: `Holmes and Co., 1851, *The
    # Bengal Obituary*, Calcutta.`
    if inside_foreign_run(before) and re.match(r"[^*_\n]*[*_]", after):
        return "inside-a-title"
    # A digest of another journal's contents, which the Chinese-numismatics
    # pages set entry by entry with the source page in front: `(p 48)
    # **Obituary: WU Fenggang, aged 80 years, died on 22 February 2000 in
    # Beijing.**`, `(p 40) **Obituary - LIU Jucheng** died on 7 October
    # 2001`. The bold is a run-in label on a digest entry, not a section
    # head, and the `(p NN)` in front is what says so.
    # The emphasis delimiters are allowed to fall anywhere inside the
    # reference, because the OCR scatters them: ONS_174 reads
    # `**(p** 40) **Obituary - LIU Jucheng**`, between neighbours that read
    # `(p41) **Gansu Numismatic Society ...**` and `(p 43) **New standards
    # for grading antiquities**`.
    if re.search(r"\([\s*_]*p+\.?[\s*_]*\d{1,4}[\s*_]*\)[\s*_]*$",
                 before, re.IGNORECASE):
        return "digest-entry"
    # A contents listing that announces itself on its own line rather than
    # under a heading: `**CONTENTS OF JOURNAL 189** ONS News, including
    # Cologne, Leiden and London meetings New and recent publications ...`.
    # Eight issues set their contents this way, and every head named in one
    # is a reference to a section rather than the section's own head.
    if re.search(r"contents\s+of\b", before, re.IGNORECASE):
        return "contents-line"
    # A contents listing: the entry ends in its page number. `Obituary - Lance
    # Dane (S. Bhandare) 1`, `ONS News - meetings, members' news, ... etc 2`.
    #
    # Bounded by length, because "ends in a small number" describes a great
    # deal of ordinary prose: a footnote number, `p. 38`, `Figure 5`, `aged
    # 64`. Over the corpus the rule fires on 49 lines and is the only rule
    # firing on 44 of them; the three it is actually for are ONS_212's own
    # contents page at 37, 46 and 53 characters, and the shortest line it
    # wrongly rejects alone is 92 (ONS_229:311, a real `Notes` head followed
    # by its footnotes 1-3). 70 sits between the two with room either side.
    #
    # Until the inline comments were blanked out before classification, a
    # trailing `<!-- page-start -->` was shielding some of these lines from
    # the rule by accident -- ONS_186:130's `Other News Michael Bates retires
    # from the ANS` and ONS_207:903's `***Conclusions***` were reported only
    # because the comment, not the prose, ended the line.
    if (len(line.rstrip()) <= CONTENTS_ENTRY_LEN
            and re.search(r"[\s.,;)]\d{1,3}[\s.,]*$", line.rstrip())):
        return "contents"
    # Dot leaders, the other way a contents line is set. Four dots, not
    # three: three is how this OCR renders the ellipsis that elides a
    # member's name, and `**Members News**...) is currently researching
    # the life of John Prinsep` is a folded head, not a contents entry.
    if re.search(r"\.{4,}|…", line):
        return "contents"
    return None


def head_matches(text):
    """Vocabulary hits in `text` that are written the way a head is written."""
    out = []
    for m in HEAD_RE.finditer(text):
        if head_cased(m.group(0)):
            out.append(m)
    return out


def article_head_matches(line):
    """`ARTICLE_HEADS` hits that are a complete emphasis run of their own.

    The run has to be the whole evidence, so nothing may share it: `*References*`
    and `**Notes:**` qualify, `*References and further reading*` does not, and
    neither does a bare `References` with no run at all -- that shape is where
    the mentions live, and it is left to a render to settle.

    The match returned spans the head alone, not the delimiters, because that
    is the contract the verdicts in `classify_line` are written against: they
    slice the line either side of the match and expect the run's delimiters to
    fall outside it, so that the head takes its own markup with it when it is
    cut out.
    """
    out = []
    for run in EMPH_RUN_RE.finditer(line):
        inner = run.group(2)
        core = inner.strip()
        # A trailing colon or stop is the typesetter's, and belongs to the head
        # -- `**Notes:**`, `*References.*`. Anything else sharing the run means
        # the run is not the head's own.
        if not ARTICLE_HEAD_RE.fullmatch(core.rstrip(":.")):
            continue
        m = ARTICLE_HEAD_RE.match(line, run.start(2) + inner.index(core[0]))
        if m:
            out.append(m)
    return out


def inside_foreign_run(before):
    """True when an emphasis run opened earlier is still open at the head.

    The head may wear a run of its own -- `**Lists Received**` -- and that
    run's delimiters come off with it. What must not happen is cutting a head
    out of somebody else's run: ONS_219 ends a paragraph with
    `**New Members** *UK Region European Region* **Revised Addresses
    Obituary**`, where the `**` after `Obituary` closes the run that opened
    before `Revised Addresses`. Taking it with the heading leaves
    `**Revised Addresses` unclosed, and the rest of the file in bold.

    The head owns the run only when a delimiter sits immediately in front of
    it. Otherwise an odd delimiter count means the run is someone else's.
    """
    if OPEN_EMPH_RE.search(before):
        return False
    singles = before.count("*") - 2 * before.count("**")
    return bool(before.count("**") % 2 or singles % 2 or before.count("_") % 2)


def _closes_sentence(text):
    """True when `text` ends somewhere a paragraph may be cut.

    The emphasis delimiter that opens the head's own run is stripped
    first: in `...a glossary and a bibliography. **Lists Received**` the
    text before the head ends in `**`, and testing that literally reports
    every properly-marked run-in label as an unsafe cut.

    A horizontal rule counts, and is the strongest of these: `---` is what
    `pdfmd` leaves where a page break fell, so a head after one cannot be
    continuing a sentence from before it, whatever the punctuation does.
    ONS_171 ends an article's bibliography `...*ANSMN* 23, pp. 161-199 ---
    **Notes**`, where the stop is missing only because the entry had none.
    """
    return bool(re.search(r"(?:[.!?:;)\]}’\"]|---|—)\s*$",
                          text.rstrip().rstrip("*_ ")))


def classify_line(line):
    """[(verdict, match, col, note), ...] for one Markdown line.

    `col` is an absolute column of `line`, already past the leading
    whitespace and any `#` marker. Most verdicts anchor it on the head
    itself; `GLUED-PAIR` and `GLUED-RUNHEAD` anchor it on the emphasis run
    they are about, because that is what their repair re-reads.

    Getting this wrong has cost twice. Measuring the column against the line
    with its `## ` stripped and then applying it to the line with the marker
    still on cut `## ONS News Obituaries` into `## ONS Ne` plus
    `### ws Obituaries`. Returning a base for the caller to add the head's
    offset to, then passing a run-anchored column through the same addition,
    counted the head's offset twice and silently applied nothing at all.
    """
    stripped = line.strip()
    if not stripped or stripped.startswith(SKIP_LINE):
        return []
    marker = MARKER_RE.match(stripped)
    content = MARKER_RE.sub("", stripped, count=1) if marker else stripped
    base = (len(line) - len(line.lstrip())) + (len(stripped) - len(content))
    bare = EMPH_RE.sub("", EMPH_RE.sub("", content)).strip().rstrip(".:")

    found = []
    matches = sorted(head_matches(content) + article_head_matches(content),
                     key=lambda m: m.start())
    if not matches:
        return []

    # The pair shape comes first, because it explains the whole run and the
    # per-match pass would otherwise report its two heads separately -- the
    # first as GLUED-COMPOUND, the second as GLUED-MID -- neither of which
    # can be repaired on its own.
    for run in EMPH_RUN_RE.finditer(content):
        inner = head_matches(run.group(2))
        if len(inner) < 2 or inner[0].start() != 0:
            continue
        if rejected(content, inner[0]):
            break
        # One finding for the whole run. Its column is where the run's
        # delimiter opens, so `apply` can find the same run in the line and
        # recompute the split without any of it being carried in the finding.
        return [("GLUED-PAIR", inner[0], base + run.start(), "")]

    # The line IS the head, marked or not -- nothing to do. `More ONS News` and
    # `MEMBERS NEWS AND REQUESTS` are legitimate compound heads and count here
    # too: what matters is that the line carries no body text.
    if marker and len(matches) == 1:
        rest = (content[: matches[0].start()] + content[matches[0].end():])
        if len(re.sub(r"[^A-Za-z0-9]", "", rest)) <= 12:
            return []
    if not marker and len(matches) == 1 and bare.lower() == matches[0].group(0).lower():
        # Its own line but unmarked -- that is detect_headings.py's FLAT, whose
        # evidence is on the page. Not this screen's business.
        return []

    for m in matches:
        why = rejected(content, m)
        if why:
            found.append((f"reject:{why}", m, base + m.start(), ""))
            continue
        before = content[: m.start()]
        after = content[m.end():]
        if marker:
            # A heading that holds a second head after the first, or a marked
            # run after it: `## ONS News Obituaries`,
            # `## ONS News **From the Editor**`. The cut goes at the *second*
            # head, so the first one is not itself a finding.
            if m is matches[0]:
                continue
            prose_before = prose_of(before)
            # A heading is short. A flattened contents page carrying a `#` is
            # not, and a cut in the middle of one is meaningless:
            # `# CONTENTS OF JOURNAL 208 Page Obituaries for Nicholas Rhodes
            # New Secretary General ONS meeting ...`
            if len(prose_before) > HEADING_PROSE:
                found.append(("GLUED-MID", m, base + m.start(), "inside a long heading"))
                continue
            # What sits between the two heads decides whether they are two
            # heads or one. Nothing, or an emphasis delimiter, and `pdfmd` ran
            # two heads together. A conjunction, and the scan may well print
            # one combined head -- `## Lists Received and Auction News` --
            # where a cut would leave a dangling `and`.
            gap = content[matches[matches.index(m) - 1].end(): m.start()]
            if re.sub(r"[^A-Za-z0-9]", "", gap):
                # Not a defect. ONS_197 to ONS_204 print `Lists Received and
                # Auction News` as one heading line, which is the
                # publisher's own combined head -- confirmed on ONS_197
                # page 3, where it is set bold on a single line above the
                # numbered list, and in ONS_202's text layer. The Markdown
                # is right and a cut would leave a dangling `and`.
                found.append(("reject:combined-head", m, base + m.start(),
                              f"joined by {gap.strip()!r}"))
                continue
            found.append(("GLUED-HEADING", m, base + m.start(), ""))
            continue
        prose_before = prose_of(before)
        prose_after = prose_of(after)
        # Is the head wearing emphasis of its own? Measured locally, from the
        # delimiters either side of the match, rather than by pairing every
        # `*` on the line: `**Lists Received** 5. Volume 28` and
        # `**OBITUARY Dr Jarmila Stepkova (1926-1997)** Curator of...` differ
        # only in whether a delimiter closes immediately after the head.
        opened = bool(OPEN_EMPH_RE.search(before))
        closed = bool(CLOSE_EMPH_RE.match(after))
        if opened and not closed:
            # The run opens with the head and carries on. What follows the
            # head inside the run decides the repair, and the scan says the
            # two shapes really are different: ONS_211 page 1 sets
            # `Obituary` on its own line with `David Sellwood (23 July 1925 -
            # 7 April 2012)` indented below it, while ONS_218 page 1 sets
            # `Obituary: Lewis Arthur Shaw 1921 - 2013` as a single line.
            # Find the run that contains the head by looking for it, not by
            # arithmetic on the delimiter's length: `** Obituary ...**` puts
            # whitespace between the two, and subtracting the delimiter width
            # from the head's position then lands in the middle of nothing.
            run = next((r for r in EMPH_RUN_RE.finditer(content)
                        if r.start(2) <= m.start() and m.end() <= r.end(2)), None)
            rest = (run.group(2)[m.end() - run.start(2):] if run else "")
            lead_in = rest.lstrip()[:1]
            if not run or not rest.strip():
                pass
            elif lead_in == ",":
                # Mid-sentence: `Gupta, P. L.: *Obituary, Charles Hubert
                # Biddulph,* Journal of the Numismatic Society of India` is a
                # citation, not a head.
                found.append(("GLUED-COMPOUND", m, base + m.start(),
                              "the head runs on into a sentence"))
                continue
            elif lead_in in ":-–—" or re.match(
                    r"\s*(and|AND|&)\b", rest):
                # A colon, a dash or a conjunction keeps the run together as
                # one head: `**Obituary: Omer Diler (1945-2005)**`,
                # `**MEMBERS' NEWS AND REQUESTS**`.
                found.append(("GLUED-RUNHEAD-WHOLE", m,
                              base + run.start(), ""))
                continue
            else:
                found.append(("GLUED-RUNHEAD", m, base + run.start(), ""))
                continue
            found.append(("GLUED-COMPOUND", m, base + m.start(),
                          "shares an emphasis run with the text after it"))
            continue
        if not prose_after:
            if not prose_before:
                continue
            if inside_foreign_run(before):
                found.append(("GLUED-END-INRUN", m, base + m.start(),
                              "the run around the head opened earlier"))
                continue
            found.append(("GLUED-END" if _closes_sentence(before)
                          else "GLUED-END-OPEN", m, base + m.start(), ""))
            continue
        if not prose_before:
            # The run-in repair drops whatever sits in front of the head,
            # which is right for the `**` that opened its own run and wrong
            # for anything else. ONS_191's `*.* **Auction News** Spink will
            # be offering ...` carries an italicised full stop the OCR left
            # behind; cutting there silently deleted it. Only markup and
            # whitespace may be dropped.
            if re.sub(r"[*_\s]", "", before):
                found.append(("GLUED-RUNIN-PREFIX", m, base + m.start(),
                              f"{before.strip()!r} sits in front of the head"))
                continue
            found.append(("GLUED-RUNIN", m, base + m.start(), ""))
            continue
        if opened and closed:
            found.append(("GLUED-BOTH" if _closes_sentence(before)
                          else "GLUED-BOTH-OPEN", m, base + m.start(), ""))
            continue
        found.append(("GLUED-MID", m, base + m.start(), ""))
    return found


def classify_bylines(md_lines):
    """Headings whose whole content is initials.

    Dotted initials (`M.B.`, `B.N.H.`) are distinctive enough to stand on
    their own. Bare capitals (`GPH`, `SLG`) have the same shape as a
    catalogue's column heads and rarity grades, so three further tests apply,
    each of them measured rather than assumed:

    - **vocabulary** -- the column heads, the rarity grades, the bibliography
      sigla, and the short all-capitals strings that are words rather than
      initials.
    - **uniqueness within the file** -- a byline is a signature and appears
      once. A flattened table's cell text repeats: ONS_247 sets `RRR` as a
      heading dozens of times over.
    - **density within the file** -- above MAX_PLAIN_PER_FILE candidates the
      file is a catalogue, and every candidate in it is table debris for
      `restructure-flattened-md` rather than a byline for this screen.
    """
    def neighbour(row, step):
        """The nearest non-blank line in one direction."""
        i = row + step
        while 0 <= i < len(md_lines):
            if md_lines[i].strip():
                return md_lines[i].strip()
            i += step
        return ""

    candidates, counts, section = [], {}, {}
    heading = ""
    for row, line in enumerate(md_lines):
        stripped = line.strip()
        if not stripped.startswith("#"):
            continue
        content = MARKER_RE.sub("", stripped, count=1)
        if len(re.sub(r"[^A-Za-z0-9]", "", content)) > 6:
            heading = content      # the section this candidate sits under
        bare = EMPH_RE.sub("", EMPH_RE.sub("", content)).strip()
        dotted = bool(DOTTED_RE.match(bare))
        if not dotted and not PLAIN_RE.match(bare):
            continue
        candidates.append((row, bare, dotted))
        section[row] = heading
        counts[bare] = counts.get(bare, 0) + 1

    plain_n = sum(1 for _, _, dotted in candidates if not dotted)
    out = []
    for row, bare, dotted in candidates:
        plain = bare.replace(".", "")
        # A siglum listed under the paper's own key: ONS_179 sets
        # `## Abbreviations used in the paper` and then `## BN` for
        # `Bibliotheque Nationale catalogue`.
        if SIGLA_SECTION_RE.search(section.get(row, "")):
            out.append(("reject:siglum-section", row, bare))
        # A cell of a flattened table rather than a line standing alone: the
        # neighbour is another short heading. ONS_201's die study runs
        # `# AQ` into `# AQ cGl cG2 cG3`, and ONS_172's catalogue puts
        # `# OQCL` between `# MOR.2.2` and `# MOR.8.6`.
        elif any(SHORT_HEAD_RE.match(neighbour(row, s)) for s in (-1, 1)):
            out.append(("reject:heading-run", row, bare))
        elif plain in TABLE_HEAD_WORDS:
            out.append(("reject:table-head", row, bare))
        elif plain in SIGLA_WORDS:
            out.append(("reject:siglum", row, bare))
        elif plain in NOT_BYLINES:
            out.append(("reject:abbreviation", row, bare))
        elif dotted:
            out.append(("BYLINE", row, bare))
        elif ROMAN_RE.match(bare):
            out.append(("reject:roman", row, bare))
        elif counts[bare] > 1:
            out.append(("reject:repeated", row, bare))
        elif plain_n > MAX_PLAIN_PER_FILE:
            out.append(("reject:catalogue", row, bare))
        else:
            out.append(("BYLINE", row, bare))
    return out


CONTENTS_HEAD_RE = re.compile(r"contents", re.IGNORECASE)

# --- a finding read against the page and rejected -------------------------
#
#     ... a *Typology* reproducing ... <!-- head-ok Catalogue|Bibliography
#         reason=prose naming a CD-ROM's own sections, not folded heads -->
#
# `boundary-ok`'s mechanism (commit 77f0e4f), in the shape this screen needs.
# A `*-OPEN` or `GLUED-MID` finding read against the page and *rejected* came
# back on every later run with nothing to say it had been settled, so the
# file's `headings` row could never reach zero and the next pass re-read the
# page. ONS_169's line 341 reports `Catalogue` and `Bibliography` as
# `GLUED-BOTH-OPEN`; both are prose mentions of the sections of a CD-ROM, and
# no threshold tells them from a real folded head.
#
# This screen's findings are line-scoped, so the marker is too -- it settles
# the heads it names **on its own line**, which is `glyph-ok`'s contract and
# stronger than keying across the file: the same head genuinely folded
# elsewhere is still reported. Several heads per marker, separated by `|`.
# A marker naming a head the line does not report is STALE.
# A marker carrying `page=` is `detect_headings.py`'s, not this screen's: the
# two share the `head-ok` name and the `headings` row of `screens.tsv`, and a
# page is what tells them apart. Findings here are anchored on a line of the
# Markdown and have no page; findings there are anchored on a line of the scan
# and always have one. Each screen ignores the other's markers rather than
# reporting them STALE, which is what both did until the split existed.
HEAD_OK_RE = re.compile(r"<!--\s*head-ok\s+(?![^\n]*?\bpage=)([^\n]*?)"
                        r"(?=\s+reason=|\s*-->)")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def blank_comments(line):
    """The line with every HTML comment replaced by spaces of equal length.

    Blanked, not removed, so that every column a finding carries still points
    at the same character -- `apply` cuts by column against the raw line.

    It has to happen before the line is classified at all, or the marker
    defeats itself: `head-ok Catalogue reason=...` contains the word
    `Catalogue`, and a screen reading the comment would report the retirement
    as a fresh finding. `lint_structure.py` had the same blindness, fixed in
    #280: a comment was invisible to its prose rules only when it *started*
    the line, where this corpus writes them inline. Its `visible()` removes
    the span instead of blanking it, which is right there -- its findings
    quote the line back rather than cutting by column.
    """
    return COMMENT_RE.sub(lambda m: " " * len(m.group(0)), line)


def head_ok_keys(raw_line):
    """The heads a `head-ok` on this line names, folded for comparison."""
    keys = set()
    for m in HEAD_OK_RE.finditer(raw_line):
        # `+` since #503, `|` still read so no marker goes STALE.
        for part in re.split(r"[+|]", m.group(1)):
            key = _fold_head(part)
            if key:
                keys.add(key)
    return keys


def _fold_head(text):
    """A head reduced to its letters and digits, lowercased."""
    return "".join(c for c in text.lower() if c.isalnum())


def settle(found, md_lines, stem):
    """(outstanding, settled, stale). See the two mechanisms above.

    A settled finding never reaches `rows` or `apply`: a rejection that still
    buys a page crop, or is still cut, is not a rejection. It stays in the
    report, because a count that hid its own exceptions would buy a clean exit
    with the evidence for it.
    """
    per_line = {}
    for row, raw in enumerate(md_lines):
        if "head-ok" in raw:
            keys = head_ok_keys(raw)
            if keys:
                per_line[row] = keys
    outstanding, settled, used = [], [], {}
    for f in found:
        keys = per_line.get(f["row"], ())
        key = _fold_head(f["text"])
        # sorted, so which key is credited is deterministic when two match
        hit = next((k for k in sorted(keys) if k and k in key), None)
        if hit is None:
            outstanding.append(f)
        else:
            used.setdefault(f["row"], set()).add(hit)
            settled.append((f, f"head-ok at line {f['row'] + 1}"))

    stale = [f"  STALE   marker  L{row + 1:<5} head-ok names {k!r}, which "
             f"this line reports no finding for"
             for row, keys in sorted(per_line.items())
             for k in sorted(keys - used.get(row, set()))]

    # The class-wide verdict, for which no line-scoped marker is the right
    # shape. Same `headings` screen name as `detect_headings.py`: the two are
    # one row of `docs/screens.tsv` and one worklist.
    if exceptions_tsv is not None:
        # `sections`, not `headings`: that is the `screens.tsv` row this
        # screen's findings are counted in (`survey.py`'s table), and
        # `docs/exceptions.tsv` is keyed by the screen name of the row. Read
        # under `headings` it adjudicated its sibling's rows as well as its
        # own, and `detect_headings.py` findings are invisible here -- so
        # every `headings` row came back STALE from this screen the moment one
        # was written, which is the same collision `head-ok` avoids by making
        # `page=` the owner mark.
        outstanding, excepted, rows_stale = exceptions_tsv.settle(
            outstanding, lambda f: f["text"], "sections", stem)
        settled.extend((f, f"exceptions.tsv {r.verdict}: {r.pattern}")
                       for f, r in excepted)
        stale.extend(f"  STALE   exception {r.where} matches no finding: {r}"
                     for r in rows_stale)
    return outstanding, settled, stale


def analyse(md_lines):
    # Classified with the inline comments blanked out: a marker's own words
    # are not the page's text. Lengths are preserved, so every column a
    # finding carries still indexes the raw line `apply` cuts.
    md_lines = [blank_comments(l) for l in md_lines]
    found = []
    # A contents listing sets the issue's section heads one after another as
    # ordinary text, and every one of them is a reference rather than the
    # head itself. `rejected()` catches the entries that end in their page
    # number; this catches the rest, by noticing the heading they sit under.
    # ONS_200's `# **CONTENTS OF JOURNAL 200**` is followed by `ONS News -
    # From the Editor A brief history of the ONS (N. Rhodes) Other ONS news
    # New and recent publications`, which carries no page numbers at all and
    # would otherwise be cut into two headings.
    in_contents = False
    for row, line in enumerate(md_lines):
        if MARKER_RE.match(line.strip()):
            in_contents = bool(CONTENTS_HEAD_RE.search(line))
        if in_contents:
            for verdict, m, col, note in classify_line(line):
                if not verdict.startswith("reject:"):
                    found.append({"verdict": "reject:contents-section",
                                  "row": row, "col": col,
                                  "text": m.group(0), "note": "", "line": line})
            continue
        for verdict, m, col, note in classify_line(line):
            found.append({"verdict": verdict, "row": row, "col": col,
                          "text": m.group(0), "note": note, "line": line})
    for verdict, row, bare in classify_bylines(md_lines):
        # The column points at the initials themselves, past the marker, so
        # every finding keeps the same contract: line[col:col+len(text)] is
        # the text. The byline repair does not use it, but a column that
        # lies is a trap -- a bare `0` here hid the `-OPEN` column bug from
        # the invariant check that found it.
        col = md_lines[row].find(bare)
        found.append({"verdict": verdict, "row": row,
                      "col": col if col >= 0 else 0,
                      "text": bare, "note": "", "line": md_lines[row]})
    found.sort(key=lambda f: (ORDER.index(f["verdict"])
                              if f["verdict"] in ORDER else len(ORDER),
                              f["row"]))
    return found


# --- reporting and repair -------------------------------------------------

def report(stem, found, verbose, settled=()):
    counts = {}
    for f in found:
        counts[f["verdict"]] = counts.get(f["verdict"], 0) + 1
    open_n = sum(n for v, n in counts.items() if v in FIXABLE)
    review_n = sum(n for v, n in counts.items() if v in REVIEW)
    shown = [v for v in ORDER if v in counts]
    tail = "  ".join(f"{v} {counts[v]}" for v in shown)
    rej = sum(n for v, n in counts.items() if v.startswith("reject:"))
    print(f"{stem}: {tail or 'none'}  -- {open_n} to fix"
          + (f", {review_n} to review" if review_n else "")
          + (f" ({rej} rejected)" if rej and verbose else "")
          + (f"  [{len(settled)} settled]" if settled else ""))
    for f, why in settled:
        print(f"  {'SETTLED':15s} line {f['row'] + 1:5d} {f['text']!r}  "
              f"<- {why}")
    for f in found:
        if f["verdict"].startswith("reject:") and not verbose:
            continue
        note = f"  -- {f['note']}" if f["note"] else ""
        print(f"  {f['verdict']:15s} line {f['row'] + 1:5d} {f['text']!r}{note}")
        print(f"{'':22s}{f['line'].strip()[:100]!r}")
    return open_n


def rows(stem, found, md_lines):
    """`file<TAB>label<TAB>anchor` for each finding a render has to settle.

    The three-column form, with no page: this screen never opens the PDF, so
    it does not know one, and `crop_sheets.py` then searches every page for
    the anchor. That is what these findings want anyway -- which page the line
    sits on is part of the question.

    A BYLINE's own text is two to four characters, far too little for a fuzzy
    word match, so its anchor is the line above it: the tail of the article
    the initials sign.
    """
    out = []
    for f in found:
        if f["verdict"] not in REVIEW:
            continue
        if f["verdict"] == "BYLINE":
            prev = ""
            for row in range(f["row"] - 1, -1, -1):
                if md_lines[row].strip():
                    prev = md_lines[row].strip()
                    break
            anchor = f"{prev[-110:]} {f['text']}".strip()
        else:
            anchor = f["line"].strip()[:160]
        out.append(f"{stem}\tline {f['row'] + 1} {f['verdict']}\t{anchor}")
    return out


def fixable(stem, found):
    """`file<TAB>label<TAB>head` for each finding `fix` applies unaided.

    The counterpart of `rows`. `rows` emits the findings that need a page --
    the `*-OPEN` tiers, where cutting might sever a sentence, and the bylines
    -- and this emits the ones that need nobody: a standing head set off in
    its own emphasis run, which `fix` cuts out mechanically.

    It exists because those two numbers have opposite economics and the
    survey has a column for each. 518 findings that cost no render were
    being counted nowhere at all, so neither `survey.py show` nor anything
    reading `docs/screens.tsv` could see this screen's work -- the screen
    had no row, and its prose total in `docs/skill-list.md` was the only
    record. It doubles as the dry run `fix` has never had: what `fix` will
    cut, without cutting it.
    """
    return [f"{stem}\tline {f['row'] + 1} {f['verdict']}\t{f['text']}"
            for f in found if f["verdict"] in FIXABLE]


def apply(md_lines, found, marker, corroborated=()):
    """Rewrite the Markdown. Returns (new lines, count applied).

    Only one cut per line: a second head on a line the first cut already moved
    is re-screened on the next run, against the text as it then stands.

    `corroborated` holds (1-based line, head text) pairs whose `*-OPEN`
    verdict the scan has settled. That verdict is refused by default because
    the prose before the head does not close a sentence, so the cut might
    sever one -- a question about the page, which `corroborate_heads.py`
    answers by asking whether the head stands on a short line of its own.
    Only the named head is cut: a line can carry two, as ONS_189's line 42
    carries both `Other News` and `Auction News`, and settling one of them
    says nothing about the other.
    """
    rows = {(r - 1, h) for r, h in corroborated}
    edits = {}
    for f in found:
        verdict = f["verdict"]
        if verdict.endswith("-OPEN") and (f["row"], f["text"]) in rows:
            f = {**f, "verdict": verdict[: -len("-OPEN")]}
        elif verdict == "BYLINE" and (f["row"], f["text"]) in rows:
            f = {**f, "verdict": "BYLINE-CONFIRMED"}
        elif verdict == "GLUED-MID" and (f["row"], f["text"]) in rows:
            # Prose on both sides and no run around the head, so the repair
            # is the two-cut one: the head comes out between them.
            f = {**f, "verdict": "GLUED-BOTH"}
        elif verdict not in FIXABLE:
            continue
        edits.setdefault(f["row"], f)
    out, applied = [], 0
    for row, line in enumerate(md_lines):
        f = edits.get(row)
        if f is None:
            out.append(line)
            continue
        applied += 1
        before = line[: f["col"]]
        head_text = line[f["col"]: f["col"] + len(f["text"])]
        after = line[f["col"] + len(f["text"]):]
        # The body keeps its own leading markup: a `- ` or `- *` after the
        # label is a real list, and stripping the dash off
        # `**New and Recent Publications** - * Moushegian, Kh, ...` would take
        # the list apart.
        # The head's own emphasis run comes off -- a heading marks itself --
        # but *only* that run, and only the delimiter that belongs to it.
        # Stripping `*` and `_` greedily off either side takes the neighbours'
        # markup with it: `ONS News **From the Editor** Collectors of ...` cut
        # at `ONS News` left `From the Editor** Collectors of ...`, and
        # `**Obituaries** ***Ken Wiggins (1924-2000)***` left
        # `Ken Wiggins (1924-2000)***`. Both render as literal asterisks.
        opener = OPEN_EMPH_RE.search(before)
        delim = opener.group(1) if opener else ""
        lead, body = before.rstrip(), after
        if delim and lead.endswith(delim):
            lead = lead[: -len(delim)].rstrip()
        # The closing delimiter, with the sentence's own stop allowed inside
        # the run: `**Abstract.** This article offers...` closes right after
        # `Abstract`, and the `.` belongs to the head, not to the body. Left
        # unhandled, the cut produced `## Abstract` over a body opening
        # `.** This article offers...` -- a stray delimiter that renders as
        # literal asterisks and swallows what follows into bold. `[.:]` is
        # the pair `classify_line`'s own `bare` strips, and `CLOSE_EMPH_RE`
        # admits for the same reason.
        probe = body.lstrip()
        # `probe[:1] in ".:"` is True for the empty string, so the emptiness
        # is tested first.
        if delim and probe[:1] and probe[:1] in ".:":
            probe = probe[1:].lstrip()
        if delim and probe.startswith(delim):
            body = probe[len(delim):]
        body = body.lstrip()
        if f["verdict"] == "GLUED-END":
            # Nothing but markup follows the head, so it joins the heading.
            # Built from `body`, which has had the head's own closing
            # delimiter taken off, and not from the raw `after`: a trailing
            # inline comment leaves `.strip(' *_')` nothing to bite on at the
            # right-hand end, so the delimiter was stranded in the middle and
            # `**Bibliography** <!-- page-start page=16 -->` came out as
            # `## Bibliography** <!-- page-start page=16 -->`. That shape only
            # reaches this branch at all because inline comments are now
            # blanked before classification, which moved 17 findings from
            # GLUED-BOTH to the correct GLUED-END.
            tail = f" {body}" if body else ""
            block = [lead, "", f"{marker} {(head_text + tail).strip(' *_')}"]
        elif f["verdict"] == "GLUED-RUNIN":
            block = [f"{marker} {head_text}", "", body]
        elif f["verdict"] == "GLUED-BOTH":
            block = [lead, "", f"{marker} {head_text}", "", body]
        elif f["verdict"] == "BYLINE-CONFIRMED":
            # The marker comes off and the initials stay as running text,
            # which is what the rest of the corpus does with a signature --
            # seven files set `GPH` that way, e.g. ONS_129's
            # `...April 25-26, 1992. GPH`.
            block = [MARKER_RE.sub("", line.lstrip(), count=1).strip()]
        elif f["verdict"] in ("GLUED-RUNHEAD", "GLUED-RUNHEAD-WHOLE"):
            run = next((r for r in EMPH_RUN_RE.finditer(line)
                        if r.start() == f["col"]), None)
            if run is None:          # the line moved under us; re-screen
                out.append(line)
                applied -= 1
                continue
            delim, inner = run.group(1), run.group(2)
            lead_txt = line[: run.start()].rstrip()
            tail_txt = line[run.end():].lstrip()
            if f["verdict"] == "GLUED-RUNHEAD-WHOLE":
                parts = [lead_txt, f"{marker} {inner.strip()}", tail_txt]
            else:
                # Where inside the run the head ends, re-derived here because
                # the finding carries the run's column and not the head's.
                # Both matchers, and the run's delimiters put back for the
                # second: `article_head_matches` only admits a head that is a
                # complete emphasis run, so stripped of the `**` it had been
                # handed it could never match, and an article head reaching
                # this branch raised IndexError on an empty list -- 7 of the
                # corpus's 8 `GLUED-RUNHEAD` findings, aborting `apply` for
                # the whole file and killing a multi-file run at the first of
                # the 5 files it happens on.
                hits, shift = head_matches(inner), 0
                if not hits:
                    # Matched against the run with its delimiters put back,
                    # so the offsets come back shifted by one delimiter.
                    hits = article_head_matches(f"{delim}{inner}{delim}")
                    shift = len(delim)
                if not hits:
                    # Nothing to split on. Refused rather than guessed, the
                    # same way a run this finding cannot be matched to is,
                    # four lines above: the line is left alone and screened
                    # again next run, against the text as it then stands.
                    out.append(line)
                    applied -= 1
                    continue
                end = hits[0].end() - shift
                parts = [lead_txt, f"{marker} {inner[: end].strip()}",
                         (f"{delim}{inner[end:].strip()}{delim}"
                          + (f" {tail_txt}" if tail_txt else ""))]
            block = []
            for part in parts:
                if not part.strip():
                    continue
                if block:
                    block.append("")
                block.append(part)
        elif f["verdict"] == "GLUED-PAIR":
            # `col` is where the run opens. Re-find it, split its content at
            # the second head, and give the remainder of the run to the
            # sub-head: in `**ONS NEWS Obituary: Terry Hardaker** Terry
            # Hardaker, ...` the subject's name belongs with `Obituary`, not
            # with the body that follows the run.
            run = EMPH_RUN_RE.match(line, f["col"])
            inner = head_matches(run.group(2))
            first = run.group(2)[: inner[1].start()].strip()
            second = run.group(2)[inner[1].start():].strip()
            sub = marker + "#" if len(marker) < 6 else marker
            # Single blank between the parts that exist. The run sometimes
            # ends the line (ONS_218, ONS_234), leaving no body, and
            # sometimes opens it, leaving no lead.
            block = []
            for part in (line[: run.start()].rstrip(), f"{marker} {first}",
                         f"{sub} {second}", line[run.end():].lstrip()):
                if not part.strip():
                    continue
                if block:
                    block.append("")
                block.append(part)
        else:  # GLUED-HEADING
            depth = MARKER_RE.match(line.strip()).group(1)
            sub = depth + "#" if len(depth) < 6 else depth
            block = [lead, "", f"{sub} {(head_text + after).strip(' *_')}"]
        # A heading needs a blank line on each side, and the line being cut
        # does not always have one to inherit. ONS_141 runs the paragraph
        # above straight into `**LISTS RECEIVED** 1 Stephen Album ...` with no
        # blank between them, so the heading cut out of it would open flush
        # against that paragraph -- `lint_structure.py` calls that an error,
        # and kramdown renders the two as one block. Four of the first
        # twenty-six cuts swept needed this padding.
        # Pad before the block only when it *opens* with the heading. When it
        # opens with text kept from the cut line, that text is the rest of
        # the paragraph above and must stay joined to it. ONS_104's line 68
        # is the second line of a soft-wrapped paragraph -- `...the picture
        # painted by the total assembly is of` / `study and this report, his
        # last major published paper ... - R. Broome --- ONS News` -- and
        # padding in front of it split the sentence in two.
        if out and out[-1].strip() and block[0].startswith(marker):
            out.append("")
        out.extend(block)
        # And the same rule on the other side, which it did not used to get:
        # pad after the block only when it *ends* with the heading. When it
        # ends with body text kept from the cut line, that text opens a
        # paragraph which carries on down the following source lines, and a
        # blank line after it cuts the paragraph's first line off from the
        # rest. ONS_171's `*References* Bartold, V. V. 1963. "Istoriia
        # kul'turnoi zhizni Turkestana",` wraps onto `*Sochineniia,* t. 2,
        # chast' 1, Moskva.`, and the run-in repair left the bibliography's
        # first entry split across two blocks in the middle of its title --
        # which `detect_severed_paragraphs.py` then reports, correctly, as a
        # severed paragraph.
        if (row + 1 < len(md_lines) and md_lines[row + 1].strip()
                and MARKER_RE.match(block[-1])):
            out.append("")
    return out, applied


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, help_text in (("scan", "report, change nothing"),
                            ("rows", "emit crop_sheets.py rows for the "
                                     "findings a render has to settle"),
                            ("fixable", "list the findings `fix` applies "
                                        "unaided -- what it would cut, "
                                        "without cutting it"),
                            ("fix", "rewrite the Markdown in place")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("stems", nargs="*", metavar="ONS_152")
        p.add_argument("--all", action="store_true",
                       help="every .md file in jons/")
        p.add_argument("-v", "--verbose", action="store_true",
                       help="also show the matches the reject rules dropped")
        if name == "fix":
            p.add_argument("--corroborated", metavar="ROWS.TSV",
                           help="rows from `corroborate_heads.py rows` "
                                "(stem<TAB>line<TAB>...): the *-OPEN findings "
                                "whose cut the scan has settled. Only the "
                                "lines named there are cut; everything else "
                                "is screened as usual")
            p.add_argument("--marker", default="##",
                           help="what to prefix a cut-out head with "
                                "(default '##')")
    args = ap.parse_args()

    # (stem, path) pairs: the stem names the file in every report and keys
    # `settle()`, the path says which bytes to read and -- for `fix` -- write.
    # They came apart in #279: the argument was only ever read as a stem and
    # the path was rebuilt from `__file__`, so `fix` run against a copy wrote
    # the repo. `resolve()` honours an explicit path; `md_dir()` is
    # cwd-relative, so `--all` can be rehearsed too, which matters most of
    # all here because `fix --all` is the widest of these commands.
    targets = [(p.stem, p) for p in map(resolve, args.stems)]
    if args.all:
        targets += [(p.stem, p) for p in sorted(md_dir().glob("*.md"))]
    if not targets:
        sys.exit("no files: name a stem or pass --all")

    corrob = {}
    if getattr(args, "corroborated", None):
        for raw in pathlib.Path(args.corroborated).read_text().splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            parts = raw.split("\t")
            if len(parts) < 4:
                sys.exit(f"a corroborated row needs "
                         f"stem<TAB>line<TAB>verdict<TAB>head: {raw!r}")
            corrob.setdefault(parts[0].strip(), set()).add(
                (int(parts[1]), parts[3].strip()))

    total = 0
    for stem, md in targets:
        if not md.exists():
            print(f"{stem}: no Markdown at {md}", file=sys.stderr)
            total += 1
            continue
        try:
            text = md.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            print(f"{stem}: not UTF-8 ({exc})", file=sys.stderr)
            continue
        md_lines = text.split("\n")
        found, settled, stale = settle(analyse(md_lines), md_lines, stem)
        # Printed in every mode, `fix` included: a marker or row that matches
        # nothing is an exception granted to text that is no longer there, so
        # the verdict guards nothing and wants re-reading.
        for line in stale:
            print(line, file=sys.stderr)
        total += len(stale)
        if args.cmd in ("rows", "fixable"):
            r = (rows(stem, found, md_lines) if args.cmd == "rows"
                 else fixable(stem, found))
            if r:
                print("\n".join(r))
            # Counted once, under `rows`: the `excepted` column is per screen,
            # and reporting it from both modes would double it.
            if settled and args.cmd == "rows":
                print(f"# excepted {len(settled)} {stem}")
            continue
        if not found and not settled and not args.verbose and len(targets) > 1:
            continue
        open_n = report(stem, found, args.verbose, settled)
        corroborated = corrob.get(stem, ()) if args.cmd == "fix" else ()
        if args.cmd == "fix" and (open_n or corroborated):
            new, applied = apply(md_lines, found, args.marker, corroborated)
            if applied:
                md.write_text("\n".join(new), encoding="utf-8")
                print(f"  wrote {md} ({applied} line(s) changed)")
        total += open_n
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
