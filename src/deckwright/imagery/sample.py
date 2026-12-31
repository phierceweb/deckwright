"""Read an image's actual pixels, and solve the scrim that makes text on them legible.

The alpha chosen is the smallest at which the *weakest* sampled cell clears WCAG AA, so
the ratio recorded in the build manifest is a measurement, not an intention.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import cast

from PIL import Image, ImageDraw

from deckwright.errors import LayoutError
from deckwright.utils.color import contrast_ratio, normalize_hex

Cell = tuple[int, int, int]

# Long-edge cell count for the averaged window — roughly glyph-stroke scale: finer and
# one antialiased pixel decides the scrim, coarser and a small highlight averages away.
CELLS = 64
# Fraction of cells allowed to be worse than the solved ratio. Zero would let one
# stray specular pixel black out a whole slide.
TOLERANCE = 0.02
_ALPHA_STEP = 0.05
# Pixels a side below which a piece of the source is drawn larger before a mask cuts it.
_FEW = 16


@dataclass(frozen=True)
class Outline:
    """The rounded rectangle a mask leaves of a source: its ``window``, in source fractions, and
    its corners' ``radius``, a fraction of the window's short side (0.5 on a square is a circle)."""

    window: tuple[float, float, float, float]
    radius: float

    def cut(
        self, patch: Image.Image, at: tuple[float, float], of: tuple[float, float]
    ) -> Image.Image:
        """``patch``, taken ``at`` that pixel of a source ``of`` that size, clear outside this."""
        x0, y0, x1, y1 = (
            self.window[i] * of[i % 2] - at[i % 2] - (1 if i > 1 else 0) for i in range(4)
        )
        kept = Image.new("L", patch.size, 0)
        radius = self.radius * min(x1 - x0 + 1, y1 - y0 + 1)
        ImageDraw.Draw(kept).rounded_rectangle((x0, y0, x1, y1), radius, fill=255)
        clear = Image.new("RGBA", patch.size, (0, 0, 0, 0))
        return Image.composite(patch, clear, kept)


@lru_cache(maxsize=32)
def _source(path: str, stamp: tuple[int, float]) -> Image.Image:
    """The decoded image, cached on path plus size and mtime so an edit invalidates it."""
    del stamp
    try:
        return Image.open(path).convert("RGBA")
    except (OSError, ValueError) as e:
        raise LayoutError(f"cannot read image {path}: {e}") from e


def load(path: str | Path) -> Image.Image:
    """Decode an image, reusing the decode across the slides that share it."""
    p = Path(path)
    try:
        stat = p.stat()
    except OSError as e:
        raise LayoutError(f"cannot read image {p}: {e}") from e
    return _source(str(p), (stat.st_size, stat.st_mtime))


def aspect(path: str | Path) -> float:
    """Width ÷ height of the source, in pixels."""
    image = load(path)
    return image.width / image.height


def cells(
    path: str | Path,
    window: tuple[float, float, float, float],
    *,
    base: str | Callable[[tuple[int, int]], Image.Image],
    outline: Outline | None = None,
) -> tuple[Cell, ...]:
    """Average the source's ``window`` down to a grid of opaque colours.

    ``window`` is ``(x0, y0, x1, y1)`` in source fractions. Transparent pixels, and those a
    mask's ``outline`` cuts away, are composited onto ``base`` first, a colour or what draws the
    ground at a size, because that is what the renderer will show there.
    """
    patch = _patch(path, window, outline)
    if patch.getchannel("A").getextrema() != (255, 255):
        flat = sheet(patch.size, base) if isinstance(base, str) else base(patch.size)
        flat.alpha_composite(patch)
        patch = flat
    return _grid(patch)


def beyond(
    path: str | Path,
    window: tuple[float, float, float, float],
    *,
    base: Callable[[tuple[int, int]], Image.Image],
    outline: Outline | None = None,
) -> tuple[Cell, ...]:
    """The colours of ``base`` in ``window`` where the picture does not show: where it is clear,
    or a mask's ``outline`` cuts it away. Empty where it covers the whole window."""
    patch = _patch(path, window, outline)
    clear = patch.getchannel("A").point([255] + [0] * 255)
    if clear.getbbox() is None:
        return ()
    ground, off = _grid(base(patch.size)), _grid(clear)
    return tuple(cell for cell, (share, _, _) in zip(ground, off, strict=True) if share)


