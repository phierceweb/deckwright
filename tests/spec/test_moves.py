"""`extract` on a deck whose placements somebody moved, beside the build that drew them."""

from __future__ import annotations

import copy
import json

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.errors import LayoutError
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.theme.load import resolve_theme

pytestmark = pytest.mark.kept_spec

SPEC = """theme: base
title: Moves
out: out/Moves.pptx
---
title: Two cards, a line and an arrow
place:
  - at: {box: {x: 10%, y: 30%, w: 20%, h: 20%}}
    id: plan
    align: center
    card: {heading: Plan, body: Settle who it is for}
  - at: {box: {x: 60%, y: 30%, w: 20%, h: 20%}}
    id: ship
    card: {heading: Ship, body: Send it}
  - connector: {from: plan, to: ship, arrow: end}
  - at: {box: {x: 10%, y: 70%, w: 60%, h: 15%}}
    anchor: middle
    prose: {rung: head, paragraphs: [Ship it on Friday]}
---
title: A picture, a plate and a mark
place:
  - at: {box: {x: 10%, y: 30%, w: 20%, h: 20%}}
    image: {src: grey.png, alt: Grey}
  - at: {box: {x: 40%, y: 30%, w: 20%, h: 20%}}
    panel: {}
  - at: {box: {x: 70%, y: 30%, w: 10%, h: 10%}}
    icon: {name: target, alt: A target}
  - at: {box: {x: 10%, y: 60%, w: 30%, h: 20%}}
    table: {header: [A, B], rows: [['1', '2'], ['3', '4']]}
  - at: {box: {x: 80%, y: 60%, w: 30%, h: 20%}}
    bleed: true
    panel: {pair: inverse}
"""
PLAN, SHIP, LINE = "s1.plan.card", "s1.ship.card", "s1.p4.prose"
PICTURE, PLATE, MARK, TABLE = "s2.p1.image", "s2.p2.panel", "s2.p3.icon", "s2.p4.table"
MOVED = "moved by hand; drafted where it sits now"


@pytest.fixture
def deck(tmp_path):
    Image.new("RGB", (400, 200), (90, 90, 90)).save(tmp_path / "grey.png")
    spec = tmp_path / "moves.deck.yaml"
    spec.write_text(SPEC)
    return build_deck(spec).deck


def _move(deck, token, *by, only=slice(None)):
    """Move the shapes ``token`` drew ``by`` inches right and down."""

    def drag(shapes):
        for shape in shapes[only]:
            shape.left, shape.top = shape.left + Inches(by[0]), shape.top + Inches(by[1])

    _edit(deck, token, drag)


def _edit(deck, token, change):
    prs = Presentation(str(deck))
    mine = [
        s
        for slide in prs.slides
        for s in slide.shapes
        if s.name.startswith((f"{token}#", f"{token}."))
    ]
    assert mine
    change(mine)
    prs.save(str(deck))


def _draft(deck, theme="base"):
    """Each placement drafted, by the token it was drawn as, and the comments that name one."""
    draft = draft_spec(harvest(deck), title="Draft", theme=str(theme), media="media")
    documents = list(yaml.safe_load_all(draft.text))[1:]
    placed = {}
    for index, document in enumerate(documents, start=1):
        for position, entry in enumerate(document["place"], start=1):
            component = next(
                k
                for k in entry
                if k in ("card", "connector", "prose", "image", "panel", "icon", "table")
            )
            placed[f"s{index}.{entry.get('id', f'p{position}')}.{component}"] = entry
    said = [row[2:].split(": ", 1) for row in draft.text.splitlines() if row.startswith("# s")]
    return placed, dict(said), draft


def _at(entry):
    return {k: float(v.rstrip("%")) for k, v in entry["at"]["box"].items()}


def _near(x, y, w=20, h=20):
    """A box in percent, to the thousandth of an inch the manifest holds."""
    return pytest.approx({"x": x, "y": y, "w": w, "h": h}, abs=0.02)


