"""Read a deck nobody authored here into the words a draft spec can be written from.

Deliberately lossy: what does not convert is named in :attr:`SlideContent.dropped`, so the
author knows what to put back by hand.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any
from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from pw_foundation.log import get_logger

from deckwright.errors import SpecError
from deckwright.icons.load import configured
from deckwright.layouts.chrome import CHROME_ORDER, NUMBER, is_number
from deckwright.spec._chartback import chart_block
from deckwright.spec._motionback import built_spids
from deckwright.spec._figures import Movie, Picture, cards_of, movie, picture, plate
from deckwright.spec._kicker import KickerInk, kicker_ink
from deckwright.spec._manifest import Built, Size, from_manifest
from deckwright.spec._recover import Recovered, recover
from deckwright.spec._chrome import (
    ChromeFrame,
    _Text,
    _claimed,
    _leads,
    _placeholder_type,
    _resolve,
    _run_sizes,
    _texts,
    own_frames,
)
from deckwright.utils._cjk import carries_cjk, names_script, script_of
from deckwright.spec._tree import (
    MAX_GROUP_DEPTH,
    SOFT_BREAK,
    Unreadable,
    flat,
    is_movie,
    is_picture,
    leaves,
    linked_text,
    members,
    shape_type,
    table_grid,
)
from deckwright.spec.draft import render_markdown, render_spec  # noqa: F401 — re-exported
from deckwright.utils.a11y import described, is_file_name, is_own_name
from deckwright.utils.shapes import solid_srgb
from deckwright.utils.deck import is_hidden, open_presentation
from deckwright.utils.provenance import BUILD_PREFIX
from deckwright.theme.model import Theme

__all__ = ["MAX_GROUP_DEPTH", "SlideContent", "harvest", "render_markdown", "render_spec"]

logger = get_logger(__name__)

_Lines = tuple[str, ...]
_Table = tuple[_Lines, ...]

# A background covers the canvas to within this; the slack absorbs a deck authored in
# inches rather than EMU.
_EDGE = 12700  # one point

_CHROME_PLATE = re.compile(rf"^s\d+\.chrome\.({'|'.join((*CHROME_ORDER, NUMBER))})\.plate$")


@dataclass(frozen=True)
class SlideContent:
    """One slide's words, and what could not be turned into words."""

    index: int
    title: str | None = None
    kicker: str | None = None
    subtitle: str | None = None
    blocks: tuple[_Lines, ...] = ()
    tables: tuple[_Table, ...] = ()
    charts: tuple[dict, ...] = ()  # a chart's `chart:` block, read off its cached data
    cards: tuple[dict, ...] = ()  # a filled shape holding a heading and a line
    pictures: tuple[Picture | Movie, ...] = ()
    notes: str | None = None
    dropped: _Lines = ()
    alt: _Lines = ()  # a dropped figure's alternative text, as "picture 'Logo': the logo"
    background_rgb: str | None = None  # what the slide or a full-bleed shape paints it
    placed: tuple[Recovered, ...] = ()  # a deckwright deck's placements, read back whole
    remarks: tuple[str, ...] = ()  # what a placement read back could not carry
    animate: str | None = None
    transition: str | None = None
    section: str | None = None  # from the manifest; the file holds no sections
    frames: tuple[ChromeFrame, ...] = ()  # chrome lines drawn in a frame of their own
    kicker_ink: KickerInk | None = None
    built_with: str | None = None  # the theme the manifest says built the deck
    room: float | None = None  # the `room:` the manifest says it was built for
    sizes: tuple[Size, Size] | None = None  # the deck's as built and as it is, where they differ
    chrome_preset: str | None = None  # from the manifest; the file holds only the boxes
    lang: str | None = None  # the language the build marked the slide's CJK runs with
    language: str | None = None  # the one tag its other runs all carry, in a deck built here
    worded: bool = False  # holds one of those other runs
    untagged: bool = False  # holds one, and none of them states a language
    hidden: bool = False  # the show skips it
    numbered: bool = False  # carries the slide-number frame the build sets


