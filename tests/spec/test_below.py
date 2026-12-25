"""`at: {below: …}` as it is read: what it may be written with, what it may name, and what a
draft of the deck it built says in its place."""

from __future__ import annotations

from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches

from deckwright.compile import build_deck
from deckwright.errors import SpecError
from deckwright.spec.draft import render_spec
from deckwright.spec.extract import harvest
from deckwright.spec.parse import parse_deck_text

_HEAD = "theme: base\ntitle: T\nout: out/B.pptx\n---\n"
_SLOTS = "{at: {cols: full}, id: slots, table: {rows: [[0, 1]]}}"


def _place(*entries, more=""):
    text = "title: One\nplace:\n" + "".join(f"  - {e}\n" for e in entries) + more
    return parse_deck_text(_HEAD + text, source=Path("b.deck.yaml")).slides


@pytest.mark.parametrize(
    ("at", "kept"),
    [
        ("{below: slots}", {"below": "slots"}),
        ("{below: slots, column: 1}", {"below": "slots", "column": "1"}),
        ("{below: slots, column: '1'}", {"below": "slots", "column": "1"}),
        ("{below: slots, cols: left-half}", {"below": "slots", "cols": "left-half"}),
        ("{below: slots, cols: {from: 0, to: 4}}", {"below": "slots", "cols": (0, 4)}),
    ],
)
def test_what_hangs_keeps_its_target_and_how_wide_it_is(at, kept):
    (slide,) = _place(_SLOTS, f"{{at: {at}, card: {{heading: A}}}}")
    assert slide.place[1].at == kept


def test_an_id_written_as_a_number_can_be_named_as_one():
    (slide,) = _place(
        "{at: {cols: full}, id: 3, table: {rows: [[0]]}}", "{at: {below: 3}, card: {heading: A}}"
    )
    assert slide.place[1].at == {"below": slide.place[0].id}


_WRITTEN = [
    (
        "{at: {below: }, card: {heading: A}}",
        "'below' is the id: of one other placement, got None",
    ),
    (
        "{at: {below: [a, b]}, card: {heading: A}}",
        "'below' is the id: of one other placement, got ['a', 'b']",
    ),
    (
        "{at: {below: {id: slots}}, card: {heading: A}}",
        "'below' is the id: of one other placement, got {'id': 'slots'}",
    ),
    (
        "{at: {below: slots, cols: {from: 9, to: 2}}, card: {heading: A}}",
        "'at': cols from 9 must be less than to 2",
    ),
    (
        "{at: {below: slots, rows: {from: 6, to: 12}}, card: {heading: A}}",
        "'below' sets the top; bound the placement above it with 'rows:' instead",
    ),
    (
        "{at: {below: slots, box: {x: 0%, y: 0%, w: 9%, h: 9%}}, card: {heading: A}}",
        "'below' sets the top; bound the placement above it with 'rows:' instead",
    ),
    (
        "{at: {below: slots, column: 1, cols: full}, card: {heading: A}}",
        "'column' and 'cols' both set the width; keep 'column' to sit under that column, or "
        "'cols' to span the grid",
    ),
    (
        "{at: {column: 1}, card: {heading: A}}",
        "'column' is one of a table's, and nothing here says which table; add 'below' with "
        "the table's id:, or give 'cols' in its place",
    ),
    (
        "{at: {below: slots, column: }, card: {heading: A}}",
        "'column' is the words of one cell in the table's first row, got None",
    ),
    (
        "{at: {below: slots, column: [1, 2]}, card: {heading: A}}",
        "'column' is the words of one cell in the table's first row, got [1, 2]",
    ),
    (
        "{at: {below: slots}, bleed: true, card: {heading: A}}",
        "a placement that bleeds is put where it says; give it a 'box:' in place of 'below'",
    ),
    (
        "{at: {below: slots}, connector: {from: slots, to: slots}}",
        "a connector is drawn between the placements it joins; leave 'at' out",
    ),
    (
        "{at: {below: slots}, split: [{card: {heading: A}}]}",
        "a 'split' has no depth of its own to hang; hang each of these below 'slots' with an "
        "'at' of its own",
    ),
    ("{at: {}, card: {heading: A}}", "'at' needs 'cols', 'box' or 'below'"),
    ("{at: {rows: top-half}, card: {heading: A}}", "'at' needs 'cols', 'box' or 'below'"),
]


@pytest.mark.parametrize(("entry", "said"), _WRITTEN, ids=[e for e, _ in _WRITTEN])
def test_what_below_may_not_be_written_with_is_refused(entry, said):
    with pytest.raises(SpecError) as refused:
        _place(_SLOTS, entry)
    assert str(refused.value) == f"b.deck.yaml: slide 1: placement 2: {said}"


