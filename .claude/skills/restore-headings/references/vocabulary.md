<!-- Moved out of SKILL.md so a pass pays for it only when the finding that needs it appears. Nothing here is deleted: it is the argument behind a verdict, the thresholds, and the files that forced them. -->

**Reached from** a `detect_section_heads.py` false positive, or any proposal to widen or narrow the head vocabulary.

# Why a closed vocabulary instead of a measurement

These are the only two findings in the skill that need no render to detect,
and the reason is the vocabulary. `Lists Received` written that way, in this
corpus, is a section head; it is not a phrase that turns up in a sentence. So
the screen can work from the Markdown alone and reserve the render for
settling the handful of candidates it is not sure about.

That is only true of heads whose wording is distinctive. `Articles`, `Notes`,
`References`, `Introduction`, `Bibliography` and the rest of the heads an
*article* is built from are all common here too, and none of them can be in
`SECTION_HEADS`: each is an ordinary English word that appears in running
prose ("the articles in this issue"), so head-casing does not separate head
from mention and the screen would be mostly false positives.

They are in a second vocabulary, `ARTICLE_HEADS`, which is admitted through a
different door. **A match there counts only when it IS a complete emphasis
run, by itself, with the delimiters its own**: `...(Bartold 1968, 422).
*References*` qualifies, `*References and further reading*` does not, and a
bare unmarked `References` does not either. The run shape stands in for the
casing test, and it is strictly better evidence here, because a mention in
prose is lower-case and sits inside its sentence — it is never a span that is
the whole of a run. Measured over `jons/` before the vocabulary was added, every one of these that
sits at a block edge with the prose before it closing a sentence was read, and
not one was a mention.

The gate has to be the run and not the position. "Any emphasis run ending a
paragraph" returns thousands of hits corpus-wide and is useless: this corpus
italicises a mint formula at the end of a sentence over and over (`sikka zad
bar haft kishwar`, `ẓarb murshīdābād sanah 19`), dozens of times each.

The corrigendum family — `Corrigendum`, `Corrigenda`, `Erratum`, `Errata` —
was admitted to that same list later, and the gap is worth knowing about
because it had no stated reason: `Addendum` and `Postscript` do the same job
in the same place and were in from the start. The standard it cleared is the
one above. Each is already a `#` heading in the corpus, so the wording is not
invented; each hit found is a real head appended to the article before it or
opening the line ahead of its own content; and not one is a mention, because
a corrigendum notice is set as a head or not written at all. The widening
also showed the screen's own blind spot clearly: a file can pass this screen
clean, be read by a person, and still be carrying a glued head whose word is
simply not in the tuple.

Adding it multiplied the screen's corpus-wide findings by more than twenty.
One file went from `none` to a dozen findings, every one of them real — it
had passed this screen clean with four `*References*` heads, two `*Notes*`
and a `*Conclusion*` sitting in the middle of paragraphs.

Three rules keep the vocabulary from turning into coincidence:

| Rule | What it drops |
|:--- |:--- |
| **head-casing** -- every significant word of the match starts with a capital | `he wrote many articles and several book reviews, mainly in Dutch`, `a short obituary was published by K. M. MacKenzie`, and the contents lines set in sentence case (`ONS news - meetings: Oxford, Leiden`) |
| **own-run** -- for `ARTICLE_HEADS` only, the match must be a complete emphasis run and share it with nothing | every prose mention of `references`, `notes` or `introduction` in the corpus, since none of them is set in a span of its own |
| **reject rules** | a head named rather than used (`found under "Members News" on page 2`), a contents entry (it ends in its page number, or carries dot leaders), and a bibliography's own sub-head, which puts the colon inside the emphasis run (`**Obituaries:**` among ONS_152's seven) -- a heading, but at `###` under the section it divides, not the newsletter's own section level |
| **position** | see *Where the head sits decides the verdict* in `SKILL.md` -- a cut is applied only where there is exactly one place to put it |
