"""Place everything on a slide: what its ``at:`` puts somewhere, then what hangs below that.

A placement hangs when its ``at:`` is ``below:`` another. Its top is known only once that one
has a depth, so a slide is laid from the top down, before anything on it is drawn. The rules
are in ``docs/placement.md``.
"""

from __future__ import annotations

import dataclasses

from deckwright.errors import LayoutError
from deckwright.layouts.components import Measured, get_component, measure_of
from deckwright.layouts.place import (
    Placed,
    check_placements,
    clear_reserved,
    resolve_at,
    resolve_cols,
)
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect

# What ends at its content once something hangs from it; the rest fill what they are given.
_HUGS = ("table", "equation", "callouts", "prose")
# A column gives up a gutter for the air beside it, or this share of itself where that is less.
_COLUMN_AIR = 1 / 12
# Inches. Two tops this close are one height, and a depth this small is none.
_LEVEL = 0.005
_SNUG = 0.0006


def snug(depth: float) -> float:
    """A measured ``depth`` in inches, up past itself to the thousandth, as the manifest records
    it, so no component's own fit check turns on a rounding, here or in a deck drafted back."""
    return round(depth + _SNUG, 3)


def place_all(ctx: SlideCtx, area: Rect) -> list[Placed | None]:
    """Every placement's rectangle, in the slide's order; None for an arrow with no ``at:``,
    which has none until its line is drawn.

    Two gutters go between a placement and what hangs from it, or one under a table. A slide
    refused that way is laid again with one throughout, and that refusal is the one raised.

    Raises:
        LayoutError: something does not fit, or two placements share ground.
    """
    slide = _Slide(ctx, area)
    if not slide.above:
        return slide.lay(gutters=1)
    try:
        return slide.lay(gutters=2)
    except LayoutError:
        return slide.lay(gutters=1)


@dataclasses.dataclass(frozen=True)
class _Spot:
    """Where one placement went."""

    rect: Rect
    exact: bool  # a `box:`, or hung in a chain from one, so the canvas bounds it
    measured: Measured | None = None
    rest: bool = False  # hung, with no depth of its own: it took the rest of the slide


