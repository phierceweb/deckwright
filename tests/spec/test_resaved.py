"""A deck LibreOffice saved: it renames every title placeholder, which is the build's chrome, and
empties the name of every movie."""

from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.spec import resaved
from deckwright.spec.draft import render_spec
from deckwright.spec.extract import harvest
from deckwright.utils.a11y import described
from deckwright.utils.clip import clip_hash
from deckwright.utils.deck import delete_slide

_PANEL = {"at": {"box": {"x": "50%", "y": "50%", "w": "20%", "h": "20%"}}, "panel": {}}
_STACK = {"kicker": "Where it went", "title": "Costs fell", "subtitle": "Two years on"}
_OWN = {"title": {"at": {"box": {"x": "10%", "y": "30%", "w": "60%", "h": "30%"}}}}


def _build(tmp_path, theme_file, *slides, deck=None):
    spec = tmp_path / "x.deck.yaml"
    spec.write_text(yaml.safe_dump_all([{"theme": str(theme_file), **(deck or {})}, *slides]))
    return build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck


def _resave(deck, edit=lambda prs: None):
    """What LibreOffice's save does to the names, after ``edit``."""
    prs = Presentation(str(deck))
    edit(prs)
    for slide in prs.slides:
        for mark in slide._element.iter(qn("p:ph")):
            if mark.get("type") == "title":
                mark.getparent().getparent()[0].set("name", "PlaceHolder 1")
        for movie in _movies(slide):
            movie.nvPicPr.cNvPr.set("name", "")
    prs.save(str(deck))
    return deck


def _movies(slide):
    """The slide's movies, bottom of the stack up."""
    return [pic for pic in slide._element.iter(qn("p:pic")) if [*pic.iter(qn("a:videoFile"))]]


def _alone(tmp_path, deck):
    there = tmp_path / "alone"
    there.mkdir()
    return shutil.copy(deck, there / "y.pptx")


def _type_a_title(slide, *lines):
    """A title placeholder filled in by hand, its lines in falling sizes."""
    box = slide.shapes.add_textbox(0, 0, Inches(4), Inches(1))
    box.text_frame.text = "\n".join(lines)
    for size, paragraph in zip((40, 20, 10), box.text_frame.paragraphs, strict=False):
        paragraph.runs[0].font.size = Pt(size)
    box.name = "Title 1"
    box._element.nvSpPr.nvPr.insert(0, parse_xml(f'<p:ph {nsdecls("p")} type="title"/>'))


def _chrome(slide):
    return slide.kicker, slide.title, slide.subtitle


def _found(deck):
    return [(c.kind, c.slide, c.shape) for c in read_back(deck).changes]


_WORDS = ("Where it went", "Costs fell", "Two years on")


@pytest.mark.parametrize("body", [[_PANEL], []], ids=["beside-a-shape", "chrome-only"])
@pytest.mark.parametrize("style", [{}, {"chrome": _OWN}], ids=["stacked", "own-frame"])
def test_a_resaved_slide_reads_as_the_build_wrote_it(tmp_path, theme_file, body, style):
    slide = {**_STACK, **style, "place": body}
    deck = _build(tmp_path, theme_file, slide)
    assert _found(deck) == []
    _resave(deck)

    assert _found(deck) == []
    assert _chrome(harvest(deck)[0]) == _WORDS
    (alone,) = harvest(_alone(tmp_path, deck))
    assert _chrome(alone) == _WORDS
    assert [f.field for f in alone.frames] == (["title"] if style else [])


def test_ink_drawn_on_a_slide_stops_neither_reading(tmp_path, theme_file):
    """`p:contentPart` is a shape tag python-pptx lists and cannot build a shape from."""
    deck = _build(tmp_path, theme_file, {**_STACK, "place": [_PANEL]})

    def ink(prs):
        tree = prs.slides[0].shapes._spTree
        tree.insert(2, parse_xml(f'<p:contentPart {nsdecls("p", "r")} r:id="rId9"/>'))

    _resave(deck, ink)
    assert _found(deck) == []
    assert _chrome(harvest(deck)[0]) == _WORDS


def test_a_moved_slide_holding_only_its_chrome_is_known_by_its_words(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "One"}, _STACK, {"title": "Three"})

    def first_goes_last(prs):
        slides = prs.slides._sldIdLst
        slides.append(slides[0])

    assert _found(_resave(deck, first_goes_last)) == [("slide-moved", 1, "slide 1")]


def test_slides_titled_alike_are_each_taken_where_they_sit(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, *[{"title": "Same"}] * 3)

    assert _found(_resave(deck)) == []


def test_words_never_take_a_slide_the_shapes_of_another_are_numbered_for(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "Same", "place": [_PANEL]}, {"title": "Same"})

    def swap(prs):
        slides = prs.slides._sldIdLst
        slides.append(slides[0])

    assert [kind for kind, *_ in _found(_resave(deck, swap))] == ["slide-moved"]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ({"place": [_PANEL]}, {}),
        ({}, {"transition": "morph", "place": [{**_PANEL, "morph": "m"}]}),
        ({"notes": "Say this."}, {}),
    ],
    ids=["its-other-shapes", "its-morph-shapes", "its-notes"],
)
def test_of_two_slides_titled_alike_the_rest_of_the_slide_says_which(
    tmp_path, theme_file, first, second
):
    deck = _build(tmp_path, theme_file, {"title": "Same", **first}, {"title": "Same", **second})

    assert _found(_resave(deck, lambda prs: delete_slide(prs, 0))) == [("slide-gone", 1, "slide 1")]


def test_a_title_typed_on_a_slide_built_without_one_is_added(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"kicker": "Only", "place": [_PANEL]})

    _resave(deck, lambda prs: _type_a_title(prs.slides[0], "Mine"))
    assert _found(deck) == [("added", 1, "PlaceHolder 1")]


def test_a_title_retyped_or_emptied_by_hand_is_reported_as_that(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, *[{"title": "Costs fell", "place": [_PANEL]}] * 2)

    def edit(prs):
        prs.slides[0].shapes.title.text_frame.paragraphs[0].runs[0].text = "Costs rose"
        prs.slides[1].shapes.title.text_frame.paragraphs[0].runs[0].text = ""

    assert _found(_resave(deck, edit)) == [
        ("retyped", 1, "s1.chrome.title"),
        ("retyped", 2, "s2.chrome.title"),
    ]


def test_a_slide_added_by_hand_keeps_its_own_title(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, _STACK)

    def add(prs):
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        _type_a_title(slide, "Mine", "and mine")

    _resave(deck, add)
    assert _found(deck) == [("slide-added", 2, "slide 2")]
    assert _chrome(harvest(deck)[1]) == (None, "Mine and mine", None)


def test_a_title_typed_beside_the_one_the_build_drew_takes_no_name(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "Costs fell", "place": [_PANEL]})

    def unmark_and_type(prs):
        mark = prs.slides[0].shapes.title._element.nvSpPr.nvPr
        mark.remove(mark[0])
        _type_a_title(prs.slides[0], "Mine")

    _resave(deck, unmark_and_type)
    assert ("added", 1, "PlaceHolder 1") in _found(deck)


@pytest.mark.parametrize("identifier", ["", "someone-elses:1"])
def test_a_file_with_no_build_id_is_read_as_it_is(tmp_path, theme_file, identifier):
    deck = _build(tmp_path, theme_file, _STACK)

    def unsign(prs):
        prs.core_properties.identifier = identifier

    (slide,) = harvest(_alone(tmp_path, _resave(deck, unsign)))
    assert _chrome(slide) == (None, " ".join(_WORDS), None)


