"""The file's title and counts, and the template's words cleared from beside them."""

from __future__ import annotations

import re
from typing import Any

_APP = "/docProps/app.xml"
_EXTENDED = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
_LIMIT = 255  # characters, the most python-pptx sets a core property to
_NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
_CLEARED = (
    "author",
    "last_modified_by",
    "comments",
    "subject",
    "keywords",
    "category",
    "content_status",
    "version",
)


def describe(prs: Any, *, title: str | None, slides: int, notes: int, hidden: int) -> None:
    """Title the file ``title``, clear the template's other words, and count what it holds.

    Dates, revision and language stay as the template has them.
    """
    core = prs.core_properties
    core.title = "" if title is None else _NOT_XML.sub("", str(title))[:_LIMIT]
    for field in _CLEARED:
        setattr(core, field, "")
    for part in prs.part.package.iter_parts():
        if part.partname == _APP:
            part.blob = _extended(slides=slides, notes=notes, hidden=hidden)


def _extended(*, slides: int, notes: int, hidden: int) -> bytes:
    return (
        "<?xml version='1.0' encoding='UTF-8' standalone='yes'?>\n"
        f'<Properties xmlns="{_EXTENDED}"><Application>deckwright</Application>'
        f"<Slides>{slides}</Slides><Notes>{notes}</Notes><HiddenSlides>{hidden}</HiddenSlides>"
        "</Properties>"
    ).encode()
