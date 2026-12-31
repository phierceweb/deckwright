"""Text helpers: near-match suggestions, and how tall a string wraps.

A string is measured as it shows, so a ``[words](address)`` link counts its words only.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator
from difflib import get_close_matches
from math import ceil

from deckwright.utils._metrics import (  # noqa: F401 — re-exported; _metrics is private
    MEASURED_FAMILIES,
    advance_em,
    measured,
    table_for,
)
from deckwright.utils._cjk import (
    CJK_EM,
    HANG,
    NO_BREAK_SPACE,
    atoms,
    breakable,
    carries_cjk,
    glue,
    is_cjk,
    is_hangul,
)
from deckwright.utils.links import plain

LINE_HEIGHT = 1.2
"""Single-spaced line advance as a multiple of nominal point size, in the faces we set."""

_CUTOFF = 0.6

# Per-character summation cannot see kerning, hinting, or a renderer's own spacing;
# one margin over the summed width covers all three.
_MARGIN = 1.04

_BREAK_AFTER = frozenset("-‐–—")
_WIDE = ("W", "F")
# No space is wider than an em, and one a monospaced table lacks may come from another face.
_WIDEST_SPACE = 1.0


def closest_match(name: str, options: Iterable[str]) -> str | None:
    """The single closest match to ``name`` among ``options``, or ``None``."""
    matches = get_close_matches(name, list(options), n=1, cutoff=_CUTOFF)
    return matches[0] if matches else None


def text_em(text: str, face: str | None = None, *, links: bool = True) -> float:
    """Width of ``text`` in ems when set in ``face``, held ``_MARGIN`` wide.

    ``face`` routes to that family's measured advances (bold folded in); ``None`` or
    a face with no table gets ``CEILING``. ``links=False`` measures text already shown,
    such as a manifest line, exactly as written.
    """
    return _em(plain(text) if links else text, face)


def _em(shown: str, face: str | None) -> float:
    table = table_for(face)
    return _MARGIN * sum(advance_em(ch, table) for ch in shown)


def wrapped_lines(
    text: str, *, width_in: float, size_pt: float, face: str | None = None, links: bool = True
) -> int:
    """How many lines ``text`` occupies when wrapped to ``width_in`` at ``size_pt``.

    ``_MARGIN`` errs wide by design, so a box is never sized a line short of its text.
    """
    return len(_broken(plain(text) if links else text, width_in * 72, size_pt, face))


def row_widths(text: str, *, width_in: float, size_pt: float, face: str | None) -> list[float]:
    """How wide the words of each line of ``text`` are, in inches, held ``_MARGIN`` wide, where a
    renderer breaks it: at the words' own width, so in no more lines than :func:`wrapped_lines`."""
    rows = _broken(text, width_in * _MARGIN * 72, size_pt, face)
    return [used * size_pt / 72 for used in rows]


def _broken(shown: str, width_pt: float, size_pt: float, face: str | None) -> list[float]:
    """How many ems each line of ``shown`` takes, wrapped to ``width_pt``."""
    if width_pt <= 0 or size_pt <= 0:
        return [0.0]
    rows = _cjk_rows if carries_cjk(shown) else _rows
    return rows(shown, capacity=width_pt / size_pt, face=face)


def _rows(shown: str, *, capacity: float, face: str | None) -> list[float]:
    """How much of ``capacity`` each line of ``shown`` takes, in ems."""
    space = _MARGIN * advance_em(" ", table_for(face))
    rows = [0.0]
    for gap, word in spaced_runs(shown):
        width = _em(word, face)
        need = width if rows[-1] == 0.0 else rows[-1] + (space if gap else 0.0) + width
        if need <= capacity:
            rows[-1] = need
            continue
        _start_row(rows, width, capacity=capacity)
    return rows


def _start_row(rows: list[float], width: float, *, capacity: float) -> None:
    """Set a word ``width`` wide on a line of its own, and on more where it is wider than one."""
    if rows[-1] == 0.0:
        rows.pop()
    # A lone word breaks where its real width does, as `overlong_word` measures it.
    full = max(1, ceil(width / _MARGIN / capacity)) - 1
    rows += [capacity] * full + [width - full * capacity]


def typed_rows(text: str, *, links: bool = True) -> list[str]:
    """What ``text`` shows, cut at each line break typed in it. Measure each with ``links=False``."""
    return (plain(text) if links else text).split("\n")


