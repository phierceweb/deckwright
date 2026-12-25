"""Where a placement goes when it hangs below another, on the built-in theme: a 13.333in by
7.5in slide, 0.8in side margins, a band from 1.65in to 7.05in and a 0.2in gutter."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from pptx import Presentation

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.compile import build_deck
from deckwright.compile.manifest import ManifestRecorder
from deckwright.errors import LayoutError
from deckwright.layouts.components import Measured, component
from deckwright.layouts.hang import place_all
from deckwright.layouts.place import Reserved, content_rect
from deckwright.layouts.registry import SlideCtx
from deckwright.spec.parse import parse_deck_text
from deckwright.theme.load import load_theme

GUTTER, TOP, FOOT, LEFT, RIGHT = 0.2, 1.65, 7.05, 0.8, 12.533


@component("hang-line", measure=lambda ctx: Measured(float(ctx.body["deep"])))
def _line(ctx):
    return []


@component("hang-fill")
def _fill(ctx):
    return []


@pytest.fixture
def base():
    return load_theme("base")


def _lay(theme, *entries, slide=""):
    """Each placement's rectangle, by its id, or by its number from 1."""
    text = f"theme: base\ntitle: T\nout: out/H.pptx\n---\ntitle: T\n{slide}place:\n"
    text += "".join(f"  - {e}\n" for e in entries)
    (spec,) = parse_deck_text(text, source=Path("h.deck.yaml")).slides
    ctx = SlideCtx(
        slide=None, theme=theme, spec=spec, manifest=ManifestRecorder(deck="d", theme="t")
    )
    area = content_rect(grid=theme.grid, reserved=theme.reserve)
    return {
        p.id or n: spot and spot.rect
        for n, (p, spot) in enumerate(zip(spec.place, place_all(ctx, area), strict=True), start=1)
    }


def _refusal(theme, *entries, **kw):
    with pytest.raises(LayoutError) as refused:
        _lay(theme, *entries, **kw)
    return str(refused.value)


def near(value):
    return pytest.approx(value, abs=0.002)


_A = "{at: {cols: left-third, rows: {from: 0, to: 3}}, id: a, card: {heading: A}}"
_TABLE = "{at: {cols: full}, id: slots, table: {rows: [[Slot, 1, 2, 3]]}}"


def test_what_hangs_takes_its_targets_left_and_width_two_gutters_down(base):
    got = _lay(base, _A, "{at: {below: a}, id: b, hang-line: {deep: 0.5}}")
    assert (got["b"].left, got["b"].width) == (got["a"].left, got["a"].width)
    assert (got["b"].top, got["b"].height) == (near(3.0 + 2 * GUTTER), near(0.5))


def test_cols_places_what_hangs_across_the_grid_instead(base):
    got = _lay(base, _A, "{at: {below: a, cols: right-half}, id: b, hang-line: {deep: 0.5}}")
    assert (got["b"].right, got["b"].width) == (near(RIGHT), near(5.767))
    assert got["b"].top == near(3.4)


def test_what_hangs_may_be_written_before_what_it_hangs_from(base):
    got = _lay(
        base,
        "{at: {below: b}, id: c, hang-line: {deep: 0.5}}",
        "{at: {below: a}, id: b, hang-line: {deep: 1}}",
        _A,
    )
    assert got["c"].top == near(got["b"].bottom + 2 * GUTTER) and got["b"].top == near(3.4)


@pytest.mark.parametrize("caption", ["", ", caption: Where each key went"])
def test_a_table_that_holds_something_ends_where_its_drawing_ends(tmp_path, caption):
    spec = tmp_path / "h.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: T\nout: out/H.pptx\n---\ntitle: T\nplace:\n"
        f"  - {{at: {{cols: full}}, id: slots, table: {{rows: [[0, 1]]{caption}}}}}\n"
        "  - {at: {below: slots, column: 1}, id: a, card: {heading: A}}\n"
    )
    shapes = {s.name: s for s in Presentation(str(build_deck(spec).deck)).slides[0].shapes}
    held = [s for name, s in shapes.items() if name.startswith("s1.slots.")]
    assert len(held) == (2 if caption else 1)
    foot = max((s.top + s.height) / 914400 for s in held)
    assert shapes["s1.a.card#1"].top / 914400 == near(foot + GUTTER)


