"""A mark beside a heading and a line of body copy, one row per item.

The marker is an accent dot unless the item names an ``icon:``, in which case
it is that glyph — the rail is the same either way, so a list can mix them.
"""

from __future__ import annotations

from typing import Any

from deckwright.errors import LayoutError
from deckwright.layouts.components import BodyResult, Measured, RevealItem, component
from deckwright.layouts.registry import Disc, SlideCtx
from deckwright.spec._scalars import has_text
from deckwright.theme.model import Rect
from deckwright.utils.color import AA_LARGE, contrast_ratio, stands_off
from deckwright.utils.shapes import ANCHOR, rrect, textbox

from deckwright.components._shape import known_fields, known_item_fields
from deckwright.components._cardgeom import copy_height
from deckwright.components._shared import (
    HEAD_SPACE_AFTER_PT,
    LINE_HEIGHT,
    body,
    box_of,
    head,
    heading_band,
    mark_side,
    place_mark,
    require_list,
)

_DOT = 0.17
_TEXT_INDENT = 0.42
# Leading between rows, in body line-heights. Short lists drift apart if leftover room
# is shared out without a ceiling; past it the block sits at the top of the rect.
_MAX_LEAD = 1.6 * LINE_HEIGHT


def _min_row(ctx: SlideCtx) -> float:
    """A row is never shorter than one heading line plus its space-after."""
    return (LINE_HEIGHT * ctx.style("head").size + HEAD_SPACE_AFTER_PT) / 72


_FIELDS = ("items", "heading")
_ITEM_FIELDS = frozenset({"head", "body", "icon"})


def _items(ctx: SlideCtx) -> list[dict[str, Any]]:
    """The rows as written, each checked.

    Text is set flush against the dot rail, so ``align`` is refused: centred or
    right-set copy would drift away from the marker it belongs to.
    """
    if ctx.align != "left":
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'callouts'): align {ctx.align!r} would "
            f"pull each row's text away from its dot; 'callouts' sets text flush to the "
            f"dot rail"
        )
    known_fields(ctx, _FIELDS)
    items = require_list(ctx, "items")
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict) or "head" not in item:
            raise LayoutError(
                f"slide {ctx.spec.index} (component 'callouts'): item {index} needs a 'head'"
            )
        known_item_fields(ctx, item, _ITEM_FIELDS, index=index)
    return items


def _indent(ctx: SlideCtx, item: dict[str, Any]) -> float:
    return mark_side(ctx) + ctx.grid.gutter if item.get("icon") else _TEXT_INDENT


def _heights(ctx: SlideCtx, items: list[dict[str, Any]]) -> list[float]:
    """Each row as deep as its own copy at its own measure: a dot and a glyph indent
    differently, so equal lanes would let a long body run into the row beneath it."""
    return [
        max(
            copy_height(
                ctx.theme,
                width=ctx.body_rect.width - _indent(ctx, i),
                heading=str(i["head"]),
                copy=str(i.get("body", "")),
            ),
            _min_row(ctx),
        )
        for i in items
    ]


def _lead(ctx: SlideCtx, slack: float, rows: int) -> float:
    """The space between two rows: what is left over shared out, up to a ceiling."""
    if rows < 2:
        return 0.0
    return min(slack / (rows - 1), _MAX_LEAD * ctx.style("body").size / 72)


def _measure(ctx: SlideCtx) -> Measured:
    items = _items(ctx)
    above = heading_band(ctx) if str(ctx.body.get("heading", "")) else 0.0
    needed = sum(_heights(ctx, items))
    slack = max(ctx.body_rect.height - above - needed, 0.0)
    return Measured(above + needed + _lead(ctx, slack, len(items)) * (len(items) - 1))