def _cjk_rows(text: str, *, capacity: float, face: str | None) -> list[float]:
    """:func:`_rows` for text carrying CJK, broken where ``_cjk.atoms`` allows.

    A hanging mark at the end of a full line is drawn past its edge rather than carrying
    the character before it down, so it is not charged against the line.
    """
    space = _MARGIN * advance_em(" ", table_for(face))
    rows, gap = [0.0], 0.0
    for atom in atoms(text):
        if atom.isspace() and not is_cjk(atom):
            gap += space if rows[-1] > 0.0 else 0.0
            continue
        width = _em(atom, face)
        need = rows[-1] + gap + width if rows[-1] > 0.0 else width
        hung = need - _MARGIN * CJK_EM if atom[-1] in HANG else need
        if need <= capacity or hung <= capacity:
            rows[-1], gap = min(need, capacity), 0.0
            continue
        _start_row(rows, width, capacity=capacity)
        gap = 0.0
    return rows


def estimate_caveat(*faces: str | None, mono: bool = False) -> str:
    """The clause a fit refusal ends with when its estimate ran on a face with no table.

    ``mono`` says the faces set a listing, where only a monospaced table counts.
    """
    unmeasured = list(dict.fromkeys(f for f in faces if f and not measured(f, mono=mono)))
    if not unmeasured:
        return ""
    names = ", ".join(repr(f) for f in unmeasured)
    return f" ({names} has no width table, so this estimate errs wide)"


def inches_apart(wanted: float, room: float) -> tuple[str, str]:
    """Both lengths in inches, with as many decimals as it takes for them to read differently."""
    shown = (f"{wanted:.2f}in", f"{room:.2f}in")
    for places in (3, 4):
        if shown[0] != shown[1]:
            break
        shown = (f"{wanted:.{places}f}in", f"{room:.{places}f}in")
    return shown


def spaced_runs(text: str) -> Iterator[tuple[str, str]]:
    """The runs of ``text`` no line break can fall inside, each with the whitespace before it;
    trailing whitespace hangs and is not yielded. The break rules are in ``docs/utils.md``."""
    gap = ""
    for piece in glue(list(_pieces(text))):
        if breakable(piece):
            gap += piece
        else:
            yield gap, piece
            gap = ""


def _pieces(text: str) -> Iterator[str]:
    """``text`` cut at every break, each breakable whitespace, wide or CJK character a piece
    of its own."""
    run, opens = "", True
    for index, ch in enumerate(text):
        wide = (unicodedata.east_asian_width(ch) in _WIDE or is_cjk(ch)) and not is_hangul(ch)
        if wide or (ch.isspace() and ch not in NO_BREAK_SPACE):
            if run:
                yield run
                run = ""
            yield ch
            opens = not wide
            continue
        run += ch
        if _breaks_after(run, text[index + 1 : index + 2], opens=opens):
            yield run
            run = ""
    if run:
        yield run


def _breaks_after(run: str, following: str, *, opens: bool) -> bool:
    """Whether a line may break after ``run``, the character after it being ``following``;
    ``opens`` says ``run`` starts the text or follows a breakable space."""
    last = run[-1]
    if last not in _BREAK_AFTER or following in _BREAK_AFTER:
        return False
    if last == "-" and following.isdecimal():
        return False
    return not (opens and run in ("-", "\u2010") and following.isalpha())


def overlong_word(
    text: str, *, width_in: float, size_pt: float, face: str | None = None
) -> tuple[str, float] | None:
    """The first unbreakable run of ``text`` wider than ``width_in``, with the width it needs.

    Nothing can wrap inside one, so a renderer breaks it mid-word. Measured without
    ``_MARGIN``: a sizing allowance would refuse runs that fit.
    """
    table = table_for(face)
    for _, word in spaced_runs(plain(text)):
        need = sum(advance_em(ch, table) for ch in word) * size_pt / 72
        if need > width_in:
            return word, need
    return None


def listing_em(line: str, face: str | None) -> float:
    """Width of a listing ``line`` in ems, set in ``face`` as monospace, trailing whitespace
    hung. No ``_MARGIN``: a monospaced advance has no kerning to allow for."""
    table = table_for(face, mono=True)
    return sum(_column_em(ch, table) for gap, run in spaced_runs(line) for ch in gap + run)


def listing_rows(line: str, *, width_in: float, size_pt: float, face: str | None) -> int:
    """Rows a listing ``line`` wraps to at ``width_in``, measured as ``listing_em`` measures;
    the spaces before a run stay on the row they end, so indentation is charged."""
    table = table_for(face, mono=True)
    capacity = width_in * 72 / size_pt
    rows, used = 1, 0.0
    for gap, run in spaced_runs(line):
        width = sum(_column_em(ch, table) for ch in gap + run)
        if used + width <= capacity:
            used += width
            continue
        if used > 0.0 or gap:
            rows, used = rows + 1, 0.0
        for ch in run:
            advance = _column_em(ch, table)
            if used > 0.0 and used + advance > capacity:
                rows, used = rows + 1, 0.0
            used += advance
    return rows


def _column_em(ch: str, table: dict[str, float]) -> float:
    return _WIDEST_SPACE if ch.isspace() and ch not in table else advance_em(ch, table)
