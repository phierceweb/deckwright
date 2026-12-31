"""Wikimedia Commons: every word of a search must match."""

from __future__ import annotations

from pathlib import PurePosixPath
from time import sleep
from typing import Any

from deckwright.errors import PictureSourceError
from deckwright.pictures.candidate import Candidate, address, pixels, said
from deckwright.pictures.web import Web

NAME = "Wikimedia Commons"
_API = "https://commons.wikimedia.org/w/api.php"
_ASKED = 30
_PREVIEW_PX, _FILE_PX = 640, 2560
_BUSY_WAITS_S = (2, 5)
_OPEN = {"public domain", "public domain mark", "pd", "pdm", "cc0", "cc0 1.0"}


def search(web: Web, words: str) -> list[Candidate]:
    """The public-domain and CC0 pictures Commons lists for ``words``, in its order.

    It is searched twice, since one search gives one size: a preview's, then a slide's. An
    original can be a hundred megabytes, so ``file`` is the scaled copy Commons itself serves.

    Raises:
        PictureSourceError: Commons could not be reached, or refused the search.
    """
    listed = _pages(web, words, width=_PREVIEW_PX)
    larger = _pages(web, words, width=_FILE_PX) if listed else {}
    found = [_candidate(page, larger.get(key, {})) for key, page in listed.items()]
    return [each for each in found if each.usable and each.licence.lower() in _OPEN]


def _pages(web: Web, words: str, *, width: int) -> dict[str, dict]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{words} filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": _ASKED,
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": width,
    }
    answer, _ = web.json(_API, params)
    for wait in _BUSY_WAITS_S:
        if "too-busy" not in str(_in(answer, "error", "code")):
            break
        sleep(wait)
        answer, _ = web.json(_API, params)
    if "error" in answer:
        why = said(_in(answer, "error", "info")) or "no reason given"
        raise PictureSourceError(f"commons.wikimedia.org refused the search: {why}")
    pages = _in(answer, "query", "pages")
    if not isinstance(pages, dict):
        return {}
    kept = [(key, page) for key, page in pages.items() if isinstance(page, dict)]
    return dict(sorted(kept, key=lambda each: pixels(each[1].get("index"))))


def _candidate(page: dict, larger: dict) -> Candidate:
    info, big = _info(page), _info(larger)
    about = info.get("extmetadata")
    title = PurePosixPath(said(page.get("title")).removeprefix("File:")).stem
    return Candidate(
        source=NAME,
        title=title,
        author=said(_in(about, "Artist", "value")),
        licence=said(_in(about, "LicenseShortName", "value")),
        licence_url=address(_in(about, "LicenseUrl", "value"), schemes=("https", "http")),
        page=address(info.get("descriptionurl"), schemes=("https", "http")),
        width=pixels(info.get("width")),
        height=pixels(info.get("height")),
        file=address(big.get("thumburl")) or address(info.get("url")),
        preview=address(info.get("thumburl")),
    )


def _info(page: dict) -> dict:
    listed = page.get("imageinfo")
    first = listed[0] if isinstance(listed, list) and listed else None
    return first if isinstance(first, dict) else {}


def _in(value: Any, *keys: str) -> Any:
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value
