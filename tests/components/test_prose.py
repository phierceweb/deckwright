import dataclasses

import pytest
from pptx.enum.text import PP_ALIGN

import deckwright.components  # noqa: F401 — registers the built-ins
from deckwright.errors import LayoutError
from deckwright.layouts.components import get_component


def _ctx(ctx_factory, **body):
    return ctx_factory({"title": "T", "prose": body})


@pytest.mark.parametrize("bad", [None, [], "just a string", [""], [3]])
def test_paragraphs_must_be_a_non_empty_list_of_strings(bad, ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=bad)
    with pytest.raises(LayoutError, match="non-empty list of strings"):
        get_component("prose")(ctx)


def test_too_much_copy_for_the_rect_is_refused(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["Words to wrap at the capped measure. " * 40] * 6)
    with pytest.raises(LayoutError, match="split the slide or shorten the copy"):
        get_component("prose")(ctx)


def test_the_frame_is_capped_at_the_measure_not_the_placement(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["A short paragraph."])
    get_component("prose")(ctx)
    frame = ctx.slide.shapes[0]
    assert frame.width / 914400 < ctx.body_rect.width - 1.0


def test_a_cite_adds_an_attribution_line_and_sets_the_copy_italic(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["Quoted words."], cite="A. Speaker")
    get_component("prose")(ctx)
    tf = ctx.slide.shapes[0].text_frame
    assert tf.paragraphs[-1].runs[0].text == "— A. Speaker"
    assert tf.paragraphs[0].runs[0].font.italic is True


def test_without_a_cite_the_copy_is_upright(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["Plain words."])
    get_component("prose")(ctx)
    run = ctx.slide.shapes[0].text_frame.paragraphs[0].runs[0]
    assert not run.font.italic


def test_a_prose_refusal_on_an_unmeasured_face_says_the_estimate_errs_wide(ctx_factory, theme):
    unmeasured = dataclasses.replace(theme, face="Segoe UI", heading_face="Segoe UI")
    ctx = ctx_factory(
        {"title": "T", "prose": {"paragraphs": ["Words to wrap at the capped measure. " * 40] * 6}},
        theme_override=unmeasured,
    )
    with pytest.raises(LayoutError, match=r"'Segoe UI' has no width table"):
        get_component("prose")(ctx)


def test_a_rung_sets_the_words_at_its_size_across_the_whole_placement(ctx_factory, theme):
    ctx = _ctx(ctx_factory, paragraphs=["One line under the body."], rung="lead")
    ctx.align = "center"
    get_component("prose")(ctx)
    frame = ctx.slide.shapes[0]
    assert frame.left / 914400 == pytest.approx(ctx.body_rect.left, abs=0.001)
    assert frame.width / 914400 == pytest.approx(ctx.body_rect.width, abs=0.001)
    line = frame.text_frame.paragraphs[0]
    assert line.runs[0].font.size.pt == theme.ramp["lead"].size
    assert line.alignment == PP_ALIGN.CENTER


def test_without_a_rung_align_moves_the_frame_and_not_the_words(ctx_factory, theme):
    ctx = _ctx(ctx_factory, paragraphs=["A short paragraph."])
    ctx.align = "right"
    get_component("prose")(ctx)
    frame = ctx.slide.shapes[0]
    assert (frame.left + frame.width) / 914400 == pytest.approx(ctx.body_rect.right, abs=0.001)
    line = frame.text_frame.paragraphs[0]
    assert line.runs[0].font.size.pt == theme.ramp["body"].size
    assert line.alignment in (None, PP_ALIGN.LEFT)


def test_a_rung_takes_the_weight_the_theme_gives_it(ctx_factory, theme):
    ramp = {
        **theme.ramp,
        "lead": dataclasses.replace(theme.ramp["lead"], bold=True, italic=True),
        "body": dataclasses.replace(theme.ramp["body"], bold=True),
    }
    heavy = dataclasses.replace(theme, ramp=ramp)
    for body, expected in (({"rung": "lead"}, (True, True)), ({}, (None, None))):
        ctx = ctx_factory({"prose": {"paragraphs": ["x"], **body}}, theme_override=heavy)
        get_component("prose")(ctx)
        font = ctx.slide.shapes[0].text_frame.paragraphs[0].runs[0].font
        assert (font.bold or None, font.italic or None) == expected


def test_a_cite_is_set_with_a_rung_too_and_aligned_with_the_words(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["Quoted words."], cite="A. Speaker", rung="lead")
    ctx.align = "right"
    get_component("prose")(ctx)
    words, source = ctx.slide.shapes[0].text_frame.paragraphs
    assert source.runs[0].text == "— A. Speaker"
    assert (words.runs[0].font.italic, source.alignment) == (True, PP_ALIGN.RIGHT)


def test_a_rung_the_theme_lacks_is_refused_with_the_slide_and_the_ones_it_has(ctx_factory):
    ctx = _ctx(ctx_factory, paragraphs=["x"], rung="sub")
    with pytest.raises(
        LayoutError,
        match=r"^slide 1 \(component 'prose'\): 'rung' 'sub' is not a type rung this theme has; "
        r"it has body, .*title$",
    ):
        get_component("prose")(ctx)