def test_a_placement_moved_by_hand_is_drafted_where_it_was_put(tmp_path, deck):
    """With every field its spec gave it, and its arrow following; the draft's build draws it
    where the hand left it."""
    _move(deck, PLAN, 1.0, 0.5)
    placed, said, draft = _draft(deck)
    assert _at(placed[PLAN]) == _near(17.5, 36.667)
    assert placed[PLAN]["align"] == "center"
    assert said == {PLAN: MOVED}
    assert _at(placed[SHIP]) == _near(60, 30)

    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    for name, blob in draft.media.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(blob)
    rebuilt = build_deck(again, out=tmp_path / "again.pptx").deck
    drift = read_back(deck, manifest=rebuilt.with_suffix(".manifest.json")).changes
    assert {change.shape for change in drift} == {"s1.p3.connector#1"}


@pytest.mark.parametrize("by", [(0.0, 0.02), (-0.02, 0.0)], ids=["down", "left"])
def test_a_move_past_the_threshold_diff_reports_by_is_a_move(deck, by):
    _move(deck, PLAN, *by)
    assert _draft(deck)[1] == {PLAN: MOVED}
    _move(deck, PLAN, *(-v * 0.75 for v in by))
    placed, said, _ = _draft(deck)
    assert said == {}
    assert _at(placed[PLAN]) == _near(10, 30)


def test_a_slide_the_build_would_refuse_keeps_none_of_its_moves(deck):
    """Two things may overlap in PowerPoint and may not in a build; the other slide's move
    stands."""
    _move(deck, PLAN, 6.0, 0.4)
    _move(deck, LINE, 0.5, 0.0)
    _move(deck, PICTURE, 0.0, 0.3)
    placed, said, _ = _draft(deck)
    left = "drafted where the build put it"
    assert said == {
        PLAN: f"moved by hand to x 55%, y 35%, where it overlaps s1.ship.card; {left}",
        LINE: f"moved by hand to x 14%, y 70%, where s1.plan.card overlaps s1.ship.card; {left}",
        PICTURE: MOVED,
    }
    assert _at(placed[PLAN]) == _near(10, 30)
    assert _at(placed[LINE]) == _near(10, 70, 60, 15)
    assert _at(placed[PICTURE]) == _near(10, 34)


def test_a_move_into_a_region_the_theme_reserves_is_named_and_left(deck, theme_file):
    _move(deck, SHIP, 2.6, 2.6)
    placed, said, _ = _draft(deck, theme_file)
    assert said[SHIP] == (
        "moved by hand to x 80%, y 65%, where it overlaps the reserved region 'logo-wedge'; "
        "drafted where the build put it"
    )
    assert _at(placed[SHIP]) == _near(60, 30)


def test_shapes_moved_apart_are_named_and_left(deck):
    _move(deck, PLAN, 0.5, 0.0, only=slice(1, None))
    placed, said, _ = _draft(deck)
    assert said == {PLAN: "its shapes were moved apart; drafted where the build put it"}
    assert _at(placed[PLAN]) == _near(10, 30)


def _sized(deck, width, height):
    prs = Presentation(str(deck))
    prs.slide_width, prs.slide_height = width, height
    prs.save(str(deck))


@pytest.mark.parametrize(
    ("width", "height", "now"),
    [(10, 7.5, "10.00in x 7.50in"), (13.333, 8.333, "13.33in x 8.33in")],
    ids=["narrower", "deeper"],
)
def test_a_deck_set_to_another_slide_size_says_so_and_judges_no_placement(deck, width, height, now):
    """PowerPoint scales every shape with the slide, so a place in inches says nothing."""
    _move(deck, PLAN, 1.0, 0.5)
    _move(deck, SHIP, 0.5, 0.0, only=slice(1, None))
    _edit(deck, PICTURE, lambda shapes: setattr(shapes[0], "width", Inches(4)))
    _sized(deck, Inches(width), Inches(height))
    placed, said, draft = _draft(deck)
    assert said == {}
    assert _at(placed[PLAN]) == _near(10, 30)
    header = draft.text.split("\ntheme:")[0]
    assert header.endswith(
        f"#\n# Built at 13.33in x 7.50in, and its slides are {now} now:\n"
        "# no placement is compared with the build for a move or a new size."
    )


