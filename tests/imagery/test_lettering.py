"""How lines on a picture are made to read: which ink they take, when they get a glow, and what
is recorded behind them."""

from __future__ import annotations

import json
import re
from dataclasses import replace

import pytest
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.compile import build_deck
from deckwright.components._over import over_lines, rows_of
from deckwright.errors import LayoutError
from deckwright.imagery.lettering import Ground, Row
from deckwright.imagery.sample import Outline, cells
from deckwright.layouts.components import get_component
from deckwright.qa.geometry import check_contrast
from deckwright.theme.load import load_theme
from deckwright.theme.model import Rect
from deckwright.theme.palette import Pair

_LIGHT, _DARK = "FFFFFF", "1A1D21"  # base's inverse and page inks
_LIGHTS_GROUND, _DARKS_GROUND = "12161B", "FFFFFF"


@pytest.fixture
def halves(tmp_path):
    """A 16:9 picture, black to the left of its middle and white to the right."""
    image = Image.new("RGB", (320, 180), "black")
    image.paste("white", (160, 0, 320, 180))
    image.save(tmp_path / "halves.png")
    return tmp_path / "halves.png"


@pytest.fixture
def lettered(ctx_factory):
    """The shapes and the text record of lines set over a picture on ``base``."""

    def draw(picture, *lines, background="page", anchor="top", align=None, theme=None, **image):
        ctx = ctx_factory(
            {"image": {"src": str(picture), "over": list(lines), **image}},
            theme_override=theme or load_theme("base"),
            background=background,
        )
        ctx = replace(ctx, anchor=anchor, align=align or ctx.align)
        get_component("image")(ctx)
        manifest = ctx.manifest.to_dict()
        return list(ctx.slide.shapes), manifest["slides"][0]["shapes"][-1], manifest

    return draw


@pytest.fixture
def glowing(lettered):
    """The same, with a glow asked for."""

    def draw(picture, *lines, scrim=None, **image):
        return lettered(picture, *lines, scrim={"glow": True, **(scrim or {})}, **image)

    return draw


def _plain(colour, tmp_path):
    Image.new("RGB", (320, 180), colour).save(tmp_path / "plain.png")
    return tmp_path / "plain.png"


@pytest.mark.parametrize(
    ("colour", "ink"), [("black", _LIGHT), ("white", _DARK)], ids=["dark", "light"]
)
def test_a_picture_that_carries_the_letters_gets_nothing_added(tmp_path, glowing, colour, ink):
    shapes, record, _ = glowing(_plain(colour, tmp_path), "Look up")
    assert len(shapes) == 2, "expected picture, textbox"
    assert record["fg"] == ink and "glow" not in record
    assert shapes[1]._element.findall(f".//{qn('a:glow')}") == []


def test_letters_neither_ink_carries_get_a_glow_of_their_pairs_ground_and_no_sheet(halves, glowing):
    long = "A line long enough to run right across the picture from one side of it to the other"
    shapes, record, manifest = glowing(halves, long)
    assert len(shapes) == 2, "expected picture, textbox"
    assert (record["fg"], record["bg"], record["glow"]) == (_DARK, "000000", _DARKS_GROUND)
    assert check_contrast(manifest, load_theme("base")) == []


def test_the_glow_is_on_every_run_after_its_fill_as_wide_as_the_smallest_line_sets(halves, glowing):
    shapes, _, _ = glowing(
        halves,
        {"text": "Look *up*\non your way [home](https://example.com/home)", "rung": "display"},
        {"text": "A second line, and a long one, so that it runs right across", "rung": "lead"},
        {"text": "A third", "rung": "title"},
    )
    paragraphs = shapes[1].text_frame.paragraphs
    assert [len(p.runs) for p in paragraphs] == [4, 1, 1]
    for paragraph in paragraphs:
        for run in paragraph.runs:
            fill, effects = run._r.rPr[:2]
            assert (fill.tag, effects.tag) == (qn("a:solidFill"), qn("a:effectLst"))
            (halo,) = effects
            assert (halo.tag, halo.get("rad")) == (qn("a:glow"), "76200")  # 0.30 of 20pt
            (shade,) = halo
            assert shade.get("val") == _DARKS_GROUND
            assert shade.find(qn("a:alpha")).get("val") == "85000"


@pytest.mark.parametrize(("align", "ink"), [("left", _LIGHT), ("right", _DARK)])
def test_a_line_is_read_against_the_pixels_under_its_own_words(halves, glowing, align, ink):
    """The other half of the picture would fail either ink."""
    _, record, _ = glowing(halves, {"text": "Look up", "align": align})
    assert record["fg"] == ink and "glow" not in record


def _banded(tmp_path, box):
    """A white picture with ``box`` of it black."""
    image = Image.new("RGB", (320, 180), "white")
    image.paste("black", box)
    image.save(tmp_path / "banded.png")
    return tmp_path / "banded.png"


