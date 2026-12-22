"""What a movie file has to be to go in a deck, and the id its manifest record carries."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from pw_foundation.utils.env import resolve_int

CLIP_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime"}
_MAX_VIDEO_MB_DEFAULT = 50
_MAX_VIDEO_MB_ENV = "DECKWRIGHT_MAX_VIDEO_MB"
_MB = 1_000_000


def max_video_mb() -> int:
    """The largest clip a deck takes, in MB."""
    n: int = resolve_int(None, _MAX_VIDEO_MB_ENV, default=_MAX_VIDEO_MB_DEFAULT)
    return n if n > 0 else _MAX_VIDEO_MB_DEFAULT


def clip_type(name: str) -> str | None:
    """The MIME type of a clip called ``name``, by its last suffix, or None for another file."""
    return CLIP_TYPES.get(Path(name).suffix.lower())


def clip_problem(name: str, size: int) -> str | None:
    """Why the ``video`` component refuses a clip called ``name`` of ``size`` bytes, if it does."""
    if clip_type(name) is None:
        return f"{name!r} is not a {' or '.join(CLIP_TYPES)} file"
    if size == 0:
        return f"{name!r} is empty"
    ceiling = max_video_mb()
    if size > ceiling * _MB:
        shown = math.ceil(size * 10 / _MB) / 10
        return (
            f"{name!r} is {shown:g} MB, over the {ceiling} MB a clip may be "
            f"({_MAX_VIDEO_MB_ENV} sets it)"
        )
    return None


def clip_hash(blob: bytes) -> str:
    """The clip's short content id, in the convention of the manifest's other digests."""
    return hashlib.sha256(blob).hexdigest()[:16]