@pytest.mark.parametrize("like_the_build", ["insets", "autofit", "autofit and two insets"])
def test_a_frame_only_half_like_the_builds_is_not_taken_for_one(
    tmp_path, theme_file, like_the_build
):
    deck = _build(tmp_path, theme_file, _STACK)

    def add(prs):
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        _type_a_title(slide, "Mine", "and mine")
        body = slide.shapes.title.text_frame._txBody.bodyPr
        assert body.find(qn("a:spAutoFit")) is not None
        if like_the_build == "autofit and two insets":
            body.set("lIns", "0")
            body.set("rIns", "0")
        if like_the_build == "insets":
            body.remove(body.find(qn("a:spAutoFit")))
            for inset in ("lIns", "tIns", "rIns", "bIns"):
                body.set(inset, "0")

    assert _chrome(harvest(_resave(deck, add))[1]) == (None, "Mine and mine", None)


def test_a_placeholder_ahead_of_the_title_is_passed_over(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {**_STACK, "place": [_PANEL]})

    def precede(prs):
        title = prs.slides[0].shapes.title._element
        body = copy.deepcopy(title)
        body.nvSpPr.nvPr[0].set("type", "body")
        body.nvSpPr.cNvPr.set("name", "PlaceHolder 2")
        title.addprevious(body)

    _resave(deck, precede)
    assert _found(deck) == [("added", 1, "PlaceHolder 2")]


def test_a_title_libreoffice_did_not_rename_keeps_its_name(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "Costs fell"})
    prs = Presentation(str(deck))
    _type_a_title(prs.slides.add_slide(prs.slide_layouts[0]), "Mine", "and mine")
    prs.save(str(deck))

    assert _chrome(harvest(_alone(tmp_path, deck))[1]) == (None, "Mine and mine", None)


def test_a_title_in_paragraphs_of_one_size_is_one_title(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "Costs fell"})

    def split(prs):
        paragraph = prs.slides[0].shapes.title.text_frame.paragraphs[0]._p
        paragraph.addnext(copy.deepcopy(paragraph))

    (slide,) = harvest(_alone(tmp_path, _resave(deck, split)))
    assert _chrome(slide) == (None, "Costs fell Costs fell", None)


@pytest.mark.parametrize(("source", "target"), [(0, 1), (1, 0)], ids=["earlier", "later"])
def test_a_shape_pasted_from_another_slide_is_all_that_is_added(
    tmp_path, theme_file, source, target
):
    slides = [{**_STACK, "place": [_PANEL]}, {**_STACK, "title": "Costs rose", "place": [_PANEL]}]
    deck = _build(tmp_path, theme_file, *slides)

    def paste(prs):
        shape = next(s for s in prs.slides[source].shapes if ".panel" in s.name)
        prs.slides[target].shapes._spTree.append(copy.deepcopy(shape._element))

    _resave(deck, paste)
    assert _found(deck) == [("added", target + 1, f"s{source + 1}.p1.panel#1")]
    assert _chrome(harvest(deck)[target]) == tuple(slides[target][k] for k in _STACK)


def _retype(prs, slide: int, words: str) -> None:
    prs.slides[slide].shapes.title.text_frame.paragraphs[0].runs[0].text = words


def _swap(prs):
    _retype(prs, 0, "Two")
    _retype(prs, 1, "One")


@pytest.mark.parametrize(
    ("edit", "retyped"),
    [(lambda prs: _retype(prs, 1, "One"), [2]), (_swap, [1, 2])],
    ids=["as-another", "swapped"],
)
def test_a_slide_retitled_as_another_is_still_its_own(tmp_path, theme_file, edit, retyped):
    sections = {"sections": ["A", "B"]}
    slides = [
        {"title": "One", "section": "A", "place": [_PANEL]},
        {"title": "Two", "section": "B", "place": [_PANEL]},
    ]
    spec = tmp_path / "x.deck.yaml"
    spec.write_text(yaml.safe_dump_all([{"theme": str(theme_file), **sections}, *slides]))
    deck = _resave(build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck, edit)

    assert _found(deck) == [("retyped", n, f"s{n}.chrome.title") for n in retyped]
    assert [slide.section for slide in harvest(deck)] == ["A", "B"]


@pytest.mark.parametrize("gone", [0, 1, 2])
def test_slides_sharing_a_morph_shape_are_told_apart_by_their_titles(tmp_path, theme_file, gone):
    still = {"transition": "morph", "place": [{**_PANEL, "morph": "m"}]}
    deck = _build(tmp_path, theme_file, *[{"title": t, **still} for t in ("Ask", "Tell", "Act")])

    assert _found(_resave(deck, lambda prs: delete_slide(prs, gone))) == [
        ("slide-gone", gone + 1, f"slide {gone + 1}")
    ]


def test_a_slides_own_number_outranks_a_morph_shape_it_lost(tmp_path, theme_file):
    beside = {"at": {"box": {"x": "10%", "y": "50%", "w": "20%", "h": "20%"}}, "panel": {}}
    both = {"transition": "morph", "place": [{**_PANEL, "morph": "m"}, beside]}
    deck = _build(tmp_path, theme_file, {"title": "Agenda"}, {"title": "Agenda", **both})

    def cut(prs):
        shape = next(s for s in prs.slides[1].shapes if s.name.startswith("m."))
        shape._element.getparent().remove(shape._element)

    assert _found(_resave(deck, cut)) == [("gone", 2, "m.m.panel#1")]


@pytest.mark.parametrize("body", [[_PANEL], []], ids=["beside-a-shape", "chrome-only"])
def test_a_title_fitted_another_way_is_still_the_builds(tmp_path, theme_file, body):
    deck = _build(tmp_path, theme_file, {**_STACK, "place": body})

    def refit(prs):
        properties = prs.slides[0].shapes.title._element.txBody.bodyPr
        properties.remove(properties.find(qn("a:spAutoFit")))
        properties.set("lIns", "91440")

    _resave(deck, refit)
    assert _found(deck) == []
    assert _chrome(harvest(deck)[0]) == _WORDS


def test_a_title_named_by_hand_is_left_beside_a_placeholder_libreoffice_named(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, _STACK)
    prs = Presentation(str(deck))
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    _type_a_title(slide, *_WORDS)
    slide.shapes.add_textbox(0, 0, Inches(1), Inches(1)).name = "PlaceHolder 2"
    delete_slide(prs, 0)
    prs.save(str(deck))

    (slide,) = harvest(deck)
    assert _chrome(slide) == (None, " ".join(_WORDS), None)


@pytest.mark.parametrize("bared", [0, 1])
def test_a_slide_left_with_only_its_title_is_not_one_still_in_the_deck(tmp_path, theme_file, bared):
    deck = _build(tmp_path, theme_file, *[{"title": "Agenda", "place": [_PANEL]}] * 2)

    def cut(prs):
        shape = next(s for s in prs.slides[bared].shapes if ".panel" in s.name)
        shape._element.getparent().remove(shape._element)

    assert _found(_resave(deck, cut)) == [("gone", bared + 1, f"s{bared + 1}.p1.panel#1")]


def _sectioned(tmp_path, theme_file, *slides):
    """A deck whose every slide is in a section of its own, ``S1`` on."""
    head = {"theme": str(theme_file), "sections": [f"S{n}" for n in range(1, len(slides) + 1)]}
    sections = [{**slide, "section": f"S{n}"} for n, slide in enumerate(slides, start=1)]
    spec = tmp_path / "x.deck.yaml"
    spec.write_text(yaml.safe_dump_all([head, *sections]))
    return build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck


@pytest.mark.parametrize("lines", [["Mine"], ["Mine", "and mine"]], ids=["one-line", "two"])
def test_a_slide_given_a_title_keeps_its_section(tmp_path, theme_file, lines):
    deck = _sectioned(tmp_path, theme_file, {"title": "One"}, {"place": [_PANEL]})

    (_, slide) = harvest(_resave(deck, lambda prs: _type_a_title(prs.slides[1], *lines)))
    assert (slide.section, _chrome(slide)) == ("S2", (None, " ".join(lines), None))


