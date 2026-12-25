"""Body-component registration.

A component returns a :class:`BodyResult`: one reveal group per revealable unit — shape
ids, or tuples adding a motion role and a paragraph (see ``RevealItem``) — plus the
vertical extent it consumed. A component that does not report height may return a bare group list.

One registered with a ``measure`` also says how deep it needs to be before it is drawn.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from pw_foundation.log import get_logger

from deckwright.errors import LayoutError

logger = get_logger(__name__)

# An id, an id with its motion role, or that and the paragraph of the shape it reveals.
RevealItem = int | tuple[int, str] | tuple[int, str, int]


def shape_id(item: RevealItem) -> int:
    """The shape id in a reveal item, whether or not it carries an entrance kind."""
    return item[0] if isinstance(item, tuple) else item


Component = Callable[..., "BodyResult | list[list[RevealItem]]"]


@dataclass(frozen=True)
class BodyResult:
    """What a component tells its layout: how to reveal it, and how tall it came out."""

    groups: list[list[RevealItem]] = field(default_factory=list)
    height: float | None = None


def as_body_result(value: BodyResult | list[list[RevealItem]] | None) -> BodyResult:
    """Accept a bare group list from a component that does not report its height."""
    if isinstance(value, BodyResult):
        return value
    return BodyResult(groups=list(value or []))


@dataclass(frozen=True)
class Measured:
    """What a component takes at its rect's width: its depth in inches and, for a table, its
    first row's cells as (words, left, width)."""

    depth: float
    columns: tuple[tuple[str, float, float], ...] = ()


# Given the context a component is drawn with, its rect all the room there is. It draws nothing,
# and refuses a mistyped field as the component does; a depth over the rect's is the caller's.
Measure = Callable[..., Measured]

_REGISTRY: dict[str, Component] = {}
_MEASURES: dict[str, Measure] = {}


def component(name: str, measure: Measure | None = None) -> Callable[[Component], Component]:
    """Register the decorated function as the body component called ``name``."""

    def decorate(fn: Component) -> Component:
        if name in _REGISTRY:
            raise LayoutError(f"body component {name!r} is already registered")
        _REGISTRY[name] = fn
        if measure is not None:
            _MEASURES[name] = measure
        return fn

    return decorate


def measure_of(name: str) -> Measure | None:
    """How ``name`` says its depth, or None for one that takes whatever room it is given."""
    return _MEASURES.get(name)


def get_component(name: str) -> Component:
    """Look up a body component by name."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise LayoutError(
            f"unknown body component {name!r}; available: {', '.join(registered_components())}"
        ) from None


def registered_components() -> tuple[str, ...]:
    """Every registered component name, sorted."""
    return tuple(sorted(_REGISTRY))