def _patch(
    path: str | Path, window: tuple[float, float, float, float], outline: Outline | None
) -> Image.Image:
    """The source's pixels in ``window``, clear where ``outline`` cuts them away."""
    image = load(path)
    x0, y0, x1, y1 = window
    left = max(0, min(image.width - 1, int(round(x0 * image.width))))
    top = max(0, min(image.height - 1, int(round(y0 * image.height))))
    right = max(left + 1, min(image.width, int(round(x1 * image.width))))
    bottom = max(top + 1, min(image.height, int(round(y1 * image.height))))
    patch = image.crop((left, top, right, bottom))
    if outline is not None or patch.getchannel("A").getextrema() != (255, 255):
        if min(patch.size) < _FEW:
            wide, high = (x1 - x0) * image.width, (y1 - y0) * image.height
            by = CELLS / min(wide, high)
            return piece(image, window, (round(wide * by), round(high * by)), outline=outline)
        if outline is not None:
            return outline.cut(patch, (left, top), image.size)
    return patch


def _grid(patch: Image.Image) -> tuple[Cell, ...]:
    scale = CELLS / max(patch.size)
    if scale < 1.0:
        size = (max(1, int(patch.width * scale)), max(1, int(patch.height * scale)))
        patch = patch.resize(size, Image.Resampling.BOX)
    return cast(
        "tuple[tuple[int, int, int], ...]",
        tuple(patch.convert("RGB").get_flattened_data()),
    )


def piece(
    image: Image.Image,
    window: tuple[float, float, float, float],
    size: tuple[int, int],
    *,
    outline: Outline | None = None,
) -> Image.Image:
    """``window`` of ``image``, in source fractions, drawn ``size`` pixels large."""
    box = [min(v * image.size[i % 2], image.size[i % 2]) for i, v in enumerate(window)]
    patch = image.resize(size, Image.Resampling.BOX, box=(box[0], box[1], box[2], box[3]))
    if outline is None:
        return patch
    x0, y0, x1, y1 = window
    whole = (size[0] / (x1 - x0), size[1] / (y1 - y0))
    return outline.cut(patch, (x0 * whole[0], y0 * whole[1]), whole)


def shades(path: str | Path, window: tuple[float, float, float, float], *, base: str) -> set[str]:
    """Every colour :func:`cells` finds in ``window``, as hex."""
    return {_hex(cell) for cell in set(cells(path, window, base=base))}


def weakest(sampled: tuple[Cell, ...], *, ink: str, tolerance: float = TOLERANCE) -> str:
    """The sampled colour at the ``tolerance`` percentile of contrast against ``ink``."""
    if not sampled:
        raise LayoutError("no pixels were sampled, so no background can be reported")
    ranked = sorted(sampled, key=lambda cell: contrast_ratio(_hex(cell), ink))
    index = min(int(tolerance * (len(ranked) - 1)), len(ranked) - 1)
    return _hex(ranked[index])


def composite(colour: str, scrim: str, alpha: float) -> str:
    """``scrim`` laid over ``colour`` at ``alpha``, the way a renderer blends it."""
    if not 0.0 <= alpha <= 1.0:
        raise LayoutError(f"scrim opacity is a fraction 0..1, got {alpha}")
    under, over = _rgb(colour), _rgb(scrim)
    return "".join(
        f"{round(o * alpha + u * (1 - alpha)):02X}" for u, o in zip(under, over, strict=True)
    )


def effective_bg(
    sampled: tuple[Cell, ...],
    *,
    ink: str,
    scrim: str | None,
    alpha: float,
    tolerance: float = TOLERANCE,
) -> str:
    """The colour behind ``ink`` once the scrim is on: the weakest cell, composited."""
    weak = weakest(sampled, ink=ink, tolerance=tolerance)
    if scrim is None or alpha <= 0:
        return weak
    return composite(weak, scrim, alpha)


def solve_alpha(
    sampled: tuple[Cell, ...],
    *,
    ink: str,
    scrim: str,
    required: float,
    tolerance: float = TOLERANCE,
) -> float:
    """The smallest opacity at which the sampled pixels clear ``required`` under ``ink``.

    Always solvable: at full opacity the scrim *is* its pair's background colour, and
    the palette contrast-checked that pair against its own ink when the theme loaded.
    """
    steps = int(round(1.0 / _ALPHA_STEP))
    for step in range(steps + 1):
        alpha = step / steps
        got = effective_bg(sampled, ink=ink, scrim=scrim, alpha=alpha, tolerance=tolerance)
        if contrast_ratio(ink, got) >= required:
            return alpha
    return 1.0


def sheet(size: tuple[int, int], colour: str) -> Image.Image:
    """``size`` pixels of ``colour``."""
    return Image.new("RGBA", size, _rgb(colour) + (255,))


def _hex(cell: Cell) -> str:
    return "".join(f"{channel:02X}" for channel in cell)


def _rgb(colour: str) -> tuple[int, int, int]:
    value = normalize_hex(colour)
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
