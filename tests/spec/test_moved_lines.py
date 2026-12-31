"""`extract` on a deck whose lines somebody moved: those with an end at a point have a place of
their own, and one between two placements goes where they are."""

from __future__ import annotations

import json

import pytest
import yaml
from pptx import Presentation
from pptx.util import Inches

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest

pytestmark = pytest.mark.kept_spec

SPEC = """theme: base
title: Lines
out: out/Lines.pptx
---
title: Lines and a card
place:
  - {id: plan, at: {box: {x: 10%, y: 70%, w: 20%, h: 10%}}, panel: {}}
  - {id: ship, at: {box: {x: 70%, y: 70%, w: 20%, h: 10%}}, panel: {}}
  - {id: straight, connector: {from: [0.4, 0.3], to: [0.2, 0.4], arrow: end, weight: 3}}
  - {id: elbow, connector: {from: [0.7, 0.4], to: [0.5, 0.3], kind: elbow}}
  - {id: curved, connector: {from: [0.8, 0.5], to: [0.9, 0.3], kind: curved}}
  - {id: into, connector: {from: [0.2, 0.5], to: plan}}
  - {id: out, connector: {from: ship, to: [0.8, 0.95]}}
  - {id: joins, connector: {from: plan, to: ship}}
"""
MOVED = "moved by hand; drafted where it sits now"
PULLED = "its ends were moved apart; drafted where the build put it"
FREE = {
    "straight": ([0.4, 0.3], [0.2, 0.4]),
    "elbow": ([0.7, 0.4], [0.5, 0.3]),
    "curved": ([0.8, 0.5], [0.9, 0.3]),
}


@pytest.fixture
def deck(tmp_path):
    spec = tmp_path / "lines.deck.yaml"
    spec.write_text(SPEC)
    return build_deck(spec).deck


def _edit(deck, change, *ids):
    """``change`` each shape the placements ``ids`` drew."""
    prs = Presentation(str(deck))
    for id in ids:
        (shape,) = [s for s in prs.slides[0].shapes if s.name.split(".")[1] == id]
        change(shape)
    prs.save(str(deck))


def _by(across, down):
    def drag(shape):
        shape.left, shape.top = shape.left + Inches(across), shape.top + Inches(down)

    return drag


def _draft(deck):
    """Each placement drafted by its id, the comments by the id they name, and the draft."""
    draft = draft_spec(harvest(deck), title="Draft", theme="base")
    _, document = yaml.safe_load_all(draft.text)
    said = [row[5:].split(": ", 1) for row in draft.text.splitlines() if row.startswith("# s1.")]
    return (
        {entry["id"]: entry for entry in document["place"]},
        {name.split(".")[0]: why for name, why in said},
        draft,
    )


def _ends(placed, id):
    line = placed[id]["connector"]
    return line["from"], line["to"]


def _on(point, by):
    """A point of the canvas, 13.333in by 7.5in, ``by`` inches further on."""
    return pytest.approx([point[0] + by[0] / 13.333, point[1] + by[1] / 7.5], abs=0.0002)


@pytest.mark.parametrize("by", [(1.0, 0.5), (0.0, -0.02), (-0.02, 0.0)])
@pytest.mark.parametrize("id", FREE)
def test_a_line_moved_whole_is_drafted_with_both_its_points_moved(deck, id, by):
    _edit(deck, _by(*by), id)
    placed, said, _ = _draft(deck)
    start, end = FREE[id]
    assert _ends(placed, id) == (_on(start, by), _on(end, by))
    assert said == {id: MOVED}


def test_a_moved_line_keeps_its_other_fields_and_is_drawn_where_it_was_left(tmp_path, deck):
    _edit(deck, _by(-0.7, 0.4), *FREE)
    placed, _, draft = _draft(deck)
    line = placed["straight"]["connector"]
    assert (line["arrow"], line["weight"], placed["elbow"]["connector"]["kind"]) == (
        "end",
        3,
        "elbow",
    )
    assert "at" not in placed["straight"]
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    rebuilt = build_deck(again, out=tmp_path / "again.pptx").deck
    assert read_back(deck, manifest=rebuilt.with_suffix(".manifest.json")).changes == ()


def test_a_line_nudged_less_than_diff_reports_was_not_moved(deck):
    _edit(deck, _by(0.005, -0.005), *FREE)
    placed, said, _ = _draft(deck)
    assert said == {}
    assert _ends(placed, "straight") == ([0.4, 0.3], [0.2, 0.4])


def _pull_start(shape):
    shape.begin_x += Inches(0.5)


