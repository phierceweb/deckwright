"""A movie read back: drafted by `extract` as the `video` it is, and compared by `diff`."""

from __future__ import annotations

import io
import json

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.spec.draft import draft_spec, render_markdown
from deckwright.spec.extract import harvest
from deckwright.utils.a11y import describe
from deckwright.utils.clip import clip_hash

_CLIP = b"\x00\x00\x00\x18ftypmp42 a clip"
_SPEC = """theme: base
title: T
out: out/V.pptx
---
title: A demo
place:
  - at: {cols: left-half}
    bullets: {items: [Watch the counter]}
  - at: {cols: right-half}
    id: demo
    anchor: middle
    video: {src: demo.mov, poster: still.jpg, alt: The importer running}
"""


KEPT = pytest.mark.parametrize("kept", [False, pytest.param(True, marks=pytest.mark.kept_spec)])


def _still(kind="PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 180), (10, 10, 20)).save(buf, format=kind)
    return buf.getvalue()


@pytest.fixture
def deck(tmp_path):
    (tmp_path / "demo.mov").write_bytes(_CLIP)
    (tmp_path / "still.jpg").write_bytes(_still("JPEG"))
    spec = tmp_path / "v.deck.yaml"
    spec.write_text(_SPEC)
    return build_deck(spec).deck


def _drafted(deck):
    drafted = draft_spec(harvest(deck), title="Draft", theme="base")
    return drafted, [d for d in yaml.safe_load_all(drafted.text) if isinstance(d, dict)][1:]


def _rebuilt(drafted, home):
    for name, blob in drafted.media.items():
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_bytes(blob)
    (home / "draft.deck.yaml").write_text(drafted.text)
    return build_deck(home / "draft.deck.yaml", out=home / "Draft.pptx")


def _video(doc) -> dict:
    (entry,) = [e for e in doc["place"] if "video" in e]
    return entry


def _edit(deck, change):
    """``change`` made to the first slide by hand, given the slide and its movie."""
    prs = Presentation(str(deck))
    slide = prs.slides[0]
    change(
        slide,
        next(s for s in slide.shapes if s._element.find(f".//{qn('a:videoFile')}") is not None),
    )
    prs.save(str(deck))
    return deck


def _inserted(tmp_path, *, partname=None, still=None, whole=False, blob=_CLIP):
    """A deck from elsewhere holding one movie, stored as ``partname`` where one is given."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = (
        (0, 0, prs.slide_width, prs.slide_height)
        if whole
        else (Inches(1), Inches(1), Inches(4), Inches(2.25))
    )
    movie = slide.shapes.add_movie(
        io.BytesIO(blob),
        *box,
        poster_frame_image=io.BytesIO(still or _still()),
        mime_type="video/mp4",
    )
    describe(movie, alt="The importer running")
    slide._element.remove(slide._element.find(qn("p:timing")))
    if partname:
        part = slide.part.related_part(
            movie._element.find(f".//{qn('a:videoFile')}").get(qn("r:link"))
        )
        part.partname = type(part.partname)(partname)
    path = tmp_path / "theirs.pptx"
    prs.save(str(path))
    return path


@KEPT
def test_a_built_movie_rebuilds_from_its_draft(deck, tmp_path, kept):
    drafted, (doc,) = _drafted(deck)
    entry = _video(doc)
    assert entry["id"] == "demo"
    assert entry.get("anchor") == ("middle" if kept else None)
    assert entry["video"] == {
        "src": "draft.media/slide1-demo.mov",
        "poster": "draft.media/slide1-demo.poster.jpg",
        "alt": "The importer running",
    }
    assert drafted.media == {
        "draft.media/slide1-demo.mov": _CLIP,
        "draft.media/slide1-demo.poster.jpg": _still("JPEG"),
    }
    assert "not kept" not in drafted.text
    built = _rebuilt(drafted, tmp_path / "again")
    (record,) = [
        s for s in json.loads(built.manifest.read_text())["slides"][0]["shapes"] if s.get("clip")
    ]
    assert record["clip"] == clip_hash(_CLIP)
    assert record["name"] == "s1.demo.video#1"


@KEPT
def test_a_movie_marked_decorative_by_hand_is_drafted_so(deck, kept):
    _edit(deck, lambda slide, movie: describe(movie, decorative=True))
    _, (doc,) = _drafted(deck)
    assert _video(doc)["video"]["decorative"] is True
    assert "alt" not in _video(doc)["video"]


@pytest.mark.parametrize("whole", [False, True], ids=["in a box", "over the slide"])
def test_a_movie_inserted_by_hand_is_drafted_too(tmp_path, whole):
    path = _inserted(tmp_path, whole=whole)
    drafted, (doc,) = _drafted(path)
    assert _video(doc)["video"] == {
        "src": "draft.media/slide1-1.mp4",
        "poster": "draft.media/slide1-1.poster.png",
        "alt": "The importer running",
    }
    assert "not converted" not in drafted.text
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()
    assert "*video: The importer running*" in render_markdown(harvest(path), title="T")


def test_a_built_movie_is_a_video_in_a_transcript(deck):
    assert "*video: The importer running*" in render_markdown(harvest(deck), title="T")


def _no_clip(slide, movie):
    """The movie's link pointed at a path on somebody's disk, with no copy in the deck."""
    video = movie._element.find(f".//{qn('a:videoFile')}")
    rel_type = slide.part.rels[video.get(qn("r:link"))].reltype
    video.set(
        qn("r:link"), slide.part.relate_to("file:///Users/a/x.mp4", rel_type, is_external=True)
    )
    lst = movie._element.find(f".//{qn('p:nvPr')}/{qn('p:extLst')}")
    lst.getparent().remove(lst)


def _dangling(slide, movie):
    movie._element.find(f".//{qn('a:videoFile')}").set(qn("r:link"), "rId99")


@pytest.mark.parametrize("lost", [_no_clip, _dangling])
@KEPT
def test_a_movie_the_deck_only_links_is_left_out_with_the_reason(deck, lost, kept):
    drafted, (doc,) = _drafted(_edit(deck, lost))
    assert all("video" not in e and "image" not in e for e in doc["place"])
    assert (
        "# not converted: media 's1.demo.video#1' — a linked movie, whose file is not in the deck\n"
        in drafted.text
    )
    assert "# alt text on media 's1.demo.video#1': The importer running\n" in drafted.text
    assert drafted.media == {}


@pytest.mark.parametrize(
    "stored,why",
    [
        ({"partname": "/ppt/media/media1.wmv"}, "'media1.wmv' is not a .mp4 or .mov file"),
        ({"blob": b""}, "'media1.mp4' is empty"),
        ({"blob": b"x" * 1_100_000}, "'media1.mp4' is 1.1 MB, over the 1 MB a clip may be"),
        ({"still": _still("GIF")}, "a movie whose poster is not a PNG or JPEG picture"),
    ],
    ids=["type", "empty", "size", "poster"],
)
def test_a_movie_the_component_would_refuse_is_left_out_with_the_reason(
    tmp_path, monkeypatch, stored, why
):
    monkeypatch.setenv("DECKWRIGHT_MAX_VIDEO_MB", "1")
    drafted, (doc,) = _drafted(_inserted(tmp_path, **stored))
    assert "place" not in doc
    assert drafted.media == {}
    assert f" — {why}" in drafted.text


def test_a_movie_with_no_poster_is_left_out_with_the_reason(deck):
    def bare(slide, movie):
        del movie._element.find(f".//{qn('a:blip')}").attrib[qn("r:embed")]

    drafted, (doc,) = _drafted(_edit(deck, bare))
    assert all("video" not in e for e in doc["place"])
    assert " — a movie whose poster is not a PNG or JPEG picture" in drafted.text


def test_a_movie_whose_poster_is_no_picture_is_left_out_with_the_reason(deck):
    def spoil(slide, movie):
        slide.part.related_part(movie._element.blip_rId)._blob = b"not a picture"

    drafted, (doc,) = _drafted(_edit(deck, spoil))
    assert all("video" not in e for e in doc["place"])
    assert " — a movie whose poster is not a PNG or JPEG picture" in drafted.text


def _crop(slide, movie):
    movie.crop_left = 0.1


def _no_crop(slide, movie):
    movie.crop_left = 0


def _plays_with_the_slide(slide, movie):
    """The timing PowerPoint writes for a movie that starts with the slide, cut to the nodes a
    reader looks at: the call that starts it, and the click that pauses it."""
    slide._element.remove(slide._element.find(qn("p:timing")))
    spid = movie.shape_id
    call = (
        '<p:par><p:cTn id="{id}" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" '
        'nodeType="{node}"><p:childTnLst><p:cmd type="call" cmd="{cmd}"><p:cBhvr>'
        '<p:cTn id="{inner}" dur="1000" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        "</p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>"
    )
    slide._element.append(
        parse_xml(
            f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" '
            'nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
            "<p:childTnLst>"
            + call.format(id=3, node="afterEffect", cmd="playFrom(0.0)", inner=4, spid=spid)
            + "</p:childTnLst></p:cTn></p:seq>"
            f'<p:video><p:cMediaNode vol="80000"><p:cTn id="5" fill="hold" display="0"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cMediaNode></p:video>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="6" nodeType="interactiveSeq">'
            f'<p:stCondLst><p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="{spid}"/>'
            "</p:tgtEl></p:cond></p:stCondLst><p:childTnLst>"
            + call.format(id=7, node="clickEffect", cmd="togglePause", inner=8, spid=spid)
            + "</p:childTnLst></p:cTn></p:seq>"
            "</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"
        )
    )


_CROP = "its crop is not kept: a video shows the whole poster"
_PLAYBACK = "its playback is not kept: a video has no field for it"


@KEPT
@pytest.mark.parametrize(
    "change,note",
    [(_crop, _CROP), (_plays_with_the_slide, _PLAYBACK), (_no_crop, None)],
    ids=["crop", "playback", "a crop of nothing"],
)
def test_a_crop_or_playback_set_by_hand_is_said_to_be_left_behind(deck, change, note, kept):
    drafted, (doc,) = _drafted(_edit(deck, change))
    assert _video(doc)["video"]["src"].endswith(".mov")
    assert ("not kept" in drafted.text) is (note is not None)
    if note:
        assert f"# s1.demo.video: {note}\n" in drafted.text
    # The call that starts a movie builds nothing on the slide.
    assert "animate" not in doc and "animate" not in _video(doc)


def test_a_movie_that_builds_on_a_click_keeps_its_build_and_gets_no_note(tmp_path):
    (tmp_path / "demo.mov").write_bytes(_CLIP)
    (tmp_path / "still.jpg").write_bytes(_still("JPEG"))
    spec = tmp_path / "v.deck.yaml"
    spec.write_text(_SPEC.replace("title: A demo", "title: A demo\nanimate: one_at_a_time"))
    drafted, (doc,) = _drafted(build_deck(spec).deck)
    assert doc["animate"] == "one_at_a_time"
    assert "not kept" not in drafted.text


def test_another_shapes_playback_is_not_this_movies(deck):
    def other(slide, movie):
        _plays_with_the_slide(slide, movie)
        for target in slide._element.iter(qn("p:cmd")):
            target.find(f".//{qn('p:spTgt')}").set("spid", "999")

    drafted, _ = _drafted(_edit(deck, other))
    assert "not kept" not in drafted.text


def test_a_movie_from_elsewhere_carries_both_notes_under_its_file(tmp_path):
    def both(slide, movie):
        _plays_with_the_slide_from_nothing(slide, movie)
        movie.crop_top = 0.2

    drafted, _ = _drafted(_edit(_inserted(tmp_path), both))
    assert f"# slide1-1.mp4: {_CROP}; {_PLAYBACK}\n" in drafted.text


def _plays_with_the_slide_from_nothing(slide, movie):
    slide._element.append(parse_xml(f"<p:timing {nsdecls('p')}/>"))
    _plays_with_the_slide(slide, movie)


def test_two_movies_and_a_picture_take_their_files_apart(tmp_path):
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    for n in range(2):
        slide.shapes.add_movie(
            io.BytesIO(_CLIP + bytes([n])),
            Inches(1),
            Inches(1 + 2 * n),
            Inches(2),
            Inches(1),
            poster_frame_image=io.BytesIO(_still()),
            mime_type="video/mp4",
        )
    slide.shapes.add_picture(io.BytesIO(_still()), Inches(5), Inches(6), Inches(2), Inches(1))
    path = tmp_path / "three.pptx"
    prs.save(str(path))
    drafted, _ = _drafted(path)
    assert {n: b for n, b in drafted.media.items() if n.endswith(".mp4")} == {
        "draft.media/slide1-1.mp4": _CLIP + b"\x00",
        "draft.media/slide1-2.mp4": _CLIP + b"\x01",
    }
    assert sorted(n for n in drafted.media if n.endswith(".png")) == [
        "draft.media/slide1-1.poster.png",
        "draft.media/slide1-2.poster.png",
        "draft.media/slide1-3.png",
    ]


def test_a_movie_with_no_room_is_named_and_its_files_still_written(tmp_path):
    """Five figures at half the grid each, so three have no room in two columns."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    for n in range(3):
        slide.shapes.add_movie(
            io.BytesIO(_CLIP),
            Inches(1),
            Inches(1 + n),
            Inches(1),
            Inches(0.5),
            poster_frame_image=io.BytesIO(_still()),
            mime_type="video/mp4",
        )
    path = tmp_path / "full.pptx"
    prs.save(str(path))
    drafted, (doc,) = _drafted(path)
    assert len(doc["place"]) == 2
    assert drafted.spilled == 1
    assert "#   a video — draft.media/slide1-3.mp4\n" in drafted.text
    assert len(drafted.media) == 6


def test_a_movie_a_long_table_leaves_no_room_for_goes_beside_the_words(tmp_path):
    def crowd(slide, movie):
        box = slide.shapes.add_textbox(Inches(1), Inches(4), Inches(3), Inches(1))
        box.text_frame.text = "What went wrong"
        rows = slide.shapes.add_table(40, 2, Inches(1), Inches(5), Inches(6), Inches(2)).table
        for r in range(40):
            rows.cell(r, 0).text = f"Row {r}"

    drafted, (doc,) = _drafted(_edit(_inserted(tmp_path), crowd))
    assert _video(doc)["at"]["cols"] == "right-half"
    assert "a video — " not in drafted.text


def test_a_moved_movie_and_one_given_new_words_are_reported_as_a_picture_is(deck):
    def change(slide, movie):
        movie.left += Inches(1)
        describe(movie, alt="Another run")

    found = read_back(_edit(deck, change)).changes
    assert [(c.kind, c.shape) for c in found] == [
        ("moved", "s1.demo.video#1"),
        ("relabelled", "s1.demo.video#1"),
    ]


def test_the_files_written_are_counted_by_kind(deck, tmp_path):
    from typer.testing import CliRunner

    from deckwright.cli import app

    result = CliRunner().invoke(app, ["extract", str(deck), "-o", str(tmp_path / "d.deck.yaml")])
    assert result.exit_code == 0, result.output
    assert f"1 picture(s) and 1 video(s) -> {tmp_path / 'd.media'}" in result.output.replace(
        "\n", ""
    )
