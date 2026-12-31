"""A line with an end at a point: whether a hand moved it, by how far each of its ends has gone
since the build drew it.

An end at a point is the line's own. One at a placement's ``id:`` is drafted at that placement,
so it is judged by where the placement goes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from pptx.oxml.ns import qn

from deckwright.spec._moves import EMU_PER_INCH, Move, moved, shifted
from deckwright.spec._tree import slide_point
from deckwright.spec.matching import NEAR, Drawn

if TYPE_CHECKING:
    from deckwright.spec._recover import Recovered

Point = tuple[float, float]

PULLED = "its ends were moved apart; drafted where the build put it"
_NOWHERE = (0.0, 0.0)


def lines_moved(
    placed: Sequence[Recovered],
    drew: Mapping[str, Sequence[Any]],
    built: Drawn,
    *,
    canvas: tuple[int, int],
) -> tuple[list[Recovered], list[str]]:
    """``placed`` with where a hand moved each line to, and a note on each one it pulled apart.

    ``drew`` is each placement's shapes, by its token.
    """
    out: list[Recovered] = []
    pulled: list[str] = []
    went: dict[str, Point] = {}  # how far each goes, in inches, by the name an end can use
    for item in placed:  # all of them first: a line may lie before the card it ends at
        if item.moved is not None and (name := _name(item)):
            across, down = (
                (item.moved[i] - item.box[i]) * canvas[i] / EMU_PER_INCH for i in (0, 1)
            )
            went[name] = (across, down)
    for item in placed:  # in order: a line it ends at comes before it
        if arrow := item.body.get("connector"):
            ends = (arrow.get("from"), arrow.get("to"))
            move = _line_move(ends, drew[item.token][0], built, canvas=canvas, went=went)
            if move.apart:
                pulled.append(f"{item.token}: {PULLED}")
            if move.by:
                item = replace(item, moved=shifted(item.box, move.by, canvas))
            by = move.by or _carried(ends, went)
            if by and not move.by and item.bleed:
                # Its box is its own, and what ends at it ends at the box: that went if it did.
                by = by if _near(by, moved(drew[item.token], built).by) else None
                item = replace(item, moved=shifted(item.box, by, canvas)) if by else item
            if by and (name := _name(item)):
                went[name] = by
        out.append(item)
    return out, pulled


def _name(item: Recovered) -> str | None:
    """What an end is given to mean ``item``: a morph's own name is not one."""
    return item.id or (None if item.morph else item.key)


def _carried(ends: tuple[Any, Any], went: Mapping[str, Point]) -> Point | None:
    """How far a line between two placements goes with them, where both go the same way."""
    if not all(isinstance(end, str) for end in ends):
        return None
    start, end = (went.get(name) for name in ends)
    return start if start and _near(start, end) else None


def _line_move(
    ends: tuple[Any, Any],
    shape,
    built: Drawn,
    *,
    canvas: tuple[int, int],
    went: Mapping[str, Point],
) -> Move:
    if all(isinstance(end, str) for end in ends):
        return Move()  # it goes where they go
    gone = _gone(shape, built, ends=ends, canvas=canvas)
    if gone is None:
        return Move()
    drafted = [went.get(end, _NOWHERE) if isinstance(end, str) else None for end in ends]
    if all(_near(by, _NOWHERE) or _near(by, to) for by, to in zip(gone, drafted, strict=True)):
        return Move()
    if _near(*gone) and all(to is None or _near(gone[0], to) for to in drafted):
        return Move(gone[0])
    return Move(apart=True)


def _gone(
    shape, built: Drawn, *, ends: tuple[Any, Any], canvas: tuple[int, int]
) -> tuple[Point, Point] | None:
    """How far right and down each end of the line has gone, in inches. Its two ends are opposite
    corners of its box, and a point of ``ends`` says which."""
    was, _ = built.get(str(shape.name), (None, ""))
    if was is None or was[0] != was[0]:  # a record with no box holds NaN
        return None
    known = 1 if isinstance(ends[0], str) else 0
    past = [
        float(ends[known][i]) * canvas[i] / EMU_PER_INCH > was[i] + was[i + 2] / 2 for i in (0, 1)
    ]
    start = tuple(float(far != bool(known)) for far in past)
    gone = []
    for n, corner in enumerate((start, tuple(1 - at for at in start))):
        # A connector's own box runs from its start to its end, and its flips say which way.
        within = (float(n), float(n)) if shape._element.tag == qn("p:cxnSp") else corner
        now = slide_point(shape, *within)
        if now is None:
            return None
        x, y = (now[i] / EMU_PER_INCH - was[i] - corner[i] * was[i + 2] for i in (0, 1))
        gone.append((x, y))
    return gone[0], gone[1]


def _near(by: Point, to: Point | None) -> bool:
    return to is not None and all(abs(a - b) <= NEAR for a, b in zip(by, to, strict=True))