def _pull_end(shape):
    shape.end_y += Inches(0.5)


def _stretch(shape):
    shape.width += Inches(0.5)


def _turn_round(shape):
    """Flipped both ways: the same line, pointing the other way."""
    for key in ("flipH", "flipV"):
        xfrm = shape._element.spPr.xfrm
        xfrm.set(key, "0" if xfrm.get(key) == "1" else "1")


@pytest.mark.parametrize(
    ("id", "change"),
    [
        ("straight", _pull_start),
        ("straight", _pull_end),
        ("curved", _pull_end),
        ("elbow", _stretch),
        ("straight", _turn_round),
        ("elbow", _turn_round),
    ],
)
def test_a_line_with_one_end_pulled_is_named_and_left(deck, id, change):
    _edit(deck, change, id)
    placed, said, _ = _draft(deck)
    assert _ends(placed, id) == FREE[id]
    assert said == {id: PULLED}


def test_a_line_from_a_point_to_a_card_moves_with_the_card(deck):
    """At either end: the point goes as far as the card did, and the card's end stays its id."""
    _edit(deck, _by(-0.5, -0.4), "plan", "into")
    _edit(deck, _by(0.3, -0.2), "ship", "out")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == (_on([0.2, 0.5], (-0.5, -0.4)), "plan")
    assert _ends(placed, "out") == ("ship", _on([0.8, 0.95], (0.3, -0.2)))
    assert said == dict.fromkeys(["plan", "into", "ship", "out"], MOVED)


def _listed_first(tmp_path, text=SPEC):
    """The deck of a spec that lists ``into`` and ``out`` before the cards they end at."""
    header, slide = text.split("place:\n")
    rows = slide.splitlines(keepends=True)
    lines = [row for row in rows if row.startswith(("  - {id: into,", "  - {id: out,"))]
    spec = tmp_path / "first.deck.yaml"
    spec.write_text(header + "place:\n" + "".join(lines + [r for r in rows if r not in lines]))
    return build_deck(spec).deck


def _sent_to_back(tmp_path):
    """The deck with ``into`` and ``out`` put behind everything else on the slide, by hand."""
    spec = tmp_path / "back.deck.yaml"
    spec.write_text(SPEC)
    deck = build_deck(spec).deck

    def send(shape):
        shape._element.getparent().insert(2, shape._element)

    _edit(deck, send, "into", "out")
    return deck


@pytest.mark.parametrize("order", [_listed_first, _sent_to_back])
def test_a_line_that_lies_before_its_card_moves_with_it(tmp_path, order):
    deck = order(tmp_path)
    _edit(deck, _by(-0.5, -0.4), "plan", "into")
    _edit(deck, _by(0.3, -0.2), "ship", "out")
    placed, said, _ = _draft(deck)
    assert set(list(placed)[:2]) == {"into", "out"}
    assert _ends(placed, "into") == (_on([0.2, 0.5], (-0.5, -0.4)), "plan")
    assert _ends(placed, "out") == ("ship", _on([0.8, 0.95], (0.3, -0.2)))
    assert said == dict.fromkeys(["plan", "into", "ship", "out"], MOVED)


@pytest.mark.parametrize("order", [_listed_first, _sent_to_back])
def test_a_line_that_lies_before_its_card_and_goes_another_way_is_named(tmp_path, order):
    deck = order(tmp_path)
    _edit(deck, _by(0.0, -0.4), "plan")
    _edit(deck, _by(0.0, 0.4), "into")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == ([0.2, 0.5], "plan")
    assert said == {"plan": MOVED, "into": PULLED}


def test_a_line_finds_the_card_it_ends_at_by_id_where_a_morph_names_its_shapes(tmp_path):
    deck = _listed_first(tmp_path, SPEC.replace("{id: plan,", "{id: plan, morph: town,"))
    _edit(deck, _by(-0.5, -0.4), "town", "into")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == (_on([0.2, 0.5], (-0.5, -0.4)), "plan")
    assert said == {"into": MOVED}


def test_a_line_that_ends_at_another_line_moves_with_it(tmp_path):
    spec = tmp_path / "chain.deck.yaml"
    spec.write_text(SPEC + "  - {id: chained, connector: {from: [0.6, 0.6], to: straight}}\n")
    deck = build_deck(spec).deck
    _edit(deck, _by(0.4, 0.3), "straight", "chained")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "chained") == (_on([0.6, 0.6], (0.4, 0.3)), "straight")
    assert said == {"straight": MOVED, "chained": MOVED}


