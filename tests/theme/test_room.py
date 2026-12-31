"""A deck's `room:` — every size raised for the farthest seat, and what reads it afterwards."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.util import Pt

from deckwright.compile import build_deck
from deckwright.compile.trial import Trial
from deckwright.errors import LayoutError, SpecError
from deckwright.qa.runner import run_qa
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.theme.load import load_theme, resolve_theme
from deckwright.theme.model import Theme
from deckwright.theme.room import for_room
from deckwright.theme.scale import Scale


def _sizes(theme: Theme, *roles: str) -> list[float]:
    return [round(theme.style(role).size, 2) for role in roles]


def _spec(tmp_path, *slides, name="deck", **config):
    path = tmp_path / f"{name}.deck.yaml"
    head = {"theme": "base", "title": "T", "out": f"out/{name}.pptx", **config}
    path.write_text(yaml.safe_dump_all([head, *slides], sort_keys=False))
    return path


def _card(words: int) -> dict:
    """A card in the top half; at 16pt it holds 45 words and at 20pt it does not."""
    body = " ".join(["word"] * words)
    at = {"cols": "left-half", "rows": "top-half"}
    return {"title": "A card", "place": [{"at": at, "card": {"heading": "Head", "body": body}}]}


def test_every_rung_is_raised_by_the_factor_that_sets_body_for_the_room():
    base = load_theme("base")
    roles = ("body", "title", "display", "kicker")
    assert _sizes(base, *roles) == [16, 34, 46, 13]
    assert _sizes(for_room(base, 5), *roles) == [20, 42.5, 57.5, 16.25]
    assert _sizes(for_room(base, 6), *roles) == [24, 51, 69, 19.5]
    assert for_room(base, 6).min_pt == base.min_pt


def test_the_size_follows_the_slides_height():
    """A 5.625in slide is three quarters as tall, so three quarters of the size reads as far."""
    base = load_theme("base")
    short = Scale(10.0, 5.625)
    ramp = {role: replace(rung, scale=short) for role, rung in base.ramp.items()}
    small = replace(base, scale=short, ramp=ramp)
    assert _sizes(small, "body") == [12]
    assert _sizes(for_room(small, 6), "body") == [18]


@pytest.mark.parametrize(("room", "title", "body"), [(5, 42.5, 20), (4.1, 34.85, 16.4)])
def test_a_size_is_written_whole_and_not_a_hundredth_short(room, title, body):
    raised = for_room(load_theme("base"), room)
    written = [Pt(raised.style(role).size).centipoints for role in ("title", "body")]
    assert written == [round(title * 100), round(body * 100)]


@pytest.mark.parametrize("room", [None, 3, 4])
def test_a_theme_already_read_from_there_is_left_as_it_is(room):
    base = load_theme("base")
    assert for_room(base, room) is base


def test_a_raised_theme_has_a_hash_of_its_own_and_the_same_one_each_time():
    base = load_theme("base")
    hashes = [for_room(base, room).hash for room in (5, 5.0, 6)]
    assert hashes[0] == hashes[1] != hashes[2]
    assert base.hash not in hashes


def test_a_build_is_set_at_the_rooms_sizes_and_records_the_room(tmp_path):
    slide = {"title": "One", "place": [{"at": {"cols": "full"}, "bullets": {"items": ["A point"]}}]}
    built = build_deck(_spec(tmp_path, slide, room=5))
    words = {
        run.text: run.font.size.pt
        for shape in Presentation(str(built.deck)).slides[0].shapes
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs
    }
    assert set(words.values()) == {42.5, 20} and words["One"] == 42.5
    assert json.loads(built.manifest.read_text())["room"] == 5


def test_a_stats_tile_holds_its_words_at_the_rooms_sizes(tmp_path):
    """Three rows of label under a 42.5pt number need 1.86in, over the 1.5in a tile starts at."""
    label = "boats counted from the harbour wall since spring"
    items = [{"value": "412", "label": label}] + [{"value": "8", "label": "x"}] * 3
    slide = {"title": "One", "place": [{"at": {"cols": "full"}, "stats": {"items": items}}]}
    built = build_deck(_spec(tmp_path, slide, room=5))
    assert [f.check for f in run_qa(built.deck, render=False).findings] == []
    tiles = [
        shape.height / 914400
        for shape in Presentation(str(built.deck)).slides[0].shapes
        if "roundRect" in shape._element.xml
    ]
    assert tiles == [pytest.approx(1.863, abs=0.002)] * 4


def test_a_theme_handed_to_the_build_is_raised_for_the_room_too(tmp_path):
    base = load_theme("base")
    spec = _spec(tmp_path, {"title": "One"}, room=5)
    built = build_deck(spec, theme=base, theme_path=resolve_theme("base"))
    (shape,) = Presentation(str(built.deck)).slides[0].shapes
    assert shape.text_frame.paragraphs[0].runs[0].font.size.pt == 42.5


def test_a_deck_with_no_room_records_none(tmp_path):
    built = build_deck(_spec(tmp_path, {"title": "One"}))
    assert "room" not in json.loads(built.manifest.read_text())


@pytest.mark.parametrize(("room", "size"), [(3, 34.0), (12, 102.0)])
def test_a_room_at_either_end_builds_and_makes_nothing_smaller(tmp_path, room, size):
    built = build_deck(_spec(tmp_path, {"title": "One"}, room=room))
    (shape,) = Presentation(str(built.deck)).slides[0].shapes
    assert shape.text_frame.paragraphs[0].runs[0].font.size.pt == size


@pytest.mark.parametrize("room", [2.9, 12.5, "back row", True, [5], float("nan")], ids=str)
def test_a_room_that_is_no_number_from_3_to_12_is_refused(tmp_path, room):
    with pytest.raises(SpecError, match="'room' must be a number from 3 to 12, how many screen"):
        build_deck(_spec(tmp_path, {"title": "One"}, room=room))


def test_a_slide_the_room_makes_too_large_is_refused_with_the_room_named(tmp_path):
    build_deck(_spec(tmp_path, _card(45)))
    with pytest.raises(LayoutError) as refused:
        build_deck(_spec(tmp_path, _card(45), room=5))
    message = str(refused.value)
    assert message.startswith("slide 1 (component 'card'): the card's type wants ")
    assert message.endswith("; it fits without 'room: 5', which sets body text at 20pt")


def test_two_slides_too_large_for_the_room_are_listed_and_the_room_named_once(tmp_path):
    with pytest.raises(LayoutError) as refused:
        build_deck(_spec(tmp_path, _card(45), {"title": "Fine"}, _card(45), room=5.5))
    lines = str(refused.value).splitlines()
    assert len(lines) == 4 and lines[0].startswith("2 slides could not be laid out")
    assert lines[-1] == "They fit without 'room: 5.5', which sets body text at 22pt"


def test_a_refusal_the_room_did_not_cause_does_not_name_it(tmp_path):
    with pytest.raises(LayoutError) as refused:
        build_deck(_spec(tmp_path, _card(400), _card(45), room=5))
    assert "room" not in str(refused.value)


def test_a_deck_whose_room_raised_nothing_is_not_told_to_drop_it(tmp_path):
    with pytest.raises(LayoutError) as refused:
        build_deck(_spec(tmp_path, _card(400), room=4))
    assert "room" not in str(refused.value)


def test_qa_reads_the_theme_at_the_rooms_sizes(tmp_path):
    """By its name, where the hash of the raised theme is what the manifest recorded."""
    built = build_deck(_spec(tmp_path, {"title": "One"}, room=5))
    data = json.loads(built.manifest.read_text())
    built.manifest.write_text(json.dumps({**data, "theme_path": "gone/base.yaml"}))
    assert [f.check for f in run_qa(built.deck, render=False).findings] == []
    built.manifest.write_text(json.dumps({**data, "theme_path": "gone/base.yaml", "room": 6}))
    found = [f.check for f in run_qa(built.deck, render=False).findings]
    assert "theme-substituted" in found


def test_extract_drafts_the_room_and_names_each_line_by_its_size_there(tmp_path):
    """25pt is `lead` at `room: 5`, and no rung's size without it."""
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    lines = ["Look up", {"text": "On your way home", "rung": "lead"}]
    image = {"src": "night.png", "alt": "The night sky", "over": lines}
    place = [{"at": {"cols": "full"}, "image": image}]
    built = build_deck(_spec(tmp_path, {"title": "One", "place": place}, room=5))
    base = load_theme("base")
    head, slide = yaml.safe_load_all(
        draft_spec(harvest(built.deck, theme=base), title="T", tried=Trial(base)).text
    )
    assert head["room"] == 5
    assert slide["place"][0]["image"]["over"] == lines


@pytest.mark.parametrize("room", ["5", 40, True, None], ids=str)
def test_extract_reads_past_a_room_no_deck_could_have(tmp_path, room):
    built = build_deck(_spec(tmp_path, {"title": "One"}))
    data = json.loads(built.manifest.read_text())
    built.manifest.write_text(json.dumps({**data, "room": room}))
    assert "room:" not in draft_spec(harvest(built.deck), title="T").text


def test_a_slide_put_to_the_build_is_drawn_at_the_drafts_room(tmp_path):
    tried = Trial(load_theme("base"))
    assert tried(_spec(tmp_path, _card(45)).read_text(), {}) is None
    assert "the card's type wants" in str(tried(_spec(tmp_path, _card(45), room=5).read_text(), {}))
