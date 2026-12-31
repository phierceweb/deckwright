"""A placement moved by hand: how far it went from where the build recorded it, and whether a
draft can put it there. And one of `prose` retyped by hand: whether a draft can make it deeper.

A text box fits itself to its words, so one that was retyped has a new height and no new place.
A shape's place is therefore the point that stays still while it is fitted: its left edge, at
the top, middle or bottom its words are anchored to.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from statistics import fmean
from typing import TYPE_CHECKING, Any

from pptx.oxml.ns import qn
from pw_foundation.exceptions import FlowException

from deckwright.errors import LayoutError
from deckwright.layouts.components import measure_of
from deckwright.layouts.hang import snug
from deckwright.layouts.place import Placed, check_placements
from deckwright.layouts.registry import SlideCtx
from deckwright.spec._fit import _rect
from deckwright.spec._themeback import _box
from deckwright.spec._tree import slide_box
from deckwright.spec.matching import NEAR, Drawn
from deckwright.spec.model import SlideSpec
from deckwright.theme.model import Rect, Theme

if TYPE_CHECKING:
    from deckwright.spec._recover import Recovered

EMU_PER_INCH = 914400
# How far down its box a text frame holds its words still, by `a:bodyPr`'s anchor.
_HELD = {"ctr": 0.5, "b": 1.0}
# How far down its box a placement's edge stays still as it deepens, by its `anchor:`.
_KEPT = {"top": 0.0, "middle": 0.5, "bottom": 1.0}

APART = "its shapes were moved apart; drafted where the build put it"
FIXED = "{} was moved sideways, and a grid is drawn at the theme's own columns"
RESIZED = "resized by hand; drafted at the size the build gave it"


@dataclass(frozen=True)
class Move:
    """What was done by hand to where a placement's shapes sit."""

    by: tuple[float, float] | None = None  # inches right and down, where they all went that far
    apart: bool = False
    resized: bool = False  # a shape holding no words has another size


def moved(shapes: Sequence[Any], built: Drawn) -> Move:
    """How ``shapes`` have moved since ``built`` recorded them; one it does not name is not
    judged."""
    shifts: list[tuple[float, float]] = []
    resized = False
    for shape in shapes:
        was, said = built.get(str(shape.name), (None, ""))
        box = slide_box(shape)
        if was is None or box is None or was[0] != was[0]:  # a record with no box holds NaN
            continue
        now = tuple(round(v / EMU_PER_INCH, 3) for v in box)
        frame = shape.text_frame if shape.has_text_frame else None
        worded = shape.has_table or bool(said) or bool(frame and frame.text.strip())
        held = _held(frame) if frame is not None and worded else 0.0
        shifts.append((now[0] - was[0], now[1] + held * now[3] - was[1] - held * was[3]))
        resized |= not worded and any(abs(now[i] - was[i]) > NEAR for i in (2, 3))
    if not shifts:
        return Move()
    across, down = zip(*shifts, strict=True)
    if any(max(axis) - min(axis) > NEAR for axis in (across, down)):
        return Move(apart=True, resized=resized)
    by = (fmean(across), fmean(down))
    return Move(by if any(abs(v) > NEAR for v in by) else None, resized=resized)


def _held(frame) -> float:
    properties = frame._txBody.find(qn("a:bodyPr"))
    return _HELD.get(properties.get("anchor", "t") if properties is not None else "t", 0.0)


def shifted(
    box: tuple[float, float, float, float], by: tuple[float, float], canvas: tuple[int, int]
) -> tuple[float, float, float, float]:
    """``box``, in fractions of the ``canvas``, moved ``by`` inches right and down."""
    x, y, w, h = box
    return x + by[0] * EMU_PER_INCH / canvas[0], y + by[1] * EMU_PER_INCH / canvas[1], w, h


def settle(
    placed: tuple[Recovered, ...], *, theme: Theme, area: Rect, refused: str | None = None
) -> tuple[tuple[Recovered, ...], list[str]]:
    """``placed`` with each moved placement where it was moved to, if the build would take the
    slide so, and otherwise ``placed`` itself; and a comment on each move.

    A slide's moves stand or fall together: one kept without another could be judged only
    against a slide nobody made. ``refused`` is what the build said of the slide with them kept.
    """
    if not any(item.moved for item in placed):
        return placed, []
    stuck = next((item for item in placed if item.stuck), None)
    refused = FIXED.format(stuck.token) if stuck else refused
    there = tuple(_there(item) for item in placed)
    comments = []
    for item in placed:
        if item.moved is None:
            continue
        why = refused or _refusal(there, named=item.token, theme=theme, area=area)
        comments.append(
            f"{item.token}: moved by hand; drafted where it sits now"
            if why is None
            else f"{item.token}: moved by hand to x {item.moved[0]:.0%}, y {item.moved[1]:.0%}, "
            f"where {why}; drafted where the build put it"
        )
    return (placed if why else there), comments


