"""One slide of a draft put to the build, which says whether it would take it."""

from __future__ import annotations

import re
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pw_foundation.exceptions import AppError, FlowException

from deckwright.compile.drawing import Canvas, draw_slide, open_canvas
from deckwright.compile.manifest import ManifestRecorder
from deckwright.icons.load import roots
from deckwright.spec.parse import parse_deck_text
from deckwright.theme import Theme
from deckwright.theme.room import for_room

_HELD = "deckwright-trial-"


class Trial:
    """Draws the last slide of a spec in ``theme``, on a deck that is never written."""

    def __init__(self, theme: Theme) -> None:
        self._theme = theme
        self._canvas: Canvas | None = None  # the template is opened for the first slide tried

    def __call__(self, spec_text: str, media: Mapping[str, bytes]) -> str | None:
        """What the build says as it refuses the slide, or ``None`` where it takes it.

        ``media`` is the files the slide names, by the paths it names them with.
        """
        try:
            self._draw(spec_text, media)
        except (FlowException, AppError) as refused:
            return self._unplaced(str(refused))
        return None

    def _unplaced(self, message: str) -> str:
        """``message`` without the folders of this machine, since a draft is sent to others."""
        folder = rf"[^\s'\"]*{_HELD}\w+"
        message = re.sub(folder, "the draft's folder", re.sub(rf"{folder}[/\\]", "", message))
        for root in roots(self._theme):
            message = message.replace(str(root), root.name)
        return message

    def letters(self, spec_text: str, media: Mapping[str, bytes]) -> list[str]:
        """The ink the build gives the lines over each image that has some, in the slide's order,
        as hex; nothing for a slide it refuses."""
        try:
            drawn = self._draw(spec_text, media)
        except (FlowException, AppError):
            return []
        shapes = [shape for slide in drawn["slides"] for shape in slide["shapes"]]
        return [s["fg"] for s in shapes if ".image" in str(s["name"]) and s.get("fg")]

    def unseen(self, spec_text: str) -> list[str]:
        """The marked words that the build sets no differently from their line; nothing for a
        slide it refuses."""
        try:
            drawn = self._draw(spec_text, {})
        except (FlowException, AppError):
            return []
        return [
            w for slide in drawn["slides"] for s in slide["shapes"] for w in s.get("unseen") or []
        ]

    def covered(self, spec_text: str, media: Mapping[str, bytes]) -> dict[str, float]:
        """How much of each placement the plates under the slide's chrome cover, in square inches,
        by what `qa` says of the two; nothing for a slide the build refuses."""
        try:
            drawn = self._draw(spec_text, media)
        except (FlowException, AppError):
            return {}
        from deckwright.qa.chrome import plated  # `qa` imports `compile`

        return plated(drawn)

    def _draw(self, spec_text: str, media: Mapping[str, bytes]) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix=_HELD) as held:
            for name, data in media.items():
                path = Path(held) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            spec = parse_deck_text(spec_text, source=Path(held) / "draft.deck.yaml")
            theme = for_room(self._theme, spec.room)
            self._canvas = self._canvas or open_canvas(theme)
            manifest = ManifestRecorder(
                deck="",
                theme=theme.name,
                slide_w=theme.grid.slide_w,
                slide_h=theme.grid.slide_h,
            )
            draw_slide(spec.slides[-1], spec=spec, on=self._canvas, theme=theme, manifest=manifest)
            return manifest.to_dict()
