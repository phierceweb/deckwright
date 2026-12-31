# Changing a deck that exists

What to do when a deck is already built and somebody wants it shorter, reordered, on another
theme, clearer, corrected, reworked or sent out: the change to make for each, and what to watch
for after it.

Not how to plan a new deck — that is [`lessons.md`](lessons.md#before-the-plan) and
[`treatments.md`](treatments.md). Not the commands' flags — those are [`cli.md`](cli.md).

---

## Table of Contents

- [Before changing anything](#before-changing-anything)
- [Make it shorter](#make-it-shorter)
- [Change the order](#change-the-order)
- [Put it on another theme](#put-it-on-another-theme)
- [Take a deck to a deeper room](#take-a-deck-to-a-deeper-room)
- [Make a point land harder](#make-a-point-land-harder)
- [Keep edits made in PowerPoint](#keep-edits-made-in-powerpoint)
- [Rework an old deck](#rework-an-old-deck)
- [Send it to be read](#send-it-to-be-read)
- [Every time](#every-time)

## Before changing anything

**Find out whether anybody edited the file.** Run `bin/run diff "<Name> vN.pptx"` on the latest
version. Its first line says whether the deck is the one that was built. If it was edited, carry
the edits into the spec first: [Keep edits made in PowerPoint](#keep-edits-made-in-powerpoint).

**Render that version, if its render is not there.** The contact sheet of the deck as it stands
is what the changed one is compared with.

**Read the comment at the top of the spec.** It should say who is in the room, what they do
afterwards, how long the deck runs and whether it is presented or read, over the plan, a row a
slide. If it does not, work those out and write them there: every change below is judged against
them. When a change adds, cuts or moves a slide, change its row too.

## Make it shorter

**Do:** cut claims, then their slides. Read the titles top to bottom, drop each one the deck's
own claim stands without, and delete that slide's document from the spec. Where two slides say
the same thing, keep one. To keep a slide for questions, write `hide: true` on it instead, and
give a slide that leads there a `goto:`.

Two slides packed into one are harder to read and take as long to say.

**Watch for:**

- `carry: previous` copies from the slide that is now before it. The build refuses it if that slide
  has no `morph:` name, and copies the wrong placements if it has one.
- The build refuses a `goto:` to a slide that is no longer there.
- A `nav` draws every name in `sections:`, whether or not a slide is left in it. Take a chapter
  you emptied off the list.
- Words that count: "Part 2 of 5", "three reasons", an agenda slide, a note that says "as we saw".

## Change the order

**Do:** move whole slide documents, each with the `---` above it. Then read the titles in the
new order, with nothing else. They should still make the argument.

**Watch for:**

- `carry: previous` copies from the slide above it in the spec. Moved, it is refused if that
  slide has no `morph:` name, and copies the wrong placements if it has one.
- A slide put between two morph slides ends the movement between them. The build accepts it and
  no check reports it. Move a morph sequence as one block.
- A chapter runs once and in the order `sections:` lists it. The build refuses a slide that goes
  back to a chapter already left; reorder the list with the slides.
- `goto: next` and `goto: previous` go wherever the new order puts them. A `goto:` to an `id:`
  goes where it did.
- A term used before the slide that explains it, and the counting words above.

## Put it on another theme

**Do:** change `theme:` and build. A spec names roles and not colours, so nothing else has to
change for the deck to take the new colours, type and title position. A brand template nobody has
onboarded comes first through [`conform.md`](conform.md#onboarding-a-template-end-to-end).

**Watch for:**

- The new theme's type may be wider, or its title deeper, so copy that fitted can be refused. The
  build names every slide it could not lay out. Shorten the copy or give the placement more room.
- An accent can be the new theme's page colour. A `rule` or a `connector` in it is refused, and
  `qa` names a disc or a plate as `fill-ground` and a chart's bars as `chart-ground`. Give a line
  or a disc another role, and put a chart that vanished on another `background:`.
- Words that name a colour, on a slide or in its notes: "the blue bars".
- `font-substituted` in `qa`: the new typeface is not on this machine, so the render shows
  another one and its widths are approximate.

## Take a deck to a deeper room

**Do:** add [`room:`](authoring.md#type-for-a-room) to the deck document and build. Every size goes up
together. Shorten or split each slide the build names, and look at the others again: a title may
take another line.

## Make a point land harder

**Do** the first of these that the slide has not had already:

1. Write the title as the claim, not the topic.
2. Take off the slide whatever the claim does not need.
3. Put the claim in a line the farthest seat can read:
   [What the room can read](treatments.md#what-the-room-can-read).
4. Give the slide a ground its neighbours do not have, or a shape they do not:
   [Breaking a run](treatments.md#breaking-a-run-cheapest-lever-first).
5. Hold the answer back for a click, where the room should guess first:
   [The moves](lessons.md#the-moves).

**Watch for:** a second slide given the same emphasis. Two in a row cancel each other, and the
[run test](treatments.md#the-run-test) counts them.

## Keep edits made in PowerPoint

**Do:** carry the edits into the spec before the next build, which draws the deck from the spec
alone. For a few, type in what `diff` reports. For many, draft a spec from the edited file with
`extract`, while the file is still beside its build, and read its comments: they name each placement
that was moved, each `prose` made deeper to hold its edited lines, and each one left as it was
built and why. Both are set out in
[Hand-editing a delivered deck](pptx-deck-building.md#hand-editing-a-delivered-deck--carry-the-edits-back).

**Watch for:**

- What `diff` [cannot see](cli.md#diff--what-a-hand-edit-changed), such as a table cell's words, a
  fill or a typeface. Ask the person what they changed, and compare the two renders.
- A placement written `at: {below: …}` that somebody dragged. `diff` gives its new position in
  inches, and the spec has no position to change. Where the move was meant, give that placement a
  `box:`, in percent of the slide; what hangs from it then follows it. If the build then says
  the two overlap, give the one above `rows:`. Where it was a slip, leave the spec alone, and the
  next build puts it back.

## Rework an old deck

**Do:** read it with `bin/run extract "<old>.pptx" --as md`, which writes its words slide by
slide. List its claims from that, settle [the four facts](lessons.md#before-the-plan), and plan
the deck again, one row per claim. Run `extract` without `--as` too: it writes the old deck's
pictures and movies into a folder, and most tables and charts as placements you can move into
the new spec.

**Watch for:** the old deck coming back. The draft builds, and it has the old slides in the old
order. Take its content, not its layout.

## Send it to be read

**Do:** plan it as a deck to be read. A presenter says what the slide leaves out, and a reader
has only the slide: [Before the plan](lessons.md#before-the-plan) has a table of what differs.
Where the slides themselves should not change, send `<deck>.content.md` with the deck; it holds
each slide's text and its notes.

**Watch for:**

- An answer that appears only on a click. A PDF shows every slide with everything on it at once.
- Support for a claim that is only in `notes:`. The PDF `render` writes leaves the notes out.
- Typefaces do not travel in the file:
  [Versioned output & sharing](pptx-deck-building.md#versioned-output--sharing).

## Every time

1. Raise the version in `out:`, so the last version and its render stay as they were.
2. Build it, then `bin/run render "<Name> vN.pptx" --contact-sheet`.
3. Open the two contact sheets, the old version's and the new one's, and account for every slide
   that differs. `diff "<Name> v1.content.md" "<Name> v2.content.md"` lists the words that do.
4. Run `bin/run qa "<Name> vN.pptx"`, and look up what it reports in
   [`qa.md`](qa.md#severity-what-to-do-and---fail-on).
5. Say which slides changed, by number and title, and what you left as it was.