_CARD = "card: {heading: A}"
_NAMED = [
    (
        [f"{{at: {{below: slot}}, {_CARD}}}"],
        "'below' names the id 'slot', which this slide does not declare; ids here: no placement "
        "on this slide has one",
    ),
    (
        [f"{{at: {{below: slot}}, {_CARD}}}", f"{{at: {{cols: full}}, id: slots, {_CARD}}}"],
        "'below' names the id 'slot', which this slide does not declare; ids here: slots",
    ),
    (
        [f"{{at: {{below: a}}, id: a, {_CARD}}}"],
        "this hangs below itself; name the placement above it",
    ),
    (
        [f"{{at: {{below: b}}, id: a, {_CARD}}}", f"{{at: {{below: a}}, id: b, {_CARD}}}"],
        "this hangs below itself, through 'b'; hang one of them from something else",
    ),
    (
        [
            f"{{at: {{below: c}}, id: a, {_CARD}}}",
            f"{{at: {{below: a}}, id: b, {_CARD}}}",
            f"{{at: {{below: b}}, id: c, {_CARD}}}",
        ],
        "this hangs below itself, through 'c' and 'b'; hang one of them from something else",
    ),
    (
        [
            f"{{at: {{below: j}}, {_CARD}}}",
            f"{{at: {{cols: full}}, id: a, {_CARD}}}",
            "{id: j, connector: {from: a, to: a}}",
        ],
        "'below' names 'j', a connector, and nothing hangs from a line; name one of the "
        "placements it joins",
    ),
]


@pytest.mark.parametrize(("entries", "said"), _NAMED)
def test_a_target_nothing_can_hang_from_is_refused(entries, said):
    with pytest.raises(SpecError) as refused:
        _place(*entries)
    assert str(refused.value) == f"b.deck.yaml: slide 1: placement 1: {said}"


def test_what_hangs_from_a_loop_does_not_hide_it():
    """The first placement is in no loop, so the refusal names one that is."""
    with pytest.raises(SpecError, match=r"placement 2: this hangs below itself, through 'b'"):
        _place(
            f"{{at: {{below: a}}, {_CARD}}}",
            f"{{at: {{below: b}}, id: a, {_CARD}}}",
            f"{{at: {{below: a}}, id: b, {_CARD}}}",
        )


_CARRIED = (
    "---\ntitle: Two\ncarry: previous\nplace:\n"
    "  - {at: {cols: full}, id: grid, table: {rows: [[0, 1, 2]]}}\n"
)
_FIRST = (
    "{at: {cols: full}, id: slots, morph: slots, table: {rows: [[0, 1]]}}",
    f"{{at: {{below: slots}}, id: a, morph: a, {_CARD}}}",
)


def test_a_carried_placement_hangs_from_the_new_slides_target():
    first, second = _place(
        *_FIRST,
        more="---\ntitle: Two\ncarry: previous\nplace:\n"
        "  - {at: {cols: left-half}, id: slots, morph: slots, table: {rows: [[0, 1, 2]]}}\n",
    )
    assert [p.at for p in second.place] == [{"cols": "left-half"}, {"below": "slots"}]


def test_a_carried_placement_whose_target_was_dropped_is_refused_by_name():
    with pytest.raises(SpecError) as refused:
        _place(*_FIRST, more=_CARRIED.replace("place:", "drop: [slots]\nplace:"))
    assert str(refused.value) == (
        "b.deck.yaml: slide 2: carried 'a': 'below' names the id 'slots', which this slide "
        "does not declare; ids here: a, grid"
    )


@pytest.mark.kept_spec
@pytest.mark.parametrize(
    "hung",
    [
        "table: {rows: [[0, 1]]}",
        "equation: {tex: a = b, rung: title}",
        "callouts: {items: [{head: One}]}",
        "card: {heading: One}",
        "prose: {paragraphs: [One line.], rung: lead}",
    ],
)
def test_what_hangs_is_drafted_back_with_room_for_itself(tmp_path, hung):
    """Its box is exactly as deep as its words, and the manifest records that to the thousandth."""
    spec = tmp_path / "b.deck.yaml"
    top = "{at: {cols: full, rows: {from: 0, to: 2}}, id: top, panel: {}}"
    spec.write_text(f"{_HEAD}title: One\nplace:\n  - {top}\n  - at: {{below: top}}\n    {hung}\n")
    deck = build_deck(spec).deck
    spec.write_text(render_spec(harvest(deck), title="T", out="out/Again.pptx"))
    again = build_deck(spec).deck

    def boxes(path):
        return [
            (s.left, s.top, s.width, s.height) for s in Presentation(str(path)).slides[0].shapes
        ]

    assert len(boxes(again)) == len(boxes(deck))
    for was, now in zip(boxes(deck), boxes(again), strict=True):
        assert now == pytest.approx(was, abs=Inches(0.002))
