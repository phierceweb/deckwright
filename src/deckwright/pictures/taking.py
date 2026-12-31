"""Download one listed picture, measure what arrived, and save it with where it came from."""

from __future__ import annotations

import io
import re
from contextlib import suppress
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from PIL import Image

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.hashing import content_hash
from pw_foundation.utils.io import atomic_write_bytes, atomic_write_text

from deckwright.errors import PictureSourceError
from deckwright.paths import from_here
from deckwright.pictures import listing
from deckwright.pictures.candidate import LEAST, Candidate
from deckwright.pictures.decode import decoded, is_clear
from deckwright.pictures.finding import search_slug
from deckwright.pictures.web import Web
from deckwright.utils.links import typed
from deckwright.utils.naming import NO_FOLD

RECORDS = "pictures.yaml"
_WIDEST = 2560
_QUALITY = 90
_SUFFIX = re.compile(r"\.(jpe?g|png)$", re.IGNORECASE)


@dataclass(frozen=True)
class Taken:
    """A picture saved for a deck, and the sizes it had on the way."""

    picture: Path
    records: Path
    candidate: Candidate
    served: tuple[int, int]
    saved: tuple[int, int]

    @property
    def credit(self) -> str:
        """Its author and licence as one line of copy, each a link where there is one."""
        it = self.candidate
        by = it.author or it.title or it.source
        return typed(
            [
                ("Photo: ", None),
                (by, it.page),
                (", ", None),
                (it.licence, it.licence_url or None),
            ]
        )


def take(
    folder: Path,
    number: int,
    *,
    name: str | None = None,
    to: Path | None = None,
    least: tuple[int, int] = LEAST,
) -> Taken:
    """Save picture ``number`` of the list in ``folder`` beside the deck the list is for.

    Raises:
        InvalidInputError: the list or the number is not there, there is nowhere to save it, a
            picture of that name is, or the file served is smaller than ``least``.
        PictureSourceError: the file could not be fetched, or is not a picture.
    """
    kept = listing.load(folder)
    if not 1 <= number <= len(kept.candidates):
        raise InvalidInputError(
            f"{folder} lists {len(kept.candidates)} picture(s), and {number} is not one of them"
        )
    candidate = kept.candidates[number - 1]
    beside = _beside(kept, folder=folder, to=to)
    stem = _stem(name) if name is not None else f"{search_slug(kept.words)}-{number}"
    _refuse_a_name_in_use(beside, stem)
    _records(beside / RECORDS)

    data = Web().get(candidate.file).data
    picture = decoded(data)
    if picture is None:
        host = urlsplit(candidate.file).hostname
        raise PictureSourceError(
            f"{host} sent something that is not a picture for {number}", context={"host": host}
        )
    if picture.width < least[0] or picture.height < least[1]:
        raise InvalidInputError(
            f"picture {number} is listed at {candidate.width} x {candidate.height} and the file "
            f"served is {picture.width} x {picture.height}, under the {least[0]} x {least[1]} "
            f"asked for — take another, or lower --min"
        )

    clear = is_clear(picture)
    copy = _copy(picture, clear=clear)
    encoded = _encoded(copy, clear=clear, icc=_profile(picture))
    # Read again: another take, or an editor, may have saved here during the download.
    _refuse_a_name_in_use(beside, stem)
    records = _records(beside / RECORDS)
    beside.mkdir(parents=True, exist_ok=True)
    path = beside / f"{stem}.{'png' if clear else 'jpg'}"
    atomic_write_bytes(path, encoded)
    record = {
        "page": candidate.page,
        "author": candidate.author,
        "licence": candidate.licence,
        "words": kept.words,
        "served": f"{picture.width}x{picture.height}",
        "taken": date.today(),
        "sha256": content_hash(data),
    }
    atomic_write_text(beside / RECORDS, _joined(beside / RECORDS, records, path.name, record))
    return Taken(path, beside / RECORDS, candidate, picture.size, copy.size)


def _beside(kept: listing.Listing, *, folder: Path, to: Path | None) -> Path:
    if to is not None:
        return to
    if kept.deck is None:
        raise InvalidInputError(
            f"{folder} was not made for a deck, so say where the picture goes with --to"
        )
    spec = Path(kept.deck)
    if not spec.is_file():
        raise InvalidInputError(
            f"the deck this list was made for is gone: {spec} — say where the picture goes "
            f"with --to"
        )
    return from_here(spec.parent)


def _stem(name: str) -> str:
    stem = _SUFFIX.sub("", name.strip())
    if not stem or stem.startswith(".") or re.search(r"[/\\:]", stem) or not stem.isprintable():
        raise InvalidInputError(f"--as is a file's name with no folder in it, got {name!r}")
    return stem


def _refuse_a_name_in_use(beside: Path, stem: str) -> None:
    for there in (beside / f"{stem}.jpg", beside / f"{stem}.png"):
        if there.exists():
            raise InvalidInputError(f"{there} is already there — name this one with --as")


def _records(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        kept = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, UnicodeDecodeError):
        kept = None
    if not isinstance(kept, dict):
        raise InvalidInputError(
            f"{path} is not the record 'pictures take' keeps, so it is left as it is — rename it"
        )
    return kept


def _joined(path: Path, records: dict[str, Any], name: str, record: dict[str, Any]) -> str:
    """The record's text with ``record`` in it, the rest as it stands so that notes in it stay."""
    whole, one = {**records, name: record}, _dumped({name: record})
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        text = _in_place(text, name, one) if name in records else f"{text.rstrip()}\n{one}"
        with suppress(yaml.YAMLError):
            if yaml.safe_load(text) == whole:
                return text.lstrip("\n")
    return _dumped(whole)


def _in_place(text: str, name: str, one: str) -> str:
    """``text`` with ``one`` for the lines of ``name``'s entry, down to its last value's."""
    lines = text.splitlines(keepends=True)
    root = yaml.compose(text, Loader=yaml.SafeLoader)
    for key, last in root.value if root else ():
        if key.value == name:
            while isinstance(last, yaml.CollectionNode) and not last.flow_style:
                last = last.value[-1][1] if isinstance(last, yaml.MappingNode) else last.value[-1]
            end = last.end_mark.line + (last.end_mark.column > 0)
            return "".join([*lines[: key.start_mark.line], one, *lines[end:]])
    return text


def _dumped(records: dict[str, Any]) -> str:
    return yaml.safe_dump(records, sort_keys=False, width=NO_FOLD, allow_unicode=True)


def _copy(picture: Image.Image, *, clear: bool) -> Image.Image:
    copy = picture.convert("RGBA" if clear else "RGB")
    if copy.width <= _WIDEST:
        return copy
    down = max(1, round(copy.height * _WIDEST / copy.width))
    return copy.resize((_WIDEST, down), Image.Resampling.LANCZOS)


def _profile(picture: Image.Image) -> bytes | None:
    """The colours its numbers mean; a picture that was not RGB has none that still holds."""
    kept = picture.info.get("icc_profile") if picture.mode in ("RGB", "RGBA") else None
    return kept if isinstance(kept, bytes) else None  # a damaged TIFF's can be a number or words


def _encoded(copy: Image.Image, *, clear: bool, icc: bytes | None) -> bytes:
    out = io.BytesIO()
    if clear:
        copy.save(out, format="PNG", icc_profile=icc)
    else:
        copy.save(out, format="JPEG", quality=_QUALITY, icc_profile=icc)
    return out.getvalue()