@pytest.mark.parametrize("where", [{"align": "center"}, {}], ids=["its own", "the placement's"])
def test_a_centred_line_is_read_in_the_middle_of_the_picture(tmp_path, glowing, where):
    middle = _banded(tmp_path, (110, 0, 210, 180))
    placed = "left" if where else "center"
    shapes, record, _ = glowing(middle, {"text": "Look up", **where}, align=placed)
    assert (record["fg"], record["bg"]) == (_LIGHT, "000000") and "glow" not in record
    assert shapes[1].text_frame.paragraphs[0]._p.pPr.get("algn") == "ctr"


def test_lines_anchored_in_the_middle_are_read_there(tmp_path, glowing):
    across = _banded(tmp_path, (0, 70, 320, 110))
    (drawn, words), record, _ = glowing(across, "Look up", anchor="middle")
    assert (record["fg"], record["bg"]) == (_LIGHT, "000000") and "glow" not in record
    assert words.top + words.height / 2 == pytest.approx(drawn.top + drawn.height / 2, abs=9525)


def test_a_line_keeps_the_weight_and_slope_of_its_rung(tmp_path, lettered):
    theme = load_theme("base")
    lead = replace(theme.ramp["lead"], bold=True, italic=True)
    theme = replace(theme, ramp={**theme.ramp, "lead": lead}, built_in=False)
    shapes, _, _ = lettered(
        _plain("black", tmp_path), "Look up", {"text": "Tonight", "rung": "lead"}, theme=theme
    )
    up, tonight = (p.runs[0].font for p in shapes[1].text_frame.paragraphs)
    assert (tonight.bold, tonight.italic) == (True, True)
    assert not up.italic


def test_one_row_short_of_its_own_ratio_puts_the_glow_on_every_line(tmp_path, glowing):
    """White on 8A8A8A is 3.45:1: enough at 34pt, and short of the 4.5:1 that 14pt needs."""
    grey, pair = _plain("#8A8A8A", tmp_path), {"pair": "inverse"}
    _, alone, _ = glowing(grey, "Look up", scrim=pair)
    shapes, both, _ = glowing(grey, "Look up", {"text": "Tonight", "rung": "caption"}, scrim=pair)
    assert "glow" not in alone and both["glow"] == _LIGHTS_GROUND
    assert both["font_pt"] == 14, "the size `contrast` holds the recorded colour to"
    glowing = [bool(p._p.findall(f".//{qn('a:glow')}")) for p in shapes[1].text_frame.paragraphs]
    assert glowing == [True, True]


def _alpha(sheet):
    (alpha,) = sheet._element.iter(qn("a:alpha"))
    return int(alpha.get("val"))


@pytest.mark.parametrize(
    "scrim",
    [{}]
    + [
        {"scrim": given}
        for given in (
            *(True, {}, {"opacity": "auto"}, {"gradient": "none"}),
            *({"pair": "inverse"}, {"glow": False}),
        )
    ],
    ids=str,
)
def test_words_get_a_sheet_over_the_whole_picture_as_opaque_as_they_need(tmp_path, lettered, scrim):
    """Half of 12161B over white is the least that gives white letters the 3:1 of 34pt."""
    shapes, record, manifest = lettered(_plain("white", tmp_path), "Look up", **scrim)
    assert len(shapes) == 3, "expected picture, sheet, textbox"
    assert (shapes[1].width, shapes[1].height) == (shapes[0].width, shapes[0].height)
    assert _alpha(shapes[1]) == 50_000
    assert (record["fg"], record["bg"]) == (_LIGHT, "888A8D") and "glow" not in record
    assert check_contrast(manifest, load_theme("base")) == []


def test_a_named_pair_is_the_sheets_colour_and_the_letters(tmp_path, lettered):
    scrim = {"pair": "page"}
    shapes, record, _ = lettered(_plain("black", tmp_path), "Look up", scrim=scrim)
    assert (record["fg"], record["bg"], _alpha(shapes[1])) == (_DARK, "737373", 45_000)


def test_a_picture_that_carries_the_default_letters_gets_no_sheet(tmp_path, lettered):
    shapes, record, _ = lettered(_plain("black", tmp_path), "Look up")
    assert len(shapes) == 2 and (record["fg"], record["bg"]) == (_LIGHT, "000000")


def test_the_default_sheet_is_held_to_the_smallest_lines_ratio(tmp_path, lettered):
    small = {"text": "Tonight", "rung": "caption"}
    shapes, record, _ = lettered(_plain("white", tmp_path), "Look up", small)
    assert (record["bg"], _alpha(shapes[1])) == ("717376", 60_000)


