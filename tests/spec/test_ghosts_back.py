"""A faint mark is drafted back as the ghost it was built as, and the draft draws it again."""

from __future__ import annotations

import itertools
import shutil

import pytest
import yaml
from pptx import Presentation
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

from deckwright.compile import build_deck
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.utils.a11y import describe

pytestmark = pytest.mark.kept_spec

ICONS = [
    {},
    {"icon": "shield"},
    {"icon": "shield", "alt": "A shield"},
    {"icon": "shield", "decorative": True},
]
GHOSTS = [
    {},
    {"ghost": "rocket"},
    {"ghost": {"name": "rocket", "opacity": 0.4}},
    {"ghost": {"name": "rocket", "opacity": 0.95}},
]
WORDS = [{"heading": "Locked"}, {"body": "Safe"}, {"heading": "Locked", "body": "Safe"}]
CARDS = [{**w, **i, **g} for i, g, w in itertools.product(ICONS, GHOSTS, WORDS)]
MARKS = [
    {"name": "rocket", "ink": "accent-2", **size, **faint}
    for size in ({}, {"size": 0.5})
    for faint in ({}, {"opacity": 0.22}, {"opacity": 0.3}, {"opacity": 0.335}, {"opacity": 0.95})
]
PLACED = [("card", c) for c in CARDS] + [("icon", m) for m in MARKS]


def _build(folder, text):
    folder.mkdir()
    spec = folder / "d.deck.yaml"
    spec.write_text(text)
    return build_deck(spec, out=str(folder / "D.pptx")).deck


def _spec(*placed):
    at = {"cols": {"from": 0, "to": 6}, "rows": {"from": 0, "to": 10}}
    slides = [{"title": f"T{n}", "place": [{"at": at, k: f}]} for n, (k, f) in enumerate(placed)]
    return yaml.safe_dump_all([{"theme": "base", "title": "D"}, *slides], sort_keys=False)


def _draft(deck):
    text = draft_spec(harvest(deck), title="D", theme="base").text
    slides = [d for d in yaml.safe_load_all(text) if isinstance(d, dict)][1:]
    return text, [slide["place"][0] for slide in slides]


def _marks(deck):
    """Each slide's glyphs: the outline drawn, and the alpha on its fill."""
    return [
        [
            (
                [(p.get("x"), p.get("y")) for p in shape._element.iter(qn("a:pt"))],
                [a.get("val") for a in shape._element.iter(qn("a:alpha"))],
            )
            for shape in slide.shapes
            if shape._element.find(".//" + qn("a:custGeom")) is not None
        ]
        for slide in Presentation(str(deck)).slides
    ]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("ghosts") / "built", _spec(*PLACED))


@pytest.fixture(params=["beside its manifest", "alone"])
def deck(built, request, tmp_path):
    return built if request.param != "alone" else shutil.copy(built, tmp_path / "D.pptx")


def test_every_mark_is_drafted_as_it_was_written(built, deck):
    text, drafted = _draft(deck)
    assert "not in the file by name" not in text
    assert len(drafted) == len(PLACED)
    for (component, wrote), entry in zip(PLACED, drafted, strict=True):
        # The file alone gives a card's icon no description, and an icon the box it fills.
        unread = (
            () if deck == built else {"card": ("alt", "decorative"), "icon": ("size",)}[component]
        )
        assert entry[component] == {k: v for k, v in wrote.items() if k not in unread}


def test_the_draft_draws_the_same_marks(built, deck, tmp_path):
    text, _ = _draft(deck)
    assert _marks(_build(tmp_path / "again", text)) == _marks(built)


def _repainted(built, tmp_path, alpha):
    """The deck, away from its manifest, with every ghost's alpha set by hand."""
    prs = Presentation(str(built))
    for slide in prs.slides:
        for found in slide.shapes._spTree.iter(qn("a:alpha")):
            found.set("val", alpha)
    prs.save(str(tmp_path / "Edited.pptx"))
    return tmp_path / "Edited.pptx"


@pytest.mark.parametrize(
    ("alpha", "opacity"),
    [("0", 0.01), ("-5", 0.01), ("100000", None), ("250000", None), ("x", None)],
)
def test_a_fill_set_by_hand_to_an_alpha_no_spec_takes_still_drafts_a_deck_that_builds(
    built, tmp_path, alpha, opacity
):
    text, drafted = _draft(_repainted(built, tmp_path, alpha))
    icon = drafted[PLACED.index(("icon", MARKS[1]))]["icon"]
    assert icon.get("opacity") == opacity
    _build(tmp_path / "again", text)


def test_a_ghost_the_file_cannot_name_is_left_out_and_named(tmp_path):
    """A plain shape draws as PowerPoint's own preset, which carries no outline to look up."""
    card = {"heading": "Locked", "icon": "shield", "ghost": "circle"}
    deck = _build(tmp_path / "built", _spec(("card", card)))
    text, (entry,) = _draft(shutil.copy(deck, tmp_path / "D.pptx"))
    assert entry["card"] == {"heading": "Locked", "icon": "shield"}
    assert "its ghost is not in the file by name, so it is left out" in text
    assert "its icon is not" not in text
    assert _draft(deck)[1][0]["card"] == card
    card = {"heading": "Locked", "icon": "square", "ghost": "circle"}
    deck = _build(tmp_path / "both", _spec(("card", card)))
    text, (entry,) = _draft(shutil.copy(deck, tmp_path / "D.pptx"))
    assert entry["card"] == {"heading": "Locked"}
    assert "its icon is not in the file by name" in text
    assert "its ghost is not in the file by name" in text


