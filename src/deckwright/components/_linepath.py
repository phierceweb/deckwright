"""What a drawn line lies on, read along the line rather than from the box around it."""

from __future__ import annotations

from itertools import pairwise
from math import ceil, hypot

from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect

Point = tuple[float, float]

# Inches. A spot is read every ``_APART`` along a line, and reaches ``_REACH`` around itself.
_APART = 0.05
_REACH = 0.0001
# The two halves of PowerPoint's ``curvedConnector3``, as fractions of the box it spans.
_CURVE = (
    ((0.0, 0.0), (0.25, 0.0), (0.5, 0.25), (0.5, 0.5)),
    ((0.5, 0.5), (0.5, 0.75), (0.75, 1.0), (1.0, 1.0)),
)
_CHORDS = 16


def under(ctx: SlideCtx, path: list[Point], *, ink: str) -> list[str]:
    """Every colour painted under the line through ``path``, as hex.

    Read between its ends, never at them: a line joining two cards stops at their edges
    and lies on neither.
    """
    found: dict[str, None] = {}
    for (ax, ay), (bx, by) in pairwise(path):
        spots = max(1, ceil(hypot(bx - ax, by - ay) / _APART))
        for n in range(spots):
            along = (n + 0.5) / spots
            x, y = ax + (bx - ax) * along, ay + (by - ay) * along
            spot = Rect(x - _REACH, y - _REACH, 2 * _REACH, 2 * _REACH)
            found.update(dict.fromkeys(ctx.surfaces(spot, ink=ink)))
    return list(found)


def curve(start: Point, end: Point) -> list[Point]:
    """The points a curved connector from ``start`` to ``end`` is drawn through."""
    (x0, y0), (x1, y1) = start, end
    points = [start]
    for bends in _CURVE:
        for n in range(1, _CHORDS + 1):
            t = n / _CHORDS
            weights = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
            across = sum(w * x for w, (x, _) in zip(weights, bends, strict=True))
            down = sum(w * y for w, (_, y) in zip(weights, bends, strict=True))
            points.append((x0 + (x1 - x0) * across, y0 + (y1 - y0) * down))
    return points
