"""What a movie file has to be to go in a deck, how long it runs, and the id its manifest record
carries."""

from __future__ import annotations

import hashlib
import math
import struct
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


def clip_ms(blob: bytes) -> int | None:
    """The clip's length in whole milliseconds, from its movie header, or None where it states
    none. A header of all ones is how the format says the length is not known."""
    header = _box(_box(blob, b"moov"), b"mvhd")
    fields, at = (">IQ", 20) if header[:1] == b"\x01" else (">II", 12)
    if len(header) < at + struct.calcsize(fields):
        return None
    scale, length = struct.unpack_from(fields, header, at)
    if not scale or length == (0xFFFFFFFF if at == 12 else 0xFFFFFFFFFFFFFFFF):
        return None
    return length * 1000 // scale or None


def _box(data: bytes, kind: bytes) -> bytes:
    """What the first box of ``kind`` in ``data`` holds; empty where there is none, or the data
    ends before the box does."""
    at = 0
    while at + 8 <= len(data):
        size, found = struct.unpack_from(">I4s", data, at)
        head = 8
        if size == 1 and at + 16 <= len(data):
            (size,), head = struct.unpack_from(">Q", data, at + 8), 16
        elif size == 0:
            size = len(data) - at
        if size < head:
            break
        if found == kind:
            return data[at + head : at + size] if at + size <= len(data) else b""
        at += size
    return b""
