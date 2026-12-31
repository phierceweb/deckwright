"""What lets lines set on a picture be read: a sheet over it, a glow round the letters, or the
picture alone.

Each row is read against the pixels its own words cover and held to the ratio its size needs.
One answer stands for the whole stack.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from PIL import Image

from deckwright.imagery.fit import ImageFit
from deckwright.imagery.sample import Cell, Outline, beyond, cells, weakest
from deckwright.imagery.scrim import Scrim, ScrimSpec, gradient_fraction, resolve
from deckwright.theme.model import Rect
from deckwright.theme.palette import Pair, Palette
from deckwright.utils.color import contrast_ratio

_SEEN_IN = 0.01  # a strip of a row thinner than this is the rounding of two edges that meet


@dataclass(frozen=True)
class Row:
    """Where one row's words land with a margin round them, the contrast its size needs, and the
    ``words`` themselves: a box for each line it wraps to."""

    rect: Rect
    required: float
    words: tuple[Rect, ...] = ()


@dataclass(frozen=True)
class Lettering:
    """How a stack of lines is drawn on its picture, and the colour it is recorded on."""

    ink: str
    bg: str
    glow: str | None = None
    sheet: Scrim | None = None


@dataclass(frozen=True)
class Ground:
    """What one picture shows under each row of the words on it."""

    seen: tuple[tuple[Row, tuple[Cell, ...]], ...]
    dest: Rect

    @classmethod
    def under(
        cls,
        rows: Sequence[Row],
        *,
        path: Path,
        fit: ImageFit,
        beneath: Callable[[Rect, tuple[int, int]], Image.Image],
        outline: Outline | None = None,
    ) -> Ground:
        """Sample ``path`` under ``rows``. Where a mask's ``outline`` cuts the picture away, or
        the picture is clear, what lies ``beneath`` it shows."""
        return cls(
            tuple(
                (
                    row,
                    cells(
                        path,
                        fit.window_under(row.rect) or fit.window,
                        base=partial(beneath, fit.dest.overlap(row.rect) or fit.dest),
                        outline=outline,
                    ),
                )
                for row in rows
            ),
            fit.dest,
        )

    @classmethod
    def beside(
        cls,
        rows: Sequence[Row],
        *,
        path: Path,
        fit: ImageFit,
        slide: Rect,
        beneath: Callable[[Rect, tuple[int, int]], Image.Image],
        outline: Outline | None = None,
    ) -> Ground:
        """What the words themselves run onto where the picture does not show: only the rows that
        reach it, and only what lies ``beneath`` there on the ``slide``."""
        seen = []
        for row in rows:
            for own in row.words:
                shown = slide.overlap(own)
                words = fit.dest.overlap(shown) if shown else None
                window = fit.window_under(words) if words else None
                if words is None or window is None or min(words.width, words.height) < _SEEN_IN:
                    continue
                if off := beyond(path, window, base=partial(beneath, words), outline=outline):
                    seen.append((row, off))
        return cls(tuple(seen), fit.dest)

    def bare(self, ink: str) -> Lettering:
        """The letters straight on the picture, whatever that gives them."""
        return Lettering(ink, self._weakest(ink, self._bare(ink))[0])

    def glowing(self, pairs: Sequence[Pair], *, beside: Ground | None = None) -> Lettering:
        """The letters of whichever pair stands off the picture best, the first on a tie, with
        that pair's ground as a glow round them where a row still falls short of its ratio. Where
        the words run off the picture, what they run onto (``beside``) picks the pair instead."""
        judge = beside if beside is not None and beside.seen else self
        pair = max(pairs, key=lambda each: judge._weakest(each.fg, judge._bare(each.fg))[1])
        bg, spare = self._weakest(pair.fg, self._bare(pair.fg))
        return Lettering(pair.fg, bg, glow=pair.bg if spare < 1 else None)

    def sheeted(self, spec: ScrimSpec, *, palette: Palette, where: str) -> Lettering:
        """The letters on ``spec``'s sheet. An ``auto`` opacity is solved under the first row, so
        ask for one with the whole stack read as a single row."""
        row, sampled = self.seen[0]
        sheet = resolve(
            spec,
            palette=palette,
            sampled=sampled,
            required=row.required,
            fraction=self._reach(spec.gradient, row),
            where=where,
        )
        behind = [
            sheet.bg_over(sampled, fraction=self._reach(spec.gradient, row))
            for row, sampled in self.seen
        ]
        return Lettering(sheet.ink, self._weakest(sheet.ink, behind)[0], sheet=sheet)

    def _bare(self, ink: str) -> list[str]:
        return [weakest(sampled, ink=ink) for _, sampled in self.seen]

    def _weakest(self, ink: str, behind: Sequence[str]) -> tuple[str, float]:
        """The colour to record behind the stack, given the one ``behind`` each row, and the
        least of the rows' contrasts as a multiple of what each needs.

        `contrast` holds the one colour recorded to the smallest line's ratio. So where every
        row reads, it is the weakest of those held to the strictest ratio.
        """
        read = [
            (contrast_ratio(ink, bg) / row.required, row.required, bg)
            for (row, _), bg in zip(self.seen, behind, strict=True)
        ]
        spare, _, bg = min(read)
        if spare >= 1:
            strictest = max(required for _, required, _ in read)
            bg = min(each for each in read if each[1] == strictest)[2]
        return bg, spare

    def _reach(self, gradient: str, row: Row) -> float:
        return gradient_fraction(
            gradient,
            band_top=(row.rect.top - self.dest.top) / self.dest.height,
            band_bottom=(row.rect.bottom - self.dest.top) / self.dest.height,
        )
