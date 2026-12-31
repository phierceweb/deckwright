"""A photograph in a placement, optionally with text reversed out of it.

``over:`` lines are placed inside the picture's own rectangle and get a sheet of colour by
default, solved against the pixels under them, or a glow round the letters where one is asked for.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path

from PIL import Image
from pptx.util import Centipoints

from deckwright.components._over import (
    GLOW_OPACITY,
    OverLine,
    note_glow_unneeded,
    over_lines,
    rows_of,
    stack_rect,
)
from deckwright.components._shape import figure_text, known_fields
from deckwright.errors import LayoutError
from deckwright.imagery.backdrop import Backdrop
from deckwright.imagery.beneath import beneath
from deckwright.imagery.draw import paint_scrim, place_picture
from deckwright.imagery.fit import CENTRE, FITS, MASKS, ImageFit, fit_image, parse_aspect, square
from deckwright.imagery.lettering import Ground, Lettering, Row
from deckwright.imagery.sample import Outline, aspect, cells, sheet
from deckwright.imagery.scrim import (
    Scrim,
    ScrimSpec,
    gradient_fraction,
    refuse_glow,
    resolve,
    scrim_spec,
)
from deckwright.imagery.tone import CHANNELS, toned
from deckwright.layouts.components import BodyResult, RevealItem, component
from deckwright.layouts.registry import SlideCtx
from deckwright.spec._scalars import boolean
from deckwright.theme.media import resolve_media
from deckwright.theme.model import Rect
from deckwright.utils.a11y import describe
from deckwright.utils.color import AA_NORMAL, required_ratio
from deckwright.utils.keys import refuse_unknown
from deckwright.utils.shapes import ALIGN, ANCHOR, Emphasis, break_lines, glow, para, textbox
from deckwright.utils.text import inches_apart

_FIELDS = (
    *("src", "alt", "decorative", "fit", "crop", "focus", "tone"),
    *("mask", "radius", "inset", "scrim", "over", "lettering"),
)
_LETTERINGS = ("plain", "display")
_TONE_KEYS = ("dark", "light", "filter")
_MAX_RADIUS = 0.5
_INSET_DEFAULT = 0.025  # fraction of canvas width between the picture and its text
_FIT_SLACK_IN = 0.01
_OVER_PAIRS = ("inverse", "page")
_GLOW_RADIUS = 0.30  # of the stack's smallest line


@component("image")
def image(ctx: SlideCtx) -> BodyResult:
    """Fit a source into the placement, mask it, and write any text on it so that it reads."""
    known_fields(ctx, _FIELDS)
    alt, decorative = figure_text(ctx)
    src = ctx.body.get("src")
    if not src:
        raise LayoutError(f"{_where(ctx)}: 'src' must name an image file")
    path = _toned(ctx, resolve_media(str(src), template=ctx.theme.template, roots=ctx.media_roots))
    mask = _choice(ctx, "mask", MASKS, "none")
    how = _choice(ctx, "fit", FITS, "cover")
    if mask == "circle" and how == "contain":
        raise LayoutError(
            f"{_where(ctx)}: a circle mask needs 'fit: cover'. 'contain' letterboxes "
            f"the picture down to the source's own aspect, and the mask drawn on that "
            f"oblong is an oval, not a circle — crop it with 'crop: 1:1' instead"
        )
    box = (
        square(ctx.body_rect, align=ctx.align, anchor=ctx.anchor)
        if mask == "circle"
        else ctx.body_rect
    )
    crop = _crop(ctx)
    fit = fit_image(
        source_aspect=aspect(path),
        box=box,
        fit=how,
        crop=crop,
        align=ctx.align,
        anchor=ctx.anchor,
        focus=_focus(ctx, cuts=how == "cover" or crop is not None),
    )
    radius = _radius(ctx)
    picture = place_picture(ctx.slide, str(path), fit, mask=mask, radius=radius)
    describe(picture, alt=alt, decorative=decorative)
    ctx.manifest.record(picture, rendered="picture")
    shapes: list[RevealItem] = [(picture.shape_id, "figure")]
    spec = _asked(ctx) if ctx.body.get("over") is not None else None
    plain = _set_plain(ctx, spec, mask)
    lines = over_lines(ctx, where=_where(ctx), plain=plain)
    frame = _text_rect(ctx, fit, lines) if lines else None
    words = None
    if frame:
        rounding = {"none": 0.0, "rounded": radius, "circle": _MAX_RADIUS}[mask]
        words = _lettering(
            ctx,
            spec,
            path=path,
            fit=fit,
            lines=lines,
            frame=frame,
            band=plain or (spec is not None and spec.auto),
            outline=Outline(fit.window, rounding) if rounding else None,
            beneath=partial(beneath, ctx, picture),
        )
    scrim = words.sheet if words else _scrim(ctx, path=path, fit=fit)
    # With its scrim, so chrome laid over the picture measures what it really shows.
    ctx.painted.append((fit.dest, Backdrop(path, fit, ctx.pair.bg, scrim)))
    if scrim is not None:
        painted = paint_scrim(ctx.slide, fit.dest, scrim)
        if painted is not None:
            shapes.append((painted.shape_id, "surface"))
            ctx.manifest.record(painted)
    if frame and words:
        written = _write(ctx, lines, frame, words)
        if spec is not None and spec.glow and words.glow is None:
            note_glow_unneeded(written)
        shapes.append((written.shape_id, "text"))
    return BodyResult(groups=[shapes], height=fit.dest.height)


def _where(ctx: SlideCtx) -> str:
    return f"slide {ctx.spec.index} (component 'image')"


def _choice(ctx: SlideCtx, key: str, options: tuple[str, ...], default: str) -> str:
    value = str(ctx.body.get(key, default))
    if value not in options:
        raise LayoutError(
            f"{_where(ctx)}: {key} must be one of {', '.join(options)}, got {value!r}"
        )
    return value


def _crop(ctx: SlideCtx) -> float | None:
    raw = ctx.body.get("crop")
    return None if raw is None else parse_aspect(raw, where=_where(ctx))


def _focus(ctx: SlideCtx, *, cuts: bool) -> tuple[float, float]:
    """The point of the picture a cut keeps nearest its middle."""
    raw = ctx.body.get("focus")
    if raw is None:
        return CENTRE
    if not cuts:
        raise LayoutError(
            f"{_where(ctx)}: 'focus' says which part of the picture a cut keeps, and "
            f"'fit: contain' with no 'crop' cuts nothing"
        )
    if isinstance(raw, list) and len(raw) == 2 and all(_is_fraction(v) for v in raw):
        return float(raw[0]), float(raw[1])
    raise LayoutError(
        f"{_where(ctx)}: 'focus' is a point of the picture as two numbers from 0 to 1, across "
        f"then down from its top left, as '[0.5, 0.3]'; got {raw!r}"
    )


def _toned(ctx: SlideCtx, path: Path) -> Path:
    """The picture's file, or the copy of it ``tone:`` asks for."""
    raw = ctx.body.get("tone")
    if raw is None:
        return path
    shape = "two colour roles, '[dark, light]', or a mapping of dark, light and a filter"
    if isinstance(raw, list) and len(raw) == 2:
        raw = {"dark": raw[0], "light": raw[1]}
    if not isinstance(raw, dict):
        raise LayoutError(f"{_where(ctx)}: 'tone' is {shape}; got {raw!r}")
    refuse_unknown(
        raw,
        _TONE_KEYS,
        error=LayoutError,
        where=_where(ctx),
        lead="'tone' has no key",
        label="known keys",
    )
    if not all(isinstance(raw.get(key), str) for key in ("dark", "light")):
        raise LayoutError(f"{_where(ctx)}: 'tone' is {shape}; got {ctx.body['tone']!r}")
    channel = raw.get("filter")
    if channel is not None and channel not in CHANNELS:
        raise LayoutError(
            f"{_where(ctx)}: a tone's 'filter' is one of {', '.join(CHANNELS)}, got {channel!r}"
        )
    role = ctx.theme.palette.role
    return toned(path, dark=role(raw["dark"]), light=role(raw["light"]), channel=channel)


