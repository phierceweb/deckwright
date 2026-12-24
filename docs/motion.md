# Motion — builds, reveals and transitions

How a deck moves: what a click reveals, and how the show arrives at a slide. This
documents the subsystem's **behaviour**. The wire format is
[`authoring.md`](authoring.md) for the spec side and [`theme.md`](theme.md) for the
theme side — never this file.

Do not confuse the two things called motion here: a **build** is a shape appearing on a
slide (`<p:timing>`), and a **transition** is the move between slides
(`<p:transition>`). They are different OOXML elements with nothing in common but the
subject, and a slide can carry one of each.

---

## Table of Contents

- [Why this is raw XML](#why-this-is-raw-xml)
- [The modules](#the-modules)
- [Motion roles](#motion-roles)
- [What a click covers](#what-a-click-covers)
- [The build list, and who may be in it](#the-build-list-and-who-may-be-in-it)
- [Transitions](#transitions)
- [Verification](#verification)
- [Adding an entrance kind](#adding-an-entrance-kind)

## Why this is raw XML

python-pptx models neither timing nor transitions, so every module here appends OOXML
strings that PowerPoint itself would emit. That has two consequences worth stating
before anything else:

1. **Nothing type-checks it.** A typo in a `filter` string validates clean and silently
   produces no visual effect, because the attribute is `xsd:string`.
2. **The render loop cannot see it.** LibreOffice draws the final state of a slide, so
   a build mid-reveal is invisible, and a transition produces byte-identical images with
   and without one.

Hence [Verification](#verification), which is the most important section here.

## The modules

`src/deckwright/motion/` is one module per concern over a shared skeleton.

| Module | Writes | Owns |
|---|---|---|
| `_tree` | — | The `<p:timing>` skeleton, the effect table, `attach()` (one timing tree per slide, in schema order) and `bld_p_list()`. |
| `builds` | `<p:timing>` | Shape reveals on the main sequence: all at once, or one group per click. |
| `chartbuild` | `<p:timing>` | A native chart's own build, by category or series. |
| `interactive` | `<p:timing>` | Click-a-shape-to-reveal-another, off the main sequence. |
| `video` | `<p:video>`, `<p:cmd>` | The timing node of each movie on the slide, in the tree the builds wrote, and for one that starts with its slide, the step that plays it and the click that pauses it. |
| `transition` | `<p:transition>` | How the show arrives at a slide. |
| `read` | — | Reads a timing tree back: what each sequence reveals, which shape triggers it, how many clicks the main sequence spends, and how each movie plays. `qa`, `diff`, `extract` and the build share it. |

`layouts/motion.py` is the layer above: it reads `ctx.spec` and `ctx.theme.motion` and
decides which of the above to call. Components never call any of them.

## Motion roles

A component reports **what it is**; the theme decides how that kind of thing moves.
Neither the component nor the spec ever names an OOXML preset — the same indirection
`accent-1` uses onto a palette slot, and for the same reason: otherwise a deck drifts
off-brand one hardcoded effect at a time.

A component returns reveal groups whose items are `(shape_id, role)` tuples, and every
built-in component tags every shape it reveals. `layouts/motion.py` resolves each role
through `theme.motion.roles` to a wire kind before any XML is written; a chart's own build
takes the `datum` binding. A bare shape id, which only an `extends:` component can return,
enters with `fade`.

```python
# components/rule.py — "I am a line being drawn"
return BodyResult(groups=[[(line.shape_id, "line")]], height=0.0)
```

Five roles — `text`, `surface`, `line`, `datum`, `figure` — and three entrance kinds.
A role outside the five is a `LayoutError` naming the component that reported it. The
bindings themselves, and what each role means, are [`theme.md`](theme.md#motion-roles).

**`animate: together` discards roles.** It routes through `add_click_build`, which gives
every shape the same fade, so there is nothing for a per-shape role to say. This is
deliberate: `add_click_build` is the only helper byte-verified against PowerPoint's own
output, and re-expressing it as a one-group sequence would forfeit that.

## What a click covers

Three different things spend a click, and they compose differently.

**Two of them are slide keys and one is a theme key**, which the `Where` column below
states because it is the thing readers most often go looking for in the wrong file.
`animate:` and `reveals:` are written on a slide, in the spec. Everything under
`motion.` — `advance`, `beat_ms`, `stagger_ms`, `roles`, `transition` — is written in
the theme, so a deck moves the same way throughout and one edit changes every slide.
`docs/authoring.md`'s slide-field table correctly does not list `advance:`.

| | Where | Clicks | Notes |
|---|---|---|---|
| `animate: together` | slide | 1 for the slide | Every reveal group flattened into one build. |
| `animate: one_at_a_time` | slide | 1 per group | What a group *is* belongs to the component — a bullet column, a callout row, a stat tile. |
| `motion.advance: after_previous` | **theme** | 1 for the slide | The first group waits for a click; the rest are `afterEffect` steps, each starting `beat_ms` after the one before finishes. Deck-wide by design — it is not a slide field. |
| `reveals:` | slide | 0 | An `interactiveSeq` fires on clicking a named shape, in any order, and never advances the slide; a click anywhere else on the slide advances it as usual. A trigger placement contributes one `interactiveSeq` per shape it drew, so any part of it is clickable. Chain them — click one to reveal the next — but a ring is refused at build: every placement in it would be waiting on something itself hidden. |

**How a chained group is written.** PowerPoint records an *After Previous* effect as a
later step *inside* the click it follows: the click's container holds one inner step per
group, each starting when the steps before it end (`<p:cond delay="…">` on the inner
step, the beat on the effect itself). A chained group is never a click of its own with a
delay on it. `add_click_sequence(..., chain={i, …})` chains only the groups named, by
position, so a slide can spend a click on each of its first steps and then play the rest
out on its own; `beat_ms` alone chains every group after the first.

`stagger_ms` offsets shapes *within* one click, so it reads very differently in the
first two rows: across the whole slide under `together`, inside a single group under
`one_at_a_time`.

**A slide carries one `<p:timing>`.** `attach()` refuses a second and names the
collision. That is why `reveals:` and `animate:` cannot share a slide, and why two
charts both building on one slide is an error rather than a silently invalid file.

**A movie's node goes into that one tree.** Each `video` on a slide needs a `<p:video>` node
naming its shape, and a slide with a movie may carry a build too. `add_video_nodes` runs once
the builds are written: the nodes are children of the root's list, after the main sequence and
before any interactive one, where PowerPoint writes them. A node is no part of the main
sequence, so a movie adds no click to the slide's build. `loop: true` is
`repeatCount="indefinite"` on it.

**A movie that starts with its slide is a step of the main sequence, the first.** The step
begins with the sequence (`<p:cond evt="onBegin">`), not on a click, and holds
one `playFrom(0.0)` for each `play: auto` on the slide, stating how long its clip runs. None is
a `clickEffect`, so the step adds no click to the slide. On a slide with no build, or with
`reveals:`, the step is all the main sequence holds. Each such movie also gets an interactive
sequence at the end of the tree, a `togglePause` on its own click. All of it is in PowerPoint's
own shape. No movie has been played; see
[Verification](#verification).

## The build list, and who may be in it

A main-sequence build emits a `<p:bldLst>` beside the timing. Omitting it was the
original cause of PowerPoint's "needs repair" prompt, so it is not optional — but its
contents are constrained in a way that is easy to get wrong:

- **`<p:bldP>` is only legal for text-bearing shapes.** `[MS-OI29500]` §19.5.16(c)
  requires its `spid` to name an `sp` holding a `t` element with textual data. Pictures,
  connectors, chart frames and text-free icons animate perfectly well, but get no entry.
  A shape stored in `mc:AlternateContent` is judged by its Choice, the branch PowerPoint
  reads: words only its Fallback holds earn no entry.
- **An empty `<p:bldLst/>` is invalid.** `CT_BuildList` requires a child. So when every
  animated shape on a slide is text-free — a slide of images or icons — the build list
  is omitted entirely.
- **`grpId` exists only to name a build-list entry, so it is dropped per shape.** Any
  animated shape that got no `bldP` carries no `grpId` either — including a picture
  sitting on a slide whose text-bearing neighbours did get one. A slide with no build
  list at all is just the case where that holds for every shape. `[MS-OI29500]`
  §19.5.33(h) says a `cTn`'s `grpId` must match one in the `bldLst`; it does not say
  *of the same shape*, so the per-shape reading is the natural inference rather than the
  literal text. The schema makes both optional.

- **A shape revealed paragraph by paragraph gets `build="p"` and one `bldP`.** A single-column
  `bullets` list is one text box whose paragraphs reveal on separate clicks: each effect's
  `spTgt` carries `<p:txEl><p:pRg st="i" end="i"/></p:txEl>`, and the box's one `bldP` is
  `build="p"` in place of the whole-shape `animBg="1"`. `together` and `reveals:` still
  address the box once.

A chart is different again: it is a `graphicFrame`, so its build is a
`<p:bldGraphic>`/`<a:bldChart>` declaration rather than a `<p:bldP>` visibility toggle.
`<a:chart>` requires a `bldStep` attribute; omitting it is schema-invalid.

## Transitions

`<p:transition>` is a sibling of `<p:timing>` under `<p:sld>`, with no timing machinery
at all: a choice of at most one of 21 effect elements, an optional sound, and three
attributes. The whole vocabulary is declared in the schema, so unlike an entrance preset
nothing about it is inferred.

**The transition belongs to the destination slide** — it says how the show moves *to*
this slide from the one before it. Reading it the other way puts every transition in a
deck one slide out.

**Child order is the hazard.** `CT_Slide` is an `xsd:sequence`: `cSld, clrMapOvr,
transition, timing, extLst`. A bare `append` after an animation lands the transition in
the wrong place, and **LibreOffice silently repairs the order on import** — so a round
trip cannot show the corruption. Both writers insert rather than append.

**Direction vocabularies are per element.** `strips` takes corner directions only, the
"orientation" effects take `horz`/`vert` under a `dir` attribute (not `orient`, whatever
most summaries say), and the rest take edges. One shared direction list produces a file
that is invalid the moment it meets `strips`. The table is [`theme.md`](theme.md#the-decks-transition).

The base 21 are written as plain `<p:transition>` elements. Of the extension set, **morph**
is written too, the way PowerPoint writes it: `mc:AlternateContent` holding a `p159:morph`
Choice and a fade Fallback, in `<p:transition>`'s place. A slide asks for it with
`transition: morph`. A placement carrying the same `morph:` name as one on the slide before
has its shapes named `m.<name>.<component>#k`, with no slide number, because PowerPoint pairs
shapes by name. A shape new on a morph slide carries its name there so the next morph slide
can pair with it; one in the slide's `animate:` build is written with its entrance like any
other, so it starts hidden. A reader without Morph takes the Fallback's fade, as LibreOffice
does. The
wrapper does not validate against `pml.xsd` as a whole, so each branch is validated
on its own. The rest of the 2010-era set — ripple, glitter, prestige — stays unwritten: most
do not survive a LibreOffice round trip even in their fallback.

## Verification

Four layers, and **only the last is real**.

| Layer | Catches | Where |
|---|---|---|
| XSD validation | Required-attribute omissions, wrong child order, bad enums, empty lists. | `tests/test_ooxml_schema.py` against the schemas vendored in `tests/schemas/ooxml/`, one writer at a time and then every part of the built catalogue through `tests/ooxml.py` |
| Structural readback | Literal `presetID` / `filter` / `delay` / `spid` values. | `tests/utils/`, `tests/layouts/` |
| Corpus | That a build survives every brand template in `templates/`, and that the parts it writes are schema-valid. | `tests/test_templates.py`, over the gitignored `templates/`, which CI never has |
| Real PowerPoint | Repair prompts, playback, direction, timing. | A human, per change |

What LibreOffice actively *hides*: wrong element order (it repairs it), schema
invalidity (deliberately invalid probes convert to PDF without complaint), `bldP` loss
on round trip, `advClick`, and several direction inversions.

Confirmed at playback in real PowerPoint (PowerPoint for Mac 16): `add_click_build`,
`add_click_sequence` and `add_chart_build` including `bldStep`; the text-bearing `bldP`
filter, which opens without a repair prompt with every build playing; slide transitions;
`after_previous`, whose groups start the entrance's duration plus `beat_ms` apart, since
the beat is the pause after the previous group finishes; the `wiperight` entrance, which
draws left to right — PowerPoint's Effect Options reads it as *From Right*, and changing
that option there may rewrite the direction; and `reveals:`, whose triggers fire in any
order without spending a slide advance. **Keynote does not play a chart build** — the
chart arrives whole; for a Keynote audience use `animate: together` or split the
categories across slides.

Written and never played in PowerPoint — no check is planned, so each is held to the schema
and to the structure tests only: that a `transition: morph` slide the build wrote glides its
`morph:` placements as the hand-made probe did, and fades in a shape entering the sequence;
that a click away from a trigger advances the slide instead of stepping every trigger forward;
a chart build followed by the slide's other placements on one timeline (`add_chart_build`'s
`then=`, the chart's `bldGraphic` entries and their `bldP` entries in one build list); a
chrome line with `build: last`, whose frame is the last click of the slide's sequence; and a
movie's `<p:video>` node, alone in the tree or beside a build, with the step that starts it,
the click that pauses it and its repeat. The interactive sequence is written in
PowerPoint's own shape, learned back from its save of a deckwright deck — `cancelBubble`,
an `endSync`, a next-condition on the trigger's own click and no previous-condition.

Short of playback, PowerPoint's own object model reads a written transition back. For
`fade`, PowerPoint for Mac (AppleScript, `slide show transition`) reports *Fade* at the
duration `speed:` implies — `fast` 0.5s, `slow` 1.0s. A `<p:transition>` on a template's
master and layouts is inherited too: a slide added in PowerPoint arrives with it. That
confirms the effect and duration are read, not how they play.

When something does repair, the recovery is the learn-back loop in
[`pptx-deck-building.md`](pptx-deck-building.md): author the effect once in real
PowerPoint on named shapes, save, read that slide's `<p:timing>`, and reproduce it
verbatim.

## Adding an entrance kind

1. Add it to `_EFFECTS` in `motion/_tree.py` — `(presetID, presetSubtype, filter,
   duration_ms)`. `ENTRANCES` and the theme's validation follow automatically.
2. **Do not take the preset ID from a blog post or a single implementation.** Two
   independent sources at minimum, and then the learn-back loop before it ships: a wrong
   ID produces a file PowerPoint offers to repair, which strips every animation on the
   slide.
3. Bind a role to it in `theme.md`'s table, and add a case to
   `tests/test_ooxml_schema.py`.
4. The docs gate reads the entrance list, so a kind with no documentation fails the
   suite.
