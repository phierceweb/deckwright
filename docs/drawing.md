# Drawing a picture out of placements, and changing it

How to draw a scene, a map or a mechanism on a slide from icons, lines and blocks, and then
change it on the slides that follow. Read it when the claim is about where things are or what
moves, and no chart, `flow` or single `icon` shows that.

A drawing made this way is native shapes: it takes the theme's colours, stays sharp, and its
parts can be moved in the deck. One mark that is the whole subject is
[a glyph of your own](treatments.md#drawing-what-no-component-draws), a photograph is an
[`image`](components.md#image--a-photograph-and-any-text-reversed-out-of-it), and boxes joined by
arrows are a [`flow`](flows.md).

---

## Table of Contents

- [A drawing, start to finish](#a-drawing-start-to-finish)
- [Place by the canvas, not the grid](#place-by-the-canvas-not-the-grid)
- [Draw a line](#draw-a-line)
- [Stand a figure on a line](#stand-a-figure-on-a-line)
- [Let parts overlap](#let-parts-overlap)
- [List the parts in the order they are read](#list-the-parts-in-the-order-they-are-read)
- [Change the drawing on the next slide](#change-the-drawing-on-the-next-slide)
- [A map](#a-map)
- [Check a drawing](#check-a-drawing)

## A drawing, start to finish

Three slides: a road with something at each end, the same picture with one part moved, and the
same picture with one part swapped for another. The sections below take it apart.

```yaml
theme: base
title: The Road To School
out: ../../out/the-road-to-school/The Road To School v1.pptx
---
title: The school is two miles away, on foot
place:
- connector: {from: [0.06, 0.78], to: [0.94, 0.78], color: muted, weight: 3}
  morph: road
- at: {box: {x: 3%, y: 34.2%, w: 28.1%, h: 50%}}
  morph: home
  icon: {name: home, ink: ink, alt: Home}
- at: {box: {x: 69%, y: 34.2%, w: 28.1%, h: 50%}}
  morph: school
  icon: {name: apartment, ink: accent-1, alt: The school}
- at: {box: {x: 27%, y: 47.3%, w: 18%, h: 32%}}
  bleed: true
  morph: child
  icon: {name: directions_walk, ink: accent-3, alt: A child leaving home}
- at: {box: {x: 3%, y: 85%, w: 28.1%, h: 8%}}
  align: center
  morph: home-name
  prose: {paragraphs: [Home], rung: lead}
- at: {box: {x: 69%, y: 85%, w: 28.1%, h: 8%}}
  align: center
  morph: school-name
  prose: {paragraphs: [School], rung: lead}
---
title: Half an hour later she is half way
transition: morph
carry: previous
place:
- at: {box: {x: 41%, y: 47.3%, w: 18%, h: 32%}}
  bleed: true
  morph: child
  icon: {name: directions_walk, ink: accent-3, alt: The child half way along the road}
---
title: A bus would have her there by now
transition: morph
carry: previous
drop: [child]
place:
- connector: {from: [0.06, 0.78], to: [0.94, 0.78], color: accent-3, weight: 3}
  morph: road
- at: {box: {x: 48.5%, y: 44.7%, w: 23.6%, h: 42%}}
  bleed: true
  icon: {name: airport_shuttle, ink: accent-3, alt: A school bus arriving at the school}
```

## Place by the canvas, not the grid

**Give every part an `at: {box: …}`.** A box is in percents of the canvas, and a line's two
points are fractions of it, so `78%` in one is `0.78` in the other. Both stay put when the
title runs to a second line, which a grid placement does not.

**Make an icon's box square.** The canvas is wider than it is tall, so a square box has unequal
percents: on a 16:9 slide its `w` is its `h` × 9/16, and `h: 32%` goes with `w: 18%`. In a box
that is not square the glyph takes the short side and sits at the top left, which moves it from
where the numbers say.

Choose the ground first, one height that everything stands on, and work up from it. Keep it
clear of the title's two lines and of the slide's foot.

## Draw a line

**A line is a `connector` between two `[x, y]` points**: a road, a wall, a water level, a street.
It needs no `at:`, may slope, and may cross anything.

```yaml
place:
- connector: {from: [0.10, 0.70], to: [0.45, 0.70], color: muted, weight: 3}
- connector: {from: [0.45, 0.70], to: [0.90, 0.45], color: muted, weight: 3}
```

- A bend is two lines that share a point, as here.
- `weight:` is a multiple of the theme's line weight. A road or a street wants 3 to 8.
- `color:` is a colour role. One too close to what the line crosses is refused.
- An `id:` in place of a point joins to the edge of that placement's box, and a glyph stops
  short of its box. Join two icons by points.

For an area use a [`panel`](components.md#panel--a-filled-block-behind-other-content), for a dot
or a place on a map an [`ellipse`](components.md#ellipse--a-disc-a-badge-a-dot-a-step-number).

## Stand a figure on a line

**A glyph does not fill its box, so feet put at the bottom of the box float above the line.** The
gap is part of the drawing and scales with it:

| Glyph | Its feet above the bottom of the box | Its width, of the box |
|---|---|---|
| `man`, `woman` | 1/12 | about a third |
| `directions_walk`, `elderly` | 1/24 | a little over half |
| `boy`, `girl` | 1/6 | under a third |
| `home`, `apartment`, `storefront`, `directions_bus` | 1/8 | two thirds to five sixths |
| `factory`, `park`, `nature` | 1/12 | two thirds to five sixths |
| `airport_shuttle` | 5/24 | nearly all |

So a box's `y` is the line, less its height, plus the gap. The walking child above is 32% tall
and stands on 78%: `78 − 32 + 32/24 = 47.3%`. For a glyph the table does not hold, build it once
with its box on the line, and read the gap off the render.

## Let parts overlap

**A figure's box is about two to four times as wide as the figure**, so two boxes meet long before
two figures do, and the build refuses the slide. Put `bleed: true` on the smaller part. It exempts
that placement from the overlap check, from the slide's edges and from
[`qa`'s `bounds`](qa.md), so nothing but the render says where it has gone.

Do not use it to put words on a part. A label goes beside the drawing or under the line, in a
box that touches nothing, where the build still checks it.

## List the parts in the order they are read

The order in `place:` is the order the parts are painted, back to front, and the order a
screen reader reads them. List the ground first, then what stands on it from left to right, then what
moves, then the labels.

Give each part an `alt:` that says what it is in this picture, *A child leaving home* rather than
*A walking figure*, and `decorative: true` to a part that repeats another. A line, a panel and
a disc take neither.

## Change the drawing on the next slide

**Give every part a `morph:` name on the first slide.** Each slide after it says
`transition: morph` and `carry: previous`, and names only what is different:

| To | On the next slide |
|---|---|
| Keep a part | Nothing. `carry: previous` brings every named part along. |
| Move, grow or recolour one | The same `morph:` name, with the new box or colour |
| Add one | A new placement. Name it if a later slide carries it. |
| Take one away | `drop: [name]` |

Change one thing a slide, and let the title say what changed: the room looks for the difference,
and two differences are two slides.

A part added on the slide that drops another wants no `morph:` name there, as the bus above has
none. With one, `qa`'s `morph-unpaired` asks whether it is the dropped part renamed.

[`transition`](authoring.md#transition) is the reference for all three fields, and
[`lessons.md`](lessons.md#the-moves) for when a changing picture teaches more than a build.

## A map

Streets are lines, places are discs, and the ground is a panel. Draw the few streets the claim
needs and leave the rest out.

```yaml
title: Four calls, one corner
chrome:
  title: {at: {box: {x: 6%, y: 22%, w: 30%, h: 28%}}}
place:
- at: {box: {x: 40%, y: 0%, w: 60%, h: 100%}}
  bleed: true
  panel: {pair: surface}
- connector: {from: [0.40, 0.30], to: [1.0, 0.22], color: muted, weight: 8}
- connector: {from: [0.40, 0.72], to: [1.0, 0.66], color: muted, weight: 8}
- connector: {from: [0.55, 0.0], to: [0.60, 1.0], color: muted, weight: 8}
- connector: {from: [0.83, 0.0], to: [0.80, 1.0], color: muted, weight: 8}
- at: {box: {x: 71%, y: 60%, w: 3.4%, h: 6%}}
  bleed: true
  ellipse: {pair: accent-3}
- at: {box: {x: 74%, y: 72%, w: 3.4%, h: 6%}}
  bleed: true
  ellipse: {pair: accent-3}
- at: {box: {x: 76.5%, y: 52%, w: 3.4%, h: 6%}}
  bleed: true
  ellipse: {pair: accent-3}
- at: {box: {x: 84%, y: 58%, w: 3.4%, h: 6%}}
  bleed: true
  ellipse: {pair: accent-3}
- at: {box: {x: 6%, y: 54%, w: 30%, h: 24%}}
  prose: {paragraphs: [All within an hour and a minute's walk of each other], rung: lead}
```

The title has a box of its own here, because a line of type across the streets reads as part of
the map. Say on the slide when a map is a sketch and not the real plan.

## Check a drawing

Build it, run `bin/run render … --contact-sheet`, and look at each slide for four things the
build does not check: feet on the line, a gap between figures that `bleed: true` let overlap,
type clear of every line, and one difference from the slide before. Then read the slide's `alt:`
texts in order: they should tell the same story as the picture.
