"""A deckwright placement's fields, read back from the shapes its component drew."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pptx.oxml.ns import qn

from deckwright.components.bullets import MARKER
from deckwright.components.card import GHOST_OPACITY
from deckwright.components.table import TABLE_DEFAULTS
from deckwright.spec._chartback import chart_block
from deckwright.spec._figures import in_bold, said, words_for
from deckwright.spec._glyphback import glyph_name, is_ghost, opacity
from deckwright.spec._origin import origin_of
from deckwright.spec._tree import SOFT_BREAK, flat, linked_text, table_grid
from deckwright.theme.clrscheme import solid_colour
from deckwright.utils.links import join
from deckwright.utils.shapes import ALIGN, ANCHOR

_CITE = "— "
_EMU_PER_PT = 12700
_ALIGNED = {value: name for name, value in ALIGN.items()}
_ANCHORED = {value: name for name, value in ANCHOR.items()}

Painted = tuple[str | None, str | None]
"""A fill and the ink on it, as hex; None for one the file names no plain colour for."""


@dataclass(frozen=True)
class TableLook:
    """What a table's cells are painted, in its header and in the body rows banding leaves
    alone, and its first rule's colour and width in points."""

    head: tuple[Painted, ...]
    body: tuple[Painted, ...]
    rule: tuple[str | None, float] | None


def component_body(
    component: str, shapes: list[Any], icons: tuple[Path, ...]
) -> tuple[dict[str, Any] | None, str | None, tuple[str, ...]]:
    """The component's mapping, a note on what did not come back, and its words."""
    texts = [s for s in shapes if s.has_text_frame and text_lines(s)]
    if component == "card":
        return _card(shapes, texts, icons)
    if component == "bullets":
        return _bullets(texts)
    if component == "prose" and len(texts) == 1:
        lines = text_lines(texts[0])
        body: dict[str, Any] = {"paragraphs": list(lines)}
        if len(lines) > 1 and lines[-1].startswith(_CITE):
            body = {"paragraphs": list(lines[:-1]), "cite": lines[-1][len(_CITE) :]}
        return {"prose": body}, None, lines
    if component == "table" and shapes[0].has_table and any(grid := table_grid(shapes[0])):
        rows = [list(row) for row in grid]
        table: dict[str, Any] = {"header": rows.pop(0)} if _headed(shapes[0].table) else {}
        table["rows"] = rows
        columns = [int(c.width) for c in shapes[0].table.columns]
        if max(columns) - min(columns) > sum(columns) / 100:
            table["widths"] = [round(c / sum(columns), 3) for c in columns]
        table.update(_table_set(shapes[0].table))
        return {"table": table | _caption(shapes)}, None, ()
    if component == "chart" and shapes[0].has_chart:
        block, why = chart_block(shapes[0])
        if block is None:
            return None, f"not converted: {why}", ()
        return {"chart": block | _caption(shapes)}, None, ()
    if component == "rule":
        wide = shapes[0].width >= shapes[0].height
        return {"rule": {} if wide else {"orient": "vertical"}}, None, ()
    if component == "panel" and not texts:
        return {"panel": {}}, None, ()
    words = tuple(line.removeprefix(MARKER) for shape in texts for line in text_lines(shape))
    if not words:
        return None, f"not converted: a {component} placement, which holds no words", ()
    return (
        {"bullets": {"items": list(words)}},
        f"drafted as bullets: a {component} placement's fields are not in the file, only its words",
        words,
    )


def _caption(shapes: list[Any]) -> dict[str, str]:
    """The ``caption:`` a chart or table was drawn with, from the frame named for it."""
    for shape in shapes:
        found = origin_of(str(shape.name))
        if found is not None and found.part == "caption" and shape.has_text_frame:
            if lines := text_lines(shape):
                return {"caption": join(lines, " ")}
    return {}


def _headed(table) -> bool:
    """Whether the first row is a header: the build sets one in bold, over a row of its own."""
    first = [p for cell in table.rows[0].cells for p in cell.text_frame.paragraphs]
    runs = [run for paragraph in first for run in paragraph.runs]
    return len(table.rows) > 1 and bool(runs) and all(run.font.bold for run in runs)


def _table_set(table) -> dict[str, Any]:
    """A table's column alignment, cell anchoring and rules as the file draws them, defaults
    included so a hand edit back to one still says so; a column holding no words reads as
    None. One row alone is ruled by ``grid`` only, so with no rule it says nothing of them."""
    rows = [list(row.cells) for row in table.rows]
    own = [cell for row in rows for cell in row if not cell.is_spanned]
    out: dict[str, Any] = {
        "valign": _most((_ANCHORED.get(cell.vertical_anchor, "top") for cell in own), "top"),
        "rules": _rules_drawn(rows),
    }
    if len(rows) == 1 and out["rules"] == "none":
        del out["rules"]
    out["align"] = [_column_align(rows, col) for col in range(len(rows[0]))]
    return out


