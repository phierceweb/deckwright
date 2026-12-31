"""The ``over:`` lines of a picture: how each is set, and where the stack of them lands."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import pairwise

from lxml import etree
from pptx.oxml.ns import qn
from pptx.util import Length

from deckwright.components._shared import LINE_HEIGHT
from deckwright.errors import LayoutError
from deckwright.imagery.lettering import Row
from deckwright.layouts.registry import SlideCtx
from deckwright.spec._scalars import has_text
from deckwright.theme.defaults import REFERENCE_HEIGHT_DEFAULT, default_ramp
from deckwright.theme.model import Rect, Theme, TypeStyle
from deckwright.utils.color import required_ratio
from deckwright.utils.keys import refuse_unknown
from deckwright.utils.shapes import ALIGN
from deckwright.utils.text import row_widths, text_em, typed_rows, wrapped_lines

OVER_RUNG_DEFAULT = "title"
GLOW_OPACITY = 0.85
_KEYS = ("text", "rung", "align")
_BIG_PT = 40.0  # on a slide REFERENCE_HEIGHT_DEFAULT tall, and in proportion on another
_BIG_ADVANCE = 1.02
_GAP_ABOVE_SMALLER = 0.75  # of the smaller line's own size
_HELD = {"top": 0.0, "middle": 0.5, "bottom": 1.0}
_SHARE = {"left": 0.0, "center": 0.5, "right": 1.0}
_SAME_PT = 0.1  # a program that saves the file again rounds the spacing
_NOTE_NS = "urn:deckwright:lettering"
_NOTE_EXT = "{7D0B1C52-6E0C-4B7B-9C39-0C1D5B0E5A21}"
_GLOW_UNNEEDED = f"{{{_NOTE_NS}}}glowUnneeded"
_ROW_PAD_IN = 0.12  # round each row's words, on a slide REFERENCE_HEIGHT_DEFAULT tall


@dataclass(frozen=True)
class OverLine:
    """One line over a picture, as it will be set."""

    text: str
    align: str
    style: TypeStyle
    face: str
    advance: float  # from one row to the next, as a multiple of the size
    gap_pt: float = 0.0  # the space under it
    plain: bool = False  # as the renderer sets a paragraph: a typed break is given no room

    @property
    def size(self) -> float:
        return self.style.size

    @property
    def tight(self) -> bool:
        """Whether its rows are set closer than the renderer's own spacing."""
        return self.advance != LINE_HEIGHT

    def words(self, text: str, frame: Rect, *, top: float) -> tuple[Rect, ...]:
        """The box of each row a renderer breaks ``text``, one typed row of it, into."""
        wide = row_widths(text, width_in=frame.width, size_pt=self.size, face=self.face)
        if len(wide) == 1:
            wide = [text_em(text, self.face) * self.size / 72]
        step = self.size * self.advance / 72
        boxes = []
        for n, width in enumerate(min(frame.width, width) for width in wide):
            left = frame.left + (frame.width - width) * _SHARE[self.align]
            boxes.append(Rect(left, top + n * step, width, step))
        return tuple(boxes)

    def height(self, width: float) -> float:
        """Its rows and the space under them, in inches, wrapped to ``width``."""
        shown = typed_rows(self.text)
        rows = sum(
            wrapped_lines(row, width_in=width, size_pt=self.size, face=self.face, links=False)
            for row in (["\n".join(shown)] if self.plain else shown)
        )
        return (rows * self.size * self.advance + self.gap_pt) / 72


def over_lines(ctx: SlideCtx, *, where: str, plain: bool = False) -> tuple[OverLine, ...]:
    """The lines ``over:`` names, each with its spacing settled. ``plain`` ones are set in the
    heading face at the renderer's own spacing, with nothing between one and the next; the rest
    are display lettering."""
    raw = ctx.body.get("over")
    if raw is None:
        return ()
    if not isinstance(raw, list) or not raw:
        raise LayoutError(
            f"{where}: 'over' must be a non-empty list of lines, each a mapping of {', '.join(_KEYS)}"
        )
    lines = [_line(ctx, entry, where=where, plain=plain) for entry in raw]
    if plain:
        return tuple(lines)
    return tuple(
        replace(line, gap_pt=_GAP_ABOVE_SMALLER * below.size) if below.size < line.size else line
        for line, below in zip(lines, [*lines[1:], lines[-1]], strict=True)
    )


