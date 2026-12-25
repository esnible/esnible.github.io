#!/usr/bin/env python3
"""The line-scoped verdicts: "I read this line against the page" (#447, #461).

Before this module the corpus had two scopes for a verdict and nothing
between them. A **token** -- `glyph-ok <token>`, `split-ok <run>` -- settles
one word wherever it occurs on its line. A **class** -- a row in
`docs/exceptions.tsv` -- settles a fact that runs the length of a file.
A human reads neither. A person with a crop sheet in front of them reads a
*line* and says whether it matches the page, and until now the result of that
had nowhere to go: saying "this line is fine" cost one `glyph-ok` per suspect
token on it, and getting one of them in the wrong shape silently retired
nothing (#446).

Two shapes live here, and they are not the same claim:

    <!-- line-ok sha=ab12cd34 classes=words,glyphs reason=read at 1100 dpi -->
    <!-- line-deferred sha=ab12cd34 classes=lists reason=wants the plate -->
    <!-- double-bar-ok reason=the author's printed double-bar divider -->

`line-ok` is the broad one: *this line was read and what it says is right*.
`line-deferred` is its sibling on `table-ok`/`table-deferred`'s model -- work
is possible but has been declined -- and the two are counted apart so a file
that was parked cannot pass for one that is finished.

`double-bar-ok` is deliberately **not** a line verdict and must not be read as
one. It claims one thing about the line and nothing else: that the escaped
double bar in it is ink the author printed -- `docs/ocr-conventions.md`'s
notation for the divider a coin legend breaks around -- and not residue from
a table `pdfmd` flattened. Everything else on that line is as unread as it
ever was. That distinction is the whole reason it is a separate spelling
rather than a `line-ok` with a narrow `classes=`: a verdict that quietly
widens is the failure #445 is about.


What `classes=` is for, and why it is required
----------------------------------------------

A line verdict is a strong claim, and the strongest thing about it is how far
it reaches. #447 asked which screens should honour one and left the answer
open; the answer here is that the *marker* says, every time, from a closed
list:

    words  glyphs  clusters  lists  tables  other

The first five name screens whose behaviour can be tested today. `other` is
the open-ended one, and it exists because of what the #447 discussion turned
up: a reader who settles a line often settles something **no screen reports**.
ONS_167 md 154 prints five printed double bars; `lint_structure.py` calls them
flattened residue and would forever, and it is in no screen family. A verdict
that reaches only the five named screens leaves that knowledge with nowhere to
go. So `other` is available -- and has to be asked for by name, because it is
the one whose scope cannot be enumerated.

A marker that names no class is **refused and reported**, not honoured
narrowly and not honoured widely. That is the one design rule #445 exists to
enforce: a marker in the wrong shape today is *silently inert* -- not
rejected, not warned about, not logged -- and the finding returns on the next
pass as though nobody had looked. Every refusal here is loud.


Why the key is a hash of the line
---------------------------------

A **line number** dies on the first insertion above it, and dies dangerously:
it does not stop matching, it starts vouching for a different line. The
line's **text**, written into the marker, is unwieldy -- these lines run to
hundreds of characters, `pdfmd` having flattened a printed paragraph onto one
-- and would have to be escaped. A **hash** survives until the line changes
and then reports `STALE`, which is the wanted behaviour and not a limitation:
a line edited since it was read genuinely does need looking at again, and the
alternative is a marker that goes on vouching for text nobody has read.

The hash is taken over the line with its **comments removed**, not blanked in
place, and the remaining whitespace collapsed. Removing them is what lets a
marker be written without invalidating its own hash, and lets a second marker
join it later without invalidating the first. Blanking them to spaces of the
same width -- which is what `detect_lists.DROP_RE` does, correctly, for its
own purpose of keeping column offsets -- would make the key depend on the
length of the comment carrying it.

`double-bar-ok` carries no hash, for the reason `glyph-ok` carries none: its
claim is about a thing that is either still on the line or is not. It goes
stale when the line no longer has an escaped double bar, exactly as
`glyph-ok` goes stale when its token is gone (#446).


What a screen does with this
----------------------------

Three calls, and a screen needs at most all three:

    settles(line, "lists")      -> a Verdict, or None
    double_bar(line)            -> a Verdict, or None
    faults(line)                -> the markers that are STALE or MALFORMED

A screen honours a verdict by leaving the finding out of its worklist and
counting it into `# excepted N <stem>`, so the number reaches `screens.tsv`'s
`excepted` column rather than vanishing with the finding -- the protocol
`detect_split_words.py` and `detect_lost_boundaries.py` already use. A screen
must **not** honour a class it was not named in, and must not honour a
`STALE` or `MALFORMED` marker at all.

`faults()` is the other half and is not optional. A marker nobody reports is
a marker nobody can fix, which is the whole of #445: report a fault wherever
the screen is already looking at the line.

Pure text in, records out: nothing here opens a file, a PDF or the corpus.
"""
import hashlib
import re

# The closed list. `other` last, because it is the one that cannot be
# enumerated and the one a writer has to choose deliberately.
CLASSES = ("words", "glyphs", "clusters", "lists", "tables", "other")

LINE_MARKERS = ("line-ok", "line-deferred")
DOUBLE_BAR = "double-bar-ok"

# Anchored on the comment, and tolerant about field order, because a reader
# writes these by hand. `reason=` runs to the end of the comment and may hold
# anything but the closing `-->`; the other two fields are single words, so a
# reason that happens to contain `classes=` cannot be mistaken for the field.
_COMMENT_RE = re.compile(r"<!--\s*(.*?)\s*-->", re.S)
_FIELD_RE = re.compile(r"\b(sha|classes)=(\S+)")
_REASON_RE = re.compile(r"\breason=(.*)$", re.S)
_ANY_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
# What `double-bar-ok` claims is present. `pdfmd` escapes a pipe it writes
# into prose, so the printed divider reaches the Markdown as `\|\|`.
DOUBLE_BAR_RE = re.compile(r"\\\|\s*\\\|")