def _is_fraction(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def _number(ctx: SlideCtx, key: str, default: float) -> float:
    raw = ctx.body.get(key, default)
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise LayoutError(f"{_where(ctx)}: {key!r} must be a number, got {raw!r}") from None


def _radius(ctx: SlideCtx) -> float:
    value = _number(ctx, "radius", 0.08)
    if not 0.0 <= value <= _MAX_RADIUS:
        raise LayoutError(
            f"{_where(ctx)}: 'radius' is a fraction of the picture's short side, "
            f"0..{_MAX_RADIUS} ({_MAX_RADIUS} is a circle); got {value}"
        )
    return value


def _text_rect(ctx: SlideCtx, fit, lines: tuple[OverLine, ...]) -> Rect:
    """Where the ``over`` lines go: inset inside the picture, stacked to the anchor."""
    share = _number(ctx, "inset", _INSET_DEFAULT)
    inset = ctx.theme.scale.x(share)
    dest = fit.dest
    if dest.width - 2 * inset <= 0:
        raise LayoutError(
            f"{_where(ctx)}: an inset of {share} leaves the text no width inside a picture "
            f"{dest.width:.2f}in wide"
        )
    rect = stack_rect(ctx, dest, lines, inset=inset)
    if not lines[0].plain and rect.height > dest.height + _FIT_SLACK_IN:
        wanted, room = inches_apart(rect.height, dest.height)
        raise LayoutError(
            f"{_where(ctx)}: the 'over' lines need {wanted} and the picture is {room} tall — "
            f"cut words, name a smaller 'rung', or give the picture more height"
        )
    return rect


def _scrim(ctx: SlideCtx, *, path: Path, fit: ImageFit) -> Scrim | None:
    """The scrim over a picture that carries no lines, solved against all of it."""
    declared = boolean(ctx.body.get("scrim"))
    if declared is None or declared is False:
        return None
    spec = scrim_spec(declared, default_pair=_OVER_PAIRS[0], where=_where(ctx))
    refuse_glow(spec, where=_where(ctx))
    return resolve(
        spec,
        palette=ctx.theme.palette,
        sampled=cells(path, fit.window_under(fit.dest) or fit.window, base=ctx.pair.bg),
        required=AA_NORMAL,
        fraction=gradient_fraction(spec.gradient, band_top=0.0, band_bottom=1.0),
        where=_where(ctx),
    )


def _asked(ctx: SlideCtx) -> ScrimSpec | None:
    """What ``scrim:`` asks for under ``over`` lines, or None where it is off."""
    declared = boolean(ctx.body.get("scrim", True))
    if declared is None or declared is False:
        return None
    return scrim_spec(declared, default_pair=_OVER_PAIRS[0], where=_where(ctx))


def _set_plain(ctx: SlideCtx, spec: ScrimSpec | None, mask: str) -> bool:
    """Whether the ``over`` lines are set plain: unless they glow, or ``lettering`` asks for
    display type."""
    asked = _choice(ctx, "lettering", _LETTERINGS, "plain")
    if spec is not None and spec.glow:
        if ctx.body.get("lettering") == "plain":
            raise LayoutError(
                f"{_where(ctx)}: 'glow: true' sets its lines in display lettering; drop "
                f"'lettering: plain' to keep the glow, or drop 'glow' for plain lines on a sheet"
            )
        return False
    if asked == "plain" or ctx.body.get("over") is None:
        return True
    if mask != "none":
        raise LayoutError(
            f"{_where(ctx)}: 'lettering: display' is not set on a picture with a 'mask:'; write "
            f"'scrim: {{glow: true}}' for display lettering there, or drop 'lettering' for plain "
            f"lines"
        )
    if spec is not None and spec.gradient != "none":
        raise LayoutError(
            f"{_where(ctx)}: 'lettering: display' is not set under a 'gradient:'; drop 'gradient' "
            f"for an even sheet, or drop 'lettering' for plain lines under the fade"
        )
    return False


def _lettering(
    ctx: SlideCtx,
    spec: ScrimSpec | None,
    *,
    path: Path,
    fit: ImageFit,
    lines: tuple[OverLine, ...],
    frame: Rect,
    band: bool,
    outline: Outline | None,
    beneath: Callable[[Rect, tuple[int, int]], Image.Image],
) -> Lettering:
    """How the ``over`` lines are made to read: on a sheet, by a glow where ``scrim`` asks for
    one, or by nothing where it is off. Read under the whole ``band`` they stand in, at the
    smallest line's ratio, or under each row of words at its own."""
    palette = ctx.theme.palette
    if band:
        whole = Row(frame, required_ratio(min(line.size for line in lines)))
        ground = Ground.under(
            [whole], path=path, fit=fit, beneath=lambda _, size: sheet(size, ctx.pair.bg)
        )
        words = (
            ground.bare(ctx.pair.fg)
            if spec is None
            else ground.sheeted(spec, palette=palette, where=_where(ctx))
        )
        # A deep `inset:` sets the words past the picture, where no sheet reaches them.
        return words if fit.window_under(frame) else replace(words, bg=ctx.pair.bg)
    rows = rows_of(ctx, lines, frame)
    ground = Ground.under(rows, path=path, fit=fit, outline=outline, beneath=beneath)
    if spec is None:
        return ground.bare(ctx.pair.fg)
    if not spec.glow:
        return ground.sheeted(spec, palette=palette, where=_where(ctx))
    declared = ctx.body["scrim"]
    if isinstance(declared, dict) and "pair" in declared:
        return ground.glowing([palette.pair(spec.pair)])
    beside = Ground.beside(
        rows,
        path=path,
        fit=fit,
        slide=Rect(0.0, 0.0, ctx.grid.slide_w, ctx.grid.slide_h),
        outline=outline,
        beneath=beneath,
    )
    pairs = [palette.pair(name) for name in _OVER_PAIRS]
    return ground.glowing(pairs, beside=beside)


def _write(ctx: SlideCtx, lines: tuple[OverLine, ...], rect: Rect, words: Lettering):
    """Write the ``over`` lines, recording the colour each is measurably sitting on."""
    tf = textbox(ctx.slide, rect.left, rect.top, rect.width, rect.height, anchor=ANCHOR[ctx.anchor])
    marked = Emphasis()  # a picture is more than one colour, so marked words keep the ink
    smallest = min(line.size for line in lines)
    for i, line in enumerate(lines):
        written = para(
            tf,
            line.text,
            line.size,
            ctx.rgb(words.ink),
            bold=line.style.bold,
            italic=line.style.italic,
            align=ALIGN[line.align],
            first=(i == 0),
            space_after=line.gap_pt,
            font=line.face,
            emphasis=marked,
        )
        if line.tight:
            written.line_spacing = Centipoints(round(line.size * line.advance * 100))
        if words.glow is not None:
            glow(written, words.glow, radius_pt=smallest * _GLOW_RADIUS, opacity=GLOW_OPACITY)
        if not line.plain:
            break_lines(written)
    plain = lines[0].plain
    # One frame, one record, so read-back finds the frame under one name. The smallest size
    # is the one `contrast` holds the recorded colour to.
    ctx.manifest.record(
        tf._parent,
        lines=[line.text for line in lines],
        font_pt=smallest,
        line_pt=[line.size for line in lines],
        space_after_pt=None if plain else [line.gap_pt for line in lines],
        line_advance=None if plain else [line.advance for line in lines],
        fg=words.ink,
        bg=words.bg,
        glow=words.glow,
        emphasis=marked,
    )
    return tf._parent
