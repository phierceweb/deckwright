"""The line set under a chart or a table: where its numbers came from, or what they leave out."""

from __future__ import annotations

from dataclasses import dataclass

from deckwright.errors import LayoutError
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect
from deckwright.utils.shapes import para, textbox
from deckwright.utils.text import LINE_HEIGHT, wrapped_lines

from deckwright.components._shape import _where

_RUNG = "caption"
_GAP_RUNG = 0.0133  # of the canvas height, as under `stats`


@dataclass(frozen=True)
class Caption:
    """The words, and the height they take with the gap above them."""

    text: str
    gap: float
    height: float

    @property
    def extent(self) -> float:
        return self.gap + self.height


def caption_of(ctx: SlideCtx, *, width: float) -> Caption | None:
    """The placement's ``caption:``, measured at ``width``; None without one.

    Raises:
        LayoutError: the caption is not words.
    """
    raw = ctx.body.get("caption")
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)) or not str(raw).strip():
        raise LayoutError(
            f"{_where(ctx)}: 'caption' is the line set under the figure, so it must be "
            f"words; got {raw!r}"
        )
    text = str(raw).strip()
    style = ctx.style(_RUNG)
    lines = wrapped_lines(text, width_in=width, size_pt=style.size, face=ctx.theme.font_for(style))
    return Caption(text, ctx.theme.scale.y(_GAP_RUNG), lines * style.size * LINE_HEIGHT / 72)


def place_caption(ctx: SlideCtx, caption: Caption, *, left: float, top: float, width: float):
    """Set ``caption`` under a figure whose foot is at ``top``; returns the shape."""
    style = ctx.style(_RUNG)
    box = Rect(left, top + caption.gap, width, caption.height)
    tf = textbox(ctx.slide, box.left, box.top, box.width, box.height)
    ink, paper = ctx.text_ink(box, size_pt=style.size, muted=True)
    marked = ctx.emphasis_at(box)
    para(
        tf,
        caption.text,
        style.size,
        ctx.rgb(ink),
        align=ctx.text_align(),
        first=True,
        space_after=0,
        font=ctx.theme.font_for(style),
        emphasis=marked,
    )
    ctx.manifest.record(
        tf._parent,
        part="caption",
        text=caption.text,
        font_pt=style.size,
        fg=ink,
        bg=paper,
        emphasis=marked,
    )
    return tf._parent