@pytest.mark.parametrize("lettering", ["plain", "display"])
def test_the_default_sheet_is_solved_for_the_band_the_words_stand_in(halves, lettered, lettering):
    """The words are on the black half, and the white one beside them is in their band."""
    shapes, record, _ = lettered(halves, "Look up", lettering=lettering)
    assert (record["bg"], _alpha(shapes[1])) == ("888A8D", 50_000)


def test_the_default_sheet_reads_nothing_under_the_picture(tmp_path, lettered, monkeypatch):
    def unread(*_, **__):
        raise AssertionError("read what lies under the picture")

    monkeypatch.setattr("deckwright.components.image.beneath", unread)
    monkeypatch.setattr(Ground, "beside", unread)
    clear = tmp_path / "clear.png"
    Image.new("RGBA", (320, 180), (255, 255, 255, 0)).save(clear)
    for mask, slide, behind in (("none", "page", "888A8D"), ("circle", "inverse", "12161B")):
        _, record, _ = lettered(clear, "Look up", mask=mask, background=slide)
        assert (record["fg"], record["bg"]) == (_LIGHT, behind)


def test_words_a_deep_inset_sets_past_the_picture_are_recorded_on_the_slide(tmp_path):
    """Below a strip of a picture, where its sheet does not reach."""
    _plain("black", tmp_path)
    spec = tmp_path / "strip.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Strip\nout: Strip.pptx\n---\nplace:\n"
        "  - at: {box: {x: 10%, y: 20%, w: 80%, h: 15%}}\n"
        "    image: {src: plain.png, alt: A strip, inset: 0.2, over: [Look up]}\n"
    )
    shapes = json.loads(build_deck(spec).manifest.read_text())["slides"][0]["shapes"]
    (words,) = [s for s in shapes if s.get("lines") == ["Look up"]]
    assert words["box"]["y"] > 0.35 * 7.5 and words["bg"] == "FFFFFF"


_TITLED = """theme: base
title: Titled
out: Titled.pptx
---
title: A title in a named ink
chrome: {title: {ink: surface}}
place:
  - at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}
    bleed: true
    anchor: bottom
    image: {src: plain.png, alt: A white sheet, SCRIMover: [Look up]}
"""


def test_a_title_over_the_picture_stands_on_the_default_sheet(tmp_path):
    """White on white where the words glow, so the build refuses it."""
    _plain("white", tmp_path)
    spec = tmp_path / "titled.deck.yaml"
    spec.write_text(_TITLED.replace("SCRIM", ""))
    shapes = json.loads(build_deck(spec).manifest.read_text())["slides"][0]["shapes"]
    (title,) = [s for s in shapes if s["name"] == "s1.chrome.title"]
    assert title["bg"] == "888A8D"
    spec.write_text(_TITLED.replace("SCRIM", "scrim: {glow: true}, "))
    with pytest.raises(LayoutError, match="chrome 'title' is inked F2F4F7 from 'surface'"):
        build_deck(spec)


@pytest.mark.parametrize("scrim", [{"opacity": 0.5}, {"opacity": 0}, {"gradient": "top"}], ids=str)
def test_a_glow_beside_a_sheet_is_refused(tmp_path, glowing, scrim):
    with pytest.raises(LayoutError, match="drop those for the glow, or drop 'glow' for the sheet"):
        glowing(_plain("white", tmp_path), "Look up", scrim=scrim)


@pytest.mark.parametrize("scrim", [{"opacity": "auto"}, {"gradient": "none"}], ids=str)
def test_a_glow_beside_a_sheet_that_is_none_is_drawn(tmp_path, glowing, scrim):
    shapes, record, _ = glowing(_plain("white", tmp_path), "Look up", scrim=scrim)
    assert len(shapes) == 2 and record["fg"] == _DARK


def test_lettering_asks_nothing_of_a_picture_with_no_lines(ctx_factory, tmp_path):
    image = {"src": str(_plain("white", tmp_path)), "lettering": "display", "mask": "circle"}
    ctx = ctx_factory({"image": image})
    get_component("image")(ctx)
    assert len(list(ctx.slide.shapes)) == 1


def test_a_glow_on_a_picture_with_no_lines_is_refused(ctx_factory, tmp_path):
    image = {"src": str(_plain("white", tmp_path)), "scrim": {"glow": True}}
    with pytest.raises(LayoutError, match="goes round the 'over' lines of an 'image'"):
        get_component("image")(ctx_factory({"image": image}))


def test_a_named_pair_gives_its_ink_and_its_ground_to_the_glow(tmp_path, glowing):
    _, record, _ = glowing(_plain("black", tmp_path), "Look up", scrim={"pair": "page"})
    assert (record["fg"], record["bg"], record["glow"]) == (_DARK, "000000", _DARKS_GROUND)


