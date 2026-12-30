#!/usr/bin/env python3
r"""Find the glyph confusions that land on a word, and so hide from cspell.

Eleven shapes, one cause: `pdfmd` read a diacritic, a digit, a bracket or a
dash as something else, and landed on a token the spellchecker has no
objection to -- or on a non-word whose *shape* says more than its letters do.

- CAPITAL  a capital letter inside a lowercase word. Nothing in English prose
           puts a capital after a lowercase letter, so the shape alone is the
           finding. Two things make it, and the detail says which is likelier:
           a misread diacritic (`diacritic?` -- in ONS_162 the OCR read every
           macron-i as `T` and every macron-u as `Q`, giving `al-JalTl` for
           `al-Jalīl` and `MansQr` for `Mansūr`), or a hyphen read away
           (`hyphen?` -- `IndoAfghan` for `Indo-Afghan`). cspell flags some of
           the first kind and none of the second.
- VOWEL    CAPITAL's defect with the case the other way round, and the blind
           spot that hid it: a long vowel's macron turns the letter itself
           into a capital, so `Dīn` is read `DTn`, `Yūsuf` `YQsuf`, `Mūsā`
           `MQsa`, `Tübingen` `TUbingen`, `Göbl` `GObl`. CAPITAL needs a
           lowercase letter *before* the capital and these have none -- the
           damaged letter is second, with only capitals to its left -- so the
           shape falls between the two rules (#413).

           cspell does not cover the gap: it splits a token at the internal
           case change and books the halves as vocabulary, so `DTn` is
           *known* wherever it is printed (#439). The clusters screen scores
           cspell's unknown list and so never sees it either, and the
           proposals matrix has no `O` -> `ū` row to offer.

           The second letter is one of `OQTIJU` -- the six capitals a marked
           vowel is read as -- and the finding is made by putting a plain
           vowel back in that slot and asking whether the corpus prints the
           result, marks folded: `DTn` -> `Dīn`. That attestation is the
           whole gate, and `vowel_candidates` is where it lives.

           **It is a lead, not a verdict.** The candidate can be wrong where
           the finding is right (`IIn` is `In`, not the attested `Ian`), and
           a token with several attested readings names them all, so this
           label goes to a read like every other one here.
- ELISION  the `l'` of an elided French article, read as a capital `I`:
           `I'Oxus` for `l'Oxus`, `I'Indus` for `l'Indus`, `I'Academie` for
           `l'Academie`. This corpus's bibliographies are thick with French
           titles, and English begins no word `I'` followed by a capital, so
           here the shape really is the whole finding -- no attestation test
           and no page needed to say that something is wrong (#413).

           Two cuts, each bought with a read. **One letter after the
           apostrophe is a digit, not an article.** `I'A` is `1 1/4`, printed
           beside `11 'A Massa`; `I'E` is the longitude `75d 1'E`; `I'S` is a
           footnote number. The tail is therefore `[A-Za-z]+` -- at least two
           characters after the `I'` -- and that cut takes the whole
           single-letter band with it. **A machine address is not prose.**
           `scordry I'Sisan.rr.com` is the e-mail `scordry@san.rr.com` with
           the `@` read as `I'`, so a token a domain runs straight on from is
           refused.

           The reading is `l'` and the detail carries it, but it is a lead
           like every other label here. `Dhu I'Majdayn` is `Dhu'l-Majdayn`,
           where the letter is right and the hyphen has to move as well, and
           `I'Hzb zydf` is an Aksumite Ge'ez legend in which `l'` is a real
           prefix and nothing French is happening. Both are findings; neither
           is the substitution by itself.

           A lowercase tail is deliberately out of the shape. That population
           mixes this same defect with an apostrophe that is a genuine `ayn`
           and a token that is correctly printed (`I'timad`, `I'jaz`), with a
           Cyrillic transliteration whose `V` went missing, and with ordinary
           garble. The capital is what makes the class unambiguous, and
           admitting the rest would need a stop-list of names rather than a
           shape.
- ALLCAPS  a capital at the *end* of an all-capital token, read as the
           lowercase letter it looks like: `JNSl` for `JNSI` (the Journal of
           the Numismatic Society of India), `BENGAl` for `BENGAL`,
           `FUNAKOSHl` for `FUNAKOSHI`, `GENERAl` for `GENERAL`, and above
           all a Roman numeral -- `pi. XVIl` for `pl. XVII`, `Vol CVll` for
           `Vol. CVII`, `pis XL-XLll` for `XL-XLII`. CAPITAL cannot see it,
           because the capital it keys on has to come *after* a lowercase
           letter and here the lowercase letter is last; VOWEL cannot,
           because the damaged letter is the last and not the second (#413).

           **The tail is a run, `[li]+`, and not a single letter.** That
           decision roughly doubles the class: a numeral whose every `I` was
           read as `l` arrives as `XVIll`, `XXll`, `CXlll`, `XXXVIIIii`, and
           a shape admitting one trailing letter reports the numerals damaged
           once and walks past the ones damaged three times.

           **Who owns `[A-Z][A-Z][li]`.** The three-character shape holds two
           different defects, and until this label no screen reported either.
           What separates them is whether the token *completes* as a Roman
           numeral: put a capital `I` back in each tail slot and ask whether
           the result is well formed. `VIl` -> `VII` completes and is this
           label's; `KUl` -> `KUI` does not, and is VOWEL's defect (`Kül`)
           with the damage in the second slot.

           Completion is strictly better than the prefix test #413 sketched.
           A prefix test admits `IVl` and `IVi`, `IV` being a numeral -- but
           `IVl` describes *the shape of a Sogdian letter* and `IVi` is the
           fraction `1 1/2` (`IVi skar`, printed beside `2Vi`). Completion
           refuses both, `IVI` being no numeral at all.

           **Below three capitals nothing but a numeral is taken**, and the
           measurement is why: that band is mostly a digit rather than a
           letter. `WCl` is the London postcode `WC1`, `YOl` is `YO1`, `SWll`
           is `SW11`, `AHl` is an AH date (`AHl 17I/Ry. 4` is AH 1171),
           `UMll` and `PPl` are catalogue numbers, and `HFl` is *correctly
           printed* -- Dutch guilders, `HFl 25.00` beside `FF 75.00`. Those
           belong to DIGIT, NUMERIC and RUN, which own them already, and
           RUN_CONTEXT below already names the postcode and the price.

           What the label cannot do is say *which* capital the tail was. In a
           numeral it is `I`, but in a word it is as often `L` (`BENGAL`,
           `GENERAL`) and at least once a `T`: ONS_163's `CENl RAL BOARD` is
           `CENTRAL BOARD`, broken across a lost space as well. So the detail
           names both candidates and the page settles it, as it does for
           every label here.
- OPAQUE   VOWEL's exact shape where the corpus attests **no** reading, so
           the attestation that makes VOWEL precise is unavailable by
           definition. The two labels partition one shape between them and
           nothing falls between: a hit has a candidate or it has not.

           **This label proposes nothing.** Its whole claim is that a capital
           stands here that cannot be read from the Markdown, and that the
           page has to be opened. That claim was measured rather than
           assumed, on a sample read off the scans: of 28 hits placed on crop
           sheets and read, **28 were damage** -- the Markdown was wrong at
           every one -- but only about three fifths were a marked vowel. The
           rest were seven other defects wearing the same shape, and a label
           claiming `diacritic?` would have been confidently wrong about all
           of them:

           - `LJmar` is `'Umar`. The scan prints a capital `U` and the OCR
             split it into `LJ`; there is no diacritic in it at all.
           - `OOh` is `11:00h`, a die-axis reading whose zeros are digits and
             whose colon was dropped.
           - `SJbham` is `@bham`: `SJ` is an at-sign in an e-mail address.
           - `AUah` is `Allah` with the double `l` read as `U`, and `KJiazar`
             is `Khazar` with the `h` read as `Ji`.
           - `KJiaau` is Cyrillic and `AJil` an Arabic coin legend, both read
             into Latin lookalikes letter by letter.
           - `AJimad` is `Ahmad`, which *is* a mark read as a capital -- but a
             dot below an `h`, not a vowel's macron.

           **Why no guard can sort those out, and why the row needs a page.**
           A foreign-script test on our own text was tried and does not work:
           the Markdown of these lines holds no non-Latin character anywhere.
           The Cyrillic citation reads as plain Latin bibliography on our side
           (`Pakhomov Ye The Com Hoards of Azerbaijan...`) and is Cyrillic
           only on the paper. So the garble is indistinguishable from the
           damage *in the text*, which is the case for routing every hit to a
           render and for keeping the label out of the default gate.

           It is therefore a standing worklist rather than a defect list, and
           it is behind `--only`, like VARIANT and for the same reason: a
           population that can only be retired one page at a time would mean
           no file ever screened clean. Its `rows` output is already in
           `crop_sheets.py`'s input shape, so a file's worth of these settles
           on two or three sheets rather than a render apiece.
- DIGIT    the mirror of NUMERIC: a digit standing in for a *letter*, inside
           a word. `R6misch` is `Römisch`, `t5wn` is `town`, `Fran9ois` is
           `François`, `su7erain` is `suzerain`. cspell never reports these as
           themselves -- it splits the token on the digit and reports the
           fragment, so `R6misch` surfaces as `misch` and `KJiunak`'s
           neighbour `$engun` as `engun`: innocuous-looking strings that get
           written off among a scanned file's 1,600 unknowns. Nothing else
           looked at the shape, which is why ONS_168 shipped `R6misch` and
           `K6ln` through a full fix-ocr pass (#263).
- NUMERIC  a token of digit-lookalike letters sitting where only a number
           belongs. `Ilaq 401/1010-1 Oil` is `1010-1011`, and `Oil` is in
           every English dictionary, so no spellcheck will ever flag it. What
           flags it is the slot, not the word.
- RUN      an undivided run of digits that a lost range dash welded together:
           `AD 17191748` for `AD 1719-1748`, `monet 388404 gg.` for `388-404`.
- WELD     a number and a word with the space gone: `726-727in Samarqand`,
           `(AH1068-1118`, `the 2cash denomination` (which is `2-cash`).
- PAREN    a bracket standing in for a letter: `Shaha)T` for `Shāhajī`,
           `t)pe` for `type`, `b)een` for `been`; or a token whose bracket
           nothing on the line closes, `(1920 - 1950J` for `(1920 - 1950)`.
- PUNCT    PAREN's defect for the rest of the punctuation alphabet, and the
           one label here that names the word it should be. A letter whose
           ink survived but whose letterhood did not: `Khari]ite` is
           `Kharijite`, `sei/ed` is `seized`, `ha^e` is `have`, `Antaki}a` is
           `Antakiya`, `gi\en` is `given`. In ONS_171 the `/` alone is `z`
           twenty-odd times -- `Khwari/m`, `Chingi/id`, `A/raqites`,
           `Khu/istan`, `Ha/arasp`, `U/gend`, `Gha/i`.

           This is the sharpest case of the blindness the other labels here
           describe, because the damage destroys the token boundary itself.
           Every word screen in the repo splits on non-letters, so cspell
           never sees the damaged word *as a word*: it reads `Ya/id` as `Ya`
           plus `id`, `^vaz` as `vaz`, `38..E` as `E`, and every fragment is
           either short or a real word. Measured on ONS_171: cspell reports
           713 unknowns there and not one of them is `Ya`, `Gha`, `vaz`,
           `onh`, `pei`, `lod` or `tratarasa`.

           The test is to *join*, not to split. Drop the odd character, try
           each letter in its slot, and keep the readings that spellcheck --
           then **count them**, because the count is the confidence. A real
           defect leaves one or two (`Khari]ite` -> Kharijite only;
           `Chingi/id` -> Chingizid only), while a legitimate slash between
           two words leaves twenty-odd, since cspell splits camelCase and
           passes `VenadTravancore` and `SeistanKandahar` alike. Splitting
           instead of joining was measured and does not work: `Gha`, `Khwari`
           and `Chingi` all spellcheck on their own, so a both-fragments-
           unknown test found 1 of ONS_171's 20 slashes.

           A bare `/` is not a `traces.tsv` row for the same reason: 5,035
           of them across 266 files, overwhelmingly `Elephant/Bull`, `AH/AD`
           and URLs. It is the join that makes the character reportable --
           6,280 interior odd characters in `jons/` come down to **294
           findings across 52 files**, 23 of them in ONS_171.

           `(` and `)` are left out of the odd set: PAREN already owns that
           shape, and it reports a bracket whether or not a reading
           spellchecks, which is a finding this label would drop. `^`, `<`
           and `>` overlap `detect_marker_noise.py`'s rows on purpose -- that
           screen says a caret is there, this one says the word is `have`,
           and one fix retires both.

Every verdict is a candidate, not evidence. Hard constraints still apply: a
case fix, a punctuation fix and a digit fix each need the page. PUNCT is the
one label that proposes a word, and a single proposal is still a candidate:
`Gha/na` offers `Ghana` and `Ghazna`, and only the page says which. `rows` emits
`crop_sheets.py` rows so a file's worth can be settled on two or three sheets
instead of a render apiece.

A finding the scan has shown to be really printed is retired inline, with the
same marker `detect_marker_noise.py` uses -- `<!-- glyph-ok JaGaDa reason=the
article transliterates Kannada with interior capitals on purpose -->`. The
marker settles every occurrence of the tokens it names on its own line.

**A marker naming nothing its line contains is reported STALE**, on stderr, in
every mode. Until #446 that match failed in silence here and in the four other
screens reading this vocabulary, so a later pass editing the token a marker
names -- the ordinary outcome of a letters pass -- killed the verdict, and the
finding came back looking like one nobody had read. stderr keeps it out of the
worklist `survey.py` counts; the marker is reported and never removed. See
`stale_markers`, which also says why a `glyph-ok WELD` is nobody's to call
stale and why `_strip_comments` still removes where `detect_headings.py`
blanks.

    detect_confused_glyphs.py scan ONS_162
    detect_confused_glyphs.py scan jons/*.md --only CAPITAL --quiet
    detect_confused_glyphs.py rows ONS_162 > rows.tsv

PUNCT is the one label that shells out -- cspell is the project's spelling
oracle, dictionaries and all, so it is the oracle here too. The whole run asks
it once rather than once per file, which keeps a corpus-wide scan at half a
minute. `--skip PUNCT` is the way to a pass that touches nothing but the
Markdown.
"""

