"""Mark a text box as the slide's title placeholder, drawn as the text box was.

A title placeholder inherits from its template's title style whatever it leaves unsaid, so
the frame states the properties such styles set, at the value a text box resolves to.
"""

from __future__ import annotations

import copy
from typing import Any

from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

_BODY = {
    "rot": "0",
    "spcFirstLastPara": "0",
    "vert": "horz",
    "rtlCol": "0",
    "anchorCtr": "0",
}
_PARAGRAPH = {
    "marL": "0",
    "marR": "0",
    "indent": "0",
    "algn": "l",
    "defTabSz": "914400",
    "rtl": "0",
    "eaLnBrk": "1",
    "fontAlgn": "auto",
    "latinLnBrk": "0",
    "hangingPunct": "1",
}
_RUN = {
    "sz": "1800",
    "b": "0",
    "i": "0",
    "u": "none",
    "strike": "noStrike",
    "kern": "0",
    "cap": "none",
    "spc": "0",
    "baseline": "0",
}

_FILLS = ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill")
_EFFECTS = ("effectLst", "effectDag")
_BULLETS = ("buNone", "buAutoNum", "buChar", "buBlip")

# Each child as (the names that answer it, the XML stated when none is there).
_SHAPE_CHILDREN = (
    (("ln",), "<a:ln {ns}><a:noFill/></a:ln>"),
    (_EFFECTS, "<a:effectLst {ns}/>"),
)
_PARAGRAPH_CHILDREN = (
    (("lnSpc",), '<a:lnSpc {ns}><a:spcPct val="100000"/></a:lnSpc>'),
    (("spcBef",), '<a:spcBef {ns}><a:spcPts val="0"/></a:spcBef>'),
    (("spcAft",), '<a:spcAft {ns}><a:spcPts val="0"/></a:spcAft>'),
    (_BULLETS, "<a:buNone {ns}/>"),
    (("defRPr",), "<a:defRPr {ns}/>"),
)
_RUN_CHILDREN = (
    (_FILLS, '<a:solidFill {ns}><a:schemeClr val="tx1"/></a:solidFill>'),
    (_EFFECTS, "<a:effectLst {ns}/>"),
    (("latin",), '<a:latin {ns} typeface="+mn-lt"/>'),
    (("ea",), '<a:ea {ns} typeface="+mn-ea"/>'),
    (("cs",), '<a:cs {ns} typeface="+mn-cs"/>'),
    (("sym",), "<a:sym {ns}/>"),
)

# Schema order, for putting a stated child where a reader accepts it.
_SHAPE_ORDER = (
    *("xfrm", "custGeom", "prstGeom", *_FILLS, "ln", *_EFFECTS),
    *("scene3d", "sp3d", "extLst"),
)
_PARAGRAPH_ORDER = (
    *("lnSpc", "spcBef", "spcAft", "buClrTx", "buClr", "buSzTx", "buSzPct", "buSzPts"),
    *("buFontTx", "buFont", *_BULLETS, "tabLst", "defRPr", "extLst"),
)
_RUN_ORDER = (
    *("ln", *_FILLS, *_EFFECTS, "highlight", "uLnTx", "uLn", "uFillTx", "uFill"),
    *("latin", "ea", "cs", "sym", "hlinkClick", "hlinkMouseOver", "rtl", "extLst"),
)


def _answered(children: tuple[tuple[tuple[str, ...], str], ...]) -> frozenset[str]:
    return frozenset(name for names, _ in children for name in names)


SHAPE = frozenset(_FILLS) | _answered(_SHAPE_CHILDREN)
"""The ``p:spPr`` children a title frame answers for itself."""

BODY = frozenset(_BODY) | {"wrap", "lIns", "tIns", "rIns", "bIns", "anchor", "spAutoFit"}
"""The ``a:bodyPr`` attributes a title frame states, and its autofit child."""

PARAGRAPH = frozenset(_PARAGRAPH) | _answered(_PARAGRAPH_CHILDREN)
"""The ``a:lvl1pPr`` attributes and children a title frame states."""

RUN = frozenset(_RUN) | _answered(_RUN_CHILDREN)
"""The ``a:defRPr`` attributes and children a title frame states."""


def mark_title(shape: Any) -> None:
    """Make the text box ``shape`` its slide's title placeholder.

    What its paragraphs and runs say is left as it is; the rest goes in the frame's own list
    style, from the presentation's default text style and then the schema's defaults. Marking
    a marked frame changes nothing.
    """
    sp = shape._element
    properties = sp.find(f"{qn('p:nvSpPr')}/{qn('p:nvPr')}")
    if properties.find(qn("p:ph")) is None:
        properties.insert(0, parse_xml(f'<p:ph {nsdecls("p")} type="title"/>'))
    sp.find(f"{qn('p:nvSpPr')}/{qn('p:cNvSpPr')}").attrib.pop("txBox", None)
    _state(sp.find(qn("p:spPr")), {}, _SHAPE_CHILDREN, _SHAPE_ORDER)
    body = sp.find(qn("p:txBody"))
    _state(body.find(qn("a:bodyPr")), _BODY, (), ())
    styles = body.find(qn("a:lstStyle"))
    level = styles.find(qn("a:lvl1pPr"))
    if level is None:
        level = _default_level(shape)
        styles.insert(0, level)
    _state(level, _PARAGRAPH, _PARAGRAPH_CHILDREN, _PARAGRAPH_ORDER)
    run = level.find(qn("a:defRPr"))
    _state(run, _RUN, _RUN_CHILDREN, _RUN_ORDER)
    symbol = run.find(qn("a:sym"))
    if symbol.get("typeface") is None:
        symbol.set("typeface", run.find(qn("a:latin")).get("typeface"))


def _default_level(shape: Any) -> Any:
    """The first level of the presentation's default text style, which a text box inherits."""
    presentation = shape.part.package.presentation_part._element
    level = presentation.find(f"{qn('p:defaultTextStyle')}/{qn('a:lvl1pPr')}")
    return parse_xml(f"<a:lvl1pPr {nsdecls('a')}/>") if level is None else copy.deepcopy(level)


def _state(
    element: Any,
    attributes: dict[str, str],
    children: tuple[tuple[tuple[str, ...], str], ...],
    order: tuple[str, ...],
) -> None:
    """Give ``element`` each attribute and child it does not have already."""
    for name, value in attributes.items():
        if element.get(name) is None:
            element.set(name, value)
    for names, xml in children:
        if any(element.find(qn(f"a:{name}")) is not None for name in names):
            continue
        child = parse_xml(xml.format(ns=nsdecls("a")))
        later = {qn(f"a:{name}") for name in order[order.index(names[0]) + 1 :]}
        at = next((i for i, sibling in enumerate(element) if sibling.tag in later), len(element))
        element.insert(at, child)