def test_a_slide_given_another_slides_title_keeps_its_section(tmp_path, theme_file):
    deck = _sectioned(tmp_path, theme_file, {"title": "One"}, {"place": [_PANEL]})

    def copy_title(prs):
        title = prs.slides[0].shapes.title._element
        prs.slides[1].shapes._spTree.append(copy.deepcopy(title))

    assert [s.section for s in harvest(_resave(deck, copy_title))] == ["S1", "S2"]


def test_a_title_two_slides_could_claim_is_given_to_neither(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, *[{"title": "Same", "place": [_PANEL]}] * 2)

    def paste(prs):
        shape = next(s for s in prs.slides[0].shapes if ".panel" in s.name)
        prs.slides[1].shapes._spTree.append(copy.deepcopy(shape._element))

    assert ("added", 2, "PlaceHolder 1") in _found(_resave(deck, paste))


@pytest.mark.parametrize(("source", "target"), [(0, 1), (1, 0)], ids=["earlier", "later"])
def test_a_shape_pasted_behind_a_slide_takes_no_title_with_it(tmp_path, theme_file, source, target):
    slides = [{**_STACK, "place": [_PANEL]}, {"title": "Costs rose", "place": [_PANEL]}]
    deck = _build(tmp_path, theme_file, *slides)

    def paste(prs):
        shape = next(s for s in prs.slides[source].shapes if ".panel" in s.name)
        prs.slides[target].shapes._spTree.insert(2, copy.deepcopy(shape._element))

    _resave(deck, paste)
    assert _found(deck) == [("added", target + 1, f"s{source + 1}.p1.panel#1")]
    assert _chrome(harvest(deck)[target]) == (_WORDS, (None, "Costs rose", None))[target]


def test_an_added_slide_titled_like_another_takes_nothing_of_it(tmp_path, theme_file):
    deck = _sectioned(tmp_path, theme_file, {"title": "One"}, {"title": "Two", "place": [_PANEL]})

    def add(prs):
        _type_a_title(prs.slides.add_slide(prs.slide_layouts[0]), "Two")
        prs.slides._sldIdLst.insert(0, prs.slides._sldIdLst[-1])

    assert _found(_resave(deck, add)) == [("slide-added", 1, "slide 1")]
    assert [slide.section for slide in harvest(deck)] == [None, "S1", "S2"]


def test_a_morph_shape_tells_its_slides_apart_by_where_it_sits(tmp_path, theme_file):
    def at(x):
        box = {"box": {"x": x, "y": "50%", "w": "20%", "h": "20%"}}
        return {
            "title": "Same",
            "transition": "morph",
            "place": [{"at": box, "morph": "m", "panel": {}}],
        }

    deck = _build(tmp_path, theme_file, at("5%"), at("40%"), at("75%"))
    assert _found(_resave(deck, lambda prs: delete_slide(prs, 0))) == [("slide-gone", 1, "slide 1")]


def test_a_morphing_slide_changed_past_knowing_takes_no_other_slides_name(tmp_path, theme_file):
    card = {"at": _PANEL["at"], "morph": "m", "card": {"heading": "H"}}
    deck = _build(
        tmp_path,
        theme_file,
        {"title": "One"},
        {"title": "Two", "transition": "morph", "place": [card]},
    )

    def change(prs):
        delete_slide(prs, 0)
        shapes = prs.slides[0].shapes
        shapes.title.text_frame.paragraphs[0].runs[0].text = "Two again"
        shapes._spTree.remove(shapes[-1]._element)

    assert ("slide-gone", 1, "slide 1") in _found(_resave(deck, change))


def test_a_title_nothing_identifies_takes_no_build_slides_section(tmp_path, theme_file):
    spec = tmp_path / "x.deck.yaml"
    slides = [{"title": "One", "section": "A"}, {"title": "Two", "section": "B"}]
    head = {"theme": str(theme_file), "sections": ["A", "B"]}
    spec.write_text(yaml.safe_dump_all([head, *slides]))
    deck = build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck

    def change(prs):
        delete_slide(prs, 0)
        _retype(prs, 0, "Two again")

    (slide,) = harvest(_resave(deck, change))
    assert (slide.title, slide.section) == ("Two again", None)


def test_a_stack_nothing_identifies_is_still_read_as_its_lines(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, _STACK)

    def retype(prs):
        prs.slides[0].shapes.title.text_frame.paragraphs[1].runs[0].text = "Costs rose"

    _resave(deck, retype)
    assert _found(deck) == [("slide-added", 1, "slide 1"), ("slide-gone", 1, "slide 1")]
    assert _chrome(harvest(deck)[0]) == ("Where it went", "Costs rose", "Two years on")


def test_libreoffice_itself_changes_nothing_the_read_back_reports(tmp_path, theme_file):
    soffice = shutil.which("soffice")
    if not soffice:
        pytest.skip("soffice not on this machine")
    deck = _build(
        tmp_path, theme_file, _STACK, {**_STACK, "chrome": _OWN}, {**_STACK, "place": [_PANEL]}
    )
    out = tmp_path / "saved"
    subprocess.run(
        [soffice, f"-env:UserInstallation=file://{tmp_path}/profile", "--headless"]
        + ["--convert-to", "pptx:Impress MS PowerPoint 2007 XML", "--outdir", str(out), str(deck)],
        check=True,
        capture_output=True,
    )
    saved = out / deck.name
    names = [slide.shapes.title.name for slide in Presentation(str(saved)).slides]
    assert all(name.startswith("PlaceHolder ") for name in names)
    drift = read_back(saved, manifest=deck.with_suffix(".manifest.json"))

    assert drift.changes == ()
    assert [_chrome(slide) for slide in harvest(saved)] == [_WORDS] * 3


def test_nothing_reads_as_moved_once_libreoffice_saved_it(tmp_path, theme_file):
    """Its save fits every text box again and rewrites every frame."""
    table = {"header": ["A", "B"], "rows": [["1", "2"], ["3", "4"]]}
    chart = {
        "kind": "column",
        "data": [{"category": "a", "value": 1}, {"category": "b", "value": 2}],
    }
    words = {"paragraphs": ["Ship it on Friday, whatever the weather is doing by then"]}
    drawn = [
        {"card": {"heading": "Plan", "body": "Settle who it is for", "icon": "target"}},
        {"prose": words, "anchor": "middle"},
        {"prose": words, "anchor": "bottom", "align": "right"},
        {"table": table},
        {"chart": chart},
        {"ellipse": {"label": "One"}},
    ]
    boxes = [(x, y) for y in (28, 64) for x in (6, 34, 62)]
    place = [
        {"at": {"box": {"x": f"{x}%", "y": f"{y}%", "w": "25%", "h": "28%"}}, **entry}
        for (x, y), entry in zip(boxes, drawn, strict=True)
    ]
    deck = _build(tmp_path, theme_file, {"title": "Six of them", "place": place})
    _saved_by_libreoffice(tmp_path, deck).replace(deck)
    _, slide = render_spec(harvest(deck), title="x", theme=str(theme_file)).split("---", 1)
    assert "ellipse" in slide
    assert "moved" not in slide and "resized" not in slide