def test_a_stated_opacity_lays_a_sheet_over_the_whole_picture_with_no_glow(tmp_path, lettered):
    shapes, record, _ = lettered(_plain("white", tmp_path), "Look up", scrim={"opacity": 0.5})
    assert len(shapes) == 3, "expected picture, sheet, textbox"
    assert (shapes[1].width, shapes[1].height) == (shapes[0].width, shapes[0].height)
    # Half of 12161B over half of white.
    assert (record["fg"], record["bg"]) == (_LIGHT, "888A8D") and "glow" not in record


def test_a_gradient_is_solved_across_the_picture_beside_the_words(halves, lettered):
    """White at the right of the band is reached by a sheet though the words stand on black."""
    shapes, record, _ = lettered(halves, "Look up", align="left", scrim={"gradient": "top"})
    assert len(shapes) == 3 and record["bg"] != "000000"


def test_a_bottom_gradient_is_solved_where_the_lines_sit_in_its_fade(tmp_path, lettered):
    """A line in the upper third of the picture is past what a `bottom` fade can carry."""
    white = _plain("white", tmp_path)
    with pytest.raises(LayoutError, match="toward the bottom edge"):
        lettered(white, "Look up", scrim={"gradient": "bottom"})


def test_a_gradients_opacity_is_the_most_any_row_needs(tmp_path, lettered):
    """The lower row, in less of a `top` gradient's reach, is the one that sets it."""
    white, line = _plain("white", tmp_path), {"text": "Look up", "rung": "lead"}

    def peak(*lines):
        shapes, record, _ = lettered(white, *lines, scrim={"gradient": "top"})
        alphas = [int(a.get("val")) for a in shapes[1]._element.iter(qn("a:alpha"))]
        return max(alphas), record["bg"]

    (one, _), (two, bg) = peak(line), peak(line, line)
    assert two > one
    assert int(bg[:2], 16) < 0x95  # white on 949494 is the 3:1 a 20pt line needs


def test_a_gradient_holds_a_small_line_to_its_own_ratio(tmp_path, lettered):
    """The caption is the last row, so the sheet is solved for it, and it needs 4.5:1."""
    white = _plain("white", tmp_path)
    lines = [{"text": "Look up", "rung": "lead"}, {"text": "A credit", "rung": "caption"}]
    record = lettered(white, *lines, scrim={"gradient": "top"})[1]
    assert int(record["bg"][:2], 16) <= 0x76  # white on 767676 is 4.54:1, and on 777777 is 4.48


_FADED = """theme: base
title: Faded
out: Faded.pptx
---
place:
  - at: {{box: {{x: 10%, y: 20%, w: 80%, h: {depth}%}}}}
    image: {{src: plain.png, alt: A white sheet, scrim: {{gradient: top}}, over: [{lines}]}}
"""


@pytest.mark.parametrize(
    ("lines", "depth", "peak", "tall", "ground"),
    [
        (
            "Look up, {text: Tonight, rung: lead}, {text: A credit, rung: caption}",
            *(50, 98_540, (34 + 20 + 14) * 1.2, "717376"),
        ),
        (
            '"Look up\\nat the sky", {text: Tonight, rung: lead}',
            *(40, 84_905, (34 + 20) * 1.2, "888A8D"),
        ),
    ],
    ids=["sizes", "typed-break"],
)
def test_a_fade_is_solved_for_lines_set_with_nothing_between_them(
    tmp_path, lines, depth, peak, tall, ground
):
    """Each at the renderer's own spacing, and no room given to a typed break."""
    _plain("white", tmp_path)
    spec = tmp_path / "faded.deck.yaml"
    spec.write_text(_FADED.format(lines=lines, depth=depth))
    built = build_deck(spec)
    _, sheet, words = Presentation(str(built.deck)).slides[0].shapes
    record = json.loads(built.manifest.read_text())["slides"][0]["shapes"][-1]
    assert max(int(a.get("val")) for a in sheet._element.iter(qn("a:alpha"))) == peak
    assert words.height == pytest.approx(tall / 72 * 914_400, abs=1000)
    assert {p.space_after for p in words.text_frame.paragraphs} == {0}
    assert record["bg"] == ground and "line_advance" not in record


_FADE = {"gradient": "top"}


