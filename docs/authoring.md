# Authoring a deck

How to write a `.deck.yaml` that `deckwright build` compiles into a branded PowerPoint file. This is the wire format — the structure of the file, every slide field, how a component is placed, and the chart block — plus the index that says which component you want.

Three companions carry the bulk, and you pull each in only when you need it:

| Read | When |
|---|---|
| [`docs/components.md`](components.md) | You have picked a component from the index below and need its fields, its defaults and a worked example. |
| [`docs/errors.md`](errors.md) | A build failed and you have the message in hand. |
| [`docs/glyphs.md`](glyphs.md) | You are choosing an `icon:` name. |

For AI assistants: these docs are written so you can author a correct deck **without reading the source**. Start here; load the others on demand. [`pptx-deck-building.md`](pptx-deck-building.md) covers the surrounding workflow (render, QA, versioned output, hand-edits).

---

## Glossary

Read this first. Several of these words are jargon kept deliberately in the code and theme, and this table is how you survive meeting them.

| Word | What it means |
|---|---|
| **theme** | The brand: every colour, font, size, margin and chart style, in one YAML file. You name a theme; you never set what's in it. |
| **template** | The `.pptx` file the theme borrows its colour palette, fonts and background images from. Referenced by the theme, never by your spec. |
| **background** | Which backdrop a slide is painted on, and therefore which colour pair its text is allowed to use: any pair the palette declares — `page` (default), `inverse`, an accent — or an image. |
| **section** | A chapter of the deck. You list the chapter names once in the deck document and tag each slide with the one it belongs to. |
| **placement** | One entry under a slide's `place:` — an `at:` saying where, on the grid or below another placement, plus exactly one component key saying what. |
| **kicker** | The small label above a slide's title. You write it; nothing derives it for you. |
| **component** | The content of a slide: a list of bullets, a row of stat tiles, a chart. Each one goes in its own placement, and a slide may carry several. |
| **body** | The area a component fills — everything below the chrome. Also the old, deleted `body:` key; if you see it in an old spec, it's gone. |
| **reserved region** | A region of the slide that content must not enter, because the brand puts a logo there. Defined in the theme's `reserve:`; the compiler routes the content band around it, or rejects the placement that hits it. |
| **chrome** | A slide's own text — `kicker`, `title`, `subtitle`. Every field is optional; absent means absent. By default the three stack from the top margin, and a `chrome:` block moves any of them anywhere on the canvas. |
| **panel** | Two unrelated things. The `panel` **component** is a filled colour block. A *rendered panel* is an HTML fragment screenshotted by a headless browser, which is how the `document` component shows a real markdown file. |
| **manifest** | A `.manifest.json` written next to the built deck, recording every shape's text, size, colour and position. The `qa` command checks the deck against it. |

---

## Table of Contents