@pytest.mark.parametrize(
    ("body", "gutters", "deep"),
    [
        ("table: {rows: [[0, 1]]}", 1, None),
        ("callouts: {items: [{head: One}, {head: Two}]}", 2, None),
        # A line at 34pt is 34 * 1.2 / 72in, a row of an equation 1.1 of one, and this has two.
        (r"equation: {tex: '\frac{a}{b}', rung: title}", 2, 1.247),
        # Two lines at 20pt, 8pt between them, 6pt more and a source at 14pt.
        ("prose: {paragraphs: [One, Two], cite: Us, rung: lead}", 2, 1.094),
    ],
)
def test_four_components_end_at_their_content_once_something_hangs(base, body, gutters, deep):
    target = f"{{at: {{cols: full}}, id: t, {body}}}"
    assert _lay(base, target)["t"].bottom == near(FOOT)
    got = _lay(base, target, "{at: {below: t}, id: b, hang-line: {deep: 1}}")
    assert got["t"].height < 2 and deep in (None, near(got["t"].height))
    assert got["b"].top == near(got["t"].bottom + gutters * GUTTER)


def test_a_column_gives_up_a_gutter_for_the_air_beside_it(base):
    got = _lay(base, _TABLE, "{at: {below: slots, column: 2}, id: a, hang-line: {deep: 1}}")
    column = (RIGHT - LEFT) / 4
    assert (got["a"].left, got["a"].width) == (near(LEFT + 2 * column + 0.1), near(column - 0.2))


def test_a_narrow_column_gives_up_a_twelfth_of_itself(base):
    row = ", ".join(str(n) for n in range(16))
    got = _lay(
        base,
        f"{{at: {{cols: full}}, id: slots, table: {{rows: [[{row}]]}}}}",
        "{at: {below: slots, column: 15}, id: a, hang-line: {deep: 1}}",
    )
    column = (RIGHT - LEFT) / 16
    assert got["a"].width == near(column * 11 / 12)
    assert got["a"].right == near(RIGHT - column / 24)


def test_a_heading_that_begins_another_is_not_taken_for_it(base):
    row = ", ".join(str(n) for n in range(12))
    got = _lay(
        base,
        f"{{at: {{cols: full}}, id: slots, table: {{rows: [[{row}]]}}}}",
        "{at: {below: slots, column: 1}, id: a, hang-line: {deep: 1}}",
    )
    column = (RIGHT - LEFT) / 12
    assert LEFT + column < got["a"].left < got["a"].right < LEFT + 2 * column


@pytest.mark.parametrize("column", ["3", "'3'"])
def test_a_column_is_found_by_its_words_however_they_are_quoted(base, column):
    for row in ("[[0, 3]]", "[['0', '3']]"):
        got = _lay(
            base,
            f"{{at: {{cols: full}}, id: slots, table: {{rows: {row}}}}}",
            f"{{at: {{below: slots, column: {column}}}, id: a, hang-line: {{deep: 1}}}}",
        )
        assert got["a"].right == near(RIGHT - 0.1)


def test_a_header_row_is_the_first_row_and_a_spanning_cell_gives_its_whole_width(base):
    got = _lay(
        base,
        "{at: {cols: full}, id: t, table: {header: [Line, {text: Riders, across: 2}], "
        "rows: [[North, 1, 2]]}}",
        "{at: {below: t, column: Riders}, id: a, hang-line: {deep: 1}}",
    )
    assert got["a"].width == near((RIGHT - LEFT) * 2 / 3 - 0.2)
    assert got["a"].right == near(RIGHT - 0.1)


