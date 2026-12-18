#!/usr/bin/env python3
"""Find the periods an OCR pass dropped from authors' initials.

`detect_dropped_punct.py` screens the same damage one shape away: a scan whose
text layer lost its sentence punctuation lost the stops inside authors'
initials with it, and nothing reports that half. Three screens are blind to it
by construction.

  * The dropped-period screen keys on `[a-z]{3,}` before a capitalised
    opener. A single capital cannot match a pattern that needs three
    lowercase letters.
  * cspell has no opinion about a one-letter token.
  * The punctuation comparator aligns word tokens between two encodings and
    compares the marks they end on, so it reports an initial that stands
    alone in *both* readings -- and goes blind exactly where the page sets
    the initials closed up, because then one encoding has a single token
    where ours has two and the alignment never pairs them.

The tell needs no PDF. A bibliography reference is set as initials and a
surname, and a bare capital standing where a stop belongs is visible in the
Markdown alone:

    Y T Nercessian        for  Y.T. Nercessian
    Gopal, S              for  Gopal, S.
    J -Ch Hinrichs        for  J.-Ch. Hinrichs

Three shapes, reported as SURNAME (initials then surname), REVERSED (surname
then initial) and COMPOUND (a hyphenated initial).

**The corpus usually settles it without a render.** These are names that recur
across issues, so the dotted form is generally printed somewhere else in the
corpus. Every finding carries that twin when one exists, which is what lets a
pass settle the bulk of a file from the Markdown and spend its renders on the
rest:

    Y T Nercessian  ->  corpus prints 'Y.T. Nercessian'

Building that index means reading every Markdown file in the corpus on each
run, so this screen costs a second or two rather than the milliseconds the
other Markdown-only screens cost. It still opens no PDF.

    detect_bare_initials.py scan <STEM>
    detect_bare_initials.py scan jons/*.md
    detect_bare_initials.py rows <STEM>        # crop_sheets.py rows

`scan` prints a verdict per file. The verdict is the file's **bare share** --
bare initials against dotted ones in the same file -- because some journals
set initials bare on purpose and a count alone cannot tell that apart from
damage. A file that prints both forms at once is a file that lost some:

    <STEM>: DAMAGE  47 finding(s), 78% of this file's initials are bare, 31
            with a twin in the corpus
    <STEM>: SPOTS   3 finding(s), 9% of this file's initials are bare, 2 with
            a twin in the corpus

**The twin is evidence about the name, not licence to normalise spacing.**
The corpus sets both `E.H. Johnston` and `A. P. Phayre`; restore the stops and
take the spacing from the page. And the verdict sizes a prior, it does not
decide a file: a file in the bare-by-convention band can still hold a
bibliography section that is plainly damaged, so a low share is a reason to
read the findings rather than to skip them.

Exit 0 when nothing is found, 1 otherwise (sibling-skill convention).
"""
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
MD_DIR = REPO_ROOT / "jons"

# The three damage shapes. Each captures the parts a twin is keyed on.
SURNAME_RE = re.compile(r"\b([A-Z]) ([A-Z]) ([A-Z][a-z]{2,})\b")
REVERSED_RE = re.compile(r"\b([A-Z][a-z]{2,}), ([A-Z])(?![.\w])")
COMPOUND_RE = re.compile(r"\b([A-Z]) -([A-Z][a-z])")

# The dotted forms, for the twin index. Both spacings the corpus prints.
TWIN_SURNAME_RE = re.compile(r"\b([A-Z])\.\s?([A-Z])\.\s([A-Z][a-z]{2,})\b")
TWIN_REVERSED_RE = re.compile(r"\b([A-Z][a-z]{2,}), ([A-Z])\.")

# A capitalised word that opens a sentence or a title, standing where the
# SURNAME shape expects a surname: `A D This`, `R C The`, `U S Coin`,
# `P S Museum`. Two bare capitals before one of these is a sentence that lost
# a stop, which the dropped-period screen owns, or no damage at all.
NOT_A_SURNAME = set("""
The This These Those Both Few Most Some There They It He She We However
Coin Coins Museum Society Journal Bulletin Catalogue Collection List Plate
Figure Table Note Notes Press University Library Government Survey Report
Services Auctions Agencies Enterprises Trading
""".split())

