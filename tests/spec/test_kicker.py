"""A drafted kicker keeps the colour the file sets it in, or says it could not."""

from __future__ import annotations

import json

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.spec.draft import render_spec
from deckwright.spec.extract import harvest

_LINES = {"kicker": "STEP 2", "title": "Say what you saw"}
_PLAIN = {"chrome": {"kicker": {"ink": "ink"}}}
_BOX = {"x": "6%", "y": "4%", "w": "80%", "h": "12%"}


def _deck(tmp_path, slide, *, theme="base", recolour=None):
    spec = tmp_path / "k.deck.yaml"
    spec.write_text(yaml.safe_dump_all([{"theme": str(theme)}, {**_LINES, **slide}]))
    deck = build_deck(spec, out=str(tmp_path / "k.pptx")).deck
    if recolour:
        prs = Presentation(str(deck))
        frame = next(s for s in prs.slides[0].shapes if s.name.startswith("s1.chrome"))
        for run in frame.text_frame.paragraphs[0].runs:
            run.font.color.rgb = RGBColor.from_string(recolour)
        prs.save(str(deck))
    return deck


def _drafted(deck, *, theme="base"):
    """The drafted slide, and each comment on its kicker."""
    text = render_spec(harvest(deck), title="D", theme=str(theme))
    _, slide = yaml.safe_load_all(text)
    said = [line[2:] for line in text.splitlines() if line.startswith("# kicker")]
    return slide, said


@pytest.mark.parametrize("background", ["page", "inverse"])
def test_a_kicker_in_the_colour_a_build_gives_it_names_no_ink(tmp_path, background):
    slide, said = _drafted(_deck(tmp_path, {"background": background}))
    assert (slide.get("chrome"), said) == (None, [])


@pytest.mark.parametrize(
    ("background", "ink", "role"), [("page", "ink", "ink"), ("inverse", "inverse-ink", "page")]
)
def test_a_kicker_kept_plain_is_drafted_plain(tmp_path, background, ink, role):
    """Of two roles in one colour, the first declared."""
    plain = {"background": background, "chrome": {"kicker": {"ink": ink}}}
    slide, said = _drafted(_deck(tmp_path, plain))
    assert (slide["chrome"], said) == ({"kicker": {"ink": role}}, [])


def test_a_kicker_recoloured_by_hand_names_that_colours_role(tmp_path):
    slide, said = _drafted(_deck(tmp_path, {}, recolour="A8431C"))
    assert (slide["chrome"], said) == ({"kicker": {"ink": "accent-3"}}, [])


def test_a_kicker_in_a_frame_of_its_own_keeps_its_place_and_its_ink(tmp_path):
    own = {"chrome": {"kicker": {"at": {"box": _BOX}, "align": "right", "ink": "ink"}}}
    slide, _ = _drafted(_deck(tmp_path, own))
    kicker = slide["chrome"]["kicker"]
    assert (kicker["at"]["box"]["y"], kicker["align"], kicker["ink"]) == ("4%", "right", "ink")


@pytest.mark.parametrize(
    ("slide", "recolour", "said"),
    [
        ({}, "ABCDEF", "kicker: it was set in ABCDEF; name an ink"),
        (
            {},
            "F2F4F7",
            "kicker: it was set in F2F4F7, too close to FFFFFF to read there; name an ink",
        ),
        (
            {"chrome": "side"},
            "1A1D21",
            "kicker: it was set in 1A1D21; 'chrome: side' has no place for an ink",
        ),
    ],
    ids=["no-role", "unreadable", "preset"],
)
def test_a_colour_a_draft_cannot_name_is_said(tmp_path, slide, recolour, said):
    drafted, comments = _drafted(_deck(tmp_path, slide, recolour=recolour))
    assert (drafted.get("chrome"), comments) == (slide.get("chrome"), [said])


_WORDS_ON = {"at": {"box": {"x": "0%", "y": "0%", "w": "50%", "h": "11%"}}, "bleed": True}
_LEFT = {"x": "6%", "y": "4%", "w": "40%", "h": "12%"}
_ABOVE = {"x": "6%", "y": "4%", "w": "80%", "h": "5%"}
_BESIDE = {"at": {"box": {"x": "60%", "y": "0%", "w": "40%", "h": "30%"}}, "bleed": True}


@pytest.mark.parametrize(
    ("place", "named", "said"),
    [
        (
            _WORDS_ON,
            None,
            ["kicker: it was set in 1A1D21, over another shape; the build picks its ink there"],
        ),
        (_BESIDE, {"kicker": {"ink": "ink"}}, []),
    ],
    ids=["under-its-words", "beside-them"],
)
def test_a_kicker_over_another_shape_is_left_to_the_build(tmp_path, place, named, said):
    """The panel beside the words still lies under the frame, which spans the slide."""
    deck = _deck(tmp_path, {**_PLAIN, "place": [{**place, "panel": {"pair": "surface"}}]})
    slide, comments = _drafted(deck)
    assert (slide.get("chrome"), comments) == (named, said)


def test_a_kicker_over_a_picture_is_left_to_the_build(tmp_path):
    Image.new("RGB", (400, 100), "white").save(tmp_path / "white.png")
    place = [{**_WORDS_ON, "image": {"src": "white.png", "alt": "white"}}]
    slide, said = _drafted(_deck(tmp_path, {**_PLAIN, "place": place}))
    assert ("chrome" in slide, len(said)) == (False, 1)