def _there(item: Recovered) -> Recovered:
    """``item`` where a hand moved it, a line's points as far on as its box."""
    if item.moved is None:
        return item
    by = [item.moved[i] - item.box[i] for i in (0, 1)]
    body = item.body
    if arrow := body.get("connector"):
        ends = {k: arrow[k] for k in ("from", "to") if not isinstance(arrow[k], str)}
        ends = {k: [round(at + d, 5) for at, d in zip(p, by, strict=True)] for k, p in ends.items()}
        body = {"connector": {**arrow, **ends}}
    return replace(item, box=item.moved, bleed=item.moved_bleeds, body=body)


def deepen(
    placed: tuple[Recovered, ...],
    *,
    index: int,
    theme: Theme,
    area: Rect,
    refused: str | None = None,
) -> tuple[tuple[Recovered, ...], list[str]]:
    """``placed``, on slide ``index``, with each `prose` reworded by hand as deep as its paragraphs
    need, where its box is shallower and the build would take the slide so; and a comment on each.
    A slide's stand or fall together, as its moves do, and ``placed`` itself is what is left of
    them. One the build cannot measure in ``theme`` keeps its box.
    """
    slide_h = theme.scale.slide_h
    short: dict[str, float] = {}
    comments = []
    for item in placed:
        if not item.reworded:
            continue
        try:
            needs = _needed(item, index=index, theme=theme, area=area)
        except FlowException as unmeasured:
            comments.append(
                f"{item.token}: its depth was not measured: {unmeasured}; drafted at the depth the "
                f"build gave it"
            )
            continue
        if needs is not None:
            short[item.token] = needs
    if not short:
        return placed, comments
    there = tuple(
        replace(item, box=_deeper(item, short[item.token] / slide_h))
        if item.token in short
        else item
        for item in placed
    )
    for item in placed:
        if item.token not in short:
            continue
        needs, had = short[item.token], item.box[3] * slide_h
        why = refused or _refusal(there, named=item.token, theme=theme, area=area)
        comments.append(
            f"{item.token}: made {needs - had:.2f}in deeper to hold its paragraphs"
            if why is None
            else f"{item.token}: its paragraphs need {needs:.2f}in and its box is {had:.2f}in "
            f"deep; made that deep, {why}; drafted at the depth the build gave it"
        )
    return (placed if why else there), comments


def _needed(item: Recovered, *, index: int, theme: Theme, area: Rect) -> float | None:
    """The depth in inches a drafted ``item`` needs, where the build would find its box
    shallower."""
    measure = measure_of(item.component)
    if measure is None:
        return None
    rect = _rect({"box": _box(*item.box)}, theme=theme, band=area)
    body = item.body[item.component]
    ctx = SlideCtx(
        None, theme, SlideSpec(index=index), None, component=item.component, body=body, rect=rect
    )
    depth = measure(ctx).depth
    return snug(depth) if depth > rect.height else None


def _deeper(item: Recovered, depth: float) -> tuple[float, float, float, float]:
    """``item``'s box at ``depth``, a fraction of the canvas, the edge its ``anchor:`` holds
    where it was."""
    x, y, w, h = item.box
    return x, y - _KEPT[item.anchor] * (depth - h), w, depth


def _refusal(there: tuple[Recovered, ...], *, named: str, theme: Theme, area: Rect) -> str | None:
    """Why the build would refuse the slide so placed, in its own words, or None."""
    boxes = [
        Placed(
            "it" if item.token == named else item.token,
            _rect({"box": _box(*item.box)}, theme=theme, band=area),
            bleed=item.bleed,
            exact=True,
        )
        for item in there
        if item.stands
    ]
    try:
        check_placements(boxes, area=area, grid=theme.grid, reserved=theme.reserve)
    except LayoutError as refused:
        return str(refused).replace(": ", " ", 1)
    return None