def test_hung_cards_that_start_level_share_the_deepest(base):
    """Whichever they hang from. The second row starts level again, so a third card lines up."""
    long = "Words enough to take a second line and then some more of them"
    got = _lay(
        base,
        "{at: {cols: left-half}, id: l, table: {rows: [[0, 1]]}}",
        "{at: {cols: right-half}, id: r, table: {rows: [[2, 3]]}}",
        "{at: {below: l, column: 0}, id: a, card: {heading: A}}",
        f"{{at: {{below: r, column: 3}}, id: b, card: {{heading: B, body: {long}}}}}",
        "{at: {below: a}, id: c, card: {heading: C}}",
        "{at: {below: b}, id: d, card: {heading: D}}",
    )
    assert got["a"].height == got["b"].height
    assert got["c"].top == got["d"].top == near(got["a"].bottom + 2 * GUTTER)
    assert got["c"].height == got["d"].height < got["a"].height - 0.5


def test_a_disc_and_a_list_do_not_share_it(base):
    got = _lay(
        base,
        _TABLE,
        "{at: {below: slots, column: 1}, id: a, card: {heading: A, body: Two words}}",
        "{at: {below: slots, column: 2}, id: disc, ellipse: {label: B}}",
        "{at: {below: slots, column: 3}, id: list, callouts: {items: [{head: C}]}}",
    )
    assert got["disc"].height == near(got["disc"].width)
    assert got["list"].height < got["a"].height < got["disc"].height


def test_what_has_no_depth_of_its_own_takes_the_rest_of_the_slide(base):
    got = _lay(base, _A, "{at: {below: a}, id: b, hang-fill: {}}")
    assert (got["b"].top, got["b"].bottom) == (near(3.4), near(FOOT))


def test_the_gaps_close_to_one_gutter_throughout_when_two_do_not_fit(base):
    got = _lay(
        base,
        _A,
        "{at: {below: a}, id: b, hang-line: {deep: 2}}",
        "{at: {below: b}, id: c, hang-line: {deep: 1.6}}",
    )
    assert (got["b"].top, got["c"].top, got["c"].bottom) == (near(3.2), near(5.4), near(7.0))


def test_the_refusal_is_the_one_with_the_gaps_closed(base):
    said = _refusal(
        base,
        _A,
        "{at: {below: a}, id: b, hang-line: {deep: 2}}",
        "{at: {below: b}, id: c, hang-line: {deep: 1.8}}",
    )
    assert said == (
        "slide 1 placement 3 (hang-line): needs 1.80in below 'b' and 1.65in is left above the "
        "bottom margin; shorten what is above it, or split the slide"
    )


@pytest.mark.parametrize("heading", ["", ", heading: Both"])
def test_callouts_close_up_before_the_gaps_do(base, heading):
    items = f"[{{head: One}}, {{head: Two}}, {{head: Three}}]{heading}"
    roomy = _lay(base, _A, f"{{at: {{below: a, cols: full}}, id: c, callouts: {{items: {items}}}}}")
    rows = 7 if heading else 8
    deep = f"{{at: {{cols: full, rows: {{from: 0, to: {rows}}}}}, id: a, hang-fill: {{}}}}"
    tight = _lay(
        base, deep, f"{{at: {{below: a, cols: full}}, id: c, callouts: {{items: {items}}}}}"
    )
    assert tight["c"].height < roomy["c"].height - 0.1
    assert tight["c"].top == near(1.65 + 5.4 * rows / 12 + 2 * GUTTER)


# --- a chain from a box: ----------------------------------------------------

_BOX = "{at: {box: {x: 10%, y: 50%, w: 20%, h: 30%}}, id: a, hang-fill: {}}"


