"""A slide's number: a text box holding PowerPoint's slide-number field.

Not a placeholder: LibreOffice renames a numbered placeholder when it saves, and the frame's
name is what ``diff``, ``extract`` and ``qa`` find it by.
"""

from __future__ import annotations

from typing import Any

from pptx.oxml.ns import qn

from deckwright.errors import LayoutError
from deckwright.layouts.chrome import NUMBER, ChromeField, _chrome_at, _chrome_choice
from deckwright.layouts.place import resolve_at
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect
from deckwright.theme.scale import Grid
from deckwright.utils.color import contrast_ratio, required_ratio
from deckwright.utils.keys import refuse_unknown
from deckwright.utils.shapes import ALIGN, ALIGNS, ANCHOR, para, textbox
from deckwright.utils.text import LINE_HEIGHT, text_em

NUMBER_KEYS = ("at", "align", "rung", "ink")
_RUNG = "caption"
_FIELD_ID = "{5C1F2A9E-3B47-4D8A-9E61-0B2C7D4F8A13}"
_BOX_SLACK = 0.02
_WHERE = "chrome field 'number'"


def number_field(cfg: Any) -> ChromeField:
    """Validate a theme's ``chrome: number:``. Raises :class:`LayoutError` without a source
    prefix, as :func:`~deckwright.layouts.chrome.chrome_field` does."""
    if cfg is None:
        return ChromeField()
    if not isinstance(cfg, dict):
        raise LayoutError(
            f"{_WHERE} must be a mapping of {', '.join(NUMBER_KEYS)}, got {type(cfg).__name__}"
        )
    refuse_unknown(
        cfg, NUMBER_KEYS, error=LayoutError, where=_WHERE, lead="unknown key", label="known keys"
    )
    at, auto_height = _chrome_at(cfg.get("at"), name=NUMBER)
    return ChromeField(
        at=at,
        auto_height=auto_height,
        align=_chrome_choice(cfg.get("align"), key="align", options=ALIGNS, name=NUMBER),
        rung=None if cfg.get("rung") is None else str(cfg["rung"]),
        ink=None if cfg.get("ink") is None else str(cfg["ink"]),
    )


def number_box(field: ChromeField, grid: Grid, *, size_pt: float) -> Rect:
    """Where the number goes: the bottom margin, under the first quarter of the content
    width, unless the theme's ``at:`` says otherwise. ``cols:`` alone keeps the margin.

    Raises:
        LayoutError: the theme's box is too short for the number.
    """
    line = size_pt * LINE_HEIGHT / 72
    if field.at is None:
        cols = Rect(grid.left, 0.0, grid.content_w / 4, 0.0)
    else:
        canvas = Rect(0.0, 0.0, grid.slide_w, grid.slide_h)
        cols = resolve_at(field.at, grid=grid, area=canvas, where=_WHERE)
        if "box" in field.at or "rows" in field.at:
            if field.auto_height:
                return Rect(cols.left, cols.top, cols.width, line)
            if cols.height + _BOX_SLACK < line:
                raise LayoutError(
                    f"{_WHERE}: its box is {cols.height:.2f}in tall and the number is "
                    f"{line:.2f}in at {size_pt:g}pt — deepen the box or set a smaller rung"
                )
            return cols
    height = max(grid.bottom, line)
    return Rect(cols.left, grid.slide_h - height, cols.width, height)


def write_number(ctx: SlideCtx) -> None:
    """Set the slide's number in its box, in an ink that reads where it lands.

    Raises:
        LayoutError: the theme names an ink that does not read on this slide.
    """
    field = ctx.theme.chrome.get(NUMBER) or ChromeField()
    style = ctx.style(field.rung or _RUNG)
    face = ctx.theme.font_for(style)
    text = str(ctx.spec.index)
    rect = number_box(field, ctx.grid, size_pt=style.size)
    reach = _reach(rect, text, size_pt=style.size, face=face, align=field.alignment)
    ctx.manifest.origin = f"s{ctx.spec.index}.chrome"
    try:
        ink, paper = _paint(ctx, field, reach, size_pt=style.size)
        tf = textbox(
            ctx.slide, rect.left, rect.top, rect.width, rect.height, anchor=ANCHOR["middle"]
        )
        para(
            tf,
            text,
            style.size,
            ctx.rgb(ink),
            bold=style.bold,
            italic=style.italic,
            align=ALIGN[field.alignment],
            first=True,
            space_after=0,
            font=face,
            links=False,
        )
        _as_field(tf.paragraphs[0]._p)
        ctx.manifest.record(
            tf._parent, part=NUMBER, text=text, font_pt=style.size, fg=ink, bg=paper
        )
    finally:
        ctx.manifest.origin = None


def _reach(rect: Rect, text: str, *, size_pt: float, face: str | None, align: str) -> Rect:
    """Where the digits land in ``rect``: one line, centred down it."""
    height = min(rect.height, size_pt * LINE_HEIGHT / 72)
    width = min(rect.width, text_em(text, face) * size_pt / 72)
    left = {
        "left": rect.left,
        "center": rect.left + (rect.width - width) / 2,
        "right": rect.right - width,
    }[align]
    return Rect(left, rect.top + (rect.height - height) / 2, width, height)


def _paint(ctx: SlideCtx, field: ChromeField, reach: Rect, *, size_pt: float) -> tuple[str, str]:
    need = required_ratio(size_pt)
    if field.ink:
        ink = ctx.theme.palette.role(field.ink)
        paper = ctx.behind(reach, ink=ink)
        if contrast_ratio(ink, paper) < need:
            raise LayoutError(
                f"slide {ctx.spec.index}: the slide number is inked {ink} from "
                f"{field.ink!r}, which reads at {contrast_ratio(ink, paper):.2f}:1 on the "
                f"{paper} this slide paints there — below {need}:1. Name an ink that suits "
                f"this background in the theme's chrome: number:, or move the number."
            )
        return ink, paper
    ink, paper = ctx.text_ink(reach, size_pt=size_pt, muted=True)
    if contrast_ratio(ink, paper) < need:
        return ctx.pair.fg, ctx.plate(reach, part=f"{NUMBER}.plate")
    return ink, paper


def _as_field(paragraph) -> None:
    """Turn the paragraph's one run into the slide-number field, its digits kept as the
    field's cached text."""
    run = paragraph.find(qn("a:r"))
    run.tag = qn("a:fld")
    run.set("id", _FIELD_ID)
    run.set("type", "slidenum")
