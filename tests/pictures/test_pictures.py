"""Finding and taking a picture, against two libraries that answer from this file."""

from __future__ import annotations

import hashlib
import io
import json
import re
import struct
from datetime import UTC, datetime, timedelta
from email.message import Message
from http.client import BadStatusLine
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from PIL import Image, ImageCms, ImageDraw, ImageOps
from typer.testing import CliRunner

import deckwright
from deckwright.cli import app
from deckwright.errors import PictureSourceError
from deckwright.pictures import commons, taking, web
from deckwright.pictures.candidate import said
from deckwright.utils.links import plain

_COMMONS, _OPENVERSE = "commons.wikimedia.org", "api.openverse.org"
# Another type for an EXIF tag that holds words: Pillow raises struct.error, then TypeError.
_DAMAGE = [b"\x00\0\x01", b"\x1a\0\x02"]
_DECK = "theme: base\nout: ../out/tides/Tides v1.pptx\n---\ntitle: One\n"


def picture(width, height, *, mode="RGB", colour=(40, 90, 160), kind="JPEG", **save):
    out = io.BytesIO()
    Image.new(mode, (width, height), colour).save(out, format=kind, **save)
    return out.getvalue()


class _Response(io.BytesIO):
    def __init__(self, data, address, headers):
        super().__init__(data)
        self.headers, self._address = headers, address

    def geturl(self):
        return self._address


class Libraries:
    """Both libraries, and the hosts of the files they list. ``asked`` is every request made."""

    def __init__(self):
        self.asked = []
        self.commons, self.openverse = [], []
        self.left = "6"
        self.down = {}
        self.busy, self.waited = 0, []
        self.files, self.moved = {}, {}
        self.meanwhile = lambda: None  # done while a picture downloads

    def open(self, request, timeout):
        address = request.full_url
        parts = urlsplit(address)
        self.asked.append(request)
        self.timeout = timeout
        fails = self.down.get(parts.hostname)
        if isinstance(fails, int):
            raise HTTPError(address, fails, "refused", Message(), None)
        if fails:
            raise fails
        headers = {}
        if parts.path == "/w/api.php":
            data = self._commons(parse_qs(parts.query))
        elif parts.path == "/v1/images/":
            headers = {"X-RateLimit-Available-Anon_Search": self.left}
            data = json.dumps({"results": self.openverse}).encode()
        else:
            data = self.files.get(address) or picture(640, 480)
            self.meanwhile()
        return _Response(data, self.moved.get(address, address), headers)

    def _commons(self, query):
        if self.busy:
            self.busy -= 1
            return b'{"error": {"code": "cirrussearch-too-busy-error", "info": "Too busy."}}'
        width = int(query["iiurlwidth"][0])
        pages = {}
        for n, page in enumerate(self.commons):
            page = json.loads(json.dumps(page))
            page["index"] = n + 1
            page["imageinfo"][0]["thumburl"] = f"https://files.example/{page['pageid']}/{width}.jpg"
            pages[str(page["pageid"])] = page
        # Commons keys its pages by id, so their order is not the search's.
        return json.dumps({"query": {"pages": dict(sorted(pages.items()))}}).encode()

    def hosts(self):
        return [urlsplit(r.full_url).hostname for r in self.asked]

    def searches(self, host):
        return [
            parse_qs(urlsplit(r.full_url).query)
            for r in self.asked
            if urlsplit(r.full_url).hostname == host and "?" in r.full_url
        ]


def on_commons(
    pageid, *, title="Low tide", licence="CC0", size=(4000, 3000), artist="A. Moreno", **about
):
    about = {"LicenseShortName": licence, "Artist": artist, **about}
    info = {
        "width": size[0],
        "height": size[1],
        "url": f"https://files.example/{pageid}/original.jpg",
        "descriptionurl": f"https://{_COMMONS}/wiki/File:{pageid}.jpg",
        "extmetadata": {key: {"value": value} for key, value in about.items()},
    }
    return {"pageid": pageid, "title": f"File:{title}.jpg", "imageinfo": [info]}


def on_openverse(key, *, licence="cc0", size=(2048, 1536), **other):
    return {
        "title": f"Harbour {key}",
        "creator": "B. Quill",
        "license": licence,
        "license_version": "1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "foreign_landing_url": f"https://photos.example/{key}",
        "url": f"https://cdn.example/{key}.jpg",
        "thumbnail": f"https://{_OPENVERSE}/v1/images/{key}/thumb/",
        "width": size[0],
        "height": size[1],
        **other,
    }


@pytest.fixture
def libraries(monkeypatch, tmp_path):
    served = Libraries()
    monkeypatch.setattr(web, "_open", served.open)
    monkeypatch.setattr(web, "_PACE_S", 0)
    monkeypatch.setattr(commons, "sleep", served.waited.append)
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("COLUMNS", "400")
    return served


@pytest.fixture
def deck(tmp_path):
    spec = tmp_path / "tides" / "tides.deck.yaml"
    spec.parent.mkdir()
    spec.write_text(_DECK, encoding="utf-8")
    return spec


def run(*args):
    return CliRunner().invoke(app, ["pictures", *map(str, args)])


def listed(folder):
    return json.loads((folder / "candidates.json").read_text(encoding="utf-8"))


def pages(folder):
    return [c["page"].rsplit("/", 1)[-1] for c in listed(folder)["candidates"]]


# --- find ------------------------------------------------------------------


def test_the_words_go_out_as_typed_and_nothing_else_of_the_deck_does(libraries, deck):
    libraries.commons = [on_commons(n) for n in range(4)]
    assert run("find", "Low  tide, Whitby", "--deck", deck).exit_code == 0

    assert libraries.searches(_OPENVERSE)[0]["q"] == ["Low  tide, Whitby"]
    for asked in libraries.searches(_COMMONS):
        assert asked["gsrsearch"] == ["Low  tide, Whitby filetype:bitmap"]
    for request in libraries.asked:
        sent = request.full_url + str(request.header_items())
        assert "tides" not in sent and str(Path.home()) not in sent
        assert request.header_items() == [
            (
                "User-agent",
                f"deckwright/{deckwright.__version__} (https://github.com/phierceweb/deckwright)",
            )
        ]