def test_a_chain_from_a_box_may_run_on_to_the_canvas(base):
    got = _lay(base, _BOX, "{at: {below: a}, id: b, hang-line: {deep: 1}}")
    assert got["b"].bottom == near(7.4)
    two = (
        "{at: {below: a}, id: b, hang-line: {deep: 0.5}}",
        "{at: {below: b}, id: c, hang-line: {deep: 0.5}}",
    )
    assert _lay(base, _BOX, *two)["c"].bottom == near(7.4)
    said = _refusal(base, _BOX, "{at: {below: a}, id: b, hang-line: {deep: 1.4}}")
    assert "needs 1.40in below 'a' and 1.30in is left above the foot of the slide" in said


def test_what_takes_the_rest_stops_at_the_band_even_there(base):
    got = _lay(base, _BOX, "{at: {below: a}, id: b, hang-fill: {}}")
    assert got["b"].bottom == near(FOOT)


# --- a group that anchor: moves ----------------------------------------------

_LINE = "{at: {below: slots, cols: full}, id: b, hang-line: {deep: %s}}"


def _anchored(anchor, at="{cols: full}"):
    return f"{{at: {at}, id: slots, anchor: {anchor}, table: {{rows: [[0, 1]]}}}}"


def test_an_anchored_target_takes_what_hangs_from_it_along(base):
    top = _lay(base, _anchored("top"), _LINE % 1)
    middle = _lay(base, _anchored("middle"), _LINE % 1)
    bottom = _lay(base, _anchored("bottom"), _LINE % 1)
    assert top["slots"].top == near(TOP)
    assert middle["slots"].top - TOP == near(FOOT - middle["b"].bottom)
    assert bottom["b"].bottom == near(FOOT)
    for got in (top, middle, bottom):
        assert got["b"].top == near(got["slots"].bottom + GUTTER)


def test_it_takes_a_whole_chain_along(base):
    got = _lay(
        base,
        _anchored("middle"),
        _LINE % 1,
        "{at: {below: b}, id: c, hang-line: {deep: 0.5}}",
    )
    assert got["slots"].top - TOP == near(FOOT - got["c"].bottom)
    assert got["c"].top == near(got["b"].bottom + 2 * GUTTER)


def test_it_moves_within_the_rows_the_target_was_given(base):
    half = "{cols: full, rows: {from: 0, to: 6}}"
    got = _lay(base, _anchored("bottom", half), _LINE % 1)
    assert got["b"].bottom == near(TOP + 2.7)


def test_a_group_deeper_than_those_rows_stays_and_runs_past_them(base):
    half = "{cols: full, rows: {from: 0, to: 4}}"
    got = _lay(base, _anchored("middle", half), _LINE % 3)
    assert got["slots"].top == near(TOP) and got["b"].bottom > TOP + 1.8


def test_a_group_with_something_that_takes_the_rest_stays(base):
    """From a box that runs below the band, so that there is room left under what stops there."""
    deep = "{box: {x: 6%, y: 22%, w: 80%, h: 77%}}"
    got = _lay(base, _anchored("middle", deep), "{at: {below: slots}, id: b, hang-fill: {}}")
    assert got["slots"].top == near(TOP)


def test_a_bleeding_target_is_never_settled(base):
    bleeding = _anchored("middle").replace("id: slots", "id: slots, bleed: true")
    assert _lay(base, bleeding, _LINE % 1)["slots"].top == near(TOP)


def test_two_groups_side_by_side_each_settle_on_their_own(base):
    got = _lay(
        base,
        "{at: {cols: left-half}, id: l, anchor: middle, table: {rows: [[0]]}}",
        "{at: {cols: right-half}, id: r, anchor: middle, table: {rows: [[0]]}}",
        "{at: {below: l}, id: a, hang-line: {deep: 1}}",
        "{at: {below: r}, id: b, hang-line: {deep: 3}}",
    )
    for target, hung in (("l", "a"), ("r", "b")):
        assert got[target].top - TOP == near(FOOT - got[hung].bottom)


# --- reserved regions ---------------------------------------------------------


