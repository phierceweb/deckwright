"""The ``video`` component: each refusal, the ceiling's default, and the timing and records a
built movie leaves. Most clips here are bytes under a name, since only ``play: auto`` reads one."""

from __future__ import annotations

import errno
import json
import os
import shlex
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.conform.clip import write_clip
from deckwright.errors import LayoutError, SpecError, ThemeError
from deckwright.utils.clip import clip_hash, clip_ms, max_video_mb

_HEAD = "theme: base\ntitle: T\nout: out/V.pptx\n---\n"
_VIDEO = "video: {src: demo.mp4, poster: demo.png, alt: The importer running}"
_CLIP = b"\x00\x00\x00\x18ftypmp42 a clip"


@pytest.fixture
def project(tmp_path):
    """A folder holding ``demo.mp4`` and its 16:9 near-black ``demo.png``, and a build in it."""
    (tmp_path / "demo.mp4").write_bytes(_CLIP)
    Image.new("RGB", (320, 180), (10, 10, 20)).save(tmp_path / "demo.png")

    def build(slide: str):
        spec = tmp_path / "v.deck.yaml"
        spec.write_text(_HEAD + slide)
        built = build_deck(spec)
        data = json.loads(built.manifest.read_text())["slides"][0]
        return Presentation(str(built.deck)).slides[0], data

    build.folder = tmp_path
    return build


def _place(component: str, *, at: str = "{cols: right-half}", extra: str = "") -> str:
    return f"  - {{at: {at}, {extra}{component}}}\n"


def _one(component: str = _VIDEO, **kwargs) -> str:
    return "title: A demo\nplace:\n" + _place(component, **kwargs)


def _refused(project, component: str, *said: str) -> str:
    with pytest.raises(LayoutError) as caught:
        project(_one(component))
    message = str(caught.value)
    assert message.startswith("slide 1 (component 'video'): ")
    for words in said:
        assert words in message
    return message


def _movie(slide):
    return next(s for s in slide.shapes if s._element.find(f".//{qn('a:videoFile')}") is not None)


def _targets(slide) -> list[int]:
    """The shape each ``p:video`` node on the slide names, from its one timing tree."""
    assert len(slide._element.findall(qn("p:timing"))) == 1
    return [
        int(node.find(f".//{qn('p:spTgt')}").get("spid"))
        for node in slide._element.iter(qn("p:video"))
    ]


def test_a_missing_src_is_refused(project):
    _refused(project, "video: {poster: demo.png}", "'src' must name a .mp4 or .mov file")


def test_a_missing_poster_is_refused_with_the_command_that_writes_one(project):
    (project.folder / "clips").mkdir()
    (project.folder / "clips/my demo.mp4").write_bytes(_CLIP)
    clips = project.folder / "clips"
    src = shlex.quote(str(clips / "my demo.mp4"))
    still = shlex.quote(str(project.folder / "my demo-poster.png"))
    command = f"ffmpeg -i {src} -frames:v 1 {still}"
    _refused(project, "video: {src: clips/my demo.mp4}", "'poster'", command)


def test_the_command_that_writes_a_poster_runs_from_any_folder(project, monkeypatch):
    monkeypatch.chdir(project.folder)
    spec = Path("near.deck.yaml")
    spec.write_text(_HEAD + _one("video: {src: demo.mp4}"))
    with pytest.raises(LayoutError) as caught:
        build_deck(spec)
    clip, still = (shlex.quote(f"{Path.cwd()}/{name}") for name in ("demo.mp4", "demo-poster.png"))
    assert f"`ffmpeg -i {clip} -frames:v 1 {still}`" in str(caught.value)


def _beside(folder, theme_file):
    write_clip(folder / "my demo.mp4")
    return "my demo.mp4"


def _in_a_folder(folder, theme_file):
    (folder / "clips").mkdir()
    write_clip(folder / "clips/my demo.mp4")
    return "clips/my demo.mp4"


def _in_the_template(folder, theme_file):
    clip = write_clip(folder / "taken.mp4")
    with zipfile.ZipFile(theme_file.parent / "assets/t.pptx", "a") as package:
        package.write(clip, "ppt/media/my demo.mp4")
    return "my demo.mp4"