def test_a_slide_size_another_program_rounded_is_the_one_it_was_built_at(deck):
    _move(deck, PLAN, 1.0, 0.5)
    _sized(deck, 12191695, 6857829)  # 13.333in x 7.5in as LibreOffice saves it
    placed, said, draft = _draft(deck)
    assert said == {PLAN: MOVED}
    assert "Built at" not in draft.text


def _grown(shape, held):
    """What PowerPoint does to a box a retyped line made one line taller, its words held still."""
    frame, line = shape.text_frame, Inches(0.5)
    if held is not None:
        frame._txBody.bodyPr.set("anchor", held)
    frame.paragraphs[0].runs[0].text = "Ship it on Friday, whatever the weather is doing"
    shape.top -= int(line * {None: 0, "t": 0, "ctr": 0.5, "b": 1}[held])
    shape.height += line


@pytest.mark.parametrize("held", [None, "t", "ctr", "b"])
def test_a_box_that_fitted_itself_to_retyped_words_was_not_moved(deck, held):
    _edit(deck, LINE, lambda shapes: _grown(shapes[0], held))
    placed, said, _ = _draft(deck)
    assert said == {}
    assert _at(placed[LINE]) == _near(10, 70, 60, 15)
    _move(deck, LINE, 0.4, -0.2)
    placed, said, _ = _draft(deck)
    assert said == {LINE: MOVED}
    assert _at(placed[LINE]) == _near(13, 67.333, 60, 15)


def test_a_figure_resized_by_hand_is_named_and_its_move_kept(deck):
    def stretch(shapes):
        shapes[0].width, shapes[0].height = Inches(4), Inches(2)

    resized = "resized by hand; drafted at the size the build gave it"
    _edit(deck, PICTURE, stretch)
    assert _draft(deck)[1] == {PICTURE: resized}
    _move(deck, PICTURE, -0.4, 0.0)
    placed, _, draft = _draft(deck)
    assert [row for row in draft.text.splitlines() if PICTURE in row] == [
        f"# {PICTURE}: {resized}",
        f"# {PICTURE}: {MOVED}",
    ]
    assert _at(placed[PICTURE]) == _near(7, 30)


def test_an_icon_resized_by_hand_is_drafted_at_its_new_size(deck):
    def shrink(shapes):
        shapes[0].width = shapes[0].height = int(shapes[0].width / 2)

    _edit(deck, MARK, shrink)
    placed, said, _ = _draft(deck)
    assert (placed[MARK]["icon"]["size"], said) == (0.5, {})


def test_a_table_its_words_made_taller_was_not_resized(deck):
    """PowerPoint grows a row to hold its words, and the frame with it."""

    def grow(shapes):
        shapes[0].table.cell(1, 0).text_frame.paragraphs[0].runs[0].text = "Rather longer"
        shapes[0].height += Inches(0.4)

    _edit(deck, TABLE, grow)
    assert _draft(deck)[1] == {}


def test_a_placement_dragged_off_the_slide_bleeds(deck):
    _move(deck, SHIP, 4.0, 0.0)
    placed, said, _ = _draft(deck)
    assert (placed[SHIP]["bleed"], said) == (True, {SHIP: MOVED})
    assert "bleed" not in placed[PLAN]


def test_a_bleed_its_spec_declared_outlives_a_move_back_onto_the_slide(deck):
    _move(deck, "s2.p5.panel", -4.0, 0.0)
    placed, said, _ = _draft(deck)
    assert placed["s2.p5.panel"]["bleed"] is True
    assert said == {"s2.p5.panel": MOVED}


def test_an_arrow_moved_by_hand_goes_back_between_its_ends(deck):
    _move(deck, "s1.p3.connector", 0.5, 0.5)
    placed, said, _ = _draft(deck)
    assert placed["s1.p3.connector"].keys() == {"connector"}
    assert said == {}


def test_a_card_grouped_by_hand_and_moved_is_drafted_where_the_group_draws_it(deck):
    prs = Presentation(str(deck))
    slide = prs.slides[0]
    group = slide.shapes.add_group_shape([s for s in slide.shapes if s.name.startswith(PLAN)])
    group.left += Inches(1.0)
    prs.save(str(deck))
    placed, said, _ = _draft(deck)
    assert _at(placed[PLAN]) == _near(17.5, 30)
    assert said == {PLAN: MOVED}