import argparse
import collections
import glob
import os
import re
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "shared"))
try:
    import exceptions as exceptions_tsv
except ImportError:  # pragma: no cover -- keep the screen usable if shared/ moves
    exceptions_tsv = None
import marker_vocab  # noqa: E402 -- after the path insert
import line_verdicts as LV  # noqa: E402 -- after the path insert

LABELS = ("CAPITAL", "VOWEL", "OPAQUE", "ELISION", "ALLCAPS", "DIGIT",
          "NUMERIC", "RUN", "WELD", "PAREN", "PUNCT", "VARIANT")

# Which `docs/exceptions.tsv` screen a label's findings are excepted under.
# This script feeds five rows of `screens.tsv` and they mean different
# things, so they must not share an exceptions namespace: a verdict about a
# name spelled two ways says nothing about a glyph the OCR confused.
# `VOWEL` is here for the same reason one step down: a verdict that `DTn` is
# really printed on the page says nothing about `JaGaDa`'s interior capitals,
# and the two rules are measured against each other only while their rows and
# their exceptions stay apart. `ELISION` is the third, and the argument does
# not weaken with repetition: an article the OCR mis-cased is not a confused
# glyph, and a verdict about one must not be able to settle the other.
# `ALLCAPS` is the fourth and needs its own namespace most of all, because
# its commonest verdict will be that a legend or a catalogue code really is
# set the way the page sets it -- which says nothing whatever about a
# diacritic, and must not be allowed to settle one.
# `OPAQUE` is the fifth. It shares VOWEL's shape exactly and must still not
# share its namespace: a verdict there says the corpus attests a reading and
# the page refused it, and a verdict here says only that somebody has now
# looked. The second cannot stand in for the first.
EXCEPT_SCREEN = {"VARIANT": "variants", "VOWEL": "vowels",
                 "ELISION": "elisions", "ALLCAPS": "allcaps",
                 "OPAQUE": "opaque"}