@pytest.mark.kept_spec
def test_no_line_reads_as_moved_once_libreoffice_saved_it(tmp_path, theme_file):
    """It writes a connector's flips as a turn, and turns the box of a steep curve on its side."""
    ends = [([0.1, 0.3], [0.3, 0.5]), ([0.3, 0.3], [0.1, 0.5]), ([0.4, 0.5], [0.45, 0.9])]
    ends += [(end, start) for start, end in ends] + [([0.5, 0.3], [0.7, 0.3])]
    slides = [
        {
            "title": kind,
            "place": [{"connector": {"from": a, "to": b, "kind": kind}} for a, b in ends],
        }
        for kind in ("straight", "elbow", "curved")
    ]
    deck = _build(tmp_path, theme_file, *slides)
    _saved_by_libreoffice(tmp_path, deck).replace(deck)
    draft = render_spec(harvest(deck), title="x", theme=str(theme_file))
    drafted = list(yaml.safe_load_all(draft))[1:]
    assert [
        (line["connector"]["from"], line["connector"]["to"])
        for slide in drafted
        for line in slide["place"]
    ] == [([*a], [*b]) for a, b in ends] * 3
    assert "moved" not in draft.split("---", 1)[1]


def _saved_by_libreoffice(tmp_path, deck):
    soffice = shutil.which("soffice")
    if not soffice:
        pytest.skip("soffice not on this machine")
    out = tmp_path / "saved"
    subprocess.run(
        [soffice, f"-env:UserInstallation=file://{tmp_path}/profile", "--headless"]
        + ["--convert-to", "pptx:Impress MS PowerPoint 2007 XML", "--outdir", str(out), str(deck)],
        check=True,
        capture_output=True,
    )
    return out / deck.name


def test_a_deck_of_the_small_fields_reads_back_as_built_once_libreoffice_saved_it(
    tmp_path, theme_file
):
    hidden = {"title": "A backup", "hide": True, "place": [_PANEL]}
    chart = {"kind": "column", "alt": "A chart", "caption": "Source: ONS"}
    chart["data"] = [{"category": "a", "value": 1}, {"category": "b", "value": 2}]
    table = {"header": ["A", "B"], "rows": [["1", "2"]], "caption": "Source: a survey"}
    captioned = {
        **_STACK,
        "place": [
            {"at": {"cols": "left-half"}, "chart": chart},
            {"at": {"cols": "right-half"}, "table": table},
        ],
    }
    deck = _build(tmp_path, theme_file, _STACK, hidden, captioned, deck={"numbers": True})
    saved = _saved_by_libreoffice(tmp_path, deck)
    fields = [
        (shape.name, field.get("type"))
        for slide in Presentation(str(saved)).slides
        for shape in slide.shapes
        for field in shape._element.iter(qn("a:fld"))
    ]
    assert fields == [(f"s{n}.chrome.number", "slidenum") for n in (1, 2, 3)]

    drift = read_back(saved, manifest=deck.with_suffix(".manifest.json"))
    # The save drops a chart's alt text, caption or none.
    assert [(c.kind, c.slide, c.shape) for c in drift.changes] == [
        ("relabelled", 3, "s3.p1.chart#1")
    ]
    slides = harvest(saved)
    assert [slide.hidden for slide in slides] == [False, True, False]
    (read_chart, read_table) = (item.body for item in slides[2].placed)
    assert read_chart["chart"]["caption"] == "Source: ONS"
    assert read_table["table"]["caption"] == "Source: a survey"
    assert [slide.numbered for slide in slides] == [True, True, True]
    drafted = list(yaml.safe_load_all(render_spec(slides, title="x")))
    assert drafted[0]["numbers"] is True
    assert drafted[1] == {
        "kicker": "Where it went",
        "title": "Costs fell",
        "subtitle": "Two years on",
    }


@pytest.mark.kept_spec
def test_a_line_at_a_rung_edited_after_libreoffice_saved_it_keeps_the_rung(tmp_path, theme_file):
    said = {"at": {"cols": "full", "rows": {"from": 4, "to": 9}}, "align": "center"}
    said["prose"] = {"rung": "display", "paragraphs": ["Ship it on Friday"]}
    deck = _build(tmp_path, theme_file, {"title": "One line", "place": [said]})
    prs = Presentation(str(_saved_by_libreoffice(tmp_path, deck)))
    (line,) = [s for s in prs.slides[0].shapes if s.name == "s1.p1.prose#1"]
    first, *rest = line.text_frame.paragraphs[0].runs
    first.text = "Ship it on Monday"
    for run in rest:
        run.text = ""
    prs.save(str(deck))

    ((placed,),) = (slide.placed for slide in harvest(deck))
    assert placed.body == {"prose": {"paragraphs": ["Ship it on Monday"], "rung": "display"}}
    assert placed.align == "center"


@pytest.mark.kept_spec
def test_paragraphs_libreoffice_saved_read_as_split_only_where_somebody_split_one(
    tmp_path, theme_file
):
    """The save ends a paragraph at a line break typed inside it."""
    said = {"at": {"cols": "full", "rows": {"from": 3, "to": 9}}}
    said["prose"] = {"paragraphs": ["Ship it\non Friday", "Then rest"], "cite": "The night team"}
    deck = _build(tmp_path, theme_file, {"title": "Two lines", "place": [said]})
    prs = Presentation(str(_saved_by_libreoffice(tmp_path, deck)))
    (line,) = [s for s in prs.slides[0].shapes if s.name == "s1.p1.prose#1"]
    assert [p.text for p in line.text_frame.paragraphs][:2] == ["Ship it", "on Friday"]
    prs.save(str(deck))
    ((placed,),) = (slide.placed for slide in harvest(deck))
    assert placed.body == {"prose": said["prose"]}

    rest = line.text_frame.paragraphs[2]
    after = copy.deepcopy(rest._p)
    rest._p.addnext(after)
    rest.runs[0].text, next(after.iter(qn("a:t"))).text = "Then", "rest"
    prs.save(str(deck))
    ((placed,),) = (slide.placed for slide in harvest(deck))
    assert placed.body["prose"]["paragraphs"] == ["Ship it", "on Friday", "Then", "rest"]


@pytest.mark.kept_spec
def test_a_line_split_after_libreoffice_saved_it_is_drafted_with_room_for_both(tmp_path):
    """And one the save alone changed keeps its box: 20pt sets two rows in 0.778in."""
    place = [
        {"at": {"box": {"x": "10%", "y": y, "w": "60%", "h": "6%"}}, "prose": {"rung": "lead"}}
        for y in ("30%", "60%")
    ]
    place[0]["prose"]["paragraphs"] = ["Ship it on Friday"]
    place[1]["prose"]["paragraphs"] = ["Then rest"]
    deck = _build(tmp_path, "base", {"title": "Two lines", "place": place})
    prs = Presentation(str(_saved_by_libreoffice(tmp_path, deck)))
    (line,) = [s for s in prs.slides[0].shapes if s.name == "s1.p1.prose#1"]
    before = line.text_frame.paragraphs[0]
    after = copy.deepcopy(before._p)
    before._p.addnext(after)
    before.runs[0].text, next(after.iter(qn("a:t"))).text = "Ship it", "on Friday"
    prs.save(str(deck))

    drafted = render_spec(harvest(deck), title="x")
    split, rest = yaml.safe_load(drafted.split("---", 1)[1])["place"]
    assert split["prose"] == {"paragraphs": ["Ship it", "on Friday"], "rung": "lead"}
    assert float(split["at"]["box"]["h"].rstrip("%")) == pytest.approx(10.373, abs=0.02)
    assert float(rest["at"]["box"]["h"].rstrip("%")) == pytest.approx(6, abs=0.02)
    assert [row for row in drafted.splitlines() if "deep" in row] == [
        "# s1.p1.prose: made 0.33in deeper to hold its paragraphs"
    ]
    again = tmp_path / "again.deck.yaml"
    again.write_text(drafted)
    build_deck(str(again), out=str(tmp_path / "again.pptx"))


