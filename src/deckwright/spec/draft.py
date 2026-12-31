"""Write harvested words back out as a draft ``.deck.yaml``, or as a transcript.

Whatever the grid cannot hold is named in a comment rather than dropped.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING

import yaml

from deckwright.spec._bodyback import table_unset
from deckwright.spec._fit import column_up, content_band, lay_out, loose
from deckwright.spec._kicker import kicker_field
from deckwright.spec._moves import deepen, settle
from deckwright.spec._themeback import (
    _background,
    _box,
    _chrome,
    _inked,
    _pair,
    _rungs_over,
    coloured,
)
from deckwright.theme.load import load_theme
from deckwright.theme.model import Rect, Theme
from deckwright.theme.palette import Pair
from deckwright.theme.room import for_room
from deckwright.utils.naming import NO_FOLD, deck_filename, slug_and_title

if TYPE_CHECKING:
    from deckwright.spec._recover import Recovered
    from deckwright.spec.extract import SlideContent, _Lines

_UNNAMEABLE = "deck"

_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")
_CHART_BUILDS = ("by_category", "by_series")

_SPILLED = "# more than one slide holds — these did not fit, and are yours to place:\n"
_PAINTED = "# this slide was painted {rgb}; name a background pair\n"
_ELSEWHERE = (
    "#\n# Built with theme '{built}' and drafted against '{drafted}', which stacks its chrome\n"
    "# elsewhere: no slide's moved chrome is drafted. Draft against '{built}' to keep it.\n"
)
_RESIZED = (
    "#\n# Built at {0[0]:.2f}in x {0[1]:.2f}in, and its slides are {1[0]:.2f}in x {1[1]:.2f}in now:\n"
    "# no placement is compared with the build for a move or a new size.\n"
)

_HEADER = """\
# Drafted by `deckwright extract` from {source}.
#
# A starting point: check it against the file. Its comments name much of what is missing, not
# all: a link to a slide, a chart's highlight and a slide's id: go without one. Beside its
# build, a placement resized by hand is drafted at the size the build gave it, and an arrow
# moved by hand between its two ends; `deckwright diff` names both. A line retyped by hand has
# lost the *emphasis* its spec gave it.
# Its shapes are the old deck's: plan again from docs/treatments.md before keeping them.
"""


# What the build says as it refuses the last slide of a spec, given its text and its files.
Tried = Callable[[str, Mapping[str, bytes]], str | None]
# The ink a build gives the lines over each image of that slide, in its order.
Letters = Callable[[str, Mapping[str, bytes]], list[str]]
# How much the slide's chrome hides of its placements, in square inches, by a clause for each.
Covered = Callable[[str, Mapping[str, bytes]], dict[str, float]]
_HIDES_AS_MUCH = 0.005  # square inches, more than the rounding of two boxes makes


@dataclass(frozen=True)
class Draft:
    """A draft spec, and how many harvested lines it holds as a comment rather than
    as a placement."""

    text: str
    spilled: int
    media: dict[str, bytes] = field(default_factory=dict)  # path beside the draft -> bytes


@dataclass(frozen=True)
class _SlideDoc:
    """One slide's document, the harvested lines it could not place, and the comment
    on its backdrop, if that colour is one no pair of the theme owns."""

    doc: dict
    spilled: _Lines
    painted: str | None = None
    remarks: _Lines = ()
    edited: frozenset[str] = frozenset()  # what of a hand's was kept: its ``moves``, its ``depths``


def _comment(text: str) -> str:
    """A YAML comment ends at the first control character, so no line may carry one."""
    return _CONTROL.sub(" ", text).strip()


def _dump(doc: dict) -> str:
    return yaml.safe_dump(doc, sort_keys=False, width=NO_FOLD, allow_unicode=True)


def _default_out(title: str) -> str:
    """Where the draft's build lands, relative to the spec written beside the deck."""
    slug, _ = slug_and_title(title, fallback=_UNNAMEABLE)
    return f"out/{slug}/{deck_filename(title).strip(' .') or slug} v1.pptx"


def _losses(dropped: _Lines) -> list[str]:
    """One line per kind of shape, counted rather than listed."""
    by_kind: dict[str, list[str]] = {}
    for item in dropped:
        by_kind.setdefault(item.split(" ", 1)[0], []).append(item)
    return [
        found[0] if len(found) == 1 else f"{len(found)} × {kind}" for kind, found in by_kind.items()
    ]


def _deck_language(slides: list[SlideContent]) -> str | None:
    """The language most slides are marked with, a tie going to none. None too where one slide's
    words state no language, which a slide cannot say over the deck's."""
    if any(s.untagged for s in slides):
        return None
    counts = Counter(s.language for s in slides if s.worded)
    return max(counts, key=lambda tag: (counts[tag], tag is None), default=None)


