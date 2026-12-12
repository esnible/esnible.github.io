# The matcher, and the repairs that are refused

<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a suffixed verdict, a `fix` that reported a finding and did not write it, or a fuzzy match you want to check.

## Matching the two OCR layers

The PDF text layer and the Markdown were OCR'd separately and disagree --
`ORIEOTAL` against `ORIENTAL` -- so a head is matched fuzzily. Three rules keep
that from turning into coincidence:

- **Two anchors only.** A head either starts its Markdown line or was appended
  to the end of one. A match floating in the middle of a paragraph is a
  coincidence. Allowing the middle is what let `B I B L I O G R A P H Y` match
  the words `Bibliography of hoards` inside a numbered reference.
- **Locality.** The matched pieces must sit together, within about 1.4x the
  head's length. Summing scattered blocks lets a long paragraph "contain" any
  short head.
- **Document order.** Both files run in the same order, so a match at or after
  the previous head's row wins ties. Without this the bibliography subhead
  `Historical` on page 11 matches `## Historical Summary` back on page 1 with a
  perfect score, and the real head goes unreported.

A `start` match must also account for most of its line. That is what stops the
heading `# NOTE` from matching the body line `Note: Up to twenty small marks
may occur...`.

## Splits that are refused

A `FOLDED` fix cuts a Markdown line in two. Three kinds of cut are always
wrong, and each was found by sweeping `fix` across the corpus and auditing the
result:

| Suffix | Refused because |
|:--- |:--- |
| `-MIDWORD` | the cut lands inside a word. It turned `# ORIENTAL NUMISMATIC SOCIETY INFORMATION SHEET` into `# ORIEN` plus `## TAL NUMISMATIC SOCIETY INFORMATION SHEET`. |
| `-EMPH` | the cut lands inside a `**...**` or `*...*` run, so the opening marker is left dangling on the head and the closing one is orphaned inside the heading: `## Bibliography**`, `## References***`, `Secretary General**:  Paul Stevens`. |
| `-LOWER` | the head starts lower-case and was cut out of running prose, so it is a sentence tail, not a head: `(see` / `appendix).`, `I have now developed a` / `classific-`, `to an accuracy of 0 02 of a` / `millimeter`. |

`-EMPH` is not a case `-MIDWORD` can see. The cut *is* at a word boundary; it
just happens to be a word boundary inside an emphasis run, which is where a
bold run-in label puts one. The masthead is the shape that produces it most
reliably -- every file with a `Secretary General**:` line has one -- and a
catalogue that sets a bold mint line above each table produces dozens
(`ONS_247`). The predicate is `shared/emphasis.py`'s `open_at`, which is also
what settles the mirror defect in `restore-italics` (#226): one asks whether a
run is open at a fold point, the other whether one is open at a span's start.

Refusing the cut loses little. The operator reads the report and moves the
marker by hand, which is what a suffixed verdict is for. Moving the cut
outward to the nearest marker boundary would recover the finding
automatically, but it changes which words land in the heading, so it wants a
reader either way.

## Un-markings that are refused

`OVERSET` does the opposite of a split: it takes a marker *off* a line the
scan does not set apart. `MARKER_RE` is `^(#{1,6}\s+|\*\*|__)`, so a fully
bold line counts as a marked head -- and the repair used to remove only what
the pattern matched, orphaning the closing half:

```
**Soho Mint - Copper, Pattern Half Pie - 1809**   ->   Soho Mint ... 1809**
```

That is the defect #279 reported from ONS_171 and #324 measured. `unmark()`
now takes both halves off a line that *is* the bold span, and `***Text***`
keeps its italic half as `*Text*`.

A line that merely **starts** with a bold run-in label and continues in prose
is a different thing and gets `OVERSET-EMPH` -- reported, never applied:

```
**Secretary General**:  Paul Stevens, pjes3288@hotmail.com
```

Under no reading is that a marked heading, and un-marking it would delete an
emphasis the page sets. Every masthead in the corpus has one, which is why
this verdict is common rather than exotic.

`-LOWER` has one deliberate exception: a **by-line** cut from a title, such as
`# THE COINAGE OF COOCH BEHAR` / `by N.G. Rhodes`. What is left behind there is
a heading rather than a sentence, so the cut is right. The exception requires
the remainder to be both marked *and* at most `TITLE_LEN` (60) characters --
a paragraph that has picked up a stray `#` is still a paragraph, and letting
the marker alone vouch for it is exactly what cut `millimeter` loose.
