# Building PowerPoint decks with deckwright

deckwright assembles decks programmatically with **python-pptx** and renders/QAs them
headlessly. This is the general, tool-level guide — the workflow and the
library gotchas that hold for *any* deck.

---

## Table of Contents

- [Toolchain](#toolchain)
- [The build → render → QA loop](#the-build--render--qa-loop)
- [python-pptx patterns & gotchas](#python-pptx-patterns--gotchas)
- [Body components — composing a slide](#body-components--composing-a-slide)
- [Animations — inject `<p:timing>`, verify in PowerPoint](#animations--inject-ptiming-verify-in-powerpoint)
- [Rendering doc / code cards](#rendering-doc--code-cards)
- [Where everything goes](#where-everything-goes)
- [Versioned output & sharing](#versioned-output--sharing)
- [Hand-editing a delivered deck — carry the edits back](#hand-editing-a-delivered-deck--carry-the-edits-back)

## Toolchain

| Concern | Module / tool |
|---|---|
| Authoring shapes and text | `pptx` (python-pptx) + `deckwright.utils.shapes` / `deckwright.utils.deck` |
| Animation and slide transitions | `deckwright.motion` — see [Animations](#animations--inject-ptiming-verify-in-powerpoint) |
| Doc / code "cards" (rendered snippets) | `deckwright.services.htmlcard` + `deckwright.services.htmlshot` (headless Chrome) |
| Slide rasterization + overview | `deckwright.services.render` (LibreOffice → PDF → images) + `deckwright.services.montage` (contact sheet) |

External binaries and their env knobs (see `.env.example`):

- **LibreOffice** (`soffice`) — `DECKWRIGHT_SOFFICE`; DPI via `DECKWRIGHT_RENDER_DPI` (default 110).
- **fontconfig** (`fc-list`, `fc-match`) — `DECKWRIGHT_FC_LIST`, `DECKWRIGHT_FC_MATCH`; which font
  files the render hands LibreOffice. Optional: without it the render links none.
- **Poppler** (`pdftoppm`, `$DECKWRIGHT_PDFTOPPM`) — the PDF → per-slide image step.
- **A Chromium-family browser** — `DECKWRIGHT_CHROME` (autodetected if unset); `DECKWRIGHT_SHOT_SCALE`
  (default 2), `DECKWRIGHT_SHOT_CANVAS_H` (default 4000 — a card taller than this is clipped by the
  browser and the render is rejected), `DECKWRIGHT_SHOT_TIMEOUT_S` (default 60).

## The build → render → QA loop

To see what the library can do before writing anything, run `bin/run demo` — every
capability in one deck, generated from the exercise registry against any theme, with a
`.content.md` beside it to read instead of opening it.

1. `bin/run build <spec>.deck.yaml` compiles a spec into a `.pptx` and its
   manifest — the normal path, documented in [`docs/authoring.md`](authoring.md).
   A hand-written `build_deck.py` assembling the deck with python-pptx + the
   deckwright helpers is the older one, and still what a deck the spec cannot
   express falls back to. `LOG_LEVEL=ERROR` in front of the command leaves only the result
   and any refusal.
2. `bin/run render <deck>.pptx --contact-sheet` rasterizes every slide to
   `render/<deck>/slide-NN.jpg` and writes `render/<deck>/contact_sheet.png`. It hands
   LibreOffice the installed fonts the deck names first, so the images show the deck's
   own typefaces wherever they are installed. **Where the theme's face is not installed,
   the render sets a substitute** — often wider — and every fit you judge by eye is judged
   in a face the audience will not see. `qa` names it as `font-substituted`; install the
   face before trusting a render for overflow.
3. **View the images — that is the real QA.** Overflow, overlap, low contrast, and
   corner collisions only show up by eye; the contact sheet gives the whole deck
   at a glance. It also shows a slide whose content stops above the middle, which has its
   levers in [`treatments.md`](treatments.md#when-the-content-ends-above-the-middle).

> **QA caveat:** LibreOffice renders the *final* state, so every animated shape
> appears visible. It cannot show reveal / interactive / hidden states — those are
> only verifiable in real PowerPoint (see Animations).

For a deck built by `deckwright build` (i.e. one with a manifest), `bin/run qa <deck>.pptx`
runs automated bounds/reserved/min-font/contrast/overflow checks on top of the eyeball
pass above. It checks the render step 2 left rather than converting again, as long as the
deck has not changed since. See [`docs/qa.md`](qa.md) for what it catches and — the more important
half — what it structurally cannot.

## python-pptx patterns & gotchas

- **Edit existing title runs with `run.text = ...`**, never `text_frame.text = ...`
  (the latter collapses all formatting into one unstyled run).
- **Keep the theme's effects off** every autoshape and connector:
  `deckwright.utils.shapes.drop_theme_effects(shape)` (`solid()` calls it for you).
  `shape.shadow.inherit = False` alone empties the effect list but leaves the shape
  pointing at the template's effect style, whose bevel still applies and whose shadow
  LibreOffice still draws.
- **Colors:** `RGBColor.from_string("27B94C")` — no leading `#`, no 8-digit alpha;
  either corrupts the file.
- **Autoshape text anchors MIDDLE** in render — set
  `text_frame.vertical_anchor = MSO_ANCHOR.TOP` and zero the margins for top-left text.
- **Delete a slide with `deckwright.utils.deck.delete_slide(prs, i)`** — it drops the
  relationship *and* the `sldId`. Removing only the `sldId` leaves an orphan part →
  "Duplicate name" zip warning and a corrupt file.
- Reusable primitives in `deckwright.utils.shapes`: `solid`, `para`, `textbox`, `rrect`,
  `rect`, `notes`, `bring_to_front` and `send_behind` (z-order — python-pptx has no z-order API).

## Body components — composing a slide

A slide has no layout. `deckwright.layouts.compose.render_slide` paints the
backdrop, places the chrome (`kicker`/`title`/`subtitle`), walks the spec's
placements calling one **component** for each, then writes the chrome — over any
placement it touches, so a title told to sit on a painted panel lands above it, and
otherwise [first in reading order](placement.md#chrome-is-written-last-and-read-first).
Components live in
`deckwright.layouts.components` (the registry) with implementations in
`deckwright.components.*`; register one with `@component("name")`. For the spec
side of this — every component's fields and a worked example each — see
[`docs/authoring.md`](authoring.md).

A component takes one argument, `ctx: SlideCtx`, and lays out shapes inside
`ctx.body_rect` — the rectangle its placement was handed. Colour comes off the
slide's live pair, never a fixed role: `ctx.fg()` for text, `ctx.paper()` for
what is behind it, `ctx.dim()` for secondary copy. That is what keeps a
component legible on an `inverse` background as well as on the page.

Paint a fill of your own — a tile, a badge, a panel — and the text on it answers
to *that fill*, not to the slide: `ctx.ink_on(fill)` for readable ink, and
`ctx.accent_on(fill, size_pt=…)` when you want an accent and will accept the ink
where the accent does not measure up. `ctx.accent(size_pt=…)` is the same check
against the slide's own paper. `ctx.color(role)` is the unguarded read, for fills
and strokes.

`ctx.text_align()` / `ctx.text_anchor()` carry the placement's `align:`/`anchor:`;
pass them to `para(align=…)` and `textbox(anchor=…)`. A component that sets no
text calls `_shared.require_default_align(ctx)` so the keys fail loudly instead of
being silently dropped.

It returns a `BodyResult(groups, height)` (frozen dataclass; `as_body_result()` normalizes
a bare group list from a component that skips `height`):

- `groups` — the reveal shape: one list per revealable unit (one bullet
  column, one callout row, …). Each item in a list is either a bare shape id
  (fades in) or `(shape_id, kind)` for a specific entrance, `kind` in `fade` /
  `wipeup` / `wiperight` — see Animations below for how the composer turns
  these into a click build.
- `height` — the vertical inches the component actually consumed, so a caller
  can bound the body against `ctx.body_rect.height` instead of taking the
  component's word for it. `None` if the component doesn't report it.

Worked example: `src/deckwright/components/callouts.py` works out each row's
height once, for its own overflow guard, and reports the sum of them with the
gaps between as `height` — reuse the guard's value, don't recompute it, or the
guard and the reported height can drift apart.

## Animations — inject `<p:timing>`, verify in PowerPoint

python-pptx cannot author animations; you append raw `<p:timing>` OOXML. `deckwright.motion`
is one module per concern — `builds` (shape reveals), `chartbuild` (a chart's own build),
`interactive` (click-to-reveal), `transition` (how the show arrives at a slide) — over a
shared `_tree` that owns the timing skeleton and the one-timing-per-slide rule. The public
helpers are re-exported from the package:

- `add_click_build(slide, spids)` — all target shapes reveal together on one click.
- `add_click_sequence(slide, groups, stagger_ms=0)` — one group reveals per click;
  each item is a `spid` or `(spid, kind)` with `kind` in `fade` / `wipeup` / `wiperight`.
- `add_click_reveals(slide, pairs)` — click a specific trigger shape to reveal its
  target (interactive, any order). One target may appear under several triggers, and
  routinely does: a placement that drew a plate, an icon and two lines of type is four
  trigger shapes for the same reveal.
- `add_chart_build(slide, spid, by)` — a native chart's own build (`by` in
  `category` / `series` / `element` / `all`), emitting `<p:bldGraphic>`/
  `<a:bldChart>` instead of the `<p:bldP>` visibility toggle the builds above
  use — a chart is a `graphicFrame`, not a shape whose visibility can flip.
  Wired from the spec via `animate: by_category`/`by_series` on a chart slide
  (`deckwright.components.chart`); see [`charts.md`](charts.md).
- `add_transition(slide, kind, direction=, speed=)` — a different element entirely
  (`<p:transition>`, no timing tree). Wired from the theme's `motion.transition`; a slide
  opts out with `transition: none`. See [`theme.md`](theme.md#the-decks-transition).

**The expensive lesson:** LibreOffice accepts malformed timing and converts it to PDF
without complaint, but PowerPoint rejects it — it opens with "needs repair" and silently
strips the animation. A reveal build needs the full main-sequence skeleton **and** a
`<p:bldLst>` (omitting the bldLst was the original repair cause).

Verification is four layers, and only the last is real: see
[`motion.md`](motion.md#verification).

The XSD layer is not optional garnish. `<a:chart>` requires `bldStep`; a `<p:bldLst>`
with no children and a `<p:childTnLst>` with no children are invalid too. None of the
three is visible in a render or a PDF, so only the schema catches them.

**`<p:bldP>` is only legal for text-bearing shapes** — `[MS-OI29500]` §19.5.16(c) requires
its `spid` to name an `sp` holding a `t` element with textual data. A picture, a connector
or a text-free icon animates fine, but gets no build-list entry — and no `grpId` on its own
effect node either, since the attribute exists only to name one. That is decided **per
shape**, so a mixed slide carries `grpId` on its text-bearing shapes and not on the rest.
When *every* animated shape on a slide is text-free the build list is omitted entirely.

- **Only real PowerPoint confirms an animation is repair-free.** All three main-sequence
  helpers have now been opened in it, on a deck built from `base`, with no repair prompt:

  | Helper | Status |
  |---|---|
  | `add_click_build` | Byte-verified against PowerPoint's own output, and confirmed at playback — one click cascades the slide. |
  | `add_click_sequence` | Confirmed at playback: one click per group, in order. |
  | `add_chart_build` | Confirmed at playback, including the required `bldStep` — one click per category. |

  Of the wipe variants, `wiperight` is confirmed at playback in PowerPoint for Mac 16 —
  the `line` role's rule draws left to right — and `wipeup` has not been watched there.
  `add_click_build`'s byte comparison was made on a slide whose shapes all bear text, so
  it says nothing about a mixed slide, where some shapes take a `bldP` and a `grpId` and
  the rest take neither.
- **Keynote does not play a chart build.** The same file that builds one category per
  click in PowerPoint shows the chart whole in Keynote. `<p:bldGraphic>`/`<a:bldChart>`
  is the one construct here with a known consumer gap — for a Keynote audience, use
  `animate: together` or split the categories across slides.
- **Wipe direction is inverted vs. the filter name in practice** — a bar that should grow
  *up* uses subtype 1 / `filter="wipe(down)"`; grow *right* (wipe in from the left) uses
  subtype 2 / `filter="wipe(left)"`. PowerPoint for Mac 16 draws `wiperight` left to
  right while its Effect Options reads *From Right*, so changing that option there may
  rewrite the direction. Confirm any new direction in real PowerPoint.
- **When a new animation repairs:** author it once in real PowerPoint on *named*
  shapes → save → read that slide's `<p:timing>` → reproduce it verbatim → diff
  byte-for-byte. (The "learn-back" loop.)

## Rendering doc / code cards

Show what a real doc or snippet *looks like* as a slide image instead of retyping it:

- `deckwright.services.htmlcard.markdown_card(md, filename=...)` wraps markdown in a macOS-style
  window card; `window_card(body_html, filename=..., extra_css=...)` is the generic
  frame for bespoke HTML.
- `filetree_card(folder, rows, filename=..., count=, more=)` renders a file-explorer tree —
  each row is `(label, kind, level)` with `kind` in `file` / `folder` / `hi` (highlighted) —
  the "where this file lives" graphic (docs / rules / skills slides). Scale up with `extra_css`.
- `deckwright.services.htmlshot.render_html_to_png(html, out)` screenshots the card via headless
  Chrome, autocropped to content. `card_to_slide(slide, html, left=, top=, height=)`
  renders **and** places it in one call, returning the picture (use its `.shape_id`
  for animations or `.width.inches` to anchor a callout at its edge).
- Match the card's `max_width` to the render `width` so the shot is tight.
- The `document` body component (`deckwright.components.doccard`) wires this into a
  slide: `document: {source: <path>}` renders a markdown file into a
  window card via `panel_css(theme)` + `place_panel` and places it as a picture
  (`filename`, `max_width`, `side: left|right|full` are optional). `source` is
  resolved **beside the deck spec first**, then as given — the rule `extends:`,
  `image:` and `background:` already follow, so a deck directory stays movable.

## Where everything goes

Four directories, split by how long the thing lives. Getting this wrong is how a
repo ends up with 378MB nobody dares delete.

| Directory | Holds | Committed |
|---|---|---|
| `authoring/` | **Decks you are writing**, and whatever they read. Your content, not the library's. | no |
| `examples/` | **deckwright's own demonstration specs** — a lesson with photographs, the feature tour, the chart catalogue, the table and shape tours. They exist to exercise the library, so they are part of it. | yes |
| `templates/` | **Brand `.pptx` files and the themes derived from them**, side by side. A theme is not deck-specific, so it never lives beside one deck's source. | `README.md` only |
| `out/` | **Everything a command writes** — builds, manifests, renders, PDFs, `qa.md`, `conform/` output. | no |

**`authoring/` and `examples/` are not the same shelf.** A deck you write has no business in
the library's history; a spec that exercises the compiler does. Keeping them apart is
what stops `git add -A` from sweeping your work into a commit — the alternative is
remembering to exclude it every time, which is not a design.

`extract` writes its draft beside the deck it read, and the pictures and movies that draft places in a
`.media` folder beside that: put a client's deck in `authoring/<name>/` and both land with
the spec.

`out/` is disposable by design: deleting the whole directory must never lose anything
but time. If something in there cannot be regenerated by re-running a command, it is
in the wrong place — move it to `authoring/`, or to `examples/` where it belongs to the library.

**One directory per deck, not one directory of decks.** `render` and `qa` both write
beside the `.pptx` they were given, into `render/<deck>/`, so two decks sharing a
directory keep their slides apart — but they do interleave two decks' output in one
place, which is the thing a deck directory exists to keep separate.

**Inside one deck's directory, six things and no more:**

```
out/smoke/
  Smoke.pptx                 the deck
  Smoke.manifest.json        what `qa` reads; it pairs with the deck by name
  Smoke.content.md           the same build as words, for a human to read
  Smoke.beats.md             the same build as its reveal order, click by click
  render/Smoke/              slide-NNN.jpg, the PDF, qa.md, qa.json, contact sheets
  .build/                    generated inputs and intermediates — hidden on purpose
```

A `.pptx` embeds every picture it places, so once a deck is built the sources that
went into it are scratch, not output. The assembled spec and the stand-in
photographs go in `.build/`; the deck's own directory shows the deck, the manifest,
and the render you look at. `conform` follows the same rule — its per-exercise decks
build and are cleaned up in `.build/`, and an exercise that *failed* is deliberately
left there, because the spec that produced a `FAIL` is what you want when you go to
diagnose it.

**Scratch does not go in the repo.** Probe scripts, one-off experiments and
throwaway renders belong in a temp directory outside it. Every `look/`, `check2/`,
`fix-attempt/` that lands under `out/` survives the session that made it and is
indistinguishable from output that matters a week later.

## Versioned output & sharing

- **Never overwrite a deck you have sent someone** — export each iteration as
  `<Name> vN.pptx` under `out/` and bump `N` every time.
- **A `.pptx` is self-contained.** Every image placed with `add_picture` / `card_to_slide`,
  and a `video`'s clip and poster, is embedded inside the file (`ppt/media/`), so only the
  `.pptx` needs to travel (to OneDrive, email, etc.) — the `assets/` and rendered-card PNGs
  stay behind.
- **Fonts are *not* embedded.** The built-in faces travel because every viewer has a
  metric clone of them: Helvetica (Arial on Windows, Liberation Sans under LibreOffice)
  and Courier New for code chips (Liberation Mono under LibreOffice). Georgia, which `base`
  sets its two largest rungs in, comes with macOS and Windows and is substituted elsewhere.
  A brand face is a different matter — for guaranteed fidelity on any machine, use PowerPoint → *Save* →
  **Embed fonts in the file** before sharing.

## Hand-editing a delivered deck — carry the edits back

A build writes the deck from its spec alone, so **building over a hand-edited `.pptx` loses
every edit in it.** Carry the edits into the spec first, then raise the version in `out:` and
build the next one.

**A few edits: `diff`, and type each one into the spec.** `bin/run diff "<Name> vN.pptx"`
compares the deck against its build manifest by shape name and reports what moved, was
retyped, added or removed, and a slide deleted or pasted in. Every shape is named for the
placement that drew it, and PowerPoint keeps that name through an edit. Full command:
[`docs/cli.md`](cli.md#diff--what-a-hand-edit-changed). A placement that hangs below another
has no position in the spec to correct: give one that was moved on purpose a `box:`.

**Many edits: draft a spec of the deck as edited.** `bin/run extract "<Name> vN.pptx"
--theme <theme> -o <new>.deck.yaml`, with the deck still in its build directory, reads the
file for what it states and the spec the build kept for the rest: on a slide matched to its
build by the number in its shapes' names, so a slide moved by hand still counts, a placement
whose words were not touched comes back with its component and most of its fields, and one
whose words were edited is read from the file. A `prose` paragraph split in two comes
back split, and an edited `prose` keeps its `rung:`; a size set by hand is not read back.
An edited `prose` that no longer fits its box comes back in a deeper one. Where that would
overlap something or run off the slide it keeps its box, a comment says how deep it needs to
be, and the next build refuses the slide: move what is in the way, or use fewer words. Any other
words that no longer fit, such as a card's, are refused at the next build, which names the slide:
give them a deeper `box:` or fewer words. A placement that was moved comes back where it was
put, unless the build would refuse the slide so, as where it now overlaps another: a comment then
gives its new place and the build's reason, for you to settle. A placement that was resized comes
back at its old size. A field the file shows but `extract` cannot read, such as a re-cropped picture,
comes back as the spec had it, so check the render of a rebuild against the edited deck. The
draft's `out:` starts a folder of its own. See [`docs/cli.md`](cli.md#a-deck-deckwright-built).

**An edit no spec can state, or a deck with no spec: edit the file.** Work on the latest
`.pptx` with python-pptx, and save it as the next version:

- `Presentation(path)` → find shapes (`shape_type == MSO_SHAPE_TYPE.PICTURE`, or match on
  `.name` / titlebar text) → reposition (`shape.left/top/width/height = Inches(...)`) → add
  new shapes / `add_picture` → `save()` as the next `vN`.
- A slide's title is its title placeholder: `slide.shapes.title` finds it, named
  `s<N>.chrome.title`, or `s<N>.chrome` where a kicker or subtitle shares its frame, one
  paragraph each. Retype its runs in place, and `diff` and `extract` read the new words.
- Repositioning a picture that a connector points at? Re-aim the connector too (set its
  bounding box), or it will float.
- Verify by rendering **that specific file**: `bin/run render "<Name> vN.pptx" --contact-sheet`.

`qa` on a hand-edited deck reports `stale-manifest` and means it: the manifest still
describes the build, so every other finding is about the file that *was* built. The render
is the check that still applies — see [`qa.md`](qa.md#provenance).