@pytest.fixture
def cornered(base):
    """A square of the bottom right corner is the brand's: 11.333in across, 5.25in down."""
    corner = Reserved("logo", ((0.85, 0.7), (1.0, 0.7), (1.0, 1.0), (0.85, 1.0)))
    return dataclasses.replace(base, reserve=(corner,))


def test_a_target_is_cut_to_its_content_before_it_steps_aside(cornered):
    assert _lay(cornered, _TABLE)["slots"].right == near(11.133)
    got = _lay(cornered, _TABLE, "{at: {below: slots, column: 1}, id: a, hang-line: {deep: 1}}")
    assert got["slots"].right == near(RIGHT)


def test_a_bleeding_placement_does_not_step_aside(cornered):
    got = _lay(cornered, "{at: {cols: full}, id: a, bleed: true, hang-fill: {}}")
    assert got["a"].right == near(RIGHT)


def test_a_group_settled_into_the_region_steps_aside_there(cornered):
    got = _lay(cornered, _anchored("bottom"), "{at: {below: slots}, id: b, hang-line: {deep: 0.3}}")
    assert got["slots"].right == got["b"].right == near(11.133)
    assert got["b"].bottom == near(FOOT)


def test_a_group_steps_aside_of_a_region_at_the_left_too(base):
    corner = Reserved("logo", ((0.0, 0.7), (0.15, 0.7), (0.15, 1.0), (0.0, 1.0)))
    theme = dataclasses.replace(base, reserve=(corner,))
    got = _lay(theme, _anchored("bottom"), "{at: {below: slots}, id: b, hang-line: {deep: 0.3}}")
    assert got["slots"].left == got["b"].left == near(2.2)
    assert got["slots"].right == near(RIGHT) and got["b"].bottom == near(FOOT)


def test_what_hangs_across_the_grid_steps_aside_and_is_measured_again(cornered):
    words = (
        "prose: {rung: lead, paragraphs: ["
        + "Words set across the slide and then some more. " * 5
        + "]}"
    )
    fill = "{at: {cols: full, rows: {from: 0, to: 7}}, id: a, hang-fill: {}}"
    line = f"{{at: {{below: a, cols: full}}, id: b, {words}}}"
    got = _lay(cornered, fill, line)
    assert got["b"].right == near(11.133)
    assert got["b"].height > _lay(dataclasses.replace(cornered, reserve=()), fill, line)["b"].height


def test_a_target_that_steps_aside_is_as_deep_as_its_new_width_makes_it(cornered):
    words = "Words set across the slide and then some more. " * 5
    slot = "{at: {cols: full, rows: {from: 7, to: 12}}, id: a, "
    entries = (
        f"{slot}prose: {{rung: lead, paragraphs: [{words}]}}}}",
        "{at: {below: a}, id: b, hang-line: {deep: 0.3}}",
    )
    beside, clear = (
        _lay(cornered, *entries),
        _lay(dataclasses.replace(cornered, reserve=()), *entries),
    )
    assert beside["a"].width < clear["a"].width
    assert beside["a"].height > clear["a"].height + 0.2


def test_a_width_taken_from_the_target_cannot_step_aside(cornered):
    above = "{at: {cols: full, rows: {from: 0, to: 7}}, id: a, hang-fill: {}}"
    said = _refusal(cornered, above, "{at: {below: a}, id: b, hang-line: {deep: 1}}")
    assert said == "slide 1 placement 2 (hang-line): overlaps the reserved region 'logo'"


# --- what else a slide can carry -------------------------------------------------


def test_beside_a_rail_cols_means_the_columns_left_of_it(tmp_path):
    spec = tmp_path / "h.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: T\nout: out/H.pptx\n---\ntitle: T\nchrome: side\nplace:\n"
        "  - {at: {cols: left-half, rows: {from: 0, to: 3}}, id: a, card: {heading: A}}\n"
        "  - {at: {below: a, cols: full}, id: b, card: {heading: B}}\n"
    )
    manifest = json.loads(Path(build_deck(spec).manifest).read_text())
    a, b = (p["box"] for p in manifest["slides"][0]["placements"])
    assert b["x"] == a["x"] > 4.5
    assert b["x"] + b["w"] == near(RIGHT)