def _faded(shape, val="50000"):
    """The transparency PowerPoint's own setting writes: an alpha on the fill's colour."""
    (colour,) = shape._element.spPr.find(qn("a:solidFill"))
    for alpha in colour.findall(qn("a:alpha")):
        colour.remove(alpha)
    if val is not None:
        colour.append(parse_xml(f'<a:alpha {nsdecls("a")} val="{val}"/>'))


def _solid(shape):
    _faded(shape, None)


def _captioned(shape):
    cNvPr = shape._element._nvXxPr.cNvPr
    cNvPr.remove(cNvPr.find(qn("a:extLst")))
    describe(shape, alt="A rocket")


def _recoloured(shape):
    _, alpha = shape.fill.fore_color, shape._element.find(".//" + qn("a:alpha")).get("val")
    shape.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_2
    _faded(shape, alpha)


def _shadowed(shape):
    shape._element.spPr.append(
        parse_xml(
            f'<a:effectLst {nsdecls("a")}><a:outerShdw blurRad="50800"><a:srgbClr val="000000">'
            '<a:alpha val="40000"/></a:srgbClr></a:outerShdw></a:effectLst>'
        )
    )


def test_a_lone_ghost_the_file_cannot_name_keeps_its_opacity_beside_the_manifest(tmp_path):
    wrote = {"name": "circle", "opacity": 0.3}
    _, (entry,) = _draft(_build(tmp_path / "built", _spec(("icon", wrote))))
    assert entry["icon"] == wrote


def test_a_cards_fields_are_drafted_in_the_order_the_spec_gave_them(tmp_path):
    wrote = {"icon": "shield", "heading": "Locked", "alt": "A shield"}
    _, (entry,) = _draft(_build(tmp_path / "built", _spec(("card", wrote))))
    assert list(entry["card"].items()) == list(wrote.items())


LOCKED = {"heading": "Locked"}
ROCKET = {"name": "rocket", "ink": "accent-2"}
# What the spec said, the edit made to its first mark, and the fields drafted beside the
# manifest and from the file alone.
BY_HAND = [
    ("card", {**LOCKED, "icon": "shield"}, _faded, {"icon": "shield"}, {"icon": "shield"}),
    (
        "card",
        {**LOCKED, "icon": "shield", "alt": "A shield"},
        _faded,
        {"icon": "shield", "alt": "A shield"},
        {"icon": "shield"},
    ),
    (
        "card",
        {**LOCKED, "icon": "shield", "decorative": True},
        _faded,
        {"ghost": {"name": "shield", "opacity": 0.5}},
        {"ghost": {"name": "shield", "opacity": 0.5}},
    ),
    (
        "card",
        {**LOCKED, "ghost": "rocket"},
        _solid,
        {"icon": "rocket", "decorative": True},
        {"icon": "rocket"},
    ),
    ("card", {**LOCKED, "ghost": "rocket"}, _recoloured, {"ghost": "rocket"}, {"ghost": "rocket"}),
    ("icon", {**ROCKET, "alt": "A rocket"}, _faded, {"alt": "A rocket"}, {"alt": "A rocket"}),
    ("icon", {**ROCKET, "opacity": 0.3}, _solid, {"decorative": True}, {"decorative": True}),
    ("icon", {**ROCKET, "opacity": 0.3}, _captioned, {"alt": "A rocket"}, {"alt": "A rocket"}),
    ("icon", {**ROCKET, "decorative": True}, _shadowed, {"decorative": True}, {"decorative": True}),
]


@pytest.mark.parametrize(("component", "wrote", "edit", "beside", "alone"), BY_HAND)
def test_a_mark_changed_by_hand_is_drafted_once_as_what_the_file_shows(
    tmp_path, component, wrote, edit, beside, alone
):
    """A ghost is faint and decorative; a mark only faded by hand keeps its name and its words."""
    deck = _build(tmp_path / "built", _spec((component, wrote)))
    prs = Presentation(str(deck))
    edit(
        next(
            s for s in prs.slides[0].shapes if s._element.find(".//" + qn("a:custGeom")) is not None
        )
    )
    prs.save(str(deck))
    same = LOCKED if component == "card" else ROCKET
    text, (entry,) = _draft(deck)
    assert entry[component] == {**same, **beside}
    _build(tmp_path / "again", text)
    text, (entry,) = _draft(shutil.copy(deck, tmp_path / "D.pptx"))
    assert entry[component] == {**same, **alone}
    _build(tmp_path / "alone", text)


@pytest.mark.parametrize("said", [{"alt": "a squared"}, {"decorative": True}])
def test_an_equation_keeps_what_it_says_when_its_box_is_given_a_faint_fill(tmp_path, said):
    wrote = {"tex": "a^2", **said}
    deck = _build(tmp_path / "built", _spec(("equation", wrote)))
    prs = Presentation(str(deck))
    fill = f'<a:solidFill {nsdecls("a")}><a:srgbClr val="808080"><a:alpha val="50000"/></a:srgbClr></a:solidFill>'
    boxes = [
        spPr
        for spPr in prs.slides[0].shapes._spTree.iter(qn("p:spPr"))
        if "equation" in spPr.getparent().find(".//" + qn("p:cNvPr")).get("name")
    ]
    assert boxes
    for spPr in boxes:
        spPr.replace(spPr.find(qn("a:noFill")), parse_xml(fill))
    prs.save(str(deck))
    assert _draft(deck)[1][0]["equation"] == wrote