def _languages(slide) -> tuple[set[str | None], set[str | None]]:
    """The tags on the slide's CJK runs, and on its others; None among them for a run that
    states none. A fullwidth run is of the kind its tag names, and CJK where it has none."""
    cjk: set[str | None] = set()
    others: set[str | None] = set()
    for run in slide.shapes._spTree.iter(qn("a:r"), qn("a:fld")):
        text, properties = run.findtext(qn("a:t")) or "", run.find(qn("a:rPr"))
        tag = properties.get("lang") if properties is not None else None
        if names_script(text) or (carries_cjk(text) and (tag is None or script_of(tag))):
            cjk.add(tag)
        elif text:
            others.add(tag)
    return cjk, others


def _sole(tags: set[str | None], *, cjk: bool) -> str | None:
    """The one tag in ``tags``, where it names a language of that kind."""
    tag = next(iter(tags)) if len(tags) == 1 else None
    return tag if bool(script_of(tag)) is cjk else None


def _kind(shape) -> str:
    """What to call a shape in ``dropped``."""
    kind = shape_type(shape)
    return kind.name.lower() if kind is not None else type(shape).__name__.lower()


def _nothing_was_placed(shape) -> bool:
    """A layout placeholder nobody typed into, or an empty text box. Every other
    empty shape was drawn on purpose — an arrow, a divider, an icon."""
    return _placeholder_type(shape) is not None or shape_type(shape) is MSO_SHAPE_TYPE.TEXT_BOX


def _lines(shape) -> _Lines:
    lines = (flat(linked_text(p)) for p in shape.text_frame.paragraphs)
    return tuple(line for line in lines if line)


def _notes(slide) -> str | None:
    if not slide.has_notes_slide:
        return None
    frame = slide.notes_slide.notes_text_frame
    if frame is None:
        return None
    return frame.text.replace(SOFT_BREAK, "\n").strip() or None


def _slide_content(
    slide,
    index: int,
    canvas: tuple[int, int],
    built: Built,
    icons: tuple[Path, ...],
    *,
    ours: bool,
) -> SlideContent:
    boxes = built.boxes.get(index, {})
    recovery = recover(
        slide,
        index=index,
        canvas=canvas,
        boxes=boxes,
        icons=icons,
        bleeds=built.bleeds.get(index, frozenset()),
        kept=built.kept.get(index),
        built=built.shapes.get(index),
    )
    texts: list[_Text] = []
    sizes: list[float] = []
    tables: list[_Table] = []
    charts: list[dict] = []
    pictures: list[Picture | Movie] = []
    plates: dict[Any, tuple[Any, str]] = {}  # by element: a plate a card may lie on, and its name
    dropped: list[str] = []
    alt: list[str] = []
    unkept: list[str] = []
    numbered = False
    cjk, others = _languages(slide)
    background, covered = _backdrop(slide, canvas)
    shapes = list(leaves(slide.shapes))
    taken = _claimed(shapes)
    for shape in shapes:
        if isinstance(shape, Unreadable):
            dropped.append(f"{shape.tag} — an element python-pptx cannot read")
            continue
        if shape._element in covered or shape._element in recovery.claimed:
            continue  # the background, a full-bleed panel under it, or a placement read back
        if _CHROME_PLATE.match(str(shape.name)):
            continue  # the build lays it again under the line it was laid for
        if is_number(str(shape.name)):
            numbered = True
            continue
        if shape.has_table:
            tables.append(table_grid(shape))
            continue
        reason = ""
        if shape.has_chart:
            block, why = chart_block(shape)
            if block is not None:
                charts.append(block)
                continue
            reason = f" — {why}"
        if is_movie(shape) or (is_picture(shape) and not _covers(shape, canvas)):
            read = movie if is_movie(shape) else picture
            found = read(shape, name=f"slide{index}-{len(pictures) + 1}")
            if not isinstance(found, str):
                pictures.append(found)
                if isinstance(found, Movie) and found.unkept:
                    unkept.append(f"{found.name}: {found.unkept}")
                continue
            reason = f" — {found}"
        if not shape.has_text_frame:
            dropped.append(f"{_kind(shape)} {shape.name!r}{reason}")
            text, _ = described(shape)
            own = text and is_movie(shape) and is_own_name(text, str(shape.name))
            if text and not own and not is_file_name(text):
                alt.append(f"{_kind(shape)} {shape.name!r}: {' '.join(text.split())}")
            continue
        lines = _lines(shape)
        if not lines:
            if not _nothing_was_placed(shape):
                dropped.append(f"{_kind(shape)} {shape.name!r}")
                if plate(shape):
                    plates[shape._element] = (shape, dropped[-1])
                text, _ = described(shape)
                if text and not is_file_name(text):
                    alt.append(f"{_kind(shape)} {shape.name!r}: {' '.join(text.split())}")
            continue
        sizes += _run_sizes(shape)
        texts += [replace(text, source=shape) for text in _texts(shape, lines, taken)]
    fields, bodies = _resolve(texts)
    kickers = sorted((t for t in texts if t.field == "kicker"), key=lambda text: text.rank)
    if "title" not in fields and _leads(bodies, sizes):
        fields["title"] = bodies.pop(0).lines[0]
    cards, words, claimed = cards_of(bodies, plates, canvas=canvas)
    for name in claimed:
        dropped.remove(name)
    return SlideContent(
        index=index,
        title=fields.get("title"),
        kicker=fields.get("kicker"),
        subtitle=fields.get("subtitle"),
        blocks=tuple(body.lines for body in words),
        tables=tuple(tables),
        charts=tuple(charts),
        cards=tuple(cards),
        pictures=tuple(pictures),
        notes=_notes(slide),
        dropped=tuple(dropped),
        alt=tuple(alt),
        background_rgb=background,
        placed=recovery.placed,
        remarks=(*recovery.notes, *unkept),
        animate=recovery.animate,
        transition=recovery.transition,
        section=built.sections.get(index),
        chrome_preset=built.presets.get(index),
        lang=_sole(cjk, cjk=True),
        language=_sole(others, cjk=False) if ours else None,
        worded=bool(others),
        untagged=others == {None},
        hidden=is_hidden(slide),
        numbered=numbered,
        frames=own_frames(slide, canvas, built_spids(slide)),
        kicker_ink=kicker_ink(kickers[0].source, slide, backdrop=covered) if kickers else None,
        built_with=built.theme,
        room=built.room,
        sizes=built.sizes,
    )