def table_look(table, *, header: bool, colours: dict[str, str]) -> TableLook:
    """The colours ``table`` holds, its first row's apart where that is its ``header``; one of
    the theme's own is looked up in ``colours``."""
    rows = [[cell for cell in row.cells if not cell.is_spanned] for row in table.rows]
    painted = [tuple(_painted(cell, colours) for cell in row) for row in rows]
    body = painted[1:] if header else painted
    drawn = (_line(cell, edge) for row in rows for cell in row for edge in ("lnB", "lnR"))
    rule = next((line for line in drawn if line is not None), None)
    return TableLook(
        head=painted[0] if header else (),
        body=tuple(cell for row in body[::2] for cell in row),
        rule=None
        if rule is None
        else (solid_colour(rule, colours), int(rule.get("w", 0)) / _EMU_PER_PT),
    )


def _painted(cell, colours: dict[str, str]) -> Painted:
    inks = (solid_colour(properties, colours) for properties in cell._tc.iter(qn("a:rPr")))
    return solid_colour(cell._tc.tcPr, colours), next((ink for ink in inks if ink), None)


def table_unset(table: dict[str, Any], align: str) -> dict[str, Any]:
    """A table's fields less those at the value it takes unwritten; a column whose alignment
    read as None is set as the placement is."""
    out = {k: v for k, v in table.items() if k not in TABLE_DEFAULTS or v != TABLE_DEFAULTS[k]}
    if isinstance(out.get("align"), list):
        out["align"] = [align if entry is None else entry for entry in out["align"]]
        if all(entry == align for entry in out["align"]):
            del out["align"]
    return out


def _column_align(rows: list[list[Any]], col: int) -> str | None:
    """The alignment most of a column's own, non-empty cells carry; None with no words."""
    cells = [row[col] for row in rows if not row[col].is_spanned and flat(row[col].text)]
    return _most((_ALIGNED.get(c.text_frame.paragraphs[0].alignment, "left") for c in cells), None)


def _most(values, default: str | None) -> str | None:
    counted = Counter(values).most_common(1)
    return counted[0][0] if counted else default


def _rules_drawn(rows: list[list[Any]]) -> str:
    """Which of ``RULES`` the table's own cell borders draw."""
    if any(_ruled(cell, "lnR") for row in rows for cell in row):
        return "grid"
    below = {r for r, row in enumerate(rows) if any(_ruled(cell, "lnB") for cell in row)}
    if not below and not any(_ruled(cell, "lnT") for row in rows for cell in row):
        return "none"
    return "header" if below == {0} and len(rows) >= 3 else "rows"


def _line(cell, edge: str):
    """The line a cell's ``edge`` draws: an edge holding no fill draws none."""
    tcPr = cell._tc.tcPr
    line = tcPr.find(qn(f"a:{edge}")) if tcPr is not None else None
    return line if line is not None and line.find(qn("a:noFill")) is None else None


def _ruled(cell, edge: str) -> bool:
    return _line(cell, edge) is not None


def _card(
    shapes: list[Any], texts: list[Any], icons: tuple[Path, ...]
) -> tuple[dict[str, Any] | None, str | None, tuple[str, ...]]:
    lines = tuple(line for shape in texts for line in text_lines(shape))
    body: dict[str, Any] = {}
    if len(lines) >= 2:
        body = {"heading": lines[0], "body": join(lines[1:], " ")}
    elif lines:
        body = {"heading" if in_bold(texts[0]) else "body": lines[0]}
    marks = [s for s in shapes[1:] if s not in texts]
    ghosts = [s for s in marks if is_ghost(s)]
    unnamed = []
    for field, drawn in (("icon", [s for s in marks if s not in ghosts]), ("ghost", ghosts)):
        named = glyph_name(drawn[0], icons) if len(drawn) == 1 else None
        if named is not None:
            body[field] = named
            if field == "icon":
                body.update(said(*words_for(drawn[0])))
        elif drawn:
            unnamed.append(f"its {field} is not in the file by name, so it is left out")
    if "ghost" in body and opacity(ghosts[0]) != GHOST_OPACITY:
        body["ghost"] = {"name": body["ghost"], "opacity": opacity(ghosts[0])}
    return {"card": body}, "; ".join(unnamed) or None, lines


def _bullets(texts: list[Any]) -> tuple[dict[str, Any] | None, str | None, tuple[str, ...]]:
    heading = [s for s in texts if not text_lines(s)[0].startswith(MARKER)]
    columns = [s for s in texts if text_lines(s)[0].startswith(MARKER)]
    items = [line.removeprefix(MARKER) for shape in columns for line in text_lines(shape)]
    if not items:
        return None, "not converted: a bullets placement with no items", ()
    body: dict[str, Any] = {}
    if heading:
        body["heading"] = text_lines(heading[0])[0]
    if len(columns) > 1:
        body["columns"] = len(columns)
    body["items"] = items
    words = ((body["heading"],) if "heading" in body else ()) + tuple(items)
    return {"bullets": body}, None, words


def text_lines(shape) -> tuple[str, ...]:
    return tuple(
        line for line in (flat(linked_text(p)) for p in shape.text_frame.paragraphs) if line
    )


def broken_lines(shape) -> tuple[str, ...]:
    """The lines :func:`text_lines` gives, each with its line breaks as typed newlines."""
    shown = (linked_text(p).replace(SOFT_BREAK, "\n").strip() for p in shape.text_frame.paragraphs)
    return tuple(line for line in shown if line)
