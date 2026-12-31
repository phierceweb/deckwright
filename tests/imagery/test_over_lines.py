"""How display lettering is set over a picture: how far apart its rows and lines are, and what a
line break typed in one becomes."""

from __future__ import annotations

import dataclasses

import pytest
from pptx.oxml.ns import qn
from pptx.util import Centipoints, Inches, Pt

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.components._over import display_spaced
from deckwright.errors import LayoutError
from deckwright.layouts.components import get_component
from deckwright.theme.load import load_theme
from deckwright.theme.scale import Scale


@pytest.fixture
def over(ctx_factory, black_tall):
    """The text frame, and the record, of display lettering over a picture on ``base``."""

    def draw(*lines, theme=None, **image):
        theme = theme or load_theme("base")
        image = {"src": str(black_tall), "over": list(lines), "lettering": "display", **image}
        image = {key: value for key, value in image.items() if value is not None}
        ctx = ctx_factory({"image": image}, theme_override=theme)
        get_component("image")(ctx)
        slide = ctx.manifest.to_dict()["slides"][0]
        frame = [s for s in ctx.slide.shapes if s.has_text_frame and s.text_frame.text][-1]
        return frame, slide["shapes"][-1]

    return draw


def _spacing(frame):
    return [p.line_spacing for p in frame.text_frame.paragraphs]


def test_rows_of_a_line_of_40_points_and_up_are_set_1_02_of_the_size_apart(over):
    frame, record = over(
        {"text": "Look up", "rung": "display"}, {"text": "Look up", "rung": "hero"}
    )
    assert _spacing(frame) == [Centipoints(4692), Centipoints(5508)]
    assert record["line_advance"] == [1.02, 1.02]


def test_a_smaller_line_keeps_the_renderers_own_spacing(over):
    frame, record = over("Look up", {"text": "Look up", "rung": "lead"})
    assert _spacing(frame) == [None, None]
    assert record["line_advance"] == [1.2, 1.2]


@pytest.mark.parametrize(("size", "tight"), [(39.9, False), (40.0, True)])
def test_40_points_is_where_a_line_is_big(over, size, tight):
    base = load_theme("base")
    title = dataclasses.replace(base.ramp["title"], rung=size / 7.5)
    theme = dataclasses.replace(base, ramp={**base.ramp, "title": title})
    assert (_spacing(over("Look up", theme=theme)[0]) != [None]) is tight


def test_what_counts_as_big_grows_with_the_slide(over):
    """34pt at 7.5in is 45pt at 10in, where a big line starts at 53pt."""
    base = load_theme("base")
    scale = Scale(slide_w=13.333, slide_h=10.0)
    ramp = {name: dataclasses.replace(style, scale=scale) for name, style in base.ramp.items()}
    theme = dataclasses.replace(base, scale=scale, ramp=ramp)
    frame, _ = over("Look up", {"text": "Look up", "rung": "display"}, theme=theme)
    assert _spacing(frame)[0] is None and _spacing(frame)[1] is not None


def test_a_smaller_line_stands_three_quarters_of_its_size_under_a_bigger_one(over):
    frame, record = over(
        {"text": "ASTRONOMY", "rung": "caption"},
        {"text": "Look up", "rung": "display"},
        {"text": "Tonight, after ten", "rung": "lead"},
        {"text": "Look east", "rung": "lead"},
    )
    assert [p.space_after for p in frame.text_frame.paragraphs] == [0, Pt(15), 0, 0]
    assert record["space_after_pt"] == [0, 15, 0, 0]


def test_a_typed_line_break_is_a_break_in_one_paragraph_set_as_its_words_are(over):
    frame, record = over({"text": "Look up\non your *way* home\n", "rung": "display"})
    (paragraph,) = frame.text_frame.paragraphs
    assert [child.tag for child in paragraph._p] == [
        qn(f"a:{tag}") for tag in ("pPr", "r", "br", "r", "r", "r")
    ]
    assert [run.text for run in paragraph.runs] == ["Look up", "on your ", "way", " home"]
    properties = paragraph._p.find(qn("a:br")).find(qn("a:rPr"))
    assert properties.get("sz") == "4600"
    assert properties.find(qn("a:latin")).get("typeface") == "Georgia"
    assert record["lines"] == ["Look up\non your way home"]


