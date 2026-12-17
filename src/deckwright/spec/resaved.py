"""Give a title frame back the name its build wrote, in a deck LibreOffice has saved.

LibreOffice names every title placeholder ``PlaceHolder <n>`` on save and keeps the other
shapes' names, so what is lost is ``s<n>.chrome`` or ``s<n>.chrome.title``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.oxml.ns import qn

from deckwright.spec._chrome import _paragraph_sizes
from deckwright.spec.matching import (
    Drawn,
    drawn,
    morphs,
    numbers,
    placed,
    recorded,
    same,
)
from deckwright.utils.provenance import BUILD_PREFIX

_RENAMED = re.compile(r"^PlaceHolder \d+$")
_INSETS = ("lIns", "tIns", "rIns", "bIns")


@dataclass(frozen=True)
class _Built:
    """A build slide, and the frame its title was written in."""

    name: str
    words: str
    morphs: Drawn
    notes: str
    numbered: bool  # whether a shape besides the title frame carries its number


def restore_title_names(prs, slides: list[dict[str, Any]]) -> None:
    """Rename each title frame LibreOffice renamed, in memory, where ``prs`` carries a build id.

    ``slides`` are the manifest's slide records. The build slide is the one the slide's other
    shapes are numbered for; numbered for several, the one of them built with the title's words;
    for none, one built with those words. A title that leaves in doubt keeps its name.
    """
    titles = [(slide, _renamed(prs, slide)) for slide in prs.slides]
    if not any(title is not None for _, title in titles):
        return
    built = _built(slides)
    deck = [drawn(slide) for slide in prs.slides]
    shown = {number for shapes in deck for number in numbers(shapes)}
    unseen = {n: b for n, b in built.items() if n not in shown}
    taken: set[int] = set()
    for (slide, title), shapes in zip(titles, deck, strict=True):
        if title is None:
            continue
        own = numbers(shapes)
        if len(own) > 1:
            own = {n for n in own & built.keys() if built[n].words == shapes[title.name][1]}
        elif not own:
            own = _by_words(shapes, title.name, notes_of(slide), unseen, taken)
            taken |= own
        number = next(iter(own)) if len(own) == 1 else None
        if number in built and built[number].name not in shapes:
            title.name = built[number].name


def name_titles_by_size(prs) -> None:
    """Name each title still unnamed that fits its words as the build's do, with no insets: a
    frame set in several sizes is the stacked chrome, any other the title alone. Slide 0 is
    no build's."""
    for slide in prs.slides:
        title = _renamed(prs, slide)
        if title is None:
            continue
        body = title.text_frame._txBody.bodyPr
        bare = all(body.get(inset) == "0" for inset in _INSETS)
        if bare and body.find(qn("a:spAutoFit")) is not None:
            stacked = len(set(_paragraph_sizes(title))) > 1
            title.name = "s0.chrome" if stacked else "s0.chrome.title"


def _renamed(prs, slide) -> Any | None:
    """The slide's title placeholder, where LibreOffice renamed it in a deck of ours."""
    if not str(prs.core_properties.identifier or "").startswith(BUILD_PREFIX):
        return None
    names = (str(e.get("name", "")) for e in slide.shapes._spTree.iter(qn("p:cNvPr")))
    if not any(map(_RENAMED.match, names)):
        return None
    marked = (shape for shape, _ in placed(slide) if shape.is_placeholder)
    title = next((s for s in marked if s.placeholder_format.type == PP_PLACEHOLDER.TITLE), None)
    return title if title is not None and _RENAMED.match(title.name) else None


def _by_words(
    shapes: Drawn, title: str, notes: str, built: dict[int, _Built], taken: set[int]
) -> set[int]:
    """The build slide whose title held this one's words; of several, the likest."""
    ours = morphs(shapes)
    found = {
        n: (not b.numbered, same(ours, b.morphs), b.notes == notes, n not in taken)
        for n, b in built.items()
        if b.words == shapes[title][1]
    }
    return {max(found, key=lambda n: found[n])} if found else set()


def notes_of(slide) -> str:
    frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
    return " ".join(frame.text.split()) if frame is not None else ""


def _built(slides: list[dict[str, Any]]) -> dict[int, _Built]:
    """Each build slide that has a title, by number; a frame the title shares is named for the
    chrome as a whole, as ``ManifestRecorder`` names it."""
    out: dict[int, _Built] = {}
    for slide in slides:
        stem = f"s{slide['index']}.chrome"
        shapes = recorded(slide.get("shapes")) or {}
        if f"{stem}.title" not in shapes:
            continue
        frames = {str(r.get("name", "")): r.get("shape_id") for r in slide["shapes"]}
        lines = [name for name in frames if frames[name] == frames[f"{stem}.title"]]
        out[slide["index"]] = _Built(
            name=stem if len(lines) > 1 else lines[0],
            words=" ".join(shapes[line][1] for line in lines),
            morphs=morphs(shapes),
            notes=" ".join(str(slide.get("notes") or "").split()),
            numbered=bool(numbers({n: s for n, s in shapes.items() if n not in lines})),
        )
    return out