_MARKED = {
    "kicker": "The *week*",
    "title": "Costs fell. *Ask why.*",
    "subtitle": "Two years on, at *4\\* hotels*",
    "place": [
        {
            "at": {"cols": "left-half", "rows": {"from": 0, "to": 5}},
            "bullets": {"heading": "The *cause*", "items": ["*Fuel*, first", "Then *rent*"]},
        },
        {
            "at": {"cols": "right-half", "rows": {"from": 0, "to": 5}},
            "card": {"body": "See *the [map](https://x.io/a*b*c) now*"},
        },
        {
            "at": {"cols": "left-half", "rows": {"from": 6, "to": 11}},
            "table": {"header": ["Day", "*Cost*"], "rows": [["*Sunday*", "4*"]]},
        },
        {
            "at": {"cols": "right-half", "rows": {"from": 6, "to": 11}},
            "prose": {"paragraphs": ["There has been\n*except among\nthe persons* who"]},
        },
    ],
}


def _drafted(deck):
    _, slide = render_spec(harvest(deck), title="x").split("---", 1)
    return yaml.safe_load(slide)


def _bodies(slide):
    return [{k: v for k, v in p.items() if k != "at"} for p in slide["place"]]


@pytest.mark.parametrize("saved_by", ["the build", "LibreOffice"])
def test_a_line_broken_over_a_picture_is_drafted_with_its_break_and_lettering(
    tmp_path, theme_file, saved_by
):
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    lines = [{"text": "Look up\non your way home", "rung": "display"}, "Tonight, after ten"]
    image = {"src": "night.png", "alt": "The night sky", "lettering": "display"}
    image["over"] = lines
    deck = _build(tmp_path, theme_file, {"place": [{"at": {"cols": "full"}, "image": image}]})
    if saved_by == "LibreOffice":
        shutil.copy(_saved_by_libreoffice(tmp_path, deck), deck)
    slide = _drafted(deck)
    drafted = _bodies(slide)[0]["image"]
    assert drafted["over"] == lines
    assert drafted["lettering"] == "display"


@pytest.mark.kept_spec
@pytest.mark.parametrize("read", ["alone", "beside its build", "beside it, retyped"])
@pytest.mark.parametrize("mask", ["rounded", "circle"])
def test_a_masked_picture_is_drafted_once_libreoffice_saved_it_as_a_filled_shape(
    tmp_path, theme_file, mask, read
):
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    image = {"src": "night.png", "alt": "The night sky", "mask": mask, "over": ["Look up"]}
    slide = {"place": [{"at": {"cols": "full"}, "image": image}]}
    built = _build(tmp_path, theme_file, slide)
    saved = _saved_by_libreoffice(tmp_path, built)
    if read == "alone":
        (tmp_path / "elsewhere").mkdir()
        saved = shutil.copy(saved, tmp_path / "elsewhere" / "x.pptx")
    shapes = Presentation(str(saved)).slides[0].shapes
    assert [s.name for s in shapes if s._element.tag == qn("p:pic")] == []
    if read != "alone":
        saved = shutil.copy(saved, built)
    if read == "beside it, retyped":
        prs = Presentation(str(saved))
        words = next(s for s in prs.slides[0].shapes if s.has_text_frame and s.text_frame.text)
        words.text_frame.paragraphs[0].runs[0].text = "Look down"
        prs.save(str(saved))
    ((_, blob),) = harvest(saved)[0].placed[0].media
    drafted = _drafted(saved)["place"][0]["image"]
    assert Image.open(io.BytesIO(blob)).convert("RGB").getpixel((9, 9)) == (0, 0, 0)
    assert drafted["alt"] == "The night sky"
    line = drafted["over"][0]
    said = line if isinstance(line, str) else line["text"]
    assert said == ("Look down" if read == "beside it, retyped" else "Look up")
    assert drafted.get("mask") == (mask if read == "beside its build" else None)


@pytest.mark.kept_spec
@pytest.mark.parametrize("fit", ["cover", "contain"])
def test_a_cropped_masked_picture_libreoffice_saved_is_not_cropped_again(tmp_path, theme_file, fit):
    """LibreOffice cuts the file it fills the shape with, so what it saved is all there is."""
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    image = {"src": "night.png", "alt": "The night sky", "mask": "rounded", "fit": fit}
    image |= {"crop": "3:1", "focus": [0.1, 0.5]}
    built = _build(tmp_path, theme_file, {"place": [{"at": {"cols": "left-half"}, "image": image}]})
    assert (
        _drafted(built)["place"][0]["image"].items() >= {"crop": "3:1", "mask": "rounded"}.items()
    )
    drafted = _drafted(shutil.copy(_saved_by_libreoffice(tmp_path, built), built))
    kept = drafted["place"][0]["image"]
    assert (kept["mask"], kept["fit"]) == ("rounded", fit)
    assert not {"crop", "focus"} & kept.keys()


def test_a_masked_picture_libreoffice_saved_is_not_taken_for_the_sheet_over_it(
    tmp_path, theme_file
):
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    image = {"src": "night.png", "alt": "The night sky", "mask": "rounded"}
    image |= {"scrim": {"glow": True}, "over": [{"text": "Look up", "rung": "display"}]}
    built = _build(tmp_path, theme_file, {"place": [{"at": {"cols": "full"}, "image": image}]})
    drafted = _drafted(_saved_by_libreoffice(tmp_path, built))["place"][0]["image"]
    assert drafted["scrim"] == {"glow": True}


def test_a_shape_somebody_filled_with_a_picture_is_no_picture_of_the_builds(tmp_path, theme_file):
    Image.new("RGB", (320, 180), "black").save(tmp_path / "night.png")
    image = {"src": "night.png", "alt": "The night sky", "mask": "rounded"}
    built = _build(tmp_path, theme_file, {"place": [{"at": {"cols": "full"}, "image": image}]})
    saved = _saved_by_libreoffice(tmp_path, built)
    prs = Presentation(str(saved))
    next(s for s in prs.slides[0].shapes if ".image" in s.name).name = "Rounded Rectangle 3"
    prs.save(str(saved))
    assert "place" not in (_drafted(saved) or {})


@pytest.mark.parametrize("saved_by", ["the build", "LibreOffice"])
def test_a_line_nobody_retyped_is_drafted_with_its_emphasis(tmp_path, theme_file, saved_by):
    """Read from the file, with no kept spec to supply a field."""
    deck = _build(tmp_path, theme_file, _MARKED)
    if saved_by == "LibreOffice":
        shutil.copy(_saved_by_libreoffice(tmp_path, deck), deck)
    slide = _drafted(deck)
    assert [slide[k] for k in ("kicker", "title", "subtitle")] == [
        _MARKED[k] for k in ("kicker", "title", "subtitle")
    ]
    bullets, card, table, prose = (next(iter(b.values())) for b in _bodies(slide))
    want = [next(iter(b.values())) for b in _bodies(_MARKED)]
    assert bullets["heading"] == want[0]["heading"]
    assert [line.removeprefix("•  ") for line in bullets["items"]] == want[0]["items"]
    assert card == want[1]
    assert (table["header"], table["rows"]) == (want[2]["header"], want[2]["rows"])
    if saved_by == "the build":  # LibreOffice ends a paragraph at a break typed inside it.
        assert prose["paragraphs"] == want[3]["paragraphs"]