def _slide_doc(
    slide: SlideContent,
    *,
    theme: Theme,
    rect: Rect,
    own: bool,
    language: str | None,
    refused: Mapping[str, str],
) -> _SlideDoc:
    """``own`` where no manifest names another theme than ``theme``: a slide's moved chrome and
    its tables' colours are then read against the one that built it. ``refused`` is what the
    build said of the slide with its ``moves``, or its ``depths``, kept."""
    doc: dict = {}
    if slide.section:
        doc["section"] = slide.section
    pair = _background(slide.background_rgb, theme)
    if pair and pair != "page":  # page is the default and stays unwritten
        doc["background"] = pair
    for key in ("kicker", "title", "subtitle", "notes", "animate", "transition", "lang"):
        value = getattr(slide, key)
        if value:
            doc[key] = value
    if slide.language not in (None, language):
        doc.setdefault("lang", slide.language)
    if slide.hidden:
        doc["hide"] = True
    chrome = _chrome(slide, theme) if own else {}
    remarks: list[str] = []
    if own:
        ink, why = kicker_field(slide, theme=theme, on=theme.palette.pair(pair or "page"))
        if ink:
            chrome["kicker"] = {**chrome.get("kicker", {}), **ink}
        remarks += [f"kicker: {why}"] if why else []
    if slide.chrome_preset:
        doc["chrome"] = slide.chrome_preset
    elif chrome:
        doc["chrome"] = chrome
    kept: dict[str, bool] = {}
    if slide.placed:
        on = theme.palette.pair(pair or "page") if own else None
        settled, moves = settle(slide.placed, theme=theme, area=rect, refused=refused.get("moves"))
        placed, depths = deepen(
            settled, index=slide.index, theme=theme, area=rect, refused=refused.get("depths")
        )
        kept = {"moves": settled is not slide.placed, "depths": placed is not settled}
        remarks += moves + depths
        place = [_entry(item, theme=theme, remarks=remarks, on=on) for item in placed]
        # What no placement drew was added by hand: named, since there is no band to set
        # it in that the placements read back do not already use.
        spilled = loose(slide) + column_up(place, theme=theme, band=rect)
    else:
        place, spilled = lay_out(slide, theme=theme, area=rect)
        for entry in place:
            if slide.animate and entry.get("video", {}).get("play") == "auto":
                entry["animate"] = "none"  # the build refuses it a click to arrive on
    if place:
        doc["place"] = place
    if doc.get("animate") in _CHART_BUILDS and not any(
        "chart" in entry and entry.get("animate") != "none" for entry in place
    ):
        remarks.append(
            f"animate: {doc['animate']} built a chart that was not read back; "
            f"the rest builds one_at_a_time"
        )
        doc["animate"] = "one_at_a_time"
    painted = slide.background_rgb if slide.background_rgb and pair is None else None
    return _SlideDoc(
        doc or {"title": "(empty slide)"},
        spilled,
        painted,
        tuple(remarks),
        frozenset(what for what in kept if kept[what]),
    )


def _entry(item: Recovered, *, theme: Theme, remarks: list[str], on: Pair | None) -> dict:
    """A placement read back, at the box it sat in, named as it was. ``on`` is what its slide is
    painted in, where ``theme`` can name a table's colours, and say which fill has no name."""
    entry: dict = {}
    if item.stands:
        entry["at"] = {"box": _box(*item.box)}
    if item.bleed:
        entry["bleed"] = True
    for key in ("id", "morph", "reveals"):
        if getattr(item, key):
            entry[key] = getattr(item, key)
    for key, default in (("align", "left"), ("anchor", "top")):
        if getattr(item, key) != default:
            entry[key] = getattr(item, key)
    if item.still:
        entry["animate"] = "none"
    if "table" in item.body:
        table = table_unset(item.body["table"], item.align)
        if on is not None and item.look is not None:
            table, unnamed = coloured(table, item.look, theme=theme, on=on)
            remarks += [f"{item.token}: {why}" for why in unnamed]
        item = replace(item, body={"table": table})
    if item.sizes:
        item = _rungs_over(item, theme=theme, remarks=remarks)
    pair, no_pair = _pair(item.painted, theme)
    body, no_ink = _inked(item, theme)
    if on is not None:
        remarks += [f"{item.token}: {why}" for why in (no_pair, no_ink) if why]
    if pair is None:
        return {**entry, **body}
    ((component, fields),) = body.items()
    return {**entry, component: {"pair": pair, **fields}}


