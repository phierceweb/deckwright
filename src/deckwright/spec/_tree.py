"""Walk a slide's shape tree into leaves, in the order a human reads them.

An element the tree holds that is not a shape at all is named rather than walked, so a
deck carrying one is still harvested.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from deckwright.utils.links import join, typed
from deckwright.utils.mce import resolved_children

# A group nested deeper than this is named in `dropped` rather than walked, so a
# pathological file cannot exhaust the stack.
MAX_GROUP_DEPTH = 8

# Two shapes read as one row while each overlaps the other by more than this much of
# its own height. A fraction, so it holds inside a group's own child space too.
_ROW_OVERLAP = 0.35

# The children of a `p:spTree` or `p:grpSp` python-pptx has a shape proxy for. Any
# other content tag, such as `p:contentPart` for ink, a slide's factory raises on and a
# group's hands back as a bare shape with no geometry to read.
_SHAPE_TAGS = frozenset(
    qn(tag) for tag in ("p:sp", "p:grpSp", "p:graphicFrame", "p:cxnSp", "p:pic")
)

# Children of a `p:spTree` or `p:grpSp` that were never shapes to begin with.
_SCAFFOLDING = frozenset({qn("p:nvGrpSpPr"), qn("p:grpSpPr"), qn("p:extLst")})


@dataclass(frozen=True)
class Unreadable:
    """An element of the shape tree python-pptx will not hand over as a shape."""

    tag: str


def tag(element) -> str:
    local = element.tag.rpartition("}")[2]
    return f"{element.prefix}:{local}" if element.prefix else local


def shape_type(shape) -> MSO_SHAPE_TYPE | None:
    """``shape_type`` is ``None`` for SmartArt and raises for a ``<p:sp>`` python-pptx
    cannot classify."""
    try:
        return shape.shape_type
    except NotImplementedError:
        return None


def is_picture(shape) -> bool:
    """A ``p:pic``, a filled picture placeholder included — python-pptx types that one as a
    placeholder, not as the picture it holds."""
    return bool(shape._element.tag == qn("p:pic"))


def is_movie(shape) -> bool:
    """A ``p:pic`` that is a movie's poster."""
    return is_picture(shape) and shape._element.find(f".//{qn('a:videoFile')}") is not None


def leaves(shapes, depth: int = 0):
    """Every leaf shape, in reading order, and every element that is not one.

    Only shapes carrying words are banded into rows; art follows them in its own
    top-then-left order, so a tall decoration cannot split the row its caption reads in.
    A group's children report offsets in its own child space, which is not comparable
    with slide space — so they are ordered among themselves and the run takes the
    group's place. A group that yields nothing, and one past :data:`MAX_GROUP_DEPTH`,
    are yielded whole, which lands them in ``dropped`` under their own name.
    """
    built, unreadable = members(shapes)
    worded: list = []
    art: list = []
    for shape in built:
        (worded if carries_words(shape, depth) else art).append(shape)
    ordered = _reading_order(worded) + sorted(art, key=lambda s: (s.top or 0, s.left or 0))
    for shape in ordered:
        if shape_type(shape) is not MSO_SHAPE_TYPE.GROUP or depth >= MAX_GROUP_DEPTH:
            yield shape
            continue
        yield from list(leaves(shape.shapes, depth + 1)) or [shape]
    yield from unreadable


def carries_words(shape, depth: int = 0) -> bool:
    """Whether the shape, or any child of a group, holds text or a table."""
    if shape_type(shape) is MSO_SHAPE_TYPE.GROUP:
        if depth >= MAX_GROUP_DEPTH:
            return False
        built, _ = members(shape.shapes)
        return any(carries_words(child, depth + 1) for child in built)
    if shape.has_table:
        return True
    return bool(shape.has_text_frame and shape.text_frame.text.strip())


def members(shapes) -> tuple[list, list[Unreadable]]:
    """The shapes python-pptx can build and place, and the elements it cannot.

    Iterating the tree itself is not safe: a group hands back anything it does not
    recognise as a bare shape with no geometry, and a slide raises instead. Both are
    still the author's slide, so an unreadable element is named rather than ending
    the harvest. An ``mc:AlternateContent`` is read from the branch
    :func:`~deckwright.utils.mce.branch` chooses.
    """
    built: list = []
    unreadable: list[Unreadable] = []
    for element in resolved_children(shapes._element):
        if not isinstance(element.tag, str) or element.tag in _SCAFFOLDING:
            continue
        shape = _build(shapes, element) if element.tag in _SHAPE_TAGS else None
        if shape is None:
            unreadable.append(Unreadable(tag(element)))
        else:
            built.append(shape)
    return built, unreadable