def test_a_line_somebody_retyped_is_drafted_as_its_words_and_the_rest_keep_theirs(
    tmp_path, theme_file
):
    deck = _build(tmp_path, theme_file, _MARKED)
    prs = Presentation(str(deck))
    by_name = {shape.name: shape for shape in prs.slides[0].shapes}
    by_name["s1.chrome"].text_frame.paragraphs[1].runs[0].text = "Costs rose. "
    by_name["s1.p1.bullets#2"].text_frame.paragraphs[0].runs[1].text = "Oil"
    by_name["s1.p3.table#1"].table.cell(0, 1).text_frame.paragraphs[0].runs[0].text = "Price"
    prs.save(str(deck))
    slide = _drafted(deck)
    assert (slide["title"], slide["subtitle"]) == ("Costs rose. Ask why.", _MARKED["subtitle"])
    bullets, _, table, _ = (next(iter(b.values())) for b in _bodies(slide))
    assert [line.removeprefix("•  ") for line in bullets["items"]] == [
        "Oil, first",
        "Then *rent*",
    ]
    assert table["header"] == ["Day", "Price"]
    assert table["rows"] == [["*Sunday*", "4*"]]


def test_a_marked_line_keeps_its_emphasis_where_its_line_break_was_saved_as_a_soft_one(
    tmp_path, theme_file
):
    deck = _build(tmp_path, theme_file, _MARKED)
    prs = Presentation(str(deck))
    (quoted,) = [s for s in prs.slides[0].shapes if s.name == "s1.p4.prose#1"]
    quoted.text_frame.paragraphs[0].text = "There has been\x0bexcept among\x0bthe persons who"
    prs.save(str(deck))
    *_, prose = _bodies(_drafted(deck))
    assert prose == _bodies(_MARKED)[3]


def test_the_same_words_unmarked_in_another_shape_gain_no_emphasis(tmp_path, theme_file):
    left = {"at": {"cols": "left-half"}, "prose": {"paragraphs": ["Ask *why*"]}}
    right = {"at": {"cols": "right-half"}, "prose": {"paragraphs": ["Ask why"]}}
    slide = {"title": "Ask why", "place": [left, right]}
    drafted = _drafted(_build(tmp_path, theme_file, slide))
    assert drafted["title"] == "Ask why"
    assert [b["prose"]["paragraphs"] for b in _bodies(drafted)] == [["Ask *why*"], ["Ask why"]]


def test_two_lines_drafted_as_one_make_no_emphasis_between_them(tmp_path, theme_file):
    card = {"at": {"cols": "left-half"}, "card": {"heading": "Cause", "body": "Fuel"}}
    deck = _build(tmp_path, theme_file, {**_STACK, "place": [card]})
    prs = Presentation(str(deck))
    by_name = {shape.name: shape.text_frame for shape in prs.slides[0].shapes}
    for frame in (by_name["s1.chrome"], by_name["s1.p1.card#2"]):
        last = frame.paragraphs[-1]
        after = copy.deepcopy(last._p)
        last._p.addnext(after)
        last.runs[0].text, next(after.iter(qn("a:t"))).text = "at 4 *star", "hotels* now"
    prs.save(str(deck))
    slide = _drafted(deck)
    assert slide["subtitle"] == r"at 4 \*star hotels\* now"
    assert slide["place"][0]["card"]["body"] == r"at 4 \*star hotels\* now"


def test_a_line_of_body_copy_that_opens_with_a_marked_phrase_is_not_a_heading(tmp_path, theme_file):
    card = {"at": {"cols": "left-half"}, "card": {"body": "*Fuel* went first"}}
    deck = _build(tmp_path, theme_file, {"title": "Costs", "place": [card]})
    assert _bodies(_drafted(_alone(tmp_path, deck))) == [{"card": {"body": "Fuel went first"}}]


def test_asterisks_in_a_figures_description_are_drafted_escaped(tmp_path, theme_file):
    Image.new("RGB", (40, 20), "red").save(tmp_path / "red.png")
    shown = r"The \*map\* of 1854"
    slide = {
        "title": "Two figures",
        "place": [
            {"at": {"cols": "left-half"}, "image": {"src": "red.png", "alt": shown}},
            {"at": {"cols": "right-half"}, "icon": {"name": "train", "alt": shown}},
        ],
    }
    deck = _build(tmp_path, theme_file, slide)
    assert {described(s)[0] for s in Presentation(str(deck)).slides[0].shapes} >= {
        "The *map* of 1854"
    }
    image, icon = _bodies(_drafted(_alone(tmp_path, deck)))
    assert (image["image"]["alt"], icon["icon"]["alt"]) == (shown, shown)


def test_asterisks_somebody_typed_are_drafted_escaped_and_draw_as_they_were(tmp_path, theme_file):
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Costs *fell*"
    box = slide.shapes.add_textbox(Inches(1), Inches(3), Inches(6), Inches(1))
    box.text_frame.text = "*note* at 5* hotels"
    prs.save(str(tmp_path / "typed.pptx"))
    drafted = _drafted(tmp_path / "typed.pptx")
    assert drafted["title"] == r"Costs \*fell\*"
    assert r"\*note\* at 5* hotels" in str(_bodies(drafted)).replace("\\\\", "\\")

    again = Presentation(str(_build(tmp_path, theme_file, drafted)))
    shown = [
        p.text for s in again.slides[0].shapes if s.has_text_frame for p in s.text_frame.paragraphs
    ]
    assert "Costs *fell*" in shown
    assert any("*note* at 5* hotels" in line for line in shown)


def test_a_marked_deck_reads_back_as_built(tmp_path, theme_file):
    whole = {"at": {"cols": "full", "rows": {"from": 0, "to": 4}}}
    whole["stats"] = {"items": [{"value": "*42*", "label": "the *first*"}, {"value": "7"}]}
    deck = _build(tmp_path, theme_file, _MARKED, {"title": "*All of it*", "place": [whole]})
    assert _found(deck) == []


def test_a_marked_line_recoloured_by_hand_reads_as_restyled(tmp_path, theme_file):
    deck = _build(tmp_path, theme_file, {"title": "*All of it*"})
    prs = Presentation(str(deck))
    (run,) = prs.slides[0].shapes[0].text_frame.paragraphs[0].runs
    run.font.color.rgb = RGBColor(0xFF, 0x00, 0x00)
    prs.save(str(deck))
    assert _found(deck) == [("restyled", 1, "s1.chrome.title")]


@pytest.fixture
def clips(tmp_path):
    """Three clips and a poster beside the spec."""
    for name in "abc":
        (tmp_path / f"{name}.mp4").write_bytes(f"clip {name}".encode())
    Image.new("RGB", (320, 180), (10, 10, 20)).save(tmp_path / "still.png")


def _movie(clip="a", x="5%", **extra):
    box = {"x": x, "y": "50%", "w": "20%", "h": "20%"}
    video = {"src": f"{clip}.mp4", "poster": "still.png", "alt": f"Clip {clip}"}
    return {"at": {"box": box}, "video": video, **extra}


def _read(deck):
    """What `extract` makes of each slide's movies: the placements they were drawn by, and how
    many it found by kind alone."""
    return [
        ([p.token for p in slide.placed if p.component == "video"], len(slide.pictures))
        for slide in harvest(deck)
    ]


@pytest.mark.parametrize(
    ("slides", "placements"),
    [
        ([{"title": "A demo", "place": [_movie()]}], [["s1.p1.video"]]),
        ([{"place": [_movie()]}, {"title": "After"}], [["s1.p1.video"], []]),
        (
            [
                {"title": "One", "place": [_movie(morph="m")]},
                {"title": "Two", "transition": "morph", "place": [_movie(x="60%", morph="m")]},
            ],
            [["m.m.video"], ["m.m.video"]],
        ),
        (
            [{"title": "T", "place": [_movie("a", "70%"), _movie("b", "40%"), _movie("a")]}],
            [["s1.p1.video", "s1.p2.video", "s1.p3.video"]],
        ),
    ],
    ids=["titled", "alone", "morph", "three-two-sharing-a-clip"],
)
def test_a_resaved_movie_reads_as_the_build_wrote_it(
    tmp_path, theme_file, clips, slides, placements
):
    deck = _resave(_build(tmp_path, theme_file, *slides))

    assert _found(deck) == []
    assert _read(deck) == [(tokens, 0) for tokens in placements]


