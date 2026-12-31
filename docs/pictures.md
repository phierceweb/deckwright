# Using a picture

How to choose a photograph, a painting or an engraving for a slide, credit it, cut it, set it in
the theme's colours and put words on it. Read it when a slide's subject is something the room
could see.

The fields themselves are in
[`components.md`](components.md#image--a-photograph-and-any-text-reversed-out-of-it), and how the
cut and the words over it are worked out is in [`imagery.md`](imagery.md). A picture you draw yourself is
[`drawing.md`](drawing.md).

---

## Table of Contents

- [When a picture earns its place](#when-a-picture-earns-its-place)
- [Find one you may use](#find-one-you-may-use)
- [Credit it on the slide](#credit-it-on-the-slide)
- [Check it has enough pixels](#check-it-has-enough-pixels)
- [Cut it round its subject](#cut-it-round-its-subject)
- [Tone it to the theme](#tone-it-to-the-theme)
- [Part tones that run together](#part-tones-that-run-together)
- [Set words on it](#set-words-on-it)
- [Prepare the rest beforehand](#prepare-the-rest-beforehand)

## When a picture earns its place

Use one when it shows the thing the claim is about: the person, the place, the object, the damage,
the size of it. The room takes it in before it reads the title, so the title can then say what it
means.

Leave it out when it stands for an idea. A handshake for partnership, a lightbulb for insight and a
road for the future could sit on any deck. An [`icon`](glyphs.md) says as much in less room, and a
sentence says more.

Give a picture at least a third of the slide, run to the slide's edge with `bleed: true` where the
layout allows. One large picture does more than four small ones.

## Find one you may use

**Ask the person first**: a file they own beats one you find. Otherwise use a source that states a
licence for each picture, such as Wikimedia Commons, a national library or museum's open
collection, or a government agency's image library. A picture in search results has no stated
licence until you reach the page it came from.

`pictures find` searches Wikimedia Commons and Openverse for public-domain and CC0 pictures and
makes one numbered sheet of them; `pictures take` downloads the one you pick, checks the size of
what arrived, and saves it beside the spec with its page, author and licence in `pictures.yaml`:

```bash
bin/run pictures find "harbour wall low tide" --deck authoring/tides/tides.deck.yaml
bin/run pictures take out/tides/pictures/harbour-wall-low-tide 7 --as harbour
```

- **Open the sheet and look.** The first result is the library's guess at your words, not the best
  picture for the slide. Each is cut to a slide's shape, so what the sheet shows is what is left.
- **Look for a calm part where the words will go**, on the side the layout puts them: a clear sky, a
  dark hill, still water. Such a part takes a line [with the picture left bright](#set-words-on-it).
- **Search for what would be in the frame**, not for the idea: "harbour wall low tide", not
  "resilience". Try fewer words when Commons lists few.
- **Open the page before you rely on the licence.** The one shown is what the library lists.

The flags are in [`cli.md`](cli.md#pictures--find-a-picture-you-may-use).

| The page says | You may |
|---|---|
| Public domain, CC0 | Use it, cut it and tone it. A credit is a courtesy. |
| CC BY | The same, with the author named, a link to the licence and to the picture's page, and the change stated |
| CC BY-SA | The same, and a changed copy you share carries the same licence |
| Any licence with NC | Not in a deck made for a business or for pay. When in doubt, use another. |
| Any licence with ND | Show it whole and as it is, with `fit: contain`, since a picture is cut to its box without it. A cut or toned copy is a changed one. |
| Nothing | Ask the owner, or use another |

Write down where each picture came from as you save it; `pictures take` does it for you. The
slide's `notes:` is a good place for the address.

A licence covers the picture, not the people in it. Do not use a recognisable person to stand for
something they did not agree to.

## Credit it on the slide

Name the author, the licence and what was changed, in one small line, and link the author to the
picture's page and the licence to its text. Put it in the picture with `over:` and
`anchor: bottom`:

```yaml
place:
- at: {cols: left-two-thirds}
  anchor: bottom
  image:
    src: harbour.jpg
    alt: The harbour wall at low tide
    over:
    - text: "Photo: [Ada Moreno](https://example.com/harbour), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped"
      rung: caption
```

Where the picture sits beside a plain ground, put the credit there instead, as a `prose` line at
`rung: caption`, and leave the picture alone.

## Check it has enough pixels

A slide fills a screen about 1920 pixels wide and 1080 tall. A picture needs the pixels its box
takes there, counted **after the cut**:

| The picture fills | It must keep |
|---|---|
| The slide | 1920 × 1080 |
| Half the width, full height | 960 × 1080 |
| A third of the width, full height | 640 × 1080 |
| A circle a quarter of the height | 270 × 270 |

The cut is what catches people. A portrait of 1200 × 1600 is plenty for half a slide, but across
the whole of one it keeps only 1200 × 675, and shows soft. Double the numbers for a 4K screen. An
engraving or a painting forgives being short of them; a face and small type do not.

The whole file goes into the deck, cut or not. Save a camera's original at about 2500 pixels wide
before you place it, or ten of them make a deck too large to mail.

## Cut it round its subject

A picture rarely has its box's shape, so `fit: cover` cuts it, and the middle is what is left. Name
the point that must survive with `focus: [across, down]`, as fractions from the top left:

```yaml
place:
- at: {box: {x: 58%, y: 0%, w: 42%, h: 100%}}
  bleed: true
  image: {src: harbour.jpg, focus: [0.7, 0.4], alt: The harbour wall at low tide}
```

- Put the point on what the slide is about: a face, a hand, the object. For a portrait it is the
  eyes, not the middle of the head.
- The cut stops at the picture's edge, so a point near a corner keeps that corner and does not
  centre it.
- Without a `crop:`, only one direction is cut. A picture too wide for its box moves left and
  right, and the second number does nothing.
- Leave room in front of someone who looks or moves to one side, and let them face the words.

`focus:` never cuts closer than the box needs. To come closer, cut the file first.

## Tone it to the theme

Pictures from different places clash with each other and with the theme. `tone: [dark, light]` lays
a picture's greys between two of the theme's colours, so an engraving, a phone photograph and a
museum scan look like one set.

```yaml
title: The wall kept the harbour open
background: inverse
chrome:
  title: {at: {box: {x: 6%, y: 30%, w: 44%, h: 30%}}}
place:
- at: {box: {x: 55%, y: 0%, w: 45%, h: 100%}}
  bleed: true
  image:
    src: harbour.jpg
    focus: [0.7, 0.4]
    tone: [inverse, page]
    alt: The harbour wall at low tide
- at: {box: {x: 6%, y: 88%, w: 44%, h: 7%}}
  prose:
    paragraphs: ["Photo: [Ada Moreno](https://example.com/harbour), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped and toned"]
    rung: caption
```

**Take one of the two roles from the ground beside it.** The picture then belongs to the slide:

| The ground beside it | `tone:` | What it does |
|---|---|---|
| `inverse` | `[inverse, page]` | The shadows are the slide's own dark |
| `page` | `[ink, page]` | The lights are the slide's own paper |
| A coloured panel, `accent-3` | `[ink, accent-3]` | The picture's paper is the panel, as if printed on it |

- **Keep the two far apart in lightness.** Two accents of about the same weight leave a picture
  nobody can make out. Look at the render, since nothing checks this.
- **The darker role comes first.** The other way round gives a negative. The table is for a theme
  with a light page: on one with light type on a dark page, `[ink, page]` is the negative and
  `[page, ink]` the picture.
- Choose one pair for the deck, and a second only for a slide on another ground.

Do not tone a picture whose colours are the evidence: a rash, a painting under discussion, a
product, a map with a key.

## Part tones that run together

Toning throws colour away, so two things that differed only in colour can come out one grey. A
`filter:` reads one channel of the picture in place of its lightness, and a colour is light through
its own filter and dark through the others:

| `filter:` | Comes up light | Goes dark |
|---|---|---|
| `red` | Skin, brick, yellowed paper | Blue sky, water, foliage |
| `green` | Foliage | Red and magenta |
| `blue` | Sky, water | Skin, brick, yellowed paper |

```yaml
place:
- at: {cols: left-half}
  image:
    src: engraving.jpg
    tone: {dark: ink, light: accent-3, filter: red}
    alt: A ship at anchor, engraved
```

An old print is the usual case: through `red` the stained paper clears and the ink stays. Where a
picture is nearly one colour already the three look much the same, so leave the filter out.

## Set words on it

Words on a picture go in its own `over:` lines, not in the slide's `title:` or a `prose` laid across
it: `over:` lines are read against the picture and made to stand off it. Choose the picture for the
room it leaves. Sky, water, a wall or a shadow takes type; a crowd does not. Use `focus:` to move
the subject to one side, and `align:` and `anchor:` to put the line on the other.

```yaml
place:
- at: {cols: full}
  anchor: bottom
  image:
    src: harbour.jpg
    focus: [0.6, 0.3]
    tone: [inverse, page]
    alt: The harbour wall at low tide
    over:
    - At low tide the wall stands clear
    - text: "Photo: [Ada Moreno](https://example.com/harbour), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped and toned"
      rung: caption
```

For the one line a slide is about, name a big rung, `display` or `hero`. With `lettering: display`
its rows are set close, it breaks where you break it, and a smaller line under it keeps clear of it:

```yaml
place:
- at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}
  bleed: true
  anchor: top
  image:
    src: harbour.jpg
    alt: The harbour wall at low tide
    lettering: display
    over:
    - text: "The wall kept\nthe harbour open"
      rung: display
    - text: What the storm of 1953 left standing
      rung: lead
```

There are three looks. Choose by what the slide is for:

| | The dimmed picture | The dimmed picture, display lettering | The bright picture |
|---|---|---|---|
| Write | Nothing: it is what `over:` does | `lettering: display` | `scrim: {glow: true}` |
| What you get | A sheet of colour over the whole picture, only as strong as the words need, and none where the picture carries them. Lines in the theme's heading and body faces, evenly spaced | The same sheet. A big line's rows set close, space above a smaller line, and on `base` the two largest rungs in Georgia | The picture as it is, display lettering, and a soft glow round the letters where the picture does not carry them |
| Suits | Words that must be read, whatever is under them: small lines, a credit, a busy or a light picture | One large line with a smaller one under it, on a picture that sets the scene: a cover, a section, a quotation | A picture that is the subject, with a few large words on a calm part of it: a cover, a turn, a close |
| Falls short | The picture loses its light, and loses most where it is bright under light letters. A big line of two rows stands loose | The picture loses its light in the same way. Not under a `gradient:` or on a `mask:`. On `base` it is a second typeface beside the deck's titles | Under small letters, on a picture cut by a `mask:` or with clear parts, and where words run off the picture |

Lines that need more height than their picture are refused in display lettering, with a glow or
without. Plain ones run past the picture's lower edge.

**Building a deck for someone?** Where they have said nothing about pictures, build the dimmed
picture. Where a picture is the point of its slide, a cover or a close above all, render that slide
the other two ways as well, show them the three side by side and let them choose. Keep to their
choice on every picture slide of the deck. `examples/blue-sky/` shows more than one look, to compare.

**Keep a sheet unless the picture is the point.** The sheet is solved to a contrast ratio
and a glow is not. A glow saves a line that crosses a cloud; it does not save a line laid over a
crowd. A cover that keeps its picture bright:

```yaml
place:
- at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}
  bleed: true
  anchor: middle
  image:
    src: harbour.jpg
    focus: [0.3, 0.5]
    alt: The harbour wall at low tide
    scrim: {glow: true}
    over:
    - {text: "Why did\nthe wall hold?", rung: hero, align: right}
    - {text: And who paid for it, rung: lead, align: right}
```

Look at its render before you keep it. If you have to search for a word, move the line, choose a
quieter picture, or take out `glow: true`.

- **Dark letters** on a light picture: `scrim: {pair: page}` lays a light sheet, or none, where
  light letters would need a heavy dark one. On `base`, `inverse` is light and `page` dark.
- **With a glow the build picks the letters**, from one of those two pairs, so
  two slides can differ. `scrim: {glow: true, pair: inverse}` keeps them alike.
- **Dim one end only**, `scrim: {gradient: bottom}`, for a line at the foot of a picture whose top
  should stay bright. The line has to sit near that edge, with `anchor: bottom`. Lines under a fade
  are [set plain](components.md#image--a-photograph-and-any-text-reversed-out-of-it): give each row its own line.
- **Words on a round picture** go beside it. A sheet is a rectangle and shows in the corners the
  `mask:` cuts away. Lines that do go on it are set plain, unless they glow.
- One line, a smaller one under it and a credit is as much as a picture carries.

`qa` judges letters with a glow by the glow's own colour, and cannot see how strongly a viewer draws
it, so a clean report says nothing about whether they read.

A picture behind a whole slide is [`background:`](authoring.md#background), which takes neither
`focus:` nor `tone:`.

## Prepare the rest beforehand

These are done to the file, in an image editor, before `src:` names it:

- **A closer cut** than the box needs, or a part of a picture inside a circle.
- **Turning it upright.** A phone stores some shots on their side with a note to turn them, and
  the deck shows the file as it is stored. Open it, turn it and save it.
- **Taking the background out.** Save it as a PNG with transparency, which `tone:` keeps.
- **Retouching, sharpening, grain, a vignette, enlarging.** None of them adds detail that the
  picture lacks. A larger scan does.

Keep the original beside the copy, and give the copy a name that says what was done.
