"""The slide number: where it sits, what the theme may say about it, and what it is written as."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from pptx.oxml.ns import qn

from deckwright.errors import LayoutError, ThemeError
from deckwright.layouts.chrome import ChromeField, is_number
from deckwright.layouts.number import _reach, number_box, number_field, write_number
from deckwright.theme import blocks
from deckwright.theme.model import Rect


def _box(theme, cfg=None, size_pt=13.0):
    return number_box(number_field(cfg), theme.grid, size_pt=size_pt)


def test_the_number_sits_in_the_bottom_margin_under_the_first_quarter(theme):
    box = _box(theme)
    assert (box.left, box.top, box.height) == (pytest.approx(0.62), pytest.approx(7.0), 0.5)
    assert box.width == pytest.approx(3.0258, abs=1e-3)


def test_a_margin_shallower_than_the_number_grows_upward_to_hold_it(theme):
    box = _box(theme, size_pt=60.0)
    assert (box.top, box.height) == (pytest.approx(6.5), pytest.approx(1.0))


def test_columns_alone_move_the_number_along_the_margin(theme):
    box = _box(theme, {"at": {"cols": "right-half"}})
    assert box.left > 6.5
    assert (box.top, box.height) == (pytest.approx(7.0), 0.5)


def test_a_box_places_the_number_exactly(theme):
    box = _box(theme, {"at": {"box": {"x": "80%", "y": "90%", "w": "10%", "h": "5%"}}})
    assert box == Rect(
        pytest.approx(10.6664), pytest.approx(6.75), pytest.approx(1.3333), pytest.approx(0.375)
    )


def test_an_auto_box_is_one_line_deep(theme):
    box = _box(theme, {"at": {"box": {"x": "80%", "y": "90%", "w": "10%", "h": "auto"}}})
    assert box.height == pytest.approx(13 * 1.2 / 72)


def test_a_box_too_shallow_for_the_number_is_refused(theme):
    with pytest.raises(LayoutError, match=r"its box is 0\.07in tall and the number is 0\.22in"):
        _box(theme, {"at": {"box": {"x": "80%", "y": "90%", "w": "10%", "h": "1%"}}})


@pytest.mark.parametrize(
    ("cfg", "message"),
    [
        ("left", r"chrome field 'number' must be a mapping of at, align, rung, ink, got str"),
        ({"pair": "inverse"}, r"chrome field 'number': unknown key 'pair'"),
        ({"build": "last"}, r"chrome field 'number': unknown key 'build'"),
        ({"align": "middle"}, r"chrome field 'number': align must be one of left, center"),
        ({"at": {"below": "a"}}, r"chrome field 'number': unknown 'at' key 'below'.*, box$"),
    ],
)
def test_what_a_theme_may_not_say_about_the_number(cfg, message):
    with pytest.raises(LayoutError, match=message):
        number_field(cfg)


def test_the_theme_loader_keeps_the_number_beside_the_chrome_lines():
    loaded = blocks.chrome(
        {"title": {"align": "center"}, "number": {"align": "right", "ink": "ink"}},
        path=Path("t.yaml"),
    )
    assert loaded["number"] == ChromeField(align="right", ink="ink")
    assert loaded["title"] == ChromeField(align="center")


def test_the_theme_loader_names_the_theme_in_a_number_it_refuses():
    with pytest.raises(ThemeError, match=r"theme t\.yaml: chrome field 'number': unknown key"):
        blocks.chrome({"number": {"anchor": "top"}}, path=Path("t.yaml"))


def _ctx(ctx_factory, theme, *, index=7, number=None):
    live = dataclasses.replace(theme, chrome={"number": number}) if number else theme
    ctx = ctx_factory({"title": "T"}, theme_override=live)
    ctx.spec = dataclasses.replace(ctx.spec, index=index)
    return ctx


def _record(ctx, name):
    return next(r for r in ctx.manifest.slides[-1].shapes if r.name == name)


def test_the_number_is_the_slide_number_field_holding_the_slides_own_number(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme)
    write_number(ctx)
    (shape,) = [s for s in ctx.slide.shapes if is_number(s.name)]
    paragraph = shape.text_frame.paragraphs[0]._p
    (field,) = paragraph.iter(qn("a:fld"))
    assert (field.get("type"), field.findtext(qn("a:t"))) == ("slidenum", "7")
    assert paragraph.find(qn("a:r")) is None
    record = _record(ctx, "s7.chrome.number")
    assert (record.text, record.font_pt, record.fg, record.bg) == ("7", 13.0, "573C65", "FFFFFF")
    assert ctx.manifest.origin is None


def test_an_ink_the_theme_names_is_used(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme, number=ChromeField(ink="ink"))
    write_number(ctx)
    assert _record(ctx, "s7.chrome.number").fg == "2D0937"


def test_an_ink_the_theme_names_that_does_not_read_is_refused(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme, number=ChromeField(ink="line"))
    with pytest.raises(LayoutError, match=r"slide 7: the slide number is inked EDEDED from 'line'"):
        write_number(ctx)


def test_a_number_no_ink_reads_on_gets_a_plate_of_the_slides_paper(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme)
    ctx.painted.append((Rect(0.0, 6.0, 13.333, 1.5), "808080"))
    write_number(ctx)
    plate = _record(ctx, "s7.chrome.number.plate")
    record = _record(ctx, "s7.chrome.number")
    assert plate.plate
    assert (record.fg, record.bg) == ("2D0937", "FFFFFF")


def test_rows_place_the_number_in_those_rows_of_the_canvas(theme):
    box = _box(theme, {"at": {"cols": "left-half", "rows": {"from": 11, "to": 12}}})
    assert (box.top, box.height) == (pytest.approx(6.875), pytest.approx(0.625))


def test_the_number_is_centred_down_its_box(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme)
    write_number(ctx)
    (shape,) = [s for s in ctx.slide.shapes if is_number(s.name)]
    assert shape.text_frame._txBody.find(qn("a:bodyPr")).get("anchor") == "ctr"


def test_a_right_aligned_number_is_inked_for_the_ground_at_the_right_of_its_box(ctx_factory, theme):
    ctx = _ctx(ctx_factory, theme, number=ChromeField(align="right"))
    ctx.painted.append((Rect(3.3, 6.9, 0.5, 0.7), "2D0937"))
    write_number(ctx)
    assert _record(ctx, "s7.chrome.number").bg == "2D0937"


def test_a_number_keeps_its_ink_beside_a_ground_only_a_wider_face_would_reach(ctx_factory, theme):
    rung = dataclasses.replace(theme.ramp["caption"], face="Calibri")
    live = dataclasses.replace(theme, face="Georgia", ramp={**theme.ramp, "caption": rung})
    ctx = _ctx(ctx_factory, live)
    # Calibri's 7 ends at 0.715in. Georgia's, or that of a face with no table, ends at 0.753in.
    ctx.painted.append((Rect(0.73, 6.9, 0.5, 0.7), "2D0937"))
    write_number(ctx)
    assert _record(ctx, "s7.chrome.number").fg == "573C65"


@pytest.mark.parametrize(
    ("align", "left"), [("left", 0.62), ("center", 2.085292), ("right", 3.550584)]
)
def test_the_digits_reach_one_line_centred_down_the_box_at_its_alignment(align, left):
    box = Rect(0.62, 7.0, 3.02575, 0.5)
    reach = _reach(box, "7", size_pt=13.0, face="Calibri", align=align)
    assert reach == Rect(
        pytest.approx(left, abs=1e-5),
        pytest.approx(7.141667, abs=1e-5),
        pytest.approx(0.095166, abs=1e-5),
        pytest.approx(0.216667, abs=1e-5),
    )


def test_digits_wider_than_their_box_reach_no_wider_than_it():
    reach = _reach(Rect(0.62, 7.0, 0.05, 0.5), "7", size_pt=13.0, face="Calibri", align="right")
    assert (reach.left, reach.width) == (pytest.approx(0.62), pytest.approx(0.05))


def test_digits_taller_than_their_box_reach_no_taller_than_it():
    reach = _reach(Rect(0.62, 7.0, 3.0, 0.2), "7", size_pt=13.0, face="Calibri", align="left")
    assert (reach.top, reach.height) == (pytest.approx(7.0), pytest.approx(0.2))
