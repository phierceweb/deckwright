"""A movie read back: drafted by `extract` as the `video` it is, and compared by `diff`."""

from __future__ import annotations

import copy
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
from deckwright.conform.clip import write_clip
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


def _built(home, *, clip=_CLIP, slide="", video=""):
    """``_SPEC`` built in ``home`` over ``clip``, with fields added to its slide and its movie."""
    home.mkdir(exist_ok=True)
    (home / "demo.mov").write_bytes(clip)
    (home / "still.jpg").write_bytes(_still("JPEG"))
    spec = home / "v.deck.yaml"
    spec.write_text(
        _SPEC.replace("title: A demo\n", f"title: A demo\n{slide}").replace(
            "running}", f"running{video}}}"
        )
    )
    return build_deck(spec).deck


@pytest.fixture
def deck(tmp_path):
    return _built(tmp_path)


@pytest.fixture
def playable(tmp_path):
    """A clip that states its length, one second."""
    return write_clip(tmp_path / "one.mp4").read_bytes()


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


_AT_ONCE = '<p:stCondLst><p:cond delay="0"/></p:stCondLst>'


def _call(spid, *, cid, preset, node, cmd, dur):
    return (
        f'<p:par><p:cTn id="{cid}" presetID="{preset}" presetClass="mediacall" presetSubtype="0" '
        f'fill="hold" nodeType="{node}">{_AT_ONCE}<p:childTnLst><p:cmd type="call" cmd="{cmd}">'
        f'<p:cBhvr><p:cTn id="{cid + 1}" dur="{dur}" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/>'
        "</p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>"
    )


def _start(spid):
    """The step PowerPoint writes to start a movie as its slide arrives."""
    call = _call(spid, cid=105, preset=1, node="afterEffect", cmd="playFrom(0.0)", dur=4200)
    return (
        f'<p:par {nsdecls("p")}><p:cTn id="103" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
        '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>'
        f'<p:par><p:cTn id="104" fill="hold">{_AT_ONCE}<p:childTnLst>{call}</p:childTnLst></p:cTn>'
        "</p:par></p:childTnLst></p:cTn></p:par>"
    )


def _pause(spid):
    """The sequence PowerPoint writes for the click on a movie that pauses it."""
    listen = f'<p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cond>'
    call = _call(spid, cid=111, preset=2, node="clickEffect", cmd="togglePause", dur=1)
    return (
        f'<p:seq {nsdecls("p")} concurrent="1" nextAc="seek"><p:cTn id="108" '
        'restart="whenNotActive" fill="hold" evtFilter="cancelBubble" nodeType="interactiveSeq">'
        f'<p:stCondLst>{listen}</p:stCondLst><p:endSync evt="end" delay="0"><p:rtn val="all"/>'
        f'</p:endSync><p:childTnLst><p:par><p:cTn id="109" fill="hold">{_AT_ONCE}<p:childTnLst>'
        f'<p:par><p:cTn id="110" fill="hold">{_AT_ONCE}<p:childTnLst>{call}</p:childTnLst></p:cTn>'
        "</p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>"
        f"<p:nextCondLst>{listen}</p:nextCondLst></p:seq>"
    )


def _timed(slide, movie, *, start="", node="", pause=""):
    """The slide's timing as PowerPoint lays it out, holding this much of a movie's playback."""
    old = slide._element.find(qn("p:timing"))
    if old is not None:
        slide._element.remove(old)
    edge = (
        '<p:{0}CondLst><p:cond evt="on{1}" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond>'
        "</p:{0}CondLst>"
    )
    main = (
        '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        f"<p:childTnLst>{start}</p:childTnLst></p:cTn>"
        f"{edge.format('prev', 'Prev')}{edge.format('next', 'Next')}</p:seq>"
    )
    slide._element.append(
        parse_xml(
            f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" '
            f'restart="never" nodeType="tmRoot"><p:childTnLst>{main if start else ""}'
            f'<p:video><p:cMediaNode vol="80000"><p:cTn id="107"{node} fill="hold" display="0">'
            '<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn><p:tgtEl>'
            f'<p:spTgt spid="{movie.shape_id}"/></p:tgtEl></p:cMediaNode></p:video>{pause}'
            "</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"
        )
    )


def _plays_with_the_slide(slide, movie):
    """The timing PowerPoint writes for a movie that starts with the slide."""
    _timed(slide, movie, start=_start(movie.shape_id), pause=_pause(movie.shape_id))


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
    drafted, (doc,) = _drafted(_built(tmp_path, slide="animate: one_at_a_time\n"))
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
        _plays_with_the_slide(slide, movie)
        movie.crop_top = 0.2

    drafted, _ = _drafted(_edit(_inserted(tmp_path), both))
    assert f"# slide1-1.mp4: {_CROP}; {_PLAYBACK}\n" in drafted.text