def slide_box(shape) -> tuple[int, int, int, int] | None:
    """``shape``'s left, top, width and height in slide space, EMU, through every group around
    it; ``None`` when it reports no geometry. A turned shape's box is the upright rectangle
    around it. A group with no child extent, as one assembled by moving shapes into it has,
    leaves its children as they are.
    """
    box = (shape.left, shape.top, shape.width, shape.height)
    if None in box:
        return None
    left, top, width, height = (float(v) for v in box)
    space = _around(shape)
    corners = [space.place(left + dx, top + dy) for dx in (0, width) for dy in (0, height)]
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    return round(min(xs)), round(min(ys)), round(max(xs) - min(xs)), round(max(ys) - min(ys))


@dataclass(frozen=True)
class _Space:
    """Where a child space lands on the slide: ``anchor`` at ``origin``, scaled along its own
    axes, then turned and mirrored by ``axes``, the images of its x and y unit vectors."""

    origin: tuple[float, float]
    anchor: tuple[float, float]
    scale: tuple[float, float]
    axes: tuple[tuple[float, float], tuple[float, float]]

    def place(self, x: float, y: float) -> tuple[float, float]:
        u = (x - self.anchor[0]) * self.scale[0]
        v = (y - self.anchor[1]) * self.scale[1]
        (ax, ay), (bx, by) = self.axes
        return self.origin[0] + u * ax + v * bx, self.origin[1] + u * ay + v * by


_SLIDE = _Space((0.0, 0.0), (0.0, 0.0), (1.0, 1.0), ((1.0, 0.0), (0.0, 1.0)))


def _around(shape) -> _Space:
    """The space ``shape`` is drawn in, through every group around it."""
    space = _SLIDE
    for group in reversed(list(shape._element.iterancestors(qn("p:grpSp")))):
        space = _entered(space, group)
    return space


def slide_point(shape, across: float, down: float) -> tuple[float, float] | None:
    """The point that far ``across`` and ``down`` ``shape``'s box before its own flips and turn,
    as fractions of it, in slide space, EMU; ``None`` when it reports no geometry."""
    xfrm = shape._element.find(f"{qn('p:spPr')}/{qn('a:xfrm')}")
    if xfrm is None or None in (shape.left, shape.top, shape.width, shape.height):
        return None
    flipped_h, flipped_v = (xfrm.get(key) in ("1", "true") for key in ("flipH", "flipV"))
    dx = (across - 0.5) * shape.width * (-1 if flipped_h else 1)
    dy = (down - 0.5) * shape.height * (-1 if flipped_v else 1)
    turn = math.radians(int(xfrm.get("rot", 0)) / 60000)
    return _around(shape).place(
        shape.left + shape.width / 2 + dx * math.cos(turn) - dy * math.sin(turn),
        shape.top + shape.height / 2 + dx * math.sin(turn) + dy * math.cos(turn),
    )


def _entered(space: _Space, group) -> _Space:
    """The space ``group``'s children are drawn in, given the space it is drawn in: its box is
    scaled there along that space's axes, then flipped and turned about its centre, flip
    first. A group that maps nothing leaves ``space`` as it is."""
    xfrm = group.find(f"{qn('p:grpSpPr')}/{qn('a:xfrm')}")
    if xfrm is None:
        return space
    parts = [xfrm.find(qn(f"a:{name}")) for name in ("off", "ext", "chOff", "chExt")]
    if any(part is None for part in parts):
        return space
    off, ext, ch_off, ch_ext = parts
    ch_cx, ch_cy = int(ch_ext.get("cx", 0)), int(ch_ext.get("cy", 0))
    if not ch_cx or not ch_cy:
        return space
    cx, cy = int(ext.get("cx", 0)), int(ext.get("cy", 0))
    centre = space.place(int(off.get("x", 0)) + cx / 2, int(off.get("y", 0)) + cy / 2)
    degrees = int(xfrm.get("rot", 0)) / 60000
    turn = math.radians(degrees)
    # Nearer a quarter turn than level, it takes its parent's stretch on swapped axes.
    quarter = 45 <= degrees % 180 < 135
    stretch = (space.scale[1], space.scale[0]) if quarter else space.scale
    across = -1.0 if xfrm.get("flipH") in ("1", "true") else 1.0
    over = -1.0 if xfrm.get("flipV") in ("1", "true") else 1.0
    (ax, ay), (bx, by) = space.axes
    x_axis = (math.cos(turn) * across, math.sin(turn) * across)
    y_axis = (-math.sin(turn) * over, math.cos(turn) * over)
    return _Space(
        origin=centre,
        anchor=(int(ch_off.get("x", 0)) + ch_cx / 2, int(ch_off.get("y", 0)) + ch_cy / 2),
        scale=(cx * stretch[0] / ch_cx, cy * stretch[1] / ch_cy),
        axes=(
            (x_axis[0] * ax + x_axis[1] * bx, x_axis[0] * ay + x_axis[1] * by),
            (y_axis[0] * ax + y_axis[1] * bx, y_axis[0] * ay + y_axis[1] * by),
        ),
    )