@pytest.mark.parametrize("id", ["into", "out"])
def test_a_line_dragged_off_the_card_it_ends_at_is_named_and_left(deck, id):
    _edit(deck, _by(0.5, 0.0), id)
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == ([0.2, 0.5], "plan")
    assert _ends(placed, "out") == ("ship", [0.8, 0.95])
    assert said == {id: PULLED}


def test_a_line_goes_with_a_card_moved_alone_and_nothing_is_said_of_it(deck):
    """Nor of one whose end was dragged after the card: the draft draws both alike."""
    _edit(deck, _by(0.0, -0.4), "plan", "ship")

    def follow(shape):
        shape.end_y -= Inches(0.4)

    _edit(deck, follow, "into")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == ([0.2, 0.5], "plan")
    assert _ends(placed, "out") == ("ship", [0.8, 0.95])
    assert said == {"plan": MOVED, "ship": MOVED}


def test_a_line_whose_card_went_another_way_is_named_and_left(deck):
    _edit(deck, _by(0.0, -0.4), "plan")
    _edit(deck, _by(0.0, 0.4), "into")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "into") == ([0.2, 0.5], "plan")
    assert said == {"plan": MOVED, "into": PULLED}


def test_a_line_between_two_cards_is_not_judged(deck):
    _edit(deck, _by(0.0, 0.5), "joins")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "joins") == ("plan", "ship")
    assert said == {}


def test_a_moved_line_goes_back_with_its_slides_other_moves(deck):
    _edit(deck, _by(0.5, 0.0), "straight")
    _edit(deck, _by(7.5, 0.0), "plan")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "straight") == ([0.4, 0.3], [0.2, 0.4])
    assert said["straight"].startswith("moved by hand to x 24%, y 30%, where ")
    assert "s1.plan.panel overlaps s1.ship.panel" in said["straight"]
    assert said["straight"].endswith("; drafted where the build put it")


def test_a_line_moved_off_the_slide_bleeds(tmp_path, deck):
    _edit(deck, _by(2.0, 0.0), "curved")
    placed, said, draft = _draft(deck)
    assert _ends(placed, "curved") == (_on([0.8, 0.5], (2.0, 0)), _on([0.9, 0.3], (2.0, 0)))
    assert placed["curved"]["bleed"] is True
    assert said == {"curved": MOVED}
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    build_deck(again, out=tmp_path / "again.pptx")


def test_a_line_grouped_by_hand_and_moved_is_drafted_where_the_group_draws_it(deck):
    prs = Presentation(str(deck))
    slide = prs.slides[0]
    group = slide.shapes.add_group_shape(
        [s for s in slide.shapes if s.name.startswith(("s1.straight.", "s1.elbow."))]
    )
    group.left += Inches(1.0)
    prs.save(str(deck))
    placed, said, _ = _draft(deck)
    assert _ends(placed, "straight") == (_on([0.4, 0.3], (1, 0)), _on([0.2, 0.4], (1, 0)))
    assert said == {"straight": MOVED, "elbow": MOVED}


def test_a_line_written_as_a_quarter_turn_is_read_as_it_is_drawn(deck):
    """Its box upright, 0.75in by 2.667in about the same centre, as LibreOffice writes one."""

    def turn(shape):
        across, down = shape.left + shape.width // 2, shape.top + shape.height // 2
        shape.width, shape.height = shape.height, shape.width
        shape.left, shape.top = across - shape.width // 2, down - shape.height // 2
        shape._element.spPr.xfrm.attrib.pop("flipH")
        shape._element.spPr.xfrm.set("rot", "5400000")

    _edit(deck, turn, "straight")
    assert _draft(deck)[1] == {}
    _edit(deck, _by(1.0, 0.5), "straight")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "straight") == (_on([0.4, 0.3], (1, 0.5)), _on([0.2, 0.4], (1, 0.5)))
    assert said == {"straight": MOVED}


def test_a_line_with_no_box_in_the_manifest_is_not_judged(deck):
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    for record in data["slides"][0]["shapes"]:
        if record["name"].startswith("s1.straight."):
            del record["box"]
    manifest.write_text(json.dumps(data))
    _edit(deck, _by(1.0, 0.0), "straight")
    placed, said, _ = _draft(deck)
    assert _ends(placed, "straight") == ([0.4, 0.3], [0.2, 0.4])
    assert said == {}


