"""Where a slide's chrome sits among its shapes, which is the order it is read in."""

from __future__ import annotations

import pytest
from PIL import Image
from pptx import Presentation

from deckwright.compile import build_deck
from deckwright.layouts.chrome_ink import overlaps
from deckwright.theme.model import Rect

_OWN_BOXES = (
    "kicker: K\ntitle: T\nsubtitle: S\nchrome:\n"
    "  kicker: {at: {box: {x: 6%, y: 4%, w: 40%, h: 5%}}}\n"
    "  title: {at: {box: {x: 6%, y: 10%, w: 40%, h: 10%}}}\n"
    "  subtitle: {at: {box: {x: 6%, y: 22%, w: 40%, h: 6%}}}\n"
)


def _names(tmp_path, slide: str) -> list[str]:
    Image.effect_noise((320, 180), 120).convert("RGB").save(tmp_path / "noise.png")
    spec = tmp_path / "r.deck.yaml"
    spec.write_text(f"theme: base\ntitle: T\nout: out/R.pptx\n---\n{slide}")
    return [s.name for s in Presentation(str(build_deck(spec).deck)).slides[0].shapes]


def test_a_title_clear_of_the_body_is_read_before_it(tmp_path):
    names = _names(
        tmp_path, "title: T\nplace:\n  - {at: {cols: full}, id: field, panel: {pair: accent-1}}\n"
    )
    assert names == ["s1.chrome.title", "s1.field.panel#1"]


@pytest.mark.parametrize(
    "placement",
    [
        "{at: {box: {x: 0%, y: 0%, w: 50%, h: 50%}}, id: under, panel: {pair: inverse}}",
        "{at: {box: {x: 0%, y: 0%, w: 50%, h: 50%}}, id: under, "
        "image: {src: noise.png, decorative: true}}",
        "{at: {box: {x: 0%, y: 0%, w: 50%, h: 50%}}, id: under, bleed: true, "
        "ellipse: {pair: inverse}}",
    ],
    ids=["a-panel", "an-image", "a-bleeding-placement"],
)
def test_a_title_sitting_on_a_placement_stays_above_it(tmp_path, placement):
    names = _names(
        tmp_path,
        "title: T\nchrome:\n  title: {at: {box: {x: 5%, y: 10%, w: 40%, h: 15%}}}\n"
        f"place:\n  - {placement}\n",
    )
    assert names[0].startswith("s1.under.")
    assert names[-1] == "s1.chrome.title"


def test_a_title_on_what_a_placement_draws_outside_its_box_stays_above_it(tmp_path):
    """A `grid` draws the theme's columns from the first one, wherever its box starts."""
    names = _names(
        tmp_path,
        "title: T\nchrome:\n  title: {at: {box: {x: 6%, y: 30%, w: 30%, h: 10%}}}\n"
        "place:\n  - {at: {box: {x: 60%, y: 20%, w: 34%, h: 50%}}, id: cols, grid: {}}\n",
    )
    assert names[0] == "s1.cols.grid#1"
    assert names[-1] == "s1.chrome.title"


@pytest.mark.parametrize(
    ("ends", "above"),
    [
        (("{x: 0%, y: 30%, w: 10%, h: 10%}", "{x: 60%, y: 30%, w: 10%, h: 10%}"), True),
        (("{x: 14%, y: 5%, w: 10%, h: 10%}", "{x: 14%, y: 60%, w: 10%, h: 10%}"), True),
        (("{x: 0%, y: 60%, w: 10%, h: 10%}", "{x: 60%, y: 60%, w: 10%, h: 10%}"), False),
        (("{x: 0%, y: 24%, w: 10%, h: 10%}", "{x: 60%, y: 24%, w: 10%, h: 10%}"), False),
        (("{x: 6%, y: 5%, w: 10%, h: 10%}", "{x: 6%, y: 60%, w: 10%, h: 10%}"), False),
    ],
    ids=["across", "down", "clear", "just-over", "just-left"],
)
def test_a_title_a_straight_connector_crosses_stays_above_it(tmp_path, ends, above):
    """A level or upright line has no depth of its own: its box is zero high or zero wide."""
    start, end = ends
    names = _names(
        tmp_path,
        "title: Through\nchrome:\n"
        "  title: {at: {box: {x: 12%, y: 30%, w: 40%, h: 10%}}, anchor: middle}\n"
        f"place:\n  - {{at: {{box: {start}}}, id: a, panel: {{}}}}\n"
        f"  - {{at: {{box: {end}}}, id: b, panel: {{}}}}\n"
        "  - {at: {box: {x: 80%, y: 80%, w: 10%, h: 10%}}, id: join, bleed: true, "
        "connector: {from: a, to: b}}\n",
    )
    assert names.index("s1.chrome.title") == (3 if above else 0)