@pytest.mark.parametrize("put", [_beside, _in_a_folder, _in_the_template])
def test_the_command_as_the_cli_prints_it_writes_a_poster_the_spec_finds(
    project, theme_file, tmp_path_factory, put
):
    src = put(project.folder, theme_file)
    spec = project.folder / "t.deck.yaml"
    head = _HEAD.replace("base", str(theme_file))
    spec.write_text(head + _one(f"video: {{src: {src}}}"))
    ran_in, elsewhere = (tmp_path_factory.mktemp(name) for name in ("ran", "elsewhere"))
    env = {k: v for k, v in os.environ.items() if k not in ("FORCE_COLOR", "TTY_COMPATIBLE")}
    printed = subprocess.run(
        [sys.executable, "-m", "deckwright.cli", "build", str(spec)],
        cwd=ran_in,
        env={**env, "COLUMNS": "80", "DECKWRIGHT_CACHE_DIR": "cache"},
        capture_output=True,
        text=True,
        check=False,
    ).stderr
    command = shlex.split(printed.partition("`")[2].rpartition("`")[0])
    assert command[0] == "ffmpeg"
    assert Path(command[2]).is_absolute() and Path(command[2]).name == "my demo.mp4"
    assert command[-1] == str(project.folder / "my demo-poster.png")
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not on this machine")
    subprocess.run(
        command, cwd=elsewhere, stdin=subprocess.DEVNULL, capture_output=True, check=True
    )
    shutil.rmtree(ran_in)

    movie = _movie(_on_theme(project, theme_file, src, "my demo-poster.png"))
    assert movie.part.related_part(movie._element.blip_rId).image.size == (64, 36)  # the clip's


def test_an_unknown_field_is_refused(project):
    _refused(project, "video: {src: demo.mp4, poster: demo.png, fit: cover}", "'fit'", "poster")


@pytest.mark.parametrize("name", ["demo.avi", "demo.mp4.txt", "demo"])
def test_a_clip_of_another_type_is_refused(project, name):
    (project.folder / name).write_bytes(_CLIP)
    _refused(
        project,
        f"video: {{src: {name}, poster: demo.png}}",
        f"'src': {name!r} is not a .mp4 or .mov file",
    )


@pytest.mark.parametrize(
    "name, ext, content_type",
    [
        ("Demo.MP4", "mp4", "video/mp4"),
        ("clip.mp4.mov", "mov", "video/quicktime"),
        ("Q&A.mov", "mov", "video/quicktime"),
    ],
)
def test_a_clip_is_typed_by_its_last_suffix_whatever_its_case(project, name, ext, content_type):
    (project.folder / name).write_bytes(_CLIP)
    slide, _ = project(_one(f"video: {{src: '{name}', poster: demo.png, alt: A demo}}"))
    link = _movie(slide)._element.find(f".//{qn('a:videoFile')}").get(qn("r:link"))
    part = slide.part.related_part(link)
    assert (part.partname.ext, part.content_type, part.blob) == (ext, content_type, _CLIP)


def test_a_directory_named_as_a_clip_is_refused(project):
    (project.folder / "takes.mp4").mkdir()
    _refused(
        project,
        "video: {src: takes.mp4, poster: demo.png}",
        "'src': 'takes.mp4' is a directory",
    )


def test_an_empty_clip_is_refused(project):
    (project.folder / "none.mp4").write_bytes(b"")
    _refused(project, "video: {src: none.mp4, poster: demo.png}", "'src': 'none.mp4' is empty")


def test_a_clip_nobody_may_read_is_refused(project, monkeypatch):
    read = Path.read_bytes

    def locked(path):
        if path.name == "demo.mp4":
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", locked)
    _refused(
        project,
        "video: {src: demo.mp4, poster: demo.png}",
        f"'src': cannot read {project.folder / 'demo.mp4'}: Permission denied",
    )


def test_a_clip_over_the_ceiling_is_refused_with_the_size_and_the_variable(project, monkeypatch):
    monkeypatch.setenv("DECKWRIGHT_MAX_VIDEO_MB", "2")
    clip = project.folder / "long.mp4"
    clip.write_bytes(bytes(2_000_001))
    _refused(
        project,
        "video: {src: long.mp4, poster: demo.png}",
        "'src': 'long.mp4' is 2.1 MB",
        "2 MB",
        "DECKWRIGHT_MAX_VIDEO_MB",
    )
    clip.write_bytes(bytes(2_000_000))
    project(_one("video: {src: long.mp4, poster: demo.png}"))