def test_a_split_child_can_be_hung_from(base):
    got = _lay(
        base,
        "{at: {rows: {from: 0, to: 3}}, split: [{id: a, hang-fill: {}}, {id: b, hang-fill: {}}]}",
        "{at: {below: b}, id: c, hang-line: {deep: 1}}",
    )
    assert (got["c"].left, got["c"].top) == (near(got["b"].left), near(3.4))


def test_an_arrow_between_hung_cards_has_no_rectangle_here(base):
    got = _lay(
        base,
        _A,
        "{at: {below: a}, id: b, card: {heading: B}}",
        "{id: j, connector: {from: a, to: b}}",
    )
    assert got["j"] is None


def test_what_hangs_is_never_refused_by_a_rounding(tmp_path):
    """A card with an icon divides its plate between them, and what it gets back is a hair less
    than it measured."""
    copy = "Words enough to wrap a few times over in a narrow".split()
    spec = tmp_path / "h.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: T\nout: out/H.pptx\n"
        + "".join(
            "---\ntitle: T\nplace:\n"
            "  - {at: {box: {x: 6%, y: 22%, w: 15%, h: 10%}}, id: a, panel: {}}\n"
            f"  - {{at: {{below: a}}, card: {{heading: A, icon: check, body: {' '.join(copy[:n])}}}}}\n"
            for n in range(1, len(copy) + 1)
        )
    )
    assert build_deck(spec).slides == len(copy)