def draft_spec(
    slides: list[SlideContent],
    *,
    title: str,
    theme: str = "base",
    out: str | None = None,
    source: str = "a deck",
    media: str | None = None,
    tried: Tried | None = None,
    letters: Letters | None = None,
    covered: Covered | None = None,
) -> Draft:
    """The draft ``.deck.yaml`` for ``slides`` — valid, buildable, undesigned.

    ``theme`` is loaded, not just named: a placement's ``rows:`` indexes that theme's
    own grid, which ``scale: {rows: N}`` moves. A picture drafted as an ``image:`` names
    its file in ``media``, a folder beside the draft; the files are :attr:`Draft.media`.
    ``tried`` puts a slide holding a hand's move, or a box made deeper, to the build, and what
    it refuses is drafted as it was built; without it those are judged by their boxes alone.
    ``letters`` says what ink a build would set the lines over each image in, and a picture whose
    letters would change is given the pair that keeps them.
    ``covered`` says what a build's chrome hides, and a move that has it hide more is not kept.

    Raises:
        ThemeError: ``theme`` names no theme file and no packaged theme.
    """
    room = next((s.room for s in slides if s.room is not None), None)
    loaded = for_room(load_theme(theme), room)
    config: dict = {"theme": theme, "title": title, "out": out or _default_out(title)}
    if room is not None:
        config["room"] = room
    sections = list(dict.fromkeys(s.section for s in slides if s.section))
    if sections:
        config["sections"] = sections
    if any(s.numbered for s in slides):
        config["numbers"] = True
    language = _deck_language(slides)
    if language:
        config["lang"] = language
    other = next((s.built_with for s in slides if s.built_with not in (None, loaded.name)), None)
    header = _HEADER.format(source=source)
    if other:
        header += _ELSEWHERE.format(built=_comment(other), drafted=_comment(loaded.name))
    if sizes := next((s.sizes for s in slides), None):
        header += _RESIZED.format(*sizes)
    parts = [header + _dump(config)]
    unplaced = 0
    folder = media or f"{slug_and_title(title, fallback=_UNNAMEABLE)[0]}.media"
    files: dict[str, bytes] = {}
    for harvested in slides:
        slide, found = _filed(harvested, folder=folder)
        files.update(found)
        rect = content_band(slide, loaded)
        refused: dict[str, str] = {}

        def alone(doc: dict) -> str:
            before = ["title: '-'\n"] * (len(parts) - 1)  # so the build counts to this slide
            return "---\n".join([_dump(config), *before, _dump(doc)])

        doc_of = partial(
            _slide_doc, slide, theme=loaded, rect=rect, own=other is None, language=language
        )
        while True:
            drafted = doc_of(refused=refused)
            # Its moves first: a box is deepened where they leave room.
            held = next((what for what in ("moves", "depths") if what in drafted.edited), None)
            if tried is None or held is None:
                break
            why = tried(alone(drafted.doc), found)
            if why is not None:
                refused[held] = f"the build refuses the slide: {why}"
                continue
            hides = covered(alone(drafted.doc), found) if covered and held == "moves" else {}
            was: dict[str, float] = {}
            if hides and covered:
                home = doc_of(refused={**refused, held: "not kept"})
                was = covered(alone(home.doc), found)
                hides = {k: v for k, v in hides.items() if v > was.get(k, 0.0) + _HIDES_AS_MUCH}
            if not hides:
                break
            refused[held] = min(hides, key=was.__contains__)  # one it did not touch, if any
        if letters is not None and any(item.lettered for item in slide.placed):
            built = letters(alone(drafted.doc), found)
            _keep_letters(drafted.doc, slide.placed, built, theme=loaded)
        unplaced += len(drafted.spilled)
        comments = "".join(f"# not converted: {_comment(it)}\n" for it in _losses(slide.dropped))
        comments += "".join(f"# alt text on {_comment(it)}\n" for it in slide.alt)
        comments += "".join(f"# {_comment(it)}\n" for it in (*slide.remarks, *drafted.remarks))
        if drafted.painted:
            comments += _PAINTED.format(rgb=_comment(drafted.painted))
        if drafted.spilled:
            comments += _SPILLED + "".join(f"#   {_comment(line)}\n" for line in drafted.spilled)
        parts.append(comments + _dump(drafted.doc))
    return Draft("---\n".join(parts), unplaced, files)


def _keep_letters(
    doc: dict, placed: Sequence[Recovered], built: list[str], *, theme: Theme
) -> None:
    """Name in ``doc`` the pair of each image whose lines the file sets in the ink of one pair of
    ``theme`` and the build would set in another's, given the ink it ``built`` each with."""
    over = [item for item in placed if item.sizes]
    drawn = [e["image"] for e in doc.get("place", []) if e.get("image", {}).get("over")]
    if not len(over) == len(built) == len(drawn):
        return
    named = {theme.palette.pair(name).fg: name for name in ("page", "inverse")}
    for item, image, ink in zip(over, drawn, built, strict=True):
        if item.lettered in named and item.lettered != ink:
            scrim = image.get("scrim")
            asked = scrim if isinstance(scrim, dict) else {}
            image["scrim"] = {**asked, "pair": named[item.lettered]}


