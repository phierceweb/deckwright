"""Openverse, which searches many libraries and allows a few searches a day without a key."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pw_foundation.utils.io import atomic_write_json

from deckwright.errors import PictureSourceError
from deckwright.pictures.candidate import Candidate, address, pixels, said
from deckwright.pictures.web import Web
from deckwright.theme.media import cache_dir

NAME = "Openverse"
_API = "https://api.openverse.org/v1/images/"
_MOST_A_SEARCH = 20  # what it gives a caller with no key
_LEFT_HEADER = "x-ratelimit-available-anon_search"
_TOO_MANY = 429
_OPEN = {"cc0": "CC0", "pdm": "Public Domain Mark"}


def search(web: Web, words: str) -> list[Candidate]:
    """The public-domain and CC0 pictures Openverse lists for ``words``, in its order.

    Raises:
        PictureSourceError: Openverse could not be reached, or refused the search.
    """
    params = {
        "q": words,
        "license": ",".join(sorted(_OPEN)),
        "size": "large",
        "page_size": _MOST_A_SEARCH,
        "mature": "false",
    }
    try:
        answer, headers = web.json(_API, params)
    except PictureSourceError as e:
        if (e.context or {}).get("status") == _TOO_MANY:
            _keep(0)
        raise
    _keep(_left(headers))
    results = answer.get("results")
    listed = [r for r in results if isinstance(r, dict)] if isinstance(results, list) else []
    found = [_candidate(r) for r in listed if said(r.get("license")).lower() in _OPEN]
    return [each for each in found if each.usable]


def left_today() -> int | None:
    """How many searches Openverse last said were left, or None where that was over a day ago
    or it has not said."""
    try:
        kept = json.loads(_kept_at().read_text(encoding="utf-8"))
        asked, left = datetime.fromisoformat(kept["at"]), kept["left"]
        recent = datetime.now(UTC) - asked < timedelta(days=1)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return left if recent and isinstance(left, int) else None


def _kept_at() -> Path:
    return cache_dir("pictures") / "openverse.json"


def _keep(left: int | None) -> None:
    path = _kept_at()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(path, {"left": left, "at": datetime.now(UTC).isoformat()})


def _left(headers: Mapping[str, str]) -> int | None:
    said_left = headers.get(_LEFT_HEADER, "")
    return int(said_left) if said_left.isdecimal() else None


def _candidate(result: dict) -> Candidate:
    licence = _OPEN[said(result["license"]).lower()]
    return Candidate(
        source=NAME,
        title=said(result.get("title")),
        author=said(result.get("creator")),
        licence=f"{licence} {said(result.get('license_version'))}".strip(),
        licence_url=address(result.get("license_url"), schemes=("https", "http")),
        page=address(result.get("foreign_landing_url"), schemes=("https", "http")),
        width=pixels(result.get("width")),
        height=pixels(result.get("height")),
        file=address(result.get("url")),
        preview=address(result.get("thumbnail")),
    )
