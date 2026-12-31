# Treatments — what a slide should look like, and whether the deck already looks like it

You have a slide's worth of content that is neither a dataset nor a sequence. This doc
gets you to a treatment, and then asks the question no single-slide decision can: does the
deck around it already look like that?

**This doc decides which shape, and how often.** Numbers and a claim to make about them are
[`choosing.md`](choosing.md); anything with arrows is [`flows.md`](flows.md); the fields and
a worked example for the shape you land on are [`components.md`](components.md); the wire
format around them is [`authoring.md`](authoring.md).

For AI assistants: [`pptx-deck-building.md`](pptx-deck-building.md) covers the build/render loop;
this doc is the reference for deciding what a slide should show and how much the slide
before it already showed.

---

## Table of Contents

- [Chosen twice](#chosen-twice)
- [The intent table](#the-intent-table)
- [Compositions](#compositions)
- [What a treatment costs](#what-a-treatment-costs)
- [What the room can read](#what-the-room-can-read)
- [When the treatment is more than the content earns](#when-the-treatment-is-more-than-the-content-earns)
- [When the content ends above the middle](#when-the-content-ends-above-the-middle)
- [The run test](#the-run-test)
- [Breaking a run, cheapest lever first](#breaking-a-run-cheapest-lever-first)
- [Varying inside a run you cannot break](#varying-inside-a-run-you-cannot-break)
- [Section openers](#section-openers)
- [Looking at it](#looking-at-it)
- [Drawing what no component draws](#drawing-what-no-component-draws)
- [When none of these is the shape](#when-none-of-these-is-the-shape)
- [Sources](#sources)

## Chosen twice

Start where [`choosing.md`](choosing.md#write-the-claim-first) starts: write the slide's
`title:` as a sentence before choosing anything — the same step for a `versus` as for a
`column` chart.

**A slide is chosen twice: once against its own content, and once against the slide before
it.** Only the first choice has a doc. A deck where every slide is individually correct and
all of them are the same rectangle is a deck nobody watches, and no per-slide test will ever
say so.

**Decide which arrives first, the claim or the evidence.** [`choosing.md`](choosing.md) says
the chart's only job is to make the title visible, and it follows that the two should not
arrive together — a chart that appears with its own headline competes with it.

- **Claim first** when the room should read the evidence already knowing what it shows — a
  report, a recommendation. A slide's chrome is on screen when it arrives, so
  `animate: together` leaves the title up and holds the body back a click.
- **Evidence first** when the room should commit to a guess before it is told — teaching,
  and every turning point. Title the slide with the question and make the claim the *next*
  slide's title, carrying the evidence over by Morph
  ([`authoring.md`](authoring.md#transition)); or, on one slide, give the claim line
  `build: last` so it arrives after everything else.

One beat of separation is usually enough, and a deck built to be read rather than presented
has none to spend.

**Some shapes fit any content, so they get chosen without a reason.** Before the plan is final,
find these in it and ask:

| In the plan | Ask first |
|---|---|
| Discs, cards and rules on slide after slide | What does this look like in the world? [Draw that](#drawing-what-no-component-draws). |
| A `flow` | Is the order the point? If it is not, it is a list, and [a list costs less room](flows.md). |
| A `callouts` | Does every item need its second line? If not, `bullets`. |
| No photograph anywhere | Would one picture do more than three cards? [`pictures find`](pictures.md#find-one-you-may-use) looks for one you may use. |
| A `column` chart | Is the claim a ranking, a trend or one number? [Each has its own answer](choosing.md#the-intent-table). |
| A click for every item | What does the room do on this click? [Reading the next item is not enough](lessons.md#choosing-between-them). |

## The intent table

The rows below are the treatments *not* reached by having numbers or arrows. With either of
those, [`choosing.md`](choosing.md) and [`flows.md`](flows.md) are more specific than
anything here.

| Your slide sounds like | Reach for | Instead of, unless |
|---|---|---|
| "Here are three things that are true" | `bullets` | `callouts`, if each one needs a name *and* a sentence |
| "Three things, each with a name and an explanation" | `callouts` | `card`, if they should read as separate objects rather than rows |
| "Four parallel ideas, each its own object" | `card` in a grid | `callouts` — far cheaper vertically, and no plate to fill |
| "One call, and here is everything it sets off" | `fanout` | `flow`, if the consequences happen in order |
| "This, versus that" | `versus` | `stats`, if the two numbers are independent facts and not opposed |
| "Some of these got better and some got worse" | `diverge` | `chart`, if every value has the same sign |
| "Two paragraphs of argument" | `prose` | `bullets`, only if the lines are truly parallel items — prose in a bullet costume wraps ragged against its own dots |
| "Someone said this, and who matters" | `prose` with `cite:` | `callouts`, if it is three short quotes rather than one voice |
| "Look at the actual file" | `document` | `bullets`, if you are writing the words rather than quoting them |
| "The picture is the point" | `image`, bled to the placement; with words on it, [left bright](pictures.md#set-words-on-it) | `background:`, if the type is the point and the picture is only a surface |
| "Watch it happen" | `video`, wide enough to read | `image`, if one frame of it makes the point |
| "Where are we in this deck" | `nav` | a divider slide, if the deck is short enough to afford one |
| "These two regions are different" | `rule` between them | `panel`, if the region carries its own content rather than merely ending the one beside it |
| "This block is a second surface" | `panel` + chrome reversed onto it | `card`, the moment the block wants its own heading |
| "This one mark carries the slide" | `icon` | the owning component's own `icon:`, whenever the mark belongs beside text |

**`versus`, `fanout` and `diverge` are the three worth knowing before you need them.** Not
one of them appears in any deck under `examples/` — so the three treatments most able to
break up a wall of charts are the three an author is least likely to have seen. Each exists
because a more obvious component states the same facts without stating the relation between
them; the rationale is written beside the fields in [`components.md`](components.md).

**A component's own `icon:` beats a placed `icon`.** `callouts`, `card`, `stats` and `flow`
each re-derive an indent, a tile height or a plate depth from the glyph; `fanout` and
`versus` take one into a slot they reserve either way. Placing a bare `icon` beside any of
them means maintaining by hand an offset the owning component would have computed.

## Compositions

The intent table picks a component. A composition picks where the slide's weight sits and
where its title goes, by what the slide does in the talk — and it is what the eye counts in a
run, long before it notices which component drew the plate. Choose one per slide alongside
the component, not after a render shows the run. **Use at least three in a deck, and none on
more than a third of its slides.** A morph sequence counts once: its slides are one picture
changing, and repeating the composition is what lets Morph pair it.

| The slide's job | Composition | Spec |
|---|---|---|
| The opening, a turn or the close, on something the room could see | One large line on a picture that fills the slide | `at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}`, `bleed: true`, and an `image` with its line in `over:` at `rung: hero`; `lettering: display` sets it as display type, and `scrim: {glow: true}` keeps the picture bright as well ([which suits](pictures.md#set-words-on-it)) |
| A figure the title explains | The figure alone across the band | `at: {cols: full}`, and nothing under it |
| One rule or result the room must keep | A statement: the title is the slide | `chrome: statement`, no `place:` |
| A list or a figure read beside its claim | A side title | `chrome: side`; the body at `cols: full` takes the columns beside it |
| A new act, a change of subject | The title on a field of colour | `background:` an accent the theme reads on, chrome only — or a half-screen `panel` with the title reversed onto it ([`authoring.md`](authoring.md#moving-the-chrome)) |
| A figure and what it means, side by side | Mirrored | the figure at `left-two-thirds`, the meaning at `right-third`; swap them on the next slide |
| Evidence the room should see before the claim | Evidence slide, then claim slide | a question title and `morph:` names; the next slide `transition: morph`, `carry: previous`, the claim as its title — a chart is repeated, since it takes no `morph:` |
| Things that belong to a table's columns: keys to slots, tasks to weeks, people to shifts | The table, with each thing under its own column | the `table` with an `id:`, and `at: {below: <id>, column: <words>}` on each thing ([`authoring.md`](authoring.md#below--one-thing-below-another)) |
| A shape and the one line it means | A shape, and the line under it | the shape with an `id:`, and `at: {below: <id>}` on a `prose:` with `rung: subtitle` — at most one slide in four. Unless the shape is a `table`, an `equation` or `callouts`, give it `rows:` too, to leave room for the line |

**The last row is the one that runs away.** A heavy shape over a two- or three-row `callouts`
is a strong slide and a weak habit: because a slide's title is on screen from the start, a
band revealed last is the cheapest place to hold a conclusion back, so it ends up under every
figure. When the band answers the title's question, the next slide's title is a better home
for it (the evidence-first row above).

## What a treatment costs

**A treatment's cost is depth** — the share of the content band the shape spends before a
single word is set. It is why a slide that "has room for one more point" often does not.

| The treatment | Costs | What that means for the slide |
|---|---|---|
| `rule`, `connector`, `icon`, `ellipse`, `nav` | Almost nothing | Marks and furniture. They compose with anything. |
| `swatches`, `grid` | Half a band, or most of one | Both draw the theme rather than content: a palette wraps to as many rows as it has roles, and a grid needs depth to read as one. |
| `bullets`, `callouts`, `card`, `prose`, `equation` | Half a band | Two fit on one slide, one over the other. `prose` caps its measure unless it has a `rung:`, so more copy costs depth, never width; an `equation` costs the rows it stacks and never wraps. |
| `stats`, `table`, `versus`, `panel`, `chart`, `code` | Most of a band | Pair one with a lighter band rather than another of these. |
| `diverge` | Most of a band, or half of one | The exception to the row above: two blocks stack on one slide, and `peak:` exists to make them share a scale. |
| `flow`, `fanout`, `image`, `video`, `document` | The slide | A second component under one of these is a footer strip, not a peer. |

## What the room can read

**A treatment also decides how large its words are.** The theme sets one size per rung and a
component sets each of its lines at a fixed size, so a spec picks a size by picking the line
the words go in. A sentence of its own is `prose`, and its `rung:` sets it at any of these
sizes. For a deck shown in a room, plan each slide around the line that carries its claim to the
farthest seat.

How far a line carries is the height of its letters against the height of the slide. Count
the farthest seat in screen heights, its distance divided by the height of the picture, and
on the 7.5in slide almost every deck is:

**farthest seat, in screen heights ≈ type size in points ÷ 4**

A laptop on a desk is about 3 screen heights away; a 65in display seen from 15ft is between
5 and 6. The rule is a survey's, in [Sources](#sources).

| The line | Rung | On the built-in theme | Carries to about |
|---|---|---|---|
| The title under `chrome: statement` | `display` | 46pt | 11.5 screen heights |
| A slide's title; a `stats` value | `title`, `stat` | 34pt | 8.5 |
| A component's `heading`; the head of a `callouts` row, a `card` or a `flow` step | `head` | 22pt | 5.5 |
| The subtitle; a line under the body, as `prose` with `rung: subtitle` | `subtitle` | 18pt | 4.5 |
| A bullet, a body, a table cell, a `versus` label | `body` | 16pt | 4 |
| A caption, a `stats` label, a `code` listing, a chart's axis | `caption` | 14pt | 3.5 |
| The kicker | `kicker` | 13pt | 3 |

Another theme writes other sizes: read them from its
[`type.ramp`](theme.md#type-points-at-a-reference-height).

**Do**, for a deck presented in a room:

- **Put the claim in a line that reaches the back.** The title is the first place: the plan
  already has the claim as a sentence, so make that sentence the title. A number the room
  should keep is a `stats` value; a term it should keep is a head.
- **Write `body` and `caption` lines for the near seats and for whoever opens the file
  afterwards.** They support the claim, and the slide makes it without them. What the
  presenter will say goes in `notes:`, not in a body line.
- **Mark the words that carry the point**, `*like this*`, where a line holds more than the point.
  They come out bold in the theme's own colour ([`authoring.md`](authoring.md#emphasis-in-text)).
  One phrase to a slide: a second one asks the room which matters.
- **Use a `kicker:` to say where a slide belongs**: the part, the step, the subject. It takes the same
  colour as a marked phrase, so it stands apart from the title without being large. Where the title
  marks a phrase too and the two compete, keep the kicker plain with
  [`chrome: {kicker: {ink: ink}}`](authoring.md#a-kickers-colour), or leave it out.
- **Give the one line a slide is about `display` or `hero`**: `chrome: statement`, a `prose` with
  `rung: hero`, or a picture's `over:` line. On the built-in theme those two rungs are in Georgia,
  a serif at regular weight, so the line looks different from every other as well as larger (on a
  picture, with `lettering: display` or a glow). That is worth having on the
  opening, a turn and the close, and on a slide with nothing beside it to read; on every slide it is
  only a second typeface.
- **Treat a `table`, a `code` listing and a chart's axes as evidence to point at.** They are
  `body` or `caption` throughout, so say the finding in the title and cut the rows the finding
  does not need.
- **When nobody can say how deep the room is, write for 5 screen heights**: `room: 5`, or the
  claim at `head` or above. That is a default, not a measurement.

**Do not** reach for a size to fix one slide. A component takes none of its own, apart from
the few with a `rung:` (a line in a `chrome:` block, `prose`, `ellipse`, `equation`, an image's
`over:` lines) and `code`'s `size:`.

**For a deep room, say `room:` in the deck document.** `room: 6` raises every size together, so that
`body` reads from 6 screen heights back, and the build names each slide that no longer fits
([`authoring.md`](authoring.md#type-for-a-room)). Read the last column of the table above as it is
without one.

A deck that is sent and read at a desk sits within 3 screen heights, where every rung carries,
and none of this binds it. `qa`'s `min-font` holds a deck to the theme's own floor, 10.5pt at
7.5in unless the theme says otherwise: a page's minimum, not a room's.

## When the treatment is more than the content earns

[`flows.md`](flows.md#when-a-flow-is-a-bulleted-list-in-a-costume) makes this argument for
diagrams, and that section is the canonical version. The same failure has three other common
forms:

| The costume | The tell | Write |
|---|---|---|
| A two-column `table` | Every row is a label and one value; no cell needs reading against another | `callouts`, or `stats` if the values are the point — and [`choosing.md`](choosing.md#when-a-table-beats-a-chart) on when a table does earn it |
| A row of `card`s | The plates carry one line each and nothing sits beside them | `callouts` |
| A `panel` with a heading placed on it | You are maintaining two placements to make one object | `card`, which is that object |
| A one-row `callouts` under the figure, slide after slide | Its heading answers the title's question, names a term, or restates the takeaway | The answer: the next slide's title. The term: beside the figure. The takeaway: it is the title — delete the row |

**None of these survives contact with the render, and all of them survive QA.** The plate,
the rail and the axis are legal geometry inside a legal box; nothing in the manifest knows
the words needed the room.

## When the content ends above the middle

**The opposite failure: the band is more than the content fills.** Shapes such as `bullets`,
`callouts`, `stats`, `flow`, `table` and `code` size to their content, so three short lines under a title
stop a third of the way down the slide and the rest is blank. On the built-in theme three
bullets end 35% of the way down, three `stats` tiles at 42% and three two-line `callouts` rows
at 60%.

A slide may be shallow on purpose: a statement, a section opener. The test is where the blank
is. Around the content it reads as space; under it, as a slide nobody finished.

| Lever, cheapest first | Write | Reach for it when |
|---|---|---|
| **Settle it** | `anchor: middle` on the placement | The content is right and only sits high. A `bullets` with a `heading:` keeps the heading at the top and moves only the list. On a `table`, an `equation`, `callouts` or `prose` that other things [hang from](authoring.md#below--one-thing-below-another), it moves them all. |
| **Set it larger** | The same lines in a shape with a larger rung: `bullets` as `callouts` with a head per row, a number as `stats`, one sentence as `chrome: statement` | The lines are the slide's content, not support for a figure. Three `callouts` rows spend about three times the depth of three bullets, and their heads [carry further](#what-the-room-can-read). |
| **Put the evidence beside it** | A second placement in the other half, or a `split:` | The claim has a figure, a picture or a number that would otherwise wait for the next slide. |
| **Merge it with its neighbour** | One slide, the two shapes one over the other | Two thin slides make one point, and both fit on one. |

**Do not fill the band with a bigger box.** A `card` or `panel` on `{cols: full}` with no
`rows:` runs to the bottom margin with its lines at the top: the plate grew and the content
did not. Bound it with `rows:`, hang it below what it belongs to, which makes a `card` as deep as
its words, or use a lever above. **Do not add a row that repeats the
title**, the last line of the table in
[When the treatment is more than the content earns](#when-the-treatment-is-more-than-the-content-earns).

## The run test

**Count the longest run of the same primary treatment.** Read the deck's `place:` blocks in
order and write down the component carrying each slide. Break any run longer than about four
that is not a catalogue.

Measure it because it is invisible while you author. Slides are written one at a time, each
one correct, and the wall assembles itself. The committed decks show every point on the
scale:

- `examples/chart-catalogue.deck.yaml` — 36 slides, every placement `at: {cols: full}`,
  no chrome override, no `animate:`, never two components on a slide. It is a catalogue and
  that is defensible; it is also the shape to recognise.
- `examples/feature-tour.deck.yaml` — an eleven-slide chart wall inside a deck otherwise
  about the compiler, and two pairs within it render one dataset twice, stacked and then
  normalized.
- `examples/tables.deck.yaml` — ten consecutive table slides, three of them the same
  rows with `rules:` changed.

**Count what the eye sees, not the component's name.** `card`, `flow`, `code`, `panel` and a
table's header row all paint the theme's `surface`. On a theme whose `surface` stands off the
page — most dark templates — that is one visible plate, and seven slides of those components
read as one rectangle repeated though no two names match; on a light page `surface` is a
faint recess and the run is quieter. Do the pass on the contact sheet as well as the spec:
consecutive slides showing the same ground, the same mass (plates, type, a figure, a table)
and the title in the same place are one treatment. The composition counts the same way — a shape
over a one-row `callouts` band revealed last is a treatment of its own, whatever the shape
above the band is. And the chrome: a kicker, title and subtitle top-left on every slide is
the one element that never varies unless you move it.

**The run test applies to motion too.** Read the `animate:` values in the same pass, and count
moves rather than values: what each click is *for*. Five slides that each reveal in three
left-to-right beats teach the room the rhythm, and the reveal stops carrying meaning — the build
is pacing the deck instead of the content. Break a run of more than about three slides that end
on the same move, cheapest first:

1. A list whose order is not the lesson goes to `together`, or to no build at all; say it aloud.
2. A conclusion revealed last moves to the next slide's title — the evidence-first row of
   [Compositions](#compositions).
3. A picture that is the lesson becomes a morph sequence, one slide per beat.
4. A scaffold the room needs from the start stays still (`animate: none`), and only what is new
   builds.

[`lessons.md`](lessons.md) names what each kind of click is for.

**A long run is sometimes right.** A catalogue, a chart appendix, a reference deck: the
repetition *is* the structure. The test is not "never repeat" — it is know the number and
decide it on purpose.

## Breaking a run, cheapest lever first

You rarely have to change the treatment. The levers run cheapest first, but cheapest is the
wrong stopping rule: lever 3 fits almost any slide, so it would win every time and become the
next run. **Use a lever the previous three slides did not.**

1. **`background:` on one slide.** One field, no layout change. As mid-run relief it costs
   nothing and resets the eye. For a section opener,
   [`authoring.md`](authoring.md#background) is prescriptive about which surface, and says
   why. A deck in acts might let the ground mark them: one for the setup, another through the
   problem, and the first again for the resolution.
2. **A component's own `pair:`.** A `panel`, a `diverge` block or a `card` painted on its own
   ground while its neighbours stay on the page. It is a field on those components, not a key
   beside `at:`. This is the most under-used lever in the repo and it buys more contrast per
   character than anything else in the spec.
3. **Split the band.** Give the treatment `at: {cols: full, rows: {from: 0, to: 9}}` and put a
   short `callouts` or `stats` under it. The slide gains a second voice without gaining a second
   idea — once; see [Compositions](#compositions) for why not twice.
4. **Move the chrome.** `chrome: side` and `chrome: statement` are one word each;
   `examples/title-treatments.deck.yaml` builds six more slides out of the `chrome:` block
   alone, with the body component barely mattering. The mechanics are
   [`authoring.md`](authoring.md#moving-the-chrome).
5. **Go off-grid with `box:` and `bleed:`.** The half-screen split, the colour field running
   off an edge, the plate under a grid placement. `split:` divides one band between several
   components; a split *screen* has no field of its own — it is a bleeding `box:` with the
   chrome moved into the other half.
6. **Change the treatment.** The largest edit, and the one to reach for last.

**You never write a colour.** A spec names palette roles and pairs and the theme resolves
them — see [`authoring.md`](authoring.md#what-lives-in-the-theme-not-the-spec). Levers 1 and
2 move a whole region's ground; individual components additionally name a role of their own
through `color:`, `ink:`, `pair:` or a table's `head_pair:`, and each of those is checked for
contrast against what it actually lands on.

## Varying inside a run you cannot break

Sometimes seven slides really are seven rules and the treatment is right for all seven. These
work without changing it.

**Mirror the composition.** Alternate which side the heavy component sits on —
`{cols: {from: 0, to: 7}}` then `{cols: {from: 5, to: 12}}` and back. The reader sees the same treatment; the
page does not look like the previous page.

**Drop the plate.** A row of cards might become the same words on the page itself, each a
`bullets` with a `heading:` and a vertical `rule` down its left. It does not read as the same
slide.

**Tell like cards apart by their marks.** Four plates of one size and colour are easier to
find again when each carries a glyph: `icon:` where it fits, or `ghost:`, drawn large and faint
behind the words. An `icon` with an `opacity:` below 1 does the same behind any component, given
`bleed: true` so the two may overlap. Look at the render, since `qa` does not measure words
against either.

**Foot two or three of them.** Drop a strip into `at: {cols: full, rows: {from: 10, to: 12}}`
on a couple of slides in the run. It shortens the main component, re-proportions the page, and gives those
slides a beat the others do not have.

**Never repeat the same headings verbatim down a run.** Nine slides whose `callouts` all read
*What it is / Why / Receipt* teach the audience the shape and then give them nothing new to
read. Numbered kickers do it from the other end — `RULE 3 OF 7` tells the room how much is
left, which is the tell that the treatment is pacing the deck instead of the content. Where the
room should know how far along it is, a `rule` or a `panel` that grows from slide to slide can
show it without a number. Nothing computes it: each slide states its own length.

## Section openers

An opener is the cheapest variety in a deck: it carries almost no content, so it can carry
all the contrast.

**Give it a surface of its own** — lever 1, and `authoring.md` says which one.

**Place little or nothing.** A `rule` under a moved title is enough; chrome-only openers are
the norm in every committed deck.

**Use them to cap runs, not only to start chapters.** Dropping one into the middle of a long
stretch is what keeps a chart appendix watchable.

## Looking at it

`qa`'s `rhythm` counts the runs this page describes — a look repeated, a band under the body,
a title that never moves, a build that clicks one group at a time slide after slide — and
reports them as information, never a failure. Whether a run is right stays a judgement:
[`qa.md`](qa.md#what-this-layer-cannot-catch) closes by putting visual hierarchy, balance and
"does this look intentional" explicitly out of scope.

**The contact sheet is the instrument.** Render the deck and look at every slide at once
rather than one at a time — the run you cannot see while authoring is obvious in a grid of
thumbnails. The loop is
[`pptx-deck-building.md`](pptx-deck-building.md#the-build--render--qa-loop).

Look for these, in this order:

1. **The titles, read alone.** They should make the argument, and no two should say the same.
2. **Blank lower halves.** `qa` passes them, because every box on them is legal:
   [When the content ends above the middle](#when-the-content-ends-above-the-middle).
3. **Words too small for the room**, by [the table above](#what-the-room-can-read).
4. **Anything touching**: a line and a disc, a source line and the slide number, a heading and
   the edge of its plate.

Then open each slide you are unsure of at full size, `render/<deck>/slide-NN.jpg`. In a long
deck's sheet the slides are too small to judge type or spacing by.

## Drawing what no component draws

**The subject itself, in one colour: draw a glyph.** Write an `.svg` with a `viewBox` and
filled `<path>` elements into `authoring/<deck>/glyphs/`
([what the file must be](icons.md#what-an-svg-file-must-be)), and place it by its file name:
`icon: {name: night-train, ink: accent-3, alt: A night train}`. It is a native shape. It stays
sharp at any size, takes the theme's colours, and can be edited in the deck. Every build of that
deck then needs the folder named in front of it:

```bash
DECKWRIGHT_ICON_DIR=authoring/night-trains/glyphs bin/run build authoring/night-trains/night-trains.deck.yaml
```

**A scene, a map, a thing in its place: draw it from icons, lines and blocks.**
[`drawing.md`](drawing.md) builds one, then changes it on the next slide.

**Anything else, such as a Sankey or a cutaway: place a picture.** Write it as HTML or SVG, run
[`bin/run shot`](cli.md#shot--screenshot-an-html-file) on it with `--out` beside the spec, and
place the file: `image: {src: art.png, fit: contain, alt: …}`. Its words cannot be edited,
searched or checked by `qa`, and it keeps its colours when the theme changes. Set its type as
large as the slide's own.

**A photograph comes from the person**: a file they give you, or one the project already holds.
Where there is neither, ask for one, and say what it should show, or
[find one whose licence allows it](pictures.md#find-one-you-may-use). Crediting it, cutting it
round its subject with `focus:`, setting it in the theme's colours with `tone:` and putting words on
it, dimmed or bright, is [`pictures.md`](pictures.md).

## When none of these is the shape

**Most "I need a new component" is a composition of two existing ones plus a `box:`.** Before
writing one:

1. Check the two catalogues that route by information shape rather than by name —
   [`choosing.md`](choosing.md#the-intent-table) and [`flows.md`](flows.md#the-six-shapes).
   Both also name what deckwright cannot draw, and what to build instead; to draw it anyway,
   [see above](#drawing-what-no-component-draws).
2. Try the composition. Levers 3 and 5 above cover most of what looks like a missing
   component.
3. If it is genuinely new, the API is
   [`authoring.md`](authoring.md#adding-a-component-the-spec-cannot-express) and the traps and
   promotion checklist are [`extending.md`](extending.md). An exercise in
   `src/deckwright/conform/` is how it gets tested, and a row in the cost table above
   is how anyone else finds it.

## Sources

**Legibility.** Kroodsma, D. E. & Byers, B. E. (2000),
[*Suggestions for Slides at Scientific Meetings*](https://doi.org/10.1642/0004-8038(2000)117%5B0831:SFSASM%5D2.0.CO;2),
The Auk 117(3) pp. 831–835 — 138 people at a meeting chose the letter size they wanted on a
slide seen from nine times its width; 136 chose lowercase letters at least 1/25 of the slide's
height, and the authors' rule is 1/20. Their slides were two high by three wide, so that
distance is 13.5 slide heights and the rule is a lowercase letter at least 1/270 of the
distance. With a lowercase letter taken as half its type size, that is type size ÷ 4 on a
slide 540pt high. AVIXA,
[*Display Image Size for 2D Content in Audiovisual Systems*](https://www.avixa.org/standards/discas-calculators/discas/learn-more-about-display-size)
(V202.01) — the same relation as a table for presentations and classrooms: a character 2% of
the image height for a farthest viewer four image heights away, 4% at eight. It does not say
which part of a character it measures, so the numbers on this page are the survey's.
