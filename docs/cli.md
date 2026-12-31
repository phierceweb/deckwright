# The CLI — every command, and the knobs behind them

Reference for the thirteen `deckwright` commands and the environment variables they read. Run
them through `bin/run`, which uses the project venv:

```bash
bin/run <command> [args]
```

`bin/run` also resolves pw-foundation's own console scripts from the venv — `bin/run pw-doctor`
attests the framework install: the loaded copy and its version, env resolution, and the docs
link and editor wiring `bin/setup` made. See `docs/pw-foundation/doctor.md` — a symlink
`bin/setup` creates into the installed pw-foundation's own docs, so it exists after setup, not
on GitHub.

For the workflow these commands compose into — build, look, fix, rebuild — read
[`docs/pptx-deck-building.md`](pptx-deck-building.md). This doc is the surface
reference.

---

## Table of Contents

- [Global options](#global-options)
- [`new` — start a deck](#new--start-a-deck)
- [`build` — spec to deck](#build--spec-to-deck)
- [`demo` — every capability in one deck](#demo--every-capability-in-one-deck)
- [`render` — deck to images](#render--deck-to-images)
- [`qa` — check a built deck](#qa--check-a-built-deck)
- [`diff` — what a hand-edit changed](#diff--what-a-hand-edit-changed)
- [`inspect` — inventory a deck's shapes](#inspect--inventory-a-decks-shapes)
- [`extract` — a draft spec out of any deck](#extract--a-draft-spec-out-of-any-deck)
- [`conform` — onboard a brand template](#conform--onboard-a-brand-template)
- [`shot` — screenshot an HTML file](#shot--screenshot-an-html-file)
- [`sample` — a template to onboard against](#sample--a-template-to-onboard-against)
- [`doctor` — what this install can do](#doctor--what-this-install-can-do)
- [`glyphs` — the built-in icon set](#glyphs--the-built-in-icon-set)
- [`pictures` — find a picture you may use](#pictures--find-a-picture-you-may-use)
- [Environment variables](#environment-variables)
- [External tools](#external-tools)
- [Exit codes and logging](#exit-codes-and-logging)
- [Adding a command](#adding-a-command)

## Global options

Two options belong to the tool rather than to a command, so they go **before** it:

| Option | Effect |
|---|---|
| `-v` / `--verbose` | Debug logging: `bin/run -v build deck.deck.yaml`. |
| `-V` / `--version` | Print the installed version and exit: `bin/run --version`. |

`doctor` prints the same version as its first row, beside everything else about the
install.

## `new` — start a deck

```bash
bin/run new "Q4 Review"
bin/run new q4-review --theme brand --no-build
```

Writes `authoring/<slug>/<slug>.deck.yaml` and builds it, so the first thing you have
is a deck you can open and a spec you can edit. Its eight slides make one made-up case: a
cover, a chart before its answer and again with it, one line on a colour, a drawing made of
icons, a list beside its claim, an ask, and a hidden slide of the numbers that a mark on the
third slide opens. Each carries a comment on what it is for.

The header holds what a plan needs: the four facts to settle first, filled in for the example;
the plan, a row a slide; the theme's grounds and canvas; how many characters a line of a title
and of a `chrome: statement` holds on that theme; and, where it applies, that its `card`,
`flow` and `code` plates stand off the page enough to read as one treatment.

Both paths are relative to the current directory, so the installed `deckwright` run
outside a checkout creates `authoring/` and `out/` where you stand. `bin/run` moves to
the repo root first, so with it every relative path, here and in the commands below, is
read from there. `--root` moves the source directory; the build goes wherever the spec's
`out:` points.

| Flag | Effect |
|---|---|
| `--theme` / `-t` | Theme the deck names. Default `base`. |
| `--root` | Where the deck's source directory goes. Default `authoring/`. |
| `--build` / `--no-build` | Compile it straight away. On by default. |

The slug keeps letters and digits only, so `Q1/Q2 Review` becomes `q1q2-review` and a
deck never writes outside the `--root` it was given; `/ \\ :` become `-` in the built
deck's filename while the title keeps them. A name that leaves no slug at all is
refused with `a deck needs a name`. A build that fails frees the name it just wrote,
so the retry is not blocked by the directory the first attempt left.

**Replace every word and every number in it.** `qa` reports a phrase from each of the eight
slides as `placeholder`, and knows nothing of the rest: a slide half rewritten can keep a
made-up figure without a finding. The third and the eighth slide link to each other, so cut
both or neither; one alone is refused, as a `goto:` that names no slide.

`"Q4 Review"` and `q4-review` give the same deck — spaces, hyphens and underscores all
slug the same way, and a word keeps the case you typed past its first letter, so
`ML-pipeline` titles as *ML Pipeline*.

It never overwrites. A deck of that name already there is an error naming it, because
this is the one command that would destroy work by succeeding.

## `build` — spec to deck

```bash
bin/run build deck.deck.yaml
bin/run build deck.deck.yaml --theme templates/acme.theme.yaml --out out/deck/deck-v3.pptx
```

Compiles a `.deck.yaml` against a theme into a `.pptx` and three siblings.
`<deck>.manifest.json` records every shape's box, colours and font size — it is what
`qa` reads, so keep the pair together. `<deck>.content.md` is the same build rendered
as the deck's **words**: slide by slide, chrome as headings, tables as tables, speaker
notes as quotes. `<deck>.beats.md` is the same build rendered as its **reveal order** —
what arrives on click one, two, three, and which click fires which trigger. Read those
two; they are derived, so regenerate them rather than edit them.

| Flag | Effect |
|---|---|
| `--theme` / `-t` | Theme file. Default: resolved by the spec's `theme:` name against the theme directory. |
| `--out` / `-o` | Output path, overriding the spec's own `out:`. Must be a `.pptx`: a YAML path, and the spec being compiled above all, is refused rather than written over. A path that does not end in `.pptx`, a directory, and a path that runs through a file or through a link to nothing are refused before anything is written; the same holds for the spec's `out:`. Rebuilding over an existing deck is fine. |
| `--keep-layouts` | Keep the template's unused slide layouts and masters, and the media only they reach. Off by default. |

A brand template arrives with every layout its designer drew, and a built deck uses
one of them. The rest are dropped along with the media nothing else reaches — on a
real template that is most of the file, and one of those layouts is often a format
Keynote refuses to import. Pass `--keep-layouts` when you intend to hand-edit the
built deck in PowerPoint and want its other layouts available.

**One build names every refused slide.** When a slide's layout is refused — a `document`
card taller than its box, a `prose` block that needs more height, a `flow` plate too short,
a `card` word too wide — the build goes on to the next slide. At the end it prints every
refusal and exits `1`, writing no deck. One refusal prints as it always has; two or more
print as one list, each message unchanged under its slide number:

```
2 slides could not be laid out, so no deck was written:
  slide 2: slide 2 (component 'prose'): 6 paragraph(s) need 43.76in at this measure but the body rect is only 5.40in — split the slide or shorten the copy
  slide 3: slide 3 (component 'flow'): a flow needs at least 2 steps to be a sequence — a single step is the 'card' component
```

A refused slide stops at its first refusal: its later placements are not tried, because its
reveals and chrome act on what they drew. So a slide with two problems shows the second on
the next build. Any other failure stops the build at once, and prints alone: refusals found
on slides before it are not printed with it.

The spec format is [`docs/authoring.md`](authoring.md).

## `demo` — every capability in one deck

```bash
bin/run demo
bin/run demo --theme brand --out out/demo
```

Builds **every capability the library has** into one deck, against any theme you name:
every component, chrome treatment, chart kind, table variant, photograph case and
motion build.

| Flag | Effect |
|---|---|
| `--theme` / `-t` | Theme name, resolved against the theme directory. Default `base`. |
| `--out` / `-o` | Where the deck goes. Default `out/demo`. |

**It is generated, not written.** The catalogue is `EXERCISE` in
`src/deckwright/conform/` — the same slides `conform` drives against real
brand templates. Nothing here is a second copy: [`testing.md`](testing.md)
requires every new capability to land in that registry, and `tests/test_templates.py`
builds all of it against every brand template in `templates/`. So the demo grows with the
library, and a capability cannot go missing from it without the suite going red.

The deck pins nothing — no theme, no words, no placement per capability. Name a different
theme and the same catalogue renders through it.

Read the result with the `.content.md` written beside it rather than by opening every
slide. If capabilities fail against a brand theme, the build names every slide whose layout
was refused but stops at any other failure ([`build`](#build--spec-to-deck)); reach for
`conform`, which builds each alone and reports every failure rather than the first.

## `render` — deck to images

```bash
bin/run render out/deck/deck.pptx
bin/run render out/deck/deck.pptx --contact-sheet --dpi 140
```

Converts the deck to PDF with headless LibreOffice, then rasterizes each page with
`pdftoppm` into `<pptx-dir>/render/<deck>/slide-N.jpg` — a directory per deck, so a
version series beside it never overwrites these — zero-padded to the deck's own
length — `slide-07.jpg` in a 69-slide deck, `slide-007.jpg` in a 111-slide one, so a
glob wants `slide-*.jpg` rather than a fixed width. **This is how you look at a deck** —
the render is the ground truth, not the spec.

| Flag | Effect |
|---|---|
| `--outdir` / `-o` | Where images go. Default `<pptx-dir>/render/<deck>`. |
| `--dpi` | Rasterization DPI. Default 110, or `$DECKWRIGHT_RENDER_DPI`. |
| `--contact-sheet` | Also write `contact_sheet.png`, the whole deck as one grid, each slide numbered in a strip above it so the number covers nothing on the slide. |
| `--cols` | Columns in that grid. Default 4. |

A hidden slide is rendered in its place, so page N is always slide N: LibreOffice leaves one
out of its PDF unless asked, and `render` asks only when the deck holds one, converting every
other deck exactly as before.

Stale `slide-<n>.<image>` files a previous render wrote are removed first, so a shorter
deck never leaves orphans from a longer one behind — anything else in the directory,
including `contact_sheet.png` and `qa.md`, is left alone. Each run gets its own
LibreOffice profile, so concurrent renders do not silently no-op against a shared lock.

A deck that is not at the path given, and an output directory that is a file or lies under
one, are refused before anything is created or removed: the last render in that directory
stays as it was.

**The render sets the deck's own typefaces.** Before converting, `render` reads every face
the deck names — its theme's font scheme, and the runs, bullets and charts on its masters,
layouts and slides — and links each installed font family with exactly that name into the
LibreOffice profile, every style file of it, as `fc-list` lists them. A LibreOffice that
cannot reach the system's fonts on its own, as on macOS, then sets Helvetica as Helvetica
rather than a substitute. When the deck carries Chinese, Japanese or Korean text, the font
`fc-match` picks for each of those languages is linked too, so that text is drawn instead of
left blank. A face with no installed family of that name is never swapped for a lookalike:
it renders as LibreOffice's own fallback, and `qa` reports it `font-substituted`. Without
fontconfig nothing is linked and the render runs as before.

Each render also writes `.build/render.json` in its output directory: the deck's SHA-256,
the DPI and image format, and a digest of the PDF and every page image. `qa` reads it to
reuse the render rather than convert the deck again.

## `qa` — check a built deck

```bash
bin/run qa out/deck/deck.pptx
bin/run qa out/deck/deck.pptx --fail-on warn --no-render
```

Checks geometry, typography, contrast and overflow against the build manifest, prints
one line per finding, and writes `qa.md` / `qa.json`.

| Flag | Effect |
|---|---|
| `--manifest` / `-m` | Default `<deck>.manifest.json`. |
| `--theme` / `-t` | Default: the theme recorded in the manifest. |
| `--no-render` | Skip the render-based overflow and contrast checks — much faster, much weaker. |
| `--fail-on` | Exit 1 at this severity or worse: `error`, `warn` or `info`. |
| `--outdir` / `-o` | Where `qa.md` / `qa.json` go. Default `<deck-dir>/render/<deck>`. |

**`qa` reuses a matching render.** When its output directory already holds a render of the
deck's exact bytes — left by `render` or an earlier `qa`, at the configured DPI or finer, with
the PDF and every page image unchanged since — `qa` checks those instead of converting the
deck again. `render` and `qa` default to the same directory, so `render` then `qa` converts
once. Any edit to the deck, or a page image that is gone or changed, makes `qa` render
afresh. The log's `qa_rendered` event says which happened (`reused=True` or `False`).

With no LibreOffice on the machine the command fails rather than quietly checking less,
and says to re-run it with `--no-render` — bounds, placement, reserved regions, type
sizes and contrast need no external tool.

Without `--fail-on` the command reports and exits 0, so it is safe in a loop; with it, it
is a gate. What the checks do and do not catch is [`docs/qa.md`](qa.md) — read the
"cannot catch" section before trusting a clean run.

## `diff` — what a hand-edit changed

```bash
bin/run diff "out/my-deck/My Deck v3.pptx"
bin/run diff "out/my-deck/My Deck v3.pptx" --out out/my-deck
```

```
Deck v3.pptx was edited after its build from authoring/deck/deck.deck.yaml
  slide 1  moved    s1.chrome.title  0.8,0.375 11.733×1.05in → 1.55,0.375 11.733×1.05in
  slide 1  retyped  s1.chrome.title  'Smoke Test' → 'Smoke Test, revised'
  slide 1  restyled s1.p1.card#2     size 18/13.5pt → 40/13.5pt; colour 1A1D21 → FF0000
  slide 1  relabelled s1.p1.image#1  alt none → 'The harbour at dawn'
  slide 1  added    TextBox 3        not in the build — added by hand, so no placement made it
  slide 1  gone     s1.bg#1          the build drew this and the deck no longer has it
```

Editing a delivered deck in PowerPoint is a sanctioned workflow here — rebuilding
throws the edit away. This is how you see **what** was edited, so it can go back into
the spec rather than living only in the binary.

| Flag | Effect |
|---|---|
| `--manifest` / `-m` | Default `<deck>.manifest.json`, else the manifest beside the deck that records the deck's build id. |
| `--out` / `-o` | Also write `readback.md` in this directory. |

The first line says what the manifest's file hash settled: the deck is the one that was
built, and there is nothing to carry back; or it was edited, and the changes follow. A
manifest that records no file hash — one from an older build — cannot settle it, so the
first line says so and the changes follow anyway, ending `no shape differs from the build`
where there are none. A manifest that records no slides is refused: there is nothing to
read the deck back against, so build the spec again and pass the manifest it writes with
`--manifest`.

It works because shapes are named for the spec node that drew them and PowerPoint
keeps a shape name through an edit — see
[what the manifest records](qa.md#what-the-manifest-records). Matching runs from the
deck's side, since one shape can answer for several records: chrome's stacked lines
are paragraphs in a single frame.

LibreOffice renames a slide's title frame when it saves a deck, empties a movie's name, and
keeps the other names. `diff`, `extract` and `qa` know the frame again in a deck that was saved
there and not edited, except that a slide of a title and movies, with nothing else on it but
morph shapes, may be read as another slide of the same title that holds those movies too. In one
that was edited as well they go by what the slide still holds, such as the numbers in its other
shapes' names or the title's own words, so a title can be reported as added, or its slide as gone.

`diff` and `extract` know a movie again too, by its clip. A slide with no title, and nothing
but movies and morph shapes, is known by its clips and, where several slides of the build hold
them, by its morph shapes. Where those do not settle it either, the movie, or the slide, is
reported added and the build's own gone; a morph table LibreOffice saved taller is one such case.
Where a movie was copied on its own slide after the save, or one of several of the same clip
deleted, each one left is reported added and the build's gone, since nothing says which is which.

A built deck carries its build id, so a copy saved under another name in the same
directory is read against the right manifest with no flag.

A slide is the build slide whose number its shapes' names carry (`s3.…`, inside groups
included). A slide of morph placements (`m.<name>.…`), which carry no number, is the build
slide it draws exactly: the same names, places and words. An empty slide is known by its
transition and speaker notes. Slides keep their build order wherever the deck allows, so:

- a deleted slide is one `slide-gone` line, and every slide after it still matches its own
  records;
- a slide out of build order is `slide-moved`, naming as few slides as explain the order the
  deck is now in; of two swapped slides, either may be named;
- a slide edited where it sits (shapes moved, retyped, restyled or pasted onto it, its
  transition changed) is still that slide, and each change is reported on it. A pasted shape
  reads as `added`, naming the slide the build drew it on;
- a slide hidden by hand since the build is `slide-hidden`, and one the build hid and the deck
  now shows is `slide-shown`;
- a slide that answers to no build slide is `slide-added`, and the line says why: no
  build-named shape on it, a copy of a slide the deck still has, shapes named for more than
  one slide with none of them left to answer to, or morph shapes matching no slide of the
  build.

Some edits leave nothing that says which slide is which, and `diff` reports one reading that
fits the deck:

- a morph slide both edited and moved out of order may read as added where it sits and gone
  where it was built;
- an empty slide whose transition or notes changed may read as added and gone, or as another
  empty slide it now matches;
- slides alike in drawing, transition and notes are interchangeable, so a copy of one may be
  reported under either number;
- a copy put where a deleted slide drawn exactly like it was may read as that slide, retimed
  if its transition differs;
- a blank slide put where a deleted slide was may read as that slide with its shapes gone;
- a slide holding more shapes pasted from a deleted slide than its own may read as that
  slide.

Two edits read as more than they are:

- a shape pasted onto an empty slide reads as a copy of the slide it came from, added there,
  and the empty slide as gone;
- of two morph slides drawn alike on different transitions, if one is edited and the other
  given the first's transition, the edited one reads as added, the other as the first moved,
  and the other's own slide as gone.

A manifest older than the recorded transition cannot disagree with a slide's transition.

A shape PowerPoint stores inside `mc:AlternateContent` — an equation, a 3D model — is
read from its fallback, the branch a reader of none of the extension namespaces takes. A
shape grouped by hand still answers to its record, and a group moved by hand reports each
shape in it as `moved`, in slide inches; the group itself is not a change unless it holds
nothing, or nests deeper than eight groups. A placeholder the layout put on the slide and
nobody filled — no words, and no fill, outline or shape style of its own that paints it — is
not a change either.

`retyped` is a shape whose words differ from the words the build recorded for it; a shape
emptied of every word is `retyped` to `''`. A slide's number is never `retyped`: it is a field whose words
are whatever the application last computed, and LibreOffice saves it as `<number>`. `retimed` is a slide whose build no longer
spends the clicks, reveals the shapes, listens on the triggers or starts the movies the manifest
records, or whose transition changed kind. `restyled` compares a shape's runs as sets: a point size the
build never set, or the recorded ink gone from every run. `relabelled` is the decorative
mark set or cleared, or alternative text changed.

**What it cannot see:** a typeface, a fill, the file behind a picture or a movie, whether a movie
repeats, one run recoloured while the rest keep the recorded ink, a table cell's words — cells were never shapes,
so they carry no name and their frame holds no words of its own — or words typed into a shape the
build left without any. A deck whose bytes changed with no shape difference says so rather than
reporting nothing.

## `inspect` — inventory a deck's shapes

```bash
bin/run inspect "out/my-deck/My Deck v3.pptx"
```

```
deck.pptx: 36 slide(s)
slide 1 (Blank)
  id=2    0.00,0.00 13.33×7.50     's1.bg#1'
  id=3    0.80,0.38 11.73×1.05     's1.chrome'
```

Every slide's shapes with ids, names and inch boxes. This is the tool for **surgical
hand-edits to a delivered deck**: it works on any `.pptx`, needs no manifest, and the
shape ids it prints are what a python-pptx patch script targets.

A deck deckwright built names each shape for the spec node that drew it — `s1.chrome`,
`s3.hero.card#1` — so the name says what to edit and where it came from. On a deck
from anywhere else the names are whatever PowerPoint assigned (`Rectangle 1`).
Names are the stable handle; ids restart on every slide. See
[what the manifest records](qa.md#what-the-manifest-records). A shape stored inside
`mc:AlternateContent` is listed once, from its fallback.

Reach for it when an edit has to be made in the file itself:
[Hand-editing a delivered deck](pptx-deck-building.md#hand-editing-a-delivered-deck--carry-the-edits-back)
says when that is.

A file that will not open as a `.pptx` — corrupt, truncated, or another Office app's
format under a renamed extension — is refused with a message naming the path, not a
traceback.

## `extract` — a draft spec out of any deck

```bash
bin/run extract "decks/Board Update.pptx"
bin/run extract "decks/Board Update.pptx" --as md
```

```
90 slide(s) -> decks/Board Update.deck.yaml
12 picture(s) -> decks/Board Update.media
41 shape(s) could not be converted — each is named in Board Update.deck.yaml
```

Reads every slide in reading order and writes it as a draft `.deck.yaml` that builds, or
as a Markdown transcript. Shapes that overlap vertically are one row and are read left to
right, so a row of four cards comes back in the order a reader sees it rather than in the
order of their top edges. This is the way in for a deck that came from somewhere else — a
client's file, last quarter's version, a deck someone sent you — and the way back into a
deck deckwright built whose spec is gone.

| Flag | Effect |
|---|---|
| `--out` / `-o` | Where to write. Default: beside the deck, as `<deck>.deck.yaml` or `<deck>.md`. |
| `--as` | `yaml` for a draft spec, `md` for a transcript. Default `yaml`; any other value is refused. |
| `--theme` / `-t` | Theme the draft names, and the grid it is drafted against. Default `base`. |
| `--force` | Overwrite an existing file at that path, and replace the draft's media folder. Without it, either one already existing is refused. |

A draft is written once. The second `extract` of a deck — the client sent a new version,
the file grew three slides — finds the spec you have been editing at the destination and
refuses rather than replacing it; `--force` is how you say the edits are expendable. The
refusal comes before the deck is read, as does an `--as` that is neither `yaml` nor `md`.
The media folder is checked before anything is written, so its refusal leaves the draft
unwritten too. `--force` replaces a folder there, with everything in it, and refuses a file
or a link at that path.

**The media folder** is `<draft>.media` beside the draft — `Board Update.media` for
`Board Update.deck.yaml` — holding each picture the draft places, named for its slide:
`slide4-2.png` for slide 4's second picture, `slide4-hero.png` for a deckwright placement
with the id `hero`. The draft's `src:` points into it, so the draft builds where it was
written. A picture the slide has no room for is written there too, and named in the
draft. A movie is two files, its clip and its poster: `slide4-hero.mp4` and
`slide4-hero.poster.png`. A transcript writes no files; each picture is a line,
`*picture: <its alt text>*`, and each movie `*video: <its alt text>*` — or, for one that
carries none, `*video, with no alt text*`.

### A deck deckwright built

Every shape `build` draws is named for the placement that drew it (`s3.q.card#2`), so a
deck deckwright built comes back as its placements, not only its words.

| Placement | Comes back as |
|---|---|
| `card` | its heading, its body, its icon with that icon's `alt:` or `decorative:`, its `ghost:` and its `pair:` |
| `bullets` | its heading, its items and `columns:` |
| `prose` | its paragraphs and `cite:`; its `rung:` with the spec it was built from beside it (below), otherwise at body size |
| `table` | its rows, the first as its `header:` where every word in it is bold and there is a row under it; its `widths:` when the columns are not an even split; its `align:`, `valign:` and `rules:` as its cells draw them, each left out at its default; its `head_pair:`, `body_pair:`, `color:` and `weight:` (below) |
| `chart` | its kind and data, read from the values the chart caches; its `alt:` or `decorative:` |
| `image` | its picture, in the media folder; its `alt:` or `decorative:`; its `over:` lines, each on the rung its size matches; a line break typed in a plain one can come back as a space. `scrim: {glow: true}` where a build gave them a glow or noted that they needed none, and `lettering: display` where they have its spacing (more below); a sheet is left out, and named in a comment |
| `video` | its clip and its poster, in the media folder; its `alt:` or `decorative:`; `play: auto` where it starts with its slide, `loop: true` where it repeats without end |
| `icon` | the glyph it draws, by name, with its `ink:`, `size:`, `opacity:` and alt text |
| `rule`, `panel` | themselves, a rule's orientation and a panel's `pair:` included |
| `connector` | with the spec it was built from beside it, itself, with no `at:` unless it bleeds; otherwise nothing but a `# not converted:` comment. Left out, and named with the end it lost, where a placement its `from:` or `to:` names was not read back |
| any other | with the spec it was built from beside it, itself (below); otherwise bullets of its words — or, holding only a picture like a `document:` does, an `image:` of it — with a comment saying so |

Each but a `connector` is placed at `at: {box: …}`, in percent of the canvas, whatever its spec
said: a placement that hung `below:` another comes back where it was drawn, and no longer
follows it. The box is the rectangle the
build's manifest recorded, when that manifest is beside the deck — or, for a copy saved
under another name, any manifest beside it recording the same build id — and otherwise the
rectangle its shapes cover, rounded outward so words drawn tight in it still fit. A
manifest that cannot be read, is not a JSON object, numbers a slide with anything but a
whole number from 1, numbers two slides alike, or records no usable canvas size is not used, and the deck is read from
the file alone. An
author's `id:` and a `morph:` name come back, as do a slide's `animate:`, its
`transition: morph` and its `lang:`, read off the runs on the slide and not its notes. The deck's
`room:` comes back from the manifest, and each line's rung is named by its size there. The deck's
`lang:` is the one most slides' runs carry, CJK runs aside. Where one slide's words state no language the
deck states none either. A slide states its own where it differs from the deck's: its CJK runs'
language first, since it has one `lang:` to state. Its other runs then take the deck's, and
state no language where the deck states none. A slide whose other runs carry
several languages states none of them and takes the deck's. A placement
comes back with `bleed: true` when the manifest records it, or when its box runs off the slide. With the manifest found, so do the deck's `sections:`, each slide's
`section:` and its `chrome:` preset; the file holds none of them, so without it the draft
invents no sections and writes a preset slide's lines as the boxes they sit in. A placement drawn as `p2` keeps that name after `p1` is deleted by
hand, so a rebuild names its shapes as before. A `pair:` comes back when the plate's fill
is one the drafted theme declares (below); `surface`, the default, stays unwritten.

What the manifest and the kept spec (below) say about a slide reaches it by the number in
its shapes' names, inside groups included, not by where it sits, so a slide moved by hand,
and every slide after a deleted one, keeps its own boxes, section, preset and fields. A slide
holding only morph placements and no title carries no number: it is taken where it sits only
while its morph shapes hold the words the build drew there, where it drew them, and an empty
slide only where the build left one empty. A slide added by hand, the later of two copies of
one slide, and one holding shapes named for two slides take nothing from the manifest or the
kept spec and are read from the file alone.

**With the spec it was built from.** Every build keeps its spec at
`.build/<deck>.deck.yaml` beside the deck, and `extract` reads it for what the file does not
show. It is used only when the deck carries the build id its manifest records, the kept spec
still hashes to the manifest's `spec_hash`, it names no `extends:` module (reading a deck
never runs one), and it still parses; otherwise the deck is read from the file alone, as
above. A deck mailed or moved away from its build directory has no kept spec beside it.

A placement whose shapes are still the ones the build drew, holding the same words, takes
its component and most of its fields from the spec, so a `stats:` comes back as `stats:` and an image
keeps its `crop:`, `focus:` and `scrim:`. So do its `align:` and `anchor:`, a `bleed:` the manifest
does not record, and a morph placement's `id:`, which its shapes are not named by. Its words
come back as the spec wrote them, a header cell spanning two columns and a table's `total:`
included, since the file holds the same ones. Everything else the file states comes from the
file and wins: `id:`, `morph:`, `reveals:` and `animate: none`, every other field the table
above reads back, a card's or panel's `pair:`, a table's colours, an icon's `ink:`, and a
figure's `alt:` or `decorative:`. A picture toned by `tone:` comes back as the toned copy
the file holds, with no `tone:`. An `image` whose `over:` lines were edited keeps its `scrim:` where
its flat sheet is still there, where it asks for a `glow:`, and where it is `false`; where the sheet
fades or was deleted, only the `pair:` it names. It keeps its `lettering: display`. The box
comes from the manifest or the shapes, as above. A
placement with a word or a table cell changed, or a shape deleted, is read from the file
alone. A `prose` is read from the file once a paragraph of it is split in two or joined to
the next as well; edited in any of these ways it keeps its `rung:`, `align:`, `anchor:` and
`bleed:`. A morph placement keeps its `id:` however it was edited.
A field naming a file beside the spec is not taken: a `document:` stays the picture of it,
and a card's picture icon is left out. A `video:` takes its clip and its poster from the
deck. A comment on each slide names the placements drafted this way.

A field the file shows but `extract` cannot read comes back as the spec wrote it, even when
it was changed by hand: a picture's crop or mask; the colour of a plate other than a card's
or a panel's; a table's `density:` and `banding:`, and the alignment of a column holding no
words (without the spec, the placement's); the size of a `prose` line with a `rung:`; and a
placement's `align:` and `anchor:`.

A `reveals:` comes back where a spec can state it: the whole placement revealed, by one
trigger that is itself drafted, in no ring. A trigger added in PowerPoint can say more —
reveal only a card's words, reveal a card from a second shape, or reveal each of two
cards from the other — and each of those is left out with a comment naming it, so the
draft still builds.

**A placement moved by hand is drafted where it sits now**, with every field its spec gave it. It
counts as moved when all its shapes went the same way, by more than `diff`'s 0.01in; a box that only
fitted itself to retyped words does not. `extract` tries the slide in a build with its moves, and
where the build refuses it none of them is kept. A build refuses placements that overlap or that
reach into a region the theme reserves, a rule moved onto a plate of its own colour, and words that
no longer fit, wherever on the slide they are. Nor is a move kept that has the build lay a plate
behind the title, the kicker or the subtitle over part of a placement. A comment says which it was:

| Comment | What was drafted |
|---|---|
| `s3.p2.card: moved by hand; drafted where it sits now` | The new place, at the size the build gave it. `bleed: true` where it now runs off the slide. |
| `s3.p2.card: moved by hand to x 23%, y 41%, where it overlaps s3.p4.card; drafted where the build put it` | The old place. The comment gives the new one, and why the build would refuse the slide. |
| `s3.p2.rule: moved by hand to x 56%, y 44%, where the build refuses the slide: slide 3 (component 'rule'): color 'accent-1' is…; drafted where the build put it` | The old place. After "refuses the slide" is the build's own message, which can be about another placement on it. |
| `s3.p2.callouts: moved by hand to x 34%, y 25%, where chrome 'title' needed a plate of the slide's paper, which covers part of s3.p2.callouts (callouts); drafted where the build put it` | The old place. The build would have hidden part of the placement. |
| `s3.p2.card: its shapes were moved apart; drafted where the build put it` | The old place: one shape of several went its own way, such as an icon dragged out of its card. |
| `s3.p1.grid: moved by hand to x 23%, y 41%, where s3.p1.grid was moved sideways, and a grid is drawn at the theme's own columns; drafted where the build put it` | The old place, whole. One moved only up or down is kept where it is. |
| `s3.p5.connector: its ends were moved apart; drafted where the build put it` | The old line: one end of it was dragged, or it was moved off the card it is drawn to. |
| `s3.p2.image: resized by hand; drafted at the size the build gave it` | The old size. An icon's new `size:` is kept. A text box's is lost without a comment, since a box fits itself to its words. |

A line between two points of the slide is a placement like any other here, and both its points go
as far as it did. A line between two cards follows a card that was moved, and one moved itself goes
back, with no comment. Between a point and a card, it counts as moved when its card went with it.

Without the manifest there is nothing to compare with, and each placement is drafted where its
shapes are. A deck set to another slide size than it was built at is not compared either: the
draft's header gives both sizes, and each placement is drafted where the build put it, as a share
of the slide.

**A `prose` edited by hand is drafted as deep as its paragraphs need**, where the box the build gave
it is shallower. Retyped, split in two or joined, it keeps its width and the edge its `anchor:`
holds; `middle` grows both ways. A slide's deepened boxes are judged after its moves, by the same
test, and are kept or left together. No box is made shallower, and one nobody edited is left
alone, as is every one where the spec the build kept is not beside the deck. Another component's
box keeps its depth, so a card retyped past its plate is refused at the next build. A comment says
which it was:

| Comment | What was drafted |
|---|---|
| `s4.p2.prose: made 0.26in deeper to hold its paragraphs` | The deeper box. |
| `s4.p2.prose: its paragraphs need 0.64in and its box is 0.38in deep; made that deep, it overlaps s4.p3.image; drafted at the depth the build gave it` | The build's box, which the next build refuses until you make room or use fewer words. |
| `s4.p2.prose: its depth was not measured: slide 4 (component 'prose'): 'rung' 'quote' is not a type rung this theme has…; drafted at the depth the build gave it` | The build's box. The draft's theme is not the deck's: name the deck's with `--theme`. |

**An arrow needs both its ends.** One whose `from:` or `to:` names a card that was deleted, or
one copied in PowerPoint so that two cards share a name, is left out, and so is an arrow drawn
from that one. A comment names each: `# s4.p7.connector: its end 'review' was not read back as a
placement; not drafted`. What it revealed on a click is on the slide from the start.

**A line keeps its `*emphasis*` until somebody retypes it.** A line whose words are the ones the
build drew is drafted as the manifest beside the deck says it was typed, asterisks and all. A line
retyped by hand is drafted as its words, since the file holds only a colour and a weight, and so is
every line where no manifest is found. Asterisks somebody typed into the deck come back with a
backslash before them, so the draft shows them too.

**An icon is read by its drawing.** A glyph's name is not in the file, but its outline is:
deckwright writes every glyph's path on one fixed grid, so it is the same at any size and
colour, and PowerPoint keeps it. An outline that matches a glyph — from the drafting theme's
own icons, `DECKWRIGHT_ICON_DIR`, or the shipped set — comes back by name, the first of any
aliases that draw alike; `ink:` comes back when the fill is a role of the drafting theme. An
outline that matches nothing is named with its alt text, as before.

A glyph is read as a ghost when it is both see-through and marked decorative, as the build
draws one. An icon only made see-through by hand is read as a solid icon.

**A card's or panel's `pair:` is named by its plate's fill**, and an icon's `ink:` by its own, in a
fixed colour or one of the theme's. The words' colour only chooses between pairs that share a fill,
so a plate filled by hand comes back in its new pair whatever its words were left in. The colour is
read under its opacity: a ghost keeps its `ink:`, and a plate made see-through by hand comes back
opaque. A fill the theme has no name for is left out and named in a comment on the slide,
`# s4.p1.card: its plate was filled D9E2F3; name a pair` or
`# s4.p2.icon: it was filled D9E2F3; name an ink`. The comment is written when the draft names the
theme that built the deck, or when no manifest says which theme did. A gradient or picture fill is
not read, and nothing says so.

**A table's colours come back by name.** `head_pair:` is the pair the header's cells are most
often filled in. `body_pair:` is the same for the body, read off its first, third, fifth… rows,
which a build leaves out of its `banding:`. The fill names the pair, and the words' colour only chooses between pairs
that share a fill. A cell the kept spec gives a `pair:` of its own is not counted. `color:` is the
role the rules are drawn in, and `weight:` their width as a multiple of the theme's line weight, to
two places; where the table draws no rule, neither is read. A field
is left out where the build draws the same with nothing written, where the theme has no name for
the colour, and where a build would refuse it. All four are read only against the theme that
built the deck, or where no manifest says which did; a draft against another theme has them as
the kept spec wrote them, and none without one.

A table filled by hand comes back the same way, in a fixed colour or one of the theme's own, its
words in the pair's colour whatever they were left in. A fill the theme has no pair for is left out
and named in a comment on the slide:
`# s4.p1.table: its body was filled D9E2F3; name a body_pair`. A see-through or gradient fill is not
read, and nothing says so.

**Moved chrome comes back.** A chrome line drawn in a frame of its own, away from where the
drafting theme would stack it or on another rung, alignment or anchor, drafts as that slide's
`chrome:` block, each key only where it differs from the default. A deck built with another
theme than the one drafted against stacks its lines elsewhere, so then no slide's chrome is
drafted, and one comment at the top says so.

**A kicker's colour comes back where a build would not give it that colour by itself.** One in
another colour than [the emphasis colour](authoring.md#a-kickers-colour) of its slide is drafted with
`chrome: {kicker: {ink: …}}`, naming the first of the drafting theme's roles in that colour: a kicker kept
plain, one recoloured by hand, and every kicker of a deck built before v0.20.0. It is left out, and
the colour named in a comment, where the theme has no role in it, where the kicker lies over
another shape or is too close to its background, since a build refuses an ink that does not read, and
on a slide drafted as `chrome: side` or `chrome: statement`, which has no place for one:
`# kicker: it was set in 1A1D21; 'chrome: side' has no place for an ink`.

Much of what the file does not hold is said in a comment on the slide: a component whose
fields are not in it (`# s8.p1.stats: drafted as bullets: …`), and a line over an image set at a
size no rung of the drafting theme has. Read from the file alone, an image loses its sheet, and a
comment says whether the next build solves one afresh or you write it again. Lines that asked for a glow and needed none are known by a note in the file, which LibreOffice
drops when it saves. A glow added by hand to plain lines is left out. Lines in
display lettering are known by the space above a smaller line and the close rows of a big one, so a
single line under 40 pt comes back plain; with no sheet and no glow under them they are drafted with
`scrim: {glow: true}` as well, so that a build does not lay one. Where a build would give
the lines another colour than the file has, and theirs is the drafting theme's `page` or `inverse` ink,
the draft's `scrim:` names that `pair:`.
Anything added to such a slide by hand (words, a table, a card, a chart, a picture,
a movie) is named under the "did not fit" comment rather than banded, since a band could
overlap the placements. A placement grouped by hand is still read back, and with no manifest
beside the copy its box is where the group draws it. One pasted in PowerPoint keeps its
original's name, so that name now covers two placements; both are read as any other deck's
shapes are.

### A deck from anywhere else

Kickers, titles, subtitles, body text, tables and speaker notes convert, and a hyperlinked
run comes back as `[words](address)`. Words that would read as a link or as `*emphasis*` and are
not come back escaped, `\*so\*`. A slide the show skips comes back with `hide: true`,
in any deck. A deck whose slides carry the build's number frame drafts with `numbers: true`,
and the number itself is not drafted as text. So do four kinds of figure.

- **A chart** comes back as a `chart:` block: its kind and its data, read from the values
  the chart caches, and its `alt:` or `decorative:`. An XY or bubble chart, one with an empty value or two series of one
  name, and one whose cache does not cover its categories are named with the reason
  instead.
- **A card** is a filled shape holding one or two paragraphs, or text boxes holding them
  that lie on exactly one filled shape — one box, or a heading box and a body box read top
  to bottom. Two lines are a heading and a body; one line is a heading when bold, and body
  copy when not. Boxes on one plate holding more than two lines between them stay words. A filled shape covering 40% of the slide or
  more is a panel the slide's words sit on, not a card.
- **A picture** comes back as an `image:` with its alt text, or `decorative: true` when
  Office marks it decorative, and its file goes in the media folder — a photo filling a
  layout's picture placeholder included. A picture covering the whole slide, and one the
  deck links rather than embeds, are named instead. Words come first: three
  layouts are tried — everything down one column, the words without the pictures, and the
  words in the left half with the pictures down the right — and the one losing fewest words
  wins, then the one placing most pictures. A picture that does not fit is named in the
  draft, its file still written; so is a movie, with its `play:` and `loop:`.
- **A movie** comes back as a `video:`, its clip and its poster frame in the media folder,
  and is laid out as a picture is; one covering the whole slide comes back too. One the
  `video` component would refuse is named with the reason instead: a movie the deck links
  rather than embeds, a clip that is not `.mp4` or `.mov`, is empty or is over
  `DECKWRIGHT_MAX_VIDEO_MB`, or a poster that is not a PNG or JPEG. A movie whose
  description is only its own name (`Harbour - 2041`) is read, from the file alone, as having no
  alt text. One the file starts as its slide arrives has `play: auto`, and one it repeats without end
  `loop: true`.

A movie's crop is not read back, nor is any other way the file plays, pauses or stops it, but
for a click on the movie that only pauses it; a comment on the slide says so. A start is said
to be left out the same way where a build would refuse it: on a clip that states no length, or
a movie that a click brings in. Its other settings, such as trimming, volume and full screen,
are not read back either, and get no comment.

A table deckwright did not build comes back with its first row as its header, bold or not, and
with none of its colours. One of a single row — a label band, a one-row layout table — comes
back as bullets, since it has no body rows to put under a header. A slide painted in one of the
theme's own pair colours comes back with that `background:`. Size, position and every treatment
do not convert: each slide comes back as chrome plus placements banded in the content
band. Every shape that held something and did not convert — a connector, a line, SmartArt,
an unlabelled band or arrow — is named in a `# not converted:` comment on the slide it came
from. Repeats collapse into one line, so twenty-nine freeform icons read as
`# not converted: 29 × freeform`; the count the command prints is one per shape, and so is
larger than the number of comment lines. A dropped shape carrying alternative text also
gets `# alt text on freeform 'Logo': <its alt text>`, or `*alt text on …*` in a transcript,
so what it showed survives; alt text that is only a file name is left out, and so is a
picture's.

A group is walked rather than named: its children convert as though each sat on the slide,
ordered among themselves and taking the group's place in the reading order. A child is
measured where its groups draw it — moved, scaled, flipped and turned, a turned child's box
being the upright rectangle around it — so a card's text box on the slide lies on a plate
inside a moved group. Eight levels of nesting
are walked; a group nested deeper than that is named whole in a
`# not converted:` comment instead.

A shape PowerPoint stores inside `mc:AlternateContent` — an equation, a 3D model, ink — is
read from its fallback, as `inspect` and `diff` read it. Its words convert like any other
shape's, and a fallback picture comes back as a picture.

Three things can put a line in the chrome rather than the bullets, in this order.

- A title, centre-title or subtitle placeholder `build` did not name.
- A shape named `s<n>.chrome.title`, `s<n>.chrome.kicker` or `s<n>.chrome.subtitle` —
  the names `build` writes — so a deck deckwright built comes back with the chrome it was
  authored with. One frame named `s<n>.chrome` carries stacked lines: three are read by
  position, since that is the order the compiler stacks them in, and two are ambiguous — the
  larger line is the title and the other is named for the side of it it sits on.
- Failing both, the slide's first block, when it is a single line, is set larger than
  every other block on the slide, and runs at least 1.4× the slide's median type size.
  Anything looser leaves it a bullet.

A background is named only when its colour is one the named theme declares. Drafting a
deck against a theme other than the one it was built on will not match, and the draft says
so — `# this slide was painted 12161B; name a background pair` — leaving the choice of
pair to you.

The bullet marker `build` writes into a `bullets` component is taken off again, so a deck
can be extracted and rebuilt any number of times without the dot accreting. A leading dot
in a deck deckwright did not build is left alone; there it is a character the author typed.

A placeholder `build` did not name outranks a shape name, each field is claimed once, and a
losing claim keeps its place in the reading order as bullets. The size test reads only runs
carrying a size of their own, so a deck that leaves every size to its layout gets no title
from it.

Two things are passed over without a comment, because neither held anything: a layout
placeholder nobody typed into, and an empty text box. A shape painting the whole canvas in
a flat colour is passed over too — it is the slide's background, and comes back as one.
The words inside a SmartArt graphic are named without being recovered, and so are a
chart's title and axis titles: its categories and series come back in its `chart:` block,
its own labels do not.

What builds out of a stranger's draft is one rectangle repeated for the length of the
file. [`docs/treatments.md`](treatments.md) is what fixes that — read it and give each
slide the shape its content earns before the deck goes anywhere. The draft's header says
the same thing at the top of the file.

The draft names `--theme` and is drafted against it: a placement's `rows:` spans that
theme's own grid, so a theme declaring `scale: {rows: 6}` gets six-row spans. Each
table and card placement is given the height it will ask for at build, so its band is
sized by its contents; a chart, a picture or a movie takes half the grid, and every other placement
a fixed two rows. A name that resolves to no theme file and no packaged theme fails here,
before anything is written, rather than later at `build`.

A slide holding more than the grid can band still yields a spec that builds. Its blocks
and cards run together into one list, a long list takes a second or third column
(`columns:` in the draft) — whichever holds the most lines, each measured wrapped to its
column the way `build` measures it — and anything still left over is written in as comment
lines under `# more than one slide holds — these did not fit, and are yours to place:`: a
table's rows, a chart with its numbers, a picture or a movie with its file and alt text.

The transcript carries what the draft does: each placement's and card's words as a list,
each picture or movie as its alt text, a chart's or an icon's alt text on a line of its own
(`*alt text on chart: <its alt text>*`, `*alt text on icon <its glyph>: <its alt text>*`; the icon
on a card has none), and a table or a chart's data as a table. A table is
printed as the file holds it, its first row where markdown wants a header, whether or not the
table has one; a spanned cell's words are printed once, in the first cell it covers.

It invents no `sections:` — a `.pptx` cannot say where its sections were, and a guessed
one would make every slide's `section:` a lie. `out:` defaults to
`out/<slug>/<title> v1.pptx` — the same slug `new` uses, so one deck name gives one
output directory whichever command wrote the spec. The draft compiles before it is
touched; a slide that yielded no words at all becomes a titled placeholder rather than a
hole.

## `conform` — onboard a brand template

```bash
bin/run conform templates/brand.pptx --adopt brand
```

Derives a theme from the template, drives every capability through it one slide at a
time, and reports what it carries. Exits non-zero if any exercise failed. Full doc:
[`docs/conform.md`](conform.md).

| Flag | Effect |
|---|---|
| `--out` / `-o` | Output root. Default `out/conform/`. |
| `--adopt` | Keep the derived theme as `templates/<NAME>.theme.yaml`, beside the template it binds. The template must already be in `templates/` — nothing is copied. Refuses a name already bound to another template that is also there. |
| `--force` | With `--adopt`, replace an existing theme of that name. |

`out/` is disposable by design, so a theme left there is a theme you will lose. `--adopt`
is what moves it somewhere durable: after it, `templates/<NAME>.theme.yaml` is the file to
read and edit, and any deck can name it as `theme: <NAME>`.

## `shot` — screenshot an HTML file

```bash
bin/run shot card.html --width 900
```

Renders an HTML file to a PNG with headless Chrome, cropped to content. This is the same
path the `panel` and `document` components use internally; the command exposes it for
building and eyeballing a card's HTML before wiring it into a deck.

| Flag | Effect |
|---|---|
| `--out` / `-o` | Output `.png`. Default: alongside the `.html`. |
| `--width` / `-w` | Layout width in CSS px. Default 1000. |
| `--scale` | Device scale factor. Default 2, or `$DECKWRIGHT_SHOT_SCALE`. |

See [`docs/panels.md`](panels.md) for the CSS-variable contract these cards are themed
through, and the canvas ceiling that clips a too-tall one.

## `sample` — a template to onboard against

```bash
bin/run sample
bin/run conform templates/sample.pptx --adopt sample
```

Writes a small brand template deckwright owns outright, so the `conform` walkthrough runs
with nothing to hunt for. It lands in the theme directory — `templates/` unless
`DECKWRIGHT_THEME_DIR` says otherwise — because `--adopt` reads a template where it lives
and refuses one anywhere else. Pass a path to override; if that path is outside the
theme directory, the printed next step tells you to move it there first.

| Flag | Effect |
|---|---|
| `--force` | Replace an existing file at that path. Without it, an existing file is an error — you may have put your own there. |

It carries a real colour scheme (six accents, none of them Microsoft's, so a derived
theme binds all six and a hued `dk2` becomes `inverse`), a font scheme in a face
deckwright can measure, and slides whose runs use it — because `conform` takes the face
from a template's own slides, so an unmeasured face here would reach every deck built
from the adopted theme.

**It is a pipeline fixture, not brand-variance evidence.** It is shaped like what the
compiler already handles, so a clean `conform` against it proves the pipeline runs —
never that deckwright copes with a template nobody designed against. That question is
only answered by real brand templates in `templates/`, and the sample is stamped in
its `docProps` so [the corpus guard](testing.md) refuses it mechanically rather than
by convention.

## `doctor` — what this install can do

```bash
bin/run doctor
```

```
PASS   glyphs.bundle     4,001 glyphs @ 50f0603134ce
PASS   theme.builtin     base resolves (packaged)
PASS   fonts.base        3 installed: Helvetica, Georgia, Courier New
WARN   tools.soffice     not found (soffice) — needed by render, and QA's
                         render-based checks; brew install --cask libreoffice
SKIP   templates.brands  no brand template — tests/test_templates.py skips, so a green suite is
                         the unit tests only
```

Read-only ground truth, in pw-foundation's `pw-doctor` shape (run that one too — it attests
the framework install). Reports the version that answered, the glyph bundle against its
manifest, whether `theme: base` resolves, from where, and whether it loads — a theme
that resolves but will not parse is a `WARN` naming the file and the loader's message —
whether this machine has the faces `base` sets type in, the sample template, the corpus,
and each of the five external tools **resolved exactly as the runtime resolves them, then
checked for existence** — so a `DECKWRIGHT_SOFFICE` or `DECKWRIGHT_CHROME` pointing somewhere
wrong shows up here rather than mid-render.

The `fonts.base` row is only ever about `base`: a brand theme belongs to a deck, so
`qa` covers that one. A face the machine lacks is a `WARN` — the render substitutes
something else, so QA's render-based checks judge type you will not ship. Without
fontconfig the row is a `SKIP`: the question could not be asked. It is a `SKIP` too when
`base` itself did not load, since there are then no faces to ask about — the theme row
carries that failure.

**A missing tool is a `WARN`, never a `FAIL`.** LibreOffice, Poppler, Chrome and
fontconfig are each needed by some commands and irrelevant to others, so absence is a
fact about this machine; every warning names the command that installs it. Two things
`FAIL`, and only a `FAIL` sets a non-zero exit: a glyph bundle that does not match its
manifest, and a `theme: base` that resolves to a path with no file at it. A `base` that
resolves to a real file it cannot parse is a `WARN`, so a malformed theme of your own does
not fail `bin/setup` or CI.

## `glyphs` — the built-in icon set

```bash
bin/run glyphs find globe
bin/run glyphs verify
bin/run glyphs sync --ref 50f0603134ce7b70b2d71b686cc13e8b57ccb74c
```

The ~4,000 Material Symbols that `icon:` draws from ship as one archive,
`glyphs.zip`, beside the `glyphs.sum` manifest that pins them and the set's licence.
Four thousand loose files cost more in per-file overhead than in content — as one
stored archive they are 716KB in the wheel against 16.5MB installed as files, and a
glyph reads faster because there is nothing to decompress.

| Sub-command | Flag | Effect |
|---|---|---|
| `find` | | Print every glyph name containing a substring, aliases included, so `icon:` does not need the catalogue. Exits 1 on no match. |
| `find` | `--limit` | Most names to print, 40 by default; `0` prints all. A capped run says how many it dropped. |
| `verify` | | Check every glyph in the bundle against its manifest hash. Offline, and what `bin/setup` runs. |
| `sync` | | Rebuild the bundle from the upstream commit the manifest already pins — repairs a checkout without moving the set. |
| `sync` | `--ref` | Vendor a **different** upstream commit: fetch, curate, and rewrite both files. |

`find` matches hyphens and underscores alike, and searches the alias tables as well
as the vendored names — so `glyphs find globe` returns `globe`, the alias, rather
than only the `language` it resolves to. [`glyphs.md`](glyphs.md) groups the set by
what a slide is about; `find` is for when you already have the word.

**Updating to newer icons is `sync --ref` and reading a text diff.** `sync` runs `git`,
the one tool here that [External tools](#external-tools) does not list. The fetch is a
blobless sparse checkout of just the icon selection (~119MB, ~35s, into a temp
directory that is deleted straight after), then three rules are applied — the
`_fill1_24px` suffix comes off the name, a missing `viewBox` is inserted, and any
drawing that only reads right under nonzero winding is dropped, because deckwright fills
every glyph even-odd. The command prints what moved:

```
vendored the set @ 7c1e9ab04d3f (118 dropped — they need nonzero winding)
  added      14  cardiology, chess, deceased, dew_point, …
  changed     3  groups, language, pin_drop
```

Then `git diff` on `glyphs.sum` names every icon that appeared, vanished or was
redrawn — one line each, so **a re-vendor is reviewed as text, never as a binary**.
Run `bin/test` after: the suite re-measures the winding property over whatever the
sync produced, and fails naming any glyph that cannot ship. Provenance and the full
curation rules are in `src/deckwright/icons/glyphs/material/SOURCE.md`.

## `pictures` — find a picture you may use

```bash
bin/run pictures find "harbour wall low tide" --deck authoring/tides/tides.deck.yaml
bin/run pictures take out/tides/pictures/harbour-wall-low-tide 7 --as harbour
```

`find` searches Wikimedia Commons and Openverse and saves a numbered sheet; you look at the
sheet and `take` the one you want. Both list public-domain and CC0 pictures only, as the library
states it. How to choose one is in [`pictures.md`](pictures.md#find-one-you-may-use).

| Sub-command | Argument or flag | Effect |
|---|---|---|
| `find` | `<words>` | What to search for, sent as typed. Commons lists a picture only where every word matches, so two or three words find more than six. |
| `find` | `--deck` / `-d` | The spec the pictures are for. The list goes to `pictures/<the words>/` beside that deck's build, and `take` saves beside the spec. |
| `find` | `--to` | A folder for the list instead, with no deck. One of the two is needed, never both. |
| `find` | `--again` | Search anew. Without it the same words for the same deck come back from the saved list, and nothing is asked. |
| `take` | `<folder> <number>` | The folder `find` printed, and the picture's number on its sheet. |
| `take` | `--as` | The file's name. Default: the words and the number, `harbour-wall-low-tide-7`. |
| `take` | `--min` | The smallest file to accept, measured as it was served; `1280x720` unless you say. |
| `take` | `--to` | A folder to save it in instead of beside the spec; needed for a list made with `--to`. |

**`find` writes up to 12 candidates**, the two libraries turn about: `1.jpg` to `12.jpg`,
`sheet.jpg` with each cut 16:9 as a full slide would cut it, and `candidates.json`. A picture is
listed when its library gives it as 1280 × 720 or larger; Openverse is asked for its large ones,
over about 1600 × 1200. It prints the hosts it called, the
sheet's path, and each candidate's size, licence, title, author and page. It exits 1 when nothing
is listed.

**`take` downloads one file and measures what arrives**, because the size a library lists is not
always the size it serves. One smaller than `--min` either way is refused with both sizes. The copy
it saves is at most 2560 pixels wide, a `.jpg`, or a `.png` where the picture can be seen through. A
picture already there by that name is never replaced. Its page, author, licence, search words,
served size, date and the download's SHA-256 go into `pictures.yaml` beside it. Comments you type in
that file are normally kept; taking a picture again under a name already in it replaces that name's
lines and what you typed among them. `take` prints the `image:` lines to paste, with `alt:` for you to
write, and a credit line.

**What leaves the machine** is the words and `deckwright/<version>` with this project's address:
nothing of the deck, and no file name. Requests go out one at a time, over https only.

**Openverse allows a few searches a day** without a key. `find` prints how many are left, and at
none it searches Commons alone and says so. One library failing is printed and the other's pictures
are listed; both failing is an error. Commons is often too busy for a moment: it is asked again
twice, seconds apart, before it counts as failed. A list saved with one library missing stays as it
is until `--again`, and says what was missing each time it is shown.

The lists are made using Openverse and Wikimedia Commons, and are endorsed by neither. The licence
shown is the one the library lists: the picture's page is the authority.

## Environment variables

Every knob is read from `os.environ` **at call time**, so `.env` changes take effect
between invocations without a reinstall. Entry points load `.env` from the working
directory on startup. Defaults live beside the code that reads them, not here.

| Variable | Governs |
|---|---|
| `DECKWRIGHT_THEME_DIR` | Where a spec's `theme:` name is resolved — `<name>.theme.yaml`, beside the `.pptx` it binds to. Relative to the CWD, so set it when running from outside the repo. A name not found there falls back to the packaged built-ins, so `theme: base` resolves anywhere. |
| `DECKWRIGHT_CACHE_DIR` | Cache root — rendered panel PNGs, toned copies of pictures, media extracted from templates, and how many Openverse searches were left. |
| `DECKWRIGHT_ICON_DIR` | A glyph directory searched *before* the theme's own and the shipped set. |
| `DECKWRIGHT_MAX_VIDEO_MB` | The largest clip a `video` may embed, in MB (a million bytes). Default 50; a value under 1 or not a whole number gives the default. |
| `DECKWRIGHT_PICTURES_TIMEOUT_S` | How long `pictures` waits for a library to answer, in seconds. Default 30. |
| `DECKWRIGHT_PICTURES_MAX_MB` | The largest file `pictures` downloads, in MB (a million bytes). Default 25. |
| `DECKWRIGHT_SOFFICE` | The LibreOffice command `render` invokes. |
| `DECKWRIGHT_PDFTOPPM` | The Poppler `pdftoppm` command that rasterizes the converted PDF. |
| `DECKWRIGHT_RENDER_DPI` | Rasterization DPI for `render`. |
| `DECKWRIGHT_CHROME` | The Chrome/Chromium/Edge binary for `shot` and panels. Autodetected when unset. |
| `DECKWRIGHT_SHOT_SCALE` | Device scale factor for HTML screenshots. |
| `DECKWRIGHT_CHROME_NO_SANDBOX` | Set to `1` to pass `--no-sandbox`. Off by default: a card renders HTML that may not be yours, and the sandbox is the process-level boundary around it — what the HTML itself may do is bounded separately by the content policy in `SECURITY.md`. Needed in containers that deny the unprivileged user namespace Chrome needs; implied when running as root, where the sandbox cannot work at all. A build that dies for want of a sandbox names this variable. |
| `DECKWRIGHT_SHOT_TIMEOUT_S` | How long to wait on headless Chrome. |
| `DECKWRIGHT_SHOT_CANVAS_H` | Render canvas height in CSS px. A taller card is clipped by the browser; the build detects that and tells you to raise this. |
| `DECKWRIGHT_PDFTOTEXT` | The `pdftotext` command QA's text extraction uses. |
| `DECKWRIGHT_PDFTOTEXT_TIMEOUT_S` | Timeout for it. |
| `DECKWRIGHT_MAX_BEAT_SHAPES` | Most shapes one beat of a staged build may reveal before `qa` warns (`beat-size`). Default 6. |
| `DECKWRIGHT_PDFFONTS` | The Poppler `pdffonts` command QA reads a render's embedded fonts with — `font-substituted` and `cjk-unrendered`. Absent, `font-substituted` falls back to `fc-list`. |
| `DECKWRIGHT_PDFFONTS_TIMEOUT_S` | Timeout for it. |
| `DECKWRIGHT_FC_LIST` | The fontconfig `fc-list` command that answers which faces this machine has — the font files `render` hands LibreOffice, `doctor`'s `fonts` row and QA's `font-substituted` check. Absent, `render` links no fonts and the other two go silent rather than guess. |
| `DECKWRIGHT_FC_MATCH` | The fontconfig `fc-match` command `render` asks for the font to draw each CJK language with, when the deck carries Chinese, Japanese or Korean text. Absent, none is linked. |
| `DECKWRIGHT_FC_LIST_TIMEOUT_S` | Timeout for `fc-list` and `fc-match`. |

pw-foundation supplies the rest — `LOG_LEVEL`, `LOG_FILE` and `LOG_TRACEBACK_LOCALS`. See
`docs/pw-foundation/config.md` (the symlink `bin/setup` creates).

## External tools

deckwright runs seven tools it does not install. One that is missing fails with a message
naming the binary it looked for, the command that installs it here, and the `DECKWRIGHT_*` knob that
points at one installed elsewhere:

| Tool | Needed by |
|---|---|
| LibreOffice (`soffice`) | `render`; QA's render-based checks |
| Poppler `pdftoppm` | `render`; QA's render-based checks |
| Poppler `pdftotext` | QA's overflow check |
| Poppler `pdffonts` | QA's `font-substituted` and `cjk-unrendered` checks |
| Chrome / Chromium / Edge | `shot`; **building** any deck that uses a `document` component |
| fontconfig `fc-list` | `render`'s font linking; `doctor`'s `fonts` row; QA's `font-substituted` check |
| fontconfig `fc-match` | `render`'s CJK font linking |

`fc-list`, `fc-match` and `pdffonts` are the exceptions to the paragraph above: nothing
fails without them. Without fontconfig, `render` links no fonts into LibreOffice's profile
and renders as LibreOffice alone can. Without `pdffonts`, `font-substituted` falls back to
`fc-list`, and `cjk-unrendered` goes silent; without `fc-list` too, both do.

`inspect` and `qa --no-render` need none of them. `build` needs only Chrome, and only
when the spec uses `document:` — the one component rendered through HTML. `panel:`
paints a native rectangle and needs nothing external, despite the name it shares with
[`panels.md`](panels.md).

## Exit codes and logging

`0` on success. `1` for a domain failure — a bad spec, a template that cannot yield a
theme, a `--fail-on` threshold met, or a `conform` run with any failure. `2` for a usage
error — an unknown command or option, a missing argument — printed with the usage line.
`130` when interrupted. Unexpected errors exit non-zero with a traceback in the log.
`src/deckwright/cli/_run.py` maps each exception to its exit code.

A missing or failing external tool exits 1 with its message and no traceback: the fix
is on the machine, not in the stack. Debug logging is `-v` / `--verbose` — see
[Global options](#global-options).

## Adding a command

1. Add a `@app.command()` function to the concern module it belongs with, under
   `src/deckwright/cli/`: `build.py` (build/render/shot/qa), `reading.py`
   (diff/inspect/extract), `onboarding.py` (new/demo/conform/sample/doctor),
   `glyphs.py`, or `pictures.py` — or a new sibling module for a new concern. Keep it thin: parse
   arguments, call **one** service or orchestrator function, print the result. No
   business logic: the command parses arguments and calls one function.
2. Raise the project's own errors (`SpecError`, `ThemeError`, `LayoutError`) for bad
   input; `src/deckwright/cli/_run.py` maps them to exit codes and messages already.
3. Add the command to this doc's table of contents and give it a section.
4. If it introduces an env knob, follow the wrapper-function recipe in
   `theme/resolve.py`'s `theme_dir()` — a module constant for the default, a
   wrapper calling `pw_foundation.utils.env.resolve_*` so a malformed value warns and falls
   back rather than crashing, and the read happening at call time — then add it to
   `.env.example` **and** the table above.
