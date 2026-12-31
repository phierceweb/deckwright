"""What a round picture's cut-away corners show: the slide as it lies under the picture."""

from __future__ import annotations

import json
from dataclasses import replace
from itertools import groupby

import pytest
from PIL import Image
from pptx.dml.color import RGBColor

import deckwright.components.image as component
from deckwright.compile import build_deck
from deckwright.imagery.backdrop import Backdrop
from deckwright.imagery.beneath import beneath
from deckwright.imagery.fit import ImageFit
from deckwright.theme import load_theme
from deckwright.theme.model import Rect

_LIGHT, _DARK = "FFFFFF", "1A1D21"  # base's inverse and page inks
_PAPER = (18, 22, 27)  # base's inverse ground
_CANVAS = Rect(0.0, 0.0, 13.3333, 7.5)

SPEC = """theme: base
title: Beneath
out: out/Beneath.pptx
---
title: A
background: {background}
place:
{under}
  - at: {{box: {{x: {x}%, y: 30%, w: 30%, h: 50%}}}}
    align: {align}
    anchor: {at}
    bleed: true
    image: {{src: {top}, alt: A, inset: {inset}, mask: {mask}, scrim: {scrim}, over: [{over}]}}
"""


@pytest.fixture
def build(tmp_path):
    for name in ("white", "black"):
        Image.new("RGB", (320, 180), name).save(tmp_path / f"{name}.png")
    halves = Image.new("RGB", (320, 180), "black")
    halves.paste("white", (160, 0, 320, 180))
    halves.save(tmp_path / "halves.png")

    def make(
        under,
        *,
        top="white.png",
        background="page",
        mask="circle",
        scrim="{glow: true}",
        over="B",
        at="top",
        inset=0.0,
        x=40,
    ):
        spec = tmp_path / "beneath.deck.yaml"
        placed = "\n".join(f"  - {{bleed: true, {each}}}" for each in under)
        spec.write_text(
            SPEC.format(
                under=placed,
                top=top,
                background=background,
                mask=mask,
                scrim=scrim,
                over=over,
                at=at,
                inset=inset,
                x=x,
                align="left" if at == "top" else "center",
            )
        )
        shapes = json.loads(build_deck(spec).manifest.read_text())["slides"][0]["shapes"]
        said = [(s, "".join(s.get("lines") or [s.get("text") or ""])) for s in shapes]
        return next(s for s, words in said if words.startswith("B"))

    return make


_UNDER = "at: {box: {x: 30%, y: 20%, w: 50%, h: 70%}}"


@pytest.mark.parametrize(
    ("thing", "bg"),
    [
        ("panel: {pair: inverse}", "12161B"),
        ("image: {src: black.png, decorative: true}", "000000"),
        ("image: {src: black.png, decorative: true, mask: rounded}", "000000"),
        ("image: {src: white.png, decorative: true, scrim: {opacity: 1.0}}", "12161B"),
        (
            "table: {rows: [[a, b], [c, d], [e, f], [g, h]], density: 3, body_pair: inverse}",
            "12161B",
        ),
        ("ellipse: {pair: inverse}", "12161B"),
    ],
    ids=["panel", "picture", "masked", "sheet", "table", "disc"],
)
def test_words_off_a_round_picture_take_the_ink_of_what_lies_under_it(build, thing, bg):
    """A white picture on a white slide, with something dark between the two."""
    drawn = build([f"{_UNDER}, {thing}"])
    assert (drawn["fg"], drawn["bg"]) == (_LIGHT, bg) and "glow" not in drawn


@pytest.mark.parametrize("size", [(320, 180), (6, 4)], ids=["large", "small"])
@pytest.mark.parametrize(("alpha", "ink"), [(0, _LIGHT), (255, _DARK)], ids=["clear", "solid"])
def test_a_pictures_clear_parts_show_what_lies_under_it(build, tmp_path, size, alpha, ink):
    """A white picture with no mask, clear or solid throughout, over a dark panel."""
    Image.new("RGBA", size, (255, 255, 255, alpha)).save(tmp_path / "cut.png")
    drawn = build([f"{_UNDER}, panel: {{pair: inverse}}"], top="cut.png", mask="none")
    assert drawn["fg"] == ink and "glow" not in drawn


def test_a_fade_is_solved_for_a_whole_stack_on_the_picture_alone(build):
    """Lines off the circle and on it, over a white panel: the fade is laid, not refused."""
    fade = "{gradient: top}"
    under = [f"{_UNDER}, panel: {{pair: page}}"]
    drawn = build(under, top="black.png", scrim=fade, over="B, C, D, E, F, G")
    assert drawn["fg"] == _LIGHT and "glow" not in drawn


