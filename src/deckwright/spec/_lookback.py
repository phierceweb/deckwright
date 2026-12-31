"""How the lines over an `image` were set, read back from their shapes: their `lettering:` and the
glow `scrim:` asks for."""

from __future__ import annotations

from typing import Any

from pptx.oxml.ns import qn

from deckwright.components._over import GLOW_OPACITY, display_spaced, glow_unneeded
from deckwright.spec._bodyback import text_lines
from deckwright.spec._figures import picture_in


def look_of(shapes: list[Any]) -> dict[str, Any]:
    """The `lettering:` and `scrim:` the lines over an image show: a glow, by the build's halo
    round them or the build's note that none was needed, and display lettering, by its spacing.
    Display lettering with neither halo nor sheet is asked for with a glow, so that a build
    lays no sheet either."""
    texts = [s for s in shapes if s.has_text_frame and text_lines(s)]
    spaced = any(display_spaced(s.text_frame.paragraphs) for s in texts)
    if any(
        s._element.find(f".//{qn('a:glow')}") is not None and (spaced or _built_halo(s))
        for s in texts
    ):
        return {"scrim": {"glow": True}}
    if not spaced:
        return {"scrim": {"glow": True}} if any(glow_unneeded(s) for s in texts) else {}
    sheeted = any(s is not picture_in(shapes) and s not in texts for s in shapes)
    return {"lettering": "display"} | ({} if sheeted else {"scrim": {"glow": True}})


def _built_halo(shape) -> bool:
    """Whether the build drew a glow round a shape's letters: one is known by its opacity, which
    an edit to the lines leaves alone and none of PowerPoint's own glows has."""
    alphas = shape._element.iterfind(f".//{qn('a:glow')}/{qn('a:srgbClr')}/{qn('a:alpha')}")
    return any(a.get("val") == str(round(GLOW_OPACITY * 100_000)) for a in alphas)
