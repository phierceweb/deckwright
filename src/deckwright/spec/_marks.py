"""Give a paragraph that still holds what the build drew from marked copy that copy back."""

from __future__ import annotations

import re
from itertools import groupby
from typing import Any

from deckwright.spec._tree import TYPED, runs_of
from deckwright.spec.matching import placed
from deckwright.utils.links import marks, spans

_Shown = list[tuple[str | None, str]]


def restore_marks(prs, slides: list[dict[str, Any]], matched: dict[int, int]) -> None:
    """Note on each paragraph of ``prs``, in memory, the marked line of its own shape's record
    it still shows, for ``linked_text`` to read. ``slides`` are the manifest's, and ``matched``
    the build slide each deck slide answers to."""
    records = {slide["index"]: slide.get("shapes") or [] for slide in slides}
    for position, slide in enumerate(prs.slides, start=1):
        drawn = [r for r in records.get(matched.get(position, 0), []) if _typed(r)]
        if not drawn:
            continue
        built = records[matched[position]]
        for shape, _ in placed(slide):
            # A table's cells and stacked chrome are each recorded by name, under one shape's id.
            own = {r.get("shape_id") for r in built if _names(shape.name, str(r.get("name", "")))}
            lines = [line for r in drawn if r.get("shape_id") in own for line in _typed(r)]
            if lines:
                _note(shape, {str(_shown(_runs(line))): line for line in lines})


def _typed(record: dict[str, Any]) -> list[str]:
    typed = record.get("typed")
    if not isinstance(typed, list):
        return []
    return [line for line in typed if isinstance(line, str) and marks(line)]


def _names(shape: str, record: str) -> bool:
    return record == shape or record.startswith(f"{shape}.")


def _note(shape, lines: dict[str, str]) -> None:
    frames = [shape.text_frame] if shape.has_text_frame else []
    if shape.has_table:
        frames = [cell.text_frame for row in shape.table.rows for cell in row.cells]
    for paragraph in (p for frame in frames for p in frame.paragraphs):
        line = lines.get(str(_shown(runs_of(paragraph))))
        if line is not None:
            paragraph._p.set(TYPED, line)


def _runs(line: str) -> list[tuple[str, str | None]]:
    return [(span.words, span.address) for span in spans(line)]


def _shown(runs: list[tuple[str, str | None]]) -> _Shown:
    """The words and where they link, however the file splits them into runs."""
    return [
        (address, re.sub(r"\s+", " ", "".join(words for words, _ in same)))
        for address, same in groupby(runs, key=lambda run: run[1] or None)
    ]