@pytest.mark.parametrize(
    ("set_so", "clear"),
    [({"align": "right"}, _LEFT), ({"anchor": "bottom"}, _ABOVE)],
    ids=["right", "bottom"],
)
def test_a_shape_in_the_empty_part_of_a_kickers_frame_is_not_under_it(tmp_path, set_so, clear):
    kicker = {"at": {"box": _BOX}, "ink": "ink", **set_so}
    title = {"at": {"box": {"x": "6%", "y": "60%", "w": "80%", "h": "12%"}}}
    panel = {"at": {"box": clear}, "bleed": True, "panel": {"pair": "surface"}}
    deck = _deck(tmp_path, {"chrome": {"kicker": kicker, "title": title}, "place": [panel]})
    slide, said = _drafted(deck)
    assert (slide["chrome"]["kicker"]["ink"], said) == ("ink", [])


def test_a_kicker_whose_colour_was_cleared_by_hand_names_none(tmp_path):
    deck = _deck(tmp_path, _PLAIN)
    prs = Presentation(str(deck))
    frame = next(s for s in prs.slides[0].shapes if s.name == "s1.chrome").text_frame
    properties = frame.paragraphs[0].runs[0]._r.rPr
    properties.remove(properties.find(qn("a:solidFill")))
    prs.save(str(deck))
    slide, said = _drafted(deck)
    assert ("chrome" in slide, said) == (False, [])


def test_a_kicker_on_a_ground_with_no_emphasis_colour_is_plain_without_saying_so(tmp_path):
    theme = tmp_path / "red.theme.yaml"
    grounds = ["page", "surface", "accent-1", "accent-2", "accent-3", "accent-4"]
    inks = ["ink", "inverse", "surface-ink", "inverse-ink", "muted"]
    palette = {**dict.fromkeys(grounds, "FE2D3C"), **dict.fromkeys(inks, "1A1D21")}
    theme.write_text(yaml.safe_dump({"name": "red", "bind": palette}))
    slide, said = _drafted(_deck(tmp_path, {}, theme=theme), theme=theme)
    assert ("chrome" in slide, said) == (False, [])


def test_the_ink_is_read_from_the_frame_the_kickers_words_are(tmp_path):
    """A line typed into the title's frame makes three there, whose first reads as a kicker."""
    low = {"at": {"box": {"x": "6%", "y": "80%", "w": "80%", "h": "12%"}}, "ink": "accent-3"}
    deck = _deck(tmp_path, {"subtitle": "In words", "chrome": {"kicker": low}})
    prs = Presentation(str(deck))
    frame = next(s for s in prs.slides[0].shapes if s.name == "s1.chrome").text_frame
    frame.add_paragraph().text = "And one more"
    prs.save(str(deck))
    slide, _ = _drafted(deck)
    assert (slide["kicker"], slide["chrome"]["kicker"]["ink"]) == ("STEP 2", "accent-3")


def test_a_kicker_on_a_plate_names_no_ink(tmp_path):
    panel = {"at": {"box": {"x": "0%", "y": "0%", "w": "8%", "h": "30%"}}, "bleed": True}
    slide = {"background": "inverse", "place": [{**panel, "panel": {"pair": "page"}}]}
    deck = _deck(tmp_path, slide)
    assert "s1.chrome.kicker.plate" in {s.name for s in Presentation(str(deck)).slides[0].shapes}
    drafted, said = _drafted(deck)
    assert ("chrome" in drafted, said) == (False, [])


def test_the_words_round_a_marked_phrase_say_what_ink_a_kicker_has(tmp_path):
    slide = {"kicker": "A *long phrase set apart*", **_PLAIN}
    drafted, _ = _drafted(_deck(tmp_path, slide))
    assert (drafted["kicker"], drafted["chrome"]) == (slide["kicker"], {"kicker": {"ink": "ink"}})


def test_a_word_recoloured_by_hand_is_not_the_kickers_ink(tmp_path):
    deck = _deck(tmp_path, {})
    prs = Presentation(str(deck))
    frame = next(s for s in prs.slides[0].shapes if s.name == "s1.chrome").text_frame
    run = frame.paragraphs[0].runs[0]
    run.text = "STEP "
    more = frame.paragraphs[0].add_run()
    more.text, more.font.color.rgb = "2", RGBColor.from_string("A8431C")
    prs.save(str(deck))
    assert "chrome" not in _drafted(deck)[0]


@pytest.mark.parametrize(
    ("setting", "colour", "named"),
    [
        ("ink: ink", "1A1D21", None),
        ("pair: page", "1A1D21", None),
        ("ink: ink", "1F5FA8", "accent-1"),
    ],
)
def test_a_theme_that_names_its_kickers_ink_is_read_against_that(tmp_path, setting, colour, named):
    theme = tmp_path / "plain.theme.yaml"
    theme.write_text(f"name: plain\nchrome:\n  kicker: {{{setting}}}\n")
    slide, _ = _drafted(_deck(tmp_path, {}, theme=theme, recolour=colour), theme=theme)
    assert slide.get("chrome") == ({"kicker": {"ink": named}} if named else None)


def test_a_deck_of_another_theme_has_no_ink_named(tmp_path):
    theme = tmp_path / "other.theme.yaml"
    theme.write_text("name: other\n")
    slide, said = _drafted(_deck(tmp_path, _PLAIN), theme=theme)
    assert ("chrome" in slide, said) == (False, [])


def test_a_draft_with_a_named_ink_builds_the_same_kicker(tmp_path):
    deck = _deck(tmp_path, _PLAIN)
    (again := tmp_path / "again").mkdir()
    (again / "x.deck.yaml").write_text(render_spec(harvest(deck), title="D"))
    built = build_deck(again / "x.deck.yaml", out=str(again / "x.pptx"))
    shapes = json.loads(built.manifest.read_text())["slides"][0]["shapes"]
    assert [s["fg"] for s in shapes if s["name"] == "s1.chrome.kicker"] == ["1A1D21"]