@pytest.mark.parametrize(("unboxed", "said_so"), [(1, {PLAN: MOVED}), (None, {})])
def test_a_move_is_judged_by_the_shapes_whose_boxes_were_recorded(deck, unboxed, said_so):
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    for record in [r for r in data["slides"][0]["shapes"] if r["name"].startswith(PLAN)][:unboxed]:
        record.pop("box")
    manifest.write_text(json.dumps(data))
    _move(deck, PLAN, 1.0, 0.0)
    placed, said, _ = _draft(deck)
    assert said == said_so
    assert _at(placed[PLAN]) == _near(17.5 if said_so else 10, 30)


FIRST, SECOND = "s1.p1.prose", "s1.p2.prose"


def _lines(tmp_path, *, anchor="top", below="60%"):
    """Two lines at `lead`, 20pt, the first in a box 0.45in deep: room for one row, not two."""
    spec = tmp_path / "lines.deck.yaml"
    spec.write_text(
        f"""theme: base
title: Lines
out: out/Lines.pptx
---
title: Two lines
place:
  - at: {{box: {{x: 10%, y: 40%, w: 60%, h: 6%}}}}
    anchor: {anchor}
    prose: {{rung: lead, paragraphs: [Ship it on Friday]}}
  - at: {{box: {{x: 10%, y: {below}, w: 60%, h: 6%}}}}
    prose: {{rung: lead, paragraphs: [Then take a rest]}}
"""
    )
    return build_deck(spec).deck


def _split(shapes):
    """Return pressed before the last word of a line."""
    line = shapes[0].text_frame.paragraphs[0]
    words, _, last = line.text.rpartition(" ")
    after = copy.deepcopy(line._p)
    line._p.addnext(after)
    line.runs[0].text = words
    shapes[0].text_frame.paragraphs[1].runs[0].text = last


def _retyped(words):
    def retype(shapes):
        shapes[0].text_frame.paragraphs[0].runs[0].text = words

    return retype


def _builds(tmp_path, draft):
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    return build_deck(again, out=tmp_path / "again.pptx").deck


@pytest.mark.parametrize(("anchor", "top"), [("top", 40), ("middle", 37.813), ("bottom", 35.627)])
def test_a_line_split_by_hand_is_drafted_as_deep_as_it_needs(tmp_path, anchor, top):
    """Two rows of 20pt and the air between them, 0.778in, from the edge `anchor:` holds."""
    deck = _lines(tmp_path, anchor=anchor)
    _edit(deck, FIRST, _split)
    placed, said, draft = _draft(deck)
    assert placed[FIRST]["prose"]["paragraphs"] == ["Ship it on", "Friday"]
    assert _at(placed[FIRST]) == _near(10, top, 60, 10.373)
    assert _at(placed[SECOND]) == _near(10, 60, 60, 6)
    assert said == {FIRST: "made 0.33in deeper to hold its paragraphs"}
    _builds(tmp_path, draft)


def test_a_line_retyped_past_its_box_is_drafted_deeper(tmp_path):
    """Three rows of 20pt, 1.001in."""
    deck = _lines(tmp_path)
    _edit(deck, FIRST, _retyped("Ship it on Friday, whatever the weather is doing by then, " * 3))
    placed, said, draft = _draft(deck)
    assert _at(placed[FIRST]) == _near(10, 40, 60, 13.347)
    assert said == {FIRST: "made 0.55in deeper to hold its paragraphs"}
    _builds(tmp_path, draft)


def test_a_line_that_still_fits_its_box_keeps_it(tmp_path):
    deck = _lines(tmp_path)
    _edit(deck, FIRST, _retyped("Rest"))
    placed, said, _ = _draft(deck)
    assert placed[FIRST]["prose"]["paragraphs"] == ["Rest"]
    assert (_at(placed[FIRST]), said) == (_near(10, 40, 60, 6), {})


