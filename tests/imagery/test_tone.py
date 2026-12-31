"""A toned copy of a picture: which grey becomes which colour, what kind of file it is, and when
it is made again."""

from __future__ import annotations

import pytest
from PIL import Image

from deckwright.errors import LayoutError
from deckwright.imagery.tone import toned

_TONES = {"dark": "102030", "light": "F0E0D0"}


@pytest.fixture(autouse=True)
def _cache(tmp_path, monkeypatch):
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))


def _picture(path, *columns, mode="RGB", **saving):
    """A picture 100px tall of ``(colour, width)`` columns."""
    image = Image.new(mode, (sum(width for _, width in columns), 100))
    left = 0
    for colour, width in columns:
        image.paste(colour, (left, 0, left + width, 100))
        left += width
    image.save(path, **saving)
    return path


def _seen(path, x):
    return Image.open(path).convert("RGBA").getpixel((x, 50))


def test_the_darkest_grey_takes_the_dark_colour_and_the_lightest_the_light(tmp_path):
    """40, 120 and 200 on 0 to 255: the middle one lands half way between the two colours."""
    source = _picture(tmp_path / "p.png", ((40,) * 3, 100), ((120,) * 3, 100), ((200,) * 3, 100))
    copy = toned(source, **_TONES)
    assert _seen(copy, 50) == (0x10, 0x20, 0x30, 255)
    assert _seen(copy, 150) == pytest.approx((0x80, 0x80, 0x80, 255), abs=1)
    assert _seen(copy, 250) == pytest.approx((0xF0, 0xE0, 0xD0, 255), abs=1)


@pytest.mark.parametrize(("stray", "dark"), [(9, True), (20, False)], ids=["under-1pc", "over"])
def test_one_in_a_hundred_stray_pixels_do_not_set_the_range(tmp_path, stray, dark):
    source = _picture(tmp_path / "p.png", ((0,) * 3, stray), ((100,) * 3, 500), ((200,) * 3, 500))
    assert (_seen(toned(source, **_TONES), 300)[:3] == (0x10, 0x20, 0x30)) is dark


def test_a_filter_reads_that_channel_in_place_of_the_lightness(tmp_path):
    source = _picture(tmp_path / "p.png", ((255, 0, 0), 100), ((0, 0, 255), 100))
    light, dark = (0xF0, 0xE0, 0xD0), (0x10, 0x20, 0x30)
    by_red, by_blue = (toned(source, **_TONES, channel=c) for c in ("red", "blue"))
    assert [_seen(by_red, x)[:3] for x in (50, 150)] == [light, dark]
    assert [_seen(by_blue, x)[:3] for x in (50, 150)] == [dark, light]


@pytest.mark.parametrize("kind", ["JPEG", "MPO"])
def test_a_jpeg_stays_a_jpeg_and_a_phones_two_picture_file_becomes_one(tmp_path, kind):
    columns = ((0,) * 3, 100), ((255,) * 3, 100)
    second = Image.new("RGB", (200, 100), "white")
    extra = {"save_all": True, "append_images": [second]} if kind == "MPO" else {}
    source = _picture(tmp_path / "p.jpg", *columns, format=kind, **extra)
    copy = toned(source, **_TONES)
    assert (copy.suffix, Image.open(copy).format) == (".jpg", "JPEG")


@pytest.mark.parametrize("name", ["p.png", "p.gif", "p.webp"])
def test_any_other_picture_becomes_a_png(tmp_path, name):
    source = _picture(tmp_path / name, ((0,) * 3, 100), ((255,) * 3, 100))
    copy = toned(source, **_TONES)
    assert (copy.suffix, Image.open(copy).format) == (".png", "PNG")


def test_what_shows_through_a_picture_still_does_and_sets_no_grey(tmp_path):
    """The black under the clear part is not the darkest thing in the picture."""
    columns = ((0, 0, 0, 0), 100), ((100, 100, 100, 255), 100), ((200, 200, 200, 128), 100)
    copy = toned(_picture(tmp_path / "p.png", *columns, mode="RGBA"), **_TONES)
    assert _seen(copy, 50)[3] == 0
    assert _seen(copy, 150) == (0x10, 0x20, 0x30, 255)
    assert _seen(copy, 250) == pytest.approx((0xF0, 0xE0, 0xD0, 128), abs=1)


def test_a_moving_picture_is_refused(tmp_path):
    frames = [Image.new("RGB", (40, 40), c) for c in ("red", "blue")]
    frames[0].save(tmp_path / "m.gif", save_all=True, append_images=frames[1:])
    with pytest.raises(LayoutError, match="m.gif moves"):
        toned(tmp_path / "m.gif", **_TONES)


def test_the_copy_is_made_once_and_the_same_bytes_anywhere(tmp_path, monkeypatch):
    source = _picture(tmp_path / "p.jpg", ((30,) * 3, 100), ((220,) * 3, 100))
    copy = toned(source, **_TONES)
    assert copy.parent == tmp_path / "cache" / "toned"
    first, made = copy.read_bytes(), copy.stat().st_mtime_ns
    assert (toned(source, **_TONES), copy.stat().st_mtime_ns) == (copy, made)
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "elsewhere"))
    again = toned(source, **_TONES)
    assert (again.name, again.read_bytes()) == (copy.name, first)


def test_another_picture_colour_or_filter_is_another_copy(tmp_path):
    source = _picture(tmp_path / "p.png", ((30,) * 3, 100), ((220,) * 3, 100))
    copies = {
        toned(source, **_TONES),
        toned(source, **{**_TONES, "dark": "000000"}),
        toned(source, **{**_TONES, "light": "FFFFFF"}),
        toned(source, **_TONES, channel="green"),
    }
    _picture(source, ((30,) * 3, 100), ((221,) * 3, 120))
    assert len({*copies, toned(source, **_TONES)}) == 5


def test_a_file_that_is_no_picture_says_so(tmp_path):
    (tmp_path / "p.png").write_bytes(b"not a picture")
    with pytest.raises(LayoutError, match="cannot read image"):
        toned(tmp_path / "p.png", **_TONES)
