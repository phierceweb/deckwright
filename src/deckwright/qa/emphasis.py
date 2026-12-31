"""Do the words an author marked ``*so*`` look any different from the words round them?"""

from __future__ import annotations

from typing import Any

from deckwright.compile.record import box_of
from deckwright.qa.model import Finding, Severity
from deckwright.qa.walk import all_shapes, slides
from deckwright.theme.model import Theme


def check_emphasis(manifest: dict[str, Any], theme: Theme) -> list[Finding]:
    """A warning for each marked phrase its build set in the weight and colour of its line."""
    return [
        Finding(
            slide=slide["index"],
            check="emphasis-unseen",
            severity=Severity.WARN,
            detail=(
                f"{words!r} is marked with asterisks and looks no different: its line is bold "
                f"already, in the colour marked words take there. Take the asterisks out, or "
                f"give the line a 'rung' that is not bold"
            ),
            box=box_of(shape),
            shape=shape.get("name"),
        )
        for slide in slides(manifest)
        for shape in all_shapes(slide)
        for words in shape.get("unseen") or []
    ]