EXCEPT_DEFAULT = "glyphs"

# `VARIANT` is off by default, and the reason is the exit status. The other
# six can all reach zero on a file -- every finding is either fixed or
# carries a `glyph-ok` marker -- so a clean exit means something. VARIANT
# cannot: a corpus that spells one name two ways in 138 files has a standing
# backlog, not a defect list, and folding it into the same gate would mean no
# file ever screens clean again. Ask for it with `--only VARIANT`; it has its
# own `variants` row in `docs/screens.tsv`.
# `VOWEL` is in the gate, and the measurement is what put it there: the four
# legitimate classes of its population are excluded by shape rather than by a
# stop-list of names -- an acronym plural (`RYs`) and a heterogram (`MLK'n`)
# have no `OQTIJU` in the second slot, a French elision (`D'Ottone`) has an
# apostrophe there, Greek and Cyrillic (`СПб`) are not `[A-Z]`, and a Roman
# numeral with a suffix (`VIb`, `XIth`) is stopped by `VOWEL_STOP`. A sample
# of what survived was read and was damage throughout, so a file can reach
# zero here, which is the criterion above. Re-run that sample before trusting
# it on another corpus.
# `ELISION` is in the gate on the same criterion, and more easily: its
# population is finite, every member is a one-character repair, and the two
# things that are not the defect -- a digit, a machine address -- are refused
# by the shape rather than by name. A file can reach zero here.
# `ALLCAPS` is in the gate too, and it is the first of these labels admitted
# on *reachability* rather than on precision. Its population was read through
# token by token and about a sixth of it is not this defect -- but none of
# that sixth is text the screen should be silent about either: a Greek legend
# read into Latin capitals, a catalogue code sitting beside a digit, a
# destroyed table header, and one mixed-case Latin legend an article
# transcribes on purpose (`DeuS NISi CuI`). Each is some other screen's
# finding or one `glyph-ok` from settled, which is the criterion here: a file
# can reach zero. The precision figure is in the commit, not in the skill.
DEFAULT_LABELS = ("CAPITAL", "VOWEL", "ELISION", "ALLCAPS", "DIGIT",
                  "NUMERIC", "RUN", "WELD", "PAREN", "PUNCT")

# Letters this corpus's OCR swaps with digits. Kept deliberately tight: `T`,
# `D` and `A` are each a plausible digit shape in the abstract, but including
# them turns every British postcode (`CT21 6DD`, `BA6 8SA`) and half the
# countermark table (`A12`, `2xAB`) into a finding.
LOOKALIKE = "OoIlJiSsBZqg"
DIGIT_OF = {
    "O": "0", "o": "0", "I": "1", "l": "1", "J": "1", "i": "1",
    "S": "5", "s": "5", "B": "8", "Z": "2", "q": "9", "g": "9",
}

# The other direction: a digit the OCR put where a letter belongs. Measured
# over the 264 files in `jons/`, the readings cluster hard by digit and they
# are *not* the shape-alikes you would guess -- this corpus's scans turn
# cedillas and umlauts into digits as readily as they turn `o` into `0`:
#
#   9 -> ç   carrega9ao, Fran9ois, negocia9ao        (Portuguese and French)
#   6 -> ö   K6ln, R6misch, Hist6rico                (German and Spanish)
#   0 -> o   m0nter, J0rgen, Kolbj0rn                (Danish and Norwegian ø)
#   7 -> z   su7erain, az7am, A7iz
#   5 -> s   Na5ir, Nu5rat        ... but t5wn is `town`
#   8 -> o   t8wn, r8my, x8no
#   4 -> t   Kwan4ung, with4he
#   3 -> a   Kh3qan, Shilah3ra
#   2 -> g   eni2matic
#
# So the detail offers candidates rather than one decode: 5 and 8 both go to
# `o` often enough that guessing a single letter would be wrong as often as
# right. The page settles it, as it does for every other label here.
LETTER_OF = {
    "0": "o|ø|O", "1": "l|i|I", "2": "z|g", "3": "a|e", "4": "t|A",
    "5": "s|o", "6": "ö|ó|b", "7": "z|t", "8": "o|B", "9": "ç|g",
}

# All-lookalike tokens that are ordinary English next to a number, or genuine
# notation. These are what the slot test alone cannot clear.
NUMERIC_STOP = {
    "is", "in", "it", "if", "so", "sin", "sis", "ibis", "bis", "oz", "lb",
    "lbs", "gs", "ibid", "op", "loc", "nos", "no", "ii", "iii", "ill", "ll",
    "ss", "gg", "i", "l", "s", "b", "o", "g", "j", "z", "obv", "ob",
}
# `ill` is this corpus's abbreviation for an illustration, and it always sits
# in a numeric slot because a figure number follows it -- `(ill.5)`, `ill. 11`,
# `6 ill.`. 61 findings across 19 files, every one of them that, and none a
# number. It belongs beside `ii`, `iii` and `ll`, which are here for the same
# reason: the slot test cannot clear a token that genuinely follows a number.

# Addresses, telephone numbers and ISBNs are full of digit runs that mean
# nothing of the kind.
RUN_CONTEXT = re.compile(
    r"tel\b|tel:|fax|phone|e-?mail|ISBN|ISSN|P\.?\s?O\.?\s+Box|\+\+|"
    r"price|\$|£|US\$|NLG|DM\b|account|VAT|postcode",
    re.I,
)

# camelCase that is somebody's real orthography rather than a lost hyphen.
CAPITAL_STOP = re.compile(
    r"^(?:Mc|Mac|O')[A-Z]|^[ei][A-Z][a-z]|GmbH|PhD|MPhil|LLD|"
    r"^[A-Za-z]*(?:Bay|Mail|Bid|Shop|Card|Pay|Net|Web|Tube)$"
)

# VOWEL's shape. The second letter is the damaged one, so it is the only slot
# constrained: `OQTIJU` are the six capitals this corpus's scans read a macron
# or diaeresis as. Two details are paid for by the measurement:
#
# - the lowercase tail is `+`, not `{2,}`. #413's own sketch asked for two or
#   more and would have missed `DTn`, the token it is named for and the
#   commonest in the class by a factor of three -- `D`, `T`, `n` is one
#   lowercase letter. `TTr`, `DIn`, `STn`, `NQr` and `TIr` go the same way,
#   and between them they are about half of everything this tier reports.
# - a tail of exactly `l` or `i` is refused, on precision rather than on
#   principle. That population is tiny and mostly not ours: a single
#   lowercase `l` or `i` after two capitals is the shape a line of
#   Arabic-script garble throws off by the dozen (`JJl`, `JJi`, `PTi`), and
#   the corpus attests a reading for the noise as readily as for the damage
#   -- `JJl` offers `Jul`, `PTi` offers `Pai`. Of the tokens admitting the
#   tail would add, about a third are damage (`KUl` for `Kül`, `LTi` for the
#   `Lu'lu'` of Badr al-Dīn), a third is garble, and the rest are a
#   transliteration the article is itself discussing. Each is a single
#   occurrence, so the tail costs a handful of findings and would drag this
#   tier's precision from near-total to about half.
#
#   One of them, `VIl` in `Hill 1922 pl VIl/16`, is #413's fourth class
#   rather than ours -- `pl. VII` with the last `I` read as `l`, so the
#   damaged character is the last and not the second. The substitution this
#   rule makes would propose `Vol`, which the corpus prints in quantity as
#   `Vol.`: a confident wrong reading, which is worse than none. A
#   Roman-numeral prefix test would separate that one case, and it is *not*
#   the reason for the cut -- it would leave every garble token above
#   untouched, none of them being a numeral.
VOWEL_RE = re.compile(r"\b[A-Z][OQTIJU](?![li]\b)[a-z]+[A-Za-z']*\b")