def test_one_clip_on_two_slides_with_nothing_else_named_is_added_and_gone(
    tmp_path, theme_file, clips
):
    slides = [{"place": [_movie()]}, {"place": [_movie(x="60%")]}]
    deck = _resave(_build(tmp_path, theme_file, *slides))

    assert _found(deck) == [
        *(("slide-added", n, f"slide {n}") for n in (1, 2)),
        *(("slide-gone", n, f"slide {n}") for n in (1, 2)),
    ]
    assert _read(deck) == [([], 1), ([], 1)]


def test_a_slide_of_two_clips_answers_to_the_build_slide_that_holds_both(
    tmp_path, theme_file, clips
):
    slides = [{"place": [_movie("a"), _movie("b", "40%")]}, {"place": [_movie("b")]}]
    deck = _resave(_build(tmp_path, theme_file, *slides))

    assert _read(deck) == [(["s1.p1.video", "s1.p2.video"], 0), ([], 1)]


def _held(x="60%", words="Held"):
    box = {"x": x, "y": "10%", "w": "20%", "h": "20%"}
    return {"at": {"box": box}, "card": {"heading": words}, "morph": "c"}


@pytest.mark.parametrize(
    "slides",
    [
        [{"title": "One", "place": [_movie()]}, {"place": [_movie(), _held()]}],
        [{"place": [_movie()]}, {"place": [_movie(), _held()]}],
        [{"place": [_movie(), _held("60%")]}, {"place": [_movie(), _held("35%")]}],
        [{"place": [_movie(), _held()]}, {"place": [_movie(), _held(words="Let go")]}],
        [{"place": [_movie()]}, {"place": [_movie("a", morph="m"), _held()]}],
    ],
    ids=["beside-a-titled", "one-has-the-card", "card-moved", "card-reworded", "morph-movie"],
)
def test_the_morph_shapes_beside_it_say_whose_a_movie_on_two_slides_is(
    tmp_path, theme_file, clips, slides
):
    deck = _build(tmp_path, theme_file, *slides)
    names = [[p.token for p in slide.placed if p.component == "video"] for slide in harvest(deck)]
    assert all(names)
    _resave(deck)

    assert _found(deck) == []
    assert _read(deck) == [(tokens, 0) for tokens in names]


@pytest.mark.parametrize(
    "places",
    [
        ([_movie("a")], [_movie("b")]),
        ([_movie("a"), _held("60%")], [_movie("a"), _held("35%")]),
    ],
    ids=["by-its-clip", "by-the-morph-shape-beside-it"],
)
def test_a_movie_under_a_title_somebody_retyped_is_still_known(tmp_path, theme_file, clips, places):
    slides = [{"title": t, "place": place} for t, place in zip(("One", "Two"), places, strict=True)]

    def retype(prs):
        prs.slides[0].shapes.title.text_frame.text = "Another"

    deck = _resave(_build(tmp_path, theme_file, *slides), retype)
    assert _found(deck) == [("added", 1, "PlaceHolder 1"), ("gone", 1, "s1.chrome.title")]
    assert _read(deck) == [(["s1.p1.video"], 0), (["s2.p1.video"], 0)]


def test_a_movie_on_one_slide_alone_is_known_whatever_became_of_the_morph_shape_beside_it(
    tmp_path, theme_file, clips
):
    slides = [{"place": [_movie("a"), _held()]}, {"place": [_movie("b"), _held()]}]

    def nudge(prs):
        for shape in prs.slides[0].shapes:
            if shape.name.startswith("m.c."):
                shape.left += Inches(1)

    deck = _resave(_build(tmp_path, theme_file, *slides), nudge)
    assert _read(deck) == [(["s1.p1.video"], 0), (["s2.p1.video"], 0)]


def test_two_slides_alike_in_clip_and_morph_shapes_leave_their_movies_unnamed(
    tmp_path, theme_file, clips
):
    slides = [{"place": [_movie(), _held()]}, {"place": [_movie(x="35%"), _held()]}]
    deck = _resave(_build(tmp_path, theme_file, *slides))

    assert _read(deck) == [([], 1), ([], 1)]


def _delete_one(prs):
    movie = _movies(prs.slides[0])[0]
    movie.getparent().remove(movie)


def _paste_two(prs):
    (movie,) = _movies(prs.slides[0])
    movie.getparent().extend([copy.deepcopy(movie), copy.deepcopy(movie)])


@pytest.mark.parametrize(
    ("movies", "edit", "left"),
    [([_movie(), _movie(x="60%")], _delete_one, 1), ([_movie()], _paste_two, 3)],
    ids=["one-deleted", "one-pasted-twice"],
)
def test_more_or_fewer_movies_of_a_clip_than_were_built_take_none_of_its_names(
    tmp_path, theme_file, clips, movies, edit, left
):
    deck = _resave(_build(tmp_path, theme_file, {"title": "T", "place": movies}), edit)

    gone = [("gone", 1, f"s1.p{n}.video#1") for n in range(1, len(movies) + 1)]
    assert _found(deck) == [("added", 1, "")] * left + gone
    assert _read(deck) == [([], left)]


@pytest.mark.parametrize(
    ("titles", "unnamed"),
    [
        (({"title": "One"}, {"title": "Two"}), []),
        (({}, {}), [("added", 1, ""), ("gone", 1, "s1.p1.video#1")]),
    ],
    ids=["titled", "untitled"],
)
def test_beside_a_shape_pasted_from_another_slide_the_title_says_whose_a_movie_is(
    tmp_path, theme_file, clips, titles, unnamed
):
    one, two = titles
    slides = [{**one, "place": [_movie(), _PANEL]}, {**two, "place": [_PANEL]}]

    def paste(prs):
        prs.slides[0].shapes._spTree.append(copy.deepcopy(prs.slides[1].shapes[-1]._element))

    found = _found(_resave(_build(tmp_path, theme_file, *slides), paste))
    assert sorted(found) == sorted([("added", 1, "s2.p1.panel#1"), *unnamed])


def _link(prs):
    slide = prs.slides[0]
    outside = slide.part.relate_to("file:///demo.mp4", RT.VIDEO, is_external=True)
    next(slide._element.iter(qn("a:videoFile"))).set(qn("r:link"), outside)


def _leave_only_the_poster(prs):
    slide = prs.slides[0]
    video = next(slide._element.iter(qn("a:videoFile")))
    video.getparent().remove(video)
    slide.shapes[-1].name = ""


@pytest.mark.parametrize("edit", [_link, _leave_only_the_poster], ids=["linked", "a-picture"])
def test_a_shape_with_no_name_and_no_clip_stops_neither_reading(tmp_path, theme_file, clips, edit):
    deck = _resave(_build(tmp_path, theme_file, {"title": "T", "place": [_movie()]}), edit)

    assert _found(deck) == [("added", 1, ""), ("gone", 1, "s1.p1.video#1")]
    assert harvest(deck)[0].title == "T"


def test_a_movie_beside_a_shape_numbered_for_no_slide_of_the_build_stays_unnamed(
    tmp_path, theme_file, clips
):
    def renumber(prs):
        prs.slides[0].shapes[-1].name = "s9.p1.panel#1"

    deck = _build(tmp_path, theme_file, {"place": [_movie(), _PANEL]})
    assert _read(_resave(deck, renumber)) == [([], 1)]
    assert _found(deck) == [("slide-added", 1, "slide 1"), ("slide-gone", 1, "slide 1")]


def test_a_movie_somebody_renamed_keeps_the_name_they_gave_it(tmp_path, theme_file, clips):
    deck = _build(tmp_path, theme_file, {"title": "T", "place": [_movie()]})
    prs = Presentation(str(deck))
    prs.slides[0].shapes[-1].name = "The demo"
    prs.save(str(deck))

    assert _found(deck) == [("added", 1, "The demo"), ("gone", 1, "s1.p1.video#1")]