def test_the_frame_is_as_tall_as_its_typed_rows_and_the_gap(over):
    frame, _ = over(
        {"text": "Look up\non your way home", "rung": "display"},
        {"text": "Tonight", "rung": "lead"},
    )
    # 2 x 46 x 1.02, a gap of 15, and 20 x 1.2, in points.
    assert frame.height == pytest.approx(Inches((93.84 + 15 + 24) / 72), abs=1000)


@pytest.mark.parametrize(
    ("lines", "display"),
    [
        ([(54, 55.08, 0), (46, 46.92, 0)], True),
        ([(54, 55.02, 0)], True),  # rounded by a program that saved it again
        ([(34, None, 10.5), (14, None, 0)], True),
        ([(54, None, 0), (20, None, 0)], False),
        ([(54, 54, 0)], False),
        ([(54, 55.3, 0)], False),
        ([(34, None, 25.5), (14, None, 0)], False),
        ([(34, None, 10.8), (14, None, 0)], False),
        ([(20, None, 15), (20, None, 0)], False),
        ([(14, None, 25.5), (34, None, 0)], False),
    ],
    ids=str,
)
def test_display_lettering_is_told_by_its_spacing_and_no_other(over, lines, display):
    """Each line as its size, its rows' spacing and the space under it, in points."""
    frame, _ = over(*("Look up" for _ in lines))
    for paragraph, (size, rows, gap) in zip(frame.text_frame.paragraphs, lines, strict=True):
        paragraph.runs[0].font.size = Pt(size)
        paragraph.line_spacing = rows and Pt(rows)
        paragraph.space_after = Pt(gap)
    assert display_spaced(frame.text_frame.paragraphs) is display


def test_rows_spaced_by_hand_as_a_multiple_are_not_display_lettering(over):
    frame, _ = over("Look up")
    frame.text_frame.paragraphs[0].line_spacing = 1.5
    assert display_spaced(frame.text_frame.paragraphs) is False


_DEEP = {"text": "Look up " * 30, "rung": "display"}


_GLOWS = {"lettering": None, "scrim": {"glow": True}}


@pytest.mark.parametrize("asked", [{}, _GLOWS, {**_GLOWS, "mask": "rounded"}])
def test_display_lettering_deeper_than_its_picture_is_refused(over, asked):
    with pytest.raises(
        LayoutError, match=r"the 'over' lines need \d+\.\d\din and the picture is 5"
    ):
        over(_DEEP, **asked)


@pytest.mark.parametrize(
    "image", [{}, {"scrim": False}, {"scrim": {"gradient": "bottom"}}, {"mask": "rounded"}]
)
def test_plain_lines_deeper_than_their_picture_run_past_it(over, image):
    frame, _ = over(_DEEP, lettering="plain", **image)
    assert (round(frame.top / 914400, 2), round(frame.height / 914400, 2)) == (1.98, 6.13)


@pytest.mark.parametrize(
    ("lettering", "drawn", "tall"),
    [("display", "Low|br|water", 2 * 46 * 1.02), ("plain", "Low|\n|water", 46 * 1.2)],
)
def test_a_link_typed_over_a_line_break_is_drawn_as_a_link(over, lettering, drawn, tall):
    """With its break outside the link: LibreOffice joins the words round one inside it."""
    line = {"text": "[Low\nwater](https://x.io/tides)", "rung": "display"}
    frame, record = over(line, lettering=lettering)
    paragraph = frame.text_frame.paragraphs[0]
    said = [getattr(e.find(qn("a:t")), "text", "br") for e in paragraph._p[1:]]
    assert "|".join(said) == drawn
    linked = [r.text for r in paragraph.runs if r.hyperlink.address == "https://x.io/tides"]
    assert linked == ["Low", "water"]
    assert len(list(paragraph._p.iter(qn("a:hlinkClick")))) == 2
    assert record["links"] == ["https://x.io/tides"]
    assert round(frame.height / 12700, 1) == round(tall, 1)
