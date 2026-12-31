"""Find a public-domain picture in two open libraries, and take one with where it came from."""

from deckwright.pictures.finding import Found, find
from deckwright.pictures.openverse import left_today as searches_left
from deckwright.pictures.taking import Taken, take

__all__ = ["Found", "Taken", "find", "searches_left", "take"]
