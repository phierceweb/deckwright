"""`extract` puts a slide holding a hand's move, or a box made deeper, to the build: what the build
refuses for more than where the boxes sit is drafted as it was built."""

from __future__ import annotations

import copy

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
from typer.testing import CliRunner

from deckwright.cli import app
from deckwright.compile import build_deck
from deckwright.compile.trial import Trial
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.theme.load import load_theme

pytestmark = pytest.mark.kept_spec

MOVED = "moved by hand; drafted where it sits now"
LEFT = "; drafted where the build put it"
SAME_POINT = (
    "slide 3 (component 'connector'): 'from' and 'to' resolve to the same point on the canvas, "
    "so the line has no direction"
)


def _at(x, y, w, h):
    return {"box": {"x": f"{x}%", "y": f"{y}%", "w": f"{w}%", "h": f"{h}%"}}


def _build(tmp_path, *place, **config):
    """A deck of three slides, ``place`` on the third."""
    spec = tmp_path / "tried.deck.yaml"
    head = {"theme": "base", "title": "Tried", "out": "out/Tried.pptx", **config}
    slides = [{"title": "First"}, {"title": "Second"}, {"title": "Tried", "place": list(place)}]
    spec.write_text(yaml.safe_dump_all([head, *slides]))
    return build_deck(spec).deck


def _move(deck, id, across, down):
    prs = Presentation(str(deck))
    mine = [s for s in prs.slides[2].shapes if s.name.startswith(f"s3.{id}.")]
    assert mine
    for shape in mine:
        shape.left, shape.top = shape.left + Inches(across), shape.top + Inches(down)
    prs.save(str(deck))


def _split(deck, id):
    """Return pressed before the last word of a line."""
    prs = Presentation(str(deck))
    (shape,) = [s for s in prs.slides[2].shapes if s.name.startswith(f"s3.{id}.")]
    line = shape.text_frame.paragraphs[0]
    words, _, last = line.text.rpartition(" ")
    line._p.addnext(copy.deepcopy(line._p))
    line.runs[0].text = words
    shape.text_frame.paragraphs[1].runs[0].text = last
    prs.save(str(deck))


def _draft(tmp_path, deck, tried=None):
    """Each placement of the third slide by its id, and the comments by the id they name. The
    draft is built."""
    draft = draft_spec(
        harvest(deck),
        title="Draft",
        theme="base",
        media="media",
        tried=tried or Trial(load_theme("base")),
    )
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft.text)
    for name, blob in draft.media.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(blob)
    build_deck(again, out=tmp_path / "again.pptx")
    *_, slide = yaml.safe_load_all(draft.text)
    said = [row[5:].split(": ", 1) for row in draft.text.splitlines() if row.startswith("# s3.")]
    return {e["id"]: e for e in slide["place"]}, {name.split(".")[0]: why for name, why in said}


def _box(entry):
    return [round(float(entry["at"]["box"][side].rstrip("%"))) for side in "xywh"]


def test_a_rule_moved_onto_a_plate_of_its_own_colour_goes_back(tmp_path):
    deck = _build(
        tmp_path,
        {"id": "plate", "at": _at(50, 30, 45, 60), "bleed": True, "panel": {"pair": "accent-1"}},
        {"id": "line", "at": _at(6, 40, 20, 2), "rule": {"color": "accent-1"}},
        {"id": "note", "at": _at(6, 60, 20, 10), "panel": {}},
    )
    _move(deck, "line", 6.6, 0.0)
    _move(deck, "note", 0.0, 0.5)
    placed, said = _draft(tmp_path, deck)
    assert (_box(placed["line"]), _box(placed["note"])) == ([6, 40, 20, 2], [6, 60, 20, 10])
    refused = "where the build refuses the slide: slide 3 (component 'rule'): color 'accent-1' is "
    assert said["line"].startswith(f"moved by hand to x 56%, y 40%, {refused}")
    assert said["note"].startswith(f"moved by hand to x 6%, y 67%, {refused}")
    assert all(why.endswith(LEFT) for why in said.values())


