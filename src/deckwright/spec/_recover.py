"""A deckwright deck's placements, read back whole from the names its shapes carry.

Each shape the build drew is named for the placement that drew it, so the shapes of one
placement can be gathered and redrafted as that component — a card as a card, a chart as
a chart with its data — where a stranger's deck gives only its words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from deckwright.imagery.scrim import AUTO
from deckwright.spec._bodyback import (
    TableLook,
    broken_lines,
    component_body,
    table_look,
    text_lines,
)
from deckwright.spec._figures import Movie, Picture, movie, picture, picture_in
from deckwright.spec._glyphback import glyph_name, is_ghost, opacity
from deckwright.spec._lines import lines_moved
from deckwright.spec._lookback import look_of
from deckwright.spec._motionback import built_spids, read_animate, read_reveals, read_transition
from deckwright.spec._moves import APART, RESIZED, Move, moved, shifted
from deckwright.spec._origin import Origin, origin_of
from deckwright.spec._scalars import boolean
from deckwright.spec._snapshot import FROM_SPEC, Kept, supply
from deckwright.spec._tree import (
    MAX_GROUP_DEPTH,
    flat,
    is_movie,
    linked_text,
    members,
    shape_type,
    slide_box,
    table_grid,
)
from deckwright.spec.matching import NEAR, Drawn
from deckwright.theme.clrscheme import solid_colour, theme_colours
from deckwright.utils.a11y import described, is_file_name
from deckwright.utils.links import escaped

Box = tuple[float, float, float, float]  # x, y, w, h as fractions of the canvas

_AUTO = re.compile(r"p\d+")
_PAIRED = ("card", "panel")
# A box this far past an edge, in canvas fractions, runs off the slide rather than meeting it.
_SLACK = 0.001


@dataclass(frozen=True)
class Recovered:
    """A placement read back: its component's mapping, where it sat, and what it is called."""

    component: str
    body: dict[str, Any]
    box: Box
    key: str  # the placement's id, its pN, or its morph name
    id: str | None = None
    morph: str | None = None
    reveals: str | None = None
    note: str | None = None
    words: tuple[str, ...] = ()
    media: tuple[tuple[str, bytes], ...] = ()  # its files, by the names ``body`` gives them
    painted: tuple[str, str | None] | None = None  # a plate's fill and its words' ink, as hex
    inked: str | None = None  # an icon's fill, as hex
    sizes: tuple[float | None, ...] = ()  # each line over an image, its point size
    lettered: str | None = None  # their ink as hex, where no `scrim:` of the draft's settles it
    token: str = ""  # the origin its shapes were named for, which a note names it by
    still: bool = False  # on an animated slide, none of its shapes is in the build
    bleed: bool = False  # declared to run off the slide, or found running off it
    align: str = "left"  # within its box, from the build's spec; the file does not say
    anchor: str = "top"
    grid: tuple[tuple[str, ...], ...] = ()  # a table's cells, as the file holds them
    look: TableLook | None = None  # and what they are painted
    moved: Box | None = None  # where a hand moved it from ``box``, at the size the build gave it
    stuck: bool = False  # moved where the build cannot draw it: a grid, off the theme's columns
    reworded: bool = False  # a `prose` whose paragraphs were retyped, split or joined by hand

    @property
    def moved_bleeds(self) -> bool:
        return self.bleed or (self.moved is not None and _off_canvas(self.moved))

    @property
    def stands(self) -> bool:
        """Whether it has a place of its own; an arrow goes where its two ends are."""
        return "connector" not in self.body or self.bleed


@dataclass(frozen=True)
class Recovery:
    """A slide's placements read back, the shapes they account for, and the slide's motion."""

    placed: tuple[Recovered, ...] = ()
    notes: tuple[str, ...] = ()
    claimed: frozenset[Any] = frozenset()
    animate: str | None = None
    transition: str | None = None