def test_a_line_the_drafts_theme_cannot_measure_keeps_its_box_and_says_why(tmp_path):
    """At a rung only the theme the deck was built with has."""
    own = yaml.safe_load(resolve_theme("base").read_text())
    own["name"], own["type"]["ramp"]["quote"] = "own", {"pt": 20}
    theme = tmp_path / "own.theme.yaml"
    theme.write_text(yaml.safe_dump(own, sort_keys=False))
    spec = tmp_path / "quote.deck.yaml"
    spec.write_text("""theme: own
title: Quote
out: out/Quote.pptx
---
title: A slide before it
---
title: Two quotes
place:
  - at: {box: {x: 10%, y: 40%, w: 60%, h: 6%}}
    prose: {rung: quote, paragraphs: [Ship it on Friday]}
  - at: {box: {x: 10%, y: 60%, w: 60%, h: 6%}}
    prose: {rung: lead, paragraphs: [Then take a rest]}
""")
    deck = build_deck(spec, theme_path=theme).deck
    for token in ("s2.p1.prose", "s2.p2.prose"):
        _edit(deck, token, _split)

    def drafted(theme):
        slide = draft_spec(harvest(deck), title="Draft", theme=theme).text.split("---\n")[2]
        said = [row for row in slide.splitlines() if row.startswith("# s2.")]
        return said, [_at(entry)["h"] for entry in yaml.safe_load(slide)["place"]]

    (unmeasured, deeper), depths = drafted("base")
    assert unmeasured.startswith(
        "# s2.p1.prose: its depth was not measured: slide 2 (component 'prose'): 'rung' 'quote' "
        "is not a type rung this theme has; it has "
    )
    assert unmeasured.endswith("; drafted at the depth the build gave it")
    assert deeper == "# s2.p2.prose: made 0.33in deeper to hold its paragraphs"
    assert depths == pytest.approx([6, 10.373], abs=0.02)

    said, depths = drafted(str(theme))
    assert [row.split(": ", 1)[1] for row in said] == [
        "made 0.33in deeper to hold its paragraphs"
    ] * 2
    assert depths == pytest.approx([10.373, 10.373], abs=0.02)


def test_lines_with_no_room_to_deepen_all_keep_their_boxes_and_say_why(tmp_path):
    """The second has the room and stays with the first: a slide's stand or fall together."""
    deck = _lines(tmp_path, below="47%")
    _edit(deck, FIRST, _split)
    _edit(deck, SECOND, _split)
    placed, said, draft = _draft(deck)
    needs = "its paragraphs need 0.78in and its box is 0.45in deep; made that deep, "
    left = "drafted at the depth the build gave it"
    assert said == {
        FIRST: f"{needs}it overlaps {SECOND}; {left}",
        SECOND: f"{needs}{FIRST} overlaps it; {left}",
    }
    assert _at(placed[FIRST]) == _near(10, 40, 60, 6)
    assert _at(placed[SECOND]) == _near(10, 47, 60, 6)
    with pytest.raises(LayoutError, match=r"2 paragraph\(s\) need 0.78in"):
        _builds(tmp_path, draft)


@pytest.mark.parametrize(
    ("down", "top", "deep", "why"),
    [
        (0.375, 45, 10.373, "made 0.33in deeper to hold its paragraphs"),
        (
            0.75,
            50,
            6,
            "its paragraphs need 0.78in and its box is 0.45in deep; made that deep, it overlaps "
            "s1.p2.prose; drafted at the depth the build gave it",
        ),
    ],
)
def test_a_line_moved_and_split_is_deepened_where_it_was_moved_to(tmp_path, down, top, deep, why):
    """And keeps its move where only the depth is refused."""
    deck = _lines(tmp_path)
    _edit(deck, FIRST, _split)
    _move(deck, FIRST, 0.0, down)
    placed, _, draft = _draft(deck)
    assert _at(placed[FIRST]) == _near(10, top, 60, deep)
    assert [row for row in draft.text.splitlines() if row.startswith("# s1.p1.prose: ")] == [
        f"# {FIRST}: {MOVED}",
        f"# {FIRST}: {why}",
    ]


