# QA — automated checks for built decks

The `deckwright qa` command checks a *built* deck (a `.pptx` plus the build manifest
`bin/run build` writes alongside it) against the automated checks below and writes a
findings report. This is a distinct layer from the "render and eyeball it" QA
described in `docs/pptx-deck-building.md` — that loop is a human looking at
`contact_sheet.png`; this one is a machine reading the manifest, the `.pptx` and,
optionally, a render. Run both. Neither replaces the other — see "What this
layer cannot catch" below for exactly why.

For AI assistants: [`pptx-deck-building.md`](pptx-deck-building.md) covers the render/QA loop end
to end; this doc is the full reference for the automated `qa` command
specifically.

---

## Table of Contents

- [Running it](#running-it)
- [The checks](#the-checks)
- [What the manifest records](#what-the-manifest-records)
- [Severity, what to do, and `--fail-on`](#severity-what-to-do-and---fail-on)
- [Reading `qa.md` and `qa.json`](#reading-qamd-and-qajson)
- [Env knobs](#env-knobs)
- [What this layer cannot catch](#what-this-layer-cannot-catch)
- [Adding a new check](#adding-a-new-check)

## Running it

```bash
bin/run build examples/feature-tour.deck.yaml
bin/run qa "out/feature-tour/deckwright Feature Tour.pptx"
```

`qa` takes the path to a built `.pptx`. It looks for `<deck>.manifest.json`
next to it unless `--manifest` names a different file, and reads the theme
path the manifest itself recorded unless `--theme` overrides it. If the
manifest is missing, `qa` fails with a message telling you to build the deck
first — it never guesses or synthesizes one. A deck built by hand outside the
compiler (no manifest) cannot be QA'd; build it with `deckwright build` or accept
that this layer has nothing to check. The package checks are the exception —
they read the `.pptx` itself, so they stay honest even when the manifest is
stale from a hand-edit.

Every check but two runs off the manifest or the saved file alone and is
effectively instant. `overflow` renders the deck with LibreOffice and extracts text with
Poppler's `pdftotext`; `render-contrast` reads the pixels of that same render. Both cost
it, and `--no-render` skips both when you only want the fast geometry/contrast pass
(e.g. a pre-commit hook).

The render is reused when one already matches. `render` records the deck's SHA-256 and a
digest of every file it wrote in `.build/render.json`; when the deck on disk has those bytes
and the PDF and page images are all still there unchanged, at the configured DPI or finer,
`qa` checks them instead of converting again. `bin/run render` followed by `bin/run qa`
therefore converts the deck once. Any edit to the deck starts a fresh render.

`--outdir` controls where `qa.md` / `qa.json` land (default `<deck-dir>/render/<deck>`).

## The checks

| Check | Reads | Catches |
|---|---|---|
| `bounds` | manifest only | A shape's declared box extends past the slide edges. |
| `placement-fit` | manifest only | A shape's declared box escapes the rect its own placement was given — an overrun onto the neighbouring placement, which `bounds` passes because the shape is still on the slide. |
| `reserved` | manifest only | A shape's declared box intrudes on one of the theme's `reserve:` regions (e.g. the logo wedge). |
| `min-font` | manifest only | A shape's declared font size is below the theme's minimum. A chart's data labels, axis text and legend are recorded as parts of its frame, so they are held to it too. |
| `contrast` | manifest only | A shape's declared foreground/background pair fails WCAG AA (4.5:1 normal text, 3.0:1 at 18pt+). **Severity follows certainty**: a shortfall above 3:1 warns, because the manifest records the pair a component asked for and the real backdrop may be better; below 3:1 nothing behind the text saves it, so it is an error. The build itself never refuses on contrast — it logs `theme_pair_below_aa` and carries on, so a brand's own palette is never unbuildable over a check this layer runs better. Chart text is checked as written into the chart part: each label's ink against the worst stop of the fill it sits on, or against the paper behind the chart when it sits beside its shape. Letters with a glow round them are judged against the glow. |
| `text-fit` | manifest only | A shape whose own recorded text needs more height than the box it declared — text running past its own frame, which `bounds` structurally cannot see. Each line is measured at its own recorded size, and the space recorded after each paragraph but the last is added to it, so a list whose items wrap past the bottom of their column is reported. |
| `fill-ground` | manifest only | A shape filled to stand off what is behind it — an inverse or accent `panel`, `card` or `ellipse`, a `versus` plate, a `diverge` bar, a callout's dot, a `fanout` source — that neither luminance (under 3:1) nor colour (under 35 ΔE) separates from the ground it was laid on, so it all but vanishes: an `inverse` bound to the page's own colour, an accent the page already is. A `surface` fill is a recess by design and records no fill to judge. WARN. |
| `chart-ground` | manifest only | A chart series, or some of its bars, wedges or points, drawn in a colour that neither luminance nor colour separates from what the chart stands on, by `fill-ground`'s rule: an accent the page already is. A colour that only the marks a `highlight:` faded are drawn in is not judged, since it is faded on purpose. The finding names the series, both colours and the role to bind to another colour in the theme. Every kind of chart is read, a line and a wedge being lost the same way. The colours are the build's, so one changed by hand in the file afterwards is not seen, and a manifest from a build before v0.20.0 holds none to judge. WARN. |
| `emphasis-unseen` | manifest only | Words marked `*so*` that look like the words round them: their line is bold already, in the colour marked words take there. A `bullets` heading in the theme's first accent is one, and a bold line over a picture. WARN. |
| `chrome-overlap` | manifest + **the .pptx itself** | A chrome line whose words can land on a placement. Chrome that touches a placement is drawn over it, and the build does not refuse that, so a moved title can print straight through a row of cards. A line is measured where the build tries its ink: as wide as its words when it does not wrap, at its box's anchor — read from the file — when it has a box of its own, and from as high as a stacked line can rise down to its slot. A `panel`, `image` or `video` under the line, or a placement declaring `bleed: true`, is the backdrop it is meant to sit on and is not reported. A slide's number is measured the same way, as the line `'number'`. WARN. |
| `chrome-plate` | manifest only | The plate of slide paper a chrome line gets where no ink reads across the art beneath it, covering part of a placement. The plate is the line's last resort and hides whatever it lands on. WARN. |
| `placeholder` | manifest only | Recorded text that reads like copy nobody meant to ship — nine phrases `deckwright new` seeds, plus `lorem`, `ipsum`, `TODO`, `FIXME`, `[insert`, and a run of three or more `x` in either case. Bare capitalised `TODO` fires unless whitespace and two more capitals follow it — the one exception, and what spares the Spanish *TODO EL MUNDO*; *TODO el mundo* and *TODO, EL MUNDO* are both reported, the second because a comma is not whitespace. `TODO:` fires unconditionally. Lowercase `todo` fires only as `todo:` opening a line, or as `@todo` anywhere. Every recorded row is read — its `lines`, or its `text` where it records none — and so are the slide's speaker notes. `TBD` is deliberately not matched: a deck may legitimately say it. WARN. |
| `overflow` | manifest + render | A line of text the manifest says a shape contains is missing from the rendered PDF's extracted text for that slide. A line the whole page does not hold is asked for again inside the shape's own box, because pdftotext merges side-by-side placements row by row and splices one column's line into the other's. A line on a `plate` — a `code` listing — is asked for inside that plate only, since text run off its plate is still on the page. A slide's number is asked for inside its own frame only, since any page holds its digits somewhere. Every box is read from one `pdftotext -bbox` pass over the render, made the first time a box is needed; where that pass fails no box holds anything, and a plated line is asked for on the page like any other. |
| `render-contrast` | **the render's pixels** | Text on a slide showing a picture — one this deck placed, or one the template paints behind every slide — whose *rendered* surroundings fall below WCAG AA. Measured in three horizontal bands per shape, so a gradient scrim is judged where it is weakest. A line with a glow is passed over: the commonest colour in its frame is the picture's, not the one beside its letters. |
| `font-substituted` | **the render's PDF**, else this machine | A face the deck's runs name that the render did not embed, so it is set in something else and every finding drawn from it — `overflow`, `render-contrast` — judged type the deck does not carry. Read from the fonts the rendered PDF embeds (`pdffonts`), matched through the PostScript names fontconfig gives each family; where `pdffonts` cannot run, from `fc-list`'s installed families instead. The render hands LibreOffice every installed family the deck names (see [`cli.md`](cli.md#render--deck-to-images)), so on a machine with fontconfig a finding means the face is not installed there under that name. A run the render never draws — an equation's maths, set in the Choice branch PowerPoint reads — is not counted. One finding per face, on slide `0`. Runs only when `qa` renders. WARN. |
| `cjk-unrendered` | **the render's PDF** | A slide carrying Chinese, Japanese or Korean text whose page embeds no font fontconfig lists as covering those languages. LibreOffice drew the words blank or as empty boxes, while `pdftotext` still extracts them, so `overflow` passes on text nobody can see. The render links the font `fc-match` picks for each CJK language into LibreOffice's profile whenever the deck carries such text, so this fires where that lookup failed or found no CJK font. Silent when fontconfig or `pdffonts` cannot run. ERROR. |
| `chart-negative` | **the .pptx itself** | A bar or column chart carrying a negative value — not a fault in the file, but one the render cannot verify, because LibreOffice plots it as positive. Line and scatter series are unaffected and are not flagged. See [`charts.md`](charts.md#negative-values-and-why-the-render-cannot-check-them). |
| `chart-datapoints` | **the .pptx itself** | A bar or column chart plotting fewer than four values across all its series — the treatment `choosing.md` says is usually a `stats` row in disguise. The finding quotes that rule. WARN, never an error: the judgement is contextual, and a build that refused it would be wrong more often than the author. Only the six bar and column kinds; a line reads as a direction between ordered points, a pie's slices are the composition itself, and an XY or bubble mark already carries two or three numbers. |
| `series-colour` | **the .pptx itself** | Two series in one chart drawn in the same fill: the theme's accents ran out and the palette cycled, so a reader cannot tell the series apart. A fill given as a scheme reference is resolved through the theme first. WARN. |
| `alt-text` | **the .pptx itself** | A picture, movie, chart or other graphic frame carrying neither alternative text nor Office's decorative flag, or whose only alternative text is an image file name such as `photo.png` or, for a movie, the movie's own name. A table's frame is text a screen reader reaches, and is not asked. Reads the package, so alt text added by hand in PowerPoint counts. WARN. |
| `slide-title` | **the .pptx itself** | A slide with no title placeholder holding words, which PowerPoint's outline and link lists show untitled and a screen reader cannot name: WARN. `build` makes the frame holding `title:` that placeholder, so this is usually a slide with no `title:`, one whose title was deleted by hand, or any slide of a deck built before v0.15.0. A slide titled like an earlier one, spacing aside, is reported on the later slide, naming the first: INFO, since a morph run holds one title across slides on purpose. A title that shares its frame with a kicker or subtitle is compared as all of those lines. |
| `link` | **the .pptx itself** | A click action or hyperlink that cannot reach its target: a jump to a slide the show no longer contains, or declared through a relationship nothing holds (ERROR); a relative jump no show knows (`first`, `previous`, `next`, `last`, PowerPoint's last-viewed and end-show are known), or a web link that is not an `http`, `https` or `mailto` address with a host (WARN). Reads the package, so a link added by hand in PowerPoint is checked too. |
| `link-contrast` | **the .pptx itself** + manifest | A linked shape that holds words, an equation's included, whose template `hlink` colour fails 4.5:1 on the shape's recorded ground. That colour is what Keynote draws a link in, whatever ink the build wrote; PowerPoint and LibreOffice draw the line's own ink. WARN. |
| `rhythm` | manifest only | The run test from [`treatments.md`](treatments.md#the-run-test), counted: the longest run of four or more slides sharing a ground, a mass — plates, type, a figure, a table — and the title's place; how many slides end on a band of rows under their body; a title at the top of every slide with a body; and four or more slides in a row that each reveal one group per click. A hidden slide is left out: it neither breaks a run nor counts in one. Mass is measured from what each placement drew, so a list counts its rows, not the rectangle it was given. INFO: a count to decide on, never a failure. |
| `beats` | manifest only | Reports each animated slide's rhythm — how many clicks the build spends and how many shapes each beat reveals — in the vocabulary the author wrote (`animate: together`, `animate: one_at_a_time`, `reveals:`, a chart's own build). INFO, so it never fails a run on its own; it is the only place a deck's reveal order surfaces beside `<deck>.beats.md`. |
| `morph-unpaired` | manifest only | A `morph:` name new on a slide that arrives by morph while a name of the same component from the slide shown before it — a hidden slide is passed over, and is not checked itself — no longer appears — a shape renamed, which Morph fades out and in rather than gliding; or a morph slide on which no placement carries `morph:` at all. A new name with nothing of its component gone is a shape entering the sequence, and is not reported. WARN. |
| `beat-size` | manifest only | One beat of a *staged* build revealing more shapes than `DECKWRIGHT_MAX_BEAT_SHAPES` (default 6) — a slide that asked to be revealed a piece at a time and delivers most of it on one click. `animate: together`, a chart build and a `reveals:` trigger are exempt: one click is what they declare. WARN. |
| `dead-trigger` | **the .pptx itself** | An interactive reveal that cannot do its job: a hidden shape whose every trigger is itself hidden, so nothing can ever be clicked to show it (ERROR), or a target the slide's main build also reveals, so it is already on screen when the trigger is clicked (WARN). The compiler refuses every spec-level case, so this catches a hand-edit or a regression. |
| `shape-id` | **the .pptx itself** | Two shapes on a slide sharing an id, or an id outside 1..2147483647. Ids are counted per branch of an `mc:AlternateContent`: PowerPoint stores an equation or a 3D model as a Choice and a Fallback copy under one id, and no reader draws both, so that pair is not a duplicate. Two shapes inside one branch, or a branch's shape and one beside the wrapper, still are. |
| `theme-substituted` | manifest + the resolved theme | The recorded `theme_path` was not there, so the theme was resolved by *name* — and the file that answered hashes differently from the one the deck was built against. Every other finding is measured against that other theme's palette, grid and rungs. Pass `--theme` to name the right one. WARN. |
| `stale-manifest` | both | The deck's bytes no longer hash to what the manifest recorded — it was edited after the build, so every other finding describes the file that was built rather than the one on disk. WARN. |
| `shape-name` | **the .pptx itself** | Two shapes on a slide sharing a name, counted per branch like `shape-id`. Legal OOXML and invisible in a render, but it costs the deck the mapping back to its spec — see [Shape names](#shape-names). WARN. |
| `animation-target` | **the .pptx itself** | An animation naming a shape id the slide does not contain. |
| `relationship` | **the .pptx itself** | An `r:embed`/`r:id` nothing declares, or one pointing at a part the package does not hold. A target is resolved against the slide's folder, or from the package root when it starts with `/`. |
| `package` | **the .pptx itself** | The file is not a readable `.pptx`, or a slide part is not well-formed XML. |

The first five read the *manifest*, not the `.pptx` file's actual XML — the manifest
is the compiler's own record of what it meant to place.

**`render-contrast` reads neither.** On a slide whose text sits on a photograph there
is no recorded pair to read — what is behind a title is whatever that picture happens
to be there, blended with whatever scrim went over it — so this one opens the render
and measures the colour actually surrounding each line. It is the only check that can
catch a scrim the build thought was enough and a renderer composited differently, and
it runs only on slides showing a picture — one this deck placed, or the backdrop the
template itself paints, which the manifest records on the slide rather than on any
shape.

**The last four read the saved package**, and they answer a different question: not
"is this slide well designed" but "will PowerPoint open this file at all". PowerPoint
validates the package before it draws anything, and a duplicate shape id, a dangling
relationship or an animation targeting a shape that was never drawn all produce the
same outcome — a repair prompt, and silently discarded content if you accept it.
LibreOffice is far more forgiving, so a render that looks perfect proves nothing here.
Timing is the one tree deckwright writes as raw XML, which is why its targets are checked
against the shapes actually present.

A shape from a placement the author declared `bleed: true` is exempt from `bounds`:
leaving the canvas is the instruction, and reporting it as an error would mean a
bleed-heavy deck could never produce a clean run. The exemption follows the
*declaration*, recorded in the manifest, not the geometry — a shape that escapes
without saying so is still an error. A full-bleed shape (at the origin and at least
slide-sized) is likewise exempt from `bounds` and `reserved` by design — that is
chrome, not a placement bug — and shapes recorded
with `rendered: "image"` are skipped by `contrast` and `overflow`, because a
rasterized panel is not text the manifest can vouch for.

`bounds` and `reserved` are checked once per distinct shape+box — a
multi-paragraph textbox is one geometry no matter how many paragraphs it
holds, so it is not reported once per line. `min-font` and `contrast` are
checked once per *manifest row* — and a row is not always a paragraph.

The composer records one row per chrome paragraph it draws, so a defect on any
line of a title/subtitle stack is caught. The body components do not: each
records one row per shape naming a deliberately **dominant** size and colour.
`callouts` records the head's size and `title` colour for a row that also
holds smaller body copy; `stats` records the value's size and `accent`
against the tile fill for a row that also holds the label. What a row does
not name is not checked — that body copy is never contrast-checked, and that
label's size is never compared to the theme minimum.

`table` is the exception: it records one row per **cell**, each with that cell's
own box, so every cell is contrast- and size-checked and `bounds`/`reserved`
measure the column rather than the table. A finding names the cell —
`'s3.p2.table.r2c4'` — not the table. A cell that reaches with `across:` or `down:`
records the box it really covers, so the check measures the span and not the
first square of it; the cells it swallowed record nothing, because they are not
there to measure.

Two skips remove rows from these checks entirely, silently: `contrast` skips
any record missing a foreground or background colour, and `min-font` skips
any record whose `font_pt` is `null`. Both are common, and the feature tour has rows
of each. **A clean `min-font`/`contrast` run does not mean every line was measured; it
means every line that named a size and a colour pair was.**

## What the manifest records

### Provenance

The manifest opens with what produced it, before the records it describes:

| Key | What it is |
|---|---|
| `build_id` | Identity of the build: the spec, the theme and the deckwright version. The same inputs give the same id. The deck carries it too, as `deckwright:<build_id>` in its core properties' identifier, which is how `diff` finds the manifest for a copy saved under another name. |
| `deckwright` | The version that wrote the file, so an old manifest is recognisable as old. |
| `spec` | The `.deck.yaml` this deck was compiled from. |
| `spec_hash` | That file's contents when it was read. |
| `deck` / `deck_hash` | The `.pptx` written, and its contents. |
| `theme` / `theme_hash` / `theme_path` | The theme, unchanged from before. |
| `room` | The deck document's `room:`, where it has one. `qa` reads the theme at the sizes it gives, and `theme_hash` is of the theme at those sizes. |
| `canvas` | `{"w", "h", "unit": "in"}` — the slide size, rounded like every other inch. |

Each slide records the `transition` it arrives on — the theme's kind, or `none` for a hard
cut — beside its `animations`, and its speaker `notes`, which `diff` compares to tell empty
slides apart. A manifest written before the transition key existed carries none, and `diff`
treats that as unknown. A slide built with a `chrome:` preset records it as `chrome`,
which `extract` drafts back, and one built with `hide: true` records `hidden`.

Paths are written **relative to the manifest** wherever the two share a directory
tree, so a manifest handed over beside its deck carries no absolute home directory,
and the pair survives being moved. `qa` resolves `theme_path` back against the
manifest's own location, and falls back to the recorded `theme` *name* when that
file is not there — which is what lets a deck on `theme: base` be checked by someone
who has the package but not your directory layout. A name resolves against the
reader's own theme directory first, so a deck naming a brand can pick up a different
theme of that name; the recorded `theme_hash` is compared and a mismatch is reported
as `theme-substituted`.

**The three paths are written relative to the manifest**, so a manifest handed over
beside its deck carries no build-machine path, and a deck directory survives being
moved. `qa` resolves `theme_path` against the manifest's own location; an absolute one
— an older manifest, or a build whose theme shared no ancestor with its output — is
used as written, and a path that is no longer there falls back to the recorded name.

`deck_hash` is the one that catches a **hand-edited deck**. Every check below describes
what the build *intended*; open the `.pptx` in PowerPoint, move a box and save, and the
records here still describe the deck as built. `qa` compares the hash on every run and
reports [`stale-manifest`](#the-checks) when they differ — a warning rather than an
error, because hand-editing is the sanctioned way to finish a deck. Once it fires, read
every other finding as history.

### Placements, and the rect a shape belongs inside

Each slide records the placements it drew, before its shapes:

```json
"placements": [
  {"origin": "s1.hero.bullets", "component": "bullets",
   "box": {"x": 0.8, "y": 2.1, "w": 5.767, "h": 4.95}}
]
```

`origin` is the prefix every shape that placement drew carries in its `name`, which is
the only link from a shape back to the rect it was constrained to — `placement-fit`
walks it. `component` is what the placement declared, and the check reads it to exempt
`connector`, which draws *between* two other placements rather than inside its own. `bleed`
is `true` on a placement written `bleed: true`, and absent otherwise; `extract` reads it.

A shape drawn on no placement — chrome, the background — matches no origin and is
simply not measured, so nothing has to list it. A slide that drew no placements at all
records no `placements` key.

`plate` on a shape marks a surface the compiler painted so something else could be read
on it. It is deliberately larger than the text it sits behind, so `placement-fit` skips
it; it is the one overhang the compiler chooses rather than the author. A plate that
records `lines` sets them itself, and `overflow` looks for them inside the plate alone.

### Sizes, when a shape sets more than one

`font_pt` is the shape's *dominant* size — the one `min-font` and `contrast` judge it by.
A shape whose paragraphs sit at different rungs also records `line_pt`, one size per
entry in `lines`:

```json
"lines": ["Precedent is not permission", "Existing code tells you what someone did once"],
"font_pt": 18.0,
"line_pt": [18.0, 13.5]
```

Without it a reader has no way to tell a 13.5pt body line from its 18pt heading, and
measuring both at 18 over-reports the shape's height by half. `record()` refuses a
`line_pt` whose length does not match `lines`, so the two cannot drift apart.

A shape that spaces its paragraphs apart also records `space_after_pt`, the points set
after each line's paragraph — one entry per line, refused on a length mismatch the same
way. A `bullets` column records 8 after every bullet:

```json
"lines": ["•  First point", "•  Second point"],
"font_pt": 16.0,
"line_pt": [16.0, 16.0],
"space_after_pt": [8, 8]
```

`text-fit` adds every entry but the last, which sets no ink below it. A shape without
the field is measured with no space between its paragraphs.

A shape that sets its own line spacing records `line_advance`, how far apart each line's rows
are as a multiple of its size — an `image`'s `over:` lines in display lettering record 1.02 for a big line and 1.2
for a smaller one, and plain ones none. `text-fit` takes 1.2 without it, and counts a line break typed in a line as a row
only where the record has it.

`over:` lines drawn with a glow round their letters (`scrim: {glow: true}`) record its colour as `glow`, beside the picture's own
colour behind them in `bg`.

### Shape names

Every shape is named for the spec node that drew it, in the manifest **and in the
`.pptx` itself**:

```
s7.p2.card#1          slide 7, second placement, a card — its first shape
s7.hero.card#1        the same placement, where the author gave it `id: hero`
s7.chrome.title       a chrome line with its own `at:` — its own frame
s7.chrome             the stacked chrome; its lines are paragraphs in one frame,
                      so the manifest holds `s7.chrome.title` and the package cannot
s7.p4.table.r2c3      a table cell, which is not a shape and so is named only here
s7.bg#1               the slide's background
```

**`#N` counts shapes in the order they were drawn, not the order you would name
them.** Where no colour reads behind a mark, the compiler paints a plate of the slide's
paper *first* and the component draws on top — so `#1` is the plate and the component's
own first shape is `#2`. A geometry finding against `#1` is about the plate, so read it
against the shape it sits behind rather than against the component you named.

PowerPoint preserves shape names through an edit, so the name is what maps a
shape in a hand-edited deck back to the spec that made it — and what the
Selection Pane shows while you are editing.

A placement's number moves when another is inserted above it. Giving it an
[`id:`](authoring.md#placing-components-with-place) fixes its name instead.

### Boxes, rounding, and what is left out

A shape's rectangle is keyed and in inches from the top-left of the slide:

```json
"box": {"x": 0.8, "y": 0.375, "w": 11.733, "h": 1.05}
```

**Inches are rounded to three decimals and point sizes to two.** PowerPoint stores
geometry in EMUs — 914400 to the inch — so dividing back out leaves sixteen digits
of binary residue, and a 13pt line records as `12.99975`. The rounding is an order
of magnitude inside the checks' own tolerances (0.01in at an edge, 0.02in for a
full bleed), so no check can change verdict, and a one-EMU shift no longer rewrites
fourteen digits in a diff.

**A key still at its default is not written.** No `"text": null`, no `"lines": []`,
no `"bleed": false` — about a third of the keys in a deck's manifest. A reader that
wants one falls back to the default on `ShapeRecord`: `rendered` is `"native"`,
`bleed`, `backdrop` and `hidden` are `false`, everything else is `null` or empty.

Read a box with `deckwright.compile.record.box_of(shape)`, which returns
`(left, top, width, height)` or `None`, and the slide size with `canvas_of(manifest)`.
A manifest written before boxes were keyed raises a `SpecError` naming the rebuild.

### Alternative text and links

A shape carrying alternative text records it as `alt`, and one marked decorative records
`"decorative": true`. Both are read back from the shape as written into the package, so
they are what `alt:` and `decorative:` produced, not what the spec asked for.

A shape drawn by a `goto:` placement records `goto`: the slide id or relative jump a click on
it takes. A shape whose text carries `[words](address)` links records their addresses as
`links`, and its `text` and `lines` are the words shown, not the markup.

### Emphasised words

A shape holding a phrase marked `*so*` records its lines as they were typed in `typed`, while
`text` and `lines` hold the words shown. `emphasis` is the colour the phrase was set in, left out
where it kept the line's own ink, and `contrast` holds it to `bg` as it holds `fg`. `unseen` lists
the phrases that came out like the words round them, which `emphasis-unseen` reports. `extract`
reads `typed` to give an unedited line its asterisks back. A manifest from a build before v0.20.0
has none of the three.

### A chart's colours

A chart's frame records the `ground` it stands on and `fills`, one entry for each colour a
series is drawn in:

```json
"ground": "FFFFFF",
"fills": [{"series": "North", "colour": "1F5FA8", "role": "accent-1"},
          {"series": "North", "colour": "8FAFD4", "faded": true}]
```

`role` is the theme's role the colour came from, and is left out where the colour is a fade the
build mixed. `faded` is `true` where only the marks a `highlight:` faded are drawn in the colour,
and is left out elsewhere. A chart with one unnamed series records `"series": ""`. `chart-ground`
reads both fields.

### Movies

A movie is recorded as the picture its poster is, `"rendered": "picture"`, with `clip` beside
it: the first 16 hex digits of the clip's SHA-256. A record with a `clip` is a movie. `diff` and
`extract` match the hash to know a movie again in a deck LibreOffice has saved, which empties
its name. One built with `play: auto` also records `"play": "auto"`, which `diff` holds against
the movies the file starts with the slide.

### Animation steps

A slide's `animations` are one entry per build, each a list of **steps** — one click
each, in order — naming the shapes that arrive:

```json
{"kind": "click_sequence",
 "steps": [["s3.p1.callouts#1", "s3.p1.callouts#2"],
           ["s3.p1.callouts#3", "s3.p1.callouts#4"]]}
```

Names rather than shape ids: an id says nothing to a reader, and is not unique on a
slide — every cell of a table reports its frame's. A shape animated but never
recorded keeps its id as `shape 4`, which at least says which. The motion *role* a
component reported is not recorded; it had already chosen an OOXML preset before the
manifest was written.

### The deck's words

The manifest describes a thousand shapes to say what a few hundred lines of text are —
by line it is about 3.6% content. `deckwright build` therefore writes
**`<deck>.content.md`** beside it: the same build rendered for a reader, slide by
slide, with the chrome as headings, tables as tables, bullets as bullets, speaker
notes as quotes, and a hidden slide marked *(hidden)* beside its number. Each block is labelled with the origin that drew it, so a line you
want to change points at the placement to change it in.

It is derived from the manifest and carries the same `build_id` — one writer, two
renderings, so they cannot disagree. Regenerate it; never edit it.

## Severity, what to do, and `--fail-on`

Look at the slide before changing it: a finding names a place to look, and some are best left
alone. Where the table says to build again and somebody has edited the file, carry the edits
[back into the spec](pptx-deck-building.md#hand-editing-a-delivered-deck--carry-the-edits-back)
first.

| Finding | Severity | What to do |
|---|---|---|
| `alt-text` | `warn` | Write `alt:` on the component that draws the figure, or `decorative: true` where it carries no meaning. |
| `animation-target` | `error` | Build again. A build writes none, so the file was changed after it. |
| `beat-size` | `warn` | Split the placement so each click brings one thing, or write `animate: together` if one click is what you want. |
| `beats` | `info` | Nothing. It reports each slide's clicks; read them beside `<deck>.beats.md`. |
| `bounds` | `error` | Move or narrow the placement. If it is meant to run off the slide, write `bleed: true` on it. |
| `canvas-size` | `warn` | Build again: the manifest does not say how large the slide is, so no text on a picture was measured. |
| `chart-datapoints` | `warn` | Use `stats`, or the shape [`choosing.md`](choosing.md) gives the claim. Leave it where comparing those two or three bars is the point. |
| `chart-ground` | `warn` | Put the chart on another ground: another `background:`, or a `panel` under it with `bleed: true`. If every slide has it, bind the role the finding names to another colour in the theme. |
| `chart-negative` | `warn` | Use `diverge`. The file is right and the render draws the chart wrong, so do not judge the chart by its picture. |
| `chrome-overlap` | `warn` | Give the placement rows below the line, or move the line with `chrome:` `at:`. |
| `chrome-plate` | `warn` | Move the placement clear of the line, or give the line an `ink:` that reads where it lands. |
| `cjk-unrendered` | `error` | Install a Chinese, Japanese or Korean font on the machine that renders. The words are in the deck; only this render lacks them. |
| `contrast` | `error` under 3:1, `warn` above it | Name a `pair:` or an ink that reads. If every slide has it, change the pair in the theme. |
| `dead-trigger` | `error` where the shape can never show, `warn` where it is on screen already | Build again. A spec that asks for this is refused, so the timing was changed in the file. |
| `emphasis-unseen` | `warn` | Take the asterisks out, or give a line that takes a `rung:` one that is not bold. |
| `empty-manifest` | `warn` | Build again. Nothing was checked. |
| `fill-ground` | `warn` | Give the shape another `pair:`. If the theme's own colours are that close, bind the pair to one that stands off the page. |
| `font-substituted` | `warn` | Install the face where the render runs. Until then, take `overflow` and `render-contrast` as approximate. |
| `link` | `error` for a target that is not there, `warn` for an address nothing opens | Point the link at a slide the deck has, or write the whole address, `https://` included. |
| `link-contrast` | `warn` | Leave it unless the deck will be shown in Keynote. For that, move the link onto a ground its colour reads on. |
| `min-font` | `warn` | Shorten the words and set them at a larger rung or `size:`. If a whole rung is too small, raise it in the theme. |
| `morph-unpaired` | `warn` | Give one shape one `morph:` name on both slides. Leave it where one shape leaves and a different one arrives. |
| `overflow` | `error` | Open the slide's picture. If words are cut off or gone, shorten them or give the placement more room. If they are all there, the text was read in another order: leave it. |
| `package` | `error` | Build again, or go back to the last version that opened. |
| `page-count` | `error` | Build again, then render. The file and its manifest hold different numbers of slides. |
| `placeholder` | `warn` | Replace the words. Leave it where the deck means them. |
| `placement-fit` | `error` | Give the placement more room, or shorten what is in it. |
| `relationship` | `error` | Build again, or go back to the last version that opened. |
| `render-contrast` | `warn` | Under a picture's own `over:` lines, take out a `scrim: false`, or raise an `opacity:` you set. Write a line laid across a picture some other way as one of its `over:` lines, or give the picture a `scrim: {opacity: …}`. Or move the line to a calmer part of the picture. Where the finding says nothing is showing through, change the ink. |
| `reserved` | `error` | Move the shape off the region the theme keeps clear, usually with a narrower `cols:`. |
| `rhythm` | `info` | Decide. Change a slide in the run with a lever from [`treatments.md`](treatments.md#the-run-test), or keep the run if it is meant. |
| `series-colour` | `warn` | Drop a series or split the chart. A theme with few accents can bind more. |
| `shape-id` | `error` | Build again, or go back to the last version that opened. |
| `shape-name` | `warn` | Name the copy something else in the file, so `diff` can tell it from the shape it was copied from. |
| `slide-title` | `warn` for a slide with none, `info` for one repeated | Write a `title:`. Leave a title repeated across a morph run; tell any other two apart. |
| `stale-manifest` | `warn` | Carry the hand-edits back with `diff`, then build the next version. Until then every other finding is about the deck as it was built. |
| `text-fit` | `warn` | Shorten the words, or give the placement more rows. |
| `theme-substituted` | `warn` | Run again with `--theme` naming the theme the deck was built with. |

**`--fail-on info` exits non-zero on any deck that animates**, because `beats` is emitted for
every animated slide rather than only when something is wrong. `--fail-on warn` is the
threshold that treats findings as faults. Findings are data, not exceptions — a
deck with findings still builds and `qa` still exits 0 unless you pass `--fail-on`:

```bash
bin/run qa "out/feature-tour/deckwright Feature Tour.pptx" --fail-on error
```

exits non-zero only if the worst finding meets or exceeds the named severity
(`error` / `warn` / `info`). Without `--fail-on`, `qa` always exits 0 regardless
of what it found — it is a report, not a gate, until you opt into one.

A manifest with no `slides` — an empty list, or the key missing entirely —
adds one more finding: `empty-manifest`, `warn` severity, slide `0`. Without
it, a manifest with nothing to check would silently report zero findings, the
same as a deck that was checked and found clean; this finding is what tells
those two apart.

A manifest whose recorded canvas is not a positive width and height adds
`canvas-size`, `warn`, slide `0`, for the same reason: a render's pixels can
only be mapped to slide coordinates through that canvas, so `render-contrast`
measures nothing at all — and a check that measured nothing must not read the
same as a check that found nothing.

## Reading `qa.md` and `qa.json`

`qa.md` opens with a one-line severity tally, then one `## Slide N` section per
slide that has findings, each finding one bullet with a severity icon
(`✗` error, `!` warn, `·` info), the check name, and its detail string. Slides
with no findings are omitted entirely — an empty section would just be noise.
Findings are sorted slide-ascending, worst-severity-first within a slide.

`qa.json` carries the same findings as a flat list — `slide`, `check`,
`severity`, `detail`, `box` (the shape's declared rectangle as
`{"x", "y", "w", "h"}` in inches, or `null`), `shape` (the shape's name, or
`null`) — plus a `counts` object, for a script to gate on without re-parsing
markdown.

## Env knobs

Read at call time, so a long-lived process
picks up `.env` changes between calls:

| Var | Default | Controls |
|---|---|---|
| `DECKWRIGHT_PDFTOTEXT` | `pdftotext` | The Poppler binary the `overflow` check shells out to. |
| `DECKWRIGHT_PDFTOTEXT_TIMEOUT_S` | `60` | Seconds before that call is killed. |
| `DECKWRIGHT_SOFFICE` | `soffice` | The LibreOffice binary `qa` uses to render (unless `--no-render`). |
| `DECKWRIGHT_PDFTOPPM` | `pdftoppm` | The Poppler binary that rasterizes that render's PDF. |
| `DECKWRIGHT_RENDER_DPI` | `110` | Rasterization DPI for that render. |
| `DECKWRIGHT_PDFFONTS` | `pdffonts` | The Poppler binary `font-substituted` and `cjk-unrendered` read the render's embedded fonts with. |
| `DECKWRIGHT_PDFFONTS_TIMEOUT_S` | `60` | Seconds before that call is killed. |
| `DECKWRIGHT_FC_LIST` | `fc-list` | The fontconfig binary those checks ask for PostScript names and CJK coverage, and `font-substituted` falls back to for installed families. The render asks it for the font files of the faces the deck names. |
| `DECKWRIGHT_FC_MATCH` | `fc-match` | The fontconfig binary the render asks for each CJK language's font, when the deck carries CJK text. |
| `DECKWRIGHT_FC_LIST_TIMEOUT_S` | `20` | Seconds before either fontconfig call is killed. |

## What this layer cannot catch

Read this section before trusting a clean `qa` run. A reader who over-trusts
this layer is worse off than one who knows its edges — treat every check here
as a strong signal on a narrow slice of "is this deck okay," not a guarantee.

- **Nothing here watches an animation play.** LibreOffice draws a slide's *final* state, so
  a build mid-reveal is invisible to the render and a transition produces byte-identical
  images with and without one. `beats`, `beat-size` and `dead-trigger` read the timing
  *structurally* — how many clicks, how many shapes per beat, whether a trigger can fire.
  Whether the order teaches the room anything is a judgement, and `<deck>.beats.md` exists
  so you can read the reveal order in words and make it. Whether five consecutive slides
  share one rhythm is the run test applied to motion; `rhythm` counts the run, and whether
  each click still changes what the room learns stays a judgement.
- **A trigger that emphasises rather than reveals is not judged.** `dead-trigger` looks for
  entrance effects. An interactive trigger that animates a shape already on screen is
  legitimate hand-authored PowerPoint, and this layer cannot tell it from a reveal someone
  broke.
- **A shape's declared box is not its rendered text extent.** `bounds` checks
  the box the manifest recorded for a shape — it has no way to know whether
  the text *inside* that box overflows the box's own edges. This is exactly
  how a real bug shipped earlier in this project: a bulleted list rendered a
  foot off the bottom of the slide while every geometry check reported clean,
  because the shape's declared frame was on-slide even though its rendered
  text was not. If a component can grow taller than its declared box (long
  bullet lists, unbounded user content), that risk lives entirely outside what
  `bounds` can see.
- **A shape can still overlap a neighbour without leaving its own rect.**
  `placement-fit` closes the case where a component draws past the rectangle it
  was handed. It does not close the case where the box is legal and the ink is
  not. A `box:` placement is exact geometry and is never narrowed, so two boxes
  the author wrote may legitimately overlap, and a `plate` is exempt by
  declaration. Rotation and effects are absent from the manifest by construction —
  `Box.from_emu` reads the shape's transform and nothing else — so shadows, a
  centred outline straddling its own edge, `fanout`'s rotated arrowhead and
  PowerPoint's own table auto-grow are rendered ink that no box check can see.
  The render remains the only thing that catches those, by eye.
- **Text inside a rasterized panel is invisible to `pdftotext`.** Anything
  recorded as `rendered: "image"` (HTML-card screenshots, doc/code panels) is
  skipped by `contrast` and `overflow` on purpose — checking it would report
  false losses for text a PDF extractor structurally cannot read. That also
  means those panels get *zero* automated coverage: overflow, illegible type,
  and low contrast inside a screenshotted card are only caught by eye. See
  `docs/panels.md` for the full panel pipeline and what choosing a panel over a
  native shape costs.
- **`placeholder` reads the manifest's words, so a panel hides its copy too.**
  Scaffold or `TODO` text inside an HTML card or a doc/code panel is a picture by
  the time the deck is written, and never reaches the manifest as text — the same
  blind spot `contrast` and `overflow` have there. Nor does the check read intent:
  it matches literal phrases, so a real sentence that happens to contain one is
  reported, and copy that is placeholder in every sense but its wording is not.
- **`placeholder` knows nine phrases of the deck `new` writes, and no more of it.**
  They are the title of each slide after the cover, the cover's subtitle, and the chart's
  source line, *Source: made-up counts*, so an unedited deck draws a finding on every slide.
  Its other words and all its figures pass, as they would in a deck someone wrote: a slide
  with a new title and the old chart is not reported.
- **The x-run is matched in either case, and asks nothing about what it stands for.**
  A masked identifier (*Card ending XXXX 4242*), a Roman numeral (*Section XXX*) and a
  front-matter page reference all report alongside a real `xxx` placeholder. Three or
  more `x` standing as a word of their own is the whole test — a run inside a word or
  between digits (*maxxxx*, *1xxx2*) is not one.
- **`text-fit` sees only what a component records.** A shape whose paragraphs sit at
  different rungs records a `line_pt` — one size per line — and each is measured at its
  own. A multi-line record *without* those sizes is skipped rather than guessed at,
  because measuring a body paragraph at its heading's size over-reports by a wide margin
  and would fill a sound deck with invented findings. So a component that records a
  heading and its copy under one `font_pt` is invisible to this check until it records
  the sizes too. Space between paragraphs is counted only where a component records
  `space_after_pt`; `bullets` does, and a shape without it is measured as though its
  paragraphs touched.
- **How strongly a glow is drawn, no check sees.** `contrast` judges the letters against the glow's
  colour as if it were solid, and `render-contrast` passes over them. A glow
  raises the contrast beside the letters and does not promise 4.5:1 there, so look at the render,
  and take the sheet, by dropping `glow`, for lines that do not read in it.
  PowerPoint and Keynote draw their own.
- **Every width this layer measures is only as good as the face's metrics.**
  `text-fit`, and the height arithmetic every component uses to size its own
  boxes, are computed from per-character advances — and deckwright ships those for
  the families [`theme.md`](theme.md#the-face-and-whether-deckwright-can-measure-it)
  lists, plus CJK measured on its em square. A theme
  naming anything else is laid out against a deliberately loose ceiling, so a
  clean `text-fit` on such a deck means "nothing overflowed the widest estimate
  available," not "the text fits." The build says so at the time:
  `warning theme_face_unmeasured` names the face and the role. Read that warning
  before trusting this section. It compounds when the face is also **not
  installed** where the deck is opened — the build reserves ceiling width, the
  renderer substitutes something narrower, and a slide that overlaps for your
  audience reports clean for you. See
  [`theme.md`](theme.md#the-face-and-whether-deckwright-can-measure-it) for the
  table of measured families and what to do about it.
- **`font-substituted` answers for this render, not for the deck.** It reads the fonts
  the rendered PDF embeds, so it catches a renderer that cannot reach a face `fc-list`
  says is installed. The render links each such face into LibreOffice's profile before
  converting, so what it mostly reports is a face missing from the machine that rendered. It matches a face to an embedded font by name and by the PostScript
  names fontconfig reports, so without fontconfig — macOS does not ship it; `brew install
  fontconfig` supplies it — a face whose PostScript name differs from its family name
  (`游ゴシック` is `YuGothic`) is reported substituted when it was not. Without `pdffonts`
  it falls back to asking `fc-list` which families are installed, and without either it
  says nothing, and `--no-render` makes it say nothing by design. What it does answer for
  is the box that rendered, which is the one whose pixels `overflow` and `render-contrast`
  read.
- **`cjk-unrendered` trusts fontconfig's language lists.** A page passes when it embeds
  any font fontconfig says covers Chinese, Japanese or Korean, so a CJK font missing only
  the glyphs a slide uses still passes, and a font fontconfig cannot see fails. The laptop the deck is
  finally opened on is unobservable from here: a face present on your machine and
  missing on the presenter's substitutes there, and nothing in this layer sees it.
- **`alt-text` checks that words are there, not what they say.** Alt text reading
  "chart" passes. Only pictures and graphic frames are asked: a glyph `icon` is a drawn
  shape, and a screen reader in PowerPoint announces an unlabelled one without this
  check reporting it. Office's decorative flag is written from [MS-ODRAWXML]'s schema;
  the extension URI it sits under is not in that document, but PowerPoint for Mac 16
  reads the flag — *Mark as decorative* shows ticked — and writes the same extension
  back, `{C183D7F6-B498-43B3-948B-1728B52AA6E4}` around `adec:decorative val="1"`.
- **A `video` is its poster to every check.** Text over a movie is judged against the poster
  frame, in the manifest's colours and in the render's pixels alike, never against another
  frame of the clip. Nothing here plays a movie or reads its codec, so `qa` cannot tell
  whether one plays.
- **`min-font` and `contrast` see rows, not lines.** A manifest row can stand
  for a whole multi-paragraph shape under one dominant size and colour, and a
  row that names no size (or no colour pair) is skipped without a finding —
  see "The checks" above for which components record which. Text can
  therefore be too small, or below AA, on a deck these two report clean.
- **`contrast` trusts the manifest's recorded colours, not a sampled pixel.**
  If a component records the wrong foreground or background role — e.g. the
  page background role instead of the dark image actually behind a shape —
  the check computes a ratio for colours that were never really adjacent on
  the slide. It is exactly as accurate as the compiler's own bookkeeping.
  `render-contrast` is the answer to that on a slide carrying a picture, and
  only there — everywhere else the manifest's colours are all anything reads,
  and `--no-render` removes even that.
- **The render is LibreOffice, not PowerPoint.** Font substitution and text
  metrics differ between the two, so `overflow`'s judgment of what did or
  didn't survive rendering is a strong signal, not a guarantee — a line that
  fits in LibreOffice's font substitute could still clip in real PowerPoint,
  and vice versa. Animation states are also irrelevant here: LibreOffice
  renders the final built state, so a `qa` render cannot see a click-reveal
  that never gets to that state. A **slide transition** is invisible to this
  layer twice over: it produces identical renders, and it touches nothing in the
  manifest, so no check reads it at all. Schema validity and child order for both
  are covered by `tests/test_ooxml_schema.py`, not by `qa` — see
  [`motion.md`](motion.md#verification). It cuts the other way too: LibreOffice's
  importer has its own faults, so a render finding can mean the deck is fine
  and the renderer is not. A `table` row that is entirely a vertical merge is
  legal OOXML which LibreOffice mis-imports, dropping the table's last row and
  moving the whole table — `inspect` and the manifest both read correct.
  Isolate before believing either side: build the shape with one variable
  changed and render both.
- **A structural readback is not a render.** `tests/test_templates.py` builds every
  exercise against every real template and reads the result back out of the
  file, which is a strong check on what the compiler *wrote* and no check at
  all on what a renderer *does with it*. The vertical-merge fault above passed
  the corpus against all eleven templates and was caught only by rendering a
  built deck. A capability is not proven until something has looked at it.
- **`overflow` is a normalized substring search, not a layout check.** It
  proves a line of text landed *somewhere* on the rendered page — not that it
  landed inside its own shape, not that it isn't overlapping another shape,
  and not that it wasn't shrunk to the edge of legibility to fit. Matching
  ignores case, spacing, and hyphens — `pdftotext` rebuilds a line the
  renderer wrapped at a hyphen as either `nontext` (reading order deletes the
  hyphen) or `non- text` (`-layout` keeps it at the row break), and neither
  is loss — but that same leniency means a garbled or reordered rendering of
  the right characters would not be flagged either.
- **A line its own box cannot be read for still reports a false `overflow`.** Both
  whole-page extractions read a page row by row, so where two columns sit side by
  side the neighbouring column's text lands *between* the halves of a line the
  renderer wrapped. The check answers that by asking again inside the shape's own
  box, which resolves the ordinary two-column case — but only when `qa` renders,
  and a `pdftotext -bbox` pass that errors is logged and treated as a miss, so the
  finding comes back. On a single `[error] overflow` it is still worth a look at the
  render.
- **None of these checks are a design review.** Visual hierarchy,
  alignment, spacing balance, and "does this look intentional" are out of
  scope entirely — closing that gap is separate work, not this one.

## Adding a new check

A manifest-only check is a function `(manifest: dict, theme: Theme) -> list[Finding]`
in `src/deckwright/qa/geometry.py`. That `dict` is the serialised form of `ShapeRecord`,
`PlacementRecord` and `SlideRecord` in `src/deckwright/compile/record.py` — read those
dataclasses for the keys and their units rather than inferring them from a built deck's
JSON. `manifest.py` only writes them. One that
needs the render goes in
`src/deckwright/qa/textflow.py` (extracted text) or `src/deckwright/qa/imagery.py`
(pixels, taking the rendered images rather than the theme); one that reads the saved
package goes in `src/deckwright/qa/package.py`, taking the deck path alone — unless it asks
something other than "will PowerPoint open this file": what the chart parts say about the
charts is `src/deckwright/qa/charts.py`, what a screen reader is told about each figure is
`src/deckwright/qa/alt.py`, what each slide is called is `src/deckwright/qa/titles.py`, and
what the timing says is
`src/deckwright/qa/motion.py`, which reads the manifest for the rhythm and the package for a
reveal that cannot fire. Wire it into
`run_qa` (`src/deckwright/qa/runner.py`) — inside the `if render:` block if it needs one —
and give every `Finding` a `severity` that matches the table above: `error` for a
placement/content defect the audience will notice, `warn` for a quality issue worth a
human decision. Add its row to "The checks" table, its severity and what to do about it to the
table under "Severity", and, if it has a blind spot, a bullet in "What this layer cannot catch."