def _line(ctx: SlideCtx, entry: object, *, where: str, plain: bool) -> OverLine:
    if isinstance(entry, str):
        entry = {"text": entry}
    if not isinstance(entry, dict) or not has_text(entry.get("text")):
        raise LayoutError(f"{where}: every 'over' line needs a 'text', got {entry!r}")
    refuse_unknown(
        entry,
        _KEYS,
        error=LayoutError,
        where=where,
        lead="an 'over' line has no key",
        label="known keys",
    )
    align = str(entry.get("align", ctx.align))
    if align not in ALIGN:
        raise LayoutError(
            f"{where}: an 'over' line's align must be one of {', '.join(ALIGN)}, got {align!r}"
        )
    rung, text = str(entry.get("rung", OVER_RUNG_DEFAULT)), str(entry["text"])
    style = ctx.style(rung)
    if plain:
        style = _plain_style(ctx.theme, rung, style)
        face = ctx.theme.font_for(style)
        return OverLine(text, align, style, face, advance=LINE_HEIGHT, plain=True)
    big = ctx.theme.scale.pt(_BIG_PT / REFERENCE_HEIGHT_DEFAULT)
    return OverLine(
        text=text.rstrip("\n"),
        align=align,
        style=style,
        face=ctx.theme.font_for(style),
        # Rounded, since a canvas read from a template carries binary residue.
        advance=_BIG_ADVANCE if round(style.size, 2) >= round(big, 2) else LINE_HEIGHT,
    )


def _plain_style(theme: Theme, rung: str, style: TypeStyle) -> TypeStyle:
    """``style`` without the face and weight the built-in theme gives its largest rungs. A brand's
    own are its own."""
    if not theme.built_in:
        return style
    stock = default_ramp(theme.scale, heading_face=theme.heading_face)[rung]
    return replace(style, face=stock.face, bold=stock.bold)


def display_spaced(paragraphs: Iterable) -> bool:
    """Whether lines read from a file have the spacing only display lettering is given: rows of a
    big line set closer, or the space above a smaller one."""
    sized = [(p, _size_of(p)) for p in paragraphs]
    lines = [(p, size) for p, size in sized if size is not None]
    tight = any(_is(p.line_spacing, size * _BIG_ADVANCE) for p, size in lines)
    return tight or any(
        below < size and _is(p.space_after, below * _GAP_ABOVE_SMALLER)
        for (p, size), (_, below) in pairwise(lines)
    )


def note_glow_unneeded(shape) -> None:
    """Say in the file that a glow was asked for round the lines in ``shape`` and is not drawn,
    since the picture carries them: `extract` may find no other sign of it."""
    c_nv_pr = shape._element._nvXxPr.cNvPr
    ext = etree.SubElement(etree.SubElement(c_nv_pr, qn("a:extLst")), qn("a:ext"), uri=_NOTE_EXT)
    etree.SubElement(ext, _GLOW_UNNEEDED, nsmap={"dw": _NOTE_NS})


def glow_unneeded(shape) -> bool:
    """Whether the build noted on ``shape`` that its lines were given no glow they asked for."""
    return shape._element.find(f".//{_GLOW_UNNEEDED}") is not None


def _size_of(paragraph) -> float | None:
    return next((r.font.size.pt for r in paragraph.runs if r.font.size is not None), None)


def _is(spacing: object, pt: float) -> bool:
    return isinstance(spacing, Length) and abs(spacing.pt - pt) <= _SAME_PT


def stack_rect(ctx: SlideCtx, picture: Rect, lines: tuple[OverLine, ...], *, inset: float) -> Rect:
    """The frame the lines share: ``inset`` inside the picture, stacked to the anchor."""
    width = picture.width - 2 * inset
    height = sum(line.height(width) for line in lines)
    room = max(0.0, picture.height - 2 * inset - height)
    top = picture.top + inset + room * _HELD[ctx.anchor]
    return Rect(picture.left + inset, top, width, height)


def _slack(ctx: SlideCtx, lines: tuple[OverLine, ...], frame: Rect) -> float:
    """How far down ``frame``, which was sized for rows held wide, its anchor sets the drawn ones."""
    spare = sum(
        (
            wrapped_lines(
                text, width_in=frame.width, size_pt=line.size, face=line.face, links=False
            )
            - len(line.words(text, frame, top=0.0))
        )
        * (line.size * line.advance / 72)
        for line in lines
        for text in typed_rows(line.text)
    )
    return spare * _HELD[ctx.anchor]


def rows_of(ctx: SlideCtx, lines: tuple[OverLine, ...], frame: Rect) -> tuple[Row, ...]:
    """Where each row's words land in ``frame``: as wide as they are at their alignment, or the
    full measure where they wrap. A line break typed in a line starts a row. The whole frame
    where every line is blank."""
    pad = ctx.theme.scale.y(_ROW_PAD_IN / REFERENCE_HEIGHT_DEFAULT)
    rows, top, drawn = [], frame.top, frame.top + _slack(ctx, lines, frame)
    for line in lines:
        for text in typed_rows(line.text):
            wrapped = wrapped_lines(
                text, width_in=frame.width, size_pt=line.size, face=line.face, links=False
            )
            height = wrapped * line.size * line.advance / 72
            words = line.words(text, frame, top=drawn)
            if text.strip():
                wide = frame if wrapped > 1 else words[0]
                rows.append(
                    Row(
                        Rect(wide.left - pad, top - pad, wide.width + 2 * pad, height + 2 * pad),
                        required_ratio(line.size),
                        words,
                    )
                )
            top += height
            drawn += len(words) * line.size * line.advance / 72
        top += line.gap_pt / 72
        drawn += line.gap_pt / 72
    return tuple(rows) or (Row(frame, required_ratio(0.0)),)