def test_the_last_thing_drawn_is_what_shows(build):
    dark, light = (f"{_UNDER}, panel: {{pair: {pair}}}" for pair in ("inverse", "page"))
    assert build([dark, light], top="black.png")["fg"] == _DARK
    assert build([light, dark], top="black.png")["fg"] == _LIGHT


def test_a_slide_is_read_shape_by_shape(build, monkeypatch):
    """Points of one slide, in hundredths of an inch, each with the colour that shows there."""
    seen = {}

    def spy(ctx, picture, rect, size):
        seen["slide"] = beneath(ctx, picture, _CANVAS, (1333, 750))
        seen["part"] = beneath(ctx, picture, Rect(1.0, 0.5, 4.0, 1.0), (400, 100))

        seen["chart"] = beneath(ctx, picture, Rect(10.5, 4.0, 1.0, 1.0), (100, 100))
        table = next(s for s in ctx.slide.shapes if s.has_table and len(s.table.rows) == 3).table
        seen["rows"] = [row.height / 9144 for row in table.rows]
        return beneath(ctx, picture, rect, size)

    monkeypatch.setattr(component, "beneath", spy)

    def at(x, y, w, h):
        return f"at: {{box: {{x: {x}%, y: {y}%, w: {w}%, h: {h}%}}}}"

    head = "[{text: a, across: 2}, c]"
    build(
        [
            f"{at(0, 0, 15, 20)}, panel: {{pair: page}}",
            f"{at(22.5, 0, 11.25, 20)}, ellipse: {{pair: page}}",
            f"{at(45, 0, 11.25, 20)}, image: {{src: halves.png, alt: A, mask: circle}}",
            f"{at(60, 0, 30, 20)}, image: {{src: white.png, alt: A, mask: rounded, radius: 0.3}}",
            f"{at(0, 40, 30, 20)}, table: {{header: {head}, rows: [[d, e, f]], head_pair: page}}",
            f"{at(33, 40, 15, 40)}, image: {{src: white.png, alt: A, "
            "scrim: {pair: inverse, opacity: 1.0, gradient: bottom}}",
            f"{at(50, 40, 15, 40)}, image: {{src: white.png, alt: A, scrim: "
            "{pair: inverse, opacity: 0.5}}",
            f"{at(0, 65, 30, 30)}, table: {{rows: [[{{text: d, down: 2, pair: accent-1}}, e], [f], [g, h]], "
            "body_pair: page}",
            f"{at(72, 40, 26, 50)}, chart: {{kind: column, data: "
            "[{category: p, values: {one: 1, two: 2}}, {category: q, values: {one: 2, two: 1}}]}",
        ],
        background="inverse",
    )
    slide, part = seen["slide"], seen["part"]
    white, black = (255, 255, 255), (0, 0, 0)
    points = {
        (100, 75): white,
        (190, 140): white,
        (205, 75): _PAPER,
        (375, 75): white,
        (303, 3): _PAPER,
        (447, 147): _PAPER,
        (640, 75): black,
        (710, 75): white,
        (603, 3): _PAPER,
        (900, 75): white,
        (803, 3): _PAPER,
        (815, 15): white,
        (100, 310): white,
        (230, 310): white,
        (390, 310): white,
        (410, 310): _PAPER,
        (500, 302): white,
        (500, 596): _PAPER,
    }
    assert {p: slide.getpixel(p)[:3] for p in points} == {
        p: pytest.approx(colour, abs=6) for p, colour in points.items()
    }
    half = pytest.approx((255 + 18) / 2, abs=4)
    assert [slide.getpixel(p)[0] for p in ((500, 450), (700, 320), (700, 580))] == [half] * 3
    row = [seen["chart"].getpixel((at, 50))[:3] for at in range(100)]
    runs = [(colour, len(list(of))) for colour, of in groupby(row)]
    assert len({colour for colour, _ in runs}) == 3 and _PAPER in row
    assert all(n >= 100 / 32 for _, n in runs[:-1])  # two of the 64 cells a row is read in
    one, two, three = (487.5 + sum(seen["rows"][:n]) for n in range(3))
    cells = [slide.getpixel((x, round(y) + 4))[:3] for y in (one, two, three) for x in (50, 300)]
    assert cells[0] == cells[2] and cells[0] not in (white, _PAPER)
    assert [cells[1], cells[3], cells[4], cells[5]] == [white] * 4
    assert [part.getpixel(p)[:3] for p in ((0, 50), (90, 50), (110, 50), (275, 25))] == [
        white,
        white,
        _PAPER,
        white,
    ]


