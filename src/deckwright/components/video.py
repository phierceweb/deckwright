"""A movie embedded in the deck, shown as its poster frame."""

from __future__ import annotations

import io
import shlex
from pathlib import Path

from PIL import Image
from pptx.oxml.ns import qn
from pptx.util import Inches

from deckwright.components._shape import _where, choice, figure_text, flag, known_fields
from deckwright.errors import LayoutError
from deckwright.imagery.backdrop import Backdrop
from deckwright.imagery.fit import fit_image
from deckwright.imagery.sample import aspect
from deckwright.layouts.components import BodyResult, component
from deckwright.layouts.registry import SlideCtx
from deckwright.motion import Playback
from deckwright.theme.media import resolve_media
from deckwright.utils.a11y import describe
from deckwright.utils.clip import clip_hash, clip_ms, clip_problem, clip_type

_FIELDS = ("src", "poster", "alt", "decorative", "play", "loop")
_PLAYS = ("click", "auto")
_POSTER_SUFFIXES = (".png", ".jpg", ".jpeg")
_POSTER_FORMATS = ("PNG", "JPEG")


@component("video")
def video(ctx: SlideCtx) -> BodyResult:
    """Place the clip whole in the placement, at its poster's shape."""
    known_fields(ctx, _FIELDS)
    alt, decorative = figure_text(ctx)
    auto = choice(ctx, "play", _PLAYS, default="click") == "auto"
    loop = flag(ctx, "loop")
    clip = _clip(ctx)
    poster = _poster(ctx, clip)
    fit = fit_image(
        source_aspect=aspect(poster),
        box=ctx.body_rect,
        fit="contain",
        align=ctx.align,
        anchor=ctx.anchor,
    )
    blob = _bytes(ctx, clip)
    length = clip_ms(blob) if auto else None
    if auto and length is None:
        raise LayoutError(
            f"{_where(ctx)}: 'play: auto' needs the clip's length, and {str(ctx.body['src'])!r} "
            f"states none"
        )
    dest = fit.dest
    # As bytes: python-pptx writes a path's file name into the XML unescaped.
    movie = ctx.slide.shapes.add_movie(
        io.BytesIO(blob),
        Inches(dest.left),
        Inches(dest.top),
        Inches(dest.width),
        Inches(dest.height),
        poster_frame_image=str(poster),
        mime_type=clip_type(clip.name),
    )
    # The slide's builds refuse a timing tree that is already there; apply_movies writes it.
    ctx.slide._element.remove(ctx.slide._element.find(qn("p:timing")))
    ctx.movies[movie.shape_id] = Playback(auto_ms=length, loop=loop)
    describe(movie, alt=alt, decorative=decorative)
    ctx.manifest.record(movie, rendered="picture", clip=clip_hash(blob), starts=auto)
    ctx.painted.append((dest, Backdrop(poster, fit, ctx.pair.bg, None)))
    return BodyResult(groups=[[(movie.shape_id, "figure")]], height=dest.height)


def _clip(ctx: SlideCtx) -> Path:
    src = ctx.body.get("src")
    if not src:
        raise LayoutError(f"{_where(ctx)}: 'src' must name a .mp4 or .mov file")
    name = str(src)
    if clip_type(name) is not None:
        if any((root / name).is_dir() for root in ctx.media_roots):
            raise LayoutError(f"{_where(ctx)}: 'src': {name!r} is a directory, not a clip")
        path = _find(ctx, name, what="video src")
        problem = clip_problem(name, path.stat().st_size)
        if problem is None:
            return path
    else:
        problem = clip_problem(name, 0)
    raise LayoutError(f"{_where(ctx)}: 'src': {problem}")


def _bytes(ctx: SlideCtx, clip: Path) -> bytes:
    try:
        return clip.read_bytes()
    except OSError as e:
        raise LayoutError(f"{_where(ctx)}: 'src': cannot read {clip}: {e.strerror}") from e


def _poster(ctx: SlideCtx, clip: Path) -> Path:
    named = ctx.body.get("poster")
    if not named:
        # Beside the spec, never beside the clip: a clip from the template sits in a cache.
        still = (ctx.base or clip.parent) / f"{clip.stem}-poster.png"
        raise LayoutError(
            f"{_where(ctx)}: 'poster' must name the picture the slide shows in the clip's "
            f"place — take a frame from the clip with "
            f"`ffmpeg -i {shlex.quote(str(clip.absolute()))} -frames:v 1 "
            f"{shlex.quote(str(still))}`"
        )
    name = str(named)
    path = _find(ctx, name, what="video poster")
    if not (path.suffix.lower() in _POSTER_SUFFIXES and _decodes(path)):
        raise LayoutError(
            f"{_where(ctx)}: 'poster': {name!r} is not a PNG or JPEG picture — a poster is a "
            f"still frame, saved as .png, .jpg or .jpeg"
        )
    return path


def _find(ctx: SlideCtx, name: str, *, what: str) -> Path:
    return resolve_media(name, template=ctx.theme.template, roots=ctx.media_roots, what=what)


def _decodes(path: Path) -> bool:
    try:
        with Image.open(path, formats=_POSTER_FORMATS) as image:
            image.load()
            return image.format in _POSTER_FORMATS  # a two-picture JPEG opens as an MPO
    except (OSError, ValueError, SyntaxError):
        return False
