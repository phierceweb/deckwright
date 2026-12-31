"""Cards, pictures and movies in a deck deckwright did not build, recognised from their shapes."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import PurePosixPath
from typing import Any, ClassVar

from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from deckwright.motion.read import looping, media_calls, self_starting
from deckwright.spec._tree import is_picture, shape_type, slide_box
from deckwright.utils.a11y import described, is_file_name, is_own_name
from deckwright.utils.clip import clip_ms, clip_problem
from deckwright.utils.links import escaped

_FILLS = tuple(qn(f"a:{tag}") for tag in ("solidFill", "gradFill", "pattFill", "blipFill"))
_MOST_LINES = 2  # a heading and a line of copy; more than that is a list
# A plate this much of the slide or more is a panel the slide's own words sit on.
_MOST_OF_SLIDE = 0.4

_POSTERS = ("png", "jpg")


@dataclass(frozen=True)
class Picture:
    """A picture's own file, and the text a screen reader says for it."""

    kind: ClassVar[str] = "picture"
    plays: ClassVar[dict[str, Any]] = {}

    name: str  # the file name the draft gives it in its media folder
    blob: bytes
    alt: str | None = None
    decorative: bool = False

    def image(self) -> dict[str, Any]:
        """The ``image:`` mapping that places this picture."""
        return {"src": self.name, **said(self.alt, self.decorative)}

    @property
    def body(self) -> dict[str, Any]:
        return {"image": self.image()}

    @property
    def files(self) -> tuple[tuple[str, bytes], ...]:
        return ((self.name, self.blob),)

    def within(self, folder: str) -> Picture:
        """The same picture, its file named in ``folder``."""
        return replace(self, name=f"{folder}/{self.name}")


@dataclass(frozen=True)
class Movie:
    """A movie's own file and its poster's, the text a screen reader says for it, and how it
    plays."""

    kind: ClassVar[str] = "video"

    name: str  # the file names the draft gives the clip and its poster in its media folder
    blob: bytes
    poster: str
    still: bytes
    alt: str | None = None
    decorative: bool = False
    auto: bool = False  # it starts with its slide
    loop: bool = False
    unkept: str | None = None  # what the deck sets on it that a ``video:`` has no field for

    def video(self) -> dict[str, Any]:
        """The ``video:`` mapping that places this movie."""
        words = said(self.alt, self.decorative)
        return {"src": self.name, "poster": self.poster, **words, **self.plays}

    @property
    def plays(self) -> dict[str, Any]:
        """How it plays, as fields: nothing for one that waits for its click and ends."""
        fields: dict[str, Any] = {"play": "auto"} if self.auto else {}
        return {**fields, "loop": True} if self.loop else fields

    @property
    def body(self) -> dict[str, Any]:
        return {"video": self.video()}

    @property
    def files(self) -> tuple[tuple[str, bytes], ...]:
        return ((self.name, self.blob), (self.poster, self.still))

    def within(self, folder: str) -> Movie:
        """The same movie, its files named in ``folder``."""
        return replace(self, name=f"{folder}/{self.name}", poster=f"{folder}/{self.poster}")


def said(alt: str | None, decorative: bool) -> dict[str, Any]:
    """What a figure says of itself, as fields: its alternative text, else its mark."""
    if alt:
        return {"alt": escaped(alt)}
    return {"decorative": True} if decorative else {}


def filled(shape) -> bool:
    """Whether the shape paints a fill of its own or its style's, rather than nothing."""
    props = shape._element.find(qn("p:spPr"))
    if props is None or props.find(qn("a:noFill")) is not None:
        return False
    if any(props.find(tag) is not None for tag in _FILLS):
        return True
    ref = shape._element.find(f"{qn('p:style')}/{qn('a:fillRef')}")
    return ref is not None and ref.get("idx", "0") != "0"


def plate(shape) -> bool:
    """A filled drawn shape with no words: the plate a card's text may sit on."""
    return shape_type(shape) is MSO_SHAPE_TYPE.AUTO_SHAPE and filled(shape)