def test_a_plate_moved_under_an_arrow_of_its_own_colour_goes_back(tmp_path):
    deck = _build(
        tmp_path,
        {"id": "plate", "at": _at(5, 70, 90, 20), "panel": {"pair": "accent-1"}},
        {"id": "arrow", "connector": {"from": [0.1, 0.5], "to": [0.9, 0.5], "color": "accent-1"}},
    )
    _move(deck, "plate", 0.0, -2.25)
    placed, said = _draft(tmp_path, deck)
    assert _box(placed["plate"]) == [5, 70, 90, 20]
    assert "the build refuses the slide: slide 3 (component 'connector'): color" in said["plate"]
    assert said.keys() == {"plate"}


def _joined(tmp_path):
    return _build(
        tmp_path,
        {"id": "a", "at": _at(6, 40, 20, 20), "card": {"heading": "Plan"}},
        {"id": "b", "at": _at(50, 40, 20, 20), "card": {"heading": "Ship"}},
        {"id": "join", "connector": {"from": "a", "to": "b", "arrow": "end"}},
    )


def test_a_card_pushed_against_the_one_it_is_joined_to_goes_back(tmp_path):
    deck = _joined(tmp_path)
    _move(deck, "b", -0.24 * 13.333, 0.0)
    placed, said = _draft(tmp_path, deck)
    assert _box(placed["b"]) == [50, 40, 20, 20]
    assert said == {
        "b": f"moved by hand to x 26%, y 40%, where the build refuses the slide: {SAME_POINT}{LEFT}"
    }


def test_a_move_the_build_takes_is_kept(tmp_path):
    Image.new("RGB", (40, 20), (90, 90, 90)).save(tmp_path / "grey.png")
    deck = _build(
        tmp_path,
        {"id": "shot", "at": _at(6, 40, 20, 20), "image": {"src": "grey.png", "alt": "Grey"}},
        numbers=True,
    )
    _move(deck, "shot", 1.0, 0.0)
    placed, said = _draft(tmp_path, deck)
    assert (_box(placed["shot"])[:2], said) == ([14, 40], {"shot": MOVED})


def _above(tmp_path):
    """A line 0.45in deep at 20pt, an arrow from under it, and a plate 0.333in below it."""
    return _build(
        tmp_path,
        {
            "id": "line",
            "at": _at(10, 40, 30, 6),
            "prose": {"rung": "lead", "paragraphs": ["Ship it on Friday"]},
        },
        {"id": "plate", "at": _at(10, 50.373, 30, 20), "panel": {}},
        {"id": "join", "connector": {"from": "line", "to": "plate"}},
        {"id": "aside", "at": _at(60, 40, 20, 20), "panel": {}},
    )


def test_a_line_the_build_refuses_deeper_keeps_its_box(tmp_path):
    """Two rows of 20pt need 0.778in, 10.373% of the slide: down to the plate it is joined to."""
    deck = _above(tmp_path)
    _split(deck, "line")
    draft = draft_spec(
        harvest(deck), title="Draft", theme="base", tried=Trial(load_theme("base"))
    ).text
    (said,) = [row for row in draft.splitlines() if row.startswith("# s3.line.")]
    assert said == (
        "# s3.line.prose: its paragraphs need 0.78in and its box is 0.45in deep; made that deep, "
        f"the build refuses the slide: {SAME_POINT}; drafted at the depth the build gave it"
    )
    *_, slide = yaml.safe_load_all(draft)
    assert _box(slide["place"][0]) == [10, 40, 30, 6]


def test_a_box_is_still_deepened_on_a_slide_whose_moves_went_back(tmp_path):
    deck = _build(
        tmp_path,
        {"id": "a", "at": _at(6, 30, 20, 20), "card": {"heading": "Plan"}},
        {"id": "b", "at": _at(50, 30, 20, 20), "card": {"heading": "Ship"}},
        {"id": "join", "connector": {"from": "a", "to": "b"}},
        {
            "id": "line",
            "at": _at(10, 60, 30, 6),
            "prose": {"rung": "lead", "paragraphs": ["Ship it on Friday"]},
        },
    )
    _move(deck, "b", -0.24 * 13.333, 0.0)
    _split(deck, "line")
    placed, said = _draft(tmp_path, deck)
    assert (_box(placed["b"]), _box(placed["line"])) == ([50, 30, 20, 20], [10, 60, 30, 10])
    assert said["b"].endswith(f"{SAME_POINT}{LEFT}")
    assert said["line"] == "made 0.33in deeper to hold its paragraphs"