class _Slide:
    """One slide's placements, each known by its index in ``place:``."""

    def __init__(self, ctx: SlideCtx, area: Rect) -> None:
        self.ctx, self.area, self.grid = ctx, area, ctx.grid
        self.items = ctx.spec.place
        ids = {p.id: i for i, p in enumerate(self.items) if p.id is not None}
        self.above = {i: ids[p.at["below"]] for i, p in enumerate(self.items) if "below" in p.at}

    def lay(self, *, gutters: int) -> list[Placed | None]:
        spots = self._descend(gutters, lowered={})
        lowered = self._lowered(spots)
        if lowered:
            spots = self._descend(gutters, lowered=lowered)
        placed: list[Placed | None] = [None] * len(self.items)
        for i, spot in spots.items():
            placed[i] = Placed(
                self._where(i),
                spot.rect,
                bleed=self.items[i].bleed,
                exact=spot.exact,
                hangs=i in self.above,
                rest=spot.rest,
            )
        given = [item for item in placed if item is not None]
        check_placements(given, area=self.area, grid=self.grid, reserved=self.ctx.theme.reserve)
        return placed

    def _descend(self, gutters: int, *, lowered: dict[int, float]) -> dict[int, _Spot]:
        """Every spot, from the top of the slide down. ``lowered`` is how far down its rows
        each group starts."""
        spots = {
            i: self._given(i, lowered.get(i, 0.0))
            for i, p in enumerate(self.items)
            if i not in self.above and not p.follows_its_ends
        }
        waiting = set(self.above)
        while waiting:
            tops = {i: self._top(i, spots, gutters) for i in waiting if self.above[i] in spots}
            top = min(tops.values())
            level = sorted(i for i in tops if tops[i] - top <= _LEVEL)
            spots.update(self._level(level, top, spots))
            waiting.difference_update(level)
        return spots

    def _top(self, i: int, spots: dict[int, _Spot], gutters: int) -> float:
        up = self.above[i]
        under = 1 if self.items[up].component == "table" else gutters
        return spots[up].rect.bottom + under * self.grid.gutter

    def _given(self, i: int, lowered: float) -> _Spot:
        """A placement its ``at:`` puts somewhere, cut to its content if something hangs from
        it and it does not fill what it is given."""
        p = self.items[i]
        exact = "box" in p.at
        # A box: is exact geometry the author wrote, so it is never narrowed — it
        # meets the reserved regions in check_placements instead.
        steps_aside = not exact and not p.bleed
        rect = resolve_at(p.at, grid=self.grid, area=self.area, where=self._where(i))
        if p.at and not exact:
            rect = self._beside_a_rail(rect)
        if p.component not in _HUGS or i not in self.above.values():
            return _Spot(self._clear(i, rect) if steps_aside else rect, exact)
        measured = self._fitted(i, rect)
        cut = Rect(rect.left, rect.top + lowered, rect.width, measured.depth)
        clear = self._clear(i, cut) if steps_aside else cut
        if clear.width < cut.width:
            measured = self._fitted(i, Rect(clear.left, rect.top, clear.width, rect.height))
            cut = Rect(clear.left, cut.top, clear.width, measured.depth)
        return _Spot(cut, exact, measured)

    def _level(self, level: list[int], top: float, spots: dict[int, _Spot]) -> dict[int, _Spot]:
        """The placements that start at one height, whichever they hang from: its cards all
        come out as deep as the deepest."""
        across = {i: self._across(i, spots) for i in level}
        found = {i: self._under(i, across[i], top, spots) for i in level}
        depths = self._depths(found, top)
        for i in level:
            left, width = across[i]
            if "cols" in self.items[i].at and depths[i] > 0:
                clear = self._clear(i, Rect(left, top, width, depths[i]))
                if clear.width < width:
                    across[i] = clear.left, clear.width
                    found[i] = self._under(i, across[i], top, spots)
        depths = self._depths(found, top)
        for i in sorted(level, key=lambda i: m.depth if (m := found[i]) else 0.0, reverse=True):
            self._refuse_no_room(i, depths[i], top, found[i], spots)
        return {
            i: _Spot(
                Rect(across[i][0], top, across[i][1], depths[i]),
                spots[self.above[i]].exact,
                found[i],
                rest=found[i] is None,
            )
            for i in level
        }

    def _depths(self, found: dict[int, Measured | None], top: float) -> dict[int, float]:
        depths = {i: m.depth if m else self.area.bottom - top for i, m in found.items()}
        cards = {i: depths[i] for i in found if self.items[i].component == "card"}
        return depths | dict.fromkeys(cards, max(cards.values(), default=0.0))

    def _across(self, i: int, spots: dict[int, _Spot]) -> tuple[float, float]:
        """The left and the width of what hangs: the grid's, a column's, or its target's."""
        at, up = self.items[i].at, spots[self.above[i]]
        if "cols" in at:
            left, width = resolve_cols(at["cols"], grid=self.grid, where=self._where(i))
            rect = self._beside_a_rail(Rect(left, 0.0, width, 1.0))
            return rect.left, rect.width
        if "column" not in at:
            return up.rect.left, up.rect.width
        left, width = self._column(i, up)
        air = min(self.grid.gutter, width * _COLUMN_AIR)
        return left + air / 2, width - air

    def _column(self, i: int, up: _Spot) -> tuple[float, float]:
        words, target = self.items[i].at["column"], self.items[self.above[i]]
        if target.component != "table" or up.measured is None:
            raise LayoutError(
                f"{self._where(i)}: {target.id!r} is a {target.component}, and only a table has "
                f"columns; leave 'column' out to take its width"
            )
        hits = [(left, width) for cell, left, width in up.measured.columns if cell == words]
        if len(hits) == 1:
            return hits[0]
        row = ", ".join(cell for cell, _, _ in up.measured.columns)
        name = repr(target.id)
        many = f"{len(hits)} columns of {name} are" if hits else f"no column of {name} is"
        raise LayoutError(f"{self._where(i)}: {many} headed {words!r}; its first row reads: {row}")

    def _under(
        self, i: int, across: tuple[float, float], top: float, spots: dict[int, _Spot]
    ) -> Measured | None:
        left, width = across
        room = max(self._foot(i, spots) - top, 0.0)
        return self._measure(i, Rect(left, top, width, room))

    def _foot(self, i: int, spots: dict[int, _Spot]) -> float:
        """How far down a placement with a depth of its own may reach."""
        return self.grid.slide_h if spots[self.above[i]].exact else self.area.bottom

    def _refuse_no_room(
        self,
        i: int,
        depth: float,
        top: float,
        measured: Measured | None,
        spots: dict[int, _Spot],
    ) -> None:
        up, target = spots[self.above[i]], self.items[self.above[i]]
        left = (self.area.bottom if measured is None else self._foot(i, spots)) - top
        where, name = self._where(i), repr(target.id)
        if left <= _LEVEL and up.rest:
            raise LayoutError(
                f"{where}: {name} takes the rest of the slide, so nothing fits below it; hang "
                f"{name} last"
            )
        if left <= _LEVEL and up.measured is None:
            raise LayoutError(
                f"{where}: {name} runs to the bottom of the slide, so nothing fits below it; "
                f"bound {name} with {"a shallower 'box:'" if up.exact else "'rows:'"}"
            )
        if measured is None and left <= _LEVEL:
            raise LayoutError(
                f"{where}: nothing is left below {name} above the bottom margin; shorten what "
                f"is above it, or split the slide"
            )
        if depth <= left + _LEVEL:
            return
        disc = self.items[i].component == "ellipse"
        edge = "the foot of the slide" if up.exact else "the bottom margin"
        raise LayoutError(
            f"{where}: needs {depth:.2f}in below {name}{', as deep as it is wide,' * disc} and "
            f"{max(left, 0.0):.2f}in is left above {edge}; {"give it fewer 'cols:', " * disc}"
            f"shorten what is above it, or split the slide"
        )

    def _lowered(self, spots: dict[int, _Spot]) -> dict[int, float]:
        """How far each group moves down for its target's ``anchor:``, to share out the rows
        that target was given. One that takes the rest of the slide, or runs past those rows,
        stays."""
        out = {}
        for i in {self._root(i) for i in self.above}:
            p = self.items[i]
            if p.anchor == "top" or p.bleed:
                continue
            group = [spots[j] for j in spots if self._root(j) == i]
            given = resolve_at(p.at, grid=self.grid, area=self.area, where=self._where(i))
            slack = given.bottom - max(spot.rect.bottom for spot in group)
            if slack > 0 and not any(spot.rest for spot in group):
                out[i] = slack / 2 if p.anchor == "middle" else slack
        return out

    def _root(self, i: int) -> int:
        while i in self.above:
            i = self.above[i]
        return i

    def _fitted(self, i: int, rect: Rect) -> Measured:
        """What a placement that hugs its content takes of ``rect``, refused by the component
        itself when that is more than there is."""
        measured = self._measure(i, rect)
        assert measured is not None
        if measured.depth > rect.height + 2 * _SNUG:
            get_component(self.items[i].component)(self._in(i, rect))
        return measured

    def _measure(self, i: int, rect: Rect) -> Measured | None:
        """What placement ``i`` takes of ``rect``, which is all the room there is for it."""
        measure = measure_of(self.items[i].component)
        if measure is None:
            return None
        measured = measure(self._in(i, rect))
        return dataclasses.replace(measured, depth=snug(measured.depth))

    def _in(self, i: int, rect: Rect) -> SlideCtx:
        p = self.items[i]
        return dataclasses.replace(
            self.ctx, component=p.component, body=p.body, rect=rect, align=p.align, anchor=p.anchor
        )

    def _clear(self, i: int, rect: Rect) -> Rect:
        reserved = self.ctx.theme.reserve
        return clear_reserved(rect, reserved=reserved, grid=self.grid, where=self._where(i))

    def _beside_a_rail(self, rect: Rect) -> Rect:
        """Under ``chrome: side``, ``rect``'s columns read as fractions of the band beside the
        rail rather than of the whole content width: ``cols: full`` is the rest of the slide."""
        if self.ctx.spec.chrome_preset != "side":
            return rect
        scale = self.area.width / self.grid.content_w
        left = self.area.left + (rect.left - self.grid.left) * scale
        return Rect(left, rect.top, rect.width * scale, rect.height)

    def _where(self, i: int) -> str:
        return f"slide {self.ctx.spec.index} placement {i + 1} ({self.items[i].component})"