def _backdrop(slide, canvas: tuple[int, int]) -> tuple[str | None, list]:
    """The colour the slide shows behind its words, and the shapes that are only that.

    The slide's own ``p:bg`` is read first, then every top-level full-bleed solid in
    z order, so the one on top wins. A full-bleed panel that carries words is still
    the backdrop, but its words are harvested like any other shape's; one that carries
    none is the background itself, or lies under it, and is left out of the walk.
    """
    own = slide._element.cSld.find(qn("p:bg"))
    background = solid_srgb(own.find(qn("p:bgPr")) if own is not None else None)
    covered: list = []
    built, _ = members(slide.shapes)
    for shape in built:
        if not _covers(shape, canvas):
            continue
        rgb = solid_srgb(shape._element.find(qn("p:spPr")))
        if rgb is None:
            continue
        background = rgb
        if not (shape.has_text_frame and _lines(shape)):
            covered.append(shape._element)
    return background, covered


def _covers(shape, canvas: tuple[int, int]) -> bool:
    """Whether the shape paints the whole canvas — a designer's bleed past the edges
    and a half-turn both do."""
    width, height = canvas
    box = (shape.left, shape.top, shape.width, shape.height)
    if any(v is None for v in box):
        return False
    left, top, wide, high = box
    if left > _EDGE or top > _EDGE:
        return False
    if left + wide < width - _EDGE or top + high < height - _EDGE:
        return False
    return (getattr(shape, "rotation", 0) or 0) % 180 == 0


def harvest(deck: str | Path, *, theme: Theme | None = None) -> list[SlideContent]:
    """Read every slide's words, in reading order.

    An icon is named by its drawing, from ``theme``'s own glyphs, ``DECKWRIGHT_ICON_DIR``'s
    and the shipped set.

    Raises:
        SpecError: ``deck`` is not a readable ``.pptx``.
    """
    prs = open_presentation(deck, what="deck", error=SpecError)
    canvas = (prs.slide_width, prs.slide_height)
    built = from_manifest(Path(deck), prs)
    icons = configured(theme)
    ours = str(prs.core_properties.identifier or "").startswith(BUILD_PREFIX)
    out = [
        _slide_content(slide, index, canvas, built, icons, ours=ours)
        for index, slide in enumerate(prs.slides, start=1)
    ]
    logger.info("deck_harvested", deck=str(deck), slides=len(out))
    return out