@pytest.mark.parametrize(
    ("image", "plain"),
    [
        ({"scrim": _FADE}, True),
        ({"scrim": {"gradient": "top", "opacity": 0.9}}, True),
        *(({"mask": mask}, True) for mask in ("circle", "rounded")),
        ({"mask": "circle", "scrim": False}, True),
        ({"mask": "circle", "scrim": {"opacity": 0.9}}, True),
        ({}, True),
        ({"lettering": "plain"}, True),
        ({"scrim": False}, True),
        ({"scrim": {"opacity": 0.9}}, True),
        ({"scrim": {"glow": True}}, False),
        ({"scrim": {"glow": True}, "lettering": "display"}, False),
        ({"mask": "circle", "scrim": {"glow": True}}, False),
        ({"mask": "circle", "scrim": {"glow": True}, "lettering": "display"}, False),
        ({"lettering": "display"}, False),
        ({"lettering": "display", "scrim": False}, False),
        ({"lettering": "display", "scrim": {"opacity": 0.9}}, False),
    ],
    ids=str,
)
def test_lines_are_set_plain_but_for_a_glow_or_display_lettering(tmp_path, lettered, image, plain):
    """In the heading face, bold, a typed break left in its run, nothing between two lines."""
    lines = [{"text": "Look\nup", "rung": "hero"}, {"text": "Low", "rung": "lead"}]
    shapes, record, _ = lettered(_plain("black", tmp_path), *lines, **image)
    big, small = shapes[-1].text_frame.paragraphs
    (face, bold) = ("Helvetica", True) if plain else ("Georgia", False)
    assert {(run.font.name, run.font.bold) for run in big.runs} == {(face, bold)}
    assert (small.runs[0].font.name, small.runs[0].font.bold) == ("Helvetica", False)
    assert (big._p.find(qn("a:br")) is None) is plain
    assert big.space_after.pt == (0 if plain else 15)
    assert (big.line_spacing is None) is plain
    assert ("line_advance" in record) is not plain and ("space_after_pt" in record) is not plain


@pytest.mark.parametrize(
    ("image", "instead"),
    [
        (
            {"lettering": "display", "scrim": _FADE},
            "drop 'gradient' for an even sheet, or drop 'lettering'",
        ),
        *(
            (
                {"lettering": "display", "mask": mask, **scrim},
                "write 'scrim: {glow: true}' for display lettering there, or drop 'lettering'",
            )
            for mask, scrim in (
                ("circle", {}),
                ("rounded", {"scrim": False}),
                ("rounded", {"scrim": _FADE}),
            )
        ),
        (
            {"lettering": "plain", "scrim": {"glow": True}},
            "drop 'lettering: plain' to keep the glow, or drop 'glow'",
        ),
        ({"lettering": "serif"}, "lettering must be one of plain, display, got 'serif'"),
    ],
    ids=str,
)
def test_lettering_a_picture_cannot_be_given_is_refused_with_what_to_write(
    tmp_path, lettered, image, instead
):
    with pytest.raises(LayoutError, match=re.escape(instead)):
        lettered(_plain("white", tmp_path), "Look up", **image)


@pytest.mark.parametrize(("lettering", "behind"), [("plain", "888A8D"), ("display", "090B0E")])
def test_a_stated_sheet_is_read_under_the_band_of_plain_lines_and_the_words_of_display_ones(
    halves, lettered, lettering, behind
):
    """Half of 12161B over white, which the band holds beside words that stand on black."""
    image = {"scrim": {"opacity": 0.5}, "lettering": lettering}
    assert lettered(halves, "Look up", align="left", **image)[1]["bg"] == behind


def test_a_line_set_plain_is_as_deep_as_the_words_its_link_shows(tmp_path, lettered):
    linked = f"[Look up](https://example.com/{'tides/' * 40})"
    white = _plain("white", tmp_path)
    boxes = [lettered(white, words, scrim=_FADE)[0][-1] for words in ("Look up", linked)]
    assert boxes[0].height == boxes[1].height


@pytest.mark.parametrize("named", ["base", "brand"])
def test_a_brands_own_face_is_kept_where_lines_are_set_plain(tmp_path, lettered, named):
    """A theme file of its own, though it has the built-in one's name."""
    path = tmp_path / f"{named}.theme.yaml"
    path.write_text(
        f"name: {named}\ntype: {{ramp: {{hero: {{pt: 54, face: Futura, bold: false}}}}}}\n"
    )
    line = {"text": "Look up", "rung": "hero"}
    shapes = lettered(_plain("black", tmp_path), line, mask="circle", theme=load_theme(path))[0]
    font = shapes[-1].text_frame.paragraphs[0].runs[0].font
    assert (font.name, font.bold) == ("Futura", False)


@pytest.mark.parametrize("edge", ["top", "bottom"])
def test_the_sheet_drawn_carries_the_row_farthest_into_its_fade(tmp_path, lettered, edge):
    """Read from the shapes: the sheet's alpha where the words end, on the side it fades to."""
    lines = [{"text": "Look up", "rung": "lead"}] * 3
    white = _plain("white", tmp_path)
    shapes, _, _ = lettered(white, *lines, scrim={"gradient": edge}, anchor=edge)
    _, sheet, words = shapes
    first, last = (int(a.get("val")) / 100_000 for a in sheet._element.iter(qn("a:alpha")))
    assert (last if edge == "top" else first) == 0 and max(first, last) > 0.6
    end = words.top + (words.height if edge == "top" else 0)
    alpha = first + (last - first) * (end - sheet.top) / sheet.height
    # 12161B over white, channel by channel, then WCAG's luminance.
    channels = [255 + (c - 255) * alpha for c in (0x12, 0x16, 0x1B)]
    linear = [((c / 255 + 0.055) / 1.055) ** 2.4 for c in channels]
    luminance = sum(w * c for w, c in zip((0.2126, 0.7152, 0.0722), linear, strict=True))
    assert 1.05 / (luminance + 0.05) >= 3.0


