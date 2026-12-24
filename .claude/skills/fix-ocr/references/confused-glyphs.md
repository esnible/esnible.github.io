# A diacritic read as a capital, a digit read as a letter

*A `fix-ocr` reference.* Read it when `detect_confused_glyphs.py scan` reports
a finding. The Hard constraints, Workflow and Verification steps that govern
every fix here are in [`../SKILL.md`](../SKILL.md) — which is also where an
*above* or a *below* in the text points, wherever this file does not hold what
it names.

```
python3 .claude/skills/fix-ocr/scripts/detect_confused_glyphs.py scan <STEM>
python3 .claude/skills/fix-ocr/scripts/detect_confused_glyphs.py rows <STEM> > rows.tsv
python3 .claude/skills/shared/survey.py show --screen glyphs      # the worklist
```

Eleven shapes with one cause: the OCR read a diacritic, a digit, a bracket, a
dash or a letter as something else, and landed somewhere no spellcheck can
follow. This is the `glyphs` row of `docs/screens.tsv` — except `VOWEL`, which
keeps its own `vowels` row, and `VARIANT`, which keeps `variants`; it needs no
render,
and only `PUNCT` leaves the Markdown at all, to ask cspell about a reading.
**8,927 findings across 192 files** as re-measured on 2026-11-25, 294 of them `PUNCT` (the figure was 10,321/193 before the ONS_16x-17x passes closed some out),
and on ONS_162 — a file that had already been through a full fix-ocr pass —
61 of its 67 `CAPITAL` hits were real defects that every other screen had
walked past.

- **`CAPITAL`** — a capital letter inside a lowercase word. Nothing in
  English prose puts a capital after a lowercase letter, so the *shape* is the
  finding, and that is what makes it catch two unrelated defects at once. The
  detail says which is likelier. `diacritic?` is a macron the OCR read as a
  letter: in ONS_162 **every `ī` came through as `T` and every `ū` as `Q`** —
  `al-JalTl` for `al-Jalīl`, `MansQr` for `Mansūr`, `UdgTr` for `Udgīr`,
  `falQs` for `falūs`, `ghazJ` for `ghāzī`. `hyphen?` is a hyphen read away,
  leaving a whole word standing after the capital — `IndoAfghan`,
  `nonCeylonese`, `preAurangzeb`, `alMalik`. cspell flags some of the first
  kind and **none** of the second, because `alMalik` is not a word it has an
  opinion about and `IndoAfghan` tokenises into two it likes.

  The `T`-for-`ī` confusion is not one file's accident. ONS_168 carries 1,547
  findings of it (`AlT` 322 times, `TegTn` 314, `IbrahTm` 97), ONS_165 1,445,
  and the whole `ONS_16*`-`ONS_20*` run is affected. The per-1000-word rate is
  the verdict: the corpus median is 0.16, the 90th percentile 2.20, and a file
  above about 2 has a *systematic* diacritic confusion rather than a few spots.

  **A render settles which diacritic, and it is worth asking for.** The OCR
  normalises inconsistently: ONS_162 printed the same name as `MansQr` four
  times and `Mansür` sixteen, and the page turned out to print `ū` in all
  twenty. Fixing only the flagged four would have left the file with two
  spellings of one name — so when a render shows the mark, apply it to every
  occurrence in that article, not just the ones the screen flagged.

