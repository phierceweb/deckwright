"""Paragraphs at a readable measure, or at a type rung across the whole placement."""

from __future__ import annotations

from dataclasses import dataclass

from deckwright.errors import LayoutError
from deckwright.layouts.components import BodyResult, Measured, component
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import TypeStyle
from deckwright.utils.shapes import ALIGN, ANCHOR, para, textbox
from deckwright.utils.text import LINE_HEIGHT, estimate_caveat, wrapped_lines

from deckwright.components._shape import anchored, known_fields, rung_named

_FIELDS = ("paragraphs", "cite", "rung")
# A full 16:9 content band sets a ~120-character line nobody can track back to the next
# one; the frame is capped near the classic 66-character measure instead.
_MEASURE_EM = 30.0
_PARA_SPACE_PT = 8
_CITE_GAP_PT = 6


@dataclass(frozen=True)
class _Copy:
    """The paragraphs and their source, and the frame they need."""

    paragraphs: list[str]
    cite: str | None
    style: TypeStyle
    width: float
    needed: float


def _read(ctx: SlideCtx) -> _Copy:
    known_fields(ctx, _FIELDS)
    raw = ctx.body.get("paragraphs")
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(p, str) and p.strip() for p in raw)
    ):
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'prose'): 'paragraphs' is a non-empty "
            f"list of strings, one per paragraph"
        )
    paragraphs = [str(p) for p in raw]
    cite = str(ctx.body.get("cite", "")) or None

    width = ctx.body_rect.width
    if "rung" in ctx.body:
        style = rung_named(ctx, str(ctx.body["rung"]))
    else:
        style = ctx.style("body")
        width = min(width, _MEASURE_EM * style.size / 72)
    face = ctx.theme.font_for(style)

    line_h = style.size * LINE_HEIGHT / 72
    needed = (
        sum(wrapped_lines(p, width_in=width, size_pt=style.size, face=face) for p in paragraphs)
        * line_h
    )
    needed += (len(paragraphs) - 1) * _PARA_SPACE_PT / 72
    if cite:
        needed += _CITE_GAP_PT / 72 + ctx.style("caption").size * LINE_HEIGHT / 72
    return _Copy(paragraphs, cite, style, width, needed)


@component("prose", measure=lambda ctx: Measured(_read(ctx).needed))
def prose(ctx: SlideCtx) -> BodyResult:
    """Set ``paragraphs`` at body size on a capped measure, or at ``rung`` across the
    placement; ``cite`` makes it a quote."""
    read = _read(ctx)
    paragraphs, cite, style, needed = read.paragraphs, read.cite, read.style, read.needed
    face, caption = ctx.theme.font_for(style), ctx.style("caption")
    rect = ctx.body_rect
    if needed > rect.height:
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'prose'): {len(paragraphs)} paragraph(s) "
            f"need {needed:.2f}in at this measure but the body rect is only "
            f"{rect.height:.2f}in — split the slide or shorten the copy{estimate_caveat(face)}"
        )

    box = anchored(rect, read.width, needed, align=ctx.align, anchor="top")
    tf = textbox(ctx.slide, box.left, box.top, box.width, box.height, anchor=ANCHOR["top"])
    ink, paper = ctx.text_ink(box, size_pt=style.size)
    marked = ctx.emphasis_at(box)
    # Capped, the frame is what `align:` moves; set across the placement, the words are.
    ranged = "rung" in ctx.body
    align = ctx.text_align() if ranged else ALIGN["left"]
    for index, text in enumerate(paragraphs):
        para(
            tf,
            text,
            style.size,
            ctx.rgb(ink),
            bold=ranged and style.bold,
            italic=cite is not None or (ranged and style.italic),
            align=align,
            first=index == 0,
            space_after=_PARA_SPACE_PT,
            font=face,
            emphasis=marked,
        )
    if cite:
        para(
            tf,
            f"— {cite}",
            caption.size,
            ctx.rgb(ctx.text_ink(box, size_pt=caption.size, muted=True)[0]),
            align=align,
            space_after=0,
            font=ctx.theme.font_for(caption),
            emphasis=marked,
        )
    ctx.manifest.record(
        tf._parent,
        lines=paragraphs + ([f"— {cite}"] if cite else []),
        font_pt=style.size,
        line_pt=[style.size] * len(paragraphs) + ([caption.size] if cite else []),
        fg=ink,
        bg=paper,
        emphasis=marked,
    )
    return BodyResult(groups=[[(tf._parent.shape_id, "text")]], height=needed)