@pytest.mark.parametrize(
    ("slide", "colour", "ink", "behind"),
    [("inverse", "white", _LIGHT, "FFFFFF"), ("page", "black", _DARK, "000000")],
)
def test_a_scrim_turned_off_leaves_the_slides_own_ink_on_the_bare_picture(
    tmp_path, lettered, slide, colour, ink, behind
):
    shapes, record, _ = lettered(_plain(colour, tmp_path), "Look up", scrim=False, background=slide)
    assert len(shapes) == 2
    assert (record["fg"], record["bg"]) == (ink, behind) and "glow" not in record


def test_a_picture_with_a_scrim_and_no_words_is_covered_whole(ctx_factory, tmp_path):
    image = {"src": str(_plain("white", tmp_path)), "scrim": True}
    ctx = ctx_factory({"image": image}, theme_override=load_theme("base"))
    get_component("image")(ctx)
    picture, sheet = ctx.slide.shapes
    assert (sheet.width, sheet.height) == (picture.width, picture.height)
    (alpha,) = sheet._element.iter(qn("a:alpha"))
    assert alpha.get("val") == "60000"  # the least that gives white type 4.5:1 on white


def test_the_first_pair_is_taken_where_two_stand_off_equally():
    grey = _ground((4.5, (119, 119, 119)))
    pairs = [Pair(fg="FFFFFF", bg="111111"), Pair(fg="FFFFFF", bg="222222")]
    assert grey.glowing(pairs).glow == "111111"
    assert grey.glowing(pairs[::-1]).glow == "222222"


def _ground(*rows):
    """Rows of a ratio each needs, on one colour each."""
    return Ground(
        tuple((Row(Rect(0, 0, 1, 1), needs), (cell,)) for needs, cell in rows), Rect(0, 0, 9, 9)
    )


_WHITE_ON_DARK = Pair(fg="FFFFFF", bg="000000")


def test_the_colour_recorded_is_one_contrast_can_hold_to_the_smallest_line():
    """3.45:1 under a headline that needs 3:1 is sound, and would be reported at 4.5:1."""
    sound = _ground((3.0, (138, 138, 138)), (4.5, (90, 90, 90)), (4.5, (0, 0, 0)))
    assert sound.glowing([_WHITE_ON_DARK]).bg == "5A5A5A"


def test_the_colour_recorded_where_a_row_falls_short_is_the_one_it_falls_short_on():
    short = _ground((3.0, (200, 200, 200)), (4.5, (0, 0, 0)))
    assert short.bare("FFFFFF").bg == "C8C8C8"


def test_each_rows_box_is_its_own_words_with_a_little_round_them(ctx_factory):
    ctx = ctx_factory(
        {
            "image": {
                "over": [
                    {"text": "Look up\nto the sky", "rung": "display", "align": "right"},
                    {"text": "word " * 40, "rung": "lead"},
                ]
            }
        },
        theme_override=load_theme("base"),
    )
    frame = Rect(1.0, 1.0, 8.0, 4.0)
    up, sky, wrapped = rows_of(ctx, over_lines(ctx, where="here"), frame)
    row = 46 * 1.02 / 72
    assert (up.rect.top, up.rect.height) == pytest.approx((1 - 0.12, row + 0.24))
    assert sky.rect.top == pytest.approx(up.rect.top + row)
    assert up.rect.right == sky.rect.right == pytest.approx(9.12)
    assert 1.5 < up.rect.width < sky.rect.width < 5
    assert (wrapped.rect.left, wrapped.rect.width) == pytest.approx((0.88, 8.24))
    # Under two display rows and a gap of 0.75 of 20pt.
    assert wrapped.rect.top == pytest.approx(1 + 2 * row + 15 / 72 - 0.12)
    assert wrapped.rect.height > 2 * 24 / 72
    assert (up.required, wrapped.required) == (3.0, 3.0)


_ROW = 34 * 1.2 / 72


@pytest.fixture
def boxes(ctx_factory):
    def make(*said, width, anchor="top", height=3 * _ROW):
        ctx = ctx_factory({"image": {"over": list(said)}}, theme_override=load_theme("base"))
        ctx = replace(ctx, anchor=anchor)
        rows = rows_of(ctx, over_lines(ctx, where="here"), Rect(1.0, 1.0, width, height))
        return [[(w.left, w.top, w.width, w.height) for w in row.words] for row in rows]

    return make


