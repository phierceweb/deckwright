"""Search both libraries for a few words, and save a sheet of what they list."""

from __future__ import annotations

import io
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import date
from itertools import chain, islice, zip_longest
from pathlib import Path

from PIL import Image

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.log import get_logger
from pw_foundation.utils.hashing import content_hash
from pw_foundation.utils.io import atomic_write_bytes

from deckwright.errors import PictureSourceError, SpecError
from deckwright.paths import from_here
from deckwright.pictures import commons, listing, openverse
from deckwright.pictures.candidate import Candidate
from deckwright.pictures.decode import decoded
from deckwright.pictures.listing import Listing
from deckwright.pictures.sheet import sheet
from deckwright.pictures.web import Web
from deckwright.spec.parse import parse_deck
from deckwright.utils.naming import slug_and_title

logger = get_logger(__name__)

SHEET = "sheet.jpg"
PLACES = 12
_TRIED = 2 * PLACES
_PREVIEW_PX = 640
_FEW = 4
_LONGEST_SLUG = 80
_WRITTEN = (listing.NAME, SHEET, *(f"{n}.jpg" for n in range(1, PLACES + 1)))


@dataclass(frozen=True)
class Found:
    """A search's folder and its list, and the hosts asked for it: none for a saved one."""

    folder: Path
    listing: Listing
    hosts: tuple[str, ...]


def find(
    words: str, *, deck: Path | None = None, to: Path | None = None, again: bool = False
) -> Found:
    """The public-domain and CC0 pictures both libraries list for ``words``, sent as typed.

    The same words for the same place come back from the saved list unless ``again``.

    Raises:
        InvalidInputError: ``words`` is blank, neither or both of ``deck`` and ``to`` are given, or
            the list's folder holds files of its names that no search made.
        SpecError: ``deck`` cannot be read, or names no ``out:``.
        PictureSourceError: neither library answered.
    """
    folder = list_folder(words, deck=deck, to=to)
    made_for = str(deck.resolve()) if deck else None
    kept = None if again else _saved(folder, words)
    if kept is not None:
        if kept.deck != made_for:
            kept = replace(kept, deck=made_for)
            listing.save(kept, folder)
        return Found(folder, kept, ())
    _refuse_files_not_ours(folder)

    web = Web()
    listed, notes, whole = _search(web, words)
    shown, missing = _previews(web, _turn_about(listed))
    if missing:
        notes.append(f"{missing} more left out: the preview could not be fetched")
    fresh = Listing(
        words=words,
        deck=made_for,
        searched=date.today().isoformat(),
        notes=tuple(notes),
        candidates=tuple(candidate for candidate, _ in shown),
    )
    if shown or whole:
        _write(folder, fresh, shown)
    logger.info("pictures_found", folder=str(folder), candidates=len(shown))
    return Found(folder, fresh, tuple(web.hosts))


def list_folder(words: str, *, deck: Path | None, to: Path | None) -> Path:
    """Where the list for ``words`` goes: a folder of its own under ``to`` or the deck's output.

    Raises:
        InvalidInputError: ``words`` is blank, or neither or both of ``deck`` and ``to`` are given.
        SpecError: ``deck`` cannot be read, or names no ``out:``.
    """
    if not words.strip():
        raise InvalidInputError("say what to search for, in a few words")
    if (deck is None) == (to is None):
        raise InvalidInputError(
            "say which deck the pictures are for with --deck, or a folder for them with --to"
        )
    slug = search_slug(words)
    if deck is None:
        return from_here(Path(to or ".") / slug)
    out = parse_deck(deck).out
    if out is None:
        raise SpecError(
            f"{deck.name}: no output path — set 'out:' in the deck config, or pass --to a folder"
        )
    return from_here(Path(out).parent / "pictures" / slug)


def search_slug(words: str) -> str:
    """``words`` as a folder's name, and a picture's; words with nothing to keep get a hash."""
    slug, _ = slug_and_title(words, fallback=f"words-{content_hash(words)[:8]}")
    return slug[:_LONGEST_SLUG].rstrip("-")


def _saved(folder: Path, words: str) -> Listing | None:
    try:
        kept = listing.load(folder)
    except InvalidInputError:
        return None
    whole = not kept.candidates or (folder / SHEET).is_file()
    return kept if kept.words == words and whole else None


def _refuse_files_not_ours(folder: Path) -> None:
    try:
        listing.load(folder)
    except InvalidInputError:
        there = next((folder / name for name in _WRITTEN if (folder / name).exists()), None)
        if there is not None:
            raise InvalidInputError(
                f"{there} is already there, and no list here says a search made it — move "
                f"{folder} away, or give another folder"
            ) from None


def _search(web: Web, words: str) -> tuple[list[list[Candidate]], list[str], bool]:
    """What each library lists, what the reader should know, and whether both answered."""
    listed: list[list[Candidate]] = []
    notes: list[str] = []
    failed: list[PictureSourceError] = []
    try:
        listed.append(commons.search(web, words))
        if len(listed[0]) < _FEW:
            notes.append(
                f"{commons.NAME} listed {len(listed[0])}: it matches every word, so try fewer"
            )
    except PictureSourceError as e:
        failed.append(e)
    if openverse.left_today() == 0:
        notes.append(f"{openverse.NAME} had no searches left for the day: {commons.NAME} alone")
        if failed:
            raise PictureSourceError(f"no pictures: {failed[0]}, and {notes[-1]}") from None
        return listed, notes, False
    try:
        listed.append(openverse.search(web, words))
    except PictureSourceError as e:
        failed.append(e)
    if len(failed) == 2:
        raise PictureSourceError(f"no pictures: {failed[0]}, and {failed[1]}") from None
    return listed, [*notes, *(f"one library failed: {e}" for e in failed)], not failed


def _turn_about(listed: Sequence[Sequence[Candidate]]) -> Iterator[Candidate]:
    return (each for each in chain.from_iterable(zip_longest(*listed)) if each is not None)


def _previews(
    web: Web, turns: Iterator[Candidate]
) -> tuple[list[tuple[Candidate, Image.Image]], int]:
    """The first of ``turns`` whose previews can be shown, and how many could not be."""
    shown: list[tuple[Candidate, Image.Image]] = []
    missing = 0
    for candidate in islice(turns, _TRIED):
        try:
            picture = decoded(web.get(candidate.preview).data)
        except PictureSourceError:
            picture = None
        if picture is None:
            missing += 1
            continue
        flat = picture.convert("RGB")
        flat.thumbnail((_PREVIEW_PX, _PREVIEW_PX))
        shown.append((candidate, flat))
        if len(shown) == PLACES:
            break
    return shown, missing


def _write(folder: Path, fresh: Listing, shown: Sequence[tuple[Candidate, Image.Image]]) -> None:
    """The list last, so a folder cut short holds none rather than another search's."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in _WRITTEN:
        (folder / name).unlink(missing_ok=True)
    for n, (_, picture) in enumerate(shown, 1):
        atomic_write_bytes(folder / f"{n}.jpg", _jpeg(picture))
    if shown:
        atomic_write_bytes(folder / SHEET, _jpeg(sheet(shown)))
    listing.save(fresh, folder)


def _jpeg(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, format="JPEG", quality=88)
    return out.getvalue()