def test_the_ceiling_is_fifty_by_default(monkeypatch):
    monkeypatch.delenv("DECKWRIGHT_MAX_VIDEO_MB", raising=False)
    assert max_video_mb() == 50


@pytest.mark.parametrize("value", ["0", "-5", "lots"])
def test_a_ceiling_that_is_no_size_gives_the_default(monkeypatch, value):
    monkeypatch.setenv("DECKWRIGHT_MAX_VIDEO_MB", value)
    assert max_video_mb() == 50


def _svg(path):
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="9"/>')


def _text(path):
    path.write_text("not a picture")


def _webp(path):
    Image.new("RGB", (16, 9)).save(path, format="WEBP")


def _two_in_one(path):
    """A JPEG that opens as one and that Pillow names MPO, which python-pptx cannot place."""
    frame = Image.new("RGB", (16, 9))
    frame.save(path, format="MPO", save_all=True, append_images=[frame])


def _cut_short(path):
    Image.effect_noise((64, 36), 50).save(path, format="PNG")
    path.write_bytes(path.read_bytes()[:200])


@pytest.mark.parametrize(
    "name, write",
    [
        ("frame.svg", _svg),
        ("frame.mp4", lambda path: path.write_bytes(_CLIP)),
        ("frame.txt", _text),
        ("frame.png", _text),
        ("frame.png", _webp),
        ("frame.jpg", _cut_short),
        ("frame.jpg", _two_in_one),
        ("frame.webp", _webp),
        ("frame", lambda path: Image.new("RGB", (16, 9)).save(path, format="PNG")),
    ],
    ids=[
        "svg",
        "clip",
        "text",
        "text-as-png",
        "webp-as-png",
        "cut-short",
        "two-in-one",
        "webp",
        "no-suffix",
    ],
)
def test_a_poster_that_is_not_a_png_or_jpeg_is_refused(project, name, write):
    write(project.folder / name)
    _refused(
        project,
        f"video: {{src: demo.mp4, poster: {name}}}",
        f"'poster': {name!r} is not a PNG or JPEG picture",
    )


@pytest.mark.parametrize("name", ["still.jpg", "still.JPEG"])
def test_a_jpeg_poster_builds(project, name):
    Image.new("RGB", (100, 200), "red").save(project.folder / name, format="JPEG")
    slide, _ = project(_one(f"video: {{src: demo.mp4, poster: {name}}}"))
    movie = _movie(slide)
    assert movie.height / movie.width == pytest.approx(2, abs=0.01)


@pytest.mark.parametrize(
    "body, said",
    [
        ("{src: ../up.mp4, poster: demo.png}", "video src '../up.mp4' climbs out"),
        ("{src: demo.mp4, poster: /gone.png}", "video poster '/gone.png' does not exist"),
        ("{src: demo.mp4, poster: 2026}", "video poster '2026' was not found"),
        ("{src: gone.mp4, poster: demo.png}", "video src 'gone.mp4' was not found"),
        ("{src: demo.mp4, poster: gone.png}", "video poster 'gone.png' was not found"),
    ],
)
def test_a_missing_file_is_named_by_its_field(project, body, said):
    with pytest.raises(ThemeError, match=said):
        project(_one(f"video: {body}"))


def test_a_template_holding_neither_file_is_named_with_the_field(project, theme_file):
    with pytest.raises(ThemeError, match="video src 'gone.mp4' was not found in .* nor inside"):
        _on_theme(project, theme_file, "gone.mp4", "demo.png")


def _on_theme(project, theme_file, src: str, poster: str):
    spec = project.folder / "t.deck.yaml"
    head = _HEAD.replace("base", str(theme_file))
    spec.write_text(head + _one(f"video: {{src: {src}, poster: {poster}}}"))
    return Presentation(str(build_deck(spec).deck)).slides[0]


def test_the_files_may_sit_beside_the_template_or_inside_it(project, theme_file):
    template = theme_file.parent / "assets/t.pptx"
    (template.parent / "beside.mp4").write_bytes(b"beside")
    with zipfile.ZipFile(template, "a") as package:
        package.write(project.folder / "demo.png", "ppt/media/inside.png")
    movie = _movie(_on_theme(project, theme_file, "beside.mp4", "inside.png"))
    link = movie._element.find(f".//{qn('a:videoFile')}").get(qn("r:link"))
    assert movie.part.related_part(link).blob == b"beside"
    assert movie.width / movie.height == pytest.approx(16 / 9, abs=0.01)