def card(
    lines: tuple[str, ...], source: Any, plates: list[Any], *, canvas: tuple[int, int]
) -> tuple[dict, Any] | None:
    """``lines`` as a ``card:`` mapping, and the plate it claims, when ``source`` is a card.

    A filled shape holding one or two paragraphs is one; so is a text box holding them that
    lies on exactly one plate.
    """
    if source is None or len(lines) > _MOST_LINES:
        return None
    if plate(source):
        return (_card_body(lines, source), None) if _card_sized(source, canvas) else None
    if shape_type(source) is not MSO_SHAPE_TYPE.TEXT_BOX:
        return None
    under = [p for p in plates if _contains(p, source) and _card_sized(p, canvas)]
    if len(under) != 1:
        return None
    return _card_body(lines, source), under[0]


def cards_of(
    bodies: list[Any], plates: dict[Any, tuple[Any, str]], *, canvas: tuple[int, int]
) -> tuple[list[dict], list[Any], list[str]]:
    """Which of ``bodies`` are cards and which stay words, both in reading order, and the
    dropped-shape names of the plates the cards claimed. ``plates`` maps a plate's element
    to the plate and that name."""
    under = [p for p, _ in plates.values()]
    shared: dict[Any, list[Any]] = {}
    for body in bodies:
        if (lying := lone_plate(body.source, under, canvas=canvas)) is not None:
            shared.setdefault(lying._element, []).append(body)
    merged = {
        plate_: split_card([(b.lines, b.source) for b in group])
        for plate_, group in shared.items()
        if len(group) > 1
    }
    on = {id(body): plate_ for plate_ in merged for body in shared[plate_]}
    cards: list[dict] = []
    words: list[Any] = []
    claimed: list[str] = []
    claimed_plates: set[Any] = set()
    for body in bodies:
        if id(body) in on:
            plate_ = on[id(body)]
            split = merged[plate_]
            if split is None:
                words.append(body)  # the boxes on it hold more than a card does
            elif plate_ not in claimed_plates:
                cards.append(split)
                claimed.append(plates[plate_][1])
                claimed_plates.add(plate_)
            continue
        found = card(body.lines, body.source, under, canvas=canvas)
        if found is None:
            words.append(body)
            continue
        cards.append(found[0])
        if found[1] is not None:
            claimed.append(plates[found[1]._element][1])
    return cards, words, claimed


def lone_plate(source: Any, plates: list[Any], *, canvas: tuple[int, int]) -> Any | None:
    """The one card-sized plate the text box ``source`` lies on, or ``None``."""
    if source is None or shape_type(source) is not MSO_SHAPE_TYPE.TEXT_BOX:
        return None
    under = [p for p in plates if _contains(p, source) and _card_sized(p, canvas)]
    return under[0] if len(under) == 1 else None


def split_card(boxes: list[tuple[tuple[str, ...], Any]]) -> dict | None:
    """Text boxes sharing one plate, given in reading order, as one card when together they
    hold a heading and a line or less; ``None`` when they hold more, and stay words."""
    lines = tuple(line for box_lines, _ in boxes for line in box_lines)
    if len(lines) > _MOST_LINES:
        return None
    return _card_body(lines, boxes[0][1])


def _card_body(lines: tuple[str, ...], source: Any) -> dict:
    if len(lines) == _MOST_LINES:
        return {"heading": lines[0], "body": lines[1]}
    return {"heading" if in_bold(source) else "body": lines[0]}


def in_bold(shape: Any) -> bool:
    """Whether every run of the shape's first paragraph is bold: words marked in a line of body
    copy are, and the rest of the line is not."""
    runs = shape.text_frame.paragraphs[0].runs
    return bool(runs) and all(run.font.bold for run in runs)


def _card_sized(shape: Any, canvas: tuple[int, int]) -> bool:
    box = slide_box(shape)
    return box is not None and box[2] * box[3] < _MOST_OF_SLIDE * canvas[0] * canvas[1]