def test_only_a_line_somebody_changed_is_made_deeper(tmp_path):
    """Drafted against a theme whose `lead` is 40pt, neither line fits its box."""
    larger = tmp_path / "larger.theme.yaml"
    larger.write_text("name: larger\ntype: {ramp: {lead: {pt: 40}}}\n")
    deck = _lines(tmp_path)
    _edit(deck, SECOND, _retyped("Rest"))
    placed, said, _ = _draft(deck, larger)
    assert _at(placed[FIRST]) == _near(10, 40, 60, 6)
    assert _at(placed[SECOND]) == _near(10, 60, 60, 8.893)
    assert said == {SECOND: "made 0.22in deeper to hold its paragraphs"}


@pytest.mark.parametrize(
    ("across", "down", "kept"),
    [(0.5, 0.0, False), (-0.5, 0.4, False), (0.0, 0.4, True), (0.005, 0.4, True)],
    ids=["sideways", "both", "down", "down-by-an-unsteady-hand"],
)
def test_a_grid_goes_back_whole_unless_it_moved_only_up_or_down(tmp_path, across, down, kept):
    """Its bars stand at the theme's columns wherever its box is, and its caption does not. What
    else was moved on the slide goes back with it: a slide's moves stand or fall together."""
    spec = tmp_path / "grid.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Grid\nout: out/Grid.pptx\n---\ntitle: The grid\nplace:\n"
        "  - {at: {box: {x: 6%, y: 25%, w: 60%, h: 40%}}, grid: {reserve: false}}\n"
        "  - {id: note, at: {box: {x: 75%, y: 25%, w: 15%, h: 20%}}, panel: {}}\n"
    )
    deck = build_deck(spec).deck
    prs = Presentation(str(deck))
    for shape in prs.slides[0].shapes:
        if shape.name.startswith("s1.p1.grid"):
            shape.left, shape.top = shape.left + Inches(across), shape.top + Inches(down)
        if shape.name.startswith("s1.note"):
            shape.top += Inches(0.75)
    prs.save(str(deck))
    text = draft_spec(harvest(deck), title="Draft", theme="base").text
    grid, note = list(yaml.safe_load_all(text))[1]["place"]
    y = float(grid["at"]["box"]["y"].rstrip("%"))
    assert y == pytest.approx(25 + 100 * down / 7.5 if kept else 25, abs=0.2)
    assert float(grid["at"]["box"]["x"].rstrip("%")) == pytest.approx(6, abs=0.1)
    assert float(note["at"]["box"]["y"].rstrip("%")) == pytest.approx(35 if kept else 25, abs=0.1)
    why = (
        "where s1.p1.grid was moved sideways, and a grid is drawn at the theme's own columns; "
        "drafted where the build put it"
    )
    said = [line for line in text.splitlines() if line.startswith("# s1.")]
    assert [line.split(": ")[0] for line in said] == ["# s1.p1.grid", "# s1.note.panel"]
    assert all(line.endswith("drafted where it sits now" if kept else why) for line in said)


@pytest.mark.parametrize("last", ["grid", "panel"])
def test_a_slide_with_a_grid_moved_whole_and_sideways_goes_back_whole(tmp_path, last):
    grid = "  - {id: g, at: {box: {x: 6%, y: 25%, w: 50%, h: 40%}}, grid: {reserve: false}}\n"
    panel = "  - {id: note, at: {box: {x: 70%, y: 25%, w: 15%, h: 20%}}, panel: {}}\n"
    line = "  - {id: down, connector: {from: [0.6, 0.85], to: g}}\n"
    spec = tmp_path / "whole.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Whole\nout: out/Whole.pptx\n---\ntitle: The grid\nplace:\n"
        + (panel + grid if last == "grid" else grid + panel)
        + line
    )
    deck = build_deck(spec).deck
    prs = Presentation(str(deck))
    for shape in prs.slides[0].shapes:
        if ".chrome" not in shape.name:
            shape.left, shape.top = shape.left + Inches(0.5), shape.top + Inches(0.4)
    prs.save(str(deck))
    placed = list(yaml.safe_load_all(draft_spec(harvest(deck), title="D", theme="base").text))[1]
    found = {entry["id"]: entry for entry in placed["place"]}
    assert _at(found["g"]) == _near(6, 25, 50, 40)
    assert _at(found["note"]) == _near(70, 25, 15, 20)
    assert found["down"]["connector"]["from"] == pytest.approx([0.6, 0.85], abs=0.001)