@pytest.mark.parametrize("size", ["w: 20%, h: 0.3%", "w: 0.1%, h: 30%"], ids=["flat", "upright"])
def test_a_strip_too_thin_to_show_does_not_stop_the_build(build, monkeypatch, size):
    """A panel under the picture, read where a pixel is a tenth of an inch and more."""
    shown = []

    def coarse(ctx, picture, rect, size):
        shown.append(beneath(ctx, picture, _CANVAS, (100, 56)))
        return beneath(ctx, picture, rect, size)

    monkeypatch.setattr(component, "beneath", coarse)
    build([f"at: {{box: {{x: 40.4%, y: 30.5%, {size}}}}}, panel: {{pair: inverse}}"])
    assert {pixel[:3] for pixel in shown[0].get_flattened_data()} == {(255, 255, 255)}


def test_a_templates_own_art_shows_under_everything(ctx_factory, white_wide, split_wide):
    ctx = ctx_factory({"image": {"src": str(white_wide)}}, background="page")
    canvas = Rect(0.0, 0.0, 10.0, 5.625)
    ctx = replace(ctx, backdrop=Backdrop(split_wide, ImageFit(canvas), ctx.pair.bg))
    component.image(ctx)
    (picture,) = ctx.slide.shapes
    shown = beneath(ctx, picture, canvas, (100, 56))
    assert [shown.getpixel((50, y))[0] for y in (5, 50)] == [255, 0]


_ACROSS = "B, a line across it"


def test_words_that_run_off_a_picture_take_the_ink_of_what_they_run_onto(build):
    """A white circle on a dark slide: light letters, with a dark glow over the circle."""
    drawn = build([], background="inverse", over=f"'{_ACROSS}'")
    assert (drawn["fg"], drawn["bg"], drawn["glow"]) == (_LIGHT, "FFFFFF", "12161B")


def test_what_is_painted_beneath_picks_the_ink_and_not_the_slide(build):
    dark = build([f"{_UNDER}, panel: {{pair: inverse}}"], over=f"'{_ACROSS}'")
    light = build([f"{_UNDER}, panel: {{pair: page}}"], top="black.png", over=f"'{_ACROSS}'")
    assert (dark["fg"], light["fg"]) == (_LIGHT, _DARK)


def test_a_pair_named_for_words_that_run_off_a_picture_is_used(build):
    named = "{glow: true, pair: page}"
    drawn = build([], background="inverse", scrim=named, over=f"'{_ACROSS}'")
    assert drawn["fg"] == _DARK


@pytest.mark.parametrize(
    ("band", "ink"), [(0, _DARK), (8, _DARK), (60, _LIGHT)], ids=["none", "margin", "words"]
)
def test_only_the_words_count_as_running_off_a_picture_not_the_margin(build, tmp_path, band, ink):
    """A white picture clear down its left edge, the words 0.13in in: a band that ends in the
    0.12in read round them, and one that ends under them."""
    cut = Image.new("RGBA", (1600, 1500), "white")
    cut.paste((255, 255, 255, 0), (0, 0, band, 1500))
    cut.save(tmp_path / "cut.png")
    mask = "none"
    drawn = build(
        [], top="cut.png", background="inverse", mask=mask, over=f"'{_ACROSS}'", inset=0.01
    )
    assert drawn["fg"] == ink


def test_one_row_that_runs_off_picks_the_ink_of_the_stack(build):
    """The last row reaches the slide at both ends, the first is wholly on the circle."""
    drawn = build([], background="inverse", over="B, 'Words'", at="bottom")
    assert drawn["fg"] == _LIGHT


@pytest.mark.parametrize(
    ("words", "at", "ink"),
    [
        ("Words that run to both its edges", "middle", _DARK),
        ("Words that run to both its edges", "bottom", _LIGHT),
        ("Up on extraordinarily", "bottom", _LIGHT),
        ("潮の満ち引きを見て帰る", "middle", _DARK),
    ],
    ids=["on it", "off it", "the last row off it", "no spaces"],
)
def test_a_line_that_wraps_runs_off_a_picture_where_its_words_do(build, words, at, ink):
    """Each of its rows is shorter than the frame, whose ends are off the circle."""
    assert build([], background="inverse", over=f"B, '{words}'", at=at)["fg"] == ink


_ICON = "align: center, anchor: middle, icon: {{name: {}, ink: ink, alt: x}}"


