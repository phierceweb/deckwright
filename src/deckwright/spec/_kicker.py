"""A read-back kicker's colour: what the file sets it in, and the ``ink:`` that keeps it so."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pptx.oxml.ns import qn

from deckwright.layouts.chrome import ChromeBand, ChromeField
from deckwright.layouts.chrome_ink import overlaps, reaches
from deckwright.spec._chrome import ALIGNS_READ, ANCHORS_READ
from deckwright.spec._tree import Unreadable, flat, leaves, slide_box
from deckwright.theme.clrscheme import solid_colour, theme_colours
from deckwright.theme.model import Rect, Theme
from deckwright.theme.palette import Pair
from deckwright.utils.color import AA_NORMAL, contrast_ratio
from deckwright.utils.links import marks

if TYPE_CHECKING:
    from deckwright.spec.extract import SlideContent

_EMU_PER_IN = 914400
_PAINT = tuple(qn(f"a:{fill}") for fill in ("solidFill", "gradFill", "pattFill", "blipFill"))


@dataclass(frozen=True)
class KickerInk:
    """How the file sets a slide's kicker."""

    colours: tuple[str, ...]  # the one most of its words are in first
    crosses: bool  # a picture or a filled shape of the slide lies under its words


def kicker_ink(shape: Any, slide: Any, *, backdrop: list[Any]) -> KickerInk | None:
    """How the kicker in ``shape`` is set, or None where it names no colour or lies on a plate
    the build laid for it. ``backdrop`` is the elements that are the slide's own ground."""
    paragraph = next(p for p in shape.text_frame.paragraphs if flat(p.text))
    colours = theme_colours(slide.slide_layout.slide_master)
    weights: Counter[str] = Counter()
    for run in paragraph.runs:
        if ink := solid_colour(run._r.rPr, colours):
            weights[ink] += len(run.text)
    others = [s for s in leaves(slide.shapes) if not isinstance(s, Unreadable)]
    if not weights or any(str(s.name).endswith(".chrome.kicker.plate") for s in others):
        return None
    words = _reach(shape, paragraph)
    crosses = any(
        _paints(other) and other._element not in backdrop and overlaps(words, _inches(other))
        for other in others
    )
    return KickerInk(tuple(ink for ink, _ in weights.most_common()), crosses)


def kicker_field(
    slide: SlideContent, *, theme: Theme, on: Pair
) -> tuple[dict[str, str], str | None]:
    """The ``ink:`` a kicker drafted on ``on`` needs to keep the colour it was set in, or a remark
    where that colour cannot be named, or might be refused."""
    read = slide.kicker_ink
    if read is None or slide.kicker is None:
        return {}, None
    palette, field = theme.palette, theme.chrome.get("kicker") or ChromeField()
    if field.ink or field.pair:
        unnamed = palette.role(field.ink) if field.ink else palette.pair(str(field.pair)).fg
    else:
        unnamed = palette.emphasis_on(on.bg) or on.fg
    marked = [c for c in read.colours if c != unnamed] if marks(slide.kicker) else []
    ink = (marked or read.colours)[0]
    if ink == unnamed:
        return {}, None
    if slide.chrome_preset:
        return {}, f"it was set in {ink}; 'chrome: {slide.chrome_preset}' has no place for an ink"
    role = next((name for name, rgb in palette.roles.items() if rgb == ink), None)
    if role is None:
        return {}, f"it was set in {ink}; name an ink"
    if read.crosses:
        return {}, f"it was set in {ink}, over another shape; the build picks its ink there"
    if contrast_ratio(ink, on.bg) < AA_NORMAL:
        return {}, f"it was set in {ink}, too close to {on.bg} to read there; name an ink"
    return {"ink": role}, None


def _reach(shape: Any, paragraph: Any) -> Rect:
    """Where the kicker's words land in its frame, worked out as the build does."""
    properties, frame = paragraph._p.pPr, shape.text_frame._txBody.bodyPr
    line = ChromeBand(
        name="kicker",
        text=flat(paragraph.text),
        size_pt=max((r.font.size.pt for r in paragraph.runs if r.font.size), default=0.0),
        rect=_inches(shape),
        field=ChromeField(
            align=ALIGNS_READ.get(properties.get("algn", "") if properties is not None else ""),
            anchor=ANCHORS_READ.get(frame.get("anchor", "")),
        ),
        stacked=False,
    )
    return reaches((line,), {"kicker": paragraph.runs[0].font.name})["kicker"]


def _paints(shape: Any) -> bool:
    if not shape.has_text_frame:
        return True  # a picture, a table or a chart
    properties = shape._element.find(qn("p:spPr"))
    return properties is not None and any(properties.find(tag) is not None for tag in _PAINT)


def _inches(shape: Any) -> Rect:
    return Rect(*(v / _EMU_PER_IN for v in slide_box(shape) or (0, 0, 0, 0)))