def test_only_a_slide_with_a_kept_move_or_a_deeper_box_is_tried(tmp_path):
    asked = []

    def tried(text, media):
        asked.append(text)

    deck = _joined(tmp_path)
    _draft(tmp_path, deck, tried)
    _move(deck, "b", -0.35 * 13.333, 0.0)  # onto the other card, which its box alone rules out
    _draft(tmp_path, deck, tried)
    assert asked == []
    _move(deck, "b", 0.36 * 13.333, 0.0)
    _draft(tmp_path, deck, tried)
    assert len(asked) == 1


def test_extract_puts_a_moved_slide_to_the_build(tmp_path):
    deck = _joined(tmp_path)
    _move(deck, "b", -0.24 * 13.333, 0.0)
    out = tmp_path / "drafted.deck.yaml"
    done = CliRunner().invoke(app, ["extract", str(deck), "-o", str(out)])
    assert done.exit_code == 0
    assert f"where the build refuses the slide: {SAME_POINT}{LEFT}" in out.read_text()


def _beside_a_title(tmp_path, x):
    """A dark panel ``x`` percent across, beside a title at the side in the ink of a light slide."""
    spec = tmp_path / "side.deck.yaml"
    title = "The claim a list stands beside and which takes the whole of its own column"
    place = [
        {"id": "deep", "at": _at(x, 25, 40, 60), "panel": {"pair": "inverse"}},
        {"id": "small", "at": _at(94, 25, 4, 10), "panel": {}},
    ]
    head = {"theme": "base", "title": "Side", "out": "out/Side.pptx"}
    slide = {"title": title, "chrome": "side", "background": "page", "place": place}
    spec.write_text(yaml.safe_dump_all([head, {"title": "One"}, {"title": "Two"}, slide]))
    return build_deck(spec).deck


def _by_the_command(deck):
    """The third slide's boxes and comments, as `extract` writes them."""
    out = deck.with_name("draft.deck.yaml")
    done = CliRunner().invoke(app, ["extract", str(deck), "--out", str(out), "--force"])
    assert done.exit_code == 0, done.output
    *_, slide = yaml.safe_load_all(out.read_text())
    said = [row[5:].split(": ", 1) for row in out.read_text().splitlines() if row[:5] == "# s3."]
    return {e["id"]: _box(e) for e in slide["place"]}, dict(said)


def test_a_placement_moved_to_where_the_titles_plate_would_hide_it_goes_back(tmp_path):
    deck = _beside_a_title(tmp_path, 50)
    _move(deck, "deep", -13.333 * 0.25, 0.0)
    _move(deck, "small", 0.0, 0.75)
    boxes, said = _by_the_command(deck)
    assert boxes == {"deep": [50, 25, 40, 60], "small": [94, 25, 4, 10]}
    plate = "chrome 'title' needed a plate of the slide's paper, which covers part of s3.deep.panel"
    assert said["deep.panel"] == f"moved by hand to x 25%, y 25%, where {plate} (panel){LEFT}"
    assert said["small.panel"].endswith(f"{plate} (panel){LEFT}")


def test_a_placement_moved_clear_of_the_titles_plate_is_kept_there(tmp_path):
    deck = _beside_a_title(tmp_path, 50)
    _move(deck, "deep", 0.0, 0.75)
    boxes, said = _by_the_command(deck)
    assert boxes["deep"] == [50, 35, 40, 60] and said == {"deep.panel": MOVED}