class Verdict:
    """One marker, parsed, with the verdict on the marker itself.

    `state` is `OK`, `STALE` or `MALFORMED`, and only `OK` may be honoured.
    The three are kept apart rather than collapsed into a boolean because
    they call for different things from a reader: `OK` is nothing, `STALE`
    is "read this line again", and `MALFORMED` is "this marker never did
    anything, whatever you thought when you wrote it".
    """

    def __init__(self, marker, sha, classes, reason, state, why=""):
        self.marker = marker
        self.sha = sha
        self.classes = classes
        self.reason = reason
        self.state = state
        self.why = why

    @property
    def ok(self):
        return self.state == "OK"

    def __repr__(self):
        return (f"Verdict({self.marker!r}, state={self.state!r}, "
                f"classes={self.classes!r})")

    def says(self):
        """One line for a screen's report, naming the marker and the fault."""
        head = f"{self.state} {self.marker}"
        if self.classes:
            head += " classes=" + ",".join(self.classes)
        return head + (f" -- {self.why}" if self.why else "")


def line_key(line):
    """The text a hash is taken over: comments gone, whitespace collapsed.

    Removed and not blanked, so that writing the marker does not change the
    key the marker carries. See the module docstring.
    """
    return " ".join(_ANY_COMMENT_RE.sub(" ", line).split())


def line_sha(line, length=8):
    """The key for `line-ok`: the first `length` hex digits over `line_key`.

    Eight is enough here and the length is not a security property -- the
    population a key has to be unique within is the lines of one file, a few
    thousand at most. It is short enough to be typed from a crop sheet, which
    is the workflow #396 is built around.
    """
    return hashlib.sha256(
        line_key(line).encode("utf-8")).hexdigest()[:length]


def _parse_classes(raw):
    """(classes, why). An empty tuple means the field cannot be honoured."""
    names = tuple(n for n in re.split(r"[,\s]+", raw) if n)
    if not names:
        # Absent and empty are one message on purpose. They are the same
        # mistake to the reader who wrote it and the same silence to the
        # screen that read it, and a report that splits them teaches nobody
        # anything it does not already say.
        return (), ("no classes= field; it is required, and a verdict that "
                    "does not say what it covers covers nothing")
    unknown = [n for n in names if n not in CLASSES]
    if unknown:
        return (), ("classes= names " + ", ".join(sorted(set(unknown)))
                    + "; the list is " + ", ".join(CLASSES))
    return names, ""


def verdicts(line):
    """Every line verdict written on `line`, parsed and judged, in order.

    A line may legitimately carry more than one -- two readers settling
    different classes on different days -- and one may be stale while another
    still holds, so this returns a record per marker and never one per line.
    """
    out = []
    for m in _COMMENT_RE.finditer(line):
        body = m.group(1)
        name = body.split()[0] if body.split() else ""
        if name == DOUBLE_BAR:
            reason = _REASON_RE.search(body)
            reason = reason.group(1).strip() if reason else ""
            state, why = "OK", ""
            if not DOUBLE_BAR_RE.search(line):
                state, why = "STALE", "no escaped double bar left on this line"
            out.append(Verdict(DOUBLE_BAR, None, (), reason, state, why))
            continue
        if name not in LINE_MARKERS:
            continue
        fields = dict(_FIELD_RE.findall(body))
        reason = _REASON_RE.search(body)
        reason = reason.group(1).strip() if reason else ""
        classes, why = _parse_classes(fields.get("classes", ""))
        if not classes:
            out.append(Verdict(name, fields.get("sha"), (), reason,
                               "MALFORMED", why))
            continue
        sha = fields.get("sha")
        if not sha:
            out.append(Verdict(name, None, classes, reason, "MALFORMED",
                               "no sha= field; without it the verdict cannot "
                               "tell the line it read from the line that is "
                               "there now"))
            continue
        want = line_sha(line, len(sha))
        if sha.lower() != want:
            out.append(Verdict(name, sha, classes, reason, "STALE",
                               f"the line has changed since it was read "
                               f"(sha={want})"))
            continue
        out.append(Verdict(name, sha, classes, reason, "OK"))
    return out


def settles(line, cls):
    """The honourable `line-ok`/`line-deferred` on `line` covering `cls`.

    `None` when there is none -- including when the only marker there is
    stale, malformed, or names other classes. A screen must treat all four
    the same way: the finding stands.
    """
    if cls not in CLASSES:
        raise ValueError(f"{cls!r} is not one of {', '.join(CLASSES)}")
    for v in verdicts(line):
        if v.marker in LINE_MARKERS and v.ok and cls in v.classes:
            return v
    return None


def double_bar(line):
    """The honourable `double-bar-ok` on `line`, or None.

    Its claim is the escaped double bar and nothing else on the line.
    """
    for v in verdicts(line):
        if v.marker == DOUBLE_BAR and v.ok:
            return v
    return None


def faults(line):
    """The markers on `line` that are STALE or MALFORMED.

    What a screen prints from this is a reader's only notice that a verdict
    they wrote is doing nothing. A screen that honours these markers and does
    not report their faults is the silent-inertness defect with an extra step.
    """
    return [v for v in verdicts(line) if not v.ok]


def file_faults(lines):
    """`(line number from 1, Verdict)` for every faulty marker in a file."""
    return [(n, v) for n, ln in enumerate(lines, 1) for v in faults(ln)]
