"""One picture a library lists, with its words cleaned: they are data, never a path or markup."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

LEAST = (1280, 720)
_LONGEST = 160
_READ = 4_000  # of what a library says: the patterns below take the square of it at worst
_TAG = re.compile(r"<[^<>]*>")
_HIDDEN = re.compile(r"<(\w+)[^<>]*display:\s*none[^<>]*>[^<]*</\1>", re.IGNORECASE)


@dataclass(frozen=True)
class Candidate:
    """A picture as its library lists it: ``width`` and ``height`` are what it says, not what
    ``file`` serves."""

    source: str
    title: str
    author: str
    licence: str
    licence_url: str
    page: str
    width: int
    height: int
    file: str
    preview: str

    @property
    def usable(self) -> bool:
        """Whether it fills a slide by its listed size, and has every address it needs."""
        large = self.width >= LEAST[0] and self.height >= LEAST[1]
        return large and bool(self.page and self.file and self.preview)


def said(value: Any) -> str:
    """``value`` as one line of plain text: no tags, no control characters, no great length."""
    if not isinstance(value, str):
        return ""
    text = html.unescape(_TAG.sub(" ", _HIDDEN.sub(" ", value[:_READ])))
    shown = "".join(c if c.isprintable() else " " for c in text)
    return " ".join(shown.split())[:_LONGEST].strip()


def address(value: Any, *, schemes: tuple[str, ...] = ("https",)) -> str:
    """``value`` where it is a web address in one of ``schemes``, else nothing."""
    if not isinstance(value, str) or not value.isprintable() or " " in value:
        return ""
    try:
        parts = urlsplit(value)
        return value if parts.scheme in schemes and parts.hostname else ""
    except ValueError:
        return ""


def pixels(value: Any) -> int:
    """``value`` where it is a count of pixels, else 0."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0
