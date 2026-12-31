"""Render a chart body as a real OOXML chart."""

from __future__ import annotations

from deckwright.errors import LayoutError
from deckwright.charts.record import drawn_fills, record_chart_text
from deckwright.charts._kinds import _BUILDABLE_BY_CATEGORY
from deckwright.charts.model import ChartSpec
from deckwright.charts.native import add_native_chart
from deckwright.layouts.components import BodyResult, RevealItem, component
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect

from deckwright.components._caption import Caption, caption_of, place_caption
from deckwright.components._shape import figure_text
from deckwright.components._shared import require_default_align
from deckwright.utils.a11y import describe

_EMU_PER_INCH = 914400

# Slide-level animate -> add_chart_build's 'by'. Any other component asking for
# these is rejected by layouts/compose.py instead.
_CHART_ANIMATIONS = {"by_category": "category", "by_series": "series"}


@component("chart")
def chart(ctx: SlideCtx) -> BodyResult:
    """Place ``ctx.body`` (the slide's ``chart:`` mapping) as a native chart.

    Native charts embed real text a PDF extractor can read, so they're
    recorded ``rendered="native"``.
    """
    require_default_align(ctx)
    spec = ChartSpec.from_body(ctx, ctx.body)
    alt, decorative = figure_text(ctx)
    rect = ctx.body_rect
    animate = ctx.spec.animate
    caption = caption_of(ctx, width=rect.width)
    if caption is not None:
        rect = _above(ctx, rect, caption)

    frame = add_native_chart(ctx, spec, rect)
    describe(frame, alt=alt, decorative=decorative)
    _, ground = ctx.text_ink(rect, size_pt=ctx.style("caption").size)
    ctx.manifest.record(
        frame, rendered="native", ground=ground, fills=drawn_fills(ctx, frame, spec)
    )
    record_chart_text(ctx, frame, spec)
    height = frame.height / _EMU_PER_INCH
    group: list[RevealItem] = [(frame.shape_id, "datum")]
    if caption is not None:
        drawn = place_caption(ctx, caption, left=rect.left, top=rect.top + height, width=rect.width)
        group.append((drawn.shape_id, "text"))
        height += caption.extent
    if animate in _CHART_ANIMATIONS and not ctx.still:
        by = _CHART_ANIMATIONS[animate]
        if by == "category" and spec.type not in _BUILDABLE_BY_CATEGORY:
            raise LayoutError(
                f"slide {ctx.spec.index} (component 'chart'): a {spec.type!r} chart "
                f"cannot build by category — its categories are vertices of one "
                f"outline, not separate marks, so the build would be a click per "
                f"category with nothing to show. Use 'animate: together', or a kind "
                f"that builds: {', '.join(sorted(_BUILDABLE_BY_CATEGORY))}"
            )
        if ctx.chart_build is not None:
            raise LayoutError(
                f"slide {ctx.spec.index} (component 'chart'): a second chart asks to build, "
                f"and a slide carries one animation timeline — give one chart a slide of "
                f"its own, or drop the slide to 'animate: together'"
            )
        parts = len(spec.series) if by == "series" else len(spec.categories)
        ctx.chart_build = (frame.shape_id, by, parts, ctx.theme.motion.roles["datum"])
        return BodyResult(groups=[], height=height)
    return BodyResult(groups=[group], height=height)


def _above(ctx: SlideCtx, rect: Rect, caption: Caption) -> Rect:
    """What the chart keeps of ``rect`` once the caption under it has its height.

    Raises:
        LayoutError: the caption would take more than half the placement.
    """
    if caption.extent > rect.height / 2:
        raise LayoutError(
            f"slide {ctx.spec.index} (component 'chart'): the caption needs "
            f"{caption.extent:.2f}in of the placement's {rect.height:.2f}in, more than half, "
            f"so the chart would be the smaller part — shorten the caption or give the "
            f"placement more height"
        )
    return Rect(rect.left, rect.top, rect.width, rect.height - caption.extent)
