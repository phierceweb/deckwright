"""How deep a component says it is before it is drawn, and what it refuses on the way."""

from __future__ import annotations

import dataclasses

import pytest
import yaml

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.compile import build_deck
from deckwright.errors import LayoutError, ThemeError
from deckwright.layouts.components import get_component, measure_of
from deckwright.theme.model import Rect

ROOM = Rect(1.0, 1.5, 4.0, 5.0)
ROWS = [["Slot", 0, 1], ["Holds", "a", "b"]]

WELL_FORMED = {
    "card": {"heading": "Two words", "body": "A line of copy long enough to take a second line"},
    "card-icon": {"icon": "check"},
    "card-icon-worded": {"icon": "check", "heading": "Two words"},
    "card-round": {"heading": "Two words", "body": "copy " * 30, "radius": 0.5},
    "equation": {"tex": r"\frac{a}{b}"},
    "prose": {"paragraphs": ["One paragraph of copy. " * 6, "Another."], "cite": "Someone"},
    "prose-rung": {"paragraphs": ["A line set at a rung. " * 5], "rung": "lead", "cite": "Us"},
    "table": {"header": ["Slot", 0, 1], "rows": [["Holds", "a", "b"]], "caption": "A caption"},
    "callouts": {"items": [{"head": "One", "body": "First. " * 12}, {"head": "Two"}]},
    "callouts-headed": {"heading": "Both", "items": [{"head": "One"}, {"head": "Two"}]},
}

MISTYPED = [
    ("card", {}),
    ("card", {"headng": "x"}),
    ("card", {"heading": "x", "radius": 2}),
    ("card", {"heading": "x", "radius": "round"}),
    ("ellipse", {"lable": "1"}),
    ("ellipse", {"label": "1", "size": 3}),
    ("ellipse", {"label": "1", "rung": "huge"}),
    ("ellipse", {"label": "1", "pair": "puce"}),
    ("equation", {}),
    ("equation", {"tex": ["x"]}),
    ("equation", {"tex": r"\frac{a}"}),
    ("equation", {"tex": "x", "rung": "huge"}),
    ("equation", {"tex": "x", "txe": "y"}),
    ("equation", {"tex": "x", "alt": "A letter", "decorative": True}),
    ("prose", {}),
    ("prose", {"paragraphs": "one string"}),
    ("prose", {"paragraphs": []}),
    ("prose", {"paragraphs": ["x"], "cited": "y"}),
    ("prose", {"paragraphs": ["x"], "rung": "huge"}),
    ("table", {}),
    ("table", {"rows": ROWS, "headr": ["a"]}),
    ("table", {"rows": ROWS, "widths": [1, 2]}),
    ("table", {"rows": ROWS, "align": ["left"]}),
    ("table", {"rows": ROWS, "density": 40}),
    ("table", {"rows": ROWS, "rules": "dotted"}),
    ("table", {"rows": ROWS, "caption": ["x"]}),
    ("callouts", {}),
    ("callouts", {"items": []}),
    ("callouts", {"items": ["bare words"]}),
    ("callouts", {"items": [{"body": "no head"}]}),
    ("callouts", {"items": [{"head": "x", "boddy": "y"}]}),
]


def _at(ctx_factory, component, body, rect):
    ctx = ctx_factory({component: body})
    ctx.rect = rect
    return ctx


@pytest.mark.parametrize("name", WELL_FORMED)
def test_a_component_draws_in_the_depth_it_measures(ctx_factory, name):
    component, body = name.split("-")[0], WELL_FORMED[name]
    measured = measure_of(component)(_at(ctx_factory, component, body, ROOM))
    assert 0 < measured.depth < ROOM.height
    snug = Rect(ROOM.left, ROOM.top, ROOM.width, measured.depth + 1e-6)
    ctx = _at(ctx_factory, component, body, snug)
    get_component(component)(ctx)
    low = max(r.box.y + r.box.h for r in ctx.manifest.slides[-1].shapes)
    assert low <= snug.bottom + 0.01


@pytest.mark.parametrize(
    "name", [n for n in WELL_FORMED if n.split("-")[0] in ("card", "prose", "table", "equation")]
)
def test_a_component_is_refused_in_less_than_the_depth_it_measures(ctx_factory, name):
    component, body = name.split("-")[0], WELL_FORMED[name]
    depth = measure_of(component)(_at(ctx_factory, component, body, ROOM)).depth
    short = Rect(ROOM.left, ROOM.top, ROOM.width, depth - 0.02)
    with pytest.raises(LayoutError):
        get_component(component)(_at(ctx_factory, component, body, short))


@pytest.mark.parametrize(("component", "body"), MISTYPED, ids=lambda v: str(v)[:40])
def test_a_mistyped_component_is_refused_in_the_same_words_when_it_is_measured(
    ctx_factory, component, body
):
    with pytest.raises((LayoutError, ThemeError)) as drawn:
        get_component(component)(_at(ctx_factory, component, body, ROOM))
    with pytest.raises((LayoutError, ThemeError)) as measured:
        measure_of(component)(_at(ctx_factory, component, body, ROOM))
    assert str(measured.value) == str(drawn.value)


def _said(tmp_path, *place):
    spec = tmp_path / "m.deck.yaml"
    head = {"theme": "base", "title": "T", "out": "out/M.pptx"}
    spec.write_text(yaml.safe_dump_all([head, {"title": "T", "place": list(place)}]))
    with pytest.raises((LayoutError, ThemeError)) as refused:
        build_deck(spec)
    return str(refused.value)


@pytest.mark.parametrize(("component", "body"), MISTYPED, ids=lambda v: str(v)[:40])
def test_it_is_refused_in_those_words_when_it_hangs_and_when_it_holds_something(
    tmp_path, component, body
):
    band = {"cols": "left-half", "rows": {"from": 0, "to": 5}}
    above = {"at": band, "id": "above", "panel": {}}
    placed = _said(tmp_path, {"at": band, component: body})
    assert _said(tmp_path, {"at": {"below": "above"}, component: body}, above) == placed
    under = {"at": {"below": "it"}, "card": {"heading": "A"}}
    assert _said(tmp_path, {"at": band, "id": "it", component: body}, under) == placed


def test_a_discs_depth_is_its_width_whatever_its_size(ctx_factory):
    ctx = _at(ctx_factory, "ellipse", {"size": 0.5}, ROOM)
    assert measure_of("ellipse")(ctx).depth == ROOM.width


def test_a_tables_first_row_is_given_with_where_each_cell_sits(ctx_factory):
    body = {"header": ["Slot", {"text": "Held", "across": 2}], "rows": [["x", 1, 2]]}
    body["widths"] = [2, 1, 1]
    measured = measure_of("table")(_at(ctx_factory, "table", body, ROOM))
    assert measured.columns == (("Slot", 1.0, 2.0), ("Held", 3.0, 2.0))


def test_callouts_close_up_to_the_room_there_is(ctx_factory):
    body = WELL_FORMED["callouts"]
    roomy = measure_of("callouts")(_at(ctx_factory, "callouts", body, ROOM)).depth
    tight = dataclasses.replace(ROOM, height=roomy - 0.1)
    assert measure_of("callouts")(_at(ctx_factory, "callouts", body, tight)).depth == pytest.approx(
        roomy - 0.1
    )


def test_a_component_that_gives_no_measure_has_none():
    assert measure_of("chart") is None
