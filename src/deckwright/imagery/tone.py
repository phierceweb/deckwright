"""Lay a picture's greys between two colours, in a copy of its file."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps
from pw_foundation.log import get_logger
from pw_foundation.utils.hashing import content_hash
from pw_foundation.utils.io import atomic_write_bytes

from deckwright.errors import LayoutError
from deckwright.imagery.sample import load
from deckwright.theme.media import cache_dir

logger = get_logger(__name__)

CHANNELS = ("red", "green", "blue")

_CLIP = 1  # percent of the pixels at each end that become a flat dark or light
_QUALITY = 90
_JPEGS = ("JPEG", "MPO")  # a phone's photograph is a JPEG with a second one after it


def toned(source: Path, *, dark: str, light: str, channel: str | None = None) -> Path:
    """A copy of ``source`` in the greys between ``dark`` and ``light``, both hex, made once.

    The greys are the picture's lightness, or its ``channel`` alone. A JPEG stays one; any
    other format becomes a PNG that keeps its transparency.

    Raises:
        LayoutError: ``source`` cannot be read, or it moves.
    """
    picture = load(source)
    with Image.open(source) as opened:
        jpeg = opened.format in _JPEGS
        if not jpeg and getattr(opened, "is_animated", False):
            raise LayoutError(f"{source.name} moves, and a toned copy of it would hold one frame")
    key = content_hash([content_hash(source.read_bytes()), dark, light, channel, _CLIP, _QUALITY])
    copy = cache_dir("toned") / f"{key[:20]}.{'jpg' if jpeg else 'png'}"
    if copy.is_file():
        return copy
    alpha = picture.getchannel("A")
    clear = alpha.histogram()[255] < alpha.width * alpha.height
    grey = picture.getchannel("RGB"[CHANNELS.index(channel)]) if channel else picture.convert("L")
    grey = ImageOps.autocontrast(grey, cutoff=_CLIP, mask=alpha if clear else None)
    laid = ImageOps.colorize(grey, black=f"#{dark}", white=f"#{light}")
    if clear:
        laid.putalpha(alpha)
    out = io.BytesIO()
    laid.save(out, **({"format": "JPEG", "quality": _QUALITY} if jpeg else {"format": "PNG"}))
    copy.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(copy, out.getvalue())
    logger.info("picture_toned", source=source.name, copy=copy.name)
    return copy