@KEPT
def test_a_movie_built_to_start_and_loop_rebuilds_from_its_draft(tmp_path, playable, kept):
    deck = _built(tmp_path / "b", clip=playable, video=", play: auto, loop: true")
    drafted, (doc,) = _drafted(deck)
    assert _video(doc)["video"] == {
        "src": "draft.media/slide1-demo.mov",
        "poster": "draft.media/slide1-demo.poster.jpg",
        "alt": "The importer running",
        "play": "auto",
        "loop": True,
    }
    assert "not kept" not in drafted.text
    assert "animate" not in doc and "animate" not in _video(doc)
    again = _rebuilt(drafted, tmp_path / "again").deck
    assert read_back(again).changes == ()
    assert _video(_drafted(again)[1][0])["video"].keys() >= {"play", "loop"}


@KEPT
def test_a_movie_beside_a_build_keeps_its_start_and_stays_out_of_the_build(
    tmp_path, playable, kept
):
    deck = _built(
        tmp_path / "b",
        clip=playable,
        slide="animate: together\n",
        video=", play: auto}\n    animate: none\n    #",
    )
    drafted, (doc,) = _drafted(deck)
    assert doc["animate"] == "together"
    assert _video(doc)["animate"] == "none"
    assert _video(doc)["video"]["play"] == "auto"
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


@KEPT
def test_a_movie_put_back_to_its_click_by_hand_is_drafted_with_neither(tmp_path, playable, kept):
    deck = _built(tmp_path / "b", clip=playable, video=", play: auto, loop: true")
    drafted, (doc,) = _drafted(_edit(deck, _timed))
    assert _video(doc)["video"].keys() == {"src", "poster", "alt"}
    assert "not kept" not in drafted.text


@KEPT
def test_a_start_set_by_hand_is_drafted(tmp_path, playable, kept):
    deck = _edit(_built(tmp_path / "b", clip=playable), _plays_with_the_slide)
    drafted, (doc,) = _drafted(deck)
    assert _video(doc)["video"]["play"] == "auto"
    assert "loop" not in _video(doc)["video"]
    assert "not kept" not in drafted.text
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


def _waits_for_a_click(slide, movie):
    """The start PowerPoint writes for a movie played by a click in the slide's sequence."""
    _plays_with_the_slide(slide, movie)
    begins = slide._element.find(f".//{qn('p:cond')}[@evt='onBegin']")
    begins.getparent().remove(begins)
    slide._element.find(f".//{qn('p:cTn')}[@nodeType='afterEffect']").set("nodeType", "clickEffect")


def _from_a_bookmark(slide, movie):
    _plays_with_the_slide(slide, movie)
    next(slide._element.iter(qn("p:cmd"))).set("cmd", "playFrom(4.0)")


@KEPT
@pytest.mark.parametrize("change", [_waits_for_a_click, _from_a_bookmark])
def test_a_movie_played_some_other_way_is_said_to_be_left_behind(tmp_path, playable, change, kept):
    deck = _edit(_built(tmp_path / "b", clip=playable), change)
    drafted, (doc,) = _drafted(deck)
    assert "play" not in _video(doc)["video"]
    assert f"# s1.demo.video: {_PLAYBACK}\n" in drafted.text


@KEPT
def test_a_start_on_a_clip_that_states_no_length_is_left_behind(deck, tmp_path, kept):
    drafted, (doc,) = _drafted(_edit(deck, _plays_with_the_slide))
    assert "play" not in _video(doc)["video"]
    assert f"# s1.demo.video: {_PLAYBACK}\n" in drafted.text
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


@KEPT
def test_a_movie_a_click_brings_in_and_a_hand_starts_keeps_its_build(tmp_path, playable, kept):
    def start_too(slide, movie):
        main = slide._element.find(f".//{qn('p:cTn')}[@nodeType='mainSeq']/{qn('p:childTnLst')}")
        main.insert(0, parse_xml(_start(movie.shape_id)))
        main.getparent().getparent().getparent().append(parse_xml(_pause(movie.shape_id)))

    deck = _built(tmp_path / "b", clip=playable, slide="animate: one_at_a_time\n")
    drafted, (doc,) = _drafted(_edit(deck, start_too))
    assert doc["animate"] == "one_at_a_time"
    assert "animate" not in _video(doc) and "play" not in _video(doc)["video"]
    assert f"# s1.demo.video: {_PLAYBACK}\n" in drafted.text
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


def test_the_click_that_only_pauses_a_movie_gets_no_note(deck):
    drafted, (doc,) = _drafted(
        _edit(deck, lambda slide, movie: _timed(slide, movie, pause=_pause(movie.shape_id)))
    )
    assert "play" not in _video(doc)["video"]
    assert "not kept" not in drafted.text


@pytest.mark.parametrize("count,loops", [("indefinite", True), ("3000", False)])
def test_a_movie_from_elsewhere_loops_where_it_repeats_without_end(
    tmp_path, playable, count, loops
):
    def change(slide, movie):
        spid = movie.shape_id
        node = f' repeatCount="{count}"'
        _timed(slide, movie, start=_start(spid), node=node, pause=_pause(spid))

    drafted, (doc,) = _drafted(_edit(_inserted(tmp_path, blob=playable), change))
    video = _video(doc)["video"]
    assert video["play"] == "auto"
    assert video.get("loop") == (True if loops else None)
    assert "not kept" not in drafted.text
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