def test_a_reveal_triggered_by_a_movie_is_refused(project):
    with pytest.raises(LayoutError, match=r"slide 1 \(component 'video'\): 'reveals: demo'"):
        project(
            "title: T\nplace:\n"
            + _place(_VIDEO, extra="id: demo, ")
            + _place("card: {heading: A}", at="{cols: left-half}", extra="reveals: demo, ")
        )


def test_a_goto_on_a_movie_is_refused(project):
    with pytest.raises(SpecError, match="'goto: next' is on a video"):
        project(_one(extra="goto: next, "))


def test_a_goto_on_a_picture_still_builds(project):
    spec = project.folder / "v.deck.yaml"
    slide = _one("image: {src: demo.png, alt: A frame}", extra="goto: next, ")
    spec.write_text(f"{_HEAD}{slide}---\ntitle: Next\n")
    assert build_deck(spec).deck.is_file()


@pytest.mark.parametrize("extra", ["", "bleed: true, "], ids=["placed", "bled"])
@pytest.mark.parametrize("size", [(320, 180), (90, 180)], ids=["wide", "tall"])
def test_a_movie_sits_whole_in_its_placement_where_align_and_anchor_put_it(project, size, extra):
    """Bled too: a bled placement is the one the layout does not move to its anchor itself."""
    Image.new("RGB", size).save(project.folder / "demo.png")
    slide, data = project(_one(extra=f"align: right, anchor: bottom, {extra}"))
    movie, box = _movie(slide), data["placements"][0]["box"]
    left, top, width, height = (
        v / 914400 for v in (movie.left, movie.top, movie.width, movie.height)
    )
    assert width / height == pytest.approx(size[0] / size[1], abs=0.01)
    assert (width, height) != pytest.approx((box["w"], box["h"]), abs=0.5)
    assert left + width == pytest.approx(box["x"] + box["w"], abs=0.01)
    assert top + height == pytest.approx(box["y"] + box["h"], abs=0.01)
    assert width <= box["w"] + 0.01 and height <= box["h"] + 0.01


def test_a_movie_on_its_own_leaves_one_timing_tree_naming_it(project):
    slide, _ = project(_one())
    assert _targets(slide) == [_movie(slide).shape_id]


def test_a_movie_beside_a_build_shares_its_tree(project):
    slide, data = project(
        "title: T\nanimate: one_at_a_time\nplace:\n"
        + _place("bullets: {items: [One, Two]}", at="{cols: left-half}")
        + _place(_VIDEO)
    )
    movie = _movie(slide)
    assert _targets(slide) == [movie.shape_id]
    assert data["animations"][0]["steps"][-1] == [movie.name]


def test_a_movie_a_reveal_shows_keeps_its_node(project):
    slide, _ = project(
        "title: T\nplace:\n"
        + _place("card: {heading: A}", at="{cols: left-half}", extra="id: ask, ")
        + _place(_VIDEO, extra="reveals: ask, ")
    )
    assert _targets(slide) == [_movie(slide).shape_id]


def test_two_movies_and_a_build_give_two_nodes(project):
    slide, _ = project(
        "title: T\nanimate: together\nplace:\n"
        + _place(_VIDEO, at="{cols: left-half}")
        + _place(_VIDEO)
    )
    movies = [
        s.shape_id for s in slide.shapes if s._element.find(f".//{qn('a:videoFile')}") is not None
    ]
    assert len(movies) == 2
    assert _targets(slide) == movies


@pytest.fixture
def playable(project):
    """``project`` with ``clip.mp4`` beside its other files, one second long."""
    write_clip(project.folder / "clip.mp4")
    return project


_AUTO = "video: {src: clip.mp4, poster: demo.png, alt: The importer running, play: auto}"


def _calls(slide) -> list[str]:
    return [cmd.get("cmd") for cmd in slide._element.iter(qn("p:cmd"))]