_JOINED = (
    "place:\n  - {at: {box: {x: 6%, y: START%, w: 20%, h: 20%}}, id: a, panel: {}}\n"
    "  - {at: {box: {x: 60%, y: END%, w: 20%, h: 20%}}, id: b, panel: {}}\n"
    "  - {id: join, connector: {from: a, to: b, kind: KIND}}\n"
)


@pytest.mark.parametrize("kind", ["straight", "elbow"])
def test_a_title_is_read_before_an_arrow_with_no_position(tmp_path, kind):
    joined = _JOINED.replace("START", "40").replace("END", "60").replace("KIND", kind)
    names = _names(tmp_path, f"title: T\n{joined}")
    assert names[0] == "s1.chrome.title"
    assert names[-1].startswith("s1.join.connector")


def test_a_title_an_arrow_with_no_position_crosses_stays_above_it(tmp_path):
    joined = _JOINED.replace("START", "24").replace("END", "24").replace("KIND", "straight")
    title = "chrome:\n  title: {at: {box: {x: 30%, y: 30%, w: 25%, h: 10%}}}\n"
    assert _names(tmp_path, f"title: T\n{title}{joined}")[-1] == "s1.chrome.title"


def test_one_line_on_a_placement_keeps_every_line_above_it(tmp_path):
    """Lines kept in their own order say which comes first; split, the subtitle would be read
    before the title it follows."""
    names = _names(
        tmp_path,
        _OWN_BOXES + "place:\n  - {at: {box: {x: 0%, y: 21%, w: 60%, h: 20%}}, id: under, "
        "panel: {pair: inverse}}\n",
    )
    assert names == [
        "s1.under.panel#1",
        "s1.chrome.kicker",
        "s1.chrome.title",
        "s1.chrome.subtitle",
    ]


def test_a_moved_title_stays_above_the_backdrop_and_on_its_own_plate(tmp_path):
    names = _names(
        tmp_path,
        "background: {image: noise.png}\ntitle: T\nplace:\n"
        "  - {at: {cols: full}, id: field, panel: {pair: accent-1}}\n",
    )
    assert names[0].startswith("s1.bg#1")
    assert names[-3:] == ["s1.chrome.title.plate", "s1.chrome.title", "s1.field.panel#1"]


def test_a_plate_reaching_a_placement_its_line_does_not_keeps_the_chrome_above(tmp_path):
    """The plate is a margin wider than the words, so it can cover what they clear."""
    names = _names(
        tmp_path,
        "background: {image: noise.png}\ntitle: T\n"
        "chrome:\n  title: {at: {box: {x: 10%, y: 10%, w: 40%, h: 8%}}}\n"
        "place:\n  - {at: {box: {x: 0%, y: 0%, w: 9.8%, h: 40%}}, id: field, "
        "panel: {pair: accent-1}}\n",
    )
    assert names[-3:] == ["s1.field.panel#1", "s1.chrome.title.plate", "s1.chrome.title"]


def test_a_title_moves_ahead_of_an_equation_too(tmp_path):
    """An equation sits inside `mc:AlternateContent`, which python-pptx's shape list leaves
    out, so the order is read off the tree."""
    spec = tmp_path / "e.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: T\nout: out/E.pptx\n---\ntitle: T\nplace:\n"
        "  - {at: {cols: full}, equation: {tex: 'x^2'}}\n"
    )
    tree = Presentation(str(build_deck(spec).deck)).slides[0].shapes._spTree
    tags = [child.tag.split("}")[1] for child in tree]
    assert tags[:2] == ["nvGrpSpPr", "grpSpPr"]
    assert tags[2:] == ["sp", "AlternateContent"]


def test_lines_in_frames_of_their_own_keep_their_order_when_they_move(tmp_path):
    names = _names(
        tmp_path,
        _OWN_BOXES + "place:\n  - {at: {box: {x: 6%, y: 50%, w: 60%, h: 20%}}, id: field, "
        "panel: {pair: inverse}}\n",
    )
    assert names == [
        "s1.chrome.kicker",
        "s1.chrome.title",
        "s1.chrome.subtitle",
        "s1.field.panel#1",
    ]


def test_a_slide_with_no_placements_is_in_the_order_it_was_drawn(tmp_path):
    assert _names(tmp_path, "background: inverse\n" + _OWN_BOXES) == [
        "s1.bg#1",
        "s1.chrome.kicker",
        "s1.chrome.title",
        "s1.chrome.subtitle",
    ]


@pytest.mark.parametrize(
    ("left", "expected"), [(1.97, True), (1.99, False), (2.0, False), (3.0, False)]
)
def test_boxes_sharing_an_edge_do_not_overlap(left, expected):
    assert overlaps(Rect(1, 1, 1, 1), Rect(left, 1, 1, 1)) is expected
    assert overlaps(Rect(1, 1, 1, 1), Rect(1, left, 1, 1)) is expected
