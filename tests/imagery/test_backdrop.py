"""What one colour a slide's picture shows behind a line, or that it shows no one colour."""

from __future__ import annotations

import pytest
from PIL import Image

from deckwright.imagery.backdrop import Backdrop
from deckwright.imagery.fit import ImageFit
from deckwright.imagery.scrim import Scrim
from deckwright.theme.model import Rect

GOLD, NAVY, UNDER = "FFD000", "12305A", "FFFFFF"
PLACED = Rect(2.0, 1.0, 4.0, 2.0)


@pytest.mark.parametrize(
    ("halves", "scrim", "rect", "shown"),
    [
        ((GOLD, GOLD), None, Rect(2.5, 1.5, 3.0, 1.0), GOLD),
        ((GOLD, GOLD), None, PLACED, GOLD),
        ((GOLD, NAVY), None, Rect(4.5, 1.5, 1.0, 1.0), NAVY),
        ((GOLD, NAVY), None, Rect(2.5, 1.5, 3.0, 1.0), None),
        ((GOLD, GOLD), Scrim(NAVY, UNDER, 0.5), Rect(2.5, 1.5, 3.0, 1.0), None),
        ((GOLD, GOLD), None, Rect(1.5, 1.5, 1.0, 1.0), None),
        ((GOLD, GOLD), None, Rect(5.5, 1.5, 1.0, 1.0), None),
        ((GOLD, GOLD), None, Rect(2.5, 0.5, 1.0, 1.0), None),
        ((GOLD, GOLD), None, Rect(2.5, 2.5, 1.0, 1.0), None),
        ((GOLD, NAVY), None, Rect(8.0, 1.5, 1.0, 1.0), UNDER),
    ],
    ids=[
        "flat",
        "flat-all-of-it",
        "one-half-of-two",
        "both-halves",
        "flat-under-a-scrim",
        "past-its-left",
        "past-its-right",
        "past-its-top",
        "past-its-foot",
        "beside-it",
    ],
)
def test_the_one_colour_a_picture_shows_behind_a_line(tmp_path, halves, scrim, rect, shown):
    picture = Image.new("RGB", (200, 100), f"#{halves[0]}")
    picture.paste(Image.new("RGB", (100, 100), f"#{halves[1]}"), (100, 0))
    picture.save(tmp_path / "halves.png")
    backdrop = Backdrop(tmp_path / "halves.png", ImageFit(PLACED), UNDER, scrim)
    assert backdrop.flat_under(rect) == shown
