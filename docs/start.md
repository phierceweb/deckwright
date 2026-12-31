# Start here

What a first deck needs, on one page: the shape of the file, every component in a line, the names
of places, how much fits, and the mistakes a build catches late or not at all. It is the short
form of [`authoring.md`](authoring.md) and [`components.md`](components.md), which hold every field
and default. Plan the deck first: [`lessons.md`](lessons.md#before-the-plan).

---

## Table of Contents

- [The file](#the-file)
- [Components](#components)
- [Places](#places)
- [How much fits](#how-much-fits)
- [Traps](#traps)

---

## The file

`bin/run new "<Name>"` writes one that builds. The first document is the deck, each one after it
is a slide, and `---` stands between them.

```yaml
theme: base
title: Late trains
lang: en-GB
numbers: true
out: ../../out/late-trains/Late Trains v1.pptx
---
background: inverse            # page, surface, inverse, accent-1 to accent-4
kicker: FOR THE TIMETABLE TEAM
title: The last train is the late one
subtitle: Moving it by ten minutes would mend most of it
notes: Said to the room, never shown.
---
title: Two in three of the last trains run late
animate: one_at_a_time         # or together, or left out: all there at once
place:
  - at: {cols: left-two-thirds, rows: {from: 0, to: 11}}
    animate: none              # on screen from the start
    chart:
      kind: bar
      alt: Two in three of the last trains run late, against one in ten at noon
      unit: "%"
      caption: "Source: made-up counts"
      data:
        - {category: Noon, value: 10}
        - {category: Last train, value: 66, highlight: true}
  - at: {cols: right-third, rows: {from: 0, to: 4}}
    id: why
    card: {heading: It waits, body: "The last train holds for the one before it."}
  - at: {below: why}
    prose: {paragraphs: ["Nothing leaves after it to catch up."], rung: lead}
---
chrome: statement              # the title is the slide; `side` puts it left of the body
title: Move the last train by ten minutes
```

A placement is `at:` and one component. Beside them it can take `id:`, `align:`, `anchor:`,
`animate: none`, `reveals:`, `goto:`, `morph:` and `bleed: true`. Colours and sizes are names the
theme fills in: `ink:` and `pair:` take a colour, `rung:` a size, from `caption`, `kicker`, `body`,
`subtitle`, `lead`, `head`, `stat`, `title`, `display` and `hero`.

A slide can also take `id:`, for a `goto:` to open; `hide: true`, which keeps it out of the show
until one does; `section:`, a name from the deck's `sections:`; and `transition:`, `carry:` and
`drop:` for shapes that move from slide to slide.

In any line of copy, `*words*` between asterisks come out bold, in the colour the theme sets apart,
and `[words](https://example.com)` is a link. `\*` is an asterisk.

## Components

Each line builds as it is, under `at: {cols: full}`.

| Component | What it draws | The least it takes |
|---|---|---|
| `bullets` | A list | `bullets: {items: [One, Two]}` |
| `callouts` | Headings with a line under each, beside a dot or an icon | `callouts: {items: [{head: Name, body: "A line."}]}` |
| `card` | A plate with a heading, a line and an icon | `card: {heading: Name, body: "A line."}` |
| `chart` | One of 29 editable charts | `chart: {kind: column, data: [{category: A, value: 3}]}` |
| `code` | A listing on a plate | `code: {lines: ["x = 1"]}` |
| `connector` | A line between two things, by `id:`; it needs no `at:` | `connector: {from: a, to: b}` |
| `diverge` | Bars either side of a centre line | `diverge: {items: [{label: A, value: -3}]}` |
| `document` | A markdown file, as a picture of a page | `document: {source: notes.md}` |
| `ellipse` | A disc, with a label or none | `ellipse: {label: "1"}` |
| `equation` | A formula, from LaTeX | `equation: {tex: 'a = \frac{b}{c}'}` |
| `fanout` | One thing and what it sets off | `fanout: {source: Publish, items: [{text: Mail}, {text: Feed}]}` |
| `flow` | Steps in order, joined | `flow: {items: [{head: Ask}, {head: Build}]}` |
| `grid` | The theme's own columns, for looking at a theme | `grid: {}` |
| `icon` | A mark ([`glyphs.md`](glyphs.md)) | `icon: {name: train, alt: A train}` |
| `image` | A picture, and words over it: `over: [A line]` dims it, `lettering: display` sets big lines as display type, and `scrim: {glow: true}` [keeps the picture bright](pictures.md#set-words-on-it) | `image: {src: harbour.jpg, alt: A harbour}` |
| `nav` | The deck's sections, one marked | `nav: {items: [Why, How], active: Why}` |
| `panel` | A block of colour, for other things to sit on | `panel: {pair: accent-1}` |
| `prose` | Paragraphs, or one line at any size | `prose: {paragraphs: ["A line."], rung: lead}` |
| `rule` | A dividing line | `rule: {}` |
| `stats` | Big numbers, four across at most | `stats: {items: [{value: "24", label: trains}]}` |
| `swatches` | The theme's colours, with their hex | `swatches: {}` |
| `table` | An editable table, with a `header:` or none | `table: {header: [Day, Late], rows: [[Monday, 12]]}` |
| `versus` | Two values either side of a mark | `versus: {left: {value: 2, label: Post}, right: {value: 1, label: Hand}}` |
| `video` | A movie, shown as its poster | `video: {src: demo.mp4, poster: demo.png}` |

## Places

The band under the title is 12 columns by 12 rows, unless the theme says otherwise.

| Form | Names |
|---|---|
| `cols:` | `full`, `left-half`, `right-half`, `left-third`, `mid-third`, `right-third`, `left-two-thirds`, `right-two-thirds` |
| `rows:`, beside `cols:` | `band`, `top-half`, `bottom-half`, `top-third`, `mid-third`, `bottom-third`, `top-two-thirds`, `bottom-two-thirds` |
| Either, exactly | `{from: 0, to: 5}` is the first five |
| `below: <id>` | Under that placement and as wide as it; with `column: <words>`, under one column of a table |
| `box:` | `{x: 0%, y: 0%, w: 45%, h: 100%}` of the slide, for what the grid cannot place; beside `bleed: true` it may leave the edge |

`split:` in place of a component divides a band into equal parts, each of its children a component
with no `at:`.

## How much fits

On `base`. This is what a build takes; a room reads far less
([`treatments.md`](treatments.md#what-the-room-can-read)). `bin/run new "<Name>" --theme <theme>`
prints another theme's line lengths in the deck's header. With `room: 5` in the deck document
([`authoring.md`](authoring.md#type-for-a-room)) a line fits about four fifths as much.

| | Fits about |
|---|---|
| A title, full width | 50 characters on a line |
| `chrome: statement` | 33 characters on a line |
| `prose` at `display`, full width | 35 characters on a line |
| `prose` at `hero`, full width | 30 characters on a line |
| `bullets` | 14 of one line |
| `callouts` | 8 with a one-line body, 5 with two |
| `table` | A header and 11 rows |
| `code` | 16 lines of 95 characters |
| `flow`, across | 4, 5, 6 or 7 steps, with words of up to about 12, 8, 6 or 4 letters in the headings |
| `card`, a third wide and half the band tall | 180 characters |
| `card`, half wide and half the band tall | 320 characters |
| `prose`, the whole band | 1,100 characters |

## Traps

- **Quote every string inside braces.** A comma splits it into another key, and a mark such as `?`,
  `: `, `[` or ` #` stops the file: `{head: "Measure, cut, sand"}`.
- **Rows have no gutter.** Two things in touching rows touch. Leave a row between them, or hang one
  `below:` the other.
- **With `numbers: true`, end a tall chart at row 11**, or its source line sits by the number.
- **Say in `alt:` what a chart, a picture or a movie shows**, or mark it `decorative: true`. `qa`
  asks for one or the other.
- **A long title takes a line from the body**, so a slide that built can be refused after an edit
  to its title.
- **`qa` cannot see everything.** Build, then `bin/run render <deck>.pptx --contact-sheet` and look
  at it, then `bin/run qa <deck>.pptx`; [`qa.md`](qa.md) says what to do about each finding.
- **Raise the version in `out:`** for each build worth keeping.
- **A build that fails names the slide.** [`errors.md`](errors.md) has every message beside its fix.
- **A deck that exists already**: [`changing.md`](changing.md), and never build over a file somebody
  has edited by hand.
