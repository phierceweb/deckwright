"""Styled autoshape and text primitives for python-pptx.

Colors are ``RGBColor``; positions and sizes are in inches.
"""

from __future__ import annotations

import copy
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from typing import Any

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from deckwright.errors import LayoutError
from deckwright.utils.links import link_run, marks, plain, spans, web_address_problem

DEFAULT_FONT = "Helvetica"

ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
"""Spec ``align:`` values to paragraph alignment."""

ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}
"""Spec ``anchor:`` values to text-frame vertical anchoring."""

ALIGNS = tuple(ALIGN)
ANCHORS = tuple(ANCHOR)


def solid_srgb(properties) -> str | None:
    """The explicit RGB an ``a:solidFill`` under ``properties`` paints, or None.

    An RGB carrying a modifier (alpha, lumMod, tint) renders as another colour, so it is None.
    """
    if properties is None:
        return None
    fill = properties.find(qn("a:solidFill"))
    colour = fill.find(qn("a:srgbClr")) if fill is not None else None
    if colour is None or len(colour):
        return None
    return colour.get("val", "").upper() or None


def solid(shape, color: RGBColor, line: RGBColor | None = None) -> None:
    """Give ``shape`` a solid fill (optional 1pt line, else none) and drop the theme's effects."""
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    drop_theme_effects(shape)


def drop_theme_effects(shape) -> None:
    """Keep the theme's effect styles off ``shape``: no inherited shadow, glow or bevel.

    An empty ``a:effectLst`` leaves a style's ``a:scene3d`` and ``a:sp3d`` in force, and
    LibreOffice draws its shadow anyway; ``effectRef idx="0"`` references no style at all.
    """
    shape.shadow.inherit = False
    ref = shape._element.find(f"{qn('p:style')}/{qn('a:effectRef')}")
    if ref is not None:
        ref.set("idx", "0")


@dataclass
class Emphasis:
    """How the words marked ``*so*`` in a shape's lines are set: bold, in ``colour``, or in the
    line's own ink without one. :func:`para` adds to ``unseen`` each marked phrase that this
    leaves looking like the words round it, its line being bold in that colour already."""

    colour: str | None = None
    unseen: list[str] = field(default_factory=list)


def para(
    tf,
    text: str,
    size: float,
    color: RGBColor,
    bold: bool = False,
    italic: bool = False,
    align=PP_ALIGN.LEFT,
    first: bool = False,
    space_after: float = 6,
    font: str = DEFAULT_FONT,
    links: bool = True,
    emphasis: Emphasis | None = None,
):
    """Append a styled paragraph to text frame ``tf``, one run per ``[words](address)`` link,
    per phrase marked ``*so*`` and per stretch between them.

    When ``first`` is set and the frame's first paragraph is still empty, that
    paragraph is reused instead of adding a new one. ``links=False`` sets ``text`` exactly
    as written, for a listing that shows markup. ``emphasis`` is how marked words are set, for
    the ground ``tf`` stands on. Returns the paragraph.

    Raises:
        LayoutError: a link's address is not a web address.
    """
    p = tf.paragraphs[0] if first and not tf.paragraphs[0].runs else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.space_before = Pt(0)
    marked_ink = color
    if emphasis is not None and emphasis.colour is not None:
        marked_ink = RGBColor.from_string(emphasis.colour)
    if emphasis is not None and links and bold and marked_ink == color:
        emphasis.unseen += [plain(text[a : b + 1]) for a, b in marks(text)]
    for words, address, marked in spans(text) if links else [(text, None, False)]:
        r = p.add_run()
        r.text = words
        r.font.size = Pt(size)
        r.font.bold = bold or marked
        r.font.italic = italic
        r.font.name = font
        r.font.color.rgb = marked_ink if marked else color
        if address is not None:
            problem = web_address_problem(address)
            if problem is not None:
                raise LayoutError(f"the link [{words}]({address}): {problem}")
            link_run(r, address)
    return p


def glow(paragraph, colour: str, *, radius_pt: float, opacity: float) -> None:
    """Put a soft halo of ``colour`` round every letter of ``paragraph``."""
    for run in paragraph.runs:
        effects = etree.Element(qn("a:effectLst"))
        halo = etree.SubElement(effects, qn("a:glow"), rad=str(round(Pt(radius_pt))))
        shade = etree.SubElement(halo, qn("a:srgbClr"), val=colour)
        etree.SubElement(shade, qn("a:alpha"), val=str(round(opacity * 100_000)))
        run._r.rPr.find(qn("a:solidFill")).addnext(effects)


def break_lines(paragraph) -> None:
    """Turn each newline typed in ``paragraph``'s runs into an ``a:br`` set as its run is:
    LibreOffice draws one left inside a run as a new paragraph."""
    for run in list(paragraph._p.findall(qn("a:r"))):
        pieces = run.find(qn("a:t")).text.split("\n")
        if len(pieces) == 1:
            continue
        for n, piece in enumerate(pieces):
            if n:
                br = etree.Element(qn("a:br"))
                br.append(copy.deepcopy(run.find(qn("a:rPr"))))
                run.addprevious(br)
            if piece:
                said = copy.deepcopy(run)
                said.find(qn("a:t")).text = piece
                run.addprevious(said)
        paragraph._p.remove(run)


def textbox(
    slide, x: float, y: float, w: float, h: float, anchor=MSO_ANCHOR.TOP, wrap: bool = True
):
    """Add a zero-margin textbox at (x, y) sized w×h inches; return its text frame."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    return tf


def rrect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor,
    line: RGBColor | None = None,
    radius: float = 0.08,
):
    """Add a rounded rectangle (inches) with a solid fill; ``radius`` is the corner adjustment."""
    sp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    solid(sp, fill, line)
    try:
        sp.adjustments[0] = radius
    except Exception:  # noqa: BLE001 — some shapes expose no adjustment handle
        pass
    return sp


def rect(
    slide, x: float, y: float, w: float, h: float, fill: RGBColor, line: RGBColor | None = None
):
    """Add a plain rectangle (inches) with a solid fill."""
    sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    solid(sp, fill, line)
    return sp


def notes(slide, text: str) -> None:
    """Set the slide's speaker-notes text."""
    slide.notes_slide.notes_text_frame.text = text


def bring_to_front(shape) -> None:
    """Move ``shape`` to the top of its slide's z-order — python-pptx exposes no z-order API."""
    el = shape._element
    el.getparent().append(el)


def send_behind(shapes: Sequence[Any], *, above: Collection[int]) -> None:
    """Move ``shapes``, in the order given, to just over the last shape whose id is in
    ``above`` — or under every shape when none is."""
    if not shapes:
        return
    tree = shapes[0]._element.getparent()
    moved = [shape._element for shape in shapes]
    for element in moved:
        tree.remove(element)
    floor = [element for element in tree.iter_shape_elms() if element.shape_id in above]
    # Not the first shape python-pptx lists: it leaves out one inside mc:AlternateContent.
    at = tree.index(floor[-1] if floor else tree.find(qn("p:grpSpPr"))) + 1
    for offset, element in enumerate(moved):
        tree.insert(at + offset, element)
