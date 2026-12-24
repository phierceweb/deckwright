"""Recolour a built table, plate or icon by hand, as PowerPoint writes it."""

from __future__ import annotations

import re
from collections.abc import Iterable

from lxml import etree
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

Colour = str | tuple[str, dict[str, int]]
"""A hex, or one of the theme's colours by name, and what is done to it: ``lumMod`` and its value."""


def paint(properties, colour: Colour) -> None:
    """Fill a shape, a cell, a line or a run, in the place its schema gives the fill."""
    name, changes = (colour, {}) if isinstance(colour, str) else colour
    kind = "srgbClr" if re.fullmatch("[0-9A-Fa-f]{6}", name) else "schemeClr"
    done = "".join(f'<a:{change} val="{value}"/>' for change, value in changes.items())
    fill = parse_xml(
        f'<a:solidFill {nsdecls("a")}><a:{kind} val="{name}">{done}</a:{kind}></a:solidFill>'
    )
    for old in (*properties.findall(qn("a:solidFill")), *properties.findall(qn("a:noFill"))):
        properties.replace(old, fill)
        return
    lines = [n for n, child in enumerate(properties) if _is_line(child)]
    properties.insert(lines[-1] + 1 if lines else 0, fill)


def _is_line(element) -> bool:
    return etree.QName(element).localname.startswith("ln")


def paint_words(element, colour: Colour) -> None:
    """Colour every run under ``element``."""
    for run in element.iter(qn("a:rPr")):
        paint(run, colour)


def recolour(
    table,
    rows: Iterable[int],
    *,
    columns: slice = slice(None),
    fill: Colour | None = None,
    words: Colour | None = None,
    rules: Colour | None = None,
) -> None:
    """Repaint the cells of ``rows``, counted from 0 with the header, leaving what is not named."""
    for cell in (cell for row in rows for cell in list(table.rows[row].cells)[columns]):
        if fill is not None:
            paint(cell._tc.get_or_add_tcPr(), fill)
        if words is not None:
            paint_words(cell._tc, words)
        if rules is not None:
            for line in filter(_is_line, cell._tc.tcPr):
                if line.find(qn("a:noFill")) is None:
                    paint(line, rules)


def filled(properties) -> str | None:
    """The hex a shape or a cell holds as its fill, or None where it holds none."""
    fill = properties.find(f"{qn('a:solidFill')}/{qn('a:srgbClr')}")
    return None if fill is None else fill.get("val")


def theme_hexes(slide) -> dict[str, str]:
    """What each of the theme's colours is on ``slide``, from its own master's theme part."""
    master = slide.slide_layout.slide_master
    scheme = etree.fromstring(master.part.part_related_by(RT.THEME).blob)
    slots = {
        etree.QName(slot).localname: str(slot[0].get("lastClr") or slot[0].get("val")).upper()
        for slot in scheme.find(f"{qn('a:themeElements')}/{qn('a:clrScheme')}")
    }
    named = master._element.find(qn("p:clrMap")).attrib
    return {name: slots[slot] for name, slot in named.items()}