def recover(
    slide,
    *,
    index: int,
    canvas: tuple[int, int],
    boxes: dict[str, Box],
    icons: tuple[Path, ...] = (),
    bleeds: frozenset[str] = frozenset(),
    kept: dict[str, Kept] | None = None,
    built: Drawn | None = None,
) -> Recovery:
    """The placements ``slide``'s named shapes came from; nothing for a stranger's slide.

    ``boxes`` maps a placement's origin to the rectangle its manifest recorded. Without one,
    a placement's box is the union of its shapes'. An icon is named by its drawing, from the
    glyphs in ``icons`` and the shipped set. ``kept`` maps an origin to the placement the
    build's spec wrote, which supplies what the file does not show while its words stand.
    ``built`` is the boxes the manifest recorded for the slide's shapes, which say whether a
    placement was moved.
    """
    animate = read_animate(slide)
    animated = built_spids(slide) if animate not in (None, "none") else None
    groups: dict[str, list[Any]] = {}
    origins: dict[str, Origin] = {}
    for shape in _built(slide.shapes):
        found = origin_of(str(shape.name))
        if found is not None:
            groups.setdefault(found.token, []).append(shape)
            origins.setdefault(found.token, found)
    if not groups:
        # A slide holding only its chrome still arrives the way it was told to.
        return Recovery(transition=read_transition(slide))
    colours = theme_colours(slide.slide_layout.slide_master)
    placed: list[Recovered] = []
    notes: list[str] = []
    spoken: list[str] = []  # read with the build's spec, named once for the slide
    claimed: set[Any] = set()
    for token, shapes in groups.items():
        if len({str(s.name) for s in shapes}) < len(shapes):
            continue  # a copy kept its original's name: two placements, left to the words walk
        origin = origins[token]
        name = f"slide{index}-{_safe(origin.placement)}"
        box = boxes.get(token) or _union(shapes, canvas)
        inked = None
        sizes: tuple[float | None, ...] = ()
        if origin.component == "image":
            sizes = _over_sizes(shapes)
            body, note, words, media = _image(shapes, name=name)
        elif origin.component == "video":
            (body, note, media), words = _video(shapes, name=name), ()
        elif origin.component == "icon":
            icon = _icon(shapes, box, canvas, icons, colours)
            (body, inked), note, words, media = icon, None, (), ()
        else:
            (body, note, words), media = component_body(origin.component, shapes, icons), ()
            if body is None and not words:
                body, _, words, media = _image(shapes, name=name)
                note = (
                    f"drafted as an image: a {origin.component} placement's source is not in "
                    "the file, only its picture"
                )
        sized = (body or {}).get("icon", {}).get("size")
        given = supply(
            (kept or {}).get(token),
            body,
            shapes,
            note=note,
            morph=origin.morph,
            bled=token in bleeds,
        )
        body, note = given.body, given.note
        if token not in (kept or {}) and body and body.get("image", {}).get("over"):
            body = {"image": {**body["image"], **look_of(shapes)}}
        if sizes and body and _keeps_breaks(body["image"]):
            body = {"image": {**body["image"], "over": _broken(shapes)}}
        if body is None:
            continue  # left to the words walk, which names it and keeps its alt text
        if note == FROM_SPEC:
            spoken.append(token)
        elif note:
            notes.append(f"{token}: {note}")
        move = Move() if origin.component == "connector" else moved(shapes, built or {})
        if move.apart:
            notes.append(f"{token}: {APART}")
        # An icon's `size:` is read from its drawing, so one resized is drafted resized.
        if move.resized and ("icon" not in body or body["icon"].get("size") != sized):
            notes.append(f"{token}: {RESIZED}")
        claimed.update(shape._element for shape in shapes)
        frame = next((shape for shape in shapes if shape.has_table), None)
        placed.append(
            Recovered(
                component=next(iter(body)),
                body=body,
                box=box,
                moved=shifted(box, move.by, canvas) if move.by else None,
                stuck=origin.component == "grid" and move.by is not None and abs(move.by[0]) > NEAR,
                key=origin.placement,
                id=given.id,
                morph=origin.placement if origin.morph else None,
                words=words,
                media=media,
                painted=_painted(shapes, colours) if origin.component in _PAIRED else None,
                inked=inked,
                sizes=sizes,
                lettered=_letters(shapes) if sizes and _unlit(body) else None,
                token=token,
                still=animated is not None
                and not any(int(sh.shape_id) in animated for sh in shapes),
                bleed=given.bleed or token in bleeds or _off_canvas(box),
                align=given.align,
                anchor=given.anchor,
                reworded=given.reworded,
                grid=table_grid(frame) if frame is not None else (),
                look=table_look(
                    frame.table,
                    header=bool(body["table"].get("header")),
                    colours=colours,
                )
                if frame is not None and "table" in body
                else None,
            )
        )
    placed, unjoined = _joined(placed)
    notes += [f"{token}: {why}" for token, why in unjoined.items()]
    placed, pulled = lines_moved(placed, groups, built or {}, canvas=canvas)
    notes += pulled
    if spoken := [token for token in spoken if token not in unjoined]:
        notes.append(f"{FROM_SPEC}: {', '.join(spoken)}")
    pointed = {end for item in placed for end in _ends(item)}
    placed = [
        replace(item, id=item.id or _id(origins[item.token], position=n, pointed=pointed))
        for n, item in enumerate(placed, start=1)
    ]
    wanted, unsaid = read_reveals(slide, keys={item.key for item in placed})
    tokens = {origin.placement: token for token, origin in origins.items()}
    ids = {item.key: item.id for item in placed if item.id}
    notes += [f"{tokens[key]}: {why}" for key, why in unsaid]
    return Recovery(
        placed=tuple(_revealed(item, wanted, ids) for item in placed),
        notes=tuple(notes),
        claimed=frozenset(claimed),
        animate=animate,
        transition=read_transition(slide),
    )