@component("callouts", measure=_measure)
def callouts(ctx: SlideCtx) -> BodyResult:
    """One dot-plus-text row per item; one reveal group each."""
    items = _items(ctx)
    heading = str(ctx.body.get("heading", "")) or None
    rect = _below_heading(ctx, ctx.body_rect, heading)
    heights = _heights(ctx, items)
    needed = sum(heights)
    if needed > rect.height:
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'callouts'): {len(items)} items need "
            f"{needed:.2f}in of height but the body rect is only {rect.height:.2f}in "
            f"— split the slide or shorten the copy"
        )
    lead = _lead(ctx, rect.height - needed, len(items))
    groups: list[list[RevealItem]] = []
    if heading is not None:
        groups.append([(_heading(ctx, heading, rect.top - heading_band(ctx)), "text")])
    top = rect.top

    for index, item in enumerate(items):
        indent, frame_h = _indent(ctx, item), heights[index]
        if item.get("icon"):
            side = mark_side(ctx)
            marker: RevealItem = (
                place_mark(ctx, str(item["icon"]), Rect(rect.left, top, side, side)),
                "figure",
            )
        else:
            box = Rect(rect.left, top + 0.06, _DOT, _DOT)
            accent = _dot_colour(ctx, box)
            dot = rrect(ctx.slide, box.left, box.top, _DOT, _DOT, ctx.rgb(accent), radius=0.5)
            ctx.manifest.record(dot, fill=accent, ground=ctx.behind(box, ink=accent))
            ctx.painted.append((box, Disc(accent)))
            marker = (dot.shape_id, "surface")

        tf = textbox(
            ctx.slide,
            rect.left + indent,
            top,
            rect.width - indent,
            frame_h,
            anchor=ANCHOR["top"],
        )
        marked = ctx.emphasis_at(box_of(tf._parent))
        ink, paper = head(ctx, tf, str(item["head"]), first=True, marked=marked)
        if has_text(item.get("body")):
            body(ctx, tf, str(item["body"]), marked=marked)
        ctx.manifest.record(
            tf._parent,
            lines=[str(item["head"])] + ([str(item["body"])] if has_text(item.get("body")) else []),
            font_pt=ctx.style("head").size,
            line_pt=[ctx.style("head").size]
            + ([ctx.style("body").size] if has_text(item.get("body")) else []),
            # Two paragraph colours (head ink, body muted); record the head's —
            # it's the dominant, larger-and-bolder run, matching the font_pt above.
            fg=ink,
            bg=paper,
            emphasis=marked,
        )
        groups.append([marker, (tf._parent.shape_id, "text")])
        top += frame_h + lead

    return BodyResult(groups=groups, height=needed + lead * (len(items) - 1))


def _below_heading(ctx: SlideCtx, rect: Rect, heading: str | None) -> Rect:
    """The rows' rect, with a band taken off the top when a heading is set."""
    if heading is None:
        return rect
    band = heading_band(ctx)
    if rect.height <= band:
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'callouts'): a 'heading' needs "
            f"{band:.2f}in and the placement is only {rect.height:.2f}in tall"
        )
    return Rect(rect.left, rect.top + band, rect.width, rect.height - band)


def _heading(ctx: SlideCtx, text: str, top: float) -> int:
    frame = textbox(ctx.slide, ctx.body_rect.left, top, ctx.body_rect.width, heading_band(ctx))
    marked = ctx.emphasis_at(box_of(frame._parent))
    _, paper = head(ctx, frame, text, first=True, marked=marked)
    ctx.manifest.record(frame._parent, text=text, bg=paper, emphasis=marked)
    return frame._parent.shape_id


def _dot_colour(ctx: SlideCtx, box: Rect) -> str:
    """``accent-1`` wherever it stands off its ground, by `qa`'s own test. Where it does not —
    an `accent-1` slide — the dot gives way as a mark does: to the first accent clearing 3:1,
    then the slide's ink. A hue alone barely shows on a dot this small."""
    palette = ctx.theme.palette
    first = palette.role(palette.accents[0])
    if stands_off(first, ctx.behind(box, ink=first)):
        return first
    for name in palette.accents[1:]:
        colour = palette.role(name)
        if contrast_ratio(colour, ctx.behind(box, ink=colour)) >= AA_LARGE:
            return colour
    return ctx.pair.fg
