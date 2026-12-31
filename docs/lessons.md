# Lessons — what each click is for

A deck presented live spends clicks, and each click should change what the room knows. This
page names the moves a teaching deck makes and the spec for each, so a build is chosen for
what it teaches rather than reached for because a list has items.

Not the wire format — that is [`authoring.md`](authoring.md#animate). Not which shape a slide
earns — that is [`treatments.md`](treatments.md). This page is the third choice per slide:
what a click does. It opens with the four facts about the deck that every one of those choices
rests on.

## Table of Contents

- [Before the plan](#before-the-plan)
- [The moves](#the-moves)
- [Choosing between them](#choosing-between-them)
- [Clicks cost time](#clicks-cost-time)
- [What a render cannot show](#what-a-render-cannot-show)

## Before the plan

Four facts decide most of what follows, and none of them is in the story. Settle them before
the plan's first row, and write them at the top of the spec with the plan under them, as the
deck `bin/run new` writes does, so the next edit starts from them.

| Settle | It decides |
|---|---|
| **Who is in the room, and what they already know** | Where the deck starts, and which terms need a slide of their own. |
| **What they should be able to say or do afterwards** | The deck's own claim, as one sentence. Every row of the plan supports it or goes. |
| **How long it runs** | How many slides and clicks the plan may spend. About one slide a minute is a place to start, and [clicks cost time](#clicks-cost-time). |
| **Presented or read**, and if presented, how far back the farthest seat is | The table below, and [which lines the room can read](treatments.md#what-the-room-can-read). |

**Ask once for any the request does not give. If nobody answers, assume, and say what you
assumed** in that comment and in your reply. A guess that is written down gets corrected;
one that is not becomes the deck.

**Presented and read are two decks.** A presenter says what the slide leaves out, and a reader
has only the slide.

| | Presented | Read: sent as a file, or left behind |
|---|---|---|
| The support for a claim | In `notes:`, spoken. The slide carries the claim and its evidence. | On the slide, in `body` lines. Nobody is there to say it. |
| Type | The claim in a line that reaches the farthest seat, and `room:` where the rest should reach it too. | Every rung carries at a desk. |
| Clicks | One for each thing the room should take in turn: [the moves](#the-moves). | None the argument depends on. Plan each slide to make sense with everything on it at once, which is how `bin/run render` and a PDF show it. |
| An answer held back | `animate: one_at_a_time` and placement order, from a clicker. | `reveals:` on the question, where the reader will run the file as a show. Otherwise the answer goes on the next slide. |
| A table | Only one you will walk the room through; otherwise its one row in `stats` and the table on an appendix slide. | Fine where each reader wants their own row. |
| A slide for a question nobody has asked yet | `hide: true`, reached by a `goto:`. | An appendix slide, in the running order. |

A deck that has to do both is written for the room and sent with its words:
`<deck>.content.md`, which every build writes beside the deck, is each slide's text with its
speaker notes.

**Three fields in the deck document depend on the same facts.** Set `numbers: true` on a deck
people will read, review or ask questions about, so they can name a slide. Set `lang:` on every
deck: it marks the words with [the language they are in](authoring.md#language). Set `room:` on a
deck shown in one: it sizes [every line for the farthest seat](authoring.md#type-for-a-room).

**Plan the close as you plan the opening.** End on what you want from the room: the ask, who
does it, and by when. That slide stays up through the questions, so it should not be
"Thank you".

**Then read the plan's claims top to bottom, with nothing else.** They should make the
argument on their own. A claim that needs the one after it is in the wrong place, and two that
say the same thing are one slide.

## The moves

| Move | When | Spec | Clicks |
|---|---|---|---|
| **Predict, then see** | The room can commit to a guess before it is told | A question as the title, the evidence on the slide; the claim as the next slide's title, the evidence carried by `transition: morph` and `carry: previous` — or repeated, for a chart, which takes no `morph:` | none on the slide; the advance is the reveal |
| **Step through** | The order is the lesson: a process, a derivation, a chain of causes | `animate: one_at_a_time` on a `flow` or `callouts` | one per step |
| **Build the picture** | Each layer earns a sentence of its own | A morph sequence: one slide per layer, each titled with what the new layer adds, `carry: previous` so each names only the new shape. [`drawing.md`](drawing.md) draws one | none; one slide per layer |
| **Change the picture** | The same objects move, grow or recolour to show a consequence | A morph pair: the same `morph:` names in new places or pairs ([how](drawing.md#change-the-drawing-on-the-next-slide)) | none; the advance |
| **Hold two in view** | A comparison read whole | No build: `versus`, a mirrored pair, two placements side by side | none |
| **Fill in a scaffold** | A worked example: the structure first, then what goes in it | The structure `animate: none`, each entry a placement after it, `animate: one_at_a_time` | one per entry |
| **Hold the answer back** | Recall: the room answers before the slide does | Question and answer placements in that order under `one_at_a_time`; `reveals:` instead when presenting with a mouse or handing the deck out | one per answer |
| **Bars, then the claim** | A chart's categories are the argument and the room should see them land | `animate: by_category` and the claim in a placement after the chart | one per category, one for the axes, one for the claim |
| **Show it happening** | The motion is the lesson: a tool in use, a mechanism turning | A `video` beside the words that say what to look for. A film the room must watch waits for a click on the movie, so say the words first. A silent loop that only shows the thing working can start itself: `play: auto`, `loop: true` | none in the slide's build; the click is on the movie |

**A list whose order is not the lesson needs no build.** Five reasons that are all true at
once arrive together, or with `together` after the title; a click per reason teaches the room
to wait, not to think.

## Choosing between them

Ask what the room does on the click. If the answer is *reads the next item*, the build is
pacing the deck and `together` is cheaper. If it is *checks a guess*, *sees the next step
follow from the last*, or *watches the picture change*, the click is teaching — and the moves
that change the picture (build, change, predict) are the ones a contact sheet can show beat
by beat, because each beat is a slide of its own.

Vary the move with the content. Three slides in a row ending on the same move are a rhythm
the room learns; [`treatments.md`](treatments.md#the-run-test) gives the levers, and `qa`'s
`rhythm` counts the run.

## Clicks cost time

A click is a pause the presenter has to fill. Count them before presenting: every build writes
`<deck>.beats.md` beside the deck, listing what arrives on each click in words, and `qa`'s
`beats` line gives each slide's total. A chart building by category spends one click on its
empty axes before the first bar.

## What a render cannot show

`bin/run render` draws every slide in its final state, so a build is invisible to it and to
the contact sheet. `.beats.md` is how to read a build without PowerPoint. A morph sequence is
the exception: each of its beats is a whole slide, so the contact sheet shows the lesson as
the room will see it. A `video` renders as its poster, so nothing else of the clip is on the
sheet.

**Bars, then the claim** has not been played in PowerPoint, nor has a title line with
`build: last`, nor a `video`. All three validate against the schema; none has been seen to
run, and [`motion.md`](motion.md#verification) lists what has. Rehearse them in the room's
software before the talk. The predict-then-see pair, whose motion is a slide change, can
stand in for the first two.