@pytest.mark.parametrize(
    ("thing", "at", "ink"),
    [
        (_ICON.format("cloud"), "middle", _LIGHT),
        (_ICON.format("triangle"), "middle", _LIGHT),
        (_ICON.format("triangle"), "top", _DARK),
        (_ICON.format("diamond"), "middle", _LIGHT),
        (_ICON.format("diamond"), "top", _DARK),
    ],
    ids=["cloud", "triangle", "off a triangle", "diamond", "off a diamond"],
)
def test_a_drawn_shape_under_a_clear_picture_is_read_where_it_is_filled(
    build, tmp_path, thing, at, ink
):
    """The top left corner of each icon's box, where the words start at ``top``, is paper."""
    Image.new("RGBA", (320, 180), (255, 255, 255, 0)).save(tmp_path / "cut.png")
    drawn = build([f"{_UNDER}, {thing}"], top="cut.png", mask="none", at=at)
    assert drawn["fg"] == ink and "glow" not in drawn


@pytest.mark.parametrize("at", ["top", "middle"])
def test_a_chart_under_a_clear_picture_is_read_with_the_ground_between_its_marks(
    build, tmp_path, at
):
    """Two dark series on white paper: light letters would read on the one and not the other."""
    Image.new("RGBA", (320, 180), (255, 255, 255, 0)).save(tmp_path / "cut.png")
    data = "data: [{category: p, values: {a: 3, b: 5}}, {category: q, values: {a: 4, b: 2}}]"
    drawn = build(
        [f"{_UNDER}, chart: {{kind: line, alt: x, {data}}}"], top="cut.png", mask="none", at=at
    )
    assert drawn["fg"] == _DARK and drawn["glow"] == "FFFFFF"


def test_a_ring_inside_a_drawn_shape_is_a_hole_in_it(ctx_factory):
    ctx = ctx_factory({}, theme_override=load_theme("base"))
    pen = ctx.slide.shapes.build_freeform(914400, 914400, scale=1.0)
    for ring in ([(3, 1), (3, 3), (1, 3)], [(1.5, 1.5), (2.5, 1.5), (2.5, 2.5), (1.5, 2.5)]):
        if ring[0] != (3, 1):
            pen.move_to(*(v * 914400 for v in ring[0]))
        pen.add_line_segments([(x * 914400, y * 914400) for x, y in ring], close=True)
    drawn = pen.convert_to_shape()
    drawn.fill.solid()
    drawn.fill.fore_color.rgb = RGBColor(0x12, 0x16, 0x1B)
    top = ctx.slide.shapes.add_shape(1, 0, 0, 914400, 914400)
    seen = beneath(ctx, top, Rect(0.0, 0.0, 4.0, 4.0), (40, 40)).convert("RGB")
    assert [seen.getpixel((at, 20)) for at in (5, 12, 20, 27, 35)] == [
        (255, 255, 255), (18, 22, 27), (255, 255, 255), (18, 22, 27), (255, 255, 255)
    ]  # fmt: skip


@pytest.mark.parametrize("y", [-15, -15.05])
def test_words_that_only_touch_the_slide_are_not_read_there(tmp_path, y):
    """The row ends on the slide's edge, or a hair past it, on a picture that hangs off."""
    Image.new("RGB", (1600, 1500), "white").save(tmp_path / "white.png")
    spec = tmp_path / "flush.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Flush\nout: out/Flush.pptx\n---\ntitle: A\nbackground: inverse\nplace:\n"
        f"  - at: {{box: {{x: -24%, y: {y}%, w: 25%, h: 30%}}}}\n    bleed: true\n"
        "    anchor: bottom\n    align: right\n    image: {src: white.png, alt: A, inset: 0.01, "
        "mask: rounded, scrim: {glow: true}, over: [{text: Tide, rung: lead}]}\n"
    )
    shapes = json.loads(build_deck(spec).manifest.read_text())["slides"][0]["shapes"]
    assert [s["fg"] for s in shapes if s.get("lines") == ["Tide"]] == [_DARK]


def test_words_past_the_slides_edge_have_no_say_in_the_ink(build):
    """A white slide, dark all over: its paper shows only where the words have left it."""
    dark = ["at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}, panel: {pair: inverse}"]
    assert build(dark, over=f"'{_ACROSS}'", x=-4)["fg"] == _LIGHT


def test_what_the_picture_hides_has_no_say_in_the_ink(build):
    """A light panel under the middle of the circle's top, on a dark slide."""
    hidden = ["at: {box: {x: 53%, y: 32%, w: 4%, h: 20%}}, panel: {pair: page}"]
    assert build(hidden, background="inverse", over=f"'{_ACROSS}'")["fg"] == _LIGHT