def _filed(slide: SlideContent, *, folder: str) -> tuple[SlideContent, dict[str, bytes]]:
    """``slide`` with each picture named by its file in ``folder``, and those files —
    a picture the slide has no room for is written too, for the author to place."""
    pictures = tuple(p.within(folder) for p in slide.pictures)
    files = {name: blob for p in pictures for name, blob in p.files}
    placed = []
    for item in slide.placed:
        if item.media:
            found = {name: f"{folder}/{name}" for name, _ in item.media}
            ((component, fields),) = item.body.items()
            named = {k: found[fields[k]] for k in ("src", "poster") if k in fields}
            item = replace(item, body={component: {**fields, **named}})
            files.update((found[name], blob) for name, blob in item.media)
        placed.append(item)
    return replace(slide, pictures=pictures, placed=tuple(placed)), files


def render_spec(
    slides: list[SlideContent],
    *,
    title: str,
    theme: str = "base",
    out: str | None = None,
    source: str = "a deck",
) -> str:
    """The draft's text alone — :func:`draft_spec` also counts what did not fit."""
    return draft_spec(slides, title=title, theme=theme, out=out, source=source).text


def _grids(item: Recovered) -> list[tuple[tuple[str, ...], ...]]:
    """A table read back, or a chart's data, as rows for the transcript."""
    if item.grid:
        return [item.grid]
    if "chart" in item.body:
        return [_chart_grid(item.body["chart"])]
    return []


def _chart_grid(block: dict) -> tuple[tuple[str, ...], ...]:
    data = block["data"]
    if "values" in data[0]:
        names = list(data[0]["values"])
        head = ("category", *names)
        rows = [(str(r["category"]), *(str(r["values"][n]) for n in names)) for r in data]
    else:
        head = tuple(k for k in ("category", "value", "x", "y", "size") if k in data[0])
        rows = [tuple(str(r[k]) for k in head) for r in data]
    return (head, *rows)


def _picture(kind: str, alt: str | None) -> str:
    return f"*{kind}: {alt}*" if alt else f"*{kind}, with no alt text*"


def render_markdown(slides: list[SlideContent], *, title: str) -> str:
    """The deck's words, slide by slide — the shape ``compile/content.py`` writes."""
    lines = [f"# {title}", "", f"{len(slides)} slide(s), read from the file. Not a build.", ""]
    for slide in slides:
        lines += ["---", "", f"## Slide {slide.index}{' *(hidden)*' * slide.hidden}", ""]
        if slide.kicker:
            lines += [f"**{slide.kicker}**", ""]
        if slide.title:
            lines += [f"### {slide.title}", ""]
        if slide.subtitle:
            lines += [slide.subtitle, ""]
        grids = list(slide.tables) + [_chart_grid(c) for c in slide.charts]
        for chart in (*slide.charts, *(p.body["chart"] for p in slide.placed if "chart" in p.body)):
            if chart.get("alt"):
                lines += [f"*alt text on chart: {chart['alt']}*", ""]
        for placed in slide.placed:
            for component, kind in (("image", "picture"), ("video", "video")):
                if component in placed.body:
                    lines += [_picture(kind, placed.body[component].get("alt")), ""]
            if placed.body.get("icon", {}).get("alt"):
                icon = placed.body["icon"]
                lines += [f"*alt text on icon {icon['name']}: {icon['alt']}*", ""]
            if placed.words:
                lines += [f"- {word}" for word in placed.words] + [""]
            grids += _grids(placed)
        for block in (*slide.blocks, *(tuple(card.values()) for card in slide.cards)):
            lines += [f"- {line}" for line in block] + [""]
        for grid in grids:
            if not grid:
                continue
            lines.append("| " + " | ".join(grid[0]) + " |")
            lines.append("|" + "---|" * len(grid[0]))
            lines += ["| " + " | ".join(row) + " |" for row in grid[1:]]
            lines.append("")
        if slide.notes:
            lines += [f"> {line}" for line in slide.notes.splitlines()] + [""]
        for found in slide.pictures:
            lines += [_picture(found.kind, found.alt), ""]
        for item in _losses(slide.dropped):
            lines += [f"*not converted: {item}*", ""]
        for item in slide.alt:
            lines += [f"*alt text on {item}*", ""]
    return "\n".join(lines).rstrip() + "\n"
