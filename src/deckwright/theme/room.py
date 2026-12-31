"""A theme's type at the sizes a room needs."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import Any, TypeGuard

from deckwright.theme.defaults import REFERENCE_HEIGHT_DEFAULT
from deckwright.theme.model import Theme

# On a slide REFERENCE_HEIGHT_DEFAULT tall, and in proportion on another.
_PT_PER_SCREEN_HEIGHT = 4.0
# A size is cut, not rounded, to a hundredth of a point as it is written: 42.5 can be 42.49.
_WHOLE = 1 + 1e-9
NEAREST, FARTHEST = 3, 12  # the seats a `room:` may name, in screen heights


def is_room(value: Any) -> TypeGuard[float]:
    """Whether ``value`` is a number a deck's ``room:`` takes."""
    return isinstance(value, (int, float)) and NEAREST <= value <= FARTHEST


def for_room(theme: Theme, room: float | None) -> Theme:
    """``theme`` with every rung raised by the one factor that lets ``body`` be read from
    ``room`` screen heights back, or as it is where ``body`` already can be."""
    if room is None:
        return theme
    needed = theme.scale.pt(_PT_PER_SCREEN_HEIGHT * room / REFERENCE_HEIGHT_DEFAULT)
    factor = needed / theme.style("body").size
    if factor <= 1:
        return theme
    raised = factor * _WHOLE
    ramp = {role: replace(style, rung=style.rung * raised) for role, style in theme.ramp.items()}
    identity = hashlib.sha256(f"{theme.hash} at {factor}".encode()).hexdigest()[:16]
    return replace(theme, ramp=ramp, hash=identity)