def _build(shapes, element):
    """The shape ``element`` reads back as, or ``None`` when it carries no geometry."""
    try:
        shape = shapes._shape_factory(element)
        _ = (shape.top, shape.left, shape.height)
    except Exception:
        return None
    return shape


def _reading_order(shapes: list) -> list:
    return [shape for row in _rows(shapes) for shape in sorted(row, key=lambda s: s.left or 0)]


def _rows(shapes: list) -> list[list]:
    """The shapes banded into visual rows, top to bottom.

    A row is a set of shapes that all share a vertical band with one another. Sorting on
    an exact ``top`` instead reverses a row a human reads left to right, because shapes
    laid out as one band sit anywhere from thousandths of an inch to a third of a line
    apart. A grouped or layout-inherited shape can also report no offset at all.
    """
    rows: list[list] = []
    for shape in sorted(shapes, key=lambda s: (s.top or 0, s.left or 0)):
        if rows and all(_one_band(member, shape) for member in rows[-1]):
            rows[-1].append(shape)
        else:
            rows.append([shape])
    return rows


def _one_band(first, other) -> bool:
    """Whether two shapes overlap by enough of *each* height to read as one row.

    Both heights have to be covered, so a caption does not join the tall panel it
    merely starts beside.
    """
    heights = (first.height or 0, other.height or 0)
    overlap = min(_bottom(first), _bottom(other)) - max(first.top or 0, other.top or 0)
    return all(overlap > _ROW_OVERLAP * height for height in heights)


def _bottom(shape) -> int:
    return (shape.top or 0) + (shape.height or 0)


SOFT_BREAK = "\x0b"  # what python-pptx hands back for an ``<a:br/>`` inside a paragraph


TYPED = "{deckwright}typed"
"""Set in memory on a paragraph the build drew from marked copy: that copy, for a draft."""


def linked_text(paragraph) -> str:
    """A paragraph's text as a spec writes it: a hyperlinked run as ``[words](address)``,
    and copy that would read as a link or as emphasis without being either escaped. One that
    still holds what the build drew from marked copy is that copy.
    """
    held = paragraph._p.get(TYPED)
    return typed(runs_of(paragraph)) if held is None else held


def runs_of(paragraph) -> list[tuple[str, str | None]]:
    """A paragraph's words in order, each with the address they link to."""
    out: list[tuple[str, str | None]] = []
    runs = iter(paragraph.runs)  # one proxy per a:r, in document order
    for child in paragraph._p.iterchildren():
        tag = child.tag.rpartition("}")[2]
        if tag == "br":
            out.append((SOFT_BREAK, None))
        elif tag in ("r", "fld"):
            run = next(runs) if tag == "r" else None
            text = "".join(t.text or "" for t in child.iter(qn("a:t")))
            out.append((text, run.hyperlink.address if run is not None else None))
    return out


def flat(text: str) -> str:
    """A paragraph's words on one line: a soft break is a wrap, not a new item, and
    python-pptx writes the character it becomes back out as literal ``_x000B_``.
    Nothing else moves — the author's own spacing is content."""
    return text.replace(SOFT_BREAK, " ").strip()


def table_grid(shape) -> tuple[tuple[str, ...], ...]:
    """A table's cells as text, row by row, each cell's paragraphs joined."""
    return tuple(
        tuple(
            flat(join([linked_text(p) for p in cell.text_frame.paragraphs], "\n"))
            for cell in row.cells
        )
        for row in shape.table.rows
    )