# The REVERSED shape's false-positive classes, measurable from the characters
# that follow the capital.
#   a street or box address: `DK Agencies (P) Ltd, A/15-17`, `Singh, C-34`
#   a reference's volume or page: `Chardin, X, p. 70`, `Smith, I, vol 2`
#   a hyphenated word the comma happens to precede: `E-mail`, `U-thong`
# What follows a *real* bare initial is a year, a title, a quote or another
# initial -- `Alram, M (1987)`, `Cunningham, A 1967 *Coins of*`, `Gopal, S
# "Outlines"`, `Bingley, A H.` -- so none of those may be excluded here.
ADDRESS_AFTER_RE = re.compile(r"\s*[/-]\s*\d")
REFERENCE_AFTER_RE = re.compile(r",\s*(?:pp?\b|vol\b|no\b|fig\b|pl\b)", re.I)
HYPHENATED_AFTER_RE = re.compile(r"[/-][A-Za-z]")
# The pronoun. `I` is the commonest capital in this shape by some way, and
# four fifths of its hits are a sentence rather than a name: `However, I could
# find only`, `In Garhwal, I shall confine myself`. A real initial is followed
# by a year, a title, a mark or another initial; only the pronoun is followed
# by a lowercase verb. The test is confined to `I` because a surname and a
# genuine initial do run on into lowercase elsewhere (`Salomon, R, to be
# published`), and those are findings.
PRONOUN_AFTER_RE = re.compile(r"\s+[a-z]")
# A sentence connective is not a surname, whatever capital follows its comma:
# `Thus, A`, `Perhaps, G`, `Obviously, Y`, `Nowadays, X`. Kept to words that
# cannot also be a name -- note that a `-ly` test would be wrong here, since
# Kelly, Daly, Connolly and Reilly are all surnames this corpus cites.
NOT_A_SURNAME_BEFORE = set("""
However Thus Hence Therefore Perhaps Obviously Clearly Apparently Probably
Possibly Presumably Arguably Admittedly Notably Especially Curiously
Interestingly Incidentally Personally Similarly Nevertheless Moreover Besides
Instead Meanwhile Again Indeed Finally Firstly Secondly Lastly Additionally
Unfortunately Fortunately Recently Previously Currently Nowadays Originally
Initially Eventually Ultimately Subsequently Consequently Generally Usually
Normally Typically Overall
""".split())

# Above this share of a file's initials standing bare, the file lost its stops
# rather than setting them bare by convention. A journal that sets initials
# bare sets them bare throughout, so its share sits near the top of the range
# and its dotted count near zero; a damaged file prints both forms at once.
# The cut is deliberately well clear of the convention floor -- see the
# `initials` row of `docs/screens.tsv` for the measured spread.
DAMAGE_SHARE = 0.5
# ... or this many bare initials outright, whatever the share. A long issue
# that prints its initials correctly in most sections and lost them in one
# bibliography carries a share that sits under the cut while holding dozens
# of real findings, so the count has to be able to answer for the file on its
# own -- the same escape the dropped-period screen keeps for the same reason.
DAMAGE_COUNT = 25
# A share needs something to be a share of. Below this many initials in the
# file the ratio is noise, and the findings are reported as spots whatever it
# says.
MIN_INITIALS = 8


def resolve(arg):
    p = pathlib.Path(arg)
    return p if p.suffix == ".md" else MD_DIR / f"{arg}.md"


def readable(path):
    """The file with HTML comments and fenced code blanked out, offsets kept.

    The OCR skills quote bad readings inside `<!-- ... -->` on purpose, so a
    screen that reads them reports the evidence as the defect.
    """
    text = path.read_text(encoding="utf-8")
    for pattern, flags in ((r"<!--.*?-->", re.S), (r"(?ms)^```.*?^```", 0)):
        text = re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                      text, flags=flags)
    return text


def twin_index(md_dir=None):
    """{(key...): the dotted form the corpus prints}, over the whole corpus.

    Read once per run, because a name damaged in one issue is routinely
    printed correctly in another and the point of the screen is to say so.
    The first spelling found wins; where the corpus prints a name two ways
    the pass has to take the spacing from the page anyway.
    """
    surname, reversed_ = {}, {}
    for path in sorted((md_dir or MD_DIR).glob("*.md")):
        text = readable(path)
        for m in TWIN_SURNAME_RE.finditer(text):
            surname.setdefault(m.groups(), m.group(0))
        for m in TWIN_REVERSED_RE.finditer(text):
            reversed_.setdefault(m.groups(), m.group(0))
    return surname, reversed_