# A Roman numeral with an ordinal or series suffix: `VIb` is a coin type and
# `XIth` a century. Both halves have to match for the stop to fire -- the
# capitals a strict numeral, the tail a suffix that is really used -- because
# a numeral prefix alone would swallow `DIn` (`DI` is 501) and `MItchiner's`.
VOWEL_STOP = re.compile(
    r"^(?=[IVXLCDM])M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})"
    r"(?:IX|IV|V?I{0,3})(?:th|st|nd|rd|er|me|[a-e])$")

# How often the corpus must print a reading before it counts as attesting it.
# `propose_confusions.LEXICON_MIN`, and the same argument: a form the corpus
# prints twice may be damage twice over. The population is insensitive to the
# exact value -- dropping it to 3 adds only single-occurrence tokens.
VOWEL_MIN = 20

# ELISION's shape, and both of its gates are in it.
#
# - two letters at least after the apostrophe, so a single letter cannot
#   match. The single-letter band is not this defect at all: `I'A`, `I'E`
#   and `I'S` are a fraction, a longitude and a footnote number, in each of
#   which the `I` is the digit `1` and the apostrophe is a prime or a mark of
#   its own. Nothing is lost by the cut -- a French article elides before a
#   word, and a one-letter word it could elide before is not something this
#   corpus prints.
# - the token may not run straight on into a domain. `I'Sisan.rr.com` is an
#   e-mail address whose `@` was read as `I'`, which is a real confusion but
#   a different one, and a repair here would write `l'Sisan.rr.com`. The
#   lookahead is for a dot and a lowercase letter with no space between: a
#   sentence-ending period is followed by a space, so an elision at the end
#   of a sentence is untouched.
#
# The tail is `[^\W\d_]`, a Unicode letter, and **not** `[A-Za-z]`. An
# ASCII tail reads `I'Academie` and stops dead on `I'Académie`, because the
# `\b` it needs after `Acad` is not there -- `é` is a word character, so
# there is no boundary to find, and the whole match fails. The class is
# French bibliography; accents are the normal case in it, not the exception.
# ONS_165's `I'Académie` is the token that made the point.
#
# For the same reason the leading capital is tested in the rule rather than
# written here: Python's `re` has no way to spell "any uppercase letter" in a
# character class, and `[A-Z]` would refuse `l'État` and `l'École`.
#
# No stop-list. Everything the shape must refuse, it refuses by shape, which
# is the condition for the label being in the default gate at all.
ELISION_RE = re.compile(r"\bI'([^\W\d_]{2,})\b(?!\.[a-z])")

# ALLCAPS' shape, and the test that decides who owns the short end of it.
#
# `ROMAN_FULL` is the bare numeral, with no suffix -- `VOWEL_STOP` above is a
# numeral *plus* an ordinal or series ending, which is a different question
# and cannot be reused. It is applied to the token with a capital `I` put
# back in every tail slot, so it asks "would this be a numeral if the tail
# were read as capitals?" rather than "does it start like one?". That
# distinction is the whole of the ownership split with VOWEL: `VIl` -> `VII`
# completes, `KUl` -> `KUI` does not, and a prefix test would have admitted
# `IVl` and `IVi` on the strength of `IV`.
#
# It matches the empty string, which costs nothing here: the shape guarantees
# at least three characters before it is asked.
ALLCAPS_RE = re.compile(r"\b([A-Z]{2,})([li]+)\b")
ROMAN_FULL = re.compile(
    r"^M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")

# Era and reference abbreviations that weld onto a number. Units and the
# page-count `p` are deliberately absent: this corpus writes `33mm`, `182p.`
# and `3.5gms` unspaced as a matter of course, so they are notation rather
# than a lost space, and including them cost six false findings per file.
WELD_WORDS = re.compile(
    r"^(?:AH|AD|BC|CE|BCE|RY|Ry|Nr|No|fig|Fig|pl|Pl|vol|Vol|in|of|and|cash)$"
)


# A kramdown block attribute list is a whole line of its own and is this
# toolchain's, not the page's -- `{: start="27"}` over a renumbered list,
# `{: #art-...}` naming a heading's anchor.  Line-anchored, like
# `garble_tiles.ATTR_RE` and for its reason: an unanchored form also matches a
# brace the page printed, and the corpus has those.
ATTR_LINE_RE = re.compile(r"(?m)^[ \t]*\{:[^{}\n]*\}[ \t]*$")


def _strip_comments(line):
    """Drop HTML comments and a block attribute list: the OCR skills quote bad
    readings in their own markers on purpose, and a screen that read them would
    report its own evidence as the defect.  An anchor's slug is the same thing
    one step further on -- `{: #art-a-dinar-of-hisam-al-din-aydoghdi}` put 17
    spellings of its own into ONS_202's VARIANT rows, each of them a word this
    toolchain wrote."""
    return ATTR_LINE_RE.sub("", re.sub(r"<!--.*?-->", "", line))


def line_settled(raw):
    """True when a `line-ok`/`line-deferred` on this line covers `glyphs`.

    The whole line, and so **every tier this screen drives** -- `glyphs`,
    `vowels`, `elisions`, `allcaps`, `opaque`, `variants`. One class name for
    one screen is the honest scope: a reader who says the letters on this
    line are right has settled the letters, and asking them to name six rows
    would be asking them about the table rather than about the page (#447).
    """
    return LV.settles(raw, "glyphs") is not None


def _glyph_ok(raw):
    """Tokens and labels this line's own inline marker has already settled."""
    settled = set()
    for m in re.finditer(r"glyph-ok\s+([^\s][^\n]*?)"
                         r"(?=\s+(?:page|rect|reason)=|\s*-->|$)", raw):
        for part in re.split(r"[,\s]+", m.group(1)):
            if part:
                settled.add(part.strip())
    return settled


# The marker names this screen reads: `_glyph_ok` honours `glyph-ok` alone,
# so `source-typo` and `glyph-deferred` are not this screen's to call stale.
MARKER_NAMES = ("glyph-ok",)


def stale_markers(text):
    """`[(line, argument)]` for the markers this screen can see no subject for.

    #446: five screens in this skill read a `glyph-ok`, match it against the
    line it sits on, and until now failed that match in silence. A later pass
    edits the token a marker names -- the normal outcome of a letters pass,
    the token being the thing repaired -- so the verdict stops matching
    anything, and the finding comes back next run looking like one nobody ever
    read.

    The test is **substring containment on the line this screen tokenises**,
    which is the weakest condition the eight tiers here have in common: every
    tier's token is cut out of that line, and `emit` compares it to the marker
    with `tok in settled`, so an argument the line does not contain anywhere
    can never equal one. The tiers do not share a tokeniser -- `CAPITAL` wants
    a case change inside a word, `WELD` a number welded to an era -- and a
    sixth notion invented to cover all eight would report markers stale that
    the tiers themselves honour. Erring weak means the report is short and
    every line in it is certain.

    `marker_vocab.class_names()` holds back the arguments that name a class.
    The labels are this screen's own (`_glyph_ok`: "Tokens **and labels**"),
    and they are excluded here too, because "is it a substring of the line" is
    not a question about `WELD`: a label marker is judged by whether its tier
    fired, which is a thing to build on top of this, not inside it.

    Read off `_strip_comments`, which is what the tiers read. That function
    *removes* a comment where `detect_headings.py` blanks it to spaces; the
    difference does not matter here, because no finding of this screen carries
    a column -- `m.start()` is used for a context slice and never recorded --
    so there is nothing for the blanking to keep true. #343, and #446 asked
    for this to be checked rather than changed.
    """
    foreign = marker_vocab.class_names()
    out = []
    for lineno, raw in enumerate(text.split("\n"), 1):
        args = [a for a in marker_vocab.arguments(raw, MARKER_NAMES)
                if a not in foreign]
        if not args:
            continue
        line = _strip_comments(raw)
        out.extend((lineno, a) for a in args if a not in line)
    return out


