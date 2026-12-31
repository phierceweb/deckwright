"""What a slide shows somewhere just before a picture on it is drawn, read from its own shapes.

A mask cuts a picture away at its corners and its own clear parts let the slide through, and the
words over it can reach either.
"""

from __future__ import annotations

from io import BytesIO
from math import ceil
from typing import Any

from PIL import Image, ImageChops, ImageDraw
from pptx.oxml.ns import qn

from deckwright.imagery.fit import ImageFit
from deckwright.imagery.sample import CELLS, Outline, load, piece, sheet
from deckwright.layouts.registry import SlideCtx
from deckwright.theme.model import Rect

_EMU_PER_INCH = 914400
_PER_UNIT = 100000
_ROUND_DEFAULT = 0.16667  # a rounded rectangle's corner where its file names none

_STEPS = 8  # straight pieces a curve is drawn in
_POLYGONS = {
    "triangle": ((0.5, 0.0), (1.0, 1.0), (0.0, 1.0)),
    "diamond": ((0.5, 0.0), (1.0, 0.5), (0.5, 1.0), (0.0, 0.5)),
}

Pixels = tuple[int, int, int, int]
Point = tuple[float, float]


def beneath(ctx: SlideCtx, picture: Any, rect: Rect, size: tuple[int, int]) -> Image.Image:
    """``rect`` of the slide as it lies under the shape ``picture``, ``size`` pixels large."""
    shown = sheet(size, ctx.pair.bg)
    if ctx.backdrop is not None and ctx.spec.background.kind == "page":
        _lay(shown, rect, load(ctx.backdrop.path), ctx.backdrop.fit)  # the template's: no shape
    for shape in ctx.slide.shapes:
        if shape.shape_id == picture.shape_id:
            break
        frame = _inches(shape.left, shape.top, shape.width, shape.height)
        if frame.overlap(rect) is None:
            continue
        source = getattr(shape, "image", None) or getattr(shape, "poster_frame", None)
        if source is not None:
            trim = (shape.crop_left, shape.crop_top, shape.crop_right, shape.crop_bottom)
            fit = ImageFit(frame, trim)
            image = Image.open(BytesIO(source.blob)).convert("RGBA")
            _lay(shown, rect, image, fit, corner=_corner(shape._element.spPr))
        elif shape.has_chart:
            _chart(ctx, shown, shape.shape_id, _pixels(frame, rect, size))
        elif shape.has_table:
            _table(shown, rect, shape.table, frame)
        elif (spPr := shape._element.find(qn("p:spPr"))) is not None:
            _fill(shown, spPr, _pixels(frame, rect, size))
    return shown


def _lay(
    shown: Image.Image, rect: Rect, image: Image.Image, fit: ImageFit, *, corner: float = 0.0
) -> None:
    part, window = fit.dest.overlap(rect), fit.window_under(rect)
    if part is None or window is None:
        return
    left, top, right, bottom = _pixels(part, rect, shown.size)
    if right > left and bottom > top:
        outline = Outline(fit.window, corner) if corner else None
        drawn = piece(image, window, (right - left, bottom - top), outline=outline)
        shown.alpha_composite(drawn, (left, top))


def _fill(shown: Image.Image, spPr: Any, at: Pixels) -> None:
    """A shape's own fill, flat or fading down it."""
    stops = [
        (str(colour.get("val")), int(alpha.get("val")) / _PER_UNIT if alpha is not None else 1.0)
        for fill in (spPr.find(qn("a:solidFill")), spPr.find(qn("a:gradFill")))
        if fill is not None
        for colour in fill.iter(qn("a:srgbClr"))
        for alpha in (colour.find(qn("a:alpha")),)
    ]
    left, top, right, bottom = at
    if not stops or right <= left or bottom <= top:
        return
    shape = _cover(spPr, at, shown.size)
    (colour, first), (_, last) = stops[0], stops[-1]
    veil = sheet(shown.size, colour)
    fade = Image.new("L", (1, shown.height))
    for row in range(shown.height):
        down = min(max((row + 0.5 - top) / (bottom - top), 0.0), 1.0)
        fade.putpixel((0, row), round(255 * (first + (last - first) * down)))
    veil.putalpha(Image.composite(fade.resize(shown.size), Image.new("L", shown.size, 0), shape))
    shown.alpha_composite(veil)


