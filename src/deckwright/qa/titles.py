"""Does every slide have a title PowerPoint can find, and one that tells it from the others?

Reads the saved deck, so a title retyped or deleted by hand after the build counts.
"""

from __future__ import annotations

from pathlib import Path

from pptx.oxml.ns import qn

from deckwright.errors import SpecError
from deckwright.qa.model import Finding, Severity
from deckwright.utils.deck import open_presentation

_TITLES = ("title", "ctrTitle")


def check_slide_titles(deck: str | Path) -> list[Finding]:
    """A warning for each slide with no title placeholder holding words, and a note for each
    slide titled like an earlier one. An unreadable package is ``check_package``'s finding."""
    try:
        prs = open_presentation(Path(deck), what="deck", error=SpecError)
    except SpecError:
        return []
    findings: list[Finding] = []
    first: dict[str, int] = {}
    for index, slide in enumerate(prs.slides, start=1):
        title = _title(slide._element)
        if not title:
            severity, detail = (
                Severity.WARN,
                (
                    "no title placeholder on this slide holds words, so PowerPoint's outline and "
                    "link lists show it untitled and a screen reader cannot name it — give it a "
                    "'title:' and build it again"
                ),
            )
        elif title in first:
            severity, detail = (
                Severity.INFO,
                (
                    f"titled {title!r}, as slide {first[title]} is, so a list of slide titles does "
                    f"not tell them apart"
                ),
            )
        else:
            first[title] = index
            continue
        findings.append(Finding(slide=index, check="slide-title", severity=severity, detail=detail))
    return findings


def _title(slide) -> str:
    """The words in the slide's first title placeholder that has any, spaced singly."""
    for shape in slide.iter(qn("p:sp")):
        mark = shape.find(f"{qn('p:nvSpPr')}/{qn('p:nvPr')}/{qn('p:ph')}")
        if mark is None or mark.get("type") not in _TITLES:
            continue
        lines = ("".join(map(_words, p.iter(qn("a:t"), qn("a:br")))) for p in shape.iter(qn("a:p")))
        if words := " ".join(" ".join(lines).split()):
            return words
    return ""


def _words(piece) -> str:
    return " " if piece.tag == qn("a:br") else piece.text or ""