def _plausible_split(run):
    """Splits of a welded digit run into two numbers that could be a range."""
    out = []
    for cut in range(2, len(run) - 1):
        left, right = run[:cut], run[cut:]
        if left[0] == "0" or right[0] == "0":
            continue
        if len(left) == len(right) and int(right) > int(left):
            out.append(f"{left}-{right}")            # 1719-1748
        elif len(right) == 2 and len(left) >= 3:
            out.append(f"{left}-{right}")            # 1638-39
        elif len(right) == len(left) + 1 and int(right) > int(left):
            out.append(f"{left}-{right}")            # 991-1411
    return out


def _vowel_fold(word):
    """NFD with the combining marks dropped, so `Dīn` and `Din` are one key.

    The damage is a *marked* vowel, so the reading being looked up is nearly
    always written with the mark the OCR destroyed. Folding is what lets the
    plain substitution `Din` find the `Dīn` the corpus actually prints.
    `detect_rare_clusters.fold` is the same function for the same reason.
    """
    return "".join(c for c in unicodedata.normalize("NFD", word)
                   if not unicodedata.combining(c))


def vowel_candidates(tok, lexicon, min_count=VOWEL_MIN):
    """`{candidate: occurrences}` -- the readings the corpus attests.

    Put each plain vowel in the damaged slot and keep the ones the corpus
    prints at least `min_count` times. Pure, and the lexicon is a plain
    mapping, so the test can hand it three words instead of a corpus.
    """
    out = {}
    for v in "aeiou":
        cand = tok[0] + v + tok[2:]
        n = lexicon.get(_vowel_fold(cand).lower(), 0)
        if n >= min_count:
            out[cand] = n
    return out


_VOWEL_LEXICON = None
_VOWEL_CACHE_FORMAT = "1"


def corpus_lexicon():
    """Folded, lowercased occurrence counts for every token in `jons/`.

    Cached twice over, and both are needed. In-process, because `scan_text`
    asks once per file; and on disk under the corpus hash, because
    `survey.py` runs this screen in a *separate process* per file and a
    rebuild apiece turns a row that should refresh in seconds into one that
    takes minutes -- this being the one screen in the skill that opens no
    PDF. The build is lazy too, so a file with no candidate shape in it never
    pays for the lexicon at all. `propose_confusions._read_counts` is the
    pattern, down to rebuilding rather than misreading an older format.

    The corpus is deliberately not declared in `survey.READS`: it is the
    reason `clusters` gives, that an edit anywhere would mark every row
    stale. The hash in the cache header is what keeps the file honest
    instead.
    """
    global _VOWEL_LEXICON
    if _VOWEL_LEXICON is not None:
        return _VOWEL_LEXICON
    # Imported here rather than at the top: the screen runs once per file and
    # most files never reach this line, so the import is part of what the
    # laziness saves. `HERE` is on `sys.path` already, from module load.
    import detect_rare_clusters as RC
    want = RC.stems()
    cache = RC.CACHE / "vowel-counts.tsv"
    digest = RC.corpus_hash(want)
    try:
        cached = collections.Counter()
        lines = cache.read_text(encoding="utf-8").splitlines()
        meta = dict(l[1:].split() for l in lines if l.startswith("#")
                    and len(l[1:].split()) == 2)
        if (meta.get("format") == _VOWEL_CACHE_FORMAT
                and meta.get("corpus") == digest):
            for line in lines:
                if not line.startswith("#"):
                    surface, n = line.split("\t")
                    cached[surface] = int(n)
            _VOWEL_LEXICON = cached
            return cached
    except (OSError, ValueError):
        pass            # absent, truncated or an older format: rebuild it
    counts = collections.Counter()
    for stem in want:
        for m in RC.WORD_RE.finditer(RC.load(RC.MD_DIR / f"{stem}.md")):
            counts[_vowel_fold(m.group(0)).lower()] += 1
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        rows = [f"# format {_VOWEL_CACHE_FORMAT}", f"# corpus {digest}"]
        rows += [f"{w}\t{n}" for w, n in sorted(counts.items())]
        cache.write_text("\n".join(rows) + "\n", encoding="utf-8")
    except OSError:
        pass            # a read-only cache dir costs speed, not findings
    _VOWEL_LEXICON = counts
    return counts


def _completes_as_numeral(tok):
    """Would `tok` be a Roman numeral if its `l`/`i` tail were capital `I`s?

    The ownership test between ALLCAPS and VOWEL, and the reason it is a
    function rather than an inline regex: both rules ask it, and they have to
    get the same answer or a token falls through both.
    """
    m = ALLCAPS_RE.fullmatch(tok)
    if not m:
        return False
    return bool(ROMAN_FULL.match(m.group(1) + "I" * len(m.group(2))))


def _capital_kind(tok):
    """Which confusion a mid-word capital is likelier to be."""
    inner = re.findall(r"(?<=[A-Za-z'])[A-Z]", tok)
    if len(inner) > 1:
        # `JaGaDa`, `TiVaRa`: alternating caps are usually a transliteration
        # convention the article states. `TTmQr` lands here too, so this is a
        # look-at-it verdict rather than a skip.
        return "convention?"
    m = re.search(r"[a-z]([A-Z][a-z]*)", tok)
    tail = m.group(1) if m else ""
    # A hyphen read away leaves a whole word standing after the capital; a
    # misread diacritic leaves a letter or two.
    return "hyphen?" if len(tail) >= 4 else "diacritic?"