@pytest.mark.parametrize(
    "field, said",
    [
        ("play: once", "'play' must be one of click, auto, got 'once'"),
        ("play: true", "'play' must be one of click, auto, got True"),
        ("loop: maybe", "'loop' must be true or false, got 'maybe'"),
    ],
)
def test_a_value_playback_does_not_take_is_refused(project, field, said):
    _refused(project, f"video: {{src: demo.mp4, poster: demo.png, {field}}}", said)


def test_a_clip_that_states_no_length_cannot_start_itself(project):
    _refused(
        project,
        "video: {src: demo.mp4, poster: demo.png, play: auto}",
        "'play: auto' needs the clip's length, and 'demo.mp4' states none",
    )


def test_a_movie_that_waits_for_its_click_is_written_as_one_with_neither_field(project):
    def written(fields: str):
        slide, data = project(_one(_VIDEO.replace("}", f"{fields}}}")))
        return etree.tostring(slide._element), data["shapes"]

    assert written(", play: click, loop: false") == written("")


def test_a_movie_that_starts_with_its_slide_is_played_for_the_clips_length(playable):
    slide, data = playable(_one(_AUTO.replace("}", ", loop: true}")))
    assert _targets(slide) == [_movie(slide).shape_id]
    assert _calls(slide) == ["playFrom(0.0)", "togglePause"]
    call = next(slide._element.iter(qn("p:cmd"))).find(f".//{qn('p:cTn')}")
    assert call.get("dur") == "1000"
    node = next(slide._element.iter(qn("p:video"))).find(f".//{qn('p:cTn')}")
    assert node.get("repeatCount") == "indefinite"
    (record,) = [s for s in data["shapes"] if s.get("clip")]
    assert record["play"] == "auto"
    assert "animations" not in data


def test_a_movie_a_click_starts_is_recorded_without_a_play(playable):
    _, data = playable(_one(_AUTO.replace("play: auto", "loop: true")))
    (record,) = [s for s in data["shapes"] if s.get("clip")]
    assert "play" not in record


_POINTS = _place("bullets: {items: [One, Two]}", at="{cols: left-half}")


@pytest.mark.parametrize(
    "slide",
    [
        "animate: one_at_a_time\nplace:\n" + _POINTS + _place(_AUTO),
        "animate: together\nplace:\n" + _POINTS + _place(_AUTO),
        "place:\n"
        + _place("card: {heading: A}", at="{cols: left-half}", extra="id: ask, ")
        + _place(_AUTO, extra="reveals: ask, "),
    ],
    ids=["one_at_a_time", "together", "reveals"],
)
def test_a_movie_a_click_brings_in_cannot_start_with_its_slide(playable, slide):
    with pytest.raises(LayoutError) as caught:
        playable(f"title: T\n{slide}")
    message = str(caught.value)
    assert message.startswith("slide 1 (component 'video'): 'play: auto' ")
    assert "'animate: none'" in message and "'reveals:'" in message


@pytest.mark.parametrize("animate", ["one_at_a_time", "together"])
def test_a_movie_kept_out_of_the_build_starts_with_its_slide(playable, animate):
    slide, data = playable(
        f"title: T\nanimate: {animate}\nplace:\n{_POINTS}{_place(_AUTO, extra='animate: none, ')}"
    )
    assert _calls(slide) == ["playFrom(0.0)", "togglePause"]
    assert _movie(slide).name not in str(data["animations"])


def _boxes(blob: bytes) -> list[tuple[bytes, bytes]]:
    """A clip's top-level boxes, each as its kind and its whole bytes."""
    out, at = [], 0
    while at < len(blob):
        size, kind = struct.unpack_from(">I4s", blob, at)
        out.append((kind, blob[at : at + size]))
        at += size
    return out


def _headed(clip: bytes, header: bytes) -> bytes:
    """``clip`` with its movie header's fields, from the version on, replaced by ``header``."""
    at = clip.index(b"mvhd") - 4
    (size,) = struct.unpack_from(">I", clip, at)
    box = struct.pack(">I4s", len(header) + 8, b"mvhd") + header
    moov = clip.index(b"moov") - 4
    (outer,) = struct.unpack_from(">I", clip, moov)
    clip = clip[:at] + box + clip[at + size :]
    return clip[:moov] + struct.pack(">I", outer - size + len(box)) + clip[moov + 4 :]


def _version_0(scale: int, length: int) -> bytes:
    return struct.pack(">IIIII", 0, 0, 0, scale, length) + bytes(80)


