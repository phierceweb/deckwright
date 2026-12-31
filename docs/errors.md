# Errors — every build message, beside its fix

A lookup doc. Arrive with the message in hand and search this page for the words in it.
Every message below is the real output of `bin/run build` on a real broken spec: the
compiler prints one line and exits `1`. (Long messages wrap in a terminal; they are
single lines.) When two or more slides' layouts are refused in one build, each message
arrives unchanged in one list, under its slide number — see
[`docs/cli.md`](cli.md#build--spec-to-deck). The last four sections carry the refusals
the other commands make before they write anything; a tool or runtime failure from
`render` and `qa` is [`docs/services.md`](services.md).

Nothing here explains the format — that is [`docs/authoring.md`](authoring.md), and the
per-component field tables are [`docs/components.md`](components.md). A finding on a deck
that *did* build comes from `deckwright qa` instead: [`docs/qa.md`](qa.md).

---

## Table of Contents

- [Old-format constructs](#old-format-constructs)
- [The deck document](#the-deck-document)
- [The slide](#the-slide)
- [A placement](#a-placement)
- [The chrome block](#the-chrome-block)
- [Placement geometry](#placement-geometry)
- [The chart block](#the-chart-block)
- [Components](#components)
- [Themes written before the cutover](#themes-written-before-the-cutover)
- [Images, themes and templates](#images-themes-and-templates)
- [Too much content](#too-much-content)
- [External tools](#external-tools)
- [The command line](#the-command-line)
- [The glyph bundle](#the-glyph-bundle)
- [Finding a picture](#finding-a-picture)

---

## Old-format constructs

Every deleted construct fails with a message naming its replacement.

| Message | Fix |
|---|---|
| `bad.deck.yaml: slide 1: 'layout' is gone — a slide has no layout; put components under 'place:' and pick a backdrop with 'background:'` | Delete `layout:`. Add `background: inverse` if the slide was a `title`, `divider` or `close`; put its component in a `place:` entry. |
| `bad.deck.yaml: slide 1: 'body' is gone — a component's name is its own key inside a 'place:' entry, e.g. place: [{at: {cols: full}, bullets: {items: [...]}}]` | Delete the `body:` wrapper and put the component in a placement, keyed by its own name. |
| `slide 1 (component 'chart'): chart kind 'pie' takes one series, got 2 ('Ours', 'Theirs') — a pie is one whole cut into named parts, so a second series has nowhere to go. Chart the one that matters, or use 'column-stacked-100' to compare both` | A pie or doughnut colours one series per point; a second has nowhere to go, and python-pptx keeps only the first. |
| `slide 1 (component 'chart'): 'type' is gone — a chart's type is now 'kind', e.g. kind: column-stacked` | Rename `type:` to `kind:`. |
| `slide 1 (component 'chart'): 'categories' is gone — each category is a row in 'data', e.g. data: [{category: Q1, values: {Ads: 20, Organic: 15}}, ...]` | Replace the `categories` list with one `data:` row per category. |
| `slide 1 (component 'chart'): 'series' is gone — series names are the keys of each row's 'values' mapping in 'data', e.g. data: [{category: Q1, values: {Ads: 20, Organic: 15}}, ...]` | Move each series' numbers into the `values:` mapping on the row they belong to. |
| `slide 1 (component 'chart'): 'highlight' is gone as a top-level index — it's now per-row: set 'highlight: true' on the row you want highlighted` | Delete the index and put `highlight: true` on the row itself. |
| `bad.deck.yaml: slide 1: 'reveal' is gone — use 'animate', e.g. animate: one_at_a_time instead of reveal: per-item` | Rename to `animate:` and use the new vocabulary. |

The old component names are gone too: `bullet-column` is `bullets`, `callout-list` is `callouts`, `stat-tiles` is `stats`, `doc-card` is `document`. So are the four layouts and every field only they read — `name:`, `tagline:`, `heading:`, `date:`, `part:`. A divider is now `background: inverse` with a `kicker:` and a `title:`.

## The deck document

| Message | Fix |
|---|---|
| `bad.deck.yaml: deck config: missing required field 'theme'` | Add `theme: base` to the first document. |
| `bad.deck.yaml: no slides — a deck needs at least one slide document` | Add a `---` and a slide document after the deck document. |
| `bad.deck.yaml: no output path — set 'out:' in the deck config or pass --out` | Add `out: ../out/name/Name v1.pptx` — its own directory, because `render` and `qa` both write beside the deck and two decks sharing a directory mix their files in it. |
| `bad.deck.yaml: deck config: 'sections' must be a list, got str` | Use YAML list syntax: `sections: [One, Two]`, not `sections: One, Two`. |
| `bad.deck.yaml: deck config: unknown field 'section'; did you mean 'sections'?` | The deck document's chapter list is plural. `section:` is a *slide* field. |
| `bad.deck.yaml: deck config: 'numbers' must be true or false, got 'all'` | `numbers:` takes `true` or `false`, or a word such as `yes` or `off`; leave it out for a deck without slide numbers. |
| `bad.deck.yaml: deck config: 'room' must be a number from 3 to 12, how many screen heights back the farthest seat is, got 'large'` | Divide the farthest seat's distance by the height of the picture. A desk is about 3, a meeting room 5 or 6. |
| `bad.deck.yaml: deck config: sections: the link '[One](ftp://x.io)' — 'ftp://x.io' is not a web address — a link opens http://, https:// or mailto:, and anything else is run or opened as a local file. Put a backslash before the bracket to show it as text` | A section name is copy a `nav` sets, so its links are checked like any other. Fix the address, or escape the bracket. |
| `bad.deck.yaml: deck config: unknown field 'author'; known fields: theme, title, sections, extends, out, lang, numbers, room` | The deck document takes exactly those eight. |
| `bad.deck.yaml: deck config: unknown field 2021-01-01; known fields: theme, title, sections, extends, out, lang, numbers, room — YAML reads 2021-01-01 as a date; quote the key` | YAML turned the key into a date before deckwright saw it, so the message names it as YAML read it. A date, a boolean or `~` in a key position is almost always a stray line; delete it, or quote it if it was meant as text. |
| `bad.deck.yaml: invalid YAML — while scanning a quoted scalar …` | A quoting or indentation mistake. The message names the line and column. |
| `bad.deck.yaml: invalid YAML — 'maybe' is not a boolean …` | A `!!bool` tag on a word YAML cannot read as true or false. Drop the tag, or write `true`, `false`, `yes`, `no`, `on` or `off`. |
| `extension module not found: /path/to/my_components.py` | `extends:` is resolved beside the deck spec, and the message names the full path it tried. |
| `failed to import extension module my_components.py: body component 'card' is already registered` | The custom component's `@component("…")` name collides with one that ships. Rename yours. |

## The slide

| Message | Fix |
|---|---|
| `bad.deck.yaml: slide 1: unknown field 'subtile'; did you mean 'subtitle'?` | A typo. Take the suggestion. |
| `bad.deck.yaml: slide 1: unknown field 'footer'; known fields: title, kicker, subtitle, notes, section, animate, transition, background, place, chrome, id, lang, carry, drop, hide` | A slide takes exactly those fifteen. Content goes in a placement. |
| `bad.deck.yaml: slide 1: unknown field true; known fields: title, kicker, subtitle, notes, section, animate, transition, background, place, chrome, id, lang, carry, drop, hide — YAML reads an unquoted yes, on or true as the boolean true; quote the key` | A theme reads an unquoted `yes`, `on` or `true` as `true`, and `no`, `off` or `false` as `false`, in a key as in a value; a spec keeps `yes`, `no`, `on` and `off` as written, so there only `true` and `false` arrive as booleans. Every unknown-key message, in a spec or a theme, names such a key as YAML read it — `true`, `false`, `null`, a date or a number — and ends with this note. |
| `bad.deck.yaml: slide 2: 'hide' must be true or false, got 'later'` | `hide:` takes `true` or `false`, or a word such as `yes` or `off`; leave it out to show the slide. |
| `bad.deck.yaml: slide 1: 'background' must name a colour pair ('page', 'inverse', 'accent-1', …) or be a mapping with 'image:', got ['dark']` | A background is one pair name or an image mapping, never a list. |
| `no colour pair 'dark'; declared pairs: accent-1, accent-2, accent-3, accent-4, inverse, page, page-muted, surface` | The name is not a pair this theme declares. The message lists the ones that are, which depends on how many accents the theme binds. |
| `bad.deck.yaml: slide 1 (component 'bullets'): item 2 is a dict, not a line of text — a bullet holding a comma or a colon needs quoting, or YAML reads it as a mapping` | `- One thing, then another` is a YAML *mapping*, not a string. Quote it: `- "One thing, then another"`. |
| `bad.deck.yaml: slide 1 placement 2 (card): [11.20, 3.00, 3.00, 1.00]in falls outside the canvas [0.00, 0.00, 13.33, 7.50]in` | A `box:` may leave the content band but not the slide. To run off an edge deliberately, add `bleed: true`. |
| `bad.deck.yaml: slide 2: duplicate id 'x' — slide 1 already has it, so a goto could not say which it means` | A slide `id:` names one slide in the deck. Rename one of them. |
| `bad.deck.yaml: slide 1: a slide cannot be called 'next' — 'goto: next' already jumps relative to the slide clicked; choose another id` | `first`, `previous`, `next` and `last` are jumps, not names. |
| `bad.deck.yaml: slide 1: 'lang' is a language tag like en-GB, ja, ko, zh-Hans or zh-TW, got 'Japanese please'` | Write the tag, not the language's name. |
| `bad.deck.yaml: slide 1: '季度收入' carries Han characters and no kana or hangul, so it could be Japanese, Simplified or Traditional Chinese, and the theme sets those in different faces (ja: 游ゴシック, zh-Hans: 等线, zh-Hant: 新細明體) — say which with 'lang:' on the deck or the slide, e.g. lang: zh-Hans` | Add `lang:` to the deck, or to the slide when a deck mixes languages. |
| `bad.deck.yaml: slide 1: section 'Three' is not in the deck's sections (One, Two)` | Use a name from the deck's `sections:` list, or add it to that list. |
| `bad.deck.yaml: slide 3 resumes section 'Alpha', which ended at slide 1 when 'Beta' began — a chapter runs once, so 'sections:' cannot describe this order` | A reorder left one chapter's slides scattered. Move the slide back into its run, or give it the section it now sits in. A slide with no `section:` does not break a run. |
| `bad.deck.yaml: slide 2 begins section 'Problem' after 'Evidence', but 'sections:' lists Problem, Evidence, Next — reorder the slides or the list, so a nav drawn from it names the chapters in order` | The chapters run in a different order from the list. Move the slides, or reorder `sections:`. A listed section with no slides can be skipped. |
| `bad.deck.yaml: slide 1: expected a mapping, got list` | A slide document must be a mapping. You probably left a `-` at the start of a line. |
| `slide 1: unknown animate 'per-item'; expected one of none, together, one_at_a_time, by_category, by_series` | Use one of the five listed values. |
| `slide 1: animate 'by_category' only applies to a native chart` | `by_category`/`by_series` need a `chart:` on the slide; the other placements then build after it. Use `one_at_a_time` or `together` on a slide with no chart. |
| `slide 1: animate 'by_category' builds the slide's chart, and its only chart is 'animate: none' — drop that, or build the slide with one_at_a_time` | A chart kept still has no build to give the slide. Drop its `animate: none`, or build the other placements with `one_at_a_time`. |
| `slide 1: animate 'by_category' builds the slide's chart, and its charts are all 'animate: none' — drop it from one, or build the slide with one_at_a_time` | The same, with two or more charts kept still. Let one of them build. |
| `slide 1 (component 'chart'): a 'radar-filled' chart cannot build by category — its categories are vertices of one outline, not separate marks…` | A radar, scatter or bubble has no per-category mark to reveal. Use `animate: together`, or one of the kinds the message lists. |
| `this slide already carries an animation timeline, and a slide can hold only one…` | A second timeline on one slide, which PowerPoint does not allow and LibreOffice converts without complaint. Every spec-level case is refused earlier by name; this is a hand-written build reaching it. |
| `slide 1 (component 'chart'): a second chart asks to build, and a slide carries one animation timeline — give one chart a slide of its own, or drop the slide to 'animate: together'` | Two charts on one slide under `by_category`/`by_series`. Give one its own slide, or give one `animate: none` so only the other builds. |
| `d.deck.yaml: slide 1: 'carry: previous' copies the slide before's 'morph:' placements, and there is no slide before` | The first slide has nothing to carry. On a later slide the message ends `it names none`: give the slide before `morph:` names. |
| `d.deck.yaml: slide 2: 'drop' names 'z', which is not carried; carried: a, b` | `drop:` takes the `morph:` names the slide before carried; the message lists them. |
| `d.deck.yaml: slide 2: 'drop' removes carried placements, and nothing is carried` | Add `carry: previous`, or drop the `drop:`. |
| `d.deck.yaml: slide 2: 'carry' takes only previous, got 'next'` | `previous` is the one value. |
| `d.deck.yaml: slide 2: 'drop' is a list of morph names, got 'a'` | Write it as a list, `drop: [a]`, even for one name. |
| `d.deck.yaml: slide 2: a carried placement and one of this slide's share the id 'x'` | Rename one, or give the slide's placement the same `morph:` name so it replaces the carried one. |
| `d.deck.yaml: slide 1: placement 1: a placement's 'animate' takes only none, which keeps it on screen while the rest of the slide builds; got 'together' — how the rest arrives is the slide's own animate:` | A placement's `animate:` keeps it still; the slide's `animate:` sets the build. Move the value to the slide. |
| `d.deck.yaml: slide 1: placement 1: 'animate: none' keeps a placement out of the slide's build, and this slide does not build — drop it, or give the slide an animate:` | Nothing builds, so everything is already on screen. Drop it. |
| `d.deck.yaml: slide 1: placement 2: 'animate: none' asks for it on screen on arrival, and 'reveals: q' hides it until that is clicked — drop one` | The two ask opposite things of one placement. |
| `slide 1: a chrome line that builds and a 'reveals:' trigger would share the slide's one animation timeline — drop one` | `build: last` joins the slide's click build, and a `reveals:` slide has none — give the claim its own slide, or drop the trigger. |
| `theme t.yaml: unknown motion key 'staggerms'; known keys: stagger_ms, advance, beat_ms, roles, transition` | A typo in the theme's `motion:` block. |
| `theme t.yaml 'scale': unknown key 'gutterr'; known keys: body_top, columns, gutter, margin, rows` | A typo in `scale:`. Fix the key; the message lists the ones `scale:` reads. |
| `theme t.yaml 'scale.margin': unknown key 'topp'; known keys: bottom, left, right, top` | A typo in the `margin:` sub-block. The four sides are the whole vocabulary. |
| `theme t.yaml 'type': unknown key 'wibble'; known keys: ea, face, heading_face, line_weight_pt, min_pt, mono, ramp, reference_height` | A typo in `type:`. A rung goes inside `ramp:`, not beside it. |
| `theme t.yaml: chrome field 'subtitle': 'build' is a slide's — on a theme it would hold back that line on every slide; set it in the slide's own chrome:` | Move `build: last` to the `chrome:` of the slides that want it. |
| `theme t.yaml: chrome field 'number': unknown key 'anchor'; known keys: at, align, rung, ink` | The number takes those four. It always sits centred down its box. |
| `theme t.yaml: chrome field 'number' must be a mapping of at, align, rung, ink, got str` | Write `number:` as a mapping: `number: {align: right}`. |
| `chrome field 'number': its box is 0.07in tall and the number is 0.22in at 13pt — deepen the box or set a smaller rung` | Deepen the theme's `box:`, or write `h: auto` and the box is one line deep. |
| `slide 3: the slide number is inked EDEDED from 'line', which reads at 1.17:1 on the FFFFFF this slide paints there — below 4.5:1. Name an ink that suits this background in the theme's chrome: number:, or move the number.` | A named ink must read on every slide. Leave `ink:` out and the number picks one that reads, or move it off the surface it fails on. |
| `theme t.yaml 'type.ea': unknown key 'jp'; known keys: ja, ko, zh-Hans, zh-Hant` | `type.ea` is keyed by script, and those four are the whole vocabulary. Japanese is `ja`. |
| `theme t.yaml: motion advance must be one of on_click, after_previous, got 'whenever'` | `advance:` takes those two. `after_previous` chains a build onto one click. |
| `theme t.yaml: motion beat_ms is -50; a pause between groups cannot be negative` | `beat_ms` is the gap between auto-advanced groups. |
| `theme t.yaml: unknown motion role 'squiggle'; known roles: datum, figure, line, surface, text` | Those five are the whole vocabulary. A component reports one; the theme binds it. |
| `theme t.yaml: motion role 'line' names unknown entrance 'explode'; known entrances: fade, wiperight, wipeup` | Three entrance kinds exist. Adding a fourth means adding a verified preset to the motion code, not to the theme. |
| `theme t.yaml: motion roles must be a mapping of role to kind, got ['line']` | `roles:` is a mapping — `roles: {line: {kind: wiperight}}`. |
| `theme t.yaml: motion transition must be a mapping with 'kind:', got 'fade'` | Write `transition: {kind: fade}`, not `transition: fade`. |
| `theme t.yaml: unknown transition key 'sped'; known keys: kind, dir, speed` | A typo inside `motion.transition`. |
| `theme t.yaml: transition speed must be one of slow, med, fast, got 'quick'` | The base schema has three speeds and no duration attribute. |
| `slide 1: component 'rule' reports motion role 'squiggle', which the theme does not bind; known roles: …` | A custom component returned a role outside the five. Return one of them, or a bare shape id. |
| `slide 1 (card): 'reveals: answer' names itself` | A placement cannot be its own trigger. |
| `slide 1: left waits on right waits on left — every placement in that ring is hidden until one of the others is clicked` | The `reveals:` graph closes on itself, so nothing on the slide can ever be shown. Give one placement in the ring no `reveals:` — that is the one the room clicks first. |
| `slide 1 (card): 'reveals:' needs both placements to draw something that can be revealed, and one of them reported no shapes` | One end is a component that returns no reveal groups, so there is nothing to hide or to click. |
| `this slide already carries a transition` | Internal: two `add_transition` calls on one slide. A spec cannot cause this — a slide takes the theme's transition once. |
| `slide 1 (card): 'reveals: answer' names no placement on this slide; ids here: question` | `reveals:` names another placement's `id:` on the same slide. Give the trigger an `id:`. |
| `slide 1 (component 'video'): 'reveals: demo' makes a movie the thing to click, and a movie is written with a click action of its own — name another placement` | Give the `id:` to a card or a glyph beside the movie, and name that. A `reveals:` may show a movie; it cannot be triggered by one. |
| `slide 1: 'reveals:' and 'animate: one_at_a_time' cannot share a slide…` | A slide carries one animation timeline. Interactive reveals and a click build are different kinds — drop one. |
| `slide 1: transition 'push' — a slide may only say 'none', for a deliberate hard cut, or 'morph'…` | Which transition a deck uses is the theme's `motion.transition`. A slide may refuse it, or ask to morph. |
| `d.deck.yaml: slide 1: placement 1: 'morph' on a chart — deckwright pairs no chart across slides; morph a card, panel, image, video or icon` | Any component but a `chart` takes `morph:`, which pairs it with its namesake on the next slide. Drop it from the chart. |
| `d.deck.yaml: slide 1: placement 2: 'morph: hero' is already placement 1 — a name pairs one placement with its namesake on the next slide` | Two placements on one slide share a `morph:` name, on a `carry:` slide as on any other. Give each its own. |
| `d.deck.yaml: slide 2: placement 1: 'morph: hero' is a card on slide 1 and a panel here — PowerPoint pairs shapes in the order they were drawn, so the two must be the same component` | The namesakes on consecutive slides are different components. Use the same component on both, or a different name. |
| `theme t.yaml: transition 'strips' has no direction 'l'; it accepts: lu, ru, ld, rd` | Each effect has its own direction vocabulary. `strips` takes corners only. |
| `theme t.yaml: transition 'fade' takes no direction, got 'l'` | Ten of the twenty-one effects take no `dir:` at all. |
| `theme t.yaml: unknown transition 'ripple'; known transitions: blinds, checker, …` | Only the 21 base-schema effects. The 2010-era extension set (ripple, glitter, morph…) is not written. |
| `chain [0] names a group that cannot follow another: the first group has nothing before it, and there are 2 groups` | `add_click_sequence(..., chain=…)`, called from a component or a script, takes the positions of the groups that start on their own, counted from 0. The first group waits for the click, so name groups from 1 up to the last. |
| `theme t.yaml: motion stagger_ms is -40, which would schedule an item before the click that reveals it; use 0 or more` | A stagger is an offset after the click, so it cannot be negative. |
| `2 slides could not be laid out, so no deck was written:` followed by a line for each | Each line is one slide's own refusal after its number; look that message up here. A refused slide stops at its first problem, so a second one on it shows on the next build. |

## A placement

| Message | Fix |
|---|---|
| `bad.deck.yaml: slide 1: 'place' must be a list, got dict` | `place:` is a list of placements — each entry starts with `- at:`. |
| `bad.deck.yaml: slide 1: placement 1: missing required field 'at'` | Every placement but a `connector` says where it goes. `at: {cols: full}` is the full width. |
| `bad.deck.yaml: slide 1: placement 1: no component — a placement needs exactly one component key; known components: bullets, callouts, card, chart, code, connector, diverge, document, ellipse, equation, fanout, flow, grid, icon, image, nav, panel, prose, rule, stats, swatches, table, versus, video` | Add one of those keys beside the `at:`. |
| `bad.deck.yaml: slide 1: placement 1: more than one component — found 'bullets' and 'stats'; give each its own placement` | Split them into two entries under `place:`. |
| `bad.deck.yaml: slide 1: placement 1: unknown field 'bulets'; did you mean 'bullets'?` | A typo. Take the suggestion. |
| `bad.deck.yaml: slide 1: placement 1: unknown field 'footer'; known fields: at, id, bleed, align, anchor, reveals, goto, animate, morph, bullets, callouts, card, chart, code, connector, diverge, document, ellipse, equation, fanout, flow, grid, icon, image, nav, panel, prose, rule, stats, swatches, table, versus, video` | A placement takes `at`, `id`, `bleed`, `align`, `anchor`, `reveals`, `goto`, `animate`, `morph`, and one component key. |
| `bad.deck.yaml: slide 1: placement 1: 'align' must be one of left, center, right, got 'justify'` | Those are the three. `justify` is not offered. |
| `bad.deck.yaml: slide 1: placement 1: 'anchor' must be one of top, middle, bottom, got 'baseline'` | Those are the three. |
| `bad.deck.yaml: slide 1: placement 1: component 'bullets' must be a mapping, got str` | Components take a block. `bullets:` then `items:`, not `bullets: a`. |
| `bad.deck.yaml: slide 1: placement 1: 'at' needs 'cols', 'box' or 'below'` | `rows:` bounds a column span; it cannot stand alone. A chrome line or a slide number, which do not hang, is told `needs 'cols' or 'box'`. |
| `bad.deck.yaml: slide 1: placement 1: 'at.box' cannot be combined with 'cols' or 'rows'` | A `box:` is the escape hatch from the grid. Pick one or the other. |
| `bad.deck.yaml: slide 1: placement 1: 'at': cols is a name or a mapping, not a list — write {from: 6, to: 12}, or one of: full, left-half, …` | A span is a named fraction or `{from:, to:}`. A positional list is the form this replaced. |
| `bad.deck.yaml: slide 1: placement 1: 'at': cols 'left-quarter' names no fraction; one of: full, left-half, right-half, left-third, mid-third, right-third, left-two-thirds, right-two-thirds` | Quarters have no name — say `{from:, to:}`, or use the thirds and halves that do. |
| `bad.deck.yaml: slide 1: placement 1: 'at': cols from 6 must be less than to 6` | An empty span. |
| `bad.deck.yaml: slide 1: placement 1: split 1: a split child has no 'at' — the band gives it its rectangle` | Drop the child's `at:`; `split:` is what places it. |
| `bad.deck.yaml: slide 1: placement 1: a placement with 'split' takes only 'at' and 'split'` | A `split:` has no component of its own — its children carry them. |
| `bad.deck.yaml: slide 1: placement 1: 'split' divides a column band, so its 'at' takes 'cols' and 'rows', not 'box'` | Narrow the band with `cols:`, or place a `box:` on its own. |
| `bad.deck.yaml: slide 1: placement 1: 'at.cols' start 6 must be less than end 6` | The span is half-open, so the end is one past the last column. |
| `bad.deck.yaml: slide 1: placement 1: 'at': box is keyed, not a list — write {x: 0%, y: 0%, w: 100%, h: 100%}, in percents of the canvas` | A box names its four sides and states them in percents. |
| `bad.deck.yaml: slide 1: placement 1: 'at': box.x is a percent of the canvas, got 0.5 — write '50%' for half of it` | A bare number is refused rather than guessed at: `0.5` and `0.5in` look alike and only one is meant. `nan%`, `inf%` and a percent too large to be a number give the same message. |
| `bad.deck.yaml: slide 1: placement 2: 'below' is the id: of one other placement, got None` | Name the placement above: `below: slots`. One id, not a list. |
| `bad.deck.yaml: slide 1: placement 2: 'below' names the id 'slot', which this slide does not declare; ids here: slots` | The `id:` has to be on this slide. On a slide with `carry:` or `drop:`, the placement it hung from may be the one that stayed behind. |
| `bad.deck.yaml: slide 1: placement 2: 'below' names 'j', a connector, and nothing hangs from a line; name one of the placements it joins` | A line has no foot to hang from. Name the card at its lower end. |
| `bad.deck.yaml: slide 1: placement 1: this hangs below itself; name the placement above it` | Its `below:` is its own `id:`. |
| `bad.deck.yaml: slide 1: placement 1: this hangs below itself, through 'b'; hang one of them from something else` | Two or more placements hang from each other, so none has a top. Give one of them `cols:`. |
| `bad.deck.yaml: slide 1: placement 2: 'below' sets the top; bound the placement above it with 'rows:' instead` | `below:` takes `column:` or `cols:` beside it, and neither `rows:` nor `box:`. |
| `bad.deck.yaml: slide 1: placement 2: 'column' and 'cols' both set the width; keep 'column' to sit under that column, or 'cols' to span the grid` | Keep one. |
| `bad.deck.yaml: slide 1: placement 2: 'column' is one of a table's, and nothing here says which table; add 'below' with the table's id:, or give 'cols' in its place` | `column:` never stands alone. For the slide's own columns, write `cols:`. |
| `bad.deck.yaml: slide 1: placement 2: 'column' is the words of one cell in the table's first row, got None` | Write the words as the table does: `column: Owner`. |
| `bad.deck.yaml: slide 1: placement 2: a placement that bleeds is put where it says; give it a 'box:' in place of 'below'` | `bleed: true` lets a placement leave the slide or lie over another, and what hangs does neither. |
| `bad.deck.yaml: slide 1: placement 2: a connector is drawn between the placements it joins; leave 'at' out` | The connector's `at:` says `below:`, and a line hangs from nothing: it goes where its two ends are. Delete the `at:`. |
| `bad.deck.yaml: slide 1: placement 2: a 'split' has no depth of its own to hang; hang each of these below 'slots' with an 'at' of its own` | Write the children as placements, each `at: {below: slots, cols: …}` or `column:`. |
| `bad.deck.yaml: slide 1: placement 2: duplicate id 'x'` | An `id:` names one rectangle on the slide. Rename one of them. |
| `bad.deck.yaml: slide 1: placement 1: 'goto: apendix' names no slide. Slide ids in this deck: appendix, intro; or jump with first, previous, next, last` | Give the target slide an `id:`, fix the spelling, or use a relative jump. |
| `bad.deck.yaml: slide 1: placement 1: 'goto: here' is the slide it is on, so the click goes nowhere` | Point it at another slide. |
| `bad.deck.yaml: slide 1: placement 1: 'goto: next' is on 'button', which another placement's 'reveals:' makes a trigger — one click cannot both reveal and leave the slide. Put the goto on a placement of its own` | A click on a trigger runs its reveal; the jump belongs on a different placement. |
| `bad.deck.yaml: slide 1: placement 1: 'goto: next' is on a video, and a movie is written with a click action of its own. Put the goto on another placement` | Put the jump on a card or a glyph beside the movie. |
| `bad.deck.yaml: slide 1: placement 1 (card): the link '[here](htps://x.io)' — 'htps://x.io' is not a web address — a link opens http://, https:// or mailto:, and anything else is run or opened as a local file. Put a backslash before the bracket to show it as text` | Fix the address, or escape the bracket if the brackets are copy. |
| `bad.deck.yaml: slide 1: placement 1 (chart): '[Q1](https://x.io)' — a chart's labels are drawn by the chart, not set as runs, so a link has nowhere to go. Put it in the slide's own text beside the chart, or in its caption` | Move the link into the chart's `caption:`, or into a title, a card or prose beside the chart. |
| `bad.deck.yaml: slide 1: placement 1: 'bleed' must be true or false, got 'yes'` | In quotes, `'yes'` is text. Write it unquoted — `yes`, `no`, `on`, `off`, `true` or `false`. |

## The chrome block

| Message | Fix |
|---|---|
| `bad.deck.yaml: slide 1: unknown chrome field 'eyebrow'; known fields: kicker, title, subtitle` | Those are the three chrome fields. A fourth line is a placement, not chrome. |
| `bad.deck.yaml: slide 1: 'chrome' sets 'subtitle' but the slide has no 'subtitle' text, so there is no line to place` | Give the slide the text, or drop the override. |
| `bad.deck.yaml: slide 1: chrome field 'title': box {…} leaves the canvas — a chrome box is percents of the canvas, never inches` | Divide the inches by the canvas size and write a percent. `11.3in` of `13.333in` is `84.7%`. |
| `slide 1: chrome field 'title' wraps to 1.12in but its box is only 0.60in tall — it would be drawn through the line below; deepen the box, shorten the text, or drop to a smaller rung` | Deepen the box, shorten the text, or drop to a smaller rung; the estimate is the same wrap measure the stacked chrome uses. Better, write `h: auto` in that box and the depth follows the text — a title that changes between builds then cannot leave a hand-measured height behind. |
| `slide 1: chrome field 'title' wraps to 6.13in but its box is only 2.55in tall — it would be drawn through the line below; shorten it, or drop 'chrome: statement'` | A statement slide sets its own boxes and takes no per-field keys, so the line is what changes. A title that long is a claim with its evidence attached: move the evidence to the slide after. |
| `bad.deck.yaml: slide 1: chrome field 'title': align must be one of left, center, right, got 'justify'` | Those are the three. |
| `bad.deck.yaml: slide 1: chrome field 'subtitle': unknown 'at' key 'below'; known keys: cols, rows, box — a line under the body is 'prose' with a 'rung:'` | A slide's own lines do not hang. Write the line as a placement: `prose: {paragraphs: [...], rung: subtitle}`. |
| `chrome field 'title' sets anchor 'bottom' but no 'at:' — a stacked line shares the stack's frame, so it has no frame of its own to anchor in; give it an 'at:'` | Add an `at:` to the same field. |
| `slide 1: chrome field 'title' sets build 'last' but sits in the stack, whose lines share one frame, so it cannot arrive on its own; give it an 'at:' with 'rows:' or a 'box:'` | `cols:` alone keeps the line in the stack. Add `rows:`, or write a `box:`. |
| `d.deck.yaml: slide 1: 'chrome' is a mapping of field to treatment, or one of side, statement; got 'sideways'` | The two one-word treatments are `side` and `statement`. |
| `d.deck.yaml: slide 1: 'chrome: side' places the slide's kicker, title and subtitle, and it has none of them` | Give the slide a title, or drop the `chrome:`. |
| `slide 1: 'chrome: side' stacks its lines in the left third, and they reach 7.12in, past the 6.70in bottom margin — shorten them, or move the chrome yourself` | The column is a third of the width, so a long title wraps deep. Shorten it, drop the subtitle, or write the `chrome:` mapping with a wider `at:`. |
| `theme 'base' has no type role 'headline'; known roles: body, caption, display, head, hero, kicker, lead, stat, subtitle, title` | A chrome `rung:` names a rung of the theme's ramp. |
| `no colour pair 'accent-9'; declared pairs: accent-1, accent-2, …` | A chrome `pair:` names a declared palette pair. |

## Placement geometry

Shape errors above come from the parser, before any inch exists. These come from the placement engine, once `at:` has been resolved against the theme's grid.

| Message | Fix |
|---|---|
| `slide 1 placement 1 (bullets) overlaps slide 1 placement 2 (stats)` | Two placements claim the same space. Make the spans disjoint — `cols: {from: 0, to: 6}` and `cols: {from: 6, to: 12}`, not `{from: 0, to: 7}` and `{from: 6, to: 12}`. A placement meant to sit on a `panel` is the other case: give the panel `bleed: true`. |
| `… overlaps slide 1 placement 3 (card) — hang one below the other` | One of the two hangs, usually because both name the same thing above them. Name the upper one in the lower one's `below:`, or put them side by side with `column:` or `cols:`. |
| `… overlaps slide 1 placement 3 (chart) — the second takes the rest of the slide; place it with 'rows:' instead` | A component with no depth of its own fills the slide to its foot. Give it `cols:` and `rows:`, or take what is under it away. |
| `slide 1 placement 2 (card): no column of 'slots' is headed '9'; its first row reads: 0, 1, 2, 3` | Copy the words from the list. `2 columns of 'slots' are headed 'x'` is the same refusal for words that name two: reword one, or use `cols:`. |
| `slide 1 placement 2 (card): 'a' is a card, and only a table has columns; leave 'column' out to take its width` | Drop the `column:`. |
| `slide 1 placement 2 (card): 'a' runs to the bottom of the slide, so nothing fits below it; bound 'a' with 'rows:'` | A placement with no `rows:` runs to the bottom margin. Give the one above `rows:`, or, where it has a `box:`, a shallower one. A `table`, an `equation`, `callouts` and `prose` need neither: they end at their content. |
| `slide 1 placement 3 (card): 'b' takes the rest of the slide, so nothing fits below it; hang 'b' last` | `b` has no depth of its own. Hang the card above it, or place `b` with `rows:`. |
| `slide 1 placement 3 (card): needs 1.09in below 'c2' and 0.89in is left above the bottom margin; shorten what is above it, or split the slide` | Cut copy, take a row out of the chain, or move part of it to another slide. `callouts` with something below them keep their widest spacing: give them `rows:` to set them closer. In a chain from a `box:` the message says `the foot of the slide`. |
| `slide 1 placement 2 (ellipse): needs 5.77in below 'a', as deep as it is wide, and 3.85in is left above the bottom margin; give it fewer 'cols:', …` | A disc is as deep as its placement is wide. Narrow it with `cols:` or `column:`. |
| `slide 1 placement 3 (chart): nothing is left below 'b' above the bottom margin; shorten what is above it, or split the slide` | What takes the rest of the slide needs some of it left. |
| `slide 1 (component 'panel'): align 'center' has nothing to act on — 'panel' sets no text of its own; drop the align` | `align`/`anchor` set type. `panel`, `chart`, `connector` and `document` draw no type of their own. |
| `slide 1 (component 'callouts'): align 'center' would pull each row's text away from its dot; 'callouts' sets text flush to the dot rail` | Drop the `align`. `anchor` still works. |
| `slide 1 placement 1 (bullets): [0.00, 0.00, 6.67, 3.75]in falls outside the content area [0.73, 1.65, 11.87, 5.40]in` | The placement is past the slide's margins. Narrow it or move it. `cols:` and `rows:` cannot leave the content band, and a `box:` may. |
| `slide 1 placement 1 (bullets): overlaps the reserved region 'logo-wedge'` | A region the theme keeps for the brand. Move a `box:` that lands on it, or switch to `cols:`/`rows:`, which the compiler narrows for you. What hangs `below:` something needs a `cols:` of its own to be narrowed. |
| `slide 1 placement 1 (bullets): cols [0, 13] out of range — a span runs 0..12 with start < end` | The end is one past the last column, so 12 is the maximum. |
| `slide 1 placement 1 (bullets): rows [6, 13] out of range — the content band has 12 rows and a span runs 0..12 with start < end` | Rows are 12 divisions of the content band, indexed the same half-open way. |

## The chart block

| Message | Fix |
|---|---|
| `slide 1 (component 'chart'): unknown field 'legend'; known fields: kind, data, alt, decorative, unit, decimals, labels, y_min, y_max, caption` | Delete it. The chart block takes exactly those ten. |
| `slide 1 (component 'chart'): 'kind' must be one of bar, column, column-stacked, … got 'donut'` | Use a name from [the 29](authoring.md#all-29-chart-kinds). It is `doughnut`, not `donut`. |
| `slide 1 (component 'chart'): 'data' must be a non-empty list of rows` | Add `data:` with at least one row. |
| `slide 1 (component 'chart'): row 1 needs a 'category'` | Every category row needs its own label. |
| `slide 1 (component 'chart'): row 2 (category 'Q2') needs a 'value' or 'values'` | Give the row a number. |
| `slide 1 (component 'chart'): row 1 (category 'Q1') carries both 'value' and 'values' — use one` | Pick one. |
| `slide 1 (component 'chart'): row 2 (category 'Q2') uses 'values' but row 1 (category 'Q1') uses 'value' — use one or the other for the whole chart` | Convert every row to the same form. |
| `slide 1 (component 'chart'): row 2 (category 'Q2') is missing series 'Organic' (present in row 1 (category 'Q1'))` | Every row must carry every series. Add it, with `0` if that is the truth. |
| `slide 1 (component 'chart'): row 2 (category 'Q2') has series 'Referral', which no other row defines; known series: Ads` | Either a typo, or a series the first row is missing. The first row defines the set. |
| `slide 1 (component 'chart'): row 1 has unknown field 'color'; known fields: category, values, value, highlight` | Colour is the theme's business. Delete it. |
| `slide 1 (component 'chart'): row 1 (category 'Q1') has a non-numeric 'value': 'twelve'` | Use a number, unquoted. |
| `slide 1 (component 'chart'): row 1 (category 'Q1') series 'Ads' has a non-numeric value: 'high'` | Same, inside a `values:` mapping. |
| `slide 1 (component 'chart'): row 1 (category 'Q1') 'values' must be a non-empty mapping of series name to number, got {}` | Fill in the mapping, or use `value:` for a single series. |
| `slide 1 (component 'chart'): row 1 (category 'Q1') 'highlight' must be true or false, got 3` | `highlight` is a flag on the row, not an index. |
| `slide 1 (component 'chart'): only one row may set 'highlight: true' — row 1 (category 'Q1') and row 2 (category 'Q2') both do` | Highlight one datapoint. |
| `slide 1 (component 'chart'): row 1 carries 'x'/'y' but chart kind 'column' is category-shaped; use 'category' and 'values'` | Either switch the rows to `category`, or switch the kind to an `xy-scatter*` one. |
| `slide 1 (component 'chart'): row 1 carries 'category' but chart kind 'xy-scatter' takes 'x'/'y', not 'category'` | The mirror image of the above. |
| `slide 1 (component 'chart'): row 1 needs a 'y'` | Both `x` and `y` are required on every xy and bubble row. |
| `slide 1 (component 'chart'): row 1 needs 'size' for chart kind 'bubble'` | Bubble rows need a third number. |
| `slide 1 (component 'chart'): row 1 has a non-positive bubble size: 0.0` | A bubble of zero area cannot be drawn. |
| `slide 1 (component 'chart'): 'annotate' is gone — it was validated but no renderer ever drew it` | Delete it. For a callout on one point, place a `callouts` or `prose` beside the chart. |
| `slide 1 (component 'chart'): 'decimals' is 99; it must be between 0 and 6` | Data labels print at most six places. Omit the key and the places are read off the data. |
| `slide 1 (component 'chart'): 'decimals' is how many decimal places the data labels print, so it must be a whole number, got 1.5` | It counts places, so `2` — not `0.01`, not `'two'`. |
| `slide 1 (component 'chart'): 'labels' is a mapping of series name to true or false, e.g. labels: {Platform average: false}; got False` | It names series, so it takes a mapping — not a bare flag. To print no labels anywhere, set the theme's `label_position` to `none`. |
| `slide 1 (component 'chart'): 'labels' names the series whose data labels are turned off, so the chart's series need names. The 'value' shorthand and the xy/bubble kinds have one unnamed series; name them with a 'values' mapping on each row` | Convert the rows to `values: {Name: n}`. With one unnamed series there is nothing to single out. |
| `slide 1 (component 'chart'): 'labels' names series 'Platfrom average', which no data row defines; known series: Ours, Platform average` | A typo, or a name that differs from the one in the first row's `values:`. The rows define the set. |
| `slide 1 (component 'chart'): 'labels' entry 'Ours' must be true or false, got 3` | It is a flag, not a count. Write `false` unquoted. |
| `slide 1 (component 'chart'): 'y_min' must be a number, got 'zero'` | Use a number. |
| `slide 1 (component 'chart'): must be a mapping, got str` | `chart:` takes a block, not a bare value. You wrote `chart: column` instead of `chart:` then `kind: column`. |
| `slide 1 (component 'chart'): chart kind 'line' cannot show 'highlight' — its data points have no fill of their own. Kinds that can: …` | The only `highlight` error whose fix is the *kind*, not the row. Switch to a bar/column, pie/doughnut or bubble kind, or drop `highlight:` and make the point with the title or `animate:`. The kinds that take one are listed under [the chart block](authoring.md#the-chart-block). |

## Components

| Message | Fix |
|---|---|
| `slide 1 (component 'card'): the word 'Counterrevolutionaries' needs 3.36in at 22.0pt but the card leaves 2.38in, so it would break mid-word — widen the placement, or use a shorter word` | A run with nowhere to break cannot wrap, so the renderer breaks it inside the word. A line may break at a space, after a hyphen or dash, and between CJK ideographs and kana — not after a slash, so a long URL is refused, so only the piece between two of those is measured. Widen the placement, shorten the word, or hyphenate it yourself. Under a table's `column:`, what widens the placement is that column's share of the table's `widths:`. A `flow` step names its plate: `component 'flow' (step plate)`. |
| `slide 1 (component 'stats'): '1,284,097,556' needs 3.02in at 34.0pt but a tile leaves 2.42in, so it would break mid-word — use fewer tiles per row, widen the placement, or shorten it` | A stat value or label too wide for its tile. `columns:` fewer, a wider placement, or `1.28B` for `1,284,097,556`. |
| `slide 1 (component 'nav'): no 'items' and the deck declares no 'sections:' to take them from — list the sections in the deck document, or give 'items'` | A `nav` with no `items:` takes the deck's `sections:`. Declare them in the deck document, or list `items:` yourself. |
| `slide 1 (component 'image'): 'alt' is the text a screen reader reads in place of the figure, so it must be words; got ''. A figure that carries no meaning takes 'decorative: true' instead` | `alt:` on `image`, `video`, `icon`, `document` or `chart` is text. Write what the figure shows, or mark it `decorative: true`. |
| `slide 1 (component 'image'): 'alt' and 'decorative: true' contradict each other — a screen reader skips a decorative figure, so its alt text is never read; keep one` | Keep `alt:` for a figure that carries meaning, `decorative: true` for one that does not. |
| `slide 1 (component 'image'): 'alt' contains the control character '\x01', which cannot be written into the file — use printable characters` | A character XML cannot hold, usually from text pasted out of another document. Line breaks and tabs are kept. |
| `slide 1 (component 'image'): 'decorative' must be true or false, got 'yes please'` | Write `true` or `false` unquoted. |
| `the link [One](ftp://x.io): 'ftp://x.io' is not a web address — a link opens http://, https:// or mailto:, and anything else is run or opened as a local file` | Copy that reached a component without passing the spec check, which in practice means a component registered with `extends:` setting text of its own. Fix the address in what that component was given. |
| `slide 1 (component 'card'): 'alt' and 'decorative' describe the card's icon, and it has none` | A card's words are read as they are; `alt:` belongs on a card with an `icon:`. |
| `slide 1 (component 'bullets'): unknown field 'colums'; known fields: items, columns, heading` | Every component refuses a key it does not read, naming the ones it does. A misspelled field is never accepted in silence. |
| `slide 1 (component 'bullets'): 'items' must be a non-empty list` | Add `items:` with at least one entry. Also what you get for a misspelled `items`. |
| `slide 1 (component 'bullets'): must be a mapping, got list` | Components take a block. `bullets:` then `items:`, not `bullets: [a, b]`. |
| `slide 1 (component 'callouts'): item 1 needs a 'head'` | Every callout item needs `head:`. |
| `slide 1 (component 'flow'): step 2 needs a 'head'` | Every flow step needs `head:`. |
| `slide 1 (component 'flow'): step 1 has the unknown field 'title'; a step reads: body, head, icon` | A step carries those three keys and nothing else. |
| `slide 1 (component 'flow'): a flow needs at least 2 steps to be a sequence — a single step is the 'card' component` | Add a step, or use `card`. |
| `slide 1 (component 'flow'): 'current' is the 1-based step to highlight, so it runs 1 to 4 for these items; got 5` | Count from 1, not 0. |
| `slide 1 (component 'stats'): item 1 needs a 'value'` | Every stat tile needs `value:`. |
| `slide 1 (component 'stats'): item 1 has the unknown field 'and the critical path'; an item reads: icon, label, value — a key that reads like prose is an unquoted comma; quote the value` | YAML read `label: of a run, and the critical path` as *two* keys, so the label is truncated as well. Quote it. Every unknown-field message says this when the key holds a space, which is the only way one can. |
| `slide 1 (component 'callouts'): item 1 has the unknown field 'note'; an item reads: body, head, icon` | A callout row carries those three. Same unquoted-comma trap as above. |
| `slide 1 (component 'card'): unknown field 'cut'; known fields: pair, heading, body, icon, alt, decorative, radius, shadow, ghost` | A key that reads like a fragment of your copy is the same trap with a one-word tail: `{heading: Measure, cut, sand}` is three keys. Quote the copy. |
| `slide 1 (component 'card'): a card needs a 'heading', a 'body' or an 'icon' — an empty plate is the 'panel' component` | Give it one of the three, or use `panel`. |
| `slide 1 (component 'card'): 'radius' is a fraction of the plate's short side, 0..0.5 (0.5 is a stadium); got 0.75` | Radius is a fraction, not inches. |
| `slide 1 (component 'card'): 'ghost' names the glyph to draw behind the type` | `ghost:` is empty. Give it a glyph name, or `{name, opacity}`. |
| `slide 1 (component 'card'): 'ghost' takes 'name' and 'opacity', not 'size'` | A ghost's size is fixed by the plate. Drop the key. |
| `slide 1 (component 'card'): a ghost's 'opacity' runs above 0 and below 1 — at 1 the glyph would be as strong as the type in front of it; got 1` | A ghost is faint by definition. Lower the opacity, or set the mark with `icon:` where it fits beside the words. |
| `slide 1 (component 'table'): row 2 cell 1 has no key 'bold'; a cell reads: text, across, down, align, valign, emphasis, pair` | Bold is `emphasis: true`. The cell-key table in [`components.md`](components.md) says what each of the seven does. |
| `slide 1 (component 'table'): row 2 is a list, not a cell — a row holding a comma needs quoting, or YAML reads it as one` | An unquoted comma inside a cell made YAML read the cell as a list. Quote that cell. |
| `slide 1 (component 'table'): 'banding' must be true or false, got 'no'` | In quotes, `'no'` is text, and text would turn banding on. Write it unquoted: `banding: no`. Same message for `code`'s `wrap:`. |
| `slide 1 (component 'table'): row 2 cell 1 'emphasis' must be true or false, got 'no'` | The same, on a cell. Write `emphasis: no` unquoted, or drop the key. |
| `slide 1 (component 'bullets'): field 'columns' must be an int, got 'two'` | Use a number. |
| `slide 1 (component 'document'): 'source' is required` | Point at a markdown file. |
| `slide 1 (component 'equation'): 'tex' is required — the equation, written in the LaTeX subset docs/components.md lists` | Give the equation as `tex:`. |
| `slide 1 (component 'equation'): 'tex' contains the control character '\x0c' — a double-quoted YAML string reads \f, \t, \n, \b and \r as escapes, so \frac arrives as a form feed and \theta as a tab: single-quote the tex, or write it as a plain or folded (>) scalar` | `tex: "\frac{a}{b}"` reached the build as a form feed and `rac{a}{b}`. Write `tex: '\frac{a}{b}'`. |
| `slide 1 (component 'equation'): 'tex' uses \begin, which is not supported — supported: ^ _ \frac \sqrt \sum \prod \int \lim \left \right \text, Greek letters, …` | The command is outside the subset. The message lists what is in it; [`components.md`](components.md#equation--one-display-equation) has the same list. A character outside it reads `uses '&'`. |
| `slide 1 (component 'equation'): 'tex' raises x twice — group it: x^{2^3}` | Two superscripts on one base. Group the second into the first, as the message writes it. A double subscript reads `lowers`. |
| `slide 1 (component 'equation'): 'tex' opens a '{' it never closes` | A `{` with no matching `}`. A stray `}` reads `closes a '}' it never opened`. |
| `slide 1 (component 'equation'): 'tex' gives \frac one argument; it takes two, {numerator}{denominator}` | Give `\frac` both parts. `\sqrt` with nothing after it reads `gives \sqrt nothing to take the root of`. |
| `slide 1 (component 'equation'): 'tex' opens \left( with no \right to close it` | Every `\left` needs a `\right`; use `\right.` for an invisible one. A `\right` with no `\left` reads `closes \right) with no \left to open it`, and a delimiter outside `( ) [ ] \{ \} \| .` is named. |
| `slide 1 (component 'equation'): 'rung' 'huge' is not a type rung this theme has; it has body, caption, display, head, hero, kicker, lead, stat, subtitle, title` | Name one of the theme's rungs. |
| `slide 1 (component 'equation'): the equation needs 42.36in on one line but the placement is 11.73in wide — an equation does not wrap: widen the placement, set it at a smaller 'rung', or split it in two` | An equation is measured as its one-line form and never wraps. |
| `slide 1 (component 'equation'): the equation stacks 4 rows, 3.96in tall at 'hero', but the placement is 0.45in — give it more rows, or a smaller 'rung'` | A fraction stacks its parts, and limits under a sum add a row. Give the placement more `rows:`. |
| `slide 1 (component 'document'): source not found: examples/nope.md — looked beside the deck spec and in /path/you/ran/from` | Looked for beside the deck spec first, then as given. The message names both places. |
| `slide 1 (component 'document'): image not found: diagram.png (named in docs/design.md) — a card embeds the pictures its source names, read from the source's own directory` | The markdown names a picture that is not there. Put it beside the markdown, or fix the name. |
| `slide 1 (component 'document'): image ../logo.png (named in docs/design.md) is outside the source's own directory — a card embeds only pictures that ship beside its source; copy it there` | A card reads pictures from the markdown's own folder and below, never above it or elsewhere on the machine. Copy the picture into that folder. A web address is left for the browser. |
| `slide 1 (component 'document'): notes.txt (named in docs/design.md) is not an image a card can embed — name a png, jpeg, gif, svg or webp` | An `<img>` or `![]()` names a file that is not a picture. |
| `slide 1 (component 'document'): 'side' must be one of left, right, full, got 'middle'` | Use one of the three. |
| `slide 1 (component 'document'): 'lines' must look like '12-40' — one-based and inclusive, got '12'` | A range needs both ends. Write `lines: '12-40'`; quote it so YAML keeps it a string. |
| `slide 1 (component 'document'): 'lines' must start at 1 or more and end at or after its start, got '5-2'` | Lines are numbered from 1, and the range reads low to high. |
| `slide 1 (component 'document'): 'lines' starts at 11 but docs/qa.md has only 10 line(s) — the excerpt is gone from the source, so the card would be empty` | The source shrank past the range. Re-read the file and pick the lines you meant — this is the drift `lines:` exists to surface rather than card an empty box. |
| `slide 1 (component 'table'): 'rows' must be a non-empty list` | Add `rows:` with at least one row. Also what you get for a misspelled `rows`. |
| `slide 1 (component 'table'): row 1 covers 2 column(s) but the table is 3 wide — a table is rectangular, so add a cell, or widen one with 'across:'` | Give the row its missing cell. The count includes any column a `down:` cell above already covers. |
| `slide 1 (component 'table'): row 2 covers 3 column(s) but the table is 2 wide — a table is rectangular, so this row has a cell too many — a column a 'down:' cell above already covers is not written again` | Delete the cell that stands under the reaching one. If *every* column is covered, the table wants one row fewer. |
| `slide 1 (component 'table'): the first row fixes the table's width, so it cannot be the empty row that a 'down:' cell above leaves behind — give the table a 'header:', or start it with real cells` | An empty first row leaves the table no columns to be. |
| `slide 1 (component 'table'): row 2 has no cells of its own — every one of its columns is covered by a 'down:' cell above, so the row is height and nothing else. Drop it, and drop a row from the 'down:' that reached into it: the table you meant is the same table without either` | Shorten the `down:` by one and delete the row. |
| `slide 1 (component 'table'): row 1 cell 1 sets 'down' to 4, reaching past the last of the table's 2 row(s) — count the header and total rows, which are rows of the table too` | A `down:` counts rows of the built table, not entries in `rows:`. |
| `slide 1 (component 'table'): row 2 cell 1 reaches across a column that a 'down:' cell above already covers — cells cannot overlap` | The row's `across:` walks into a column the row above claimed. Split the span, or move the `down:`. |
| `slide 1 (component 'table'): row 1 cell 1 sets 'down' to 0 — it is how many rows the cell covers, itself included, so it is a whole number from 1` | A cell covering only itself is `1`, not `0`. Same message for `across:`. |
| `slide 1 (component 'table'): 'align' is one entry per column, so it needs 3; got ['left', 'right']` | `align:` is per column, not one value for the table. `valign:` is the opposite — one value for the whole table. |
| `slide 1 (component 'table'): 'valign' is one of top, middle, bottom, got 'centre'` | Those are the three. A cell's own `valign` takes the same three. |
| `slide 1 (component 'table'): 'rules' is one of rows, header, grid, none, got 'dotted'` | Those are the four. Rule weight and colour are `weight:` and `color:`. |
| `slide 1 (component 'table'): 'density' scales the cell padding, so it is a positive number — 0.6 for a dense table, 1.4 for an airy one; got 0` | `density:` is a multiplier, never inches. |
| `slide 1 (component 'table'): 'widths' entries must be positive numbers, got 0` | Widths are relative weights; a column of zero has no room for its own padding. |
| `slide 1 (component 'fanout'): 'source' is the call the branches leave from` | Add `source:` — the call the plate carries. |
| `slide 1 (component 'fanout'): a fanout needs at least 2 items — one consequence is the 'connector' component` | Add a consequence, or draw the single link with `connector`. |
| `slide 1 (component 'fanout'): item 1 needs a 'text'` | Every branch says what it sets off; the `icon:` is optional. |
| `slide 1 (component 'fanout'): item 1 has the unknown field 'colour'; an item reads: icon, text` | A branch carries those two. |
| `slide 1 (component 'prose'): 'paragraphs' is a non-empty list of strings, one per paragraph` | Give it a YAML list. A single string is one paragraph in a one-item list. |
| `slide 1 (component 'prose'): 3 paragraph(s) need 6.10in at this measure but the body rect is only 5.30in — split the slide or shorten the copy` | The measure is capped for readability, so more copy means more depth, not a wider line. |
| `slide 1 (component 'prose'): 'rung' 'sub' is not a type rung this theme has; it has body, caption, display, head, hero, kicker, lead, stat, subtitle, title` | Name one of the theme's rungs, or leave `rung:` out for body size. |
| `slide 1 (component 'fanout'): 'weight' scales the bus stroke, 0.5 to 4.0; got 99` | It is a multiple of the default stroke, not a point size. |
| `slide 1 (component 'fanout'): the source plate and the bus leave 0.62in for the consequences — widen the placement` | The placement is too narrow to carry both halves. |
| `slide 1 (component 'versus'): anchor 'middle' has nothing to act on — a versus fills its placement and sets its own type; drop the anchor, or bound the placement with 'rows:'` | It stretches to whatever rectangle it is given, so drop the anchor or bound the placement with `rows:`. Same message for `align`. |
| `slide 1 (component 'versus'): 'left' needs a 'value' and a 'label' — a versus is two named magnitudes` | Each side names itself and carries a number. |
| `slide 1 (component 'versus'): 'left' has the unknown field 'colour'; a side reads: highlight, label, note, value` | A side carries those four. Colour comes from `highlight:` and the theme. |
| `slide 1 (component 'versus'): both sides set 'highlight' — it marks the one the slide is arguing for, so only one side takes it` | Drop one. Marking both says nothing. |
| `slide 1 (component 'versus'): 'left' 'highlight' must be true or false, got 'no'` | In quotes, `'no'` is text, and text would paint the side. Write `highlight: yes` or `highlight: no` unquoted. |
| `slide 1 (component 'versus'): the two sides need 2.06in and 2.06in to set their own type but the placement leaves 2.73in for both — widen the placement, or shorten the longest value or label` | Each plate has to hold the longest word of its value, label and note without breaking it; the two floors and the glyph between them need the room. |
| `slide 1 (component 'diverge'): 'items' must be a non-empty list` | Add `items:` with at least one row. Also what you get for a misspelled `items`. |
| `slide 1 (component 'diverge'): item 1 needs a 'label' and a 'value'` | Every row names itself and carries the signed number its bar draws. |
| `slide 1 (component 'diverge'): item 1 has value 'lots' — a value is the signed number the bar draws` | A value is a number. The sign is what decides which side of the rule it draws on. |
| `slide 1 (component 'diverge'): item 1 has the unknown field 'colour'; an item reads: label, note, value` | A row carries those three. Colour comes from the sign and the theme's accents, never from the spec. |
| `slide 1 (component 'diverge'): 'peak' is a positive magnitude; got 0` | `peak:` is what the longest bar stands for, so it is greater than zero. |
| `slide 1 (component 'diverge'): 'label_width' is a fraction of the placement's width, 0.1 to 0.6; got 3` | It is a fraction, not inches or a column count. |
| `slide 1 (component 'diverge'): align 'center' would pull the labels off the centre rule they are set against; 'diverge' sets each label flush to the rule` | Drop the `align`. |
| `slide 1 (component 'nav'): 'items' must be a non-empty list of section names` | Add `items:` with at least one section name. Also what you get for a misspelled `items`. |
| `slide 1 (component 'nav'): active 'Evidenec' is not one of the items (Problem, Evidence, Next)` | `active:` names one of `items:` exactly. Refused rather than ignored: a renamed section would silently mark nothing. |
| `slide 1 (component 'nav'): color 'line' is EDEDED against this slide's FFFFFF, 1.17:1 — a label that close to the paper cannot be seen; name a role that stands off it` | A role you name is honoured however low its contrast, but not when it is invisible. Name an accent or `ink`. |
| `slide 1 (component 'image'): 'src' must name an image file` | Add `src:`. Also what you get for a misspelled `src`. |
| `slide 1 (component 'image'): a circle mask needs 'fit: cover'. 'contain' letterboxes the picture down to the source's own aspect, and the mask drawn on that oblong is an oval, not a circle — crop it with 'crop: 1:1' instead` | Drop the `fit: contain`, or use `mask: rounded`. |
| `slide 1 (component 'image'): mask must be one of none, circle, rounded, got 'hexagon'` | Use one of the three. |
| `slide 1 (component 'image'): 'radius' is a fraction of the picture's short side, 0..0.5 (0.5 is a circle); got 0.75` | Radius is a fraction, not inches. |
| `slide 1 (component 'image'): 'widescreen' is not an aspect — write it as '16:9' or 1.78` | `crop:` takes an aspect: `crop: 16:9`, `crop: 16/9` or `crop: 1.78`. |
| `slide 1 (component 'image'): 'focus' says which part of the picture a cut keeps, and 'fit: contain' with no 'crop' cuts nothing` | The whole picture shows, so there is nothing to choose. Drop `focus:`, or cut the picture with `fit: cover` or a `crop:`. |
| `slide 1 (component 'image'): 'focus' is a point of the picture as two numbers from 0 to 1, across then down from its top left, as '[0.5, 0.3]'; got [50, 30]` | Fractions of the picture, not pixels or percentages: `focus: [0.5, 0.3]`. |
| `slide 1 (component 'image'): 'tone' is two colour roles, '[dark, light]', or a mapping of dark, light and a filter; got 'ink'` | Name both roles: `tone: [ink, page]`, or `tone: {dark: ink, light: accent-3, filter: red}`. A role is a name from the theme's palette, never a hex. |
| `slide 1 (component 'image'): 'tone' has no key 'through'; known keys: dark, light, filter` | Those three are all a tone takes. |
| `slide 1 (component 'image'): a tone's 'filter' is one of red, green, blue, got 'cyan'` | A filter is one channel of the picture. Leave it out to use the picture's lightness. |
| `three.gif moves, and a toned copy of it would hold one frame` | Drop the `tone:`, or save the frame you want as a picture and tone that. |
| `slide 1 (component 'image'): every 'over' line needs a 'text', got {'rung': 'title'}` | Each `over:` entry is a string or a mapping containing `text:`. |
| `slide 1 (component 'image'): the 'over' lines need 6.52in and the picture is 5.05in tall — cut words, name a smaller 'rung', or give the picture more height` | The lines would run off the picture. Said of `lettering: display` and `glow: true`; plain lines are not refused. The need counts every row, and the space above a smaller line. |
| `slide 1 (component 'image'): an inset of 0.9 leaves the text no width inside a picture 11.87in wide` | `inset:` is a fraction of canvas width, and it is applied to both edges. |
| `slide 1 (component 'image'): scrim has no key 'colour'; known keys: pair, opacity, gradient, glow` | A scrim's colour comes from its `pair:`, never a literal. |
| `slide 1 (component 'image'): scrim glow is true or false, got 3` | A glow has one width and strength, and its colour is its `pair:`'s ground. Write `glow: true`, or leave it out for a sheet. |
| `slide 1 (component 'image'): 'glow: true' sets the letters on the picture with no sheet, so it takes no 'opacity:' or 'gradient:'; drop those for the glow, or drop 'glow' for the sheet` | The two are different ways to make words read on a picture: [which suits the slide](pictures.md#set-words-on-it). |
| `slide 1 (component 'image'): 'glow: true' sets its lines in display lettering; drop 'lettering: plain' to keep the glow, or drop 'glow' for plain lines on a sheet` | A glow has no plain setting: [the three looks](pictures.md#set-words-on-it). |
| `slide 1 (component 'image'): 'lettering: display' is not set under a 'gradient:'; drop 'gradient' for an even sheet, or drop 'lettering' for plain lines under the fade` | Lines under a fade are always plain. |
| `slide 1 (component 'image'): 'lettering: display' is not set on a picture with a 'mask:'; write 'scrim: {glow: true}' for display lettering there, or drop 'lettering' for plain lines` | A masked picture's lines are plain unless they glow. |
| `slide 1 (component 'image'): 'glow: true' goes round the 'over' lines of an 'image', and there are none here; write the words as 'over' lines, or drop 'glow' for a sheet over the picture` | A title or a `prose` laid across a picture gets no glow. Write its words as the picture's own `over:` lines. A `background:` picture says the same, as `d.deck.yaml: slide 1 background: …`: place the picture as an `image` that covers the slide instead. |
| `slide 1 (component 'image'): a 'bottom' gradient scrim cannot make this legible — the text reaches far enough into the clear end that it would need 486% peak opacity; move the text toward the bottom edge or use a flat scrim` | The text sits in the gradient's clear end. `anchor: bottom` the placement, or drop `gradient:`. |
| `slide 1 (component 'video'): 'src' must name a .mp4 or .mov file` | Add `src:`. |
| `slide 1 (component 'video'): 'src': 'demo.avi' is not a .mp4 or .mov file` | The last suffix decides, in capitals or not. Export or convert the clip to one of the two. |
| `slide 1 (component 'video'): 'src': 'takes.mp4' is a directory, not a clip` | Name the file inside it. |
| `slide 1 (component 'video'): 'src': 'demo.mp4' is empty` | The file holds no bytes, usually an export or a download that did not finish. |
| `slide 1 (component 'video'): 'src': cannot read /decks/launch/demo.mp4: Permission denied` | The file is there and the build may not open it. Give it read permission, or place a copy it can read. |
| `slide 1 (component 'video'): 'src': 'demo.mp4' is 61.3 MB, over the 50 MB a clip may be (DECKWRIGHT_MAX_VIDEO_MB sets it)` | The whole clip goes into the deck. Shorten or re-encode it, or raise `DECKWRIGHT_MAX_VIDEO_MB`. |
| `slide 1 (component 'video'): 'play' must be one of click, auto, got 'once'` | `play: auto` starts the movie with its slide; `click`, the default, leaves it for a click. |
| `slide 1 (component 'video'): 'loop' must be true or false, got 'maybe'` | Write `true` or `false` unquoted. |
| `slide 1 (component 'video'): 'play: auto' needs the clip's length, and 'demo.mp4' states none` | The build writes how long the clip runs, and this file's header leaves it out, as a clip saved for streaming can. `ffmpeg -i in.mp4 -c copy out.mp4` writes one that states it. |
| `slide 2 (component 'video'): 'play: auto' starts a movie as its slide arrives, and a click brings this one in — keep it out of the slide's build with 'animate: none' on its placement, or drop the 'reveals:' it waits on, or drop 'play: auto'` | A movie starts with its slide or arrives on a click, not both. |
| ``slide 1 (component 'video'): 'poster' must name the picture the slide shows in the clip's place — take a frame from the clip with `ffmpeg -i /decks/launch/demo.mp4 -frames:v 1 /decks/launch/demo-poster.png` `` | Run the command from any folder: it names the clip in full and writes the still beside the spec. Then add `poster: demo-poster.png`, or name a still of your own. |
| `slide 1 (component 'video'): 'poster': 'frame.svg' is not a PNG or JPEG picture — a poster is a still frame, saved as .png, .jpg or .jpeg` | The file is another type, or its contents are not what its suffix says. Save the frame again as PNG or JPEG. |
| `slide 1 (component 'ellipse'): the label 'Discovery phase' needs more than the 0.48in across the middle of a 0.68in disc at 12.0pt — grow the placement, raise 'size', or name a smaller 'rung'` | A label is refused rather than clipped, and it is measured across the *inscribed* width, not the diameter. Widen the placement, raise `size:`, or name a smaller `rung:`. Under a table's `column:`, widen the column with the table's `widths:`. |
| `slide 1 (component 'connector'): 'from' is required — give it a placement id, or two numbers, x then y, as fractions of the canvas` | Both ends are required. Same message for a missing `to:`, and for either one misspelled. In the spec the pair is a list: `from: [0.5, 0.5]`. |
| `slide 1 (component 'connector'): 'to' names the placement id 'summary', which this slide does not declare; ids here: discover` | The end names an `id:` that no placement **on this slide** carries. The message lists the ids that exist; a connector cannot reach onto another slide. |
| `slide 1 (component 'connector'): 'from' must be a placement id, or two numbers, x then y, as fractions of the canvas; got [0.5]` | An end given as a list must hold exactly two numbers, each a fraction of the canvas. A bare string is read as a placement id instead. |
| `slide 1 (component 'connector'): 'from' and 'to' resolve to the same point on the canvas, so the line has no direction` | The two ends are the same placement, or two identical `[x, y]` pairs. A line needs somewhere to go. |
| `slide 1 (component 'connector'): color 'inverse' is 12161B against everything it crosses (at best 12161B, 1.00:1) — a line that close to what is behind it cannot be seen; name a role that stands off it` | A named `color:` is honoured where any part of the line shows, and refused when none does. It shows where it stands off what is under it in lightness or in colour, so name a role that does. `rule` says the same, and a `table`'s `color:` says it `against this slide's paper`. |
| `slide 1 (component 'icon'): needs a 'name:' saying which glyph to draw — one of 4,001 names, catalogued in docs/glyphs.md` | Add `name:`. Also what you get for a misspelled `name`. The catalogue is [`docs/glyphs.md`](glyphs.md). |
| `slide 1 (component 'icon'): a glyph at 'opacity' 0.2 is a ghost behind other content — texture, not something a reader needs — so it takes no 'alt'; drop 'alt', or the opacity` | A ghost is always decorative. If a reader needs the mark, draw it at full opacity with `alt:`. |
| `slide 1 (component 'icon'): 'opacity' is how opaque the glyph is drawn, so it runs above 0 and up to 1; got 1.5` | `1` is solid; anything lower ghosts the glyph. |
| `slide 1 (component 'rule'): align 'center' has nothing to act on — a horizontal rule spans its placement's whole width; use anchor to move it across, or narrow the placement` | A rule already fills one axis, so the key that would move it *along* that axis does nothing. Use the other key — `anchor:` for a horizontal rule, `align:` for a vertical one — or narrow the placement. |

A component's own code can also fail with a Python exception, which is a bug rather than a refusal. The traceback is kept, and its last line names where the deck hit it:

```
KeyError: 'missing'
slide 2 (component 't-broken'): raised by the component's own code, not refused by it
```

Nothing in the spec fixes that. The frames above the last line name the file and line in the component. Change the slide only to confirm which slide it is, then fix the component.

## Themes written before the cutover

| Message | Fix |
|---|---|
| `type ramp entry 'title': 'rung' (points per inch of canvas height) was replaced by 'pt' — the size at the theme's reference_height` | State the point size: `title: {pt: 34}`, with `type.reference_height:` naming the canvas it is for (7.5in by default). |
| `type ramp entry 'title': 'size' (point size) was replaced by 'pt' — the size at the theme's reference_height` | Same key, new name. |

| `slide 1 (component 'code'): needs 'lines' (a list) or 'text' (a block scalar) — a listing with nothing in it draws an empty plate` | Give it one of the two. |
| `slide 1 (component 'code'): give 'lines' or 'text', not both — 'text' is a block scalar, 'lines' a list` | Pick one. `text:` is for pasting a listing whole; `lines:` for building it up. |
| `slide 1 (component 'code'): 6 lines need 3.10in but only 2.40in is left — shorten the listing, split the slide, or lower 'size'` | A listing is as deep as its line count at its point size. Do one of the three. |
| `slide 1 (component 'code'): 6 lines wrap to 11 rows and need 5.02in but only 2.40in is left — shorten the listing, split the slide, or lower 'size'` | With `wrap: true` a listing is as deep as the rows its lines wrap to. Shorten the long lines, widen the placement, or do one of the three. |
| `slide 1 (component 'code'): line 2 needs 10.15in but the plate holds 5.24in — shorten it, widen the placement, lower 'size', or set 'wrap: true'` | An unwrapped line is set on one row, so the widest line sets the plate's width. Break it by hand where it reads naturally, give the placement more columns, or wrap it. |
| `slide 1 (component 'code'): the placement is 0.50in wide, and a plate's padding and rounded corners leave no room for a line in it — widen the placement` | A plate keeps 0.26in of padding each side. Give the placement more columns. |
| `slide 1 (component 'code'): 'size' is a point size, got 'small'` | `size:` is a number of points, not a name. |
| `slide 1 (component 'code'): 'size' 8.0pt is below the theme's 10.5pt minimum` | The theme sets the floor; raise the size or lower `type.min_pt` in the theme. |
| `slide 1 (component 'swatches'): 14 roles in 8 columns need 3.40in but the body rect is only 2.60in — show fewer roles or split the slide` | Name a subset in `roles:`, or give the placement more rows. |
| `slide 1 (component 'swatches'): 'roles' is a list of palette role names; omit it to show every role the theme declares` | Either give a list, or drop the key. |
| `slide 1 (component 'swatches'): 'columns' is how many chips sit in a row, so it must be a whole number, got '4'` | Write the number unquoted: `columns: 4`. |
| `slide 1 (component 'swatches'): 'columns' is 9; it must be between 1 and 8` | Use 8 or fewer, or drop the key for eight to a row. |
| `slide 1 (component 'swatches'): no palette role(s) brand-blue; declared roles: accent-1, accent-2, …` | Roles are the theme's semantic names, not brand words. The message lists the ones that exist. |
| `slide 1 (component 'grid'): the placement is 0.40in tall, too short to draw a grid in` | Give it more rows — a grid needs depth to read as one. |
| `slide 1 (component 'callouts'): a 'heading' needs 0.42in and the placement is only 0.30in tall` | Drop the heading, or give the placement more rows. |

## Images, themes and templates

A slide's `background: {image:}`, an `image` or `card` component's `src:`, a `video`'s `src:`
and `poster:`, and a theme's `marks.media:` all resolve the same way, so they all fail the same
way. A video's messages begin `video src` or `video poster` where these say `image`. The not-found
messages name every directory they searched, because "not found" alone cannot tell you
whether your path or your theme is at fault.

| Message | Fix |
|---|---|
| `image 'cover.jpg' does not exist` | An absolute name is taken exactly as written and nothing is searched. Check the path. |
| `image 'cover.jpg' was not found in authoring/q4, and the theme names no template to fall back on — put the file beside the deck spec, or give the theme a 'template:' that carries it` | A themeless theme has no archive to fall back into, so the deck's own directory was the only place to look. |
| `image 'cover.jpg' was not found in authoring/q4, nor inside brand.pptx at ppt/media/cover.jpg` | Every place was searched and named. Either the file is somewhere else, or the name it carries inside the template's archive is not the one you wrote. |
| `image '../shared/cover.jpg' climbs out of every directory it would be looked for in — name it relative to the deck spec or the theme's template, or give the full path` | A `..` leaves every search directory, so no search order can apply to it. Move the file beside the spec, or write the absolute path. |
| `unknown theme 'acme': no theme file at templates/acme.theme.yaml (set DECKWRIGHT_THEME_DIR to search elsewhere) and no packaged theme of that name (packaged: base). Onboard a brand template with 'deckwright conform <brand>.pptx --adopt acme', or pass a path to a theme file` | The deck's `theme:` (or `--theme`) is a name, and neither the theme directory nor the package holds it. Onboard the brand template with `deckwright conform templates/Brand.pptx --adopt acme`, point `DECKWRIGHT_THEME_DIR` at wherever your themes live, or use `theme: base`. |
| `theme file not found: templates/acme.theme.yaml — that is read as a path, and nothing is searched. To load a theme by name, pass the bare name (e.g. 'base'), which is looked up in templates and then in the packaged themes` | Anything with a suffix or a directory in it is a path, taken exactly as written. Fix the path, or drop to the bare name so the theme directory and the packaged themes are searched. |
| ``Brand.pptx is a template, not a theme — onboard it once with `deckwright conform templates/Brand.pptx --adopt brand`, then build with 'theme: brand'`` | The deck's `theme:` (or `--theme`) names the brand `.pptx` itself. A theme is the YAML derived from it: run the backticked command once — its paths are quoted, so it pastes as printed — then name the theme it adopts. A template outside the theme directory gets `mkdir -p` and `mv` ahead of the `conform`. |
| `Brand.pptx is a template, not a theme, and it is already adopted — build with 'theme: brand'` | A theme in the theme directory already binds this template, or an identical copy of it. Name that theme; adopting again would make a second, untuned one. |
| `Brand.pptx is a template, not a theme, and templates/ already holds a different Brand.pptx, adopted as 'brand', which moving this one in would overwrite — rename this one before onboarding it from templates/` | The `.pptx` lives outside the theme directory, and a different file already has its name there. Rename the new one (say `Brand 2026.pptx`), move it in, and onboard it under its own theme name; or keep building with the theme already adopted. |
| ``Brand.pptx names a template, not a theme, and there is no file at Brand.pptx or in templates/ — put it in templates/, onboard it once with `deckwright conform templates/Brand.pptx --adopt brand`, then build with 'theme: brand'`` | The `.pptx` is neither at that path nor in the theme directory. Drag it into `templates/` and run the command. |
| `build_deck was given a loaded theme but no theme_path — the manifest records the theme file qa reloads, so pass the path the theme was loaded from` | Python only: `build_deck(spec, theme=…)` also needs `theme_path=` naming the file that theme was loaded from. See [`compile.md`](compile.md#calling-it-from-python). |
| `acme.theme.yaml is not a text theme file: templates/acme.theme.yaml` | The file is binary, or saved in an encoding other than UTF-8. A theme is UTF-8 YAML; re-save it, or point `theme:` at the right file. |
| `theme 'tidewater' binds 'accent-1' to 'accent1', which reads as a template slot name, but the theme names no 'template:' — give a literal RRGGBB, or name a template to bind its slots` | A slot name needs a template's `clrScheme` to resolve against. Write the colour itself (`accent-1: E4572E`), or give the theme a `template:`. |
| `theme 'scale': top is a percent of the canvas, got 'nan%' — write '50%' for half of it` | Every margin, the gutter, `body_top` and a `reserve:` polygon's `x`/`y` are finite percents of the canvas. |
| `theme 'scale': rows is a whole number of rows, got 'twelve'` | The `scale:` block's `rows:` and `columns:` are counts — write the number. `columns:` gives the same message under its own name, and `.inf` (`got inf`) is refused with everything else that is not a count. |
| `type ramp entry 'title': pt is a point size, got 'huge'` | A ramp entry's `pt:` is a number of points at the theme's `type.reference_height`. |
| `theme templates/acme.theme.yaml: type is a mapping of settings, got 5` | A block was written as a scalar or a list. `scale`, `bind`, `marks`, `chart`, `motion`, `type.ramp` and the `scale:` block's own `margin` all give this message under their own name. |
| `theme templates/acme.theme.yaml: type.reference_height is a canvas height in inches, got 'tall'` | `type.reference_height` is the canvas height in inches the ramp's point sizes are written for. |
| `theme templates/acme.theme.yaml: type.reference_height is 0.0; it is the canvas height the ramp's point sizes are written for, so it must be above zero` | Give it a positive number (7.5 by default), or drop the key and keep the default. Every size in `type:` is a ratio to it, so zero has no meaning even with no `ramp:` at all. |
| `theme templates/acme.theme.yaml: type.reference_height is 5e-324, too small to divide by — 1pt over it is past any finite point size; it is the canvas height in inches the ramp's point sizes are written for` | Every size in `type:` is divided by `reference_height`, and one this small overflows even a 1pt size, so it is refused with or without a `ramp:`. Give the canvas height the sizes were written for — 7.5 by default — or drop the key. |
| `theme templates/acme.theme.yaml: type.min_pt is a point size, got 'small'` | `type.min_pt` and `type.line_weight_pt` are numbers of points at the theme's `reference_height`; `line_weight_pt` gives the same message under its own name. |
| `theme templates/acme.theme.yaml: type.min_pt is a point size above zero, got -10.0` | `min_pt` is the floor `qa`'s `min-font` check holds text to, so zero or below would switch that check off. `line_weight_pt`, and a ramp entry's `pt` (as `type ramp entry 'title': pt is a point size above zero`), give the same message. |
| `type ramp entry 'title': pt 34.0 over type.reference_height 1e-307 is past any finite point size; reference_height is the canvas height in inches the sizes are written for` | The size divided by `reference_height` overflows — a tiny `reference_height`, a huge `pt`, or both. Give the canvas height the sizes were written for (7.5 by default) and the size at it. `min_pt` and `line_weight_pt` give the same message under their own names. |
| `theme templates/acme.theme.yaml: type.face is one typeface name, like 'Helvetica', got ['Helvetica', 'Arial']` | A face is one name, written as text. `heading_face`, `mono` and a ramp entry's `face:` give the same message; a fallback list has nowhere to go, because a `.pptx` run names a single face. |
| `theme templates/acme.theme.yaml: type.ea.ja is ''; it names the typeface ja text is set in, like 'Hiragino Sans'` | Each `type.ea` entry is a face name. A fontScheme reference such as `+mn-ea` is refused too; leave the script out to take the template's own face for it. |
| `theme templates/acme.theme.yaml: motion stagger_ms is a whole number of milliseconds, got 'soon'` | `motion.stagger_ms` and `motion.beat_ms` are counts of milliseconds; `beat_ms` gives the same message under its own name. |
| `theme templates/acme.theme.yaml: template 'brand\x00.pptx' holds a NUL character; it names a path beside the theme` | `template:` and `icons:` are paths relative to the theme file. The same message says `has a name longer than the filesystem allows` or `runs into a symlink loop` for those two faults, `cannot be looked up: Permission denied` for a directory on the way nobody may search, and names `icons` when that is the key. Fix the path; a loop means a symlink on the way points back at itself. |
| `theme 'xxxx…' cannot be looked up: File name too long` | The deck's `theme:` (or `--theme`) is longer than a filename can be. Name the theme, or the path to its file. |
| `theme templates/acme.theme.yaml: chart.gap_width must be an int, got inf` | `chart:` numbers are finite. `.inf` and `.nan` are YAML floats; the float keys (`gradient_angle`, the shadow values) say `must be a finite number` instead. |
| `theme templates/acme.theme.yaml: unknown mark 'wordmark'; a mark is named for the painted backdrop it decorates, and nothing would ever lay down any other — known marks: inverse` | A mark's name is the background it decorates, and only `inverse` paints one. Rename the mark `inverse`, or drop it. |
| `template brand.pptx is not a readable .pptx: PackageNotFoundError: Package not found at 'brand.pptx'` | The theme's `template:` is corrupt, truncated, or another application's format under a `.pptx` name. The message names the path and what python-pptx made of it. |
| `deck Deck v3.pptx is not a readable .pptx: PackageNotFoundError: Package not found at 'Deck v3.pptx'` | The same refusal from `inspect`, about the deck you handed it rather than a template. `qa` reports an unreadable deck as a `package` finding instead. |

## Too much content

These fire at build time with the real measurements, so the number in the message is the number to fix.

| Message | Fix |
|---|---|
| `slide 1 (component 'bullets'): 30 bullets in the longest column need 10.08in but only 5.30in is available — split the slide, add a column, or shorten the list` | Do one of the three things it suggests. |
| `slide 1 (component 'bullets'): 4 bullets wrap to 8 lines in the tallest column and need 2.58in but only 2.25in is available — split the slide, shorten the longest items, or give the placement more room` | Each item is as deep as the lines it wraps to in its column. Cut the longest items, move some to another slide, or widen the placement so fewer of them wrap. A second column narrows every item in it, so it rarely helps a list of long lines. |
| `slide 1 (component 'callouts'): 6 items need 13.35in of height but the body rect is only 5.40in — split the slide or shorten the copy` | Rows are as deep as their own copy, so the ceiling is the total depth of the words, not a fixed item count. Cut a row, or cut the wordiest body. |
| `slide 1 (component 'stats'): 5 items in 1 columns need 8.22in of height but the body rect is only 5.30in — split the slide or reduce the items` | Raise `columns:` (up to 4) or drop a tile. Where it ends `split the slide, reduce the items or shorten the labels`, a label's rows made the tiles deeper than they start: cut its words, or use fewer columns so it wraps less. |
| `slide 1 (component 'flow'): 6 steps and the 0.36in lanes between them need more than the 2.00in this placement runs across — drop a step or grow the placement` | Widen the `at:`, or switch to `direction: vertical`. |
| `slide 1 (component 'flow'): a numbered disc is 0.60in across at this canvas's head size, and each step is only 3.79x0.50in — grow the placement or drop 'numbered'` | Give the flow more rows, or set `numbered: false`. |
| `slide 1 (component 'table'): 41 rows need 17.30in of height but the placement is only 5.30in — split the table or shorten the cells` | Split the table across slides, or cut rows. |
| `slide 1 (component 'table'): 12 rows and the caption need 5.80in of height but the placement is only 5.30in — split the table or shorten the cells` | The caption's height counts against the placement too. Cut rows, shorten the caption, or give the placement more height. |
| `slide 1 (component 'table'): 'caption' is the line set under the figure, so it must be words; got True` | Write the caption as a sentence. The same message names `chart` when it is a chart's. |
| `slide 1 (component 'chart'): the caption needs 2.10in of the placement's 3.00in, more than half, so the chart would be the smaller part — shorten the caption or give the placement more height` | Shorten the caption, or give the placement more rows. |
| `slide 1 (component 'table'): 60 columns leave 0.20in each, less than the 0.36in the theme's gutter pads a cell by — drop a column, widen the placement, or tighten it with 'density:'` | Six or seven columns is the practical ceiling on a 12-column placement at the default density; `density: 0.6` buys a couple more. |
| `slide 1 (component 'document'): the card came out 14.92in tall but only 5.30in is available — card fewer lines with 'lines: 12-40', raise 'max_width' to set the type smaller, or use 'side: left'/'side: right' to narrow it. Do not copy part of the file into a shorter one; the copy is what this component exists to avoid` | The markdown file is too long for one slide. Narrow it with `lines:` — copying an excerpt into a second file is the drift this component exists to prevent. |
| `slide 1 (component 'card'): the card's type wants 4.59in but only 0.05in is left inside the plate — shorten the copy or grow the placement` | A card is a plate with an inset, so the type gets less room than the placement suggests. Cut the `body:`, or grow the placement — more rows, or a deeper `box:`. A vertical `flow` that already spans the band reports the same for its step plates; give it a taller `box:` or fewer steps. |
| `slide 1 (component 'card'): the icon alone wants 1.20in of the 0.90in inside the plate — grow the placement or drop the icon` | The glyph is sized off the `head` rung, so a short placement cannot hold one. |
| `slide 1 (component 'card'): the placement is smaller than the 0.18in the theme's gutter insets a card by on every side` | The placement is smaller than the plate's own padding. Widen the `at:`. |
| `content is 8375px tall but the render canvas is only 4000px — the browser clipped it; raise DECKWRIGHT_SHOT_CANVAS_H to at least 8375 or shorten the source` | A far longer `document:` source — the browser clipped it before the card guard above could measure it. Shorten the file. |
| `the height probe did not run and the content reaches the last row of the 4000px render canvas, so the browser clipped it — raise DECKWRIGHT_SHOT_CANVAS_H or shorten the source` | The same clip, caught in the pixels because the source swallowed the height probe: a raw `<plaintext>`, `<textarea>` or `<xmp>`, or an unterminated `<script>`, ends the parse before the appended script. Fix the stray tag, or raise the canvas. |

A message that ends `it fits without 'room: 5', which sets body text at 20pt`, or `They fit without …`
after a list, is about a deck with a `room:`. Shorten the slide, split it, or lower the number: every
slide fits at the theme's own sizes.

The last two in the table arrive with a Python traceback above them: a browser that clipped the page is an external-renderer failure, not a spec mistake, so they are logged as errors rather than reported as validation messages. So are a renderer that ran and failed ([External tools](#external-tools)) and a picture library that did not answer ([Finding a picture](#finding-a-picture)). Every other message on this page is a single clean line and an exit code of `1`.

## External tools

deckwright runs seven tools it does not install: LibreOffice (`soffice`), Poppler's
`pdftoppm`, `pdftotext` and `pdffonts`, a Chromium-family browser, and fontconfig's
`fc-list` and `fc-match`. LibreOffice, `pdftoppm`, `pdftotext` and the browser raise when
the binary is absent, and each failure names the one it could not use, so the fix is always
"install that one, or point the matching `DECKWRIGHT_*` variable at it"; which command needs
which tool is in [`docs/cli.md`](cli.md#external-tools). `pdffonts`, `fc-list` and
`fc-match` have no message here — what reads them falls back or goes silent, as that section
says. `glyphs sync` also runs `git`, and says `could not fetch the glyph upstream` without
it.

A tool that is **absent** and a tool that **ran and failed** are different errors. The
first is about the machine and prints as one line; the second is a renderer fault and is
logged with a traceback, because there is a crash to report.

| Message | Fix |
|---|---|
| `soffice not found (/path/to/soffice) — needed by render, and QA's render-based checks; brew install --cask libreoffice, or set DECKWRIGHT_SOFFICE to the path of an installed one` | LibreOffice is not installed, or `DECKWRIGHT_SOFFICE` names something that is not there. The message carries the install command for this platform. |
| `pdftoppm not found (/path/to/pdftoppm) — needed by render, and QA's render-based checks; brew install poppler, or set DECKWRIGHT_PDFTOPPM to the path of an installed one` | Poppler is not installed, or `DECKWRIGHT_PDFTOPPM` names something that is not there. |
| `no Chrome/Chromium binary found — needed by shot and any 'document:' slide; brew install --cask google-chrome, or set DECKWRIGHT_CHROME to the path of an installed one` | Only `shot` and a `document:` component need a browser; everything else builds without one. |
| `could not start the browser at '/path/to/chrome' — brew install --cask google-chrome, or set DECKWRIGHT_CHROME to the path of an installed one` | `DECKWRIGHT_CHROME` (or a `chrome=` argument) names something that is not there, or is not executable. Correct the path, or unset the variable to fall back to autodetection. |
| `<any of the above>` + `Or re-run with --no-render for the checks that need no external tool: bounds, placement, reserved regions, type sizes and contrast.` | `qa` adds this line to any missing-tool failure. `--no-render` runs every manifest-based check and skips only overflow and render contrast. |
| `LibreOffice PDF conversion failed` | `soffice` ran and exited non-zero — installing it is no fix. The deck, or the profile directory, is what it refused; the log record carries both. |
| `LibreOffice reported success but wrote no PDF. Two things cause this: an input path it could not read (<path>), or a leftover soffice process holding the profile this run needed — check with 'pgrep -fl soffice'` | `soffice` exited 0 having converted nothing. The message names the absolute path it tried, so check that first; otherwise end the leftover process. The previous run's PDF is removed before every conversion, so this is reported rather than rasterised as if it were this deck. |
| `no deck to render at /abs/path/deck.pptx` | The input does not exist at the path it resolved to. Both the input and `--outdir` are resolved before LibreOffice sees them, so a relative path is taken from your shell's directory. Nothing is created, and a render already in the output directory stays as it was. |
| `cannot render into /abs/path/notes.txt/slides: /abs/path/notes.txt is a file, not a directory` | `--outdir`, or the default `render/<deck>` beside the deck, is a file or runs through one. Nothing is created or removed. Name a directory; one that does not exist yet is created. |

A missing tool is a configuration failure, not a validation one: the CLI prints the
message alone and exits 1, since the fix is on the machine and not in the stack. In a
`conform` run either kind fails the one exercise that needed the tool and the run
continues.

## The command line

An argument the command cannot use, and a destination already holding a file, are both
checked before the command reads or writes anything.

| Message | Fix |
|---|---|
| `manifest not found: out/q4/Sent to client.manifest.json, and no manifest deckwright can read in out/q4 records build deckwright:b8330aed362cd6c6 — a deck can only be read back against the build that made it. Keep the copy beside its build, or pass --manifest.` | `deckwright diff` looks for the deck's own manifest, then for one beside it recording the build id the deck carries. Put the copy back in the build's directory, or name the manifest with `--manifest`. A deck built before the id was written names `(none recorded)`. A manifest beside it that deckwright cannot read is passed over; name it with `--manifest` to see why. One that records the build id but is damaged only in a slide's record lists is still picked, and then refused with the next message, which names what is wrong. |
| `Q4.manifest.json is not a build manifest deckwright can read (JSONDecodeError: Expecting value: line 1 column 1 (char 0)) — build the spec again with --out elsewhere and pass the manifest it writes with --manifest` | `deckwright diff` and `qa` read the manifest beside the deck, and this one cannot be read as text, is not JSON, is not an object, holds a `slides` that is not a list of slide records, numbers a slide with something other than a whole number from 1, numbers two slides alike, or holds a slide's `shapes`, `placements` or `animations` as something other than a list of records. A field held as a type no build writes is refused the same way, naming the field, its record and the value: `(font_pt of slide 3's shape 's3.p1.card#2' is 'x', not a number)`, `(deck_hash is 5, not text)`. So is a shape's `fg`, `bg`, `fill` or `ground` that is not six hex digits, with or without a `#`: `(fg of slide 3's shape 's3.p1.card#2' is 'zzz', not a colour of six hex digits)`. Apart from `slides` and a slide's own number, a field that is null is read as one that is missing, a missing one is not refused, and one this version does not know is passed over. A build of the same spec and theme by the same deckwright version writes the same build id and records, so build it to another path, leaving a hand-edited deck where it is, and name that manifest with `--manifest`. `extract` does not refuse: it reads such a deck from the file alone, and reads past a damaged record list, taking the rest of the manifest. It makes no check of a field's type. |
| `Q4.manifest.json records no slides — nothing to read Q4.pptx back against; build the spec again and pass the manifest it writes with --manifest` | `deckwright diff` found the manifest, but it records no slides, so every slide in the deck would read as added by hand. Build the same spec to another path and name that manifest with `--manifest`. `qa` reports such a manifest as its `empty-manifest` warning instead. |
| `--as must be 'yaml' or 'md', got 'txt'` | `deckwright extract` writes a draft spec (`yaml`) or a transcript (`md`). Those are the two. |
| `a deck needs a name, got '———'` | `deckwright new` slugs the name down to letters and digits for the deck's directory, and this one left nothing. Give it a name carrying at least one of those. |
| `authoring/q4/q4.deck.yaml is the spec being compiled — writing the deck there would leave nothing to rebuild it from. Give --out a .pptx path` | `deckwright build --out` aimed at its own input. Rebuilding over an existing `.pptx` is fine and stays fine; a spec is the one destination nothing can rebuild. |
| `out/q4/q4.yml is a YAML path, and a deck is never written to one — this is how --out lands on a spec. Give it a .pptx path` | The same refusal, widened: `--out` a character off the spec's name, or aimed at a directory of specs, reaches a spec without being the spec. |
| `out/q4 is a directory, and a deck is written to a file — name the .pptx to write in it, as in out/q4/q4.pptx` | `deckwright build --out`, or the spec's `out:`, names a directory. Nothing is written. Name the file, as the message suggests. |
| `out/notes.txt/q4.pptx cannot be written: out/notes.txt is a file, not a directory` | The output path, from `--out` or the spec's `out:`, runs through a file. Nothing is written. Name a `.pptx` path inside a directory. |
| `out/latest/q4.pptx cannot be written: out/latest is a link to nothing` | The output path runs through a symbolic link whose target is gone. Nothing is written. Point the link at a directory, or name a path that does not use it. |
| `out/q4 v1.2 does not end in .pptx, and a deck is written to a file that does — as in out/q4 v1.2.pptx` | `deckwright build --out`, or the spec's `out:`, has no suffix or another one. Nothing is written. End the path in `.pptx`; capitals are fine. |
| `deck decks/Bord Update.pptx is not a readable .pptx: no file at that path` | `deckwright extract` names its default destination after the deck, so it checks the deck is there before deriving anything from the name. A typo, or a directory where a file was meant. |
| `Board Update.deck.yaml already exists — pass --force to replace it` | `deckwright extract` will not write over what is at its destination, which on a second run of the same deck is the draft you have been editing. Give `--out` another path, or pass `--force` if the edits are expendable. `deckwright sample` refuses the same way about the template it writes. |
| `decks/Board Update.media already exists — pass --force to replace it` | `deckwright extract` writes the files a draft places into a folder beside it, and will not mix them into a folder that is already there — it may hold pictures the earlier draft points at. Nothing has been written when it refuses. Pass `--force` to replace the folder along with the draft, or give `--out` another name, which names the folder too. |
| `decks/Board Update.media is a file or a link, not a media folder — --force replaces a folder and nothing else: move it aside, or pass another --out` | Something other than a folder sits where the draft's pictures go. `--force` deletes and rewrites a media folder; it never deletes a file, or follows a link to delete what it points at. Nothing has been written when it refuses. |
| `authoring/q4-review/q4-review.deck.yaml already exists — a scaffold never overwrites a deck you have written. Pick another name, or edit that one.` | `deckwright new` has no `--force`: a scaffold is one command to re-run, and the spec at that path is not. Pick another name, or edit the one that is there. |

## The glyph bundle

The ~4,000 Material Symbols `icon:` draws from ship as one archive with a manifest
pinning it. These fire when that pair is missing or disagrees — see
[`docs/cli.md`](cli.md#glyphs--the-built-in-icon-set).

| Message | Fix |
|---|---|
| `no icon 'rocket_launch': the built-in glyph bundle is missing from …/glyphs.zip — run 'bin/setup', or 'deckwright glyphs sync' to rebuild it` | The archive is absent, so *every* name misses. This is an install problem, not a typo, which is why no near-miss is offered. |
| `the glyph bundle …/glyphs.zip is gone` | It disappeared between being opened and being read — a rebuild or a `git clean` mid-run. Re-run the command. |
| `no glyph manifest at …/glyphs.sum — the checkout is incomplete` | `glyphs.sum` is committed beside the archive; restore it (`git checkout` it) rather than regenerating, or the pin is lost. |
| `glyph manifest …/glyphs.sum names no upstream commit` | Its header carries the upstream ref. Restore the file, or re-run `deckwright glyphs sync --ref <commit>` to write both files together. |
| `glyphs can only be synced from a source checkout` | `deckwright glyphs sync` rewrites files in the repo; an installed wheel has nowhere to put them. Run it from a clone. |
| `could not fetch the glyph upstream at <ref>` | `sync` needs `git` and a network, and clones ~119MB into a temp directory. The error's context carries git's own stderr. |

`deckwright glyphs verify` reports the same disagreements without raising — it is what
`bin/setup` runs, and what `deckwright doctor` reports as `glyphs.bundle`.

## Finding a picture

`pictures find` and `pictures take` ask two libraries over the network; see
[`docs/cli.md`](cli.md#pictures--find-a-picture-you-may-use). A library that cannot be reached, or
sends something other than what it lists, is logged with a traceback above its message. The rest are
single lines.

| Message | Fix |
|---|---|
| `say what to search for, in a few words` | The words were blank. |
| `say which deck the pictures are for with --deck, or a folder for them with --to` | `find` takes one of the two: neither was given, or both. |
| `tides.deck.yaml: no output path — set 'out:' in the deck config, or pass --to a folder` | The list goes beside the deck's build, and this spec does not say where that is. |
| `no pictures: commons.wikimedia.org could not be reached: …, and api.openverse.org could not be reached: …` | Neither library answered, as with no network. A list saved before is still there. Where Openverse's searches for the day are used up, the second half says so. |
| `<host> could not be reached: <why>` | The connection failed or took longer than `DECKWRIGHT_PICTURES_TIMEOUT_S`. Run it again. When one library fails in a `find`, this is printed after `one library failed:` and the other's pictures are listed. |
| `<host> answered 429` | The library refused; the number is its HTTP answer. 429 is too many requests: wait for the next day, or for Commons a few minutes. 404 means the file has gone since the list was made: search with `--again`. |
| `<host> answered with something other than a list of pictures` | A proxy or a sign-in page answered in the library's place, or the library is in trouble. |
| `commons.wikimedia.org refused the search: <why>` | Commons gives its reason. `Search is currently too busy` came back three times running: wait a minute and search with `--again`. For another reason, try plainer words. |
| `<host> sent more than 25 MB, the largest download (DECKWRIGHT_PICTURES_MAX_MB sets it)` | Raise the variable, or take another picture. |
| `<host> sent something that is not a picture for 7` | The file is not a JPEG, PNG, WebP, GIF or TIFF, or is damaged. Take another. |
| `'http://…' is not an https address, so it is not fetched` | A library, or a host it sent the request on to, gave an address that is not encrypted. Take another. |
| `picture 7 is listed at 3000 x 2244 and the file served is 1024 x 766, under the 1280 x 720 asked for — take another, or lower --min` | The library lists the original and its host serves a smaller copy. The page may offer the full one; or name a smaller `--min` where the picture fills less than the slide. |
| `out/tides/pictures/harbour lists 9 picture(s), and 12 is not one of them` | The number is the one on the sheet. |
| `out/tides/pictures holds no list of pictures — make one with 'pictures find'` | Name the folder `find` printed, with the words in it, not the one above it. |
| `out/tides/pictures/harbour/candidates.json is not a list 'pictures find' made — move its folder away and search again` | The file is damaged or was changed by hand. Move or delete the folder it is in, then run the same `find`. |
| `out/tides/pictures/harbour/1.jpg is already there, and no list here says a search made it — move out/tides/pictures/harbour away, or give another folder` | `find` would write over files it cannot tell are its own. Move the folder, or delete it if nothing in it is yours. |
| `out/harbour was not made for a deck, so say where the picture goes with --to` | The list was made with `--to`, so there is no spec to save beside. |
| `the deck this list was made for is gone: /abs/path/tides.deck.yaml — say where the picture goes with --to` | The spec was moved or renamed. Pass `--to`, or run `find` again with the spec's new path; it reuses the list. |
| `authoring/tides/harbour.jpg is already there — name this one with --as` | A `.jpg` or a `.png` of that name exists. It is left as it is, and nothing was saved. |
| `--as is a file's name with no folder in it, got '../harbour'` | Give the name alone; `--to` names a folder. |
| `--min is a width and a height such as 1280x720, got '1280'` | Two whole numbers with an `x` between them. |
| `authoring/tides/pictures.yaml is not the record 'pictures take' keeps, so it is left as it is — rename it` | Another file has the record's name. |