- [Glossary](#glossary)
- [Where a spec comes from](#where-a-spec-comes-from)
- [A complete deck, start to finish](#a-complete-deck-start-to-finish)
- [The two-document structure](#the-two-document-structure)
- [The deck document](#the-deck-document)
- [Slide fields](#slide-fields)
- [Moving the chrome](#moving-the-chrome)
- [Placing components with place:](#placing-components-with-place)
- [Components](#components) — the index; the field tables are [`components.md`](components.md)
- [The chart block](#the-chart-block)
- [All 29 chart kinds](#all-29-chart-kinds)
- [animate](#animate)
- [transition](#transition)
- [reveals](#reveals)
- [goto](#goto)
- [hide](#hide)
- [Emphasis in text](#emphasis-in-text)
- [Links in text](#links-in-text)
- [Language](#language)
- [CJK text](#cjk-text)
- [What lives in the theme, not the spec](#what-lives-in-the-theme-not-the-spec)
- [Adding a component the spec cannot express](#adding-a-component-the-spec-cannot-express)

Every build error, beside its fix, is [`docs/errors.md`](errors.md).

---

## Where a spec comes from

Three ways a spec starts.

- **`deckwright new "<Name>"`** writes a deck directory under `authoring/` holding a spec
  that already builds, and builds it. Start here for a new deck: editing a working
  file is faster than filling an empty one.
- **`deckwright extract <deck>.pptx`** drafts a spec from a deck that already exists. Its
  words, tables, charts with their data, cards, pictures, movies and speaker notes convert,
  inside grouped shapes as well as on the slide; a shape it cannot turn into one of those
  becomes a `# not converted:` comment naming what you have to put back by hand. `--as md`
  writes a plain transcript instead of a spec.
- **The example below**, copied and rewritten.

How much a draft holds depends on where the deck came from. One from elsewhere has only its
placeholders and its type sizes to say which line was the title, and its content comes back
in bands down the slide. One deckwright built keeps its kicker, title and subtitle and the
place of every card, table, chart and picture, because the extractor reads the shape names
`build` writes; its `stats`, `callouts` and discs come back as bullets under a comment saying
so, unless the build is still beside it, when they come back as themselves. Its shapes are the
old deck's either way: plan the deck again from [`docs/treatments.md`](treatments.md) before
keeping them. [`docs/cli.md`](cli.md#extract--a-draft-spec-out-of-any-deck) has what converts
and what does not.

---

## A complete deck, start to finish

This is the file `bin/run new "Open On Sundays"` writes: a made-up case in eight slides, under
the four facts and the plan it was built from. Its shapes are there to copy; its words and its
numbers are not.

```yaml
# Open On Sundays — a deck that already builds. It is a worked example: keep the shapes
# your plan can use, and replace every word and every number.
#
#   deckwright build authoring/open-on-sundays/open-on-sundays.deck.yaml
#   deckwright render "out/open-on-sundays/Open On Sundays v1.pptx" --contact-sheet
#
# Settle four things first (docs/lessons.md#before-the-plan):
#   In the room:         a town council that knows the library's budget
#   Afterwards they:     vote for a ten-week trial
#   It runs:             6 minutes
#   Presented or read:   presented, then sent round
#
# Then the plan, a row a slide. Read the claims alone: do they make the case?
#   1  Open On Sundays                            cover
#   2  How much of the week is Saturday?          a chart, before its answer
#   3  One visit in three is on a Saturday        the same chart; a click adds what is missing
#   4  We shut on the day people are free         one line on a colour
#   5  Opening takes three people and a key       a drawing
#   6  Ten Sundays answer three questions         a list beside its claim, all at once
#   7  Vote for ten Sundays, from March           the ask: what, who, when
#   8  Saturday beats any two weekdays together   hidden; the mark on slide 3 opens it
#
# Grounds on base: page FFFFFF (light), inverse 12161B (dark);
#   accent-1 1F5FA8, accent-2 0F6E63, accent-3 A8431C, accent-4 6A3FA0.
# The canvas is 13.333 x 7.5in; a box's percents are of it.
# A line on base holds about 50 characters as a title and 33 as a statement.
theme: base
title: Open On Sundays
lang: en-US      # the language your words are in
numbers: true    # people will ask about a slide by its number
# room: 5        # farthest seat, in screen heights; past 4 type grows; past 5, cut words to fit
out: ../../out/open-on-sundays/Open On Sundays v1.pptx
---
# The cover: who it is for, and what the deck asks of them. The mark is a ghost behind it.
# A photograph for it: deckwright pictures find "town library" --deck authoring/open-on-sundays/open-on-sundays.deck.yaml
background: inverse
kicker: FOR THE TOWN COUNCIL
title: Open On Sundays
subtitle: Ten weeks would tell us whether it works
chrome:
  kicker: {at: {cols: full, rows: {from: 2, to: 3}}, anchor: bottom}
  title: {at: {cols: left-two-thirds, rows: {from: 3, to: 9}}, rung: display}
  subtitle: {at: {cols: left-two-thirds, rows: {from: 9, to: 11}}}
place:
- at: {cols: right-third}
  align: right
  icon: {name: local_library, ink: accent-1, opacity: 0.45}
---
# A question, so the room guesses before it is told. The next slide answers it.
title: How much of the week is Saturday?
notes: Ask for a share, and wait for a guess before moving on.
place:
- at: {cols: full, rows: {from: 0, to: 11}}
  chart:
    kind: column
    alt: Visits by day from Monday to Saturday. Saturday has twice as many as any other day
    data:
    - {category: Mon, value: 210}
    - {category: Tue, value: 240}
    - {category: Wed, value: 260}
    - {category: Thu, value: 250}
    - {category: Fri, value: 310}
    - {category: Sat, value: 620, highlight: true}
---
# The answer, over the same chart, with its source named. The card waits for a click. The
# small table mark opens the hidden slide; cut the two together.
id: answer
title: One visit in three is on a Saturday
notes: "What is missing from this chart? Wait, then click."
animate: one_at_a_time
place:
- at: {cols: left-two-thirds, rows: {from: 0, to: 11}}
  animate: none
  chart:
    kind: column
    caption: "Source: made-up counts. Name yours here."
    alt: The same chart with Saturday marked, 620 visits of 1,890 in the week
    data:
    - {category: Mon, value: 210}
    - {category: Tue, value: 240}
    - {category: Wed, value: 260}
    - {category: Thu, value: 250}
    - {category: Fri, value: 310}
    - {category: Sat, value: 620, highlight: true}
- at: {cols: right-third, rows: {from: 0, to: 4}}
  card: {heading: Sunday is missing, body: "We are shut."}
- at: {cols: {from: 8, to: 9}, rows: {from: 10, to: 11}}
  animate: none
  goto: counts
  icon: {name: table_view, alt: Open the counts by day}
---
# The one line to keep, on a colour. Once or twice in a deck.
background: accent-1
title: We shut on the day people are free
chrome: statement
---
# A drawing of the thing itself, from the icons that ship (docs/glyphs.md).
title: Opening takes three people and a key
place:
- at: {rows: {from: 1, to: 8}}
  split:
  - icon: {name: person_raised_hand, alt: A person at the door}
  - icon: {name: local_library, alt: A person reading behind a desk}
  - icon: {name: escalator_warning, alt: A grown-up with a child}
  - icon: {name: key, alt: A key}
- at: {rows: {from: 9, to: 11}}
  split:
  - prose: {paragraphs: [One at the door]}
  - prose: {paragraphs: [One at the desk]}
  - prose: {paragraphs: [One with the children]}
  - prose: {paragraphs: [And the caretaker's key]}
---
# A list beside its claim. Its order is not the point, so it arrives all at once.
title: Ten Sundays answer three questions
chrome: side
place:
- at: {cols: full}
  callouts:
    items:
    - {head: "Do new people come?", body: "Or do Saturday's visitors move by a day?"}
    - {head: "What does a Sunday cost?", body: "Three shifts and the heating: we have estimates and no bills."}
    - {head: "Can we staff it?", body: "In ten weeks somebody will be ill."}
---
# The ask: what, who and when. It is the last thing on the screen, so not "Thank you".
# Words between asterisks come out bold, in the colour this ground sets apart.
background: inverse
kicker: WHAT WE NEED FROM YOU
title: Vote for *ten Sundays*, from March
subtitle: The count comes back to this room in June
chrome:
  kicker: {at: {cols: full, rows: {from: 2, to: 3}}, anchor: bottom}
  title: {at: {cols: full, rows: {from: 3, to: 9}}, rung: display}
  subtitle: {at: {cols: left-two-thirds, rows: {from: 9, to: 11}}}
---
# Hidden: the show passes over it, and the mark on slide 3 opens it. For the question
# somebody may ask. Clicking the table goes back.
id: counts
hide: true
title: Saturday beats any two weekdays together
place:
- at: {cols: full, rows: {from: 0, to: 11}}
  goto: answer
  table:
    header: [Day, Visits, Share of the week]
    align: [left, right, right]
    rows:
    - [Monday, 210, 11%]
    - [Tuesday, 240, 13%]
    - [Wednesday, 260, 14%]
    - [Thursday, 250, 13%]
    - [Friday, 310, 16%]
    - [{text: Saturday, emphasis: true}, {text: 620, emphasis: true}, {text: 33%, emphasis: true}]
```

Build it:

```bash
bin/run build authoring/open-on-sundays/open-on-sundays.deck.yaml
```

That writes the `.pptx` named by `out:` — resolved against the spec's own directory, so a spec in `authoring/open-on-sundays/` and an `out:` of `../../out/open-on-sundays/…` land it in `out/open-on-sundays/` — plus a sibling `.manifest.json`, a `.content.md` of the deck's words and a `.beats.md` of its reveal order. Then look at it — rendering and eyeballing the result is the real check:

```bash
bin/run render "out/open-on-sundays/Open On Sundays v1.pptx" --contact-sheet
bin/run qa "out/open-on-sundays/Open On Sundays v1.pptx"
```

---

## The two-document structure

A `.deck.yaml` is a **multi-document YAML file**. Documents are separated by `---` on its own line.

A number keeps the text you wrote it in wherever it prints: `1.10` stays `1.10` in a table
cell or a stat, not the `1.1` YAML reads. It still counts as a number wherever one is
expected. What YAML 1.1 would read in another base — `007`, `0x1F`, `1:30`, `16:9` — is the
text you wrote, never 7, 31, 90 or 969: it prints as typed and `crop: 16:9` is that
aspect. A field that takes any number reads it as a decimal (`007` is 7) or refuses it by
name; a whole-number field such as a column index refuses it.

`yes`, `no`, `on` and `off` are words too, in any of YAML's spellings (`Yes`, `NO`, `Off`):
a table cell, a bullet, a chart category or a slide title prints them as written, never
`True` or `False`. A field that takes true or false — `banding`, `bleed`, `highlight`,
`decorative` and the rest — reads `yes` and `on` as true and `no` and `off` as false.
`true` and `false` stay booleans everywhere, so a cell that must print one is quoted:
`'true'`. A quoted `'no'` in a true-or-false field is text, and the build refuses it by name.

Inside braces — `{head: …, body: …}`, the form most examples use — quote every piece of copy
you write: `{head: "Measure, cut, sand"}`. Some marks in unquoted copy there are YAML, not
text. A question mark, a bracket, a ` #` or a colon, as in `Note: this`, can stop the file parsing
(`invalid YAML — while parsing a flow mapping`), and a comma splits the copy into a new key, so
`{head: Measure, cut, sand}` fails as `unknown field 'cut'`.

- **The first document is the deck document.** Theme, section names, output path.
- **Every document after it is one slide,** in order.

```yaml
theme: base          # ─┐
sections: [One, Two]   #  │ document 1 — the deck
out: ../out/d/D.pptx # ─┘
---
background: inverse    # ─┐ document 2 — slide 1
title: Hello           # ─┘
---
section: One           # ─┐ document 3 — slide 2
title: A slide         # ─┘
```

Do not put a `---` before the deck document. A deck needs at least one slide document.

---

## The deck document

| Field | Required | What it does |
|---|---|---|
| `theme` | **yes** | Names the theme file, resolved against the theme directory (`templates` by default) and then the packaged built-ins — so `theme: base` resolves anywhere deckwright is installed. |
| `out` | yes, unless `--out` is passed | Where to write the `.pptx`. Relative paths resolve **against the spec file's own directory**. |
| `sections` | no | The deck's chapter names, in order. Every slide's `section:` must be one of them. |
| `extends` | no | A Python module registering bespoke components. Resolved relative to the spec file. **It is imported and executed**, before any placement is validated — so building someone else's `.deck.yaml` runs their code on your machine. See [Adding a component](#adding-a-component-the-spec-cannot-express). |
| `title` | no | The file's own title, in its document properties. Nothing draws it on a slide — the opening slide's own `title:` is what appears — and the first 255 characters are kept. Left out, the file has no title. |
| `lang` | no | The language the deck's words are in, as a tag: `en-GB`, `fr`, `ja`, `zh-Hans`, `zh-TW`. See [Language](#language). |
| `numbers` | no | `true` sets each slide's number on it, in the bottom margin at the left unless the theme places it (see [`theme.md`](theme.md#the-slide-number)). Off by default. Every slide carries one, a hidden slide and a `chrome: statement` slide too, and it is PowerPoint's own slide-number field, so it follows a slide moved by hand. |
| `room` | no | How many screen heights back the farthest seat is, a number from 3 to 12. Every size the theme sets is raised so that the back row reads `body` and anything larger. See [Type for a room](#type-for-a-room). |

Those eight are the whole list. Any other key in the deck document is an error, and the message suggests the field you probably meant.

```yaml
theme: base
title: Q4 review
sections: [Chrome, Theme, Spec]
extends: my_components.py
out: ../out/deck/Deck v1.pptx
```

**`sections` is the single source of truth for chapter order.** Every slide's `section:` must be a name from this list; a name that is not in it is an error naming both. Omit `sections` entirely and any `section:` value is accepted.

A chapter also has to run **once**. A slide that resumes a section after another has begun is refused, naming both slides — otherwise a reorder that scattered one chapter builds clean, and a theme that draws no section rail shows nothing. A slide carrying no `section:` of its own sits in whichever run it falls in and does not break it.

Nothing is derived from a section any more — no kicker, no part number, no navigation strip. If a slide should say `PART 2 OF 3`, write that in its `kicker:`.

### Type for a room

```yaml
theme: base
room: 5        # the farthest seat, in screen heights
```

Count the farthest seat in screen heights: its distance divided by the height of the picture.
`room:` multiplies every rung of the theme by the one factor that sets `body` at 4 pt for each
screen height, on a slide 7.5 in tall and in proportion on another. A theme whose `body` is
already that large is left as it is.

| On `base` | `kicker` | `caption` | `body` | `head` | `title` | `display` |
|---|---|---|---|---|---|---|
| no `room:`, or 4 and under | 13pt | 14pt | 16pt | 22pt | 34pt | 46pt |
| `room: 5` | 16.25pt | 17.5pt | 20pt | 27.5pt | 42.5pt | 57.5pt |
| `room: 6` | 19.5pt | 21pt | 24pt | 33pt | 51pt | 69pt |

- **Say it before writing the slides.** A line holds fewer words at `room: 5`, about four for every
  five. A slide that no longer fits is refused as any other is, and where the whole deck fits
  without the `room:` the message says so. Shorten it, split it, or lower the number.
- `code`'s `size:`, the theme's smallest size, the fixed gaps between a component's lines and the
  text inside a `document:` stay as they are.
- Text of 18 pt and over needs 3:1 against its ground where smaller text needs 4.5:1, so a line that
  passes 18 pt can take a colour it could not take before.

---

## Slide fields

There is no `layout:`. Every field below is optional; an absent field draws nothing.

| Field | What it does |
|---|---|
| `title` | The slide's headline. |
| `kicker` | A small label above the title. |
| `subtitle` | A line under the title, smaller. |
| `background` | Any declared palette pair — `page` (default), `inverse`, `accent-1`, … — or `{image: name.png}`. Selects which contrast-checked colour pair the slide's text uses. |
| `section` | Which chapter this slide belongs to. Must match a name in the deck's `sections`. |
| `notes` | Speaker notes. Spoken, not shown. |
| `animate` | How the slide's components reveal on click. See [animate](#animate). |
| `transition` | `none` — a deliberate hard cut into this slide, refusing the theme's transition — or `morph`, to glide what this slide shares with the one before. See [transition](#transition). |
| `place` | A list of placements. See below. |
| `chrome` | Where the title, kicker and subtitle go: a mapping overriding the theme field by field, or one word — `side` or `statement`. See [Moving the chrome](#moving-the-chrome). |
| `carry` | `previous`: start from the slide before's `morph:` placements, so a morph slide names only what changes. See [transition](#transition). |
| `drop` | A list of `morph:` names `carry:` leaves behind. |
| `id` | A name for the slide, so a placement's `goto:` can jump to it. Unique in the deck. See [goto](#goto). |
| `lang` | The language this slide's words are in, over the deck's `lang`. See [Language](#language). |
| `hide` | `true` keeps the slide in the file and out of the show — PowerPoint's Hide Slide. See [hide](#hide). |

```yaml
kicker: Q3 RESULTS
title: Revenue up 40%
background: inverse
section: Spec
animate: one_at_a_time
```

Misspell anything and the compiler tells you what you meant:

```
d.deck.yaml: slide 1: unknown field 'subtile'; did you mean 'subtitle'?
```

By default `kicker`, `title` and `subtitle` stack from the top margin, and the
content band starts below them: a title long enough to wrap costs the body a line
of height rather than being drawn over the subtitle. The compiler measures the wrap
from the text, the rung and the rung's own typeface — real per-character font
metrics plus a small safety margin, falling back to a conservative ceiling for a
face it has no metrics for — so a long title shows up as slightly less room for the
body, and the render is where you decide whether the title should simply be shorter.

### Moving the chrome

**Two treatments are one word**, and build on every theme without measuring anything:

```yaml
title: Feedback changes what happens next
chrome: statement     # the title is the slide: centred, at the display rung
---
kicker: STEP 2
title: Behaviour — what a camera would have seen
chrome: side          # the chrome stacks in the left third; the body takes the rest
place:
  - at: {cols: full}  # `full` is the columns beside the title
    card: {heading: Situation, body: In Tuesday's update}
```

`side` stacks the kicker, title and subtitle in the left third, starting where the body
starts, and gives the body the columns beside them: on that slide a placement's `cols:` —
`full`, `left-half`, `{from:, to:}` — divides those columns, not the whole width. A `box:`
placement stays exact. Lines too long for the column are an error naming how far they reach.
`statement` sets the kicker, title and subtitle centred down the canvas, the title at the
`display` rung — for the one line a room should keep. Either word needs at least one of
the three lines, and takes no per-field keys; for those, write the mapping below.

The theme decides the default treatment. A slide's `chrome:` block overrides it,
one field at a time, one key at a time — anything you leave out keeps whatever the
theme said.

```yaml
title: Centred on the canvas axis
subtitle: The frame spans the canvas and the ink floats in it
chrome:
  title:    {at: {box: {x: 0%, y: 10.5%, w: 100%, h: 10%}}, align: center}
  subtitle: {at: {box: {x: 0%, y: 21.5%, w: 100%, h: 5%}}, align: center}
```

| Key | Values |
|---|---|
| `at` | The same grammar as a placement's `at:` — `cols`, `cols`+`rows`, or `box` — but resolved against the **whole canvas**, since chrome is what decides where the content band starts. A `box` may write `h: auto` for a depth that follows the text: the line takes as many lines as it wraps to, so re-shuffling content cannot leave a hand-measured height behind. Every other value stays a percent. |
| `align` | `left` (default), `center`, `right`. |
| `anchor` | `top` (default), `middle`, `bottom`. Needs an `at:`. |
| `rung` | Any type-ramp role, e.g. `display` for a cover title. Defaults to the field's own name. |
| `pair` | Any declared palette pair, e.g. `accent-3` for a line reversed out of a panel painted in it. Defaults to the slide's own pair. |
| `ink` | A colour **role**, when the ink is all that moves and the surface behind it stays as it is. Defaults to the pair's own foreground, and for a kicker to [the slide's emphasis colour](#a-kickers-colour). |
| `build` | `last`: the line arrives on the slide's last click, after everything the slide builds — so a claim can follow its evidence. Needs an `at:` with `rows:` or a `box:`; on a slide with no `animate:` it is the slide's one click. See [animate](#animate). |

Every number is a fraction of the canvas, never an inch. A `box` that leaves the
canvas is an error saying so, which is what catches inches pasted in from a
measured deck.

**Naming a colour is a claim the compiler checks.** A `pair:` or an `ink:` is
measured against what the slide *actually painted* under that band — the panel, the
photograph, the template's own artwork — and a line that does not clear the ratio
its size needs is an error rather than a colour quietly moved:

```
slide 1: chrome 'title' is inked FFFFFF from 'page', which reads at 1.00:1 on the
FFFFFF this slide paints — below 3.0:1. Choose a colour that suits this background,
or place a panel behind the line.
```

Leave both out and the ink is free to move to whatever reads where the line landed.

#### A kicker's colour

A `kicker:` comes out in the [emphasis colour](#emphasis-in-text) of its slide's background, so the
label stands apart from the title under it. Where that colour does not read at 4.5:1 on what the
kicker landed on — a photograph, a panel, a template's artwork — the kicker takes the slide's ink,
as a title does, however large it is set. To keep one plain, name its ink:

```yaml
kicker: STEP 2
title: Say what a camera would have seen
chrome: {kicker: {ink: ink}}
```

On `inverse` the plain ink is `inverse-ink`. A theme's own `chrome:` block takes the same
line for every kicker in the decks it builds, and a slide whose background that ink does not read
on is refused until it names its own.

Two behaviours follow from giving a line an `at:`:

- **It stops pushing the body down.** Only stacked lines set the content band's
  top, so a title in the right-hand columns sits *beside* the body rather than
  above it, and a title on a colour panel sits *over* it. The band still never starts
  above the theme's `body_top` ([`placement.md`](placement.md)): moving every line out of
  the stack frees no depth above that.
- **It gets a frame of its own**, which is what lets it carry an `anchor`. Setting
  `anchor` on a field with no `at:` is an error: the stacked lines share one frame,
  so there is nothing of its own to anchor in.
- **`cols:` alone is not enough.** It narrows the line's measure and keeps it in the
  stack, still pushing the body down. Add `rows:`, or write a `box:`, to take it out. A
  `box:` holding a title should write `h: auto`: a fixed depth measured on one theme is too
  shallow on a theme with a larger rung, and the build refuses it there.

Chrome that touches a placement is drawn above it — that is what makes a reversed-out
title on a `panel` work. Chrome that touches none is read before the body:

```yaml
title: Reversed out of a panel
chrome:
  title: {at: {box: {x: 9%, y: 36%, w: 30%, h: 20%}}, pair: accent-3}
place:
  - at: {box: {x: 0%, y: 0%, w: 45%, h: 100%}}
    bleed: true
    panel: {pair: accent-3}
```

`examples/title-treatments.deck.yaml` builds six treatments from these keys —
flush-left rail, canvas-centred, hero cover, offset column, on a panel, and
right-aligned — and is the fastest way to see the geometry.

### `background`

A background names **any pair the theme's palette declares**, or an image.

| Value | What is painted |
|---|---|
| `page` (or omitted) | The template's own surface, kept as it is — its colour, or its background art. Painted only where the template shows something other than what `page` promises. Text takes the `page` pair. |
| `inverse` | The `inverse` pair's background colour, full bleed, with the theme's `marks.inverse` art laid over it if it has any. Text takes the `inverse` pair. |
| `accent-1`, `surface`, … | That pair's background colour, full bleed. Text takes that pair, so an accent nothing readable sits on is rejected rather than drawn. |
| `{image: cover.png}` | The same painted surface, with your image over it. Resolved like any deck image: beside the deck spec first, then beside the theme's template, then out of the template's own `ppt/media/`. A relative name may not climb out of those directories with `..` — that name stays inside none of them — though an absolute path is still taken as written. Text takes the `inverse` pair. |

The background is what decides the slide's colour pair, and a pair is contrast-checked when the theme loads. Ink and surface always come from the same validated pair, so a slide cannot end up with white text on a white surface.

**For a section opener, reach for the brand's accent before `inverse`.** A template's
own colours live in its accents; the darkest slot of a `clrScheme` is pure black on
seven of the eleven sample templates, and not one of them uses black as a surface — and on
a dark template `inverse` is the light slide. The deck `bin/run new` writes opens and closes
on `inverse` because every theme guarantees a readable `inverse` pair, where an accent's pair
may be refused; once you have seen your theme, move its openers to an accent.

---

## Placing components with `place:`

A placement is a mapping carrying `at:` plus **exactly one** component key. Zero component keys, or two, is an error naming the slide and the placement number.

```yaml
place:
  - at: {cols: left-half}
    chart: {kind: column, data: [...]}
  - at: {cols: right-half}
    bullets: {items: [one, two]}
```

`at:` takes one of:

| Form | Meaning |
|---|---|
| `{cols: <name>}` | A named fraction of the content width: `full`, `left-half`, `right-half`, `left-third`, `mid-third`, `right-third`, `left-two-thirds`, `right-two-thirds`. |
| `{cols: <name>, rows: <name>}` | Also bounded vertically: `band` (the whole band), `top-half`, `bottom-half`, `top-third`, `mid-third`, `bottom-third`, `top-two-thirds`, `bottom-two-thirds`. |
| `{cols: {from: N, to: N}}` | An exact span, where no fraction names it. Half-open indices into the theme's `columns:`; `rows:` takes the same form over its `rows:`. |
| `{below: <id>}` | Under the placement with that `id:`, and as wide as it: [One thing below another](#below--one-thing-below-another). Placements only: a slide's own lines, a theme's and a `split:` do not hang. |
| `{below: <id>, column: <words>}` | Under one column of a `table`, named by the words of its cell in the table's first row. |
| `{below: <id>, cols: …}` | Under it, across the grid. `cols:` takes any form above. |
| `{box: {x: 0%, y: 10%, w: 100%, h: 20%}}` | The escape hatch: percents of the canvas. May start off the edge. |

`rows:` never stands alone except on a `split:`, whose `at:` defaults to the full width: a
full-width band is `{cols: full, rows: {from: 9, to: 12}}`.

### `split:` — a row of equal things

A row of four cards is four placements only because someone wrote four spans. State
the band once and let the compiler divide it:

```yaml
place:
- at: {rows: {from: 1, to: 7}}
  split:
  - card: {heading: ellipse, body: "A disc, sized off its placement."}
  - card: {heading: card, body: A rounded rect with a heading.}
  - card: {heading: connector, body: A line joining two placements.}
  - card: {heading: rule, body: "A divider, weighted off the theme."}
```

Each child is an ordinary placement — any component, plus `id:`, `align:`, `anchor:` —
**without an `at:`**, because the band gives it its rectangle. Add a fifth and nothing
else changes; with hand-written spans you would redo all four.

`at:` is optional and defaults to the whole content width, so a `split:` usually says
only how deep it is. Narrow the band with `cols:` when it should not span everything.

A child may take more than one share with `span:`:

```yaml
- split:
  - span: 2
    card: {heading: Twice as wide}
  - card: {heading: One}
  - card: {heading: One more}
```

Where the shares divide the column grid evenly, they *are* column spans — a four-way
split lands exactly where `{from: 0, to: 3}`, `{from: 3, to: 6}` and the rest would.
Where they do not — five across twelve columns — the band's width is divided evenly
instead, which is the only way to say "five across" at all.

`split:` does not nest, and it divides columns, not a `box:`. A grid of cards is one
`split:` per row.

### `below:` — one thing below another

Say what a thing goes under, and its position follows from that:

```yaml
place:
  - at: {cols: full}
    id: week
    anchor: middle
    align: center
    table: {rows: [[Mon, Tue, Wed, Thu, Fri]], rules: grid, body_pair: surface}
  - at: {below: week, column: Wed}
    id: edit
    card: {heading: Edit}
  - at: {below: edit}
    id: proof
    card: {heading: Proof, pair: inverse}
  - connector: {from: edit, to: proof, arrow: end}
  - at: {below: proof, cols: full}
    prose: {paragraphs: ["Two jobs fall on Wednesday, so one waits for the other."], rung: subtitle}
```

**Do** use it for whatever belongs to something else on the slide: cards under a table's
columns, a chain, the line that says what a figure means. Nothing has to be counted, and a
theme with larger type moves everything along. Use `cols:` and `rows:` for what stands on its own.

**How deep it is.** A `card` is as deep as its words and icon need, an `equation`, a `table` and
`prose` as the lines they set, `callouts` as its rows, and an `ellipse` as it is wide. Hung cards that start
at the same height all take the depth of the deepest, so a row of them comes out even. Every other
component takes the rest of the slide, so nothing can hang below it.

**The gap** is one gutter under a table and two under anything else, which leaves room for an
arrow. On a slide with too little room the build can close the gaps to one gutter.

**What it hangs from** may be on the grid, in a `box:`, a child of a `split:`, or hung itself, and may be written
after it. A `table`, an `equation`, `callouts` or `prose` with something below it ends where its
content ends. Anything else on the grid or in a `box:` ends at the foot of its placement, so give a
`card` or a `chart` its `rows:`; without them it runs to the bottom of the slide and nothing fits below.

**A column gives up a little of its width**, at most a gutter, so that cards in neighbouring
columns do not touch. Where a word or a disc's label is refused as too wide for its column, widen
the column with the table's `widths:`, or take columns out of the table.

**`anchor: middle` on the table moves the whole group.** It goes on the placement everything hangs
from, when that is a `table`, an `equation`, `callouts` or `prose`, and it shares out the room that
placement was given. When something in the group takes the rest of the slide there is nothing to
share out, and the group stays at the top.

Quarters have no name on purpose. Every quarter in a real deck is one of N equal
things across a row, and the spans for that are what `{from:, to:}` is for — or
name the thirds and halves you actually mean.

Both divisors are the theme's and visible in it: `scale.columns` and `scale.rows`,
each 12 by default. A name a grid cannot divide evenly — thirds on a 10-column
theme — is an error telling you to state the span outright, rather than rounding
two "thirds" to different widths on the same slide.

### The keys beside `at:`

All of them are optional, and so is `at:` on a `connector`, which goes where its two ends are, and
on a placement that says `bleed: true`, which then takes the whole slide.

| Key | What it does |
|---|---|
| `id:` | Names the placement, so that another can hang below it, join to it or reveal it. |
| `align:` | `left`, `center` or `right`: how the component's words are set across the rectangle. On a `card`, across the plate. |
| `anchor:` | `top`, `middle` or `bottom`: where the component sits in a rectangle deeper than it is. On a `card`, where the words and icon sit inside the plate. On a `table`, an `equation`, `callouts` or `prose` at the top of a group, where [the whole group](#below--one-thing-below-another) sits. |
| `animate: none` | Keeps the placement on screen while the rest of the slide builds. See [animate](#animate). |
| `reveals:` | The `id:` of a placement that stays hidden until this one is clicked. See [reveals](#reveals). |
| `goto:` | A click on it jumps to another slide. See [goto](#goto). |
| `morph:` | Pairs it with the placement of the same name on the next slide. See [transition](#transition). |
| `bleed: true` | It is meant to run off the slide's edge, or to have other placements over it. Refused beside `below:`. |

**`id:` also names the shapes.** Every shape the build draws is named for the placement that drew it, in the manifest and in the `.pptx` — `s7.p2.card#1` for the second placement on slide 7, `s7.hero.card#1` where you wrote `id: hero`. Each `split:` child is numbered as a placement of its own, so the `callouts` after a two-card `split:` is `p3` in its name though an error message calls it placement 2. PowerPoint keeps those names through a hand-edit, so they are what tie an edited deck back to this file. A number moves when a placement is inserted above it; an `id:` does not. See [what the manifest records](qa.md#what-the-manifest-records).

**Which components fill, and which hug.** `card`, `panel`, `versus` and `chart` stretch
to whatever rectangle the placement gives them; `bullets`, `callouts`, `stats`, `flow`,
`table` and `code` size to their content and leave the rest of the placement empty. The
split decides which lever you reach for: bound a *filling* component with `rows:` or it
swallows the band, and settle a *hugging* one with `anchor:` or its slack piles up below.
A `card` that [hangs](#below--one-thing-below-another) fills nothing: it is as deep as its words.

`align` moves type inside the frames a component draws. **`anchor` moves the component itself**: a component sized to its content leaves slack in its placement, and `middle` or `bottom` distributes that slack instead of piling it below — the difference between a slide that reads airy and one that reads unfinished. The default, `top`, moves nothing. `bullets` with a `heading:` is the exception: the heading stays at the top, and only the list moves, in the room below it. A `card` fills its placement and so has no slack to move. A `bleed: true` placement is never settled: a declared overrun is the author overriding geometry on purpose. A component that already places itself, like `ellipse`, measures as correct and is left alone. A component that sets no text of its own — `chart`, `connector`, `document`, `panel` — refuses them rather than ignoring them; `callouts` refuses `align` because its rows are set flush against the dot rail, and `rule` refuses whichever of the two would move it along the axis it already spans.

`ellipse` is the one exception: its shape *is* its content, so `align`/`anchor` position the disc inside the placement.

A `cols:` span without `rows:` fills the content band top to bottom. The 12 rows divide **that band**, not the canvas: a row never reaches above where the body starts or below the bottom margin. Columns have a gutter between them and rows have none, so two placements in neighbouring rows touch. Where they should not, leave a row empty between them, or [hang one below the other](#below--one-thing-below-another).

The compiler rejects a spec whose placements collide. Two placements that share a column, or one that falls outside its bounds — the content band for a `cols`/`rows` placement, the canvas for a `box:` — is an error naming both, so a slide either lays out cleanly or fails, never overprints. What hangs is checked once everything has its place: it may not run past the bottom margin, or past the canvas in a chain that starts from a `box:`. `bleed: true` exempts a placement from those checks; that is how a full-canvas image is expressed. (A declared `bleed:` carries into QA too: it exempts those shapes from the `bounds` check, because leaving the canvas is the instruction. `reserved` still measures them unless the geometry is genuinely full-bleed — at the origin and at least slide-sized. See [`qa.md`](qa.md).)

A theme's `reserve:` regions are handled differently, because a brand logo corner would otherwise make `cols: full` an error on every slide. A `cols:`/`rows:` placement that reaches into a reserved region is **narrowed** to clear it, keeping a gutter's clearance — so a full-height placement gives up the columns the region reaches into, while one bounded by `rows:` above the region keeps the full width. A `box:` is never narrowed; you stated the geometry outright, so hitting a reserved region is an error naming the region. Nor is what hangs in a `column:` or takes its width from what it hangs below, since narrower it would no longer line up; with `cols:` it is narrowed like any other.

---

## Components

**The component's name is the key** inside a `place:` entry. There is no `body:` wrapper
and no `type:` field.

Pick one from this table and read its section in
[`docs/components.md`](components.md) — the fields, the defaults and a worked example
are all there. `chart` is the exception: its block is a wire format rather than a field
list, so it stays on this page.

| Component | What it draws |
|---|---|
| [`bullets`](components.md#bullets--a-column-of-bulleted-lines) | A column of bulleted lines, optionally split across columns. |
| [`callouts`](components.md#callouts--a-mark-beside-a-heading-and-a-line-of-copy) | Rows of a heading and a line of copy, each beside a dot or an icon. |
| [`stats`](components.md#stats--a-row-of-big-number-tiles) | A row of big-number tiles, up to four across. |
| [`table`](components.md#table--a-real-editable-powerpoint-table) | A real, editable PowerPoint table: spans, banding, rules, per-column alignment. |
| [`panel`](components.md#panel--a-filled-block-behind-other-content) | A filled colour block. It carries no text; a chrome line supplies that. |
| [`code`](components.md#code--a-monospace-listing) | A listing on a themed plate — real text, no browser. |
| [`equation`](components.md#equation--one-display-equation) | One display equation from a LaTeX subset, written as Office Math with one line of text as its fallback. |
| [`prose`](components.md#prose--paragraphs-or-a-line-under-the-body) | Paragraphs at a capped, readable measure; `cite:` makes them a quotation. With a `rung:`, a line of any size the theme has, such as the sentence under a table. Also the free-standing label — a street name, a legend line. |
| [`swatches`](components.md#swatches--the-themes-own-palette) | A chip per palette role, labelled with the hex it resolved to. |
| [`grid`](components.md#grid--the-themes-own-geometry) | The theme's columns, and any region a placement must avoid. |
| [`ellipse`](components.md#ellipse--a-disc-a-badge-a-dot-a-step-number) | A disc — a badge, a dot, a step number — with an optional label in it. |
| [`card`](components.md#card--a-rounded-plate-with-a-heading-a-line-of-copy-and-an-icon) | A rounded plate carrying a heading, a line of copy and an icon. |
| [`flow`](components.md#flow--a-run-of-steps-joined-in-order) | A run of steps as plates on a rail, numbered and joined in order. |
| [`connector`](components.md#connector--a-line-joining-two-placements) | A line between two placements, attached by their `id:`. |
| [`rule`](components.md#rule--a-divider) | A divider, horizontal or vertical. |
| [`nav`](components.md#nav--the-decks-sections-with-the-one-you-are-in-marked) | The deck's sections in a band, with the one you are in marked. |
| [`icon`](components.md#icon--a-vector-mark) | A vector mark, drawn as real geometry rather than a pasted picture. |
| [`image`](components.md#image--a-photograph-and-any-text-reversed-out-of-it) | A photograph, and any words set on it so that they read. |
| [`video`](components.md#video--a-movie-shown-as-its-poster) | A movie embedded in the deck, shown as its poster frame. |
| [`document`](components.md#document--a-real-markdown-file-rendered) | A real markdown file, rendered into a window card. |
| [`fanout`](components.md#fanout--one-call-and-the-work-it-sets-off) | One call, and one branch per consequence. |
| [`versus`](components.md#versus--two-magnitudes-either-side-of-a-glyph) | Two values either side of a glyph — magnitudes sized in proportion, or words at an even split. |
| [`diverge`](components.md#diverge--signed-bars-either-side-of-a-centre-rule) | Signed bars either side of a centre rule. |
| [`chart`](components.md#chart--a-real-editable-powerpoint-chart) | A native OOXML chart. Its block is [documented below](#the-chart-block). |

A placement carries exactly one of them. When none of them fits, register your
own — [Adding a component the spec cannot express](#adding-a-component-the-spec-cannot-express).
The mistakes that section does not cover, and the checklist for promoting a
deck-local component into the library, are [`docs/extending.md`](extending.md).

---

## The chart block

### The block's own fields

| Field | Required | What it does |
|---|---|---|
| `kind` | **yes** | Which chart to draw. One of the [29 kinds](#all-29-chart-kinds). |
| `data` | **yes** | The datapoints, one row per point. Non-empty list. |
| `alt` | no | What a screen reader says in place of the chart — the claim it makes, since a screen reader does not read a chart's data. Without it, or `decorative`, `qa` warns. |
| `decorative` | no | `true` marks the chart for a screen reader to skip. Refused beside `alt`. |
| `unit` | no | A unit on every data label — `%`, `k`, `pt`. A currency sign (`$`, `£`, `€`, `¥`, `₹`) is written *before* the number, everything else after. **Category-shaped kinds only**; an XY or bubble row has no single unit to carry, and one written there is accepted and does nothing. Written into the number format as a literal, so `36` reads `36%` without Excel's `%` code multiplying it by a hundred. The **value axis takes the same format**, so the scale and the values it frames agree. Ignored on the `*-stacked-100` kinds, whose axis is already a percentage. |
| `decimals` | no | How many decimal places the data labels print, 0 to 6. Omit it and the places are read off the data — a series of `11.2, 9.6` labels to one place, whole numbers to none — so this is only for overriding that: `0` rounds a noisy series to whole numbers, a larger number pads to a fixed width. |
| `labels` | no | Which named series print their data labels — a mapping of series name to `true` or `false`. Reach for it when a flat reference series would otherwise stamp the same number over every point: `labels: {Platform average: false}` keeps the line, its colour and its legend entry, and drops only its labels. Every series prints them by default and `true` is that default written out, so this key only ever takes labels away. It needs named series, which means `values:` rows — the `value:` shorthand and the xy/bubble kinds have one unnamed series and refuse it. |
| `y_min` / `y_max` | no | Pin the value axis. Set them to stop auto-scaling from making a 12-point move look like a 90-point one. |
| `caption` | no | A line set under the chart — the source, the sample, what it leaves out — in the caption rung and the muted ink. It takes its height from the placement; more than half is refused. A link in it is kept. See [`components.md`](components.md#chart--a-real-editable-powerpoint-chart). |

```yaml
chart:
  kind: bar
  unit: "%"          # labels and the value axis read 36%, 64% — not 3600%
  data:
    - {category: Urban, value: 36}
    - {category: Rural, value: 64, highlight: true}
```

A flat reference series repeats one number at every point, which says nothing after the
first. `labels:` drops that series' labels and keeps everything else about it:

```yaml
chart:
  kind: line-markers
  unit: "%"
  labels: {Platform average: false}   # the reference line keeps its line, drops its labels
  data:
    - {category: Jan, values: {Your store: 11.2, Platform average: 7}}
    - {category: Feb, values: {Your store: 9.6, Platform average: 7}}
```

No other field is accepted. There is no `colour`, no `legend`, no `title` inside the chart block — the slide's own `title:` is what names the chart, the legend appears by itself once there are two series, and colour is the theme's business.

### `data:` — one row per datapoint

**Every datapoint is one row.** A row carries its own label, its own numbers, and its own settings. Nothing is positional; nothing needs counting.

Three row shapes exist, chosen by the `kind:`.

#### Category rows — 22 of the 29 kinds

```yaml
chart:
  kind: column
  data:
    - {category: Q1, value: 12}
    - {category: Q2, value: 34}
    - {category: Q3, value: 58}
    - {category: Q4, value: 91, highlight: true}
```

| Row property | Required | What it does |
|---|---|---|
| `category` | **yes** | The x-axis label, or the wedge name on a pie. |
| `value` | one of the two | A single number, for a one-series chart. |
| `values` | one of the two | A mapping of series name to number, for a multi-series chart. |
| `highlight` | no | `true` marks this row: it keeps its colour and every other mark recedes, so nothing else on the plot shares its fill. How the rest recede is in the `highlight:` section below. `true` or `false` only — not a number. |

**`value:` is the single-series shorthand.** Use it when there is only one number per category:

```yaml
data:
  - {category: Q1, value: 12}
  - {category: Q4, value: 91}
```

**`values:` names each series.** The series names, and their order, come from the **first row's** `values` keys. Every row after it must carry exactly that same set — no more, no fewer:

```yaml
data:
  - {category: Q1, values: {Ads: 20, Organic: 15}}   # ← defines the series
  - {category: Q2, values: {Ads: 28, Organic: 22}}
```

Mixing `value:` and `values:` within one chart is an error. Pick one for the whole chart.

A legend appears automatically when there is more than one series, and not before.

#### XY rows — the 5 `xy-scatter*` kinds

No categories. The row carries its own coordinates:

```yaml
chart:
  kind: xy-scatter
  data:
    - {x: 1.2, y: 4.5}
    - {x: 2.4, y: 8.1}
    - {x: 4.8, y: 15.2}
```

| Row property | Required | What it does |
|---|---|---|
| `x` | **yes** | Horizontal position. |
| `y` | **yes** | Vertical position. |
| `highlight` | no | Refused on these kinds — see the note below. |

`category` on an xy row is an error, and so is `x`/`y` on a category row. The message names both the row and the kind.

#### Bubble rows — the 2 `bubble*` kinds

Same as xy, plus a third number:

```yaml
chart:
  kind: bubble
  data:
    - {x: 1.2, y: 4.5, size: 30}
    - {x: 2.4, y: 8.1, size: 55}
    - {x: 3.9, y: 12.0, size: 18, highlight: true}
```

| Row property | Required | What it does |
|---|---|---|
| `x` | **yes** | Horizontal position. |
| `y` | **yes** | Vertical position. |
| `size` | **yes** | The bubble's area. Must be greater than zero. |
| `highlight` | no | `true` keeps this bubble in the first accent and mutes every other bubble. |

### `highlight:` — where it shows and where it doesn't

`highlight: true` marks one row, and the chart makes that row the only mark in its colour. **At most one row per chart may set it**; two is an error naming both rows.

| The chart | The marked row | Every other mark |
|---|---|---|
| One series: a bar, column or bubble kind | The first accent | The theme's `muted` role, or a fade of it if `muted` itself carries no readable label |
| Several series, clustered or stacked | Each series' own colour | Its series colour, faded toward what the chart sits on |
| A pie or doughnut | The first accent | Two fades of that same accent toward what the chart sits on, alternating |

One series takes a single grey, because a second hue would read as a second category.
Several series fade instead of going grey, so each keeps the hue its legend shows and a
stacked column keeps its segments apart. A pie fades its own marked accent instead of a
grey, because its wedges touch the page itself at the rim, not just each other — alternating
two depths keeps that same rule for two wedges in a row. None of the three needs more than
the first accent, and a pie never reads the theme's `muted` role at all. A fade a label
cannot read on — `muted` unfaded, or a fade that lands on a mid-tone — is never used
outright: it fades toward the ground until one does, and a pie's own fade additionally
never gives up more ground contrast than standing off the ground itself requires.

It only shows on kinds whose datapoint is a filled shape:

- **Visible:** the six bar/column kinds, the four pie/doughnut kinds, and both bubble kinds.
- **Refused:** every `line*`, `radar*`, `xy-scatter*` and `area*` kind. On those, a datapoint is drawn as a stroke, a marker, or one continuous band — there is no per-point shape to recolour, so the build fails rather than accepting a setting it cannot honour. The message lists the kinds that can.

To draw attention on a line or area chart, use the slide's title and `animate:` instead.

---

## All 29 chart kinds

Twenty-two take category rows; five take xy rows; two take bubble rows.

### Category rows

| `kind:` | Reach for it when |
|---|---|
| `column` | The default. One value per category, compared side by side. |
| `bar` | Same as `column`, horizontal — use it when the category names are long. |
| `column-stacked` | Parts of a total per category, in absolute numbers. |
| `column-stacked-100` | Parts of a total per category, as percentages of each column. |
| `bar-stacked` | Horizontal parts of a total. |
| `bar-stacked-100` | Horizontal parts of a total, as percentages. |
| `line` | A trend across an ordered axis, where the shape matters more than each point. |
| `line-markers` | The same trend, with a dot on each point so individual values read. |
| `line-stacked` | Cumulative lines. Rarely the clearest choice — prefer `area-stacked`. |
| `line-stacked-100` | Cumulative lines as percentages of each category. |
| `line-markers-stacked` | Cumulative lines with a dot per point. |
| `line-markers-stacked-100` | Cumulative percentage lines with a dot per point. |
| `area` | A trend where the magnitude under the line is part of the point. |
| `area-stacked` | How a total splits between parts, over time. |
| `area-stacked-100` | The same split as a share of 100% at every step. |
| `radar` | Several dimensions of one profile at once, drawn as an outline. |
| `radar-filled` | The same profile filled in. Good for one series, muddy for several. |
| `radar-markers` | The outline with a dot at each dimension. |
| `pie` | Shares of a single whole. Keep to four or five wedges. |
| `doughnut` | The same shares with a hole in the middle; reads a little lighter. |
| `pie-exploded` | Wedges pulled apart from each other. |
| `doughnut-exploded` | The same, with a hole. |

Pie, doughnut and their exploded variants have no axes, and label each wedge with its category name instead of relying on a legend.

Their wedges take the theme's accents in turn, and no two touching wedges share a colour:
when there are more wedges than accents, the last wedge skips the colour of the first. Where
the accents hold too few distinct colours for that, a wedge takes a tint or shade of an
accent that stands clearly apart from both its neighbours.

### XY rows

| `kind:` | Reach for it when |
|---|---|
| `xy-scatter` | Correlation between two numbers. Points only, no connecting line. |
| `xy-scatter-lines` | The points joined in row order by straight segments. |
| `xy-scatter-lines-no-markers` | The joined path alone, without its points. |
| `xy-scatter-smooth` | The points joined by a curve. |
| `xy-scatter-smooth-no-markers` | The curve alone, without its points. |

Scatter kinds carry no data labels — the numbers do not print beside the points. Use `bubble` if you need labelled points.

### Bubble rows

| `kind:` | Reach for it when |
|---|---|
| `bubble` | Three numbers per point: two positions and a magnitude. |
| `bubble-3d` | The same, written as a 3-D bubble chart. PowerPoint shades it as a sphere; LibreOffice and Keynote draw it flat, same as `bubble`. |

---

## animate

`animate:` is a slide field, not a component field. It controls how the slide's placements arrive on click.

| Value | What happens |
|---|---|
| `none` | Nothing animates. Same as leaving `animate:` out. |
| `together` | One click reveals every placement on the slide at once. |
| `one_at_a_time` | One click per group: one bullet (or one column, when a list has several), one callout row, one stat tile. |
| `by_category` | **Charts only.** The first click shows the axes and gridlines; each click after adds one category — Q1, then Q2, then Q3. Four categories are five clicks. |
| `by_series` | **Charts only.** The first click shows the axes and gridlines; each click after adds one series — all of Ads, then all of Organic. |

```yaml
section: Spec
title: Adoption climbs every quarter
animate: by_category
place:
  - at: {cols: full}
    chart:
      kind: column
      data:
        - {category: Q1, value: 12}
        - {category: Q4, value: 91, highlight: true}
```

What counts as a group for `one_at_a_time`:

| Component | One click reveals |
|---|---|
| `bullets` | One bullet in a single-column list, one column in a list with several; the heading rides with the first. |
| `callouts` | One row — its dot and its text together. |
| `stats` | One tile; the caption rides with the last tile. |
| `card` | The whole card — plate, icon and words. |
| `table` | The whole table; it does not build row by row. |
| `flow` | One step, with the join into it. |
| `versus`, `diverge` | One side, or one bar's row. |
| `code` | The heading, then the plate. |
| `document` | The whole card — it is a single group. |
| `chart` | The whole chart — it is a single group. |
| `prose`, `panel`, `ellipse`, `icon`, `equation`, `image`, `video` | The whole placement. |

`by_category` and `by_series` need a chart that builds: on a slide with none, or whose only chart is `animate: none`, they are an error. The chart builds first; every other placement on the slide follows it, one group per click as under `one_at_a_time` — the bars, then the conclusion they support. Any value outside these five is an error listing all five. With several placements on a slide, `one_at_a_time` clicks through all of their groups in placement order.

**Keeping one placement still.** `animate: none` on a placement leaves it on screen when the slide arrives and out of the build, whatever the slide's own `animate:` is — the empty table a worked example fills in, the question a recap's answers follow, the note beside a chart that builds:

```yaml
animate: one_at_a_time
place:
  - at: {cols: full, rows: {from: 0, to: 3}}
    animate: none                 # the slots are there from the start
    table: {header: ['0', '1', '2', '3'], rows: [['', '', '', '']]}
  - at: {cols: left-half, rows: {from: 4, to: 9}}
    card: {heading: cat, body: slot 0}     # click 1
  - at: {cols: right-half, rows: {from: 4, to: 9}}
    card: {heading: dog, body: slot 2}     # click 2
```

It takes only `none`. On a slide that does not build it has nothing to keep out of and is an error, as it is on a placement `reveals:` hides.

A slide's chrome is on screen when the slide arrives, whatever `animate:` says. That is what lets a claim land a beat before its evidence. For the other order — evidence first — there are three ways, cheapest first: title the slide with the question and put the answer in the placement that builds last; make the claim the title of the next slide, carrying the evidence over with `transition: morph` (see [transition](#transition)); or give the claim line a frame of its own with `build: last` (see [Moving the chrome](#moving-the-chrome)), which arrives after everything else.

A slide carries **one** animation timeline. Two charts on one slide both asked to build is an error naming the collision — give one a slide of its own, or drop it to `together`.

How a beat *looks* is the theme's, not the spec's: `motion.stagger_ms` cascades whatever a single click reveals — the whole slide under `together`, one group's parts under `one_at_a_time`. See [`theme.md`](theme.md#motion).

The old `reveal:` field is gone. `reveal: per-item` is now `animate: one_at_a_time`; `per-category`/`per-series` are `by_category`/`by_series`; `all`/`none` are `together`/`none`.

> LibreOffice renders the *final* state of a slide, so `bin/run render` shows every animated shape as visible. It cannot show a build mid-reveal. Only real PowerPoint confirms an animation opens without a repair prompt.

Every value above is confirmed at playback in real PowerPoint. **Keynote is the exception: it does not play `by_category`/`by_series`** — the chart arrives whole. For a Keynote audience use `together`, or split the categories across slides. Two builds are written but unchecked in PowerPoint: a chart build followed by other placements on one timeline, and a chrome line with `build: last`. Both validate against the schema; neither has been played.

---

## transition

`transition:` is a slide field with two legal values: `none` and `morph`.

```yaml
title: A new act begins
transition: none      # arrive on a hard cut, refusing the theme's transition
```

**A transition belongs to the slide it arrives at** — it describes how the show moves
*to* this slide from the one before it, not away from it. Reading it the other way puts
every transition in a deck one slide out.

**`morph` asks PowerPoint to glide what two slides share.** The slide's transition is written
as PowerPoint's Morph, with a fade as its fallback for a reader without Morph. Give a
placement `morph: <name>` on this slide and on the one before, and both are written with the
same shape names, which is how Morph pairs one with the other. The two placements must be the
same component, and a `chart` cannot take `morph:`. A `split:` child takes its own `morph:`,
so each card of a row can move on its own. A shape that enters a sequence part-way
carries its name from the slide it first appears on, so it can pair with the next one; `qa`
reports a new name as `morph-unpaired` only when a name from the slide before has gone at the
same time, which is what a renamed shape looks like. A placement in the slide's `animate:`
build is written hidden until its click, so it has nothing to arrive as when the slide lands:
on a slide that morphs and builds, give each `morph:` placement `animate: none` so it glides
in, and let the rest build. The speed is the theme's. Playback in PowerPoint is unchecked;
see [`motion.md`](motion.md).

**The evidence, then the claim.** The commonest teaching use of Morph: title the evidence
slide with the question, and make the claim the next slide's title, with the evidence carried
over and moved aside. The room sees the bars before it is told what they mean.

```yaml
title: Did the new intake change who died?
place:
  - at: {cols: full}
    morph: evidence
    card: {heading: Southwark & Vauxhall 315, body: Lambeth 37 · rest of London 59}
---
title: The water company predicted who died
transition: morph
carry: previous           # the evidence card comes along...
place:
  - at: {cols: left-half}
    morph: evidence       # ...and this is where it moves to
    card: {heading: Southwark & Vauxhall 315, body: Lambeth 37 · rest of London 59}
  - at: {cols: right-half}
    callouts: {items: [{head: Eight and a half times Lambeth's rate}]}
```

**`carry: previous` names only what changes.** It starts the slide from the slide before's
`morph:` placements, in their order. A placement here with the same `morph:` name replaces its
copy in that position; one with a new name, or none, follows; `drop: [name]` leaves a copy
behind, and a placement here under a dropped name follows as one of this slide's own. Chrome, `background:` and `animate:` are never carried. A carried copy is on screen
when the slide lands — on a slide that builds it is written `animate: none`, and any `reveals:`
is left behind — so it glides in
and only what this slide adds waits for a click. A build-up of five shapes is
five short slides rather than five copies of the picture. With nothing to carry — the first
slide, or one before it naming nothing — it is an error.

**Something that hangs is placed again on every slide**, from what is on that slide. A card added on the
next one can move the ones that came along: a deeper card deepens its row, a group with `anchor: middle`
moves as it grows, and a slide that runs short of room closes its gaps. Morph shows each as movement. Leave
`anchor:` off the placement they hang from to hold a run still, and give a carried placement
whatever it hangs from, or it is refused.

Morph earns its place five ways, each one a picture that changes rather than a list that
grows: a shape **enters** (one new name per slide), is **emphasised** (grown or recoloured),
is **demoted** (shrunk aside to make room), the picture is **rearranged** (the same shapes in
new places), or the **title swaps** while the evidence stays. A morph sequence is also the one
motion the contact sheet shows beat by beat — every slide of it is complete on its own, so a
reader without Morph sees a fade between whole pictures.

Which transition a deck uses is the theme's (`motion.transition` in
[`theme.md`](theme.md#the-decks-transition)), for the same reason a deck never sets a
colour: every deck on the brand should move the same way. A slide naming any other
value is an error pointing at the theme.

Leave it out and the slide takes whatever the theme says — `base` fades, fast — which, for
a theme with no `motion.transition`, is no transition at all.

> A still render cannot show a transition: `bin/run render` produces identical images
> with and without one, and `deckwright qa` never sees it. Only presentation mode does.

---

## reveals

`reveals:` is a **placement** field. It keeps that placement hidden until the placement
it names is clicked.

```yaml
place:
  - at: {cols: left-half}
    id: question
    card: {heading: "What broke?"}
  - at: {cols: right-half}
    reveals: question      # hidden until the card above is clicked
    card: {heading: The cache key never invalidated}
```

The trigger needs an `id:`; `reveals:` names it. Unlike `animate:`, this spends **no
slide advance** — you click the trigger itself, in any order, and the slide never moves
on. Every shape that placement drew is a trigger, so a card's icon and its words work as
well as its plate; there is no margin you have to hit. Good for a question you want to
sit with before the answer lands — when you present with a mouse. A clicker or an arrow key
advances the slide, as a click away from a trigger does, so in a talk given from a clicker
hold the answer back with `animate: one_at_a_time` and placement order instead.

A slide carries one animation timeline, so `reveals:` and `animate:` cannot share one —
asking for both is an error naming the collision. Naming an id no placement on the slide
carries, or naming itself, is likewise an error listing the ids that do exist. A `video` may be
what a `reveals:` shows, never what it names: a movie has a click action of its own.

> Like every build, this is invisible to `bin/run render` — the shape is drawn in its
> final state. Only presentation mode shows it held back.

---

## goto

`goto:` is a **placement** field. Clicking anything that placement drew, in the show,
jumps to another slide.

```yaml
---
title: Agenda
place:
  - at: {cols: left-half}
    goto: appendix          # the slide whose id: is appendix
    card: {heading: The numbers, body: In the appendix}
  - at: {cols: right-half}
    goto: next
    icon: {name: arrow_forward, alt: Next slide}
---
id: appendix
title: Appendix
```

It takes a slide's `id:`, or a jump relative to the running show: `first`, `previous`,
`next` or `last`. A relative jump needs no id and still works when slides move, so it is
the one to reach for on navigation repeated across slides. Past either end of the deck it
does nothing.

Every shape the placement drew jumps, as with `reveals:`, so the whole card is the target.
The build refuses a `goto:` naming no slide, one naming the slide it is on, one on a `video`,
which has a click action of its own, and one on a placement another placement's `reveals:`
makes a trigger, since a click cannot both reveal and leave. `qa`'s
[`link`](qa.md#the-checks) check reads the saved file and reports a jump
to a slide the show no longer contains.

> A click action does nothing in `bin/run render`. LibreOffice's PDF keeps a relative jump
> as a link and drops a jump to a named slide, though it imports both.

---

## hide

`hide: true` writes the slide hidden: it stays in the file, PowerPoint and Keynote pass over
it in the show, and the presenter reaches it by a `goto:` jump or by unhiding it. A backup
slide reached by a click is the use, so a `goto:` may name a hidden slide.

```yaml
---
title: Pricing
place:
  - at: {cols: right-half}
    goto: workings
    card: {heading: How we got there, body: The workings}
---
id: workings
hide: true
title: The workings
```

Everything a deck does to a shown slide it does to a hidden one: it is built, rendered in
its place by `render` and checked by `qa`. Two things go by the show instead. A morph slide
pairs with the slide shown before it, skipping a hidden one between them, so the build's
morph checks and `qa`'s `morph-unpaired` compare those two; and `qa`'s `rhythm` leaves hidden
slides out of the runs it counts. `carry: previous` still copies from the document above.

The file's own properties count the hidden slides, the manifest records each as `hidden`,
`<deck>.content.md` and `<deck>.beats.md` mark it, `extract` drafts `hide: true` back, and
`diff` names a slide hidden or shown by hand since the build.

---

## Emphasis in text

Words between two asterisks are emphasised, in any line of copy a component sets and in a
title, a kicker or a subtitle:

```yaml
title: Count who died. *Ask what they had in common.*
place:
  - at: {cols: full}
    prose:
      paragraphs: ["The map shows *where* they lived. The pump was the question."]
```

They come out bold, in the **emphasis colour** of the ground the line sits on: the first of the
theme's accents, in order, that reads there at 4.5:1. Where none does, it is the accent nearest
to that, mixed towards the ink until it reads. The colour is the same at every size, and there
is no field to choose it: change it by changing the theme's accents.

- **The opening asterisk starts a word and the closing one ends a word**, so `5* hotels and 4*
  motels`, `a * b` and `**bold**` stay as typed, and so does an asterisk with no partner.
- **`\*` is an asterisk.** `\*so\*` draws `*so*`.
- **A mark can hold a link, or sit inside one.** `*see [the map](https://example.com)*` and
  `[*the map*](https://example.com)` both draw a linked phrase that is emphasised. It can run
  over a line break too.
- **Over a picture, or across the edge of a panel, the words are bold in the line's own ink**,
  as they are on a ground where no accent can be made to read: one colour would not read on all of it.
- **In a line that is bold already, in that same colour, the words look no different.** A kicker is
  such a line. `qa` says so as `emphasis-unseen`.
- **A `code` listing, an `equation` and `notes:` show asterisks as written.** `alt:` takes the
  words without them. A `document:` renders its own Markdown.
- **A chart takes no emphasis** outside its `caption:`. Its labels show asterisks as they are written.

Mark one phrase on a slide, the one the room should leave with
([`treatments.md`](treatments.md#what-the-room-can-read)). `extract` gives a line its asterisks
back only from the manifest of the build that drew it: [`cli.md`](cli.md#extract--a-draft-spec-out-of-any-deck).

---

## Links in text

Any line of copy a component sets can link part of itself, written the way Markdown writes
it:

```yaml
place:
  - at: {cols: full}
    prose:
      paragraphs:
        - Read [the setup guide](https://example.com/setup) before the workshop.
        - Questions go to [the team](mailto:team@example.com).
```

The words between the brackets are drawn and the address is not, so the line is measured
by its words. A link keeps the ink its line was given, contrast-checked like the rest of the
line, and is underlined so colour is not the only thing marking it. The address must be
`http://`, `https://` or `mailto:`; anything else is refused, since PowerPoint runs or opens
it as a local file. Titles, kickers and subtitles take links too.

- **`\[` keeps a bracket as text.** `\[1](see note)` draws `[1](see note)`. Brackets with a
  space in the parentheses are never a link, so ordinary asides need no escaping.
- **A link may run over a line break**, before a whole `http://`, `https://` or `mailto:` address.
  Other brackets that run over one are drawn as typed.
- **`code` shows markup as written.** A listing is literal, so Markdown in it stays Markdown.
- **A chart takes no links.** Its labels are drawn by the chart rather than set as runs, and
  a link written in a chart block, outside its `caption:`, is refused or drawn as typed.
- **Keynote draws a link in the template's own hyperlink colour.** PowerPoint (for Mac 16,
  confirmed) and LibreOffice draw the line's own ink as the build writes it; Keynote
  ignores it and uses the template's `hlink` slot, which `qa` checks against each linked
  shape's ground as `link-contrast`.

`extract` writes a linked run back as `[words](address)`, so a drafted spec keeps its links.

---

## Language

`lang:` on the deck, or on a slide over it, says which language the words are in. The build
writes the tag on each run of text it applies to: the slide's words, its table cells, its slide
number and its speaker notes.

```yaml
theme: brand
lang: en-GB
out: ../../out/q3/Q3 v1.pptx
---
title: Revenue is ahead of last year
---
lang: fr-FR
title: Le chiffre d'affaires dépasse celui de l'an dernier
---
lang: zh-Hans
kicker: Revenue
title: 季度收入超过去年同期
```

There are two kinds of tag, and each marks its own runs:

| Tag | What it marks |
|---|---|
| Chinese, Japanese or Korean: `ja`, `ko`, `zh-Hans`, `zh-TW` | The slide's CJK runs, as [CJK text](#cjk-text) says, and nothing in the notes. |
| Any other: `en-GB`, `fr`, `pt-BR` | Every run holding no Han characters, kana or hangul. |

A slide takes each kind from its own `lang:` when that is of the kind, and from the deck's
otherwise, so the third slide above has its title marked `zh-Hans` and its kicker `en-GB`. With
no `lang:` of the second kind those runs state no language. A chart's labels are drawn by the
chart and are not marked. Nor is an equation's Office Math, though its line of fallback text is.

---

## CJK text

Chinese, Japanese and Korean text goes in any field, as written:

```yaml
theme: brand
lang: zh-Hans
out: ../../out/q3/Q3 v1.pptx
---
title: 季度收入超过去年同期
---
lang: ja
title: 四半期の売上は前年を上回りました
```

Each run carrying CJK is marked with its language and set in the theme's face for that
script (`type.ea` in [`theme.md`](theme.md#cjk-faces)). A paragraph is judged whole, and its
language comes from the text where the text can say: kana is Japanese and hangul is Korean.
Otherwise the slide's CJK `lang:` decides, or the deck's, read by subtag, so `zh-TW` and
`yue-Hant-HK` are Traditional and `lang: ko` sets Hanja in the Korean face. Han characters
with no kana, hangul or CJK `lang:` could be Japanese, Simplified or Traditional Chinese: a
theme that sets those in different faces refuses them rather than guessing a face a reader
of the other script would find wrong. Fullwidth digits and CJK punctuation alone decide
nothing: they take the CJK `lang:` where there is one, and the other kind where there is not.

The build measures CJK at one em per character and wraps it the way a renderer does: between
ideographs and kana, at spaces in Korean, never starting a line with closing punctuation or
small kana, never ending one on an opening bracket, and letting a full stop hang past a full
line. A chart's labels are drawn by the chart and are not marked.

> The render is only as good as this machine's CJK fonts. A LibreOffice that cannot reach
> them draws the text blank or as empty boxes while `pdftotext` still extracts the words,
> so read the contact sheet; `qa`'s `font-substituted` says which faces the render did not
> use, and `cjk-unrendered` which slides it could not draw.

---

## What lives in the theme, not the spec

**A deck author never sets a colour.** Not on a slide, not on a chart, not on a tile. There is no field for it, and adding one would be rejected as an unknown field.

Every aesthetic decision lives in the theme file — `templates/<name>.theme.yaml`:

| In the theme | Covers |
|---|---|
| `bind` | Semantic colour roles — `page`, `ink`, `muted`, `line`, `surface`, `inverse`, `accent-1`…`accent-N` — mapped onto slots in the brand template's own palette. Every unbound role keeps the design system's default, so a theme with no `bind:` still renders correctly. An accent bound to a slot that still holds Microsoft's shipped value is ignored. |
| `type` | `face` (body) and `heading_face` (display), the mono face, and the size/bold/italic of every rung of the type ramp — `kicker`, `caption`, `body`, `lead`, `head`, `stat`, `subtitle`, `title`, `display`, `hero`. A rung states a **point size** at the theme's `reference_height` — `pt: 13.5` is 13.5pt on a 7.5in-tall slide and 27pt on a 15in one, so one theme reads correctly at any slide size. A ramp rung may name its own face by role — `face: heading`, `face: body`, `face: mono` — or a literal typeface. Both faces fall back to the template's `fontScheme`, which is often stale — a template routinely declares one face while its slides use another — so a theme states them outright. |
| `scale` | Page margins, the column grid, the gutter, and where the body starts below the title — all as fractions of the canvas. `left`, `right` and `gutter` are fractions of width; `top`, `bottom` and `body_top` fractions of height. The canvas itself comes from the template. |
| `marks` | Art laid over a painted background. A mark's name *is* the background it decorates, so `marks.inverse` is the only one there is — any other name is rejected at load rather than silently ignored. Mark media is resolved beside the brand template or out of it, so `marks:` needs a `template:`. |
| `compose_layout` | Names the template layout generated slides are built on. Optional — the compiler picks the emptiest layout across every master, and this is only needed when two equally empty layouts would compose differently, which it reports rather than guessing. |
| `reserve` | Regions content must avoid, as polygons in fractions of the canvas. The compiler narrows the content band for a region that spans it edge to edge, and rejects any placement that hits the rest. A region applies to every slide — there is no layout to scope one to, so `applies_to:` is rejected at load. Each entry is a mapping with a `name:` and a `poly:` list of `[x, y]` pairs; a malformed entry or point is rejected at load, naming the region and showing the value. |
| `chrome` | Where the kicker, title and subtitle sit and how they are set, and where the slide number goes in a deck with `numbers: true`. See [`theme.md`](theme.md#chrome-the-themes-title-treatment). |
| `chart` | Gradients, drop shadows, bar gap width, marker size and shape, gridlines, data-label position, thousands separators. |
| `motion` | How a reveal is paced — `stagger_ms` cascades what arrives on a single click. The spec says how many beats an argument has; the theme says what a beat looks like. |

**Why:** the spec says *what the slide is about*; the theme says *what the brand looks like*. Retheming a deck is then one line — change `theme:` — instead of a search-and-replace through every slide. It also means a deck cannot drift off-brand one hardcoded hex at a time.

If a colour or size is wrong, fix the theme, not the deck. The brand template a theme points at is gitignored at `templates/` — never commit it.

---

## Adding a component the spec cannot express

When no built-in component fits, register your own in a Python module and point the deck document at it with `extends:`. The module is imported before the spec's placements are validated, so its `@component` registrations are live by the time a placement names one.

1. Write the module beside your spec:

```python
# my_components.py
from deckwright.layouts.components import component
from deckwright.layouts.registry import SlideCtx
from deckwright.utils.shapes import para, textbox


@component("banner")
def banner(ctx: SlideCtx):
    rect = ctx.body_rect
    text = str(ctx.body["text"])
    style = ctx.style("head")
    tf = textbox(ctx.slide, rect.left, rect.top, rect.width, 1.0)
    para(tf, text, style.size, ctx.fg(), first=True)
    ctx.manifest.record(tf._parent, lines=[text], font_pt=style.size,
                        fg=ctx.pair.fg, bg=ctx.pair.bg)
    return []
```

2. Point the deck document at it, and place it by name:

```yaml
theme: base
extends: my_components.py
out: ../out/deck/Deck v1.pptx
---
title: A bespoke body
place:
  - at: {cols: full}
    banner: {text: Anything the spec cannot say}
```

Rules for a custom component:

- Take exactly one argument, `ctx: SlideCtx`, and draw onto `ctx.slide`.
- Read its own fields from `ctx.body` — the mapping under its key in the placement.
- Read every colour and size from the theme — `ctx.fg()`, `ctx.dim()`, `ctx.style("head")` — never a literal hex or point size. The same rule that applies to a spec applies here.
- For accent *text*, use `ctx.accent(size_pt=...)` (hex, drawable via `ctx.rgb(...)`), not `ctx.color("accent-1")`: it keeps the accent only where it measurably reads at that size and falls back to the ink that does. If your component painted the fill the text sits on — a tile, a badge — measure against that fill with `ctx.accent_on(fill, size_pt=...)` / `ctx.ink_on(fill)`, not against the slide. `ctx.color(role)` is the unguarded read, for fills and strokes.
- Pass `ctx.text_align()` to `para(align=...)` and `ctx.text_anchor()` to `textbox(anchor=...)` so the placement's `align:`/`anchor:` reach the type. A component that draws no type of its own calls `require_default_align(ctx)` instead, so those keys fail loudly rather than being ignored.
- Draw inside `ctx.body_rect` — the rectangle its own placement resolved to, already clear of the theme's reserved regions.
- **Record every shape you draw** with `ctx.manifest.record(shape, lines=..., font_pt=..., fg=..., bg=...)`. Nothing else records it. An unrecorded shape is absent from the build manifest, and `deckwright qa` reads only the manifest — so bounds, reserved regions, minimum font size, contrast and render overflow all measure nothing for it and report clean. This fails silently: the slide looks right and QA agrees, which is the worst combination.
- Say how deep it needs to be with `@component("banner", measure=…)` if a placement should end at its content when it [hangs](#below--one-thing-below-another). Without one it takes the rest of the slide. See [`docs/extending.md`](extending.md#8-say-how-deep-it-is-if-it-should-hang).
- Return the reveal groups: a list of lists of shape ids, one inner list per revealable unit. Return `[]` for a component that does not animate.

For the wider component API — `BodyResult`, reported heights, panels — see [`docs/pptx-deck-building.md`](pptx-deck-building.md).