def test_a_move_on_a_slide_whose_title_was_plated_already_is_kept(tmp_path):
    """It hides no more than the build did."""
    deck = _beside_a_title(tmp_path, 25)
    _move(deck, "small", 0.0, 0.75)
    boxes, said = _by_the_command(deck)
    assert boxes["small"] == [94, 35, 4, 10] and said == {"small.panel": MOVED}


@pytest.mark.parametrize(("across", "kept"), [(-1.0, False), (0.4, True), (0.0, True)])
def test_a_placement_the_titles_plate_hid_in_part_goes_back_where_more_would_be_hidden(
    tmp_path, across, kept
):
    deck = _beside_a_title(tmp_path, 25)
    _move(deck, "deep", across, 0.375)
    boxes, said = _by_the_command(deck)
    assert boxes["deep"] == ([25 + across * 7.5, 30, 40, 60] if kept else [25, 25, 40, 60])
    assert (said["deep.panel"] == MOVED) == kept


def test_a_card_moved_under_a_title_that_still_reads_on_it_is_kept_there(tmp_path):
    """The words lie over it with no plate, as they do in the edited deck."""
    deck = _build(tmp_path, {"id": "note", "at": _at(6, 40, 30, 20), "card": {"heading": "Plan"}})
    _move(deck, "note", 0.0, -2.6)
    boxes, said = _by_the_command(deck)
    assert boxes["note"] == [6, 5, 30, 20] and said == {"note.card": MOVED}


def test_a_comment_on_a_refused_slide_names_no_folder_of_this_machine(tmp_path, monkeypatch):
    """The glyph is the build theme's own, which the drafting theme does not have."""
    folder = tmp_path / "home of somebody" / "brand-icons"
    folder.mkdir(parents=True)
    (folder / "brandmark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<path d="M2 2 L22 2 L12 22 Z"/></svg>'
    )
    monkeypatch.setenv("DECKWRIGHT_ICON_DIR", str(folder))
    mark = {"icon": {"name": "brandmark", "alt": "Ours"}}
    deck = _build(tmp_path, {"id": "mark", "at": _at(50, 40, 10, 20), **mark})
    (folder / "brandmark.svg").unlink()
    _move(deck, "mark", 0.5, 0.0)
    _, said = _by_the_command(deck)
    text = deck.with_name("draft.deck.yaml").read_text()
    assert "no icon 'brandmark' in brand-icons, glyphs.zip" in said["mark.icon"]
    assert str(tmp_path) not in text and "glyphs.zip" in text and "/glyphs.zip" not in text


def test_a_file_the_build_cannot_read_is_named_without_the_trials_folder(tmp_path):
    spec = "theme: base\ntitle: T\n---\nplace:\n- at: {cols: full}\n  image: {src: media/no.png, alt: A}\n"
    said = Trial(load_theme("base"))(spec, {})
    assert said and "media/no.png" in said and "deckwright-trial" not in said


@pytest.mark.parametrize(
    ("hidden", "built", "named"),
    [
        ({"one": 1.004}, {"one": 1.0}, None),
        ({"one": 0.004}, {}, None),
        ({"one": 1.006}, {"one": 1.0}, "one"),
        ({"one": 2.0, "two": 1.0}, {"one": 1.0}, "two"),
        ({"one": 1.0, "two": 1.0}, {"one": 1.0, "two": 2.0}, None),
    ],
    ids=["rounding", "a-hair", "more", "the-new-one-is-named", "less"],
)
def test_a_move_is_kept_unless_a_plate_would_hide_more(tmp_path, hidden, built, named):
    """``hidden`` is what the slide's plates hide with the move kept, and ``built`` without it."""
    deck = _build(tmp_path, {"id": "note", "at": _at(6, 40, 30, 20), "card": {"heading": "Plan"}})
    _move(deck, "note", 0.0, 0.375)
    draft = draft_spec(
        harvest(deck),
        title="Draft",
        theme="base",
        tried=lambda text, media: None,
        covered=lambda text, media: hidden if "y: 45%" in text else built,
    )
    said = [row for row in draft.text.splitlines() if row.startswith("# s3.note.card")]
    assert said[0].endswith(MOVED if named is None else f"where {named}{LEFT}")