@pytest.mark.parametrize(
    "spoil",
    [
        lambda slide: slide.update(shapes="oops"),
        lambda slide: slide["shapes"][-1].update(clip=["a"]),
        lambda slide: slide["shapes"][-1].pop("name"),
    ],
    ids=["no-records", "no-hash", "no-name"],
)
def test_a_damaged_record_of_a_movie_does_not_stop_the_draft(tmp_path, theme_file, clips, spoil):
    deck = _resave(_build(tmp_path, theme_file, {"place": [_movie()]}))
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    assert data["slides"][0]["shapes"][-1]["clip"]
    spoil(data["slides"][0])
    manifest.write_text(json.dumps(data))

    assert _read(deck) == [([], 1)]


_TITLE_ONLY = {"title": "Same words"}
_TWO_ORDERS = pytest.mark.parametrize(
    "slides",
    [
        [_TITLE_ONLY, {**_TITLE_ONLY, "place": [_movie()]}],
        [{**_TITLE_ONLY, "place": [_movie()]}, _TITLE_ONLY],
    ],
    ids=["title-first", "movie-first"],
)
_FOUR_ALIKE = [
    _TITLE_ONLY,
    {**_TITLE_ONLY, "place": [_movie()]},
    {**_TITLE_ONLY, "place": [_movie()]},
    _TITLE_ONLY,
]


@_TWO_ORDERS
def test_a_movie_slide_is_told_from_a_title_only_slide_of_the_same_words(
    tmp_path, theme_file, clips, slides
):
    deck = _resave(_build(tmp_path, theme_file, *slides))

    assert _found(deck) == []
    assert _read(deck) == [
        ([f"s{n}.p1.video"] if "place" in slide else [], 0) for n, slide in enumerate(slides, 1)
    ]


@_TWO_ORDERS
@pytest.mark.parametrize("removed", [1, 2])
def test_of_two_slides_titled_alike_the_one_deleted_is_the_one_gone(
    tmp_path, theme_file, clips, slides, removed
):
    deck = _build(tmp_path, theme_file, *slides)
    _resave(deck, lambda prs: delete_slide(prs, removed - 1))

    assert _found(deck) == [("slide-gone", removed, f"slide {removed}")]


@pytest.mark.parametrize(
    ("one", "two"), [("a", "b"), ("ab", "bc")], ids=["no-clip-shared", "one-clip-shared"]
)
@pytest.mark.parametrize("removed", [1, 2])
def test_of_two_movie_slides_titled_alike_the_one_deleted_is_the_one_gone(
    tmp_path, theme_file, clips, one, two, removed
):
    slides = [
        {
            **_TITLE_ONLY,
            "place": [_movie(clip, x) for clip, x in zip(held, ("5%", "40%"), strict=False)],
        }
        for held in (one, two)
    ]
    deck = _build(tmp_path, theme_file, *slides)
    _resave(deck, lambda prs: delete_slide(prs, removed - 1))

    assert _found(deck) == [("slide-gone", removed, f"slide {removed}")]


def test_four_slides_titled_alike_read_as_built(tmp_path, theme_file, clips):
    deck = _resave(_build(tmp_path, theme_file, *_FOUR_ALIKE))

    assert _found(deck) == []
    assert _read(deck) == [([], 0), (["s2.p1.video"], 0), (["s3.p1.video"], 0), ([], 0)]


@pytest.mark.parametrize(("removed", "twins"), [(1, {1, 4}), (2, {2, 3}), (3, {2, 3}), (4, {1, 4})])
def test_of_four_slides_titled_alike_the_one_gone_is_drawn_as_the_one_deleted(
    tmp_path, theme_file, clips, removed, twins
):
    deck = _build(tmp_path, theme_file, *_FOUR_ALIKE)
    _resave(deck, lambda prs: delete_slide(prs, removed - 1))

    found = [change for change in _found(deck) if change[0] != "slide-moved"]
    assert [kind for kind, _, _ in found] == ["slide-gone"]
    assert found[0][1] in twins


def test_a_movie_deleted_from_a_slide_titled_as_another_is_the_one_shape_gone(
    tmp_path, theme_file, clips
):
    slides = [_TITLE_ONLY, {**_TITLE_ONLY, "place": [_movie("a"), _movie("b", "40%")]}]

    def edit(prs):
        movie = _movies(prs.slides[1])[0]
        movie.getparent().remove(movie)

    deck = _resave(_build(tmp_path, theme_file, *slides), edit)
    assert _found(deck) == [("gone", 2, "s2.p1.video#1")]


def test_a_clip_is_hashed_once_where_no_other_slide_has_the_title(
    tmp_path, theme_file, clips, monkeypatch
):
    slides = [{"title": "One", "place": [_movie("a")]}, {"title": "Two", "place": [_movie("b")]}]
    deck = _resave(_build(tmp_path, theme_file, *slides))
    hashed = []
    monkeypatch.setattr(resaved, "clip_hash", lambda blob: hashed.append(blob) or clip_hash(blob))

    assert _found(deck) == []
    assert hashed == [b"clip a", b"clip b"]


def test_libreoffice_itself_leaves_slides_titled_alike_told_apart_by_their_movie(
    tmp_path, theme_file, clips
):
    slides = [_TITLE_ONLY, {**_TITLE_ONLY, "place": [_movie()]}]
    deck = _build(tmp_path, theme_file, *slides)
    shutil.copy(_saved_by_libreoffice(tmp_path, deck), deck)

    assert _found(deck) == []
    assert _read(deck) == [([], 0), (["s2.p1.video"], 0)]


def test_libreoffice_itself_leaves_every_movie_to_be_named_again(tmp_path, theme_file, clips):
    words = {"at": _PANEL["at"], "bullets": {"items": ["One", "Two"]}}
    deck = _build(
        tmp_path,
        theme_file,
        {"title": "Built", "animate": "one_at_a_time", "place": [words, _movie()]},
        {"place": [_movie("c")]},
        {"title": "Three", "place": [_movie("a", "70%"), _movie("b", "40%"), _movie("a")]},
        {"title": "Moving", "place": [_movie(morph="m")]},
        {"place": [_movie("b"), _held("60%")]},
        {"place": [_movie("b"), _held("35%")]},
    )
    saved = _saved_by_libreoffice(tmp_path, deck)
    names = [
        m.nvPicPr.cNvPr.get("name") for s in Presentation(str(saved)).slides for m in _movies(s)
    ]
    assert names == [""] * 8
    shutil.copy(saved, deck)

    assert _found(deck) == []
    assert _read(deck) == [
        (["s1.p2.video"], 0),
        (["s2.p1.video"], 0),
        (["s3.p1.video", "s3.p2.video", "s3.p3.video"], 0),
        (["m.m.video"], 0),
        (["s5.p1.video"], 0),
        (["s6.p1.video"], 0),
    ]


@pytest.mark.parametrize("own", [{}, {"at": {"cols": "full", "rows": {"from": 1, "to": 2}}}])
def test_a_plain_kicker_is_drafted_plain_once_libreoffice_saved_it(tmp_path, own):
    slide = {**_STACK, "chrome": {"kicker": {**own, "ink": "ink"}}}
    deck = _saved_by_libreoffice(tmp_path, _build(tmp_path, "base", slide, dict(_STACK)))
    plain, coloured = yaml.safe_load_all(render_spec(harvest(deck), title="x").split("---", 1)[1])
    assert plain["chrome"]["kicker"]["ink"] == "ink"
    assert "ink" not in coloured.get("chrome", {}).get("kicker", {})
