"""One numbered picture of every candidate, each cut 16:9 as a full slide would cut it."""

from __future__ import annotations

from collections.abc import Sequence

from PIL import Image, ImageDraw, ImageFont, ImageOps

from deckwright.pictures.candidate import Candidate

NOTICE = (
    "Made using Openverse and Wikimedia Commons, and endorsed by neither. "
    "Each licence is as listed: the picture's page is the authority."
)
_COLUMNS, _CELL, _GAP = 4, (480, 270), 12
_LABEL_H, _FOOT_H = 34, 40
_PAPER, _INK = (245, 246, 248), (20, 24, 32)


def sheet(shown: Sequence[tuple[Candidate, Image.Image]]) -> Image.Image:
    """The pictures of ``shown`` numbered from 1, each under its number, its size and its licence."""
    rows = -(-len(shown) // _COLUMNS)
    across, down = _CELL[0] + _GAP, _LABEL_H + _CELL[1] + _GAP
    page = Image.new("RGB", (_GAP + _COLUMNS * across, _GAP + rows * down + _FOOT_H), _PAPER)
    draw = ImageDraw.Draw(page)
    number, small = ImageFont.load_default(26), ImageFont.load_default(16)
    for i, (candidate, picture) in enumerate(shown):
        x, y = _GAP + i % _COLUMNS * across, _GAP + i // _COLUMNS * down
        listed = f"{candidate.width} x {candidate.height}   {candidate.licence}"
        draw.text((x, y), str(i + 1), fill=_INK, font=number)
        draw.text((x + 44, y + 8), listed, fill=_INK, font=small)
        page.paste(ImageOps.fit(picture, _CELL), (x, y + _LABEL_H))
    draw.text((_GAP, page.height - _FOOT_H + 6), NOTICE, fill=_INK, font=small)
    return page
