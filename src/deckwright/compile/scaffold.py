"""Start a deck from one that already runs: eight slides on one made-up case, with their plan."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import yaml
from pw_foundation.log import get_logger
from pw_foundation.utils.io import atomic_write_text

from deckwright.compile.build import BuildResult, build_deck
from deckwright.compile.trial import Trial
from deckwright.errors import SpecError, ThemeError
from deckwright.layouts.chrome import ChromeField, chrome_bands, statement_fields
from deckwright.theme import Theme, load_theme
from deckwright.utils.color import delta_e, relative_luminance
from deckwright.utils.naming import NO_FOLD, deck_filename, slug_and_title
from deckwright.utils.text import text_em

logger = get_logger(__name__)

AUTHORING_DEFAULT = Path("authoring")

SCAFFOLD_WORDS = (
    "Ten weeks would tell us whether it works",
    "How much of the week is Saturday?",
    "One visit in three is on a Saturday",
    "Source: made-up counts",
    "We shut on the day people are free",
    "Opening takes three people and a key",
    "Ten Sundays answer three questions",
    "Vote for ten Sundays, from March",
    "Saturday beats any two weekdays together",
)

_ASK = """\
background: inverse
kicker: WHAT WE NEED FROM YOU
title: Vote for {ask}, from March
subtitle: The count comes back to this room in June
chrome:
  kicker: {{at: {{cols: full, rows: {{from: 2, to: 3}}}}, anchor: bottom}}
  title: {{at: {{cols: full, rows: {{from: 3, to: 9}}}}, rung: display}}
  subtitle: {{at: {{cols: left-two-thirds, rows: {{from: 9, to: 11}}}}}}
"""

# Ordinary words, measured to say how long a line of them can be.
_SENTENCE = "A line this long can be read by the people at the back of the room"


@dataclass(frozen=True)
class Scaffold:
    """Where the new deck's source went, and what building it produced."""

    spec: Path
    built: BuildResult | None = None


def scalar(text: str) -> str:
    """``text`` as a YAML scalar: a title holding a colon or a hash comes back quoted."""
    return yaml.safe_dump(text, width=NO_FOLD).removesuffix("...\n").strip()


def _about(theme: str) -> str:
    """Comment lines naming the theme's grounds, its canvas and how long its lines are, so a
    `background:` and a title are chosen knowing both; nothing for a theme that will not load."""
    try:
        loaded = load_theme(theme)
    except ThemeError:
        return ""
    palette, scale = loaded.palette, loaded.scale

    def ground(name: str) -> str:
        colour = palette.pair(name).bg
        return f"{name} {colour} ({'light' if relative_luminance(colour) > 0.4 else 'dark'})"

    accents = ", ".join(f"{n} {palette.role(n)}" for n in palette.accents)
    lines = [
        f"# Grounds on {theme}: {ground('page')}, {ground('inverse')};",
        f"#   {accents}.",
        f"# The canvas is {round(scale.slide_w, 3):g} x {round(scale.slide_h, 3):g}in; "
        f"a box's percents are of it.",
    ]
    own = loaded.chrome.get("title") or ChromeField()
    statement = own.merge(statement_fields()["title"])
    lines.append(
        f"# A line on {theme} holds about {_line_length(loaded, own)} characters as a title and "
        f"{_line_length(loaded, statement)} as a statement."
    )
    surface, page = palette.pair("surface").bg, palette.pair("page").bg
    # The difference past which a plate reads as a shape rather than a recess.
    if delta_e(surface, page) >= 10:
        lines.append(
            f"# card, flow, code and a table's header paint one {surface} plate here, so "
            f"slides of them read as one treatment."
        )
    return "\n".join(lines) + "\n"


def _marks_show(theme: str) -> bool:
    """Whether the marked words of the last thing asked look unlike the line they are in, which
    can turn on what the theme's own artwork puts behind it."""
    try:
        loaded = load_theme(theme)
    except ThemeError:
        return True
    slide = _ASK.format(ask="*ten Sundays*")
    return not Trial(loaded).unseen(f"theme: {theme}\ntitle: A deck\n---\n{slide}")


