# The stops dropped from authors' initials

Open this when `detect_bare_initials.py scan <STEM>` reports findings.

A scan whose text layer lost its sentence-ending periods lost the stops inside
authors' initials with them. It is the same damage as
[`dropped-punctuation.md`](dropped-punctuation.md) describes, one shape away,
and it has its own screen because no other screen in the toolchain can match
it:

* the dropped-period screen keys on `[a-z]{3,}` before a capitalised opener,
  and a lone initial has no three lowercase letters to offer it;
* cspell has no opinion about a one-letter token;
* the punctuation comparator aligns word tokens between two encodings and
  compares the marks they end on. It reports an initial that stands alone in
  *both* readings, and goes blind exactly where the page sets the initials
  closed up — then one encoding has a single token where ours has two, the
  alignment never pairs them, and no comparison happens at all.

That last blind spot is the same one the comparator has for a mark *inside* a
number: its alignment is its screen, so anything that changes the token count
is invisible to it.

## The three shapes

| kind | shape | reads as | should read |
|---|---|---|---|
| `SURNAME` | two bare initials, then a surname | `Y T Nercessian` | `Y.T. Nercessian` |
| `REVERSED` | a surname, then one bare initial | `Gopal, S` | `Gopal, S.` |
| `COMPOUND` | a hyphenated initial | `J -Ch Hinrichs` | `J.-Ch. Hinrichs` |

`SURNAME` is the near-clean shape. `REVERSED` is the common one and the noisier
one, because a comma followed by a capital is an ordinary thing for English
prose to do. The screen already rejects the classes that are decidable from
the characters after the capital — a street or box address (`Singh, C-34`), a
volume or page reference (`Chardin, X, p. 70`), a hyphenated word
(`E-mail`), a sentence connective before the comma (`Thus, A`), and the
pronoun `I` followed by a lowercase verb (`However, I could find only`), which
is the largest single false class in the shape. What survives still wants the
context line read: the screen prints one, and `rows` carries it for
`crop_sheets.py`.

What follows a *real* bare initial, and so may never be filtered out, is a
year, a title, a quotation mark or another initial: `Alram, M (1987)`,
`Cunningham, A 1967 *Coins of*`, `Gopal, S "Outlines"`, `Bingley, A H.`

## The corpus settles most of it without a render

These are names that recur across issues, so the dotted form is generally
printed somewhere else in the corpus. The screen builds an index of every
dotted form it can find and reports the twin beside each hit:

```
SURNAME  md line 136: 'S L Goron'   -> corpus prints 'S. L. Goron'
REVERSED md line 142: 'Radhakrishnan, P'
```

The first settles from the Markdown. The second does not, and goes to a crop
sheet. `rows` labels them `twinned` and `needs-render` so a pass can take the
settled ones off the sheet before it builds one.

Building that index means reading every Markdown file in the corpus on each
run, so this screen costs about a second rather than the milliseconds the
other Markdown-only screens cost. It still opens no PDF.

**Four cautions, and the first is the one that gets forgotten.**

1. **The twin is evidence about the name, not licence to normalise spacing.**
   This corpus sets both `E.H. Johnston` and `A. P. Phayre`. Restore the
   stops; take the spacing from the page.
2. **The page is still the authority.** Some journals set initials bare on
   purpose, and the screen's verdict only sizes that prior — see below.
3. **Don't double-place with `punct_candidates.py`.** Its rows overlap the
   `REVERSED` shape, and its `--apply` is a run-once pass on a file. Check
   [`dropped-punctuation.md`](dropped-punctuation.md) for whether it has
   already run before writing anything here.
4. **A surname is not always a surname.** The `SURNAME` shape also fires on
   `P O Box`, which is the same dropped stop in an address rather than in a
   name, and on a dealer's trading style. Both are findings; neither is an
   author.

## Reading the verdict

The count alone cannot tell damage from house style, because a journal that
sets initials bare sets them bare throughout. So the verdict is the file's
**bare share** — bare initials against dotted ones in the same file:

```
<STEM>: DAMAGE  47 finding(s), 78% of this file's initials are bare, 31 with a twin
<STEM>: SPOTS    3 finding(s),  9% of this file's initials are bare,  2 with a twin
```

A file that prints both forms at once is a file that lost some. A file whose
share sits near the top of the range *and* whose dotted count is near zero is
a file that may never have printed them. The measured spread across this
corpus, and how it lines up with the dropped-period screen's own verdict, is
in the `initials` row of `docs/screens.tsv`; read it there rather than from
a figure written down here, which would go stale the first time anyone works
a file.

`DAMAGE` is also reached on count alone, whatever the share, because a long
issue that prints its initials correctly in most sections and lost them in one
bibliography carries a share under the cut while holding dozens of real
findings. The dropped-period screen keeps the same escape for the same
reason.

**A low share is a reason to read the findings, not to skip the file.** A file
the dropped-period screen rates as having lost its punctuation only in spots
can still hold a publications section that is plainly damaged throughout —
the section is where the initials are, and a file-level rate averages it away.