def scan_text(text, lexicon=None):
    """Yield (label, lineno, token, detail, context) for one file's text.

    `lexicon` is VOWEL's attestation oracle, `corpus_lexicon()` by default.
    Pass a mapping to ask the question against something else -- `{}` is a
    corpus that attests nothing, under which VOWEL reports nothing at all.
    """
    for lineno, raw in enumerate(text.split("\n"), 1):
        line = _strip_comments(raw)
        if not line.strip() or line_settled(raw):
            continue
        settled = _glyph_ok(raw)

        def emit(label, m, detail):
            tok = m.group(0)
            if tok in settled or label in settled:
                return None
            return (label, lineno, tok, detail, _ctx(line, m))

        # --- CAPITAL: a capital letter after a lowercase one -------------
        # The trailing run is `*`, not `+`: `AlT` and `yT` put the capital
        # last, and they are this file's commonest finding by a wide margin.
        for m in re.finditer(r"\b[A-Za-z]*[a-z][A-Z][A-Za-z']*\b", line):
            tok = m.group(0)
            if CAPITAL_STOP.search(tok) or tok in settled:
                continue
            got = emit("CAPITAL", m, _capital_kind(tok))
            if got:
                yield got

        # --- VOWEL: a marked vowel read as a capital ---------------------
        # Four gates, and the last is the one that makes the label mean
        # something. Shape, then the Roman-numeral stop, then CAPITAL's own
        # shape excluded -- `XIanFeng` is a lowercase letter followed by a
        # capital and so already that rule's finding, and #413 asks for the
        # overlap to be cut here rather than there, where the cut would move
        # the `glyphs` row for most of the corpus. Then the corpus has to
        # print a reading, which is what separates this tier from the one
        # that needs a page read for every hit.
        for m in re.finditer(VOWEL_RE, line):
            tok = m.group(0)
            if tok in settled or VOWEL_STOP.match(tok):
                continue
            # ALLCAPS' token, not this one. `VIll` is `VIII` -- a numeral
            # whose every `I` was read as `l` -- and it reaches here because
            # the bare-tail refusal in VOWEL_RE only looks at a tail one
            # character long. Substituting in the second slot would propose
            # `Vall` or `Voll` for a plate number.
            #
            # Today this cuts nothing: no VOWEL finding in the corpus has
            # this shape, because the attestation gate happens to reject
            # every one of them. That is the lexicon's doing and not the
            # rule's, so the cut is made here where it is deterministic --
            # the alternative is two rows counting one token the first time
            # somebody prints `Vill` twenty times (#413).
            if _completes_as_numeral(tok):
                continue
            if re.search(r"[a-z][A-Z]", tok):
                continue
            cands = vowel_candidates(
                tok, corpus_lexicon() if lexicon is None else lexicon)
            # The two labels partition this shape and nothing falls between:
            # a hit the corpus attests a reading for is VOWEL's, a hit it does
            # not is OPAQUE's. Written as one branch rather than two rules so
            # that the partition is structural -- two rules asking the same
            # question separately would drift, and a token answering neither
            # would be reported by nothing, which is the state #413 found the
            # corpus in. OPAQUE is outside `DEFAULT_LABELS`, so an ordinary
            # run filters it out again; it costs no extra lexicon work,
            # because VOWEL has already paid for the answer.
            if cands:
                best = sorted(cands.items(), key=lambda kv: (-kv[1], kv[0]))
                got = emit("VOWEL", m,
                           " ".join(f"{c}:{n}" for c, n in best[:3]))
            elif all(c in LOOKALIKE for c in tok):
                # NUMERIC's token, and NUMERIC has the better answer. `OOg`
                # in `AE Pals 4 OOg` is `4.00g` with the decimal point lost,
                # and a label whose whole claim is "nobody can read this
                # without the page" is simply false about a token another
                # rule has already read. The overlap is cut here, on the new
                # side, as #413 asks.
                #
                # This is a shape cut that coincides with NUMERIC's domain,
                # not a general de-duplication: it is every token built only
                # from digit-lookalike letters, which is NUMERIC's shape by
                # construction. Measured over `jons/`, it removes exactly one
                # finding -- `OOg` -- and leaves `OOh`, `IIci` and `NIll`,
                # none of which is all-lookalike.
                continue
            else:
                # No reading is offered, and that is the finding. The sample
                # read says this shape is damage essentially always and a
                # marked vowel only about three fifths of the time, so a
                # proposed substitution would be wrong often enough to be
                # worse than silence. See the label's entry above.
                got = emit("OPAQUE", m, "needs-page")
            if got:
                yield got

        # --- ALLCAPS: a capital at the end of an all-capital token ------
        # Two gates and they are the same gate asked twice: three or more
        # capitals, or else the token completes as a Roman numeral. Below
        # three capitals and not a numeral is the band that is mostly a
        # digit -- a postcode, an AH date, a catalogue number -- and those
        # are DIGIT's, NUMERIC's and RUN's findings, not this label's.
        for m in re.finditer(ALLCAPS_RE, line):
            caps, tail = m.group(1), m.group(2)
            numeral = caps + "I" * len(tail)
            roman = bool(ROMAN_FULL.match(numeral))
            if len(caps) < 3 and not roman:
                continue
            # Which capital the tail was is the one thing the shape cannot
            # say. In a numeral it is `I`; in a word it is as often `L`.
            detail = (f"numeral? {numeral}" if roman
                      else f"final? {numeral}|{caps + 'L' * len(tail)}")
            got = emit("ALLCAPS", m, detail)
            if got:
                yield got

        # --- ELISION: a French `l'` read as a capital `I` ----------------
        # Two gates in `ELISION_RE` and the third here, for the reason given
        # above it: the elided word has to start with a capital, and that is
        # what keeps `I've` and `I'timad` out, but no character class in
        # Python's `re` says "uppercase" without naming an alphabet. The
        # detail is the reading, which for this label is the substitution
        # itself -- the only one of the labels here that can be written down
        # without asking anything outside the token.
        for m in re.finditer(ELISION_RE, line):
            if not m.group(1)[0].isupper():
                continue
            got = emit("ELISION", m, "l'" + m.group(1))
            if got:
                yield got

        # --- DIGIT: a digit where only a letter belongs ------------------
        # Three constraints, each paid for by a measurement over `jons/`:
        #
        # - the digit must be *interior*, letters on both sides. A leading or
        #   trailing digit is overwhelmingly real here -- `6DD` and `0X14` in
        #   a postcode, `B578` and `BH126` in a catalogue, `8g`, `2nd`.
        #   ONS_168's `4ydin` (for `Aydın`) is the price of that cut, and it
        #   is worth paying: relaxing it floods the countermark tables.
        # - at least two *lowercase* letters must follow it. This is what
        #   separates a word from a catalogue label: `K6ln` and `t5wn` keep
        #   their tail, `B2a`, `A5a`, `BH126A` and `H2O` lose theirs.
        # - exactly one digit. Allowing a run adds 24 hits across 9 more
        #   files and they are all WELD's job, not this one -- `A19and`,
        #   `I984pp`, `PMC579var`, `Diam24mmWt`.
        #
        # What is left is 139 findings in 43 files with almost nothing false
        # in it; the shape is narrow enough that the digit itself is the
        # evidence.
        for m in re.finditer(r"\b[A-Za-z]+(?<![0-9])([0-9])(?![0-9])[a-z]{2,}[A-Za-z']*\b", line):
            got = emit("DIGIT", m, f"{m.group(1)} -> {LETTER_OF[m.group(1)]} ?")
            if got:
                yield got

        # --- NUMERIC: letters where only digits belong -------------------
        for m in re.finditer(r"(?<![\w'\\])[0-9A-Za-z]{2,6}(?![\w'])", line):
            tok = m.group(0)
            letters = [c for c in tok if c.isalpha()]
            if not letters or any(c not in LOOKALIKE for c in letters):
                continue
            if re.fullmatch(r"\d+s", tok):
                continue                     # a decade: `1980s`, `630s`
            if re.fullmatch(r"[A-Z]\d{1,2}[a-z]?", tok):
                continue                     # a catalogue label: `B2`, `A5a`
            if re.fullmatch(r"\d+g", tok):
                # A gram weight, which this corpus writes unspaced as a matter
                # of course -- the same reason WELD keeps units out of its word
                # list. The token regex breaks `9.45g` at the decimal point, so
                # the weight arrives here as `45g`: digits plus a lookalike,
                # which the mixed branch below would emit as `459`.
                #
                # This shape was 3,508 of the class's 4,986 findings across 125
                # files and not one was a letter standing in for a digit: 2,674
                # sat directly after a decimal point, and nearly all the rest
                # were the same weights in files that dropped the point (`5 83g`)
                # or integer grams (`weigh about 10g`). The only non-weight was
                # ONS_121's Russian title `617/1220 g.`, where `g.` abbreviates
                # *god*, a year -- still not a digit.
                #
                # `g` is already in NUMERIC_STOP, but that list is consulted
                # only on the all-letters branch, which a token carrying digits
                # never reaches. The cut stays on the exact shape rather than
                # going into the stop list for the mixed branch, because a
                # stop-listed letter *inside* a digit run is usually the real
                # thing -- `I955`, `S9S`, `lB93`, `ll38` -- and an interior `g`
                # is too: all five of those (`4g2`, `0g2`, `9g21`, `7g11`, `g6`)
                # are defects and still fire.
                continue
            decoded = "".join(DIGIT_OF.get(c, c) for c in tok)
            if any(c.isdigit() for c in tok):
                # mixed digits and lookalikes: high precision, no slot test
                got = emit("NUMERIC", m, f"-> {decoded}")
                if got:
                    yield got
                continue
            if tok in NUMERIC_STOP or tok.lower() in NUMERIC_STOP:
                continue
            before, after = line[max(0, m.start() - 8):m.start()], line[m.end():m.end() + 8]
            if not (re.search(r"\d[\s\-/.(]*$", before) or re.match(r"[\s\-/.)]*\d", after)):
                continue                     # not in a numeric slot
            detail = f"-> {decoded}"
            # A range whose right side is shorter than its left, with the
            # candidate directly after it, reconstructs exactly: the
            # `1010-1 Oil` shape, and the strongest evidence available
            # without opening the page.
            rng = re.search(r"(\d+)-(\d+)\s*$", before)
            if rng and len(rng.group(2)) < len(rng.group(1)):
                joined = rng.group(2) + decoded
                if len(joined) == len(rng.group(1)):
                    detail = f"-> {rng.group(1)}-{joined} (range completes)"
            got = emit("NUMERIC", m, detail)
            if got:
                yield got

        # --- RUN: a range dash the OCR dropped ---------------------------
        if not RUN_CONTEXT.search(line):
            for m in re.finditer(r"(?<![\d.\-/])\d{6,8}(?![\d\-/])", line):
                splits = _plausible_split(m.group(0))
                if splits:
                    got = emit("RUN", m, " | ".join(splits[:3]))
                    if got:
                        yield got

        # --- WELD: a number and a word with the space gone ---------------
        for m in re.finditer(r"\b(?:([A-Za-z]{1,4})(\d{2,4})|(\d{1,4})([A-Za-z]{1,4}))\b", line):
            pre, post = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
            if not WELD_WORDS.match(pre):
                continue
            if re.fullmatch(r"\d+(?:st|nd|rd|th)", m.group(0)):
                continue
            got = emit("WELD", m, f"-> {pre} {post}" if m.group(1) else f"-> {post} {pre}")
            if got:
                yield got

        # --- PAREN: a bracket standing in for a letter -------------------
        for m in re.finditer(r"\b[A-Za-z]+[()][A-Za-z]+\b", line):
            tok = m.group(0)
            if tok.count("(") == tok.count(")"):
                continue                     # a real parenthesis: `mint(s)`
            span = line[max(0, m.start() - 30):m.end() + 30]
            if span.count("(") == span.count(")"):
                continue                     # the line closes it: `Shan(TiVaRa)ma`
            got = emit("PAREN", m, "bracket for a letter?")
            if got:
                yield got

        # A token that closes nothing and a line that opens something: the
        # bracket came through as a letter. `(1920 - 1950J` is `(1920 - 1950)`.
        if line.count("(") > line.count(")"):
            for m in re.finditer(r"\b\d{2,4}[A-Za-z]\b", line):
                # only the shapes that actually resemble a bracket: `S` for a
                # digit is a NUMERIC finding, not this one
                if m.group(0)[-1] in "JjlI":
                    got = emit("PAREN", m, f"-> {m.group(0)[:-1]})  (unclosed `(` on line)")
                    if got:
                        yield got