def test_a_movie_with_no_room_is_named_with_how_it_plays(tmp_path, playable):
    def crowd(slide, movie):
        spid = movie.shape_id
        _timed(slide, movie, start=_start(spid), node=' repeatCount="indefinite"')
        for n in range(3):
            slide.shapes.add_picture(
                io.BytesIO(_still()), Inches(1 + n), Inches(0.1), Inches(0.9), Inches(0.5)
            )
        slide.shapes._spTree.append(movie._element)

    drafted, _ = _drafted(_edit(_inserted(tmp_path, blob=playable), crowd))
    assert (
        "#   a video — draft.media/slide1-4.mp4: The importer running (play: auto, loop: true)\n"
        in drafted.text
    )


def test_another_movies_loop_and_start_are_not_this_ones(tmp_path, playable):
    def change(slide, movie):
        spid = movie.shape_id
        _timed(slide, movie, start=_start(spid), node=' repeatCount="indefinite"')
        for target in slide._element.iter(qn("p:spTgt")):
            target.set("spid", "999")

    drafted, (doc,) = _drafted(_edit(_inserted(tmp_path, blob=playable), change))
    assert _video(doc)["video"].keys() == {"src", "poster", "alt"}
    assert "not kept" not in drafted.text


def test_a_movie_that_starts_itself_stays_out_of_a_build_of_words_read_afresh(tmp_path, playable):
    """Two copies of the one placement leave it to the words walk, and the slide still builds."""

    def change(slide, movie):
        listed = next(s for s in slide.shapes if s.name.startswith("s1.p1.bullets"))
        listed._element.addnext(copy.deepcopy(listed._element))
        for name, blob in (("still.png", _still()), ("one.mp4", playable)):
            (tmp_path / name).write_bytes(blob)
        added = slide.shapes.add_movie(
            str(tmp_path / "one.mp4"),
            Inches(7),
            Inches(2),
            Inches(4),
            Inches(2),
            poster_frame_image=str(tmp_path / "still.png"),
            mime_type="video/mp4",
        )
        movie._element.getparent().remove(movie._element)
        for timing in slide._element.findall(qn("p:timing"))[1:]:
            slide._element.remove(timing)
        main = slide._element.find(f".//{qn('p:cTn')}[@nodeType='mainSeq']/{qn('p:childTnLst')}")
        main.insert(0, parse_xml(_start(added.shape_id)))

    deck = _built(
        tmp_path / "b",
        clip=playable,
        slide="animate: together\n",
        video="}\n    animate: none\n    #",
    )
    drafted, (doc,) = _drafted(_edit(deck, change))
    assert doc["animate"] == "together"
    assert _video(doc)["video"]["play"] == "auto"
    assert _video(doc)["animate"] == "none"
    assert _rebuilt(drafted, tmp_path / "again").deck.is_file()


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
    """Three movies at half the grid each, so one has no room in two columns."""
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


def _named_only(slide, movie):
    movie.name = "Harbour - 2041"
    describe(movie, alt=" Harbour - 2041 ")


def test_a_movie_described_by_its_own_name_is_drafted_with_no_alt_text(tmp_path):
    path = _edit(_inserted(tmp_path), _named_only)
    _, (doc,) = _drafted(path)
    assert _video(doc)["video"].keys() == {"src", "poster"}
    assert "*video, with no alt text*" in render_markdown(harvest(path), title="T").splitlines()


def test_a_linked_movie_described_by_its_own_name_has_no_alt_text_to_keep(tmp_path):
    def change(slide, movie):
        _named_only(slide, movie)
        _no_clip(slide, movie)

    path = _edit(_inserted(tmp_path), change)
    drafted, _ = _drafted(path)
    assert "'Harbour - 2041' — a linked movie, whose file is not in the deck" in drafted.text
    assert "alt text on" not in drafted.text
    assert "alt text on" not in render_markdown(harvest(path), title="T")


def test_a_picture_or_a_line_described_by_its_own_name_keeps_it(tmp_path):
    def change(slide, movie):
        for shape in (
            slide.shapes.add_picture(io.BytesIO(_still()), Inches(6), Inches(1), Inches(2)),
            slide.shapes.add_connector(1, 0, 0, Inches(1), Inches(1)),
        ):
            shape.name = "Our mark"
            describe(shape, alt="Our mark")

    drafted, (doc,) = _drafted(_edit(_inserted(tmp_path), change))
    assert [e["image"]["alt"] for e in doc["place"] if "image" in e] == ["Our mark"]
    assert "'Our mark': Our mark" in drafted.text


def test_a_movies_name_in_another_case_is_alt_text(tmp_path):
    def change(slide, movie):
        movie.name = "Harbour - 2041"
        describe(movie, alt="harbour - 2041")

    _, (doc,) = _drafted(_edit(_inserted(tmp_path), change))
    assert _video(doc)["video"]["alt"] == "harbour - 2041"