TWICE = """theme: base
title: Lines
out: out/Lines.pptx
---
title: A name used twice, and a line to a line
place:
  - {id: plan, at: {box: {x: 10%, y: 70%, w: 15%, h: 8%}}, panel: {}}
  - {id: ship, at: {box: {x: 60%, y: 45%, w: 15%, h: 8%}}, panel: {}}
  - {morph: plan, at: {box: {x: 10%, y: 45%, w: 15%, h: 8%}}, panel: {}}
  - {id: into, connector: {from: [0.2, 0.4], to: plan}}
  - {id: joins, connector: {from: plan, to: ship}}
  - {id: down, connector: {from: [0.45, 0.4], to: joins}}
"""


@pytest.fixture
def twice(tmp_path):
    spec = tmp_path / "twice.deck.yaml"
    spec.write_text(TWICE)
    deck = build_deck(spec).deck
    prs = Presentation(str(deck))
    names = [s.name for s in prs.slides[0].shapes if ".chrome" not in s.name]

    def drag(by):
        """Each placement ``by`` its place in the spec."""
        for place, (across, down) in by.items():
            (shape,) = [s for s in prs.slides[0].shapes if s.name == names[place]]
            shape.left, shape.top = shape.left + Inches(across), shape.top + Inches(down)
        prs.save(str(deck))
        draft = draft_spec(harvest(deck), title="Draft", theme="base").text
        place = list(yaml.safe_load_all(draft))[1]["place"]
        said = {row.split(": ", 1)[1] for row in draft.splitlines() if ".connector: " in row}
        return {p["id"]: p["connector"]["from"] for p in place if "connector" in p}, said

    return drag


def test_a_line_goes_by_the_card_it_ends_at_and_not_by_a_morph_of_that_name(twice):
    from_, said = twice({0: (0.4, -0.3), 2: (-0.3, 0.2), 3: (0.4, -0.3)})
    assert from_["into"] == _on([0.2, 0.4], (0.4, -0.3))
    assert MOVED in said and PULLED not in said


def test_a_line_that_went_with_only_the_morph_of_that_name_is_pulled_apart(twice):
    from_, said = twice({2: (0.4, -0.3), 3: (0.4, -0.3)})
    assert from_["into"] == [0.2, 0.4] and PULLED in said


def test_a_line_to_a_line_between_two_cards_goes_as_the_cards_do(twice):
    from_, said = twice({place: (0.4, -0.3) for place in range(6)})
    assert from_["down"] == _on([0.45, 0.4], (0.4, -0.3)) and PULLED not in said


@pytest.mark.parametrize("ship", [(0.0, 0.0), (-0.4, 0.3)], ids=["left", "another-way"])
def test_a_line_to_a_line_whose_cards_parted_is_pulled_apart(twice, ship):
    by = (0.4, -0.3)
    from_, said = twice({0: by, 1: ship, 3: by, 4: by, 5: by})
    assert from_["down"] == [0.45, 0.4] and PULLED in said


BOXED = """theme: base
title: Lines
out: out/Lines.pptx
---
title: A line in a box of its own
place:
  - {id: plan, at: {box: {x: 10%, y: 60%, w: 20%, h: 10%}}, panel: {}}
  - {id: ship, at: {box: {x: 60%, y: 60%, w: 20%, h: 10%}}, panel: {}}
  - id: joins
    at: {box: {x: 20%, y: 40%, w: 50%, h: 20%}}
    bleed: true
    connector: {from: plan, to: ship}
  - {id: down, connector: {from: [0.45, 0.2], to: joins}}
"""


@pytest.fixture
def boxed(tmp_path):
    spec = tmp_path / "boxed.deck.yaml"
    spec.write_text(BOXED)
    return build_deck(spec).deck


@pytest.mark.parametrize(
    ("went", "down"),
    [
        (("plan", "ship", "joins", "down"), [6.5, 2.4, 0.0, 1.5]),
        (("plan", "ship"), [6.0, 1.5, 0.0, 1.5]),
        (("joins", "down"), [6.0, 1.5, 0.0, 1.5]),
    ],
    ids=["whole-slide", "its-cards-alone", "the-lines-alone"],
)
def test_a_line_that_ends_at_a_line_in_a_box_of_its_own_is_not_bent(tmp_path, boxed, went, down):
    """``down`` is its left, top, width and height once the draft is built, in inches: upright, as
    it lay in the file or as the build put it."""
    _edit(boxed, _by(0.5, 0.9), *went)
    _, _, draft = _draft(boxed)
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    shapes = Presentation(str(build_deck(again).deck)).slides[0].shapes
    (line,) = [s for s in shapes if s.name.startswith("s1.down.connector")]
    lies = [v / 914400 for v in (line.left, line.top, line.width, line.height)]
    assert lies == pytest.approx(down, abs=0.01)
