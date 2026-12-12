<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** any batch `fix` or `apply`, before you trust its result.

# Three defects that rehearsal found, and `fixable` would not have

`fixable` lists the *sites*. It says nothing about whether the cut at each one
comes out right, and all three of these were invisible until `fix` was run and
the result measured. **Rehearse before trusting a batch:**

```console
$ mkdir -p /tmp/t/jons && cp jons/ONS_183.md /tmp/t/jons/ && cd /tmp/t
$ .../detect_section_heads.py fix ONS_183
  wrote jons/ONS_183.md (11 line(s) changed)      # the copy, not the corpus
$ diff ~/.../jons/ONS_183.md jons/ONS_183.md
```

That `wrote` line used to name a path under the repo however you invoked it:
this screen was one of three that rebuilt the Markdown path from `__file__`, so
a `fix` rehearsed on a copy wrote `jons/` instead (#279, now fixed -- see
`.claude/skills/shared/mdpath.py` for the rule, and the census of all nine
scripts that write a `jons/` file -- #279 counted five).
`--all` is read against the current directory too, which is what makes a
whole-corpus rehearsal possible at all.

**1. An article head in a run crashed `apply`.** `***Introduction.***` --
a head in its own emphasis run with the sentence's stop inside the delimiters
-- was classified `GLUED-RUNHEAD`, because `CLOSE_EMPH_RE` did not admit a
`.` before the closing delimiter and so read the run as "opens with the head
and carries on". `apply` then stripped the delimiters and re-matched with
`head_matches`, which does not know the article heads at all, while
`article_head_matches` only admits a head that *is* a complete emphasis run
and so could never match text with its delimiters removed. `[0]` on the empty
list raised `IndexError`.

That hit **nearly every `GLUED-RUNHEAD` finding in the corpus**, and
`apply` builds the whole file before `main` writes it -- so one crash discarded
a whole file's worth of good repairs with it, and a multi-file run died at the
first affected file. Fixed in three places: `CLOSE_EMPH_RE` admits `[.:]`, so
these classify as `GLUED-END`/`GLUED-RUNIN`/`-OPEN` and never reach that
branch; `apply` tries both matchers, with the delimiters put back for the
second; and a finding it still cannot place is refused and re-screened rather
than fatal, the way an unmatchable run already was.

**2. The cut stranded the head's own closing delimiter.** `**Abstract.** This
article offers...` cut to `## Abstract` over a body opening `.** This article
offers...`. The delimiter-stripping beside it had always been there -- its
comment names this exact rendering failure -- but it tested
`body.startswith(delim)` and the stop sits in between. Same `[.:]` admission.

**3. `prose_after` was ASCII-only, in a half-non-Latin corpus.**
`re.sub(r"[^A-Za-z0-9]", "", after)` stripped Georgian, Cyrillic, Arabic and
Chinese along with the punctuation, so a non-Latin continuation read as
"nothing but markup follows the head" -- which is `GLUED-END`, and `GLUED-END`
sweeps what follows into the heading. ONS_228's `**References** 1 Even the
Odishi principality...` produced a heading with a whole Georgian bibliography
entry inside it. `prose_of()` counts `str.isalnum()` instead, and changes
exactly one verdict corpus-wide: that site, to the correct `GLUED-BOTH`.

Measured after all three: **a 23-file rehearsal with no problems at all** --
no text lost, no unbalanced emphasis, no over-long heading. Before them the
same files produced broken headings, and most of those were not pre-existing:
blanking the inline comments moved findings from `GLUED-BOTH` to the correct
`GLUED-END`, and defect 2 lived in that branch.

One cosmetic residue is left and is not damage: `**Bibliography**: ...` cuts to
`## Bibliography` over a body opening `: `. The colon is outside the head's
delimiters, so it stays with the body.
