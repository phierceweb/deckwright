"""The colour a kicker is set in: its slide's emphasis colour where that reads, and never a reason
to refuse the slide."""

from __future__ import annotations

import json

import pytest
import yaml
from PIL import Image

from deckwright.compile import build_deck

_LINES = {"kicker": "STEP 2", "title": "Say what you saw", "subtitle": "In its own words"}
_BAND = {"at": {"box": {"x": "0%", "y": "0%", "w": "100%", "h": "30%"}}, "bleed": True}


def _inks(tmp_path, slide, *, theme="base"):
    """Each chrome line's colour, by its name, and the names of the plates laid."""
    spec = tmp_path / "k.deck.yaml"
    spec.write_text(yaml.safe_dump_all([{"theme": str(theme)}, slide]))
    built = build_deck(spec, out=str(tmp_path / "k.pptx"))
    shapes = json.loads(built.manifest.read_text())["slides"][0]["shapes"]
    lines = {s["name"].removeprefix("s1.chrome."): s["fg"] for s in shapes if s.get("text")}
    return lines, [s["name"] for s in shapes if s.get("plate")]


@pytest.mark.parametrize(
    ("background", "kicker", "ink"),
    [
        ("page", "1F5FA8", "1A1D21"),
        ("inverse", "BE7255", "FFFFFF"),
        ("accent-4", "E5C7BB", "FFFFFF"),
    ],
)
def test_a_kicker_stands_apart_from_its_title(tmp_path, background, kicker, ink):
    lines, _ = _inks(tmp_path, {**_LINES, "background": background})
    assert lines == {"kicker": kicker, "title": ink, "subtitle": ink}


@pytest.mark.parametrize("plain", [{"ink": "ink"}, {"pair": "page"}])
def test_a_kicker_told_its_ink_keeps_it(tmp_path, plain):
    lines, _ = _inks(tmp_path, {**_LINES, "chrome": {"kicker": plain}})
    assert lines["kicker"] == "1A1D21"


def test_a_themes_own_ink_for_every_kicker_is_kept(tmp_path):
    theme = tmp_path / "plain.theme.yaml"
    theme.write_text("name: plain\nchrome:\n  kicker: {ink: ink}\n")
    assert _inks(tmp_path, _LINES, theme=theme)[0]["kicker"] == "1A1D21"


def test_a_kicker_over_a_panel_its_colour_is_lost_on_takes_the_ink_that_reads(tmp_path):
    """1F5FA8 on a panel of 1F5FA8."""
    lines, plates = _inks(tmp_path, {**_LINES, "place": [{**_BAND, "panel": {"pair": "accent-1"}}]})
    assert (lines["kicker"], plates) == ("FFFFFF", [])


@pytest.mark.parametrize("rung", ["kicker", "head", "title"])
def test_a_kicker_of_any_size_is_plain_over_a_picture_its_colour_is_hard_to_read_on(tmp_path, rung):
    """1F5FA8 on BFBFBF is 3.5:1, enough for large type and not for the emphasis colour."""
    Image.new("RGB", (400, 100), "#BFBFBF").save(tmp_path / "grey.png")
    slide = {
        **_LINES,
        "chrome": {"kicker": {"rung": rung}},
        "place": [{**_BAND, "image": {"src": "grey.png", "decorative": True}}],
    }
    lines, plates = _inks(tmp_path, slide)
    assert (lines["kicker"], plates) == ("1A1D21", [])


def test_a_large_kicker_takes_the_emphasis_colour_where_it_reads(tmp_path):
    lines, _ = _inks(tmp_path, {**_LINES, "chrome": {"kicker": {"rung": "title"}}})
    assert lines["kicker"] == "1F5FA8"


def test_a_kicker_no_ink_reads_under_is_plain_on_its_plate(tmp_path):
    half = {"at": {"box": {"x": "0%", "y": "0%", "w": "8%", "h": "30%"}}, "bleed": True}
    lines, plates = _inks(
        tmp_path,
        {**_LINES, "background": "inverse", "place": [{**half, "panel": {"pair": "page"}}]},
    )
    assert lines["kicker"] == "FFFFFF"
    assert "s1.chrome.kicker.plate" in plates


def test_a_kicker_on_a_ground_only_its_ink_reads_on_stays_plain(tmp_path):
    theme = tmp_path / "red.theme.yaml"
    roles = ["page", "surface", "accent-1", "accent-2", "accent-3", "accent-4"]
    inks = ["ink", "inverse", "surface-ink", "inverse-ink", "muted"]
    palette = {**dict.fromkeys(roles, "FE2D3C"), **dict.fromkeys(inks, "1A1D21")}
    theme.write_text(yaml.safe_dump({"name": "red", "bind": palette}))
    slide = {k: v for k, v in _LINES.items() if k != "subtitle"}
    lines, plates = _inks(tmp_path, slide, theme=theme)
    assert (lines, plates) == ({"kicker": "1A1D21", "title": "1A1D21"}, [])