def _line_length(theme: Theme, field: ChromeField) -> int:
    """How many characters of ordinary English one line of a title placed by ``field`` holds."""
    style = theme.style(field.rung or "title")
    (band,) = chrome_bands({"title": ("A", style.size)}, fields={"title": field}, grid=theme.grid)
    each = text_em(_SENTENCE, theme.font_for(style)) / len(_SENTENCE)
    return int(band.rect.width * 72 / style.size / each)


def _spec_text(slug: str, title: str, theme: str) -> str:
    """A deck that builds, annotated with what each slide is for."""
    deck = f"{deck_filename(title)} v1.pptx"
    name = scalar(title)
    marked, ask = "", "ten Sundays"
    if _marks_show(theme):
        marked = "# Words between asterisks come out bold, in the colour this ground sets apart.\n"
        ask = "*ten Sundays*"
    return f"""\
# {title} — a deck that already builds. It is a worked example: keep the shapes
# your plan can use, and replace every word and every number.
#
#   deckwright build authoring/{slug}/{slug}.deck.yaml
#   deckwright render "out/{slug}/{deck}" --contact-sheet
#
# Settle four things first (docs/lessons.md#before-the-plan):
#   In the room:         a town council that knows the library's budget
#   Afterwards they:     vote for a ten-week trial
#   It runs:             6 minutes
#   Presented or read:   presented, then sent round
#
# Then the plan, a row a slide. Read the claims alone: do they make the case?
#   1  {title:<41}  cover
#   2  How much of the week is Saturday?          a chart, before its answer
#   3  One visit in three is on a Saturday        the same chart; a click adds what is missing
#   4  We shut on the day people are free         one line on a colour
#   5  Opening takes three people and a key       a drawing
#   6  Ten Sundays answer three questions         a list beside its claim, all at once
#   7  Vote for ten Sundays, from March           the ask: what, who, when
#   8  Saturday beats any two weekdays together   hidden; the mark on slide 3 opens it
#
{_about(theme)}theme: {theme}
title: {name}
lang: en-US      # the language your words are in
numbers: true    # people will ask about a slide by its number
# room: 5        # farthest seat, in screen heights; past 4 type grows; past 5, cut words to fit
out: {scalar(f"../../out/{slug}/{deck}")}
---
# The cover: who it is for, and what the deck asks of them. The mark is a ghost behind it.
# A photograph for it: deckwright pictures find "town library" --deck authoring/{slug}/{slug}.deck.yaml
background: inverse
kicker: FOR THE TOWN COUNCIL
title: {name}
subtitle: Ten weeks would tell us whether it works
chrome:
  kicker: {{at: {{cols: full, rows: {{from: 2, to: 3}}}}, anchor: bottom}}
  title: {{at: {{cols: left-two-thirds, rows: {{from: 3, to: 9}}}}, rung: display}}
  subtitle: {{at: {{cols: left-two-thirds, rows: {{from: 9, to: 11}}}}}}
place:
- at: {{cols: right-third}}
  align: right
  icon: {{name: local_library, ink: accent-1, opacity: 0.45}}
---
# A question, so the room guesses before it is told. The next slide answers it.
title: How much of the week is Saturday?
notes: Ask for a share, and wait for a guess before moving on.
place:
- at: {{cols: full, rows: {{from: 0, to: 11}}}}
  chart:
    kind: column
    alt: Visits by day from Monday to Saturday. Saturday has twice as many as any other day
    data:
    - {{category: Mon, value: 210}}
    - {{category: Tue, value: 240}}
    - {{category: Wed, value: 260}}
    - {{category: Thu, value: 250}}
    - {{category: Fri, value: 310}}
    - {{category: Sat, value: 620, highlight: true}}
---
# The answer, over the same chart, with its source named. The card waits for a click. The
# small table mark opens the hidden slide; cut the two together.
id: answer
title: One visit in three is on a Saturday
notes: "What is missing from this chart? Wait, then click."
animate: one_at_a_time
place:
- at: {{cols: left-two-thirds, rows: {{from: 0, to: 11}}}}
  animate: none
  chart:
    kind: column
    caption: "Source: made-up counts. Name yours here."
    alt: The same chart with Saturday marked, 620 visits of 1,890 in the week
    data:
    - {{category: Mon, value: 210}}
    - {{category: Tue, value: 240}}
    - {{category: Wed, value: 260}}
    - {{category: Thu, value: 250}}
    - {{category: Fri, value: 310}}
    - {{category: Sat, value: 620, highlight: true}}
- at: {{cols: right-third, rows: {{from: 0, to: 4}}}}
  card: {{heading: Sunday is missing, body: "We are shut."}}
- at: {{cols: {{from: 8, to: 9}}, rows: {{from: 10, to: 11}}}}
  animate: none
  goto: counts
  icon: {{name: table_view, alt: Open the counts by day}}
---
# The one line to keep, on a colour. Once or twice in a deck.
background: accent-1
title: We shut on the day people are free
chrome: statement
---
# A drawing of the thing itself, from the icons that ship (docs/glyphs.md).
title: Opening takes three people and a key
place:
- at: {{rows: {{from: 1, to: 8}}}}
  split:
  - icon: {{name: person_raised_hand, alt: A person at the door}}
  - icon: {{name: local_library, alt: A person reading behind a desk}}
  - icon: {{name: escalator_warning, alt: A grown-up with a child}}
  - icon: {{name: key, alt: A key}}
- at: {{rows: {{from: 9, to: 11}}}}
  split:
  - prose: {{paragraphs: [One at the door]}}
  - prose: {{paragraphs: [One at the desk]}}
  - prose: {{paragraphs: [One with the children]}}
  - prose: {{paragraphs: [And the caretaker's key]}}
---
# A list beside its claim. Its order is not the point, so it arrives all at once.
title: Ten Sundays answer three questions
chrome: side
place:
- at: {{cols: full}}
  callouts:
    items:
    - {{head: "Do new people come?", body: "Or do Saturday's visitors move by a day?"}}
    - {{head: "What does a Sunday cost?", body: "Three shifts and the heating: we have estimates and no bills."}}
    - {{head: "Can we staff it?", body: "In ten weeks somebody will be ill."}}
---
# The ask: what, who and when. It is the last thing on the screen, so not "Thank you".
{marked}{_ASK.format(ask=ask)}---
# Hidden: the show passes over it, and the mark on slide 3 opens it. For the question
# somebody may ask. Clicking the table goes back.
id: counts
hide: true
title: Saturday beats any two weekdays together
place:
- at: {{cols: full, rows: {{from: 0, to: 11}}}}
  goto: answer
  table:
    header: [Day, Visits, Share of the week]
    align: [left, right, right]
    rows:
    - [Monday, 210, 11%]
    - [Tuesday, 240, 13%]
    - [Wednesday, 260, 14%]
    - [Thursday, 250, 13%]
    - [Friday, 310, 16%]
    - [{{text: Saturday, emphasis: true}}, {{text: 620, emphasis: true}}, {{text: 33%, emphasis: true}}]
"""


def new_deck(
    name: str, *, root: str | Path = AUTHORING_DEFAULT, theme: str = "base", build: bool = True
) -> Scaffold:
    """Write a working deck for ``name`` and, unless told not to, build it.

    Raises:
        SpecError: the name is empty, or a deck of that name is already there.
    """
    slug, title = slug_and_title(name)
    spec = Path(root) / slug / f"{slug}.deck.yaml"
    if spec.exists():
        raise SpecError(
            f"{spec} already exists — a scaffold never overwrites a deck you have "
            f"written. Pick another name, or edit that one."
        )
    made_dir = not spec.parent.exists()
    spec.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(spec, _spec_text(slug, title, theme))
    logger.info("deck_scaffolded", deck=slug, spec=str(spec), theme=theme)
    if not build:
        return Scaffold(spec=spec)
    try:
        return Scaffold(spec=spec, built=build_deck(spec))
    except Exception:
        _discard(spec, made_dir=made_dir)
        raise


def _discard(spec: Path, *, made_dir: bool) -> None:
    """Undo the write, so the name is free and the command can be run again."""
    with suppress(OSError):
        spec.unlink(missing_ok=True)
    if made_dir:
        with suppress(OSError):
            spec.parent.rmdir()