- **`VOWEL`** — `CAPITAL`'s defect with the case the other way round, and the
  blind spot that hid it. A long vowel's macron turns the letter *itself* into
  a capital, so the damaged letter is second and has only capitals to its
  left: `DTn` for `Dīn`, `YQsuf` for `Yūsuf`, `MQsa` for `Mūsā`, `TOnket` for
  `Tūnket`, `TUbingen` for `Tübingen`, `GObl` for `Göbl`. `CAPITAL` needs a
  lowercase letter *before* the capital, so the shape falls between the two
  rules (#413).

  **Four screens should have it and none does**, which is the case for the
  label. cspell splits the token at the internal case change and books the
  halves as vocabulary, so `DTn` is *known* wherever it is printed (#439);
  `clusters` ranks cspell's unknowns and so never sees it; and the
  `proposals` matrix has no `O` → `ū` row to offer.

  The second letter is one of **`OQTIJU`**, the six capitals a marked vowel is
  read as. The finding is made by putting a plain vowel back in that slot and
  asking whether **the corpus prints the result**, marks folded — `DTn` →
  `Dīn`. That attestation is the gate, and it is why this label needs no page
  read to *fire*, only to settle.

  **The candidate is a lead, not a verdict.** It can be wrong where the
  finding is right: `IIn` is `In`, not the attested `Ian`. A token with
  several attested readings names them all, commonest first, and only the page
  says which. Some hits are welds rather than marks, so nothing here is
  batchable.

  The same shape where the corpus attests *no* reading (`KOshk`,
  `ITmürids`) is **`OPAQUE`**, below: the two labels partition this shape
  between them, a hit has a candidate or it has not, and nothing falls
  between.

  Another shape used to be this label's and is now `ALLCAPS`' — an all-capital token whose last
  letter is a lowercase lookalike for `I` (`CCXXVIl`, `BENGAl`). It overlaps
  this one on three-letter tokens, and an earlier draft of this page said **no
  shape tells them apart**. One does: Roman-numeral completion, described
  under `ALLCAPS` below, which puts `VIl` → `VII` there and leaves `KUl` →
  `KUI` here. A bare `l`/`i` tail is still refused by this rule, now on
  precision alone (#470) and no longer for want of a discriminator.

  Three tokens fall between the two as a result — `KUl` (`Kül`), `LTi` (the
  `Lu'lu'` of Badr al-Dīn) and `MTi`. They are this label's defect, in a tail
  this label refuses, and `ALLCAPS` leaves them alone because they complete to
  no numeral. **Nothing reports them**, and that is a known gap rather than a
  decision: closing it means admitting the bare tail here and paying #470's
  measured precision cost for it.

  Mixed case is a deliberate convention in parts of this corpus — Pahlavi and
  Sogdian mark Aramaic heterograms with capitals (`MLK'n`, `MR'Yn`, `BYSh`),
  and Greek legends are set with the coin's own letterforms. None of them puts
  a marked vowel's capital in the second slot, which is what lets this label
  stay narrow enough to leave them alone. Where an article states a capitals
  convention, `glyph-ok` or a `vowels` row in `docs/exceptions.tsv` settles it.

- **`ELISION`** — the `l'` of an elided French article, read as a capital `I`:
  `I'Islam` for `l'Islam`, `I'Oxus` for `l'Oxus`, `I'Académie` for
  `l'Académie`. This corpus's bibliographies are thick with French titles, and
  English begins no word `I'` followed by a capital, so here **the shape is
  the whole finding** — no attestation test, and no page needed to say that
  something is wrong (#413). It is the one label on this page whose detail
  carries the reading outright, because the substitution asks nothing outside
  the token.

  `CAPITAL` cannot see it: the apostrophe breaks the `[a-z][A-Z]` adjacency
  that rule needs. Neither can cspell, which splits at the apostrophe and
  books `Islam` as the word it plainly is.

  **Two things wear the shape and are not the defect, and both fall out by
  shape rather than by name** — which is the condition for the label being in
  the default gate at all:

  - **a digit.** One letter after the apostrophe is never an article. `I'A` is
    a fraction printed beside `11 'A Massa`, `I'E` is the longitude `75° 1'E`,
    `I'S` is a footnote number; in each the `I` is a `1`. The tail is two
    letters at least.
  - **a machine address.** `scordry I'Sisan.rr.com` is the e-mail
    `scordry@san.rr.com` with the `@` read as `I'` — a real confusion and a
    different one. A token a domain runs straight on from is refused, and
    because the test is a dot with no space after it, an elision at the end of
    a sentence is untouched.

  **A lowercase tail is deliberately out of the class.** That population mixes
  the same French defect with an apostrophe that is a genuine ʿayn and a token
  that is correctly printed (`I'timad`, `I'jaz`), with a Cyrillic
  transliteration whose `V` went missing, and with ordinary garble. The
  capital is what makes the class unambiguous; admitting the rest would need a
  stop-list of names.

  **The reading is still a lead.** Two findings are not French at all and are
  findings all the same: `Dhu I'Majdayn` is `Dhu'l-Majdayn`, where the letter
  is right and the hyphen has to move as well, and `I'Hzb zydf` is an Aksumite
  Ge'ez legend in which `l'` is a real prefix. In both the `I` is wrong and in
  neither is the substitution the whole repair. A finding the scan shows is
  really printed is retired by `glyph-ok` or by an `elisions` row in
  `docs/exceptions.tsv` — not a `glyphs` one, which cannot reach it.

  Accents are the normal case here, not the exception: an ASCII-only tail
  reads `I'Academie` and stops dead on `I'Académie`, because there is no word
  boundary after `Acad` for it to find.

- **`ALLCAPS`** — a capital at the **end** of an all-capital token, read as
  the lowercase letter it resembles: `pi. XVIl` for `pl. XVII`, `Vol CVll` for
  `Vol. CVII`, `pis XL-XLll` for `XL-XLII`, `JNSl` for `JNSI`, `BENGAl` for
  `BENGAL`, `FUNAKOSHl` for `FUNAKOSHI`. `CAPITAL` cannot see it, because the
  capital it keys on has to follow a lowercase letter and here the lowercase
  letter is last; `VOWEL` cannot, because the damaged letter is the last and
  not the second (#413).

  **The tail is a run, `[li]+`.** A numeral whose every `I` was read as `l`
  arrives as `XVIll`, `XXll`, `CXlll`, `XXXVIIIii`, and a shape admitting one
  trailing letter reports the numerals damaged once while walking past the
  ones damaged three times. Taking the run roughly doubles the label.

  **Who owns `[A-Z][A-Z][li]`, and why it had to be settled.** That
  three-character shape holds this defect and `VOWEL`'s at once, and until
  this label *neither screen reported it* — `VOWEL` refuses a bare `l`/`i`
  tail on precision grounds, and both staying silent was the outcome #413
  set out to end. The test that separates them is Roman-numeral
  **completion**: put a capital `I` back in every tail slot and ask whether
  the result is well formed.

  - `VIl` → `VII` completes. This label's: `pl. VII`.
  - `KUl` → `KUI` does not. `VOWEL`'s defect (`Kül`), the damage being in the
    second slot.

  Completion is **strictly better than the prefix test** the issue sketched,
  which admits anything beginning `IV`: `IVl` describes *the shape of a
  Sogdian letter* and `IVi` is the fraction `1½` (`IVi skar`, printed beside
  `2Vi`). `IVI` is no numeral, so completion refuses both.

  The same test is applied inside the `VOWEL` rule, so the two labels can
  never both claim a token. On today's corpus that cut removes nothing —
  no `VOWEL` finding has this shape — but it is made in the rule rather than
  left to the attestation gate, which is the lexicon's accident and not the
  rule's intent.

  **Below three capitals, nothing but a numeral is taken.** That band is
  mostly a digit, not a letter: `WCl` is the London postcode `WC1`, `YOl` is
  `YO1`, `SWll` is `SW11`, `AHl` is an AH date (`AHl 17I/Ry. 4` is AH 1171),
  `UMll` and `PPl` are catalogue numbers, and `HFl` is **correctly printed** —
  Dutch guilders, `HFl 25.00` beside `FF 75.00`. `DIGIT`, `NUMERIC` and `RUN`
  own those, and `RUN_CONTEXT` already names the postcode and the price.

  **What the shape cannot say is which capital the tail was.** In a numeral it
  is `I`; in a word it is as often `L` (`BENGAL`, `GENERAL`), and at least
  once a `T` — ONS_163's `CENl RAL BOARD` is `CENTRAL BOARD`, broken across a
  lost space as well. The detail names both candidates and the page settles
  it.

  This is the one label here whose precision is **not** near-total, and that
  is the reason it may not share `glyphs`' number: a tier that reports a Greek
  legend among its plate numbers has to be visible enough to argue with. What
  it reports wrongly is not correct prose either — a Greek legend read into
  Latin capitals (`BAIIAEii` for ΒΑΣΙΛΕΩΣ, `transcribe-foreign-script`'s), a
  catalogue code beside a digit (`CHENl-14`, `IWOl`, `PPOl`, `DVl`), a
  destroyed table header, and one mixed-case Latin legend an article
  transcribes on purpose (`DeuS NISi CuI`, which is a `glyph-ok`). Each is
  another screen's finding or one marker from settled, so a file can still
  reach zero, which is why the label is in the default gate.

- **`OPAQUE`** — `VOWEL`'s shape where the corpus attests **no** reading, so
  the attestation that makes that label precise is unavailable by definition.
  `KOshk` is `Kūshk` and the corpus never prints `Kushk`; nothing but the page
  says so. The two labels partition one shape and nothing falls between.

  **This label proposes nothing**, and that restraint was measured rather than
  chosen. 28 hits were placed on crop sheets and read off the scans: **28 of
  28 were damage** — the Markdown was wrong at every one — but only about
  three fifths were a marked vowel. A `diacritic?` detail would have been
  confidently wrong about the rest:

  | our text | the scan | what it really is |
  |---|---|---|
  | `LJmar` | `ʿUmar` | the scan prints a capital `U`; the OCR split it |
  | `OOh` | `11:00h` | digit zeros in a die axis, colon dropped |
  | `SJbham` | `@bham` | an at-sign in an e-mail address |
  | `AUah` | `Allāh` | a double `l` read as `U` |
  | `KJiazar` | `Khazar` | an `h` read as `Ji` |
  | `KJiaau` | `клады` | Cyrillic, read into Latin lookalikes |
  | `AJil` | — | an Arabic coin legend; no Latin reading exists |
  | `AJimad` | `Aḥmad` | a mark read as a capital — but a dot *below* an `h` |

  So the finding is that a capital stands here which the Markdown cannot
  settle, and the page has to be opened. On that claim the sample is 28 of 28.

  **A foreign-script guard was tried and cannot work.** The Markdown of those
  lines holds no non-Latin character anywhere: the Cyrillic citation reads as
  plain Latin bibliography on our side (`Pakhomov Ye The Com Hoards of
  Azerbaijan...`) and is Cyrillic only on the paper. The garble is
  indistinguishable from the damage *in the text*, which is the whole case for
  routing every hit to a render.

  It is therefore **off by default**, like `VARIANT` and for the same reason: a
  population retired one page at a time is a standing worklist, not a defect
  list, and folding it into the gate would mean no file ever screened clean.
  Ask for it with `--only OPAQUE`; its `rows` output is already
  `crop_sheets.py`'s input shape, so a file's worth settles on two or three
  sheets instead of a render apiece.

  One overlap is cut on this side: a token built only from digit-lookalike
  letters is `NUMERIC`'s, which reads it outright. `OOg` in `AE Pals 4 OOg` is
  `4.00g`, and "nobody can read this without the page" is simply false about
  it. `OOh` is one letter away and is kept, `h` being no digit's lookalike —
  the cut is a shape, not a list of tokens.

  A verdict goes under `opaque` in `docs/exceptions.tsv`, never `vowels`: a
  row there says the corpus attested a reading and the page refused it, and a
  row here says only that somebody has now looked.

- **`DIGIT`** — the mirror of `NUMERIC`: a digit standing in for a **letter**,
  inside a word. `R6misch` is `Römisch`, `K6ln` is `Köln`, `t5wn` is `town`,
  `Fran9ois` is `François`, `su7erain` is `suzerain`, `Kolbj0rn` is
  `Kolbjørn`. **cspell never reports these as themselves** — it splits the
  token on the digit and reports the *fragment*, so `R6misch` surfaces as
  `misch` and `$engun` as `engun`: innocuous-looking strings that get written
  off among a scanned file's 1,600 unknowns. That is how ONS_168 shipped
  `R6misch` and `K6ln` through a full fix-ocr pass (#263). 139 findings across
  43 files.

  Three constraints keep it clean, each paid for by a measurement:

  - **the digit must be interior**, letters on both sides. A leading or
    trailing digit is overwhelmingly real here — `6DD` and `0X14` in a
    postcode, `B578` and `BH126` in a catalogue, `8g`, `2nd`. ONS_168's
    `4ydin` for `Aydın` is the price of that cut, and it is worth paying.
  - **two or more lowercase letters must follow it**, which is what separates
    a word from a catalogue label: `K6ln` and `t5wn` keep their tail, `B2a`,
    `A5a`, `BH126A` and `H2O` lose theirs.
  - **exactly one digit.** Allowing a run adds 24 hits across nine more files
    and every one is `WELD`'s job — `A19and`, `I984pp`, `PMC579var`.

  The detail offers candidate letters rather than one decode, because the
  readings cluster by digit in a way you would not guess from shape: this
  corpus's scans turn **cedillas and umlauts into digits** as readily as `o`
  into `0` — `9`→`ç` (`Fran9ois`, `carrega9ao`), `6`→`ö`/`ó` (`K6ln`,
  `Hist6rico`), `0`→`ø` (`J0rgen`, `m0nter`), `7`→`z`, `4`→`t`, `3`→`a`. Both
  `5` and `8` go to `o` often enough (`t5wn`, `t8wn`) that guessing a single
  letter would be wrong as often as right. The page settles it.

  **One file is nearly a quarter of the class and is not this screen's
  business:** ONS_Supplement_197's 31 hits are inside a Georgian-script
  bibliography pdfmd garbled wholesale, where every token is noise. Retire the
  block with `glyph-ok DIGIT` on the line rather than reading them one by one.

- **`NUMERIC`** — a token of digit-lookalike letters sitting where only a
  number belongs. **This is the answer to "the garble is a dictionary word".**
  `Ilaq 401/1010-1 Oil` is `1010-1011`; `Oil` is in every English dictionary
  and no spellcheck will ever flag it, in this file or any other. What flags
  it is not the word but the **slot**: stop asking *is this a word* and ask
  *is a number the only thing that can go here*. Two sub-rules:

  - a token mixing digits with letters that are **only** digit-lookalikes
    (`OoIlJiSsBZqg`) — `I0I0-I012`, `J971`, `199S`, `8S-89`, `40I`. High
    precision, no slot test needed. The lookalike set is deliberately tight:
    adding `T`, `D` or `A` turns every British postcode (`CT21 6DD`) and half
    the countermark table (`A12`, `2xAB`) into a finding.

    **One shape is excluded by rule: `<digits>g`, a gram weight.** The token
    regex breaks `9.45g` at the decimal point, so a weight arrives here as
    `45g` — digits plus a lookalike — and decoded to `459` it reads as a
    number the page never printed. This was 3,508 of the class's 4,986
    findings across 125 files and not one was a letter standing in for a
    digit: 2,674 sat directly after a decimal point, and nearly all the rest
    were the same weights in files that dropped the point (`5 83g`) or
    integer grams (`weigh about 10g`). The only non-weight was ONS_121's
    Russian title `617/1220 g.`, where `g.` abbreviates *god*, a year.

    The cut is on the exact shape, not on the letter, because a stop-listed
    letter *inside* a digit run is usually the real thing — `I955`, `S9S`,
    `lB93`, `ll38` — and an interior `g` is too: `4g2`, `0g2`, `9g21`,
    `7g11` and `g6` are all defects and all still fire. Note that `g` is in
    `NUMERIC_STOP` already; that list is consulted only on the all-letters
    branch below, which a token carrying a digit never reaches.

    The postcodes are the residue the tight lookalike set does not buy back:
    `B`, `J` and `S` are all in it, so ONS_159's `WC2N 6BJ` and `HS8 5SJ`
    both fire. A line of contact details is the giveaway; settle those with
    `glyph-ok NUMERIC` rather than by widening the set.
  - a token of **nothing but** lookalike letters, which needs the slot —
    adjacent to a digit run, and not one of the ordinary English words that
    legitimately follow a number (`is`, `in`, `ii`, `ill`, `gg`, `oz`). `Oil` lives
    here.

    `ill` is the newest entry and the one most worth knowing, because the
    slot test can never clear it: it is this corpus's abbreviation for an
    illustration, so a figure number always follows it — `(ill.5)`,
    `ill. 11`, `6 ill.` — and decoded it reads `111`. 61 findings across 19
    files, every one of them that, and none a number. It sits in the list
    for the same reason as `ii` and `ll`.

  Decoding the token to digits gives the candidate reading, and one shape
  corroborates itself: **a range whose right side is shorter than its left,
  with the candidate directly after it.** `1010-1` + `Oil`→`011` rebuilds
  `1010-1011` exactly, and the screen says `(range completes)` when it does.
  That is the strongest evidence available without opening the page — but it
  is still a candidate, and Hard constraints still want the render.

- **`RUN`** — an undivided digit run a lost range dash welded together:
  `AD 17191748` for `AD 1719-1748`, `monet 388404 gg.` for `388-404`,
  `(10151042 AD)` for `(1015-1042 AD)`, `struck in 163839` for `1638-39`. The
  screen reports the plausible splits (equal halves ascending, or a two-digit
  continuation) and suppresses lines carrying a telephone, fax, ISBN or price
  context, where long digit runs mean nothing of the kind. Every one of
  ONS_162's six was real. On the scans these are almost always a hyphen that
  fell at a **line break**, which is why the OCR lost it and why the render
  shows it plainly.

- **`WELD`** — a number and a word with the space gone: `726-727in Samarqand`,
  `(AH1068-1118`, `the 2cash denomination` (which is `2-cash`). Units and page
  counts are deliberately **not** in the word list: this corpus writes `33mm`,
  `182p.` and `3.5gms` unspaced as a matter of course. Expect a fair number of
  these to be the typist's own, not the OCR's — ONS_162's `727in`, `991AH` and
  `AH1068` are all printed solid on the page.

- **`PAREN`** — a bracket standing in for a letter: `Shaha)T` for `Shahajī`,
  `t)pe` for `type`, `b)een` for `been`, `San)ar` for `Sanjar`. A bracket the
  token or the line balances is somebody's real parenthesis and is skipped —
  `mint(s)`, and ONS_162's `Shan(TiVaRa)ma`, which is printed exactly so. The
  screen also reads the other direction: a line with an unclosed `(` and a
  token ending in `J`, `l`, `I` or `j` is a bracket read as a letter, which is
  how `(1920 - 1950J` turns back into `(1920 - 1950)`.

- **`PUNCT`** — `PAREN`'s defect for the rest of the punctuation alphabet, and
  the only label here that names the word it should be: `Khari]ite` is
  `Kharijite`, `sei/ed` is `seized`, `ha^e` is `have`, `Antaki}a` is
  `Antakiya`, `gi\en` is `given`, `\\otes` is `Notes`. In ONS_171 a single
  character carries most of it — `/` is `z` twenty-odd times over
  (`Khwari/m`, `Chingi/id`, `A/raqites`, `Khu/istan`, `Ha/arasp`, `U/gend`,
  `Gha/i`). **294 findings across 52 files.**

  This is the sharpest case of what the whole screen is for. The damage
  destroys the token boundary itself, and every word screen in the repo splits
  on non-letters, so cspell never sees the damaged word *as a word*: `Ya/id`
  arrives as `Ya` plus `id`, `^vaz` as `vaz`, `38..E` as `E`, and each
  fragment is either short or a real word. cspell reports 713 unknowns in
  ONS_171 and not one of them is `Ya`, `Gha`, `vaz`, `onh`, `pei` or
  `tratarasa`.

  **The test is to join, not to split.** Drop the odd character, try each
  letter in its slot, keep the readings that spellcheck — then *count* them,
  because the count is the confidence. One or two readings is a defect
  (`Khari]ite` offers only `Kharijite`); twenty-odd is a legitimate slash
  between two whole words, since cspell splits camelCase and passes
  `VenadTravancore` and `SeistanKandahar` alike. The limit is 3.

  Splitting was tried first and does not work. `Gha`, `Khwari`, `Chingi` and
  `sei` all spellcheck on their own — cspell ignores tokens under four letters
  — so a both-fragments-unknown test found 1 of ONS_171's 20 slashes and
  nothing else.

  A bare `/` is not a `traces.tsv` row for the same reason: 5,035 of them
  across 266 files, overwhelmingly `Elephant/Bull`, `AH/AD`, `N/A` and URLs.
  The join is what makes the character reportable at all.

  Three guards, each measured. `(` and `)` are left to `PAREN`, which reports
  a bracket whether or not a reading spellchecks — a finding this label would
  drop. A bracket the line balances is printed, which is this corpus's way of
  marking a restored letter (`son of Arta[sa]`, `Vima Tak[to]`): 22 findings
  across 3 files before that guard, every one of them a restoration. And a
  short stop list holds the token shapes whose odd character is really there:
  `tel/fax`, the slashed plural `coin/s`, the die-axis run
  `top/right/bottom/left`.

  `^`, `<` and `>` overlap `detect_marker_noise.py`'s rows on purpose. That
  screen says a caret is *there*; this one says the word is `have`. One fix
  retires both.

  **It is the one label that shells out.** cspell is the project's spelling
  oracle, dictionaries and all, so it is the oracle here. The whole run asks
  it once rather than once per file, which keeps a corpus-wide scan at about
  half a minute; `--skip PUNCT` gives a pass that touches nothing but the
  Markdown. Note that cspell caps a single input at 10,000 reported problems
  and truncates the rest **silently** — the first attempt at this asked about
  106,001 readings and got 8,979 unknowns back instead of 79,346, which would
  have passed 70,000 non-words as correctly spelled and emptied the label.
  Keep any batch well under the cap.

- **`VARIANT`** — one name spelled two ways in one file, differing in its
  diacritics. **Off by default; ask for it with `--only VARIANT`**, and it has
  its own `variants` row in `docs/screens.tsv`. This is the other half of the
  diacritic problem: `CAPITAL` catches a mark the OCR read as a *letter*
  (`MansQr`), and this catches one it read as a *different mark*, or dropped.
  ONS_162 carried `Nizamshahï` 26 times beside `Nizāmshāhī` twice, and
  `Burhanpür` beside `Burhānpūr`; once the dictionaries hold both forms,
  neither is a cspell unknown and nothing else in the toolchain sees it.
  4,355 groups across 138 files.

  It is a separate row from `glyphs` because the two mean different things.
  The six labels above reach zero on a finished file. This one does not — a
  corpus that spells one name two ways in half its files has a standing
  backlog, and folding it into the same exit status would mean no file ever
  screens clean again.

  **The pair says only that the file disagrees with itself, never which form
  is right**, so it reports each form at its first occurrence rather than
  every occurrence — put them on one crop sheet and compare them side by
  side. Two conventions in one issue can be genuine: ONS_164 prints macrons in
  a succession table typeset separately from the prose around it, and
  normalising that to match was the wrong fix.

  **The decisive test is two forms close enough to share a crop.** ONS_162's
  Deccan article was settled by one band: line 455 prints the macron form and
  the umlaut form of the same dynasty name three words apart, and the page
  sets both with identical glyphs — which is what proves the umlaut is a
  degraded macron rather than a second convention. Reach for a pair in one
  sentence before a pair on facing pages.

  **Converting the flagged form does not license sweeping its ASCII
  siblings.** The same article prints one `Quṭbshahi` with no macron a single
  line from `Quṭbshāhī`, so the bare spellings are not all degraded. Read
  them or leave them; they stay on the `variants` worklist either way.

**Retire a finding the scan shows is real**, with the same inline marker
`detect_marker_noise.py` uses, so the screen stops asking and the next pass
does not read the same spot twice:

```
reads *JaGa* or *JaGaDa.* <!-- glyph-ok JaGaDa,TiVaRa,SuGa,JaGa reason=the
Kadamba article transliterates Telugu-Kanarese legends with interior capitals
on purpose; confirmed on the scan beside the article's own gloss -->
```

`glyph-ok` settles every occurrence of the tokens it names on its own line,
and a label (`glyph-ok WELD`) settles the whole class there. Name the token,
not just the class, when only one word on the line is genuine.

On a pipe-table row the marker goes **inside the last cell**, before the
closing pipe; appended past it, as above on a prose line, kramdown turns it
into an extra column across the whole table (`docs/ocr-conventions.md`,
*Where a marker goes*).

**Describe the readings in a marker; do not quote them.** cspell reads inside
HTML comments, so a marker that lists the forms it rejected turns every one of
them into a fresh unknown — ONS_162's first attempt at the note above added
twenty-one, including `macroned` and `underdots` from the prose of the reason
string itself. Say "the page carries dots below certain consonants that this
file drops", not the words with the dots on them.