# --- PUNCT ---------------------------------------------------------------

# The odd characters, minus `(` and `)` which PAREN owns. A kramdown escape in
# front of one (`Khari\]ite`) is part of the token, as it is in `traces.tsv`.
ODD_CLASS = r"/|^§~\[\]{}<>\\"
ODD_TOKEN = re.compile(
    r"(?<![A-Za-z’'\\])([A-Za-z’']{1,24})(\\?[" + ODD_CLASS + r"])"
    r"([A-Za-z’']{1,24})(?![A-Za-z’'])")
HTML_TAG = re.compile(r"</?[a-zA-Z][^<>]*>")

# A token whose odd character is printed. `tel/fax` is how this corpus heads a
# dealer's two numbers, in four spellings across a dozen files, and the join
# test likes it because `telefax` is a word. The contact line it sits on is not
# skipped wholesale -- `albumf§sonic net` for `album@sonic.net` is on exactly
# such a line -- so the stop is on the token, not the context.
#
# The other two are measured over the corpus: the slashed plural `coin/s`,
# `word/s`, `mint/s` -- this corpus's other way of writing the `coin(s)` that
# PAREN's own balance guard already clears -- and the slashed compass run
# `top/right/bottom/left` in ONS_223's die-axis notation. Both are a slash
# between two whole words, and both have a reading only because `coins` and
# `topright` happen to spellcheck. A general "both sides are words" veto was
# tried and rejected: cspell ignores tokens under four letters, so it passes
# `Gha` and `na` and would have vetoed `Gha/na` -> `Ghazna` along with these.
PUNCT_STOP = re.compile(
    r"^(?:(?:tel|fax|phone)[/|](?:tel|fax|no)|[a-z]{3,}[/|]s|"
    r"(?:top|bottom|left|right)[/|](?:top|bottom|left|right))$", re.I)

# Bracket pairs. A bracket with its mate nearby is printed: this corpus marks a
# damaged legend's restored letters that way -- `son of Arta[sa]`, `Vima
# Tak[to]`, `*[Chatra]pasa-*` -- and the token only ever holds one half of the
# pair, so the balance has to be read off the line. 22 findings across 3 files
# before the guard, every one of them a restoration. The two spans mirror
# PAREN's, which settles `mint(s)` and `Shan(TiVaRa)ma` the same way.
BRACKET_MATE = {"[": "]", "]": "[", "{": "}", "}": "{", "<": ">", ">": "<"}

# cspell caps one input at 10,000 reported problems and truncates the rest
# *silently*: 106,001 candidate readings came back with 8,979 unknowns instead
# of the true 79,346, which would have passed 70,000 non-words as spelled
# correctly and buried every real finding. Stay well under the cap.
CSPELL_CHUNK = 9000


def _cspell_unknown(words):
    """The subset of `words` cspell does not know, lowercased.

    Lowercased because cspell splits a candidate at an interior capital and
    reports the half it does not know rather than the whole: `Gha^I`'s reading
    `GhazI` comes back as `Ghaz`. Comparing in lower case keeps the verdict on
    the candidate the caller asked about.
    """
    unknown = set()
    words = sorted(words)
    for i in range(0, len(words), CSPELL_CHUNK):
        try:
            out = subprocess.run(
                ["cspell", "--config", os.path.join(REPO, "cspell.config.yaml"),
                 "--no-progress", "--no-summary", "--words-only", "--unique",
                 "stdin"],
                input="\n".join(words[i:i + CSPELL_CHUNK]),
                capture_output=True, text=True, cwd=REPO).stdout
        except FileNotFoundError:
            sys.exit("cspell is not on PATH (needed for PUNCT; --skip PUNCT to go without)")
        unknown.update(w.lower() for w in out.split())
    return unknown


def punct_candidates(text):
    """(lineno, raw token, readings) for every interior odd character.

    `readings` is every letter in the odd character's slot plus the slot
    closed up, which is the whole hypothesis space for one lost letter.
    """
    out = []
    for lineno, raw in enumerate(text.split("\n"), 1):
        line = HTML_TAG.sub(" ", _strip_comments(raw))
        # Tags go because `<sup>` and `</sup>` are our own markup and every
        # one of them read as an angle bracket between two letters -- `EI<sup`
        # was five findings in ONS_171 alone. Pipe-table rows go because a
        # catalogue cell is mostly hijri/AD date pairs (`401/1010`), where a
        # slash is notation rather than a letter; a mistake there lands in
        # `detect-missing-tables`' lap rather than nobody's.
        if not line.strip() or line.lstrip().startswith(("|", "![")) \
                or line_settled(raw):
            continue
        settled = _glyph_ok(raw)
        for m in ODD_TOKEN.finditer(line):
            tok, left, right = m.group(0), m.group(1), m.group(3)
            if len(tok) < 5 or tok in settled or "PUNCT" in settled:
                continue
            if PUNCT_STOP.match(tok):
                continue
            odd = m.group(2)[-1]
            if odd in BRACKET_MATE:
                span = line[max(0, m.start() - 30):m.end() + 30]
                if span.count(odd) == span.count(BRACKET_MATE[odd]):
                    continue
            readings = [left + c + right for c in "abcdefghijklmnopqrstuvwxyz"]
            readings.append(left + right)
            out.append((lineno, tok, readings, _ctx(line, m)))
    return out


