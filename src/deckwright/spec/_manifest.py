"""What the manifest beside a deck says that the file cannot."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

from deckwright.errors import SpecError
from deckwright.spec._recover import Box
from deckwright.spec._snapshot import Kept, kept_placements
from deckwright.spec.matching import drawn, matched_slides, recorded
from deckwright.spec.resaved import (
    name_titles_by_size,
    restore_movie_names,
    restore_title_names,
)
from deckwright.utils.provenance import find_manifest, read_manifest

_T = TypeVar("_T")


@dataclass(frozen=True)
class Built:
    """What the manifest beside a deck says that the file cannot: each placement's rectangle,
    each slide's section, and the theme it was built with. Keyed by where each slide now sits
    in the deck, from 1."""

    boxes: dict[int, dict[str, Box]] = field(default_factory=dict)
    sections: dict[int, str] = field(default_factory=dict)
    presets: dict[int, str] = field(default_factory=dict)  # each slide's `chrome:` preset
    bleeds: dict[int, frozenset[str]] = field(default_factory=dict)  # origins that bleed
    theme: str | None = None
    kept: dict[int, dict[str, Kept]] = field(default_factory=dict)  # by slide, then origin


def from_manifest(deck: Path, prs) -> Built:
    """``Built`` from the manifest that describes ``deck``, found beside it or by its build
    id; a copy with no manifest is read from its shapes alone. Either way a title LibreOffice
    renamed is named in ``prs`` afterwards, where the deck says what it is, and with a manifest
    so is a movie it left without a name."""
    identifier = str(prs.core_properties.identifier or "")
    found = find_manifest(deck, identifier)
    data = _read(found) if found is not None else None
    records = (data or {}).get("slides") or []
    restore_title_names(prs, records)
    restore_movie_names(prs, records)
    deck_slides = [drawn(slide) for slide in prs.slides]  # before a size names a title
    name_titles_by_size(prs)
    if found is None or data is None:
        return Built()
    try:
        width, height = float(data["canvas"]["w"]), float(data["canvas"]["h"])
        if not (0 < width < math.inf and 0 < height < math.inf):
            return Built()
        slides = data.get("slides") or []
        boxes = {
            slide["index"]: {
                str(p["origin"]): (
                    p["box"]["x"] / width,
                    p["box"]["y"] / height,
                    p["box"]["w"] / width,
                    p["box"]["h"] / height,
                )
                for p in slide.get("placements") or []
            }
            for slide in slides
        }
        sections = {s["index"]: str(s["section"]) for s in slides if s.get("section")}
        presets = {s["index"]: str(s["chrome"]) for s in slides if s.get("chrome")}
        bleeds = {
            s["index"]: frozenset(
                str(p["origin"]) for p in s.get("placements") or [] if p.get("bleed")
            )
            for s in slides
        }
    except (ValueError, KeyError, TypeError, OverflowError):
        return Built()
    matched = matched_slides(deck_slides, {s["index"]: recorded(s.get("shapes")) for s in slides})
    return Built(
        boxes=_moved(boxes, matched),
        sections=_moved(sections, matched),
        presets=_moved(presets, matched),
        bleeds=_moved(bleeds, matched),
        theme=str(data["theme"]) if data.get("theme") else None,
        kept=kept_placements(found, data, identifier, matched),
    )


def _read(path: Path) -> dict[str, Any] | None:
    try:
        return read_manifest(path, records=False)
    except SpecError:
        return None


def _moved(by_index: dict[int, _T], matched: dict[int, int]) -> dict[int, _T]:
    return {position: by_index[index] for position, index in matched.items() if index in by_index}