def _cover(spPr: Any, at: Pixels, size: tuple[int, int]) -> Image.Image:
    """Where a shape's fill lies, white on black."""
    shape = Image.new("L", size, 0)
    left, top, right, bottom = at
    preset = spPr.find(qn("a:prstGeom"))
    kind = "" if preset is None else str(preset.get("prst"))
    if preset is None or kind in _POLYGONS:
        for ring in _rings(spPr) if preset is None else [_POLYGONS[kind]]:
            points = [(left + x * (right - left), top + y * (bottom - top)) for x, y in ring]
            part = Image.new("L", size, 0)
            ImageDraw.Draw(part).polygon(points, fill=255)
            shape = ImageChops.difference(shape, part)  # a ring inside another is a hole
        return shape
    pen = ImageDraw.Draw(shape)
    if kind == "ellipse":
        pen.ellipse((left, top, right - 1, bottom - 1), fill=255)
    else:
        radius = _corner(spPr) * min(right - left, bottom - top)
        pen.rounded_rectangle((left, top, right - 1, bottom - 1), radius, fill=255)
    return shape


def _rings(spPr: Any) -> list[list[Point]]:
    """The outlines a drawn shape is filled between, in fractions of its box."""
    rings: list[list[Point]] = []
    for path in spPr.iterfind(f"{qn('a:custGeom')}/{qn('a:pathLst')}/{qn('a:path')}"):
        wide, high = int(path.get("w", 0)) or 1, int(path.get("h", 0)) or 1
        for step in path:
            points = [
                (int(pt.get("x")) / wide, int(pt.get("y")) / high) for pt in step.iter(qn("a:pt"))
            ]
            if step.tag == qn("a:moveTo"):
                rings.append(points)
            elif step.tag == qn("a:cubicBezTo"):
                rings[-1] += _curve(rings[-1][-1], *points)
            else:
                rings[-1] += points
    return [ring for ring in rings if len(ring) > 2]


def _curve(p0: Point, p1: Point, p2: Point, p3: Point) -> list[Point]:
    out = []
    for n in range(1, _STEPS + 1):
        t = n / _STEPS
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
        x, y = (a * p0[i] + b * p1[i] + c * p2[i] + d * p3[i] for i in (0, 1))
        out.append((x, y))
    return out


def _table(shown: Image.Image, rect: Rect, table: Any, frame: Rect) -> None:
    pen = ImageDraw.Draw(shown)
    across = [0, *(column.width for column in table.columns)]
    down = [0, *(row.height for row in table.rows)]
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            fill = cell._tc.find(f"{qn('a:tcPr')}/{qn('a:solidFill')}/{qn('a:srgbClr')}")
            if cell.is_spanned or fill is None:
                continue
            wide, high = (cell.span_width, cell.span_height) if cell.is_merge_origin else (1, 1)
            at = _inches(
                sum(across[: c + 1]),
                sum(down[: r + 1]),
                sum(across[c + 1 : c + 1 + wide]),
                sum(down[r + 1 : r + 1 + high]),
            )
            place = Rect(frame.left + at.left, frame.top + at.top, at.width, at.height)
            left, top, right, bottom = _pixels(place, rect, shown.size)
            if right > left and bottom > top:
                pen.rectangle((left, top, right - 1, bottom - 1), fill=f"#{fill.get('val')}")


def _chart(ctx: SlideCtx, shown: Image.Image, shape_id: int, at: Pixels) -> None:
    """A chart's marks have no place of their own in the file, so the colours they are drawn in
    and the ground between them take turns across it, each wide enough to be read by itself."""
    record = next(s for s in ctx.manifest.slides[-1].shapes if s.shape_id == shape_id)
    colours = [str(drawn["colour"]) for drawn in record.fills]
    left, top = max(at[0], 0), max(at[1], 0)
    right, bottom = min(at[2], shown.width), min(at[3], shown.height)
    pen, wide = ImageDraw.Draw(shown), ceil(2 * max(shown.size) / CELLS)
    if bottom <= top:
        return
    for n, first in enumerate(range(left, right, wide)):
        turn = n % (len(colours) + 1)
        if turn < len(colours):
            last = min(first + wide, right) - 1
            pen.rectangle((first, top, last, bottom - 1), fill=f"#{colours[turn]}")


def _corner(spPr: Any) -> float:
    """How far a shape's corners are rounded, as a fraction of its short side."""
    geometry = spPr.find(qn("a:prstGeom"))
    kind = None if geometry is None else geometry.get("prst")
    if kind == "roundRect":
        guide = geometry.find(f".//{qn('a:gd')}")
        return (
            int(guide.get("fmla").split()[1]) / _PER_UNIT if guide is not None else _ROUND_DEFAULT
        )
    return 0.5 if kind == "ellipse" else 0.0


def _inches(left: int, top: int, width: int, height: int) -> Rect:
    return Rect(*(v / _EMU_PER_INCH for v in (left, top, width, height)))


def _pixels(part: Rect, rect: Rect, size: tuple[int, int]) -> Pixels:
    """The left, top, right and bottom of ``part`` in a picture of ``rect`` at ``size``."""
    across, down = size[0] / rect.width, size[1] / rect.height
    return (
        round((part.left - rect.left) * across),
        round((part.top - rect.top) * down),
        round((part.right - rect.left) * across),
        round((part.bottom - rect.top) * down),
    )
