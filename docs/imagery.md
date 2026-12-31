# Imagery — photographs, and the text on them

How `src/deckwright/imagery/` fits a photograph to a box, measures the pixels a line of
text will sit on, and works out what makes it legible: the picture alone, a scrim, or a glow round
the letters. This doc covers the **engine's internals**: the fit arithmetic, the sampler, the
reading of each row, the auto-opacity solve, and
what each of those writes into OOXML.

**To write `image:` or its `scrim:` in a deck spec, read
[`docs/components.md`](components.md#image--a-photograph-and-any-text-reversed-out-of-it);
for a slide's `background:`, [`docs/authoring.md`](authoring.md#background).** The
messages an author sees are [`docs/errors.md`](errors.md). This doc explains what
happens after the spec is parsed.

---

## Table of Contents

- [Why this subsystem exists](#why-this-subsystem-exists)
- [The pipeline](#the-pipeline)
- [Fitting: `cover`, `contain`, `crop`](#fitting-cover-contain-crop)
- [Toning: a copy in two colours](#toning-a-copy-in-two-colours)
- [Masks square the box first](#masks-square-the-box-first)
- [Sampling: what "the colour behind this text" means](#sampling-what-the-colour-behind-this-text-means)
- [Words on a placed picture](#words-on-a-placed-picture)
- [The scrim solve](#the-scrim-solve)
- [Gradients and the reach fraction](#gradients-and-the-reach-fraction)
- [`Backdrop.behind()` — the one question everything asks](#backdropbehind--the-one-question-everything-asks)
- [Painting order, and the page exception](#painting-order-and-the-page-exception)
- [What reaches OOXML](#what-reaches-ooxml)
- [The manifest and the render check](#the-manifest-and-the-render-check)
- [Adding a new fit or mask](#adding-a-new-fit-or-mask)

## Why this subsystem exists

Everywhere else in deckwright a colour pair is known before anything is drawn: the palette
contrast-checked `ink` against `page` when the theme loaded, and the manifest records
both. A slide painted on a photograph has no such pair. What is behind a title in one
corner is not what is behind a footer in the other, and neither is the theme's paper.

So imagery does not assume — it **measures**. Every contrast number a picture slide
records is read out of the source's own pixels, and the scrim opacity is solved to a
target rather than chosen by eye.

## The pipeline

```
toned()          PIL                → with `tone:`, a copy of the file in two colours
fit_image()      aspect arithmetic  → ImageFit (dest rect + srcRect trim)
place_picture()  python-pptx + XML  → the picture shape, cropped never squashed
cells()          PIL                → the window averaged to a grid of colours
Ground           the lines' cells   → Lettering (ink, the colour behind it, a sheet or a glow)
resolve()        the solve          → Scrim (colour, ink, opacity, gradient)
paint_scrim()    XML                → a translucent rect over the picture
Backdrop         held on the ctx    → every later line asks it what it is really on
```

`paint_backdrop()` in `imagery/paint.py` runs that sequence for a slide background;
the `image` component runs the same steps for one placement. Both end by setting or
returning a `Backdrop`, which is the object the rest of the build interrogates.

## Fitting: `cover`, `contain`, `crop`

All of `imagery/fit.py` is arithmetic on aspect ratios. **A source is never distorted
to fit** — it is cropped or it is inset:

- **`cover`** trims the source to the box's shape and fills the box. `dest` is the box.
- **`contain`** shrinks a copy of the box to the source's shape and letterboxes.
  `dest` is smaller than the box, positioned by `align`/`anchor`.

`crop:` applies **first**, trimming the source to a named aspect before the box gets a
say — that is how a portrait shot is told to read as a 16:9 band. The two trims are
composed back onto source fractions by `_compose`, because the second trim is taken of an
already-trimmed window.

Either trim is centred on `focus`, a point of the source, and stops at the source's edge:
`_split` shares what is cut between the two sides. `_carried` restates the point as a
fraction of the cropped window, so the second trim is centred on the same place. The
default is the middle, and it is what a `background:` picture and a movie's `poster:` get.

The trim is carried as the four fractions `a:srcRect` wants, so the source file is
never rewritten. `align`/`anchor` only matter under `contain`; under `cover` the
fitted picture already fills the box.

## Toning: a copy in two colours

`toned()` in `imagery/tone.py` reads the picture's lightness, or one channel of it,
stretches it so that 1% of the pixels clip at each end, and lays it between two hex
colours. Pixels that show nothing are left out of the stretch, and transparency is carried
over. A JPEG is written as a JPEG and everything else as a PNG.

The copy goes in `toned/` under `DECKWRIGHT_CACHE_DIR`, named by a hash of the source's
bytes, the two colours, the filter and the two settings the copy is made with. A changed
picture or a changed theme makes another, and two builds embed the same bytes. `image`
swaps the path before it measures anything, so the fit, the scrim solve and the `Backdrop`
all read the copy. A moving picture is refused, because the copy would hold one frame of it.

## Masks square the box first

`circle` on an oblong box would draw an ellipse. `square()` takes the largest square
inside the box and places it by `align`/`anchor`, so the mask is actually round. The
mask itself is a preset geometry swap on the picture's own `spPr` — `rect`, `ellipse`
or `roundRect` — not a clip path.

## Sampling: what "the colour behind this text" means

`imagery/sample.py` opens the source, crops the window that shows behind a rect, and
averages it down to a grid whose long edge is `CELLS` cells.

That grid size is the whole design. Finer, and one antialiased pixel decides the
scrim for the entire slide. Coarser, and a specular highlight small enough to sit
inside a single letter averages away — which is exactly the highlight that breaks the
letter. The constant is tuned to roughly glyph-stroke scale; it lives in
`sample.py`, not here.

Two more rules make the measurement honest:

- **Transparent pixels are composited onto the base colour first**, because that is
  what the renderer will show through them. So are the corners a `mask:` cuts away, under
  `over:` lines with a glow: `Outline` is the part of the source the mask leaves.
- **`weakest()` returns a percentile, not the minimum.** `TOLERANCE` of the cells are
  allowed to be worse than the reported colour. A hard minimum would let one stray
  specular pixel black out a whole slide.

Decoded images are cached on path plus size and mtime, so editing a source
invalidates it but reusing it across twenty slides costs one decode.

## Words on a placed picture

`imagery/lettering.py` decides how an `image`'s `over:` lines are made to read, and one answer stands
for the whole stack. `Ground.under()` samples the picture behind each `Row` it is given: a box, and the
ratio the type in it needs.

| `scrim:` | Method | What it gives |
|---|---|---|
| absent, `true`, a `pair:` alone, `opacity: auto`, a gradient | `sheeted()`, on one row | The scrim below. The row is the band the lines stand in, at the smallest line's ratio |
| an `opacity:` number | `sheeted()`, on every row of words | The scrim below, as opaque as it says |
| `glow: true` | `glowing()`, on every row of words | The pair whose ink has most to spare at its weakest row, `inverse` on a tie, or what `Ground.beside()` picks (below); its ground as a `glow` where a row falls short |
| `false` | `bare()`, on every row of words | The slide's own ink on the picture as it is |

**The lines are plain** (`OverLine.plain`) unless they glow or `lettering: display` is asked for:
rows 1.2 of their size apart, nothing between two lines, and the two rungs the built-in theme sets in
Georgia in the heading face. Every `scrim:` is then read on one row, the band, and a mask's cut
corners count as picture. The table's rows of words are those of display lettering.

**The rows of words** come from `components/_over.py`: the box each lands in, at the line's alignment,
with 0.12 in added round it on a slide 7.5 in tall. A row that wraps takes the full measure, and
carries a box for each line it wraps to. Under these rows a mask's cut corners and a picture's clear
parts are read as what lies `beneath` them on the slide (`imagery/beneath.py`). Where the words
themselves run onto such ground, `Ground.beside()` reads it, and it picks `glowing()`'s pair in place
of the picture. The band reads nothing beneath: a clear part counts as the slide's own ground.

"To spare" is a row's contrast as a multiple of what it needs: 3.6:1 is 1.2 times enough for a
headline and 0.8 of enough for a small credit. The colour recorded as `bg` is the one the weakest
row stands on. Where every row reads, it is the weakest of those held to the strictest ratio,
because [`contrast`](qa.md) holds the record's one colour to its smallest line.

The glow is drawn by `utils/shapes.py`'s `glow()`, on every run, 85% opaque and one width
for all the lines: 0.30 of the smallest one's size. LibreOffice draws a text box's glow at its first
glowing line's width, so a width a line would not show in `render`.

## The scrim solve

A scrim's colour and its ink are **one contrast-checked palette pair**, so full
opacity is legible by construction. What has to be measured is everything short of
that: the least opacity that still clears the target.

`solve_alpha()` walks opacity upward in fixed steps, compositing the scrim over the
weakest sampled cell at each one, and returns the first that clears `required`. It is
always solvable — at opacity 1.0 the scrim *is* its pair's background colour, and the
palette already checked that pair against its own ink.

This is why an `opacity:` an author writes by hand and an `auto` one are recorded
differently: the auto one is a measurement, and `scrim.checked()` exists to report
what an explicit one *really* produces so QA can disagree with the author.

## Gradients and the reach fraction

A `top` or `bottom` gradient scrim is at full opacity at one edge and clear at the
other, so text near the clear end gets less scrim than the peak opacity suggests.

`gradient_fraction()` answers how much of the peak actually reaches a band, **at the
band's weakest point** — a `bottom` gradient is weakest at the band's top edge, a
`top` one at its bottom. The solve then divides by that fraction to get the peak
opacity to draw.

Two failure modes fall out, and both raise `LayoutError` with the fix in the message:

| Situation | Why it cannot be solved |
|---|---|
| The text sits where the gradient is fully clear | No peak opacity makes it legible. Give an explicit `opacity:` or drop the gradient. |
| The required peak exceeds 1.0 | The text reaches too far into the clear end. Move it toward the gradient's edge, or use a flat scrim. |

## `Backdrop.behind()` — the one question everything asks

`Backdrop` holds the placed picture, the colour painted under it, and the resolved
scrim together. Every line of text drawn afterwards calls `behind(rect, ink=...)` and
gets the hex colour it is *really* on — sampled from the pixels that show at that
rect, composited with the scrim at the opacity the scrim reaches over that band.

A `contain` fit leaves letterbox bands inside the placement. `window_under()` returns
`None` there rather than a lie about the photo, and `behind()` falls back to the
painted base. That fallback is why a caption in a letterbox band still records a
truthful background.

## Painting order, and the page exception

**Any backdrop is painted as a colour first, then embellished with an image.** A theme
that ships no art still renders its own ink legibly, and a picture that fails to cover
the canvas has a known colour underneath rather than whatever the master carries.

The `page` background is the exception, handled by `paint_inherited()`. A master's own
paint is whatever its designer chose — a stretched photograph on some templates, a
`bgRef` on others — so:

- The template paints a **picture**: it is left alone and sampled instead, so the
  brand's art survives and every line records the pixels it truly sits on. The slide
  itself is marked as carrying a backdrop, since deckwright adds no picture shape here and
  the render check would otherwise have nothing to see.
- The template paints a **colour**: deckwright paints over it unless
  `theme/surface.py`'s `inherited_surface()` says that exact colour is already down.
- The template declares **nothing**: that is still a colour. Every renderer shows
  white there, and it is treated as white.

Assuming a master carries the page colour is what once put a deck of dark titles on a
dark blue photograph with the contrast check reporting nothing wrong.

## What reaches OOXML

python-pptx has no API for a masked picture or a translucent fill, so `imagery/draw.py`
writes the elements directly:

| Effect | Element |
|---|---|
| Crop without rewriting the file | `a:srcRect` (via python-pptx's `crop_*` properties) |
| Mask | `prst` on the picture's own `a:prstGeom`, `a:gd` for a rounded radius |
| Glow round letters | `a:glow` in an `a:effectLst`, right after the fill in each run's properties |
| Flat scrim | `a:solidFill` with `a:alpha` inside the colour |
| Gradient scrim | `a:gradFill`, two stops, `a:lin` running down the shape |

A scrim shape clears every existing fill element before inserting its own, and drops
its line and every effect the template's styles would lend it — a scrim is a pane of
glass, not a plate.

## The manifest and the render check

The picture shape is recorded with `rendered="picture"`. That flag is one trigger for
the one QA check that reads pixels instead of the manifest: `qa/imagery.py` opens the
render, measures the **modal** colour around each text box in horizontal bands, and
compares against WCAG AA.

The second is the slide-level `backdrop` flag, set by `paint_inherited()` when the
template's own master paints the picture. There is no shape to carry `rendered`
there — deckwright placed nothing — so without it every deck built on a picture-painting
template would skip the one check that can see what its text really sits on.

The mode, not the mean — glyphs cover a minority of a text box, so averaging drags the
estimate toward the ink and understates how bad the real background is. Bands, not one
box, so a gradient is judged where it is weakest. It is the only check that catches a
scrim the build thought was sufficient and the renderer composited differently. A record with a
`glow` is passed over: the commonest colour in its frame is the picture's, not the one beside its
letters. See [`docs/qa.md`](qa.md).

## Adding a new fit or mask

A **fit** (a third strategy beside `cover`/`contain`):

1. Add the name to `FITS` in `imagery/fit.py` and a branch in `fit_image()` returning
   an `ImageFit`. Express the crop as source fractions — never resize the source.
2. Confirm `window_under()` still tells the truth for it. If the fit can leave part of
   the placement without picture, it must return `None` there.
3. Add an exercise to `src/deckwright/conform/photos.py` (see
   [`testing.md`](testing.md)) — that is the test.

A **mask**:

1. Add the name to `MASKS` in `fit.py` and to `_PRST` in `imagery/draw.py`, mapping it
   to a preset geometry.
2. If the shape is only correct on a square, route the box through `square()` at the
   call site the way `circle` does.
3. Add an exercise.
