# deckwright docs

Index of everything in this directory. Every doc in the tree is listed here — if you add
one, add its row.

---

## Start here

| I want to… | Read |
|---|---|
| Write a first deck | [`start.md`](start.md) — the file, the components, the places and what fits, on one page |
| Write or edit a `.deck.yaml` | [`authoring.md`](authoring.md) — the wire format, and the index to the rest |
| Fill in one component | [`components.md`](components.md) — its fields and a worked example |
| Fix a build that failed | [`errors.md`](errors.md) — every message, beside its fix |
| Change a deck that exists | [`changing.md`](changing.md) — shorter, reordered, on another theme, edited by hand |
| Build, look at, and fix a deck | [`pptx-deck-building.md`](pptx-deck-building.md) — the workflow |
| Run a command | [`cli.md`](cli.md) — every command and env var |
| Use my own brand template | [`conform.md`](conform.md) — derive a theme, check what it carries |
| Know what a deck gets with no template | [`theme.md`](theme.md) — the built-in design system |

## Authoring

[`start.md`](start.md) first. Then, for what it leaves out: the format, the one component you
are writing, and the message if the build failed.

| Doc | Owns |
|---|---|
| [`start.md`](start.md) | One short page to write a first deck from: the shape of the file, the least each component takes, the names of places, how much fits on `base`, and the traps. |
| [`authoring.md`](authoring.md) | **The `.deck.yaml` wire format.** Glossary, the two-document structure, every slide field, `place:`, the chart block and all 29 chart kinds, `animate:`, what lives in the theme instead — and the component index that routes to the doc below. Read this before writing or editing any deck spec. |
| [`extending.md`](extending.md) | Writing a component: the mistakes that bite, and the checklist for promoting a deck-local one into the library. |
| [`components.md`](components.md) | Every component: every field, every default, a worked example each. Pulled in per component, not read whole. |
| [`errors.md`](errors.md) | Every build error the compiler emits, beside its fix. A lookup doc — arrive with the message in hand. |
| [`glyphs.md`](glyphs.md) | Which `icon:` name to reach for, grouped by what the slide is about. A shortlist into the 4,001 glyphs that ship. |
| [`choosing.md`](choosing.md) | From a claim and some numbers to a treatment: which chart kind, or a `table`, or `stats`, or no graphic at all. Decides *what* to draw. |
| [`treatments.md`](treatments.md) | Which shape a slide earns when it is neither a dataset nor a sequence, what each treatment costs in depth, which of its lines a room can read, what to do when the content ends above the middle, and how to keep a deck from becoming one rectangle repeated. |
| [`lessons.md`](lessons.md) | The four facts to settle before a deck's plan, what changes when a deck is read and not presented, and what each click is for in a deck presented live: the moves a teaching deck makes — predict then see, step through, build or change the picture, fill in a scaffold, hold the answer back — and the spec for each. |
| [`changing.md`](changing.md) | What to do when a built deck has to be shorter, reordered, on another theme, clearer, corrected by hand, reworked or sent to be read, and what each change can break. |
| [`flows.md`](flows.md) | Which process or relationship shape a piece of information earns, which deckwright draws, and which you assemble from primitives. |
| [`drawing.md`](drawing.md) | A scene, a map or a mechanism drawn from icons, lines and blocks, and changed on the slides after it: standing a figure on a line, what may overlap, and what each next slide names. |
| [`pictures.md`](pictures.md) | A photograph or an engraving on a slide: when one earns its place, finding one, licences and credits, how many pixels it needs, cutting it with `focus:`, setting it in the theme's colours with `tone:`, and words over it. |
| [`pptx-deck-building.md`](pptx-deck-building.md) | The build → render → QA loop, animation injection, where each file goes, versioned output, and how a hand-edit gets back into the spec. |
| [`cli.md`](cli.md) | Every command, its flags, the `DECKWRIGHT_*` environment variables, and the external tools each needs. |
| [`compile.md`](compile.md) | Calling the compiler from Python — `deckwright.build_deck` — and the pipeline behind it. |

## The design system

| Doc | Owns |
|---|---|
| [`theme.md`](theme.md) | What a deck gets with **no template at all**: semantic colour roles, contrast-checked pairs, type rungs, the fractional grid, chrome treatment. |
| [`conform.md`](conform.md) | Onboarding a brand template: what `deckwright conform` derives, what it refuses to trust, and how to read its report. |

## Engine internals

Each of these documents a subsystem's behaviour, not its wire format. The wire format is
always [`authoring.md`](authoring.md).

| Doc | Owns |
|---|---|
| [`compile.md`](compile.md) | The build pipeline: the order `build_deck` forces, template slide dropping, what a manifest is as records, how shapes are named, portable paths, and the two derived views. |
| [`placement.md`](placement.md) | `at:` → rect: the forms, the column/row grid, what hangs below something else, reserved regions, chrome bands. |
| [`imagery.md`](imagery.md) | Photographs: fit and crop arithmetic, pixel sampling, the scrim auto-opacity solve, and what text on a picture records. |
| [`charts.md`](charts.md) | The native chart renderer: per-type option sets, the categorical palette, chart build animation. |
| [`panels.md`](panels.md) | HTML rendered to a picture: the theme-as-CSS-variables contract, the cache key, the canvas ceiling. |
| [`icons.md`](icons.md) | SVG → DrawingML: the search order, what an SVG must contain, even-odd filling, and how a glyph is coloured. The names themselves are [`glyphs.md`](glyphs.md). |
| [`motion.md`](motion.md) | Builds, interactive reveals and slide transitions: motion roles, what a click covers, the build-list rules, and the four-layer verification stack. |
| [`services.md`](services.md) | The four external-tool boundaries: what LibreOffice, Poppler, Chrome and Pillow are each asked for, which command needs which binary, and every way they fail. |
| [`utils.md`](utils.md) | The shared primitives: WCAG colour maths, the baked font-advance tables behind every wrap estimate, the fraction vocabulary, reserved-region geometry, the unknown-key wording, the python-pptx drawing floor — and why none of them is a pw-foundation call. |

## Quality

| Doc | Owns |
|---|---|
| [`qa.md`](qa.md) | The automated checks, how much each matters and what to do about it, `--fail-on` — and, just as important, what the layer structurally cannot catch. |
| [`testing.md`](testing.md) | Which changes need a test and which do not, the measured evidence behind that rule, and the guard that keeps the corpus test honest. |

## pw-foundation

`docs/pw-foundation/` is a symlink to the installed framework's own docs — start at
`docs/pw-foundation/modules.md`. `bin/setup` creates the link (so it exists after setup,
not on GitHub); if it is missing, resolve the target with:

```bash
bin/py -c "import pw_foundation, pathlib; print(pathlib.Path(pw_foundation.__file__).parent / 'docs')"
```

Never reach for a third-party library when pw-foundation already provides it — logging, config,
exceptions, parallelism, atomic writes.

## Conventions

New docs follow the house shape: an H1, a one-line purpose, a disambiguation paragraph
when a confusable system exists, a table of contents, prescriptive voice, and an
"Adding a new X" section for anything extensible. Add the row here in the same change —
a partial index is worse than none, because readers treat it as exhaustive.