@pytest.mark.parametrize(
    ("align", "lefts"),
    [
        ("left", (1.0, 1.0, 1.0)),
        ("center", (1.129, 1.689, 2.165)),
        ("right", (1.258, 2.377, 3.331)),
    ],
)
def test_a_line_that_wraps_has_a_box_for_each_row_of_its_words(boxes, align, lefts):
    ((one, two, three),) = boxes(
        {"text": "Words that run to both its edges", "align": align}, width=3.75
    )
    assert (one[0], two[0], three[0]) == pytest.approx(lefts, abs=0.002)
    assert (one[2], two[2], three[2]) == pytest.approx((3.492, 2.373, 1.419), abs=0.002)
    assert (one[1], two[1], three[1]) == pytest.approx((1.0, 1.0 + _ROW, 1.0 + 2 * _ROW))
    assert one[3] == two[3] == three[3] == pytest.approx(_ROW)


@pytest.mark.parametrize(("anchor", "down"), [("top", 0.0), ("middle", 0.5), ("bottom", 1.0)])
def test_words_that_take_fewer_rows_than_they_are_given_stand_at_their_anchor(boxes, anchor, down):
    """The line is given three rows and drawn in two, the second as wide as the frame."""
    first, last = boxes(
        "Words that run to both its edges",
        {"text": "B", "rung": "lead"},
        width=3.8,
        anchor=anchor,
        height=3 * _ROW + 15 / 72 + 20 * 1.2 / 72,
    )
    assert [box[1] for box in first] == pytest.approx([1 + down * _ROW, 1 + (down + 1) * _ROW])
    assert first[1][2] == pytest.approx(3.8)
    assert last[0][1] == pytest.approx(1 + (down + 2) * _ROW + 15 / 72)


def test_a_line_in_one_row_is_as_wide_as_all_its_spaces(boxes):
    (((_, _, close, _),), ((_, _, wide, _),)) = boxes("Look up", "Look          up", width=8.0)
    assert wide - close == pytest.approx(9 * 0.278 * 1.04 * 34 / 72, abs=0.02)


def test_a_line_held_to_two_rows_is_read_across_the_frame_though_it_is_drawn_in_one(ctx_factory):
    ctx = ctx_factory(
        {"image": {"over": ["Look up to the sky at night"]}}, theme_override=load_theme("base")
    )
    (row,) = rows_of(ctx, over_lines(ctx, where="here"), Rect(1.0, 1.0, 6.03, 2 * _ROW))
    assert len(row.words) == 1
    assert (row.rect.width, row.rect.height) == pytest.approx((6.27, 2 * _ROW + 0.24))


def test_a_blank_row_is_not_read(ctx_factory):
    ctx = ctx_factory(
        {"image": {"over": ["Look up\n\non your way"]}}, theme_override=load_theme("base")
    )
    rows = rows_of(ctx, over_lines(ctx, where="here"), Rect(1.0, 1.0, 8.0, 4.0))
    assert len(rows) == 2
    assert rows[1].rect.top - rows[0].rect.top == pytest.approx(2 * 34 * 1.2 / 72)


def test_a_line_of_nothing_but_a_space_is_drawn_as_any_other(tmp_path, glowing):
    shapes, record, _ = glowing(_plain("white", tmp_path), " ")
    assert len(shapes) == 2 and record["bg"] == "FFFFFF"


_CORNER = {"align": "left", "inset": 0.0, "mask": "circle"}  # clear of the circle, by the top left


@pytest.mark.parametrize("focus", [{}, {"focus": [1, 0.5]}], ids=["centred", "focused"])
@pytest.mark.parametrize(
    ("picture", "background", "outside", "inside"),
    [
        ("white", "inverse", (_LIGHT, "12161B"), (_DARK, "FFFFFF")),
        ("black", "page", (_DARK, "FFFFFF"), (_LIGHT, "000000")),
    ],
    ids=["dark-slide", "light-slide"],
)
def test_words_beside_a_round_picture_are_read_on_the_slide_and_on_it_on_the_picture(
    tmp_path, glowing, picture, background, outside, inside, focus
):
    source = _plain(picture, tmp_path)
    _, corner, _ = glowing(source, "A", background=background, **_CORNER, **focus)
    _, middle, _ = glowing(
        source, "A", background=background, anchor="middle", align="center", mask="circle", **focus
    )
    assert (corner["fg"], corner["bg"]) == outside and "glow" not in corner
    assert (middle["fg"], middle["bg"]) == inside and "glow" not in middle


@pytest.mark.parametrize(
    ("scrim", "glows"),
    [({}, {_LIGHTS_GROUND, _DARKS_GROUND}), ({"scrim": {"pair": "page"}}, {_DARKS_GROUND})],
    ids=["either", "named"],
)
def test_words_across_the_edge_of_a_round_picture_are_read_on_both(tmp_path, glowing, scrim, glows):
    """Dark letters read on the white picture and not on the dark slide beside it, so they glow."""
    long = "A line that runs from the slide on to the picture"
    _, record, _ = glowing(
        _plain("white", tmp_path), long, background="inverse", mask="circle", inset=0.0, **scrim
    )
    assert record["glow"] in glows