def findings(text, twins=None):
    """[(offset, end, kind, hit, twin)] for each bare initial, in file order.

    `twin` is the dotted form the corpus prints for the same name, or `''`
    where it prints none -- those are the findings that need the page.
    """
    surname, reversed_ = twins if twins else ({}, {})
    out = []
    for m in SURNAME_RE.finditer(text):
        if m.group(3) in NOT_A_SURNAME:
            continue
        out.append((m.start(), m.end(), "SURNAME", m.group(0),
                    surname.get(m.groups(), "")))
    for m in REVERSED_RE.finditer(text):
        rest = text[m.end():m.end() + 12]
        if (ADDRESS_AFTER_RE.match(rest) or REFERENCE_AFTER_RE.match(rest)
                or HYPHENATED_AFTER_RE.match(rest)
                or m.group(1) in NOT_A_SURNAME_BEFORE
                or (m.group(2) == "I" and PRONOUN_AFTER_RE.match(rest))):
            continue
        out.append((m.start(), m.end(), "REVERSED", m.group(0),
                    reversed_.get(m.groups(), "")))
    for m in COMPOUND_RE.finditer(text):
        out.append((m.start(), m.end(), "COMPOUND", m.group(0), ""))
    return sorted(out)


def bare_share(text, found):
    """(share, bare, dotted) -- how much of this file's initials stand bare.

    The denominator counts the same two shapes with their stops in place, so
    a file that never prints an initial at all reports a share of zero rather
    than dividing by nothing.
    """
    dotted = (len(TWIN_SURNAME_RE.findall(text))
              + len(TWIN_REVERSED_RE.findall(text)))
    bare = len(found)
    total = bare + dotted
    return (bare / total if total else 0.0), bare, dotted


def verdict(text, twins=None):
    """(verdict, findings, share)."""
    found = findings(text, twins)
    share, bare, dotted = bare_share(text, found)
    if not found:
        return "CLEAN", found, share
    enough = bare + dotted >= MIN_INITIALS
    if bare >= DAMAGE_COUNT or (enough and share >= DAMAGE_SHARE):
        return "DAMAGE", found, share
    return "SPOTS", found, share


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def anchor_at(text, end):
    """The words leading up to the finding, for `crop_sheets.py` to place."""
    return " ".join(text[max(0, end - 170):end].split())


def cmd_scan(path, twins, quiet_clean=False):
    text = readable(path)
    tag, found, share = verdict(text, twins)
    if tag == "CLEAN":
        if not quiet_clean:
            print(f"{path.stem}: no bare initials")
        return 0
    settled = sum(1 for f in found if f[4])
    print(f"{path.stem}: {tag}  {len(found)} finding(s), "
          f"{share * 100:.0f}% of this file's initials are bare, "
          f"{settled} with a twin in the corpus")
    for off, _end, kind, hit, twin in found:
        shown = f"{hit!r}"
        if twin:
            shown += f"  -> corpus prints {twin!r}"
        print(f"  {kind:8} md line {line_of(text, off)}: {shown}")
    return 1


def cmd_rows(path, twins):
    """`file<TAB>label<TAB>anchor`, the form `shared/crop_sheets.py` takes.

    Every finding is a row, the ones carrying a twin included, so that
    `survey.py show --screen initials` sorts the corpus by how many stops
    each file is missing. The label says whether the corpus already offers a
    reading, so a pass can take those off the sheet before it builds one.
    """
    text = readable(path)
    lines = text.split("\n")
    tag, found, _share = verdict(text, twins)
    for off, end, kind, _hit, twin in found:
        n = line_of(text, off)
        twinned = "twinned" if twin else "needs-render"
        # A finding inside a pipe-table row may sit on text `pdfmd` emitted
        # twice -- once as a flattened table and again as the prose below it.
        # Repairing the copy that is going to be deleted is wasted, so the row
        # says where it sits and the restructuring skill gets it first.
        where = " in-table" if lines[n - 1].lstrip().startswith("|") else ""
        label = f"{tag} {kind} {twinned}{where} line {n}"
        print(f"{path.stem}\t{label}\t{anchor_at(text, end)}")
    return 1 if found else 0


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("-")]
    if len(args) < 2 or args[0] not in ("scan", "rows"):
        print(__doc__)
        return 2
    twins = twin_index()
    rc = 0
    for arg in args[1:]:
        path = resolve(arg)
        if not path.exists():
            print(f"no such file: {path}", file=sys.stderr)
            rc = max(rc, 2)
            continue
        if args[0] == "rows":
            rc = max(rc, cmd_rows(path, twins))
        else:
            rc = max(rc, cmd_scan(path, twins, quiet_clean=len(args) > 2))
    return rc


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except BrokenPipeError:          # piped into `head`, which is expected
        sys.exit(1)