def _contains(outer: Any, inner: Any) -> bool:
    """Whether ``inner`` lies on ``outer`` where the slide draws them, groups and all."""
    a, b = slide_box(outer), slide_box(inner)
    if a is None or b is None:
        return False
    return (
        a[0] <= b[0] and a[1] <= b[1] and b[0] + b[2] <= a[0] + a[2] and b[1] + b[3] <= a[1] + a[3]
    )


def picture_in(shapes: list[Any]) -> Any | None:
    """The shape holding the picture of a placement the build drew: a ``p:pic``, or the shape
    LibreOffice fills with a masked one when it saves the file."""
    drawn = next((s for s in shapes if is_picture(s)), None)
    return drawn or next((s for s in shapes if _blip(s) is not None), None)


def _blip(shape) -> Any | None:
    return shape._element.find(f"{qn('p:spPr')}/{qn('a:blipFill')}/{qn('a:blip')}")


def picture(shape, *, name: str) -> Picture | str:
    """The picture's own file as ``name`` with its extension, or why it cannot be read."""
    blip = _blip(shape)
    try:
        image = shape.image if blip is None else shape.part.get_image(blip.get(qn("r:embed")))
    except (KeyError, ValueError, AttributeError):
        return "a linked picture, whose file is not in the deck"
    alt, decorative = words_for(shape)
    return Picture(name=f"{name}.{image.ext}", blob=image.blob, alt=alt, decorative=decorative)


def movie(shape, *, name: str) -> Movie | str:
    """The movie's own file as ``name`` with its extension and its poster beside it, or why
    the ``video`` component could not place it."""
    part = clip_part(shape._element, shape.part)
    if part is None:
        return "a linked movie, whose file is not in the deck"
    stored = PurePosixPath(str(part.partname))
    problem = clip_problem(stored.name, len(part.blob))
    if problem is not None:
        return problem
    try:
        still = shape.part.get_image(shape._element.blip_rId)
        ext = still.ext
    except (KeyError, ValueError, AttributeError, OSError):
        ext = None
    if ext not in _POSTERS:
        return "a movie whose poster is not a PNG or JPEG picture"
    alt, decorative = words_for(shape, movie=True)
    timed = shape._element.getroottree().getroot()
    # The build writes the clip's length into the step that starts it, and refuses one with none.
    auto = shape.shape_id in self_starting(timed) and clip_ms(part.blob) is not None
    return Movie(
        name=f"{name}{stored.suffix}",
        blob=part.blob,
        poster=f"{name}.poster.{ext}",
        still=still.blob,
        alt=alt,
        decorative=decorative,
        auto=auto,
        loop=shape.shape_id in looping(timed),
        unkept=_unkept(shape, media_calls(timed).get(shape.shape_id, set()), auto=auto),
    )


def words_for(shape, *, movie: bool = False) -> tuple[str | None, bool]:
    """A figure's alternative text on one line, unless it is only a file name or, for a
    ``movie``, only the shape's own name, and whether it is marked decorative."""
    text, decorative = described(shape)
    if movie and text and is_own_name(text, str(shape.name)):
        text = None
    alt = " ".join((text or "").split()) or None
    return (None if alt is not None and is_file_name(alt) else alt), decorative


def clip_part(pic, part) -> Any | None:
    """The part holding the movie of a ``p:pic`` on the slide ``part``; None for a picture, and
    where the deck names a file outside it."""
    video = pic.find(f".//{qn('a:videoFile')}")
    rel = part.rels.get(video.get(qn("r:link"))) if video is not None else None
    return None if rel is None or rel.is_external else rel.target_part


def _unkept(shape, calls: set[str], *, auto: bool) -> str | None:
    crop = shape._element.find(f"{qn('p:blipFill')}/{qn('a:srcRect')}")
    notes = []
    if crop is not None and any(value not in ("0", "0%") for value in crop.attrib.values()):
        notes.append("its crop is not kept: a video shows the whole poster")
    if calls - ({"pause", "start"} if auto else {"pause"}):
        notes.append("its playback is not kept: a video has no field for it")
    return "; ".join(notes) or None