@pytest.mark.parametrize(
    ("window", "radius", "clear"),
    [
        ((1 - 9 / 16, 0.0, 1.0, 1.0), 0.5, 1 - 3.14159 / 4),
        ((1 - 9 / 16, 0.0, 1.0, 1.0), 0.25, (4 - 3.14159) / 16),
        ((0.0, 0.0, 1.0, 1.0), 0.25, (4 - 3.14159) / 16 * 9 / 16),
        ((0.0, 0.0, 1.0, 1.0), 0.0, 0.0),
    ],
    ids=["circle", "square", "oblong", "none"],
)
def test_an_outline_leaves_the_area_of_its_shape(tmp_path, window, radius, clear):
    """Read whole, from a white 16:9 picture over black."""
    outline = Outline(window, radius)
    read = cells(_plain("white", tmp_path), window, base="000000", outline=outline)
    assert sum(255 - r for r, _, _ in read) / (255 * len(read)) == pytest.approx(clear, abs=0.01)


@pytest.mark.parametrize("part", [(0, 0, 1, 1), (0.5, 0.5, 1, 1), (0.6, 0.0, 1, 0.4)])
@pytest.mark.parametrize("size", [(1, 256), (256, 1), (1, 1), (3, 2), (40, 30), (480, 270)])
def test_a_circle_is_cut_from_a_source_of_any_size(tmp_path, size, part):
    """The middle square of a white source over black, read whole or toward a corner."""
    Image.new("RGB", size, "white").save(tmp_path / "plain.png")
    across, down = (min(size) / side for side in size)
    left, top = (1 - across) / 2, (1 - down) / 2
    square = (left, top, left + across, top + down)
    x0, y0, x1, y1 = part
    window = (left + x0 * across, top + y0 * down, left + x1 * across, top + y1 * down)
    read = cells(tmp_path / "plain.png", window, base="000000", outline=Outline(square, 0.5))
    clear = {0: 0.2146, 0.5: 0.2146, 0.6: 0.3312}[x0]
    assert sum(255 - r for r, _, _ in read) / (255 * len(read)) == pytest.approx(clear, abs=0.03)


@pytest.mark.parametrize(("size", "part"), [((6, 2), (0, 0, 1, 1)), ((2, 6), (0, 0.5, 1, 1))])
def test_round_ends_are_cut_from_a_small_oblong_source(tmp_path, size, part):
    """Two quarter circles or four, each the source's short side across, off a white oblong."""
    Image.new("RGB", size, "white").save(tmp_path / "plain.png")
    outline = Outline((0.0, 0.0, 1.0, 1.0), 0.5)
    read = cells(tmp_path / "plain.png", part, base="000000", outline=outline)
    clear = sum(255 - r for r, _, _ in read) / (255 * len(read))
    assert clear == pytest.approx(0.2146 / 3, abs=0.01)


def test_a_small_source_keeps_its_pixels_in_place_under_a_mask(tmp_path):
    """Three pixels of its lower row, read as a strip three times as wide as it is deep."""
    image = Image.new("L", (4, 2), 0)
    image.putdata([10, 20, 30, 40, 50, 90, 130, 170])
    image.convert("RGB").save(tmp_path / "steps.png")
    window = (0.25, 0.5, 1.0, 1.0)
    read = cells(tmp_path / "steps.png", window, base="000000", outline=Outline(window, 0.0))
    assert len(read) == 64 * 21
    row = [grey for grey, _, _ in read[64 * 10 : 64 * 11]]
    assert (row[0], row[20], row[22], row[41], row[43], row[63]) == (90, 90, 130, 130, 170, 170)


@pytest.mark.parametrize(("radius", "ink"), [(0.5, _LIGHT), (0.0, _DARK)])
def test_a_rounded_picture_is_cut_by_its_radius(tmp_path, glowing, radius, ink):
    corner = {**_CORNER, "mask": "rounded", "radius": radius}
    _, record, _ = glowing(_plain("white", tmp_path), "A", background="inverse", **corner)
    assert record["fg"] == ink


@pytest.mark.parametrize(
    ("scrim", "slide", "ink"),
    [
        *((scrim, "page", _LIGHT) for scrim in (True, {"opacity": 0}, {"gradient": "top"})),
        *((False, slide, ink) for slide, ink in (("page", _DARK), ("inverse", _LIGHT))),
    ],
)
def test_lines_on_a_round_picture_are_read_against_the_picture(
    tmp_path, lettered, scrim, slide, ink
):
    """What shows past the curve of a black picture is not what its lines are held to."""
    black = _plain("black", tmp_path)
    _, record, _ = lettered(black, "A", background=slide, **_CORNER, scrim=scrim)
    assert (record["fg"], record["bg"]) == (ink, "000000")