def _version_1(scale: int, length: int) -> bytes:
    return struct.pack(">IQQIQ", 1 << 24, 0, 0, scale, length) + bytes(80)


def test_a_clips_length_is_read_off_its_movie_header(tmp_path):
    clip = write_clip(tmp_path / "clip.mp4").read_bytes()
    boxes = _boxes(clip)
    assert [kind for kind, _ in boxes] == [b"ftyp", b"moov", b"free", b"mdat"]
    last = b"".join(b for k, b in boxes if k != b"moov") + dict(boxes)[b"moov"]
    wide = b"".join(
        struct.pack(">I4sQ", 1, k, len(b) + 8) + b[8:] if k == b"mdat" else b
        for k, b in (boxes[0], boxes[3], boxes[1])
    )
    assert clip_ms(clip) == 1000
    assert clip_ms(last) == 1000
    assert clip_ms(wide) == 1000
    to_the_end = b"".join(b for k, b in boxes if k != b"moov") + bytes(4) + dict(boxes)[b"moov"][4:]
    assert clip_ms(to_the_end) == 1000
    assert clip_ms(_headed(clip, _version_1(90000, 90000 * 6000))) == 6_000_000
    assert clip_ms(_headed(clip, _version_0(90000, 2703300))) == 30036  # 30036.67 ms


def test_a_clip_with_no_length_to_read_has_none(tmp_path):
    clip = write_clip(tmp_path / "clip.mp4").read_bytes()
    assert clip_ms(_CLIP) is None
    assert clip_ms(b"") is None
    assert clip_ms(b"".join(b for k, b in _boxes(clip) if k != b"moov")) is None
    assert clip_ms(_headed(clip, _version_0(1000, 0))) is None
    assert clip_ms(_headed(clip, _version_0(0, 1000))) is None
    assert clip_ms(_headed(clip, _version_0(1000, 0xFFFFFFFF))) is None  # ISO's "not known"
    assert clip_ms(_headed(clip, _version_1(1000, 0xFFFFFFFFFFFFFFFF))) is None
    assert clip_ms(clip[: clip.index(b"mvhd") + 14]) is None
    assert clip_ms(clip[: clip.index(b"mvhd") + 40]) is None  # the length is there, its box is cut


def test_the_record_carries_the_clip_and_the_alt_text(project):
    slide, data = project(_one())
    record = next(s for s in data["shapes"] if s["name"] == "s1.p1.video#1")
    assert record["clip"] == "454fb1f34bde6d2f"
    assert (record["rendered"], record["alt"]) == ("picture", "The importer running")
    assert _movie(slide)._element.nvPicPr.cNvPr.get("descr") == "The importer running"


def test_a_decorative_movie_is_marked_so(project):
    _, data = project(_one("video: {src: demo.mp4, poster: demo.png, decorative: true}"))
    assert next(s for s in data["shapes"] if s.get("clip"))["decorative"] is True


def test_a_title_over_a_bled_movie_is_inked_as_it_is_over_the_picture(project):
    """The poster is the ground: a title left on the page's ink would vanish into it."""

    def title(component: str) -> tuple[str, str]:
        _, data = project(
            f"title: Over it\nplace:\n  - {{bleed: true, at: {{box: {{x: 0%, y: 0%, w: 100%, h: 100%}}}}, {component}}}\n"
        )
        shape = next(s for s in data["shapes"] if s["name"] == "s1.chrome.title")
        return shape["fg"], shape["bg"]

    assert title(_VIDEO) == title("image: {src: demo.png, alt: A frame}")
    assert title(_VIDEO)[1] == "0A0A14"


def test_a_title_over_a_see_through_poster_is_judged_on_the_slides_own_ground(project):
    Image.new("RGBA", (320, 180), (0, 0, 0, 0)).save(project.folder / "demo.png")
    _, data = project(
        "title: Over it\nbackground: inverse\nplace:\n"
        + _place(_VIDEO, at="{box: {x: 0%, y: 0%, w: 100%, h: 100%}}", extra="bleed: true, ")
    )
    title = next(s for s in data["shapes"] if s["name"] == "s1.chrome.title")
    assert (title["fg"], title["bg"]) == ("FFFFFF", "12161B")


def test_a_clip_hash_is_the_builds_own_digest():
    assert clip_hash(b"abc") == "ba7816bf8f01cfea"