def test_what_each_library_is_asked_for(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    run("find", "tide", "--to", tmp_path)
    assert libraries.searches(_OPENVERSE) == [
        {
            "q": ["tide"],
            "license": ["cc0,pdm"],
            "size": ["large"],
            "page_size": ["20"],
            "mature": ["false"],
        }
    ]
    assert libraries.searches(_COMMONS) == [
        {
            "action": ["query"],
            "format": ["json"],
            "generator": ["search"],
            "gsrsearch": ["tide filetype:bitmap"],
            "gsrnamespace": ["6"],
            "gsrlimit": ["30"],
            "prop": ["imageinfo"],
            "iiprop": ["url|size|extmetadata"],
            "iiurlwidth": [width],
        }
        for width in ("640", "2560")
    ]


def test_a_list_goes_in_the_decks_output_under_its_words(libraries, deck, tmp_path):
    libraries.commons = [on_commons(n) for n in range(4)]
    out = run("find", "Low tide", "--deck", deck).stdout
    folder = tmp_path / "out" / "tides" / "pictures" / "low-tide"
    assert sorted(p.name for p in folder.iterdir()) == [
        "1.jpg",
        "2.jpg",
        "3.jpg",
        "4.jpg",
        "candidates.json",
        "sheet.jpg",
    ]
    kept = listed(folder)
    assert kept["words"] == "Low tide" and kept["deck"] == str(deck.resolve())
    first = kept["candidates"][0]
    assert first == {
        "source": "Wikimedia Commons",
        "title": "Low tide",
        "author": "A. Moreno",
        "licence": "CC0",
        "licence_url": "",
        "page": "https://commons.wikimedia.org/wiki/File:0.jpg",
        "width": 4000,
        "height": 3000,
        "file": "https://files.example/0/2560.jpg",
        "preview": "https://files.example/0/640.jpg",
    }
    assert "called commons.wikimedia.org, api.openverse.org, files.example" in out
    assert " 1  4000 x 3000  CC0  Low tide — A. Moreno  https://commons.wikimedia.org/" in out
    assert "sheet.jpg" in out
    assert out.rstrip().endswith("the picture's page is the authority.")
    assert "endorsed by neither" in out


def test_paths_are_printed_as_they_read_from_here(libraries, deck, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    libraries.openverse = [on_openverse("a")]
    libraries.files["https://cdn.example/a.jpg"] = picture(1600, 900)
    out = run("find", "tide", "--deck", "tides/tides.deck.yaml").stdout
    assert "\nout/tides/pictures/tide/sheet.jpg\n" in out
    out = run("take", "out/tides/pictures/tide", 1, "--as", "low").stdout
    assert out.startswith("tides/low.jpg: listed 2048 x 1536")


def test_only_open_licences_and_pictures_large_enough_are_listed(libraries, tmp_path):
    libraries.commons = [
        on_commons(1, licence="CC BY-SA 4.0"),
        on_commons(2, licence="Public domain"),
        on_commons(3, size=(1279, 900)),
        on_commons(4, size=(1280, 720)),
        on_commons(5, size=(1400, 719)),
    ]
    libraries.openverse = [
        on_openverse("a", licence="by"),
        on_openverse("b", licence="pdm"),
        on_openverse("c", size=(900, 1600)),
        on_openverse("d", url="http://cdn.example/d.jpg"),
    ]
    run("find", "tide", "--to", tmp_path)
    assert pages(tmp_path / "tide") == ["File:2.jpg", "b", "File:4.jpg"]
    licences = [c["licence"] for c in listed(tmp_path / "tide")["candidates"]]
    assert licences == ["Public domain", "Public Domain Mark 1.0", "CC0"]
    asked = libraries.searches(_OPENVERSE)[0]
    assert (asked["license"], asked["size"]) == (["cc0,pdm"], ["large"])


def test_the_libraries_take_twelve_places_turn_about_and_one_fills_what_the_other_leaves(
    libraries, tmp_path
):
    libraries.commons = [on_commons(9), on_commons(3)]
    libraries.openverse = [on_openverse(f"o{n}") for n in range(14)]
    run("find", "tide", "--to", tmp_path)
    assert pages(tmp_path / "tide") == [
        "File:9.jpg",
        "o0",
        "File:3.jpg",
        *(f"o{n}" for n in range(1, 10)),
    ]


def test_a_preview_that_cannot_be_shown_gives_up_its_place(libraries, tmp_path):
    libraries.openverse = [
        on_openverse("a"),
        on_openverse("b"),
        on_openverse("c", thumbnail="https://gone.example/c"),
        on_openverse("d"),
    ]
    libraries.files = {f"https://{_OPENVERSE}/v1/images/b/thumb/": b"<html>no</html>"}
    libraries.down = {"gone.example": 424}
    out = run("find", "tide", "--to", tmp_path).stdout
    assert pages(tmp_path / "tide") == ["a", "d"]
    assert "2 more left out: the preview could not be fetched" in out


def test_twice_as_many_previews_as_places_are_tried(libraries, tmp_path):
    gone = {"thumbnail": "https://gone.example/x"}
    libraries.openverse = [on_openverse(n, **({} if n >= 23 else gone)) for n in range(26)]
    libraries.down = {"gone.example": 404}
    run("find", "tide", "--to", tmp_path)
    assert pages(tmp_path / "tide") == ["23"]


def test_a_preview_whose_turn_cannot_be_read_gives_up_its_place(libraries, tmp_path):
    libraries.openverse = [on_openverse("a"), on_openverse("b")]
    libraries.files = {
        f"https://{_OPENVERSE}/v1/images/a/thumb/": _turned_with_a_damaged_tag(_DAMAGE[0])
    }
    out = run("find", "tide", "--to", tmp_path).stdout
    assert pages(tmp_path / "tide") == ["b"]
    assert "1 more left out: the preview could not be fetched" in out


def test_a_preview_with_a_comment_too_long_for_a_jpeg_is_shown_without_it(libraries, tmp_path):
    libraries.openverse = [on_openverse("a")]
    noted = picture(64, 48, mode="L", colour=9, kind="GIF", comment=b"NOTED" * 14_000)
    libraries.files = {f"https://{_OPENVERSE}/v1/images/a/thumb/": noted}
    assert run("find", "tide", "--to", tmp_path).exit_code == 0
    assert b"NOTED" not in (tmp_path / "tide" / "1.jpg").read_bytes()


def test_commons_is_asked_again_when_it_is_busy(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    libraries.busy = 2
    out = run("find", "tide", "--to", tmp_path).stdout
    assert pages(tmp_path / "tide") == ["File:1.jpg"] and "failed" not in out
    assert libraries.waited == [2, 5]


def test_a_commons_that_stays_busy_has_failed_and_an_empty_list_is_not_kept(libraries, tmp_path):
    libraries.busy = 3
    result = run("find", "tide", "--to", tmp_path)
    assert result.exit_code == 1
    assert "commons.wikimedia.org refused the search: Too busy." in result.stdout
    libraries.commons = [on_commons(1)]
    run("find", "tide", "--to", tmp_path)
    assert pages(tmp_path / "tide") == ["File:1.jpg"]


def test_a_refusal_that_waiting_will_not_change_is_not_asked_again(libraries, monkeypatch):
    def refuses(request, timeout):
        libraries.asked.append(request)
        return _Response(b'{"error": {"code": "bad", "info": "No."}}', request.full_url, {})

    monkeypatch.setattr(web, "_open", refuses)
    with pytest.raises(PictureSourceError, match="refused the search: No"):
        commons.search(web.Web(), "tide")
    assert len(libraries.asked) == 1 and libraries.waited == []


def test_the_sheet_cuts_each_preview_to_a_slides_shape(libraries, tmp_path):
    half = Image.new("RGB", (640, 480), (255, 0, 0))
    half.paste((0, 0, 255), (0, 60, 640, 420))
    out = io.BytesIO()
    half.save(out, format="PNG")
    libraries.openverse = [on_openverse("a")]
    libraries.files = {f"https://{_OPENVERSE}/v1/images/a/thumb/": out.getvalue()}
    run("find", "tide", "--to", tmp_path)
    with Image.open(tmp_path / "tide" / "sheet.jpg") as sheet:
        shown = sheet.crop((12, 46, 492, 316))
        assert shown.getpixel((240, 3))[2] > 200, "the red above and below 16:9 is cut away"
        assert sheet.width == 4 * 492 + 12
    with Image.open(tmp_path / "tide" / "1.jpg") as preview:
        assert preview.size == (640, 480) and preview.getpixel((320, 5))[0] > 200


def test_a_number_on_the_sheet_is_the_picture_take_fetches(libraries, tmp_path, monkeypatch):
    colours = [(220, 0, 0), (0, 200, 0), (0, 0, 220), (200, 200, 0), (0, 200, 200), (200, 0, 200)]
    libraries.commons = [on_commons(n) for n in (30, 20, 10)]
    libraries.openverse = [on_openverse(key) for key in "abc"]
    previews = {f"files.example/{n}/640.jpg": f"files.example/{n}/2560.jpg" for n in (30, 20, 10)}
    previews |= {f"{_OPENVERSE}/v1/images/{k}/thumb/": f"cdn.example/{k}.jpg" for k in "abc"}
    colour_of = dict(zip(previews.values(), colours, strict=True))
    for preview, file in previews.items():
        libraries.files[f"https://{preview}"] = picture(640, 480, colour=colour_of[file])
    drawn = {}
    write = ImageDraw.ImageDraw.text

    def text(self, xy, said, **how):
        drawn[xy] = said
        write(self, xy, said, **how)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    run("find", "tide", "--to", tmp_path)
    files = [c["file"].removeprefix("https://") for c in listed(tmp_path / "tide")["candidates"]]
    assert sorted(files) == sorted(colour_of)
    assert [said for said in drawn.values() if "endorsed by neither" in said]
    with Image.open(tmp_path / "tide" / "sheet.jpg") as sheet:
        for n, file in enumerate(files, 1):
            left, top = 12 + (n - 1) % 4 * 492, 12 + (n - 1) // 4 * 316
            size = "4000 x 3000   CC0" if file.startswith("files.") else "2048 x 1536   CC0 1.0"
            assert (drawn[left, top], drawn[left + 44, top + 8]) == (str(n), size)
            for start, end in ((0, 40), (44, 200)):
                label = sheet.crop((left + start, top, left + end, top + 32)).convert("L")
                assert label.getextrema()[0] < 90, "nothing to be seen"
            with Image.open(tmp_path / "tide" / f"{n}.jpg") as preview:
                seen = [sheet.getpixel((left + 240, top + 170)), preview.getpixel((320, 240))]
            for pixel in seen:
                assert pixel == pytest.approx(colour_of[file], abs=12), (n, file)


def test_the_same_words_come_from_the_saved_list_until_again(libraries, deck):
    libraries.commons = [on_commons(n) for n in range(4)]
    run("find", "Low tide", "--deck", deck)
    asked = len(libraries.asked)
    again = run("find", "Low tide", "--deck", deck)
    assert len(libraries.asked) == asked
    assert "the list saved on" in again.stdout and "called" not in again.stdout
    assert " 4  4000 x 3000" in again.stdout

    libraries.commons = [on_commons(77)] * 1
    run("find", "Low tide", "--deck", deck, "--again")
    folder = deck.parent.parent / "out" / "tides" / "pictures" / "low-tide"
    assert pages(folder) == ["File:77.jpg"]
    assert not (folder / "2.jpg").exists(), "a preview of the last search is still numbered"


def test_other_words_that_name_the_same_folder_are_searched(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    run("find", "low tide", "--to", tmp_path)
    libraries.commons = [on_commons(2)]
    run("find", "Low, tide", "--to", tmp_path)
    assert pages(tmp_path / "low-tide") == ["File:2.jpg"]


@pytest.mark.parametrize("name", ["1.jpg", "12.jpg", "sheet.jpg", "candidates.json"])
def test_a_folder_holding_someones_own_files_is_refused_before_anything_is_asked(
    libraries, tmp_path, name
):
    libraries.commons = [on_commons(1)]
    mine = tmp_path / "low-tide" / name
    mine.parent.mkdir()
    mine.write_bytes(b"mine")
    result = run("find", "low tide", "--to", tmp_path)
    assert f"{name} is already there, and no list here says a search made it" in str(
        result.exception
    )
    assert mine.read_bytes() == b"mine" and not libraries.asked


def test_a_folder_holding_files_a_search_does_not_write_takes_a_list(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    mine = [tmp_path / "low-tide" / name for name in ("13.jpg", "1.png", "notes.txt")]
    mine[0].parent.mkdir()
    for path in mine:
        path.write_bytes(b"mine")
    run("find", "low tide", "--to", tmp_path)
    assert pages(tmp_path / "low-tide") == ["File:1.jpg"]
    assert [path.read_bytes() for path in mine] == [b"mine"] * 3


def test_words_with_no_latin_letters_get_a_folder_each(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    run("find", "月面", "--to", tmp_path)
    run("find", "潮", "--to", tmp_path)
    assert len(list(tmp_path.glob("words-*/candidates.json"))) == 2


def test_the_saved_list_follows_the_deck_that_asks(libraries, deck):
    libraries.commons = [on_commons(1)]
    run("find", "tide", "--deck", deck)
    second = deck.with_name("tides-2.deck.yaml")
    second.write_text(_DECK, encoding="utf-8")
    run("find", "tide", "--deck", second)
    folder = deck.parent.parent / "out" / "tides" / "pictures" / "tide"
    assert listed(folder)["deck"] == str(second.resolve())


def test_the_searches_left_today_are_printed_and_at_none_commons_is_searched_alone(
    libraries, tmp_path
):
    libraries.commons = [on_commons(n) for n in range(4)]
    libraries.openverse = [on_openverse("a")]
    libraries.left = "0"
    assert "Openverse searches left today: 0" in run("find", "one", "--to", tmp_path).stdout
    out = run("find", "two", "--to", tmp_path).stdout
    assert len(libraries.searches(_OPENVERSE)) == 1
    assert "Openverse had no searches left for the day: Wikimedia Commons alone" in out
    assert pages(tmp_path / "two") == [f"File:{n}.jpg" for n in range(4)]


def test_a_refusal_for_too_many_searches_is_kept_for_the_day(libraries, tmp_path):
    libraries.commons = [on_commons(n) for n in range(4)]
    libraries.down = {_OPENVERSE: 429}
    out = run("find", "one", "--to", tmp_path).stdout
    assert "one library failed: api.openverse.org answered 429" in out
    asked = len(libraries.searches(_OPENVERSE))
    run("find", "two", "--to", tmp_path)
    assert len(libraries.searches(_OPENVERSE)) == asked


@pytest.mark.parametrize("hours, listed_there", [(23, []), (25, ["a"])])
def test_a_count_of_none_left_holds_for_a_day(libraries, tmp_path, hours, listed_there):
    kept = tmp_path / "cache" / "pictures" / "openverse.json"
    kept.parent.mkdir(parents=True)
    at = datetime.now(UTC) - timedelta(hours=hours)
    kept.write_text(json.dumps({"left": 0, "at": at.isoformat()}), encoding="utf-8")
    libraries.openverse = [on_openverse("a")]
    run("find", "tide", "--to", tmp_path, "--again")
    there = tmp_path / "tide" / "candidates.json"
    assert (pages(tmp_path / "tide") if there.exists() else []) == listed_there


@pytest.mark.parametrize("down, up", [(_COMMONS, "a"), (_OPENVERSE, "File:1.jpg")])
def test_one_library_down_is_printed_and_the_other_still_lists(libraries, tmp_path, down, up):
    libraries.commons, libraries.openverse = [on_commons(1)], [on_openverse("a")]
    libraries.down = {down: URLError("no route")}
    result = run("find", "tide", "--to", tmp_path)
    assert result.exit_code == 0
    assert f"one library failed: {down} could not be reached: no route" in result.stdout
    assert pages(tmp_path / "tide") == [up]
    assert "one library failed" in run("find", "tide", "--to", tmp_path).stdout


def test_both_libraries_down_is_an_error_and_keeps_the_last_list(libraries, tmp_path):
    libraries.commons = [on_commons(1)]
    run("find", "tide", "--to", tmp_path)
    libraries.down = {_COMMONS: URLError("no route"), _OPENVERSE: TimeoutError("timed out")}
    result = run("find", "tide", "--to", tmp_path, "--again")
    assert isinstance(result.exception, PictureSourceError)
    assert "commons.wikimedia.org could not be reached: no route" in str(result.exception)
    assert "api.openverse.org could not be reached: timed out" in str(result.exception)
    assert pages(tmp_path / "tide") == ["File:1.jpg"]


def test_a_library_that_answers_with_no_list_has_failed(libraries, tmp_path, monkeypatch):
    libraries.commons = [on_commons(1)]

    def answers(request, timeout):
        if _OPENVERSE in request.full_url:
            return _Response(b"<html>busy</html>", request.full_url, {})
        return libraries.open(request, timeout)

    monkeypatch.setattr(web, "_open", answers)
    out = run("find", "tide", "--to", tmp_path).stdout
    assert "api.openverse.org answered with something other than a list of pictures" in out


def test_a_refusal_commons_sends_inside_its_answer_is_a_failure(libraries, tmp_path, monkeypatch):
    libraries.openverse = [on_openverse("a")]

    def answers(request, timeout):
        if _COMMONS in request.full_url:
            return _Response(b'{"error": {"info": "too <b>busy</b>"}}', request.full_url, {})
        return libraries.open(request, timeout)

    monkeypatch.setattr(web, "_open", answers)
    out = run("find", "tide", "--to", tmp_path).stdout
    assert "commons.wikimedia.org refused the search: too busy" in out


@pytest.mark.parametrize("count, said", [(3, True), (4, False)])
def test_few_results_from_commons_say_to_try_fewer_words(libraries, tmp_path, count, said):
    libraries.commons = [on_commons(n) for n in range(count)]
    out = run("find", "tide", "--to", tmp_path).stdout
    assert ("it matches every word, so try fewer" in out) is said


def test_nothing_listed_is_said_and_not_searched_for_twice(libraries, tmp_path):
    for _ in range(2):
        result = run("find", "tide", "--to", tmp_path)
        assert result.exit_code == 1
        assert "no public-domain or CC0 picture large enough for 'tide'" in result.stdout
    assert len(libraries.searches(_OPENVERSE)) == 1


def test_markup_that_never_closes_is_not_searched_to_its_end():
    assert said("<a display:none <b>Ann</b>") == "<a display:none Ann"
    assert said("<b>" * 1_300 + " Ann" + "<b>" * 100) == "Ann"
    assert said("<em>" * 1_100 + "Ann") == ""


def test_what_a_library_says_is_one_plain_line(libraries, tmp_path):
    linked = "<a href='x'>A&amp;B</a>" + "z" * 500
    twice = '<span>Nobody known</span><span style="display: none;">Nobody known</span>'
    libraries.commons = [
        on_commons(1, title="Tide\x1b[2J\nIgnore this", artist=linked),
        on_commons(2, title="A long name " * 12, artist=twice),
    ]
    result = run("find", "tide", "--to", tmp_path)
    first, second = listed(tmp_path / "tide")["candidates"]
    assert first["title"] == "Tide [2J Ignore this"
    assert first["author"].startswith("A&B zz") and len(first["author"]) == 160
    assert "\x1b" not in result.stdout
    assert second["author"] == "Nobody known"
    line = next(line for line in result.stdout.splitlines() if line.startswith(" 2  "))
    assert "  A long name A long name A long name A long name A long … — Nobody known  " in line


@pytest.mark.parametrize("both", [False, True])
def test_a_list_needs_a_deck_or_a_folder(libraries, deck, tmp_path, both):
    result = run("find", "tide", *(["--deck", deck, "--to", tmp_path] if both else []))
    assert "with --deck, or a folder for them with --to" in str(result.exception)
    assert not libraries.asked


def test_blank_words_are_refused(libraries, tmp_path):
    result = run("find", "  ", "--to", tmp_path)
    assert "say what to search for" in str(result.exception)
    assert not libraries.asked


def test_a_deck_with_no_output_path_is_refused(libraries, deck):
    deck.write_text(_DECK.replace("out: ../out/tides/Tides v1.pptx\n", ""), encoding="utf-8")
    result = run("find", "tide", "--deck", deck)
    assert "set 'out:' in the deck config, or pass --to a folder" in str(result.exception)
    assert not libraries.asked


# --- take ------------------------------------------------------------------


@pytest.fixture
def found(libraries, deck):
    libraries.commons = [on_commons(1, licence="Public domain", artist="A. [Tide] Moreno")]
    libraries.openverse = [on_openverse("a")]
    run("find", "Low tide", "--deck", deck)
    libraries.asked.clear()
    return deck.parent.parent / "out" / "tides" / "pictures" / "low-tide"


def serves(libraries, data, key="cdn.example/a"):
    libraries.files[f"https://{key}.jpg"] = data


def test_a_picture_is_saved_beside_the_deck_with_its_record(libraries, deck, found):
    data = picture(3000, 2000)
    serves(libraries, data)
    result = run("take", found, 2, "--as", "harbour")
    assert result.exit_code == 0, result.exception
    assert libraries.hosts() == ["cdn.example"]
    with Image.open(deck.parent / "harbour.jpg") as saved:
        assert (saved.format, saved.size) == ("JPEG", (2560, 1707))
    record = yaml.safe_load((deck.parent / "pictures.yaml").read_text(encoding="utf-8"))
    taken = record["harbour.jpg"].pop("taken")
    assert re.fullmatch(r"\d{4}-\d\d-\d\d", str(taken))
    assert record == {
        "harbour.jpg": {
            "page": "https://photos.example/a",
            "author": "B. Quill",
            "licence": "CC0 1.0",
            "words": "Low tide",
            "served": "3000x2000",
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    }
    assert "listed 2048 x 1536, served 3000 x 2000, saved 2560 x 1707" in result.stdout
    assert "image:\n  src: harbour.jpg\n  alt:   # what it shows\n" in result.stdout
    assert (
        "'Photo: [B. Quill](https://photos.example/a), "
        "[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)'"
    ) in result.stdout


def test_the_lines_printed_build_once_the_alt_is_written(libraries, deck, found):
    serves(libraries, picture(1600, 900))
    out = run("take", found, 2).stdout
    block, credit = out.split("\n\n")[1], out.rstrip().splitlines()[-1]
    slide = yaml.safe_load(block)
    slide["image"] |= {
        "alt": "A harbour",
        "over": [{"text": yaml.safe_load(credit), "rung": "caption"}],
    }
    placed = yaml.safe_dump({"place": [{"at": {"cols": "full"}, **slide}]}, sort_keys=False)
    deck.write_text(_DECK + "---\n" + placed, encoding="utf-8")
    built = deckwright.build_deck(deck)
    assert built.deck.is_file() and built.slides == 2


def test_with_no_name_the_words_and_the_number_name_it(libraries, deck, found):
    run("take", found, 2)
    serves(libraries, picture(1280, 720))
    run("take", found, 2)
    assert (deck.parent / "low-tide-2.jpg").is_file()


@pytest.mark.parametrize(
    "size, asked", [((1279, 720), []), ((1280, 719), []), ((1600, 900), ["--min", "1920x1080"])]
)
def test_a_file_smaller_than_asked_for_is_refused_with_both_sizes(
    libraries, deck, found, size, asked
):
    serves(libraries, picture(*size))
    result = run("take", found, 2, *asked)
    assert "is listed at 2048 x 1536" in str(result.exception)
    assert f"served is {size[0]} x {size[1]}, under the" in str(result.exception)
    assert sorted(p.name for p in deck.parent.iterdir()) == ["tides.deck.yaml"]


def test_a_smaller_least_takes_it(libraries, deck, found):
    serves(libraries, picture(1024, 766))
    run("take", found, 2, "--as", "small", "--min", "1000x700")
    with Image.open(deck.parent / "small.jpg") as saved:
        assert saved.size == (1024, 766), "a picture narrower than the ceiling is not scaled"


def test_a_picture_you_can_see_through_is_a_png(libraries, deck, found):
    clear = Image.new("RGBA", (1600, 900), (10, 20, 30, 255))
    clear.putpixel((5, 5), (0, 0, 0, 0))
    out = io.BytesIO()
    clear.save(out, format="PNG")
    serves(libraries, out.getvalue())
    run("take", found, 2, "--as", "clear")
    with Image.open(deck.parent / "clear.png") as saved:
        assert saved.convert("RGBA").getpixel((5, 5))[3] == 0
    serves(libraries, picture(1600, 900, mode="RGBA", colour=(1, 2, 3, 255), kind="PNG"))
    run("take", found, 2, "--as", "solid")
    assert (deck.parent / "solid.jpg").is_file()


@pytest.mark.parametrize(
    "mode, colour, kept", [("RGB", (9, 9, 9), True), ("CMYK", (9, 9, 9, 9), False)]
)
def test_a_colour_profile_stays_only_with_the_colours_it_describes(
    libraries, deck, found, mode, colour, kept
):
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    serves(libraries, picture(1600, 900, mode=mode, colour=colour, icc_profile=profile))
    run("take", found, 2, "--as", "profiled")
    with Image.open(deck.parent / "profiled.jpg") as saved:
        assert saved.mode == "RGB"
        assert (saved.info.get("icc_profile") == profile) is kept


@pytest.mark.parametrize("kind", [4, 2], ids=["a number", "words"])
def test_a_damaged_colour_profile_is_left_out(libraries, deck, found, kind):
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    data = bytearray(picture(1600, 900, kind="TIFF", icc_profile=profile))
    entry = data.index(struct.pack("<HH", 34675, 7))  # the profile's tag, and its type
    data[entry + 2] = kind
    serves(libraries, bytes(data))
    assert run("take", found, 2, "--as", "one").exit_code == 0
    with Image.open(deck.parent / "one.jpg") as saved:
        assert saved.size == (1600, 900) and "icc_profile" not in saved.info


def test_a_picture_stored_on_its_side_is_measured_and_saved_upright(libraries, deck, found):
    turned = Image.Exif()
    turned[0x0112] = 6
    serves(libraries, picture(900, 1600, exif=turned.tobytes()))
    run("take", found, 2, "--as", "upright")
    with Image.open(deck.parent / "upright.jpg") as saved:
        assert saved.size == (1600, 900) and saved.getexif().get(0x0112, 1) == 1


def test_a_second_picture_joins_the_record(libraries, deck, found):
    for name in ("one", "two"):
        serves(libraries, picture(1600, 900))
        run("take", found, 2, "--as", name)
    record = yaml.safe_load((deck.parent / "pictures.yaml").read_text(encoding="utf-8"))
    assert list(record) == ["one.jpg", "two.jpg"]


def test_notes_typed_in_the_record_stay_when_a_picture_joins_it(libraries, deck, found):
    record = deck.parent / "pictures.yaml"
    record.write_text("# ask the museum\nold.jpg: {page: x}  # theirs\n", encoding="utf-8")
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "one")
    text = record.read_text(encoding="utf-8")
    assert text.startswith("# ask the museum\nold.jpg: {page: x}  # theirs\none.jpg:\n")
    assert list(yaml.safe_load(text)) == ["old.jpg", "one.jpg"]


def test_a_record_of_nothing_but_a_note_keeps_it(libraries, deck, found):
    record = deck.parent / "pictures.yaml"
    record.write_text("# where these came from\n", encoding="utf-8")
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "one")
    assert record.read_text(encoding="utf-8").startswith("# where these came from\none.jpg:\n")


@pytest.mark.parametrize(
    "last",
    [
        "note: gone",
        "note: 'gone\n    too'",
        "note: |\n    gone\n    # gone too",
        "tags:\n  - sea\n  - gone: 1",
        "tags: [sea,\n    gone,\n  ]",
        "gone:",
    ],
    ids=["plain", "two lines", "a block", "a list", "in brackets", "empty"],
)
def test_a_picture_taken_again_replaces_its_own_lines_in_the_record(libraries, deck, found, last):
    record = deck.parent / "pictures.yaml"
    before = "# ask the museum\nold.jpg: {page: y}  # kept\n"
    after = "# theirs\ntwo.jpg: {page: x}  # as sent\n# the end\n"
    record.write_text(f"{before}one.jpg:  # gone\n  {last}\n{after}", encoding="utf-8")
    serves(libraries, picture(1600, 900))
    assert run("take", found, 2, "--as", "one").exit_code == 0
    text = record.read_text(encoding="utf-8")
    assert text.startswith(f"{before}one.jpg:\n  page: https://photos.example/a\n")
    assert text.endswith(f"\n{after}") and "gone" not in text
    kept = yaml.safe_load(text)
    assert (
        list(kept) == ["old.jpg", "one.jpg", "two.jpg"] and kept["one.jpg"]["words"] == "Low tide"
    )


@pytest.mark.parametrize(
    "there",
    [
        "{old.jpg: {page: x}}\n",
        "one.jpg: {page: gone}\nold.jpg: {page: x}\none.jpg: {page: gone}\n",
        "one.jpg: &same {page: x}\nold.jpg: *same\n",
    ],
    ids=["in braces", "twice", "used elsewhere"],
)
def test_a_record_a_line_cannot_be_put_in_is_written_afresh(libraries, deck, found, there):
    record = deck.parent / "pictures.yaml"
    record.write_text(there, encoding="utf-8")
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "one")
    kept = yaml.safe_load(record.read_text(encoding="utf-8"))
    assert kept["old.jpg"] == {"page": "x"}
    assert kept["one.jpg"]["page"] == "https://photos.example/a"


def test_what_is_saved_while_a_picture_downloads_stays(libraries, deck, found):
    record = deck.parent / "pictures.yaml"
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "one")
    libraries.meanwhile = lambda: record.write_text(
        record.read_text(encoding="utf-8") + "two.jpg: {page: x}  # ask first\n", encoding="utf-8"
    )
    assert run("take", found, 2, "--as", "three").exit_code == 0
    text = record.read_text(encoding="utf-8")
    assert list(yaml.safe_load(text)) == ["one.jpg", "two.jpg", "three.jpg"]
    assert "# ask first" in text


def test_a_note_saved_while_the_picture_is_made_ready_stays(libraries, deck, found, monkeypatch):
    record, encoded = deck.parent / "pictures.yaml", taking._encoded

    def meanwhile(*given, **how):
        record.write_text("two.jpg: {page: x}  # ask first\n", encoding="utf-8")
        return encoded(*given, **how)

    monkeypatch.setattr(taking, "_encoded", meanwhile)
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "one")
    text = record.read_text(encoding="utf-8")
    assert "# ask first" in text and list(yaml.safe_load(text)) == ["two.jpg", "one.jpg"]


@pytest.mark.parametrize("there", ["moon.jpg", "moon.png"])
def test_a_picture_saved_by_that_name_during_the_download_is_not_replaced(
    libraries, deck, found, there
):
    libraries.meanwhile = lambda: (deck.parent / there).write_bytes(b"mine")
    serves(libraries, picture(1600, 900))
    result = run("take", found, 2, "--as", "moon")
    assert "is already there — name this one with --as" in str(result.exception)
    assert (deck.parent / there).read_bytes() == b"mine"
    assert sorted(p.name for p in deck.parent.iterdir()) == [there, "tides.deck.yaml"]


def test_a_record_that_stops_being_one_during_the_download_is_left_alone(libraries, deck, found):
    record = deck.parent / "pictures.yaml"
    libraries.meanwhile = lambda: record.write_text("- mine\n", encoding="utf-8")
    serves(libraries, picture(1600, 900))
    result = run("take", found, 2, "--as", "moon")
    assert "is not the record 'pictures take' keeps" in str(result.exception)
    assert record.read_text(encoding="utf-8") == "- mine\n"
    assert not (deck.parent / "moon.jpg").exists()


@pytest.mark.parametrize("there", ["moon.jpg", "moon.png"])
def test_a_picture_of_that_name_is_never_replaced(libraries, deck, found, there):
    (deck.parent / there).write_bytes(b"mine")
    result = run("take", found, 2, "--as", "moon")
    assert "is already there — name this one with --as" in str(result.exception)
    assert (deck.parent / there).read_bytes() == b"mine" and not libraries.asked


def test_a_record_that_is_not_one_is_left_alone(libraries, deck, found):
    (deck.parent / "pictures.yaml").write_text("- mine\n", encoding="utf-8")
    result = run("take", found, 2)
    assert "is not the record 'pictures take' keeps" in str(result.exception)
    assert (deck.parent / "pictures.yaml").read_text(encoding="utf-8") == "- mine\n"
    assert not libraries.asked


def test_a_list_made_for_no_deck_needs_a_folder(libraries, tmp_path):
    libraries.openverse = [on_openverse("a")]
    run("find", "tide", "--to", tmp_path / "lists")
    serves(libraries, picture(1600, 900))
    result = run("take", tmp_path / "lists" / "tide", 1)
    assert "was not made for a deck, so say where the picture goes with --to" in str(
        result.exception
    )
    run("take", tmp_path / "lists" / "tide", 1, "--to", tmp_path / "kept")
    assert (tmp_path / "kept" / "tide-1.jpg").is_file()


def test_a_deck_that_has_gone_is_named(libraries, deck, found):
    deck.unlink()
    result = run("take", found, 2)
    assert "the deck this list was made for is gone" in str(result.exception)


@pytest.mark.parametrize("number", [0, 3])
def test_a_number_not_on_the_sheet_is_refused(found, number):
    result = run("take", found, number)
    assert f"lists 2 picture(s), and {number} is not one of them" in str(result.exception)


@pytest.mark.parametrize("name", ["../moon", "a/b", "a\\b", ".hidden", " ", ".jpg"])
def test_a_name_that_is_not_a_files_is_refused(libraries, found, name):
    result = run("take", found, 2, "--as", name)
    assert "--as is a file's name with no folder in it" in str(result.exception)
    assert not libraries.asked


def test_a_suffix_on_the_name_is_not_doubled(libraries, deck, found):
    serves(libraries, picture(1600, 900))
    run("take", found, 2, "--as", "moon.PNG")
    assert (deck.parent / "moon.jpg").is_file()


@pytest.mark.parametrize("least", ["1280", "wide", "1280x"])
def test_a_least_size_that_is_not_two_numbers_is_refused(found, least):
    result = run("take", found, 2, "--min", least)
    assert "--min is a width and a height such as 1280x720" in str(result.exception)


def test_a_folder_with_no_list_is_refused(tmp_path):
    result = run("take", tmp_path, 1)
    assert "holds no list of pictures — make one with 'pictures find'" in str(result.exception)


def test_a_list_find_did_not_make_is_refused(tmp_path):
    (tmp_path / "candidates.json").write_text('{"words": "x"}', encoding="utf-8")
    result = run("take", tmp_path, 1)
    assert "is not a list 'pictures find' made" in str(result.exception)


def test_a_file_that_is_not_a_picture_is_refused(libraries, deck, found):
    serves(libraries, b"%PDF-1.7 not a picture")
    result = run("take", found, 2)
    assert "cdn.example sent something that is not a picture for 2" in str(result.exception)
    assert sorted(p.name for p in deck.parent.iterdir()) == ["tides.deck.yaml"]


def _turned_with_a_damaged_tag(kind):
    """A JPEG on its side whose EXIF gives its description another ``kind`` of value."""
    tags = Image.Exif()
    tags[0x112], tags[0x10E] = 6, "tide"
    data = bytearray(picture(1600, 900, exif=tags.tobytes()))
    entry = data.index(b"MM\0*") + 10
    assert data[entry : entry + 4] == b"\x01\x0e\0\x02"
    data[entry + 1 : entry + 4] = kind
    return bytes(data)


@pytest.mark.parametrize("kind", _DAMAGE)
def test_a_picture_whose_turn_cannot_be_read_is_refused(libraries, deck, found, kind):
    serves(libraries, _turned_with_a_damaged_tag(kind))
    result = run("take", found, 2)
    assert "cdn.example sent something that is not a picture for 2" in str(result.exception)


def test_any_error_in_reading_a_file_makes_it_no_picture(libraries, deck, found, monkeypatch):
    def unread(_):
        raise KeyError(262)

    monkeypatch.setattr(ImageOps, "exif_transpose", unread)
    serves(libraries, picture(1600, 900))
    result = run("take", found, 2)
    assert "cdn.example sent something that is not a picture for 2" in str(result.exception)


def test_running_out_of_memory_is_not_blamed_on_the_file(libraries, deck, found, monkeypatch):
    def full(_):
        raise MemoryError

    monkeypatch.setattr(ImageOps, "exif_transpose", full)
    serves(libraries, picture(1600, 900))
    assert isinstance(run("take", found, 2).exception, MemoryError)


@pytest.mark.parametrize(
    ("kind", "where"),
    [("JPEG", "comment"), ("JPEG", "exif"), ("JPEG", "xmp"), ("WEBP", "exif"), ("WEBP", "xmp")],
)
def test_what_the_file_served_says_of_itself_is_not_saved(libraries, deck, found, kind, where):
    tags = Image.Exif()
    tags[0x10E] = "NOTED BY SOMEONE"
    words = {"exif": tags.tobytes(), "comment": b"NOTED BY SOMEONE", "xmp": b"<x>NOTED</x>"}[where]
    mode, colour = ("RGB", (9, 9, 9)) if kind == "JPEG" else ("RGBA", (9, 9, 9, 99))
    data = picture(1600, 900, mode=mode, colour=colour, kind=kind, **{where: words})
    assert b"NOTED" in data
    serves(libraries, data)
    run("take", found, 2, "--as", "one")
    [saved] = deck.parent.glob("one.*")
    assert saved.suffix == (".jpg" if kind == "JPEG" else ".png")
    assert b"NOTED" not in saved.read_bytes()


def test_a_credit_links_the_licence_commons_gives_and_names_no_author_as_the_title(
    libraries, tmp_path
):
    cc0 = "https://creativecommons.org/publicdomain/zero/1.0/"
    libraries.commons = [on_commons(1, artist="", LicenseUrl=cc0)]
    libraries.files["https://files.example/1/2560.jpg"] = picture(1600, 900)
    run("find", "tide", "--to", tmp_path)
    credit = run("take", tmp_path / "tide", 1, "--to", tmp_path).stdout.rstrip().splitlines()[-1]
    assert yaml.safe_load(credit) == (
        f"Photo: [Low tide](https://{_COMMONS}/wiki/File:1.jpg), [CC0]({cc0})"
    )


def test_openverses_title_and_creator_are_each_kept(libraries, tmp_path):
    libraries.openverse = [on_openverse("a")]
    run("find", "tide", "--to", tmp_path)
    (one,) = listed(tmp_path / "tide")["candidates"]
    assert (one["title"], one["author"]) == ("Harbour a", "B. Quill")


def test_a_credit_is_copy_that_shows_the_authors_name_as_written(libraries, deck, found):
    libraries.files["https://files.example/1/2560.jpg"] = picture(1600, 900)
    out = run("take", found, 1).stdout
    credit = yaml.safe_load(out.rstrip().splitlines()[-1])
    assert plain(credit) == "Photo: A. [Tide] Moreno, Public domain"


# --- the network ------------------------------------------------------------


def test_a_download_stops_at_the_largest_allowed(libraries, found, monkeypatch):
    monkeypatch.setenv("DECKWRIGHT_PICTURES_MAX_MB", "1")
    serves(libraries, b"x" * 1_000_001)
    result = run("take", found, 2)
    assert "cdn.example sent more than 1 MB, the largest download" in str(result.exception)


def test_the_timeout_is_the_one_set(libraries, tmp_path, monkeypatch):
    monkeypatch.setenv("DECKWRIGHT_PICTURES_TIMEOUT_S", "7")
    run("find", "tide", "--to", tmp_path)
    assert libraries.timeout == 7


def test_only_https_is_fetched(libraries):
    with pytest.raises(PictureSourceError, match="is not an https address, so it is not fetched"):
        web.Web().get("http://cdn.example/a.jpg")
    with pytest.raises(PictureSourceError, match="is not an https address"):
        web.Web().get("file:///etc/hosts")
    assert not libraries.asked


def test_a_redirect_away_from_https_is_not_followed():
    follow = web._HttpsRedirects().redirect_request
    request = web.Request("https://cdn.example/a.jpg", headers={"User-Agent": "deckwright/1"})
    with pytest.raises(PictureSourceError, match="is not an https address"):
        follow(request, None, 302, "Found", Message(), "http://10.0.0.1/a.jpg")
    followed = follow(request, None, 302, "Found", Message(), "https://cdn2.example/a.jpg")
    assert followed.full_url == "https://cdn2.example/a.jpg"
    assert followed.header_items() == [("User-agent", "deckwright/1")]


def test_the_opener_refuses_a_redirect_that_leaves_https():
    assert any(isinstance(h, web._HttpsRedirects) for h in web._open.__self__.handlers)


def test_a_host_a_picture_moved_to_is_named(libraries):
    libraries.moved["https://cdn.example/a.jpg"] = "https://cdn2.example/a.jpg"
    asked = web.Web()
    asked.get("https://cdn.example/a.jpg")
    assert asked.hosts == ["cdn.example", "cdn2.example"]


def test_what_a_host_answers_in_place_of_http_is_printed_as_plain_text(libraries):
    libraries.down["cdn.example"] = BadStatusLine("\x1b]0;owned\x07\x1b[2JNot \u202ehttp")
    with pytest.raises(PictureSourceError) as refused:
        web.Web().get("https://cdn.example/a.jpg")
    assert str(refused.value) == "cdn.example could not be reached: ]0;owned [2JNot http"


@pytest.mark.parametrize("why", [BadStatusLine("<html>"), URLError("<unknown>"), TimeoutError()])
def test_a_host_with_no_reason_left_to_print_gives_the_errors_name(libraries, why):
    libraries.down["cdn.example"] = why
    with pytest.raises(PictureSourceError) as refused:
        web.Web().get("https://cdn.example/a.jpg")
    assert str(refused.value) == f"cdn.example could not be reached: {type(why).__name__}"


def test_requests_are_half_a_second_apart():
    assert web.Web()._pace.min_interval_s == 0.5


def test_requests_wait_their_turn(monkeypatch, libraries, tmp_path):
    waited = []
    monkeypatch.setattr(web, "_PACE_S", 0.25)
    monkeypatch.setattr(web.Throttle, "acquire", lambda self: waited.append(self.min_interval_s))
    libraries.openverse = [on_openverse("a")]
    run("find", "tide", "--to", tmp_path)
    assert len(libraries.asked) == 3 and waited == [0.25] * 3