def _off_canvas(box: Box) -> bool:
    """Whether a box in canvas fractions runs past any edge of the slide."""
    x, y, w, h = box
    return min(x, y) < -_SLACK or max(x + w, y + h) > 1 + _SLACK


def _revealed(item: Recovered, wanted: dict[str, str], ids: dict[str, str]) -> Recovered:
    """``item`` with its ``reveals:`` naming its trigger's id, and the id a trigger lacks."""
    if item.key in wanted.values() and item.id is None:
        item = replace(item, id=item.key)
    if item.key in wanted:
        item = replace(item, reveals=ids.get(wanted[item.key], wanted[item.key]))
    return item


def _built(shapes, depth: int = 0):
    """Every shape in tree order — the build's own — with a group's children in its place."""
    built, _ = members(shapes)
    for shape in built:
        if shape_type(shape) is MSO_SHAPE_TYPE.GROUP and depth < MAX_GROUP_DEPTH:
            yield from _built(shape.shapes, depth + 1)
        else:
            yield shape


def _ends(item: Recovered) -> list[str]:
    """The ids an arrow is drawn between; an end given as a point names none."""
    arrow = item.body.get("connector") or {}
    return [end for end in (arrow.get("from"), arrow.get("to")) if isinstance(end, str)]


def _joined(placed: list[Recovered]) -> tuple[list[Recovered], dict[str, str]]:
    """``placed`` without any arrow whose end none of them is, an arrow to one of those
    included, and why each was left out by its origin."""
    lost: dict[str, str] = {}
    while True:
        ids = {item.id or (None if item.morph else item.key) for item in placed}
        gone = {item.token: [e for e in _ends(item) if e not in ids] for item in placed}
        gone = {token: ends for token, ends in gone.items() if ends}
        if not gone:
            return placed, lost
        for token, ends in gone.items():
            named = " and ".join(repr(end) for end in dict.fromkeys(ends))
            lost[token] = f"its end {named} was not read back as a placement; not drafted"
        placed = [item for item in placed if item.token not in gone]


def _id(origin: Origin, *, position: int, pointed: set[str]) -> str | None:
    """The ``id:`` that keeps the placement's shapes named as they were: an author's own id,
    or a ``pN`` the draft's order would no longer give it, or an arrow is ``pointed`` at."""
    if origin.morph:
        return None
    if not _AUTO.fullmatch(origin.placement) or origin.placement != f"p{position}":
        return origin.placement
    if origin.placement in pointed:
        return origin.placement
    return None


def _image(
    shapes: list[Any], *, name: str
) -> tuple[dict[str, Any] | None, str | None, tuple[str, ...], tuple[tuple[str, bytes], ...]]:
    """An image placement's picture, as the file the draft will write beside it, and the
    lines set over it."""
    found = picture_in(shapes)
    got = picture(found, name=name) if found is not None else None
    if not isinstance(got, Picture):
        return None, None, (), ()
    body = got.image()
    texts = [s for s in shapes if s.has_text_frame and text_lines(s)]
    over = tuple(line for shape in texts for line in text_lines(shape))
    if over:
        body["over"] = list(over)
    sheets = [s for s in shapes if s is not found and s not in texts]
    note = None
    if sheets and over and all(s._element.find(f".//{qn('a:gradFill')}") is None for s in sheets):
        note = "its scrim is solved afresh"
    elif sheets:
        note = "its scrim is not read back; write it again under 'scrim:' to keep it"
    return {"image": body}, note, over, got.files


def _keeps_breaks(image: dict[str, Any]) -> bool:
    """Whether an image asks for display lettering or a glow, which give a typed break its row."""
    scrim = boolean(image.get("scrim"))
    glows = isinstance(scrim, dict) and boolean(scrim.get("glow"))
    return bool(glows) or image.get("lettering") == "display"


