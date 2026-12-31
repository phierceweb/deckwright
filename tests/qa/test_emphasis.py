"""`emphasis-unseen`: words marked with asterisks that come out like the words round them."""

from __future__ import annotations

import dataclasses

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor

import deckwright.components  # noqa: F401 — registers the built-ins
from deckwright.layouts.components import get_component
from deckwright.qa.emphasis import check_emphasis
from deckwright.qa.model import Severity
from deckwright.utils.shapes import Emphasis, para, textbox
from tests.qa.test_geometry_bounds import _manifest, _shape, _theme


def test_each_unseen_phrase_is_a_warning_naming_the_words():
    shape = _shape([1.0, 1.0, 2.0, 1.0])
    shape["unseen"] = ["on Sunday", "at noon"]
    found = check_emphasis(_manifest(shape, index=4), _theme())
    assert [(f.check, f.severity, f.slide, f.shape) for f in found] == [
        ("emphasis-unseen", Severity.WARN, 4, "Box")
    ] * 2
    assert "'on Sunday' is marked with asterisks" in found[0].detail


def test_a_shape_whose_marked_words_show_is_clean():
    assert check_emphasis(_manifest(_shape([1.0, 1.0, 2.0, 1.0])), _theme()) == []


@pytest.mark.parametrize(
    ("bold", "colour", "unseen"),
    [
        (True, "111111", ["so"]),
        (True, None, ["so"]),
        (True, "1F5FA8", []),
        (False, "111111", []),
        (False, None, []),
    ],
)
def test_a_phrase_is_unseen_where_its_line_is_bold_already_in_the_same_colour(bold, colour, unseen):
    frame = textbox(_blank_slide(), 1, 1, 4, 1)
    emphasis = Emphasis(colour)
    ink = RGBColor(0x11, 0x11, 0x11)
    para(frame, "And *so* on", 18, ink, bold=bold, first=True, emphasis=emphasis)
    assert emphasis.unseen == unseen


def _blank_slide():
    prs = Presentation()
    return prs.slides.add_slide(prs.slide_layouts[6])


@pytest.mark.parametrize(
    ("body", "unseen"),
    [
        ({"heading": "A *list*", "items": ["One"]}, ["list"]),
        ({"heading": "A list", "items": ["One *point*"]}, []),
    ],
    ids=["a heading already bold in the accent", "a point in the ink"],
)
def test_a_build_records_the_phrases_its_line_already_looked_like(ctx_factory, theme, body, unseen):
    roles = {**theme.palette.roles, "accent-1": "1F5FA8"}  # reads on white at every size
    palette = dataclasses.replace(theme.palette, roles=roles)
    ctx = ctx_factory({"bullets": body}, theme_override=dataclasses.replace(theme, palette=palette))
    get_component("bullets")(ctx)
    assert [words for s in ctx.manifest.slides[-1].shapes for words in s.unseen] == unseen