def scan_punct(text, unknown, limit=3):
    """Odd characters whose slot a small number of real words can fill.

    `unknown` is what cspell did not know, gathered for every file at once.
    `limit` is the confidence: above it the readings are a thesaurus rather
    than a correction, and the odd character is almost always printed.
    """
    for lineno, tok, readings, ctx in punct_candidates(text):
        good = sorted({r for r in readings if r.lower() not in unknown})
        if not good or len(good) > limit:
            continue
        yield ("PUNCT", lineno, tok, "-> " + " | ".join(good), ctx)


def _skeleton(word):
    """The word with every diacritic stripped, lowercased."""
    d = unicodedata.normalize("NFD", word)
    return "".join(c for c in d if not unicodedata.combining(c)).lower()


def scan_variants(text):
    """One name spelled two ways in one file, differing in its diacritics.

    This is the screen for the other half of the diacritic problem. CAPITAL
    catches a mark the OCR read as a *letter* (`MansQr`); this catches a mark
    it read as a *different mark*, or dropped -- `Nizamshahï` 26 times beside
    `Nizāmshāhī` twice, `Burhanpür` beside `Burhānpūr`. Neither form is a
    cspell unknown once the dictionaries carry both, so nothing else sees it.

    **The pair says only that the file disagrees with itself, never which form
    is right.** Two conventions in one issue can be genuine: ONS_164 prints
    macrons in a succession table that was typeset separately and the typed
    prose around it does not, and "normalising" that to match was the wrong
    fix. So this reports the forms side by side for one render, which is also
    why it anchors a row at each form rather than at every occurrence.
    """
    body = ATTR_LINE_RE.sub("", re.sub(r"<!--.*?-->", "", text, flags=re.S))
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    for lineno, raw in enumerate(body.split("\n"), 1):
        for m in re.finditer(r"[^\W\d_][\w'’]{3,}", raw, re.UNICODE):
            w = m.group(0)
            groups[_skeleton(w)][w].append((lineno, m))

    for forms in groups.values():
        if len(forms) < 2:
            continue
        # a pure case difference is not this defect
        if len({f.lower() for f in forms}) < 2:
            continue
        # at least one form must actually carry a diacritic
        if not any(unicodedata.normalize("NFD", f) != f for f in forms):
            continue
        tally = ", ".join(f"{f} x{len(v)}" for f, v in
                          sorted(forms.items(), key=lambda kv: -len(kv[1])))
        raw_lines = text.split("\n")
        for form, occs in forms.items():
            lineno, m = occs[0]
            settled = _glyph_ok(raw_lines[lineno - 1]) if lineno <= len(raw_lines) else set()
            if form in settled or "VARIANT" in settled:
                continue
            yield ("VARIANT", lineno, form, tally,
                   _ctx(body.split("\n")[lineno - 1], m))


def _ctx(line, m):
    s = line[max(0, m.start() - 42):m.end() + 42]
    return re.sub(r"\s+", " ", s).strip()


def _resolve(arg):
    if os.path.sep in arg or arg.endswith(".md"):
        return arg
    return os.path.join(REPO, "jons", arg + ".md")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["scan", "rows"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--only", action="append", default=None, choices=LABELS,
                    help="report only these labels (VARIANT is only ever reported "
                         "when asked for by name)")
    ap.add_argument("--skip", action="append", default=[], choices=LABELS,
                    help="suppress these labels")
    ap.add_argument("--quiet", action="store_true", help="per-file counts only")
    args = ap.parse_args()

    paths = []
    for a in args.files:
        paths.extend(sorted(glob.glob(a)) if any(c in a for c in "*?[") else [_resolve(a)])

    want_all = set(args.only or [l for l in DEFAULT_LABELS if l not in args.skip])
    texts = {}
    for path in paths:
        try:
            texts[path] = open(path, encoding="utf-8").read()
        except OSError as e:
            print(f"{path}: {e}", file=sys.stderr)

    # One cspell call for the whole run, not one per file. A corpus-wide scan
    # asks about ~106,000 readings; at a subprocess apiece that is minutes of
    # process startup, and the answers do not depend on which file asked.
    unknown = set()
    if "PUNCT" in want_all - set(args.skip):
        readings = set()
        for text in texts.values():
            for _, _, rs, _ in punct_candidates(text):
                readings.update(rs)
        unknown = _cspell_unknown(readings)

    total, found_any, stale_any = {}, 0, 0
    for path in paths:
        if path not in texts:
            continue
        text = texts[path]
        stem = os.path.splitext(os.path.basename(path))[0]
        want = args.only or [l for l in DEFAULT_LABELS if l not in args.skip]
        gen = scan_text(text) if set(want) - {"VARIANT", "PUNCT"} else iter(())
        found = [f for f in gen if f[0] in want and f[0] not in args.skip]
        if "PUNCT" in want:
            found += list(scan_punct(text, unknown))
        if "VARIANT" in want:
            found += [f for f in scan_variants(text) if f[0] not in args.skip]
        found.sort(key=lambda f: (f[1], f[0]))

        # Classes already settled in `docs/exceptions.tsv`. A per-site
        # `glyph-ok` is preferred wherever it can be written and is read
        # above; a row here is for the verdict a marker cannot hold --
        # ONS_164's succession tables are typeset with macrons the prose
        # around them does not use, and a comment inside a pipe table row
        # would add a column to it (#290). The count is not reduced: the
        # exceptions are reported beside it.
        excepted, stale = [], []
        if exceptions_tsv is not None:
            keep = []
            for screen in sorted({EXCEPT_SCREEN.get(f[0], EXCEPT_DEFAULT)
                                  for f in found}):
                group = [f for f in found
                         if EXCEPT_SCREEN.get(f[0], EXCEPT_DEFAULT) == screen]
                out, exc, st = exceptions_tsv.settle(
                    group, lambda f: f[2], screen, stem)
                keep.extend(out)
                excepted.extend(exc)
                stale.extend(st)
            found = sorted(keep, key=lambda f: (f[1], f[0]))

        words = len(re.findall(r"\b\w+\b", text)) or 1
        counts = {}
        for label, lineno, tok, detail, ctx in found:
            counts[label] = counts.get(label, 0) + 1
            total[label] = total.get(label, 0) + 1
            if args.cmd == "rows":
                print(f"{stem}\tline {lineno} {tok}\t{ctx}")
            elif not args.quiet:
                print(f"{stem}:{lineno}  {label:7s} {tok:22s} {detail:34s} ...{ctx}...")
        found_any += len(found)
        # Printed in every mode: a row matching nothing is an exception
        # granted to text that is no longer there.
        if args.cmd == "rows" and excepted:
            print(f"# excepted {len(excepted)} {stem}")
        if stale and exceptions_tsv is not None:
            exceptions_tsv.report_stale(stale)
            stale_any += len(stale)
        # In every mode, and on stderr, so it stays out of the worklist
        # `survey.py` counts and no `screens.tsv` number moves. Reported and
        # never removed: a verdict that cost a page read, naming a token that
        # has moved to a neighbouring line, is recoverable information (#446).
        for lineno, arg in stale_markers(text):
            print(f"  STALE   marker  {stem}:{lineno} names {arg!r}, which "
                  f"its line does not contain", file=sys.stderr)
        if args.cmd == "scan" and (len(paths) > 1 or args.quiet):
            summary = " ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "clean"
            print(f"{stem}: {summary}"
                  + (exceptions_tsv.summary(excepted) if exceptions_tsv else "")
                  + f"   ({1000.0 * len(found) / words:.2f} per 1000 words)")

    if args.cmd == "scan" and len(paths) > 1:
        print("\nTOTAL " + " ".join(f"{k} {v}" for k, v in sorted(total.items())))
    return 1 if found_any or stale_any else 0


if __name__ == "__main__":
    sys.exit(main())