def _broken(shapes: list[Any]) -> list[str]:
    """The lines over an image, each with the breaks typed in it."""
    return [line for shape in shapes if shape.has_text_frame for line in broken_lines(shape)]


def _video(
    shapes: list[Any], *, name: str
) -> tuple[dict[str, Any] | None, str | None, tuple[tuple[str, bytes], ...]]:
    """A video placement's movie, as the files the draft will write beside it; nothing for one
    the component could not place, which the words walk names with the reason."""
    found = next((s for s in shapes if is_movie(s)), None)
    got = movie(found, name=name) if found is not None else None
    if not isinstance(got, Movie):
        return None, None, ()
    return got.body, got.unkept, got.files


def _over_sizes(shapes: list[Any]) -> tuple[float | None, ...]:
    """The point size of each line over an image, in the order ``_image`` reads them."""
    return tuple(
        next((run.font.size.pt for run in p.runs if run.font.size is not None), None)
        for shape in shapes
        if shape.has_text_frame and text_lines(shape)
        for p in shape.text_frame.paragraphs
        if flat(linked_text(p))
    )


def _unlit(body: dict[str, Any]) -> bool:
    """Whether an image's `scrim:` leaves the ink of its lines to the build."""
    scrim = boolean(body.get("image", {}).get("scrim"))
    if not isinstance(scrim, dict):
        return scrim in (None, True)
    sheeted = scrim.get("opacity") not in (None, AUTO) or scrim.get("gradient", "none") != "none"
    return "pair" not in scrim and not sheeted


def _letters(shapes: list[Any]) -> str | None:
    """The ink of the lines over an image, where the file states one for all of them."""
    inks = {
        str(run.font.color.rgb) if run.font.color.type == MSO_COLOR_TYPE.RGB else None
        for shape in shapes
        if shape.has_text_frame and text_lines(shape)
        for p in shape.text_frame.paragraphs
        for run in p.runs
    }
    return inks.pop() if len(inks) == 1 else None


def _painted(shapes: list[Any], colours: dict[str, str]) -> tuple[str, str | None] | None:
    """The plate's solid fill, and the ink of the first run on it that names a colour."""
    plate = next((s for s in shapes if shape_type(s) is MSO_SHAPE_TYPE.AUTO_SHAPE), None)
    fill = _fill(plate, colours) if plate is not None else None
    if fill is None:
        return None
    runs = (
        run
        for shape in shapes
        if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs
    )
    inks = (solid_colour(run._r.rPr, colours, see_through=True) for run in runs)
    return fill, next(filter(None, inks), None)


def _fill(shape, colours: dict[str, str]) -> str | None:
    """The colour of ``shape``'s own solid fill, whatever its opacity."""
    return solid_colour(shape._element.find(qn("p:spPr")), colours, see_through=True)


def _safe(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", key).strip("-") or "image"


def _icon(
    shapes: list[Any],
    box: Box,
    canvas: tuple[int, int],
    icons: tuple[Path, ...],
    colours: dict[str, str],
) -> tuple[dict[str, Any] | None, str | None]:
    """An icon placement as the glyph it draws, and the fill it was painted; nothing for a
    drawing no glyph name reaches, which the words walk names with its alt text."""
    name = glyph_name(shapes[0], icons) if len(shapes) == 1 else None
    if name is None:
        return None, None
    shape = shapes[0]
    fields: dict[str, Any] = {"name": name}
    drawn, short = slide_box(shape), min(box[2] * canvas[0], box[3] * canvas[1])
    size = round(drawn[2] / short, 2) if drawn and short else 1.0
    if size != 1.0:
        fields["size"] = size
    alt, decorative = described(shape)
    if is_ghost(shape):
        fields["opacity"] = opacity(shape)  # decorative by being faint, and takes no alt
    elif decorative:
        fields["decorative"] = True
    elif alt and not is_file_name(alt):
        fields["alt"] = escaped(alt)
    return {"icon": fields}, _fill(shape, colours)


def _union(shapes: list[Any], canvas: tuple[int, int]) -> Box:
    width, height = canvas
    edges = [
        (box[0], box[1], box[0] + box[2], box[1] + box[3])
        for box in map(slide_box, shapes)
        if box is not None
    ]
    left = min(e[0] for e in edges)
    top = min(e[1] for e in edges)
    return (
        left / width,
        top / height,
        (max(e[2] for e in edges) - left) / width,
        (max(e[3] for e in edges) - top) / height,
    )
