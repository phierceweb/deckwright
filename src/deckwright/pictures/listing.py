"""The list one search made, as ``candidates.json`` keeps it for ``take``."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_json

from deckwright.pictures.candidate import Candidate

NAME = "candidates.json"


@dataclass(frozen=True)
class Listing:
    """What was searched for, when, for which deck, and the pictures by their numbers from 1.

    ``notes`` is what the reader should know of the search, such as a library that failed.
    """

    words: str
    deck: str | None
    searched: str
    notes: tuple[str, ...]
    candidates: tuple[Candidate, ...]


def save(listing: Listing, folder: Path) -> None:
    """Write ``listing`` into ``folder``."""
    atomic_write_json(folder / NAME, asdict(listing))


def load(folder: Path) -> Listing:
    """The list in ``folder``.

    Raises:
        InvalidInputError: there is none, or it is not one ``find`` made.
    """
    path = folder / NAME
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        return Listing(
            words=kept["words"],
            deck=kept["deck"],
            searched=kept["searched"],
            notes=tuple(kept["notes"]),
            candidates=tuple(Candidate(**each) for each in kept["candidates"]),
        )
    except (FileNotFoundError, NotADirectoryError):
        raise InvalidInputError(
            f"{folder} holds no list of pictures — make one with 'pictures find'"
        ) from None
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise InvalidInputError(
            f"{path} is not a list 'pictures find' made — move its folder away and search again"
        ) from e
