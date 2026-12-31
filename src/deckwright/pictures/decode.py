"""Bytes from a library, read as a picture and as nothing else."""

from __future__ import annotations

import io

from PIL import Image, ImageOps

_FORMATS = ("JPEG", "PNG", "WEBP", "GIF", "TIFF")


def decoded(data: bytes) -> Image.Image | None:
    """The picture in ``data`` the way up it is shown, or None where there is none to read."""
    try:
        with Image.open(io.BytesIO(data), formats=_FORMATS) as opened:
            picture = ImageOps.exif_transpose(opened)
    except MemoryError:
        raise
    except Exception:  # damaged bytes raise nearly anything in Pillow, KeyError and TypeError too
        return None
    picture.info.pop("comment", None)  # Pillow writes it into any JPEG saved from this
    return picture


def is_clear(picture: Image.Image) -> bool:
    """Whether any of ``picture`` can be seen through."""
    if not picture.has_transparency_data:
        return False
    return picture.convert("RGBA").getchannel("A").histogram()[255] < picture.width * picture.height