# --- refusals --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("entries", "said"),
    [
        (
            [_TABLE, "{at: {below: slots, column: 9}, hang-line: {deep: 1}}"],
            "slide 1 placement 2 (hang-line): no column of 'slots' is headed '9'; its first row "
            "reads: Slot, 1, 2, 3",
        ),
        (
            [
                "{at: {cols: full}, id: t, table: {rows: [[x, y, x]]}}",
                "{at: {below: t, column: x}, hang-line: {deep: 1}}",
            ],
            "slide 1 placement 2 (hang-line): 2 columns of 't' are headed 'x'; its first row "
            "reads: x, y, x",
        ),
        (
            [_A, "{at: {below: a, column: 1}, hang-line: {deep: 1}}"],
            "slide 1 placement 2 (hang-line): 'a' is a card, and only a table has columns; leave "
            "'column' out to take its width",
        ),
        (
            [
                _TABLE,
                "{at: {below: slots, column: 1}, id: a, card: {heading: A}}",
                "{at: {below: a, column: 1}, hang-line: {deep: 1}}",
            ],
            "slide 1 placement 3 (hang-line): 'a' is a card, and only a table has columns; leave "
            "'column' out to take its width",
        ),
        (
            ["{at: {cols: full}, id: a, hang-fill: {}}", "{at: {below: a}, hang-line: {deep: 1}}"],
            "slide 1 placement 2 (hang-line): 'a' runs to the bottom of the slide, so nothing "
            "fits below it; bound 'a' with 'rows:'",
        ),
        (
            [
                "{at: {box: {x: 0%, y: 0%, w: 50%, h: 100%}}, id: a, hang-fill: {}}",
                "{at: {below: a}, hang-line: {deep: 1}}",
            ],
            "slide 1 placement 2 (hang-line): 'a' runs to the bottom of the slide, so nothing "
            "fits below it; bound 'a' with a shallower 'box:'",
        ),
        (
            [
                "{at: {box: {x: 0%, y: 0%, w: 50%, h: 92%}}, id: a, hang-fill: {}}",
                "{at: {below: a}, hang-fill: {}}",
            ],
            "slide 1 placement 2 (hang-fill): 'a' runs to the bottom of the slide, so nothing "
            "fits below it; bound 'a' with a shallower 'box:'",
        ),
        (
            [
                "{at: {cols: full, rows: {from: 0, to: 9}}, id: a, hang-fill: {}}",
                "{at: {below: a, cols: left-half}, hang-line: {deep: 1.2}}",
                "{at: {below: a, cols: right-half}, hang-line: {deep: 1.4}}",
            ],
            "slide 1 placement 3 (hang-line): needs 1.40in below 'a' and 1.15in is left above "
            "the bottom margin; shorten what is above it, or split the slide",
        ),
        (
            [
                _A,
                "{at: {below: a}, id: b, hang-fill: {}}",
                "{at: {below: b}, hang-line: {deep: 1}}",
            ],
            "slide 1 placement 3 (hang-line): 'b' takes the rest of the slide, so nothing fits "
            "below it; hang 'b' last",
        ),
        (
            [
                _A,
                "{at: {below: a}, id: b, hang-line: {deep: 3.8}}",
                "{at: {below: b}, hang-fill: {}}",
            ],
            "slide 1 placement 3 (hang-fill): nothing is left below 'b' above the bottom margin; "
            "shorten what is above it, or split the slide",
        ),
        (
            [_A, "{at: {below: a, cols: left-half}, ellipse: {label: A}}"],
            "slide 1 placement 2 (ellipse): needs 5.77in below 'a', as deep as it is wide, and "
            "3.85in is left above the bottom margin; give it fewer 'cols:', shorten what is above "
            "it, or split the slide",
        ),
        (
            [
                _A,
                "{at: {below: a}, hang-line: {deep: 1}}",
                "{at: {below: a}, hang-line: {deep: 1}}",
            ],
            "slide 1 placement 2 (hang-line) overlaps slide 1 placement 3 (hang-line) — hang one "
            "below the other",
        ),
        (
            [
                _A,
                "{at: {cols: full, rows: {from: 9, to: 12}}, hang-fill: {}}",
                "{at: {below: a}, hang-fill: {}}",
            ],
            "slide 1 placement 2 (hang-fill) overlaps slide 1 placement 3 (hang-fill) — the second "
            "takes the rest of the slide; place it with 'rows:' instead",
        ),
        (
            [
                _A,
                "{at: {below: a}, hang-fill: {}}",
                "{at: {cols: full, rows: {from: 9, to: 12}}, hang-fill: {}}",
            ],
            "slide 1 placement 2 (hang-fill) overlaps slide 1 placement 3 (hang-fill) — the first "
            "takes the rest of the slide; place it with 'rows:' instead",
        ),
        (
            [
                _A,
                "{at: {below: a}, hang-line: {deep: 1}}",
                "{at: {cols: full, rows: {from: 4, to: 6}}, hang-fill: {}}",
            ],
            "slide 1 placement 2 (hang-line) overlaps slide 1 placement 3 (hang-fill) — hang one "
            "below the other",
        ),
        (
            [_A, "{at: {cols: left-half, rows: {from: 1, to: 2}}, hang-fill: {}}"],
            "slide 1 placement 1 (card) overlaps slide 1 placement 2 (hang-fill)",
        ),
    ],
)
def test_what_does_not_fit_says_what_to_write_instead(base, entries, said):
    assert _refusal(base, *entries) == said


def test_a_target_too_deep_for_its_own_rows_says_so_itself(base):
    """What hangs from it would otherwise be told there is no room below."""
    rows = "[" + ", ".join(["[a, b]"] * 9) + "]"
    said = _refusal(
        base,
        f"{{at: {{cols: full, rows: {{from: 0, to: 3}}}}, id: t, table: {{rows: {rows}}}}}",
        "{at: {below: t}, hang-line: {deep: 1}}",
    )
    assert said.startswith("slide 1 (component 'table'): 9 rows need ")
