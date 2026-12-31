"""Every deck shipped anywhere under examples/ must parse and build — nothing else in the suite
reads them, so a broken demo deck otherwise ships with the suite green."""

import pathlib

import pytest

from deckwright.spec import parse_deck

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"
BLUE_SKY = EXAMPLES / "blue-sky" / "blue-sky.deck.yaml"
DECKS = sorted(EXAMPLES.glob("*.deck.yaml")) + sorted(EXAMPLES.glob("[!.]*/*.deck.yaml"))


def test_there_are_example_decks_to_check():
    assert DECKS, f"no *.deck.yaml under {EXAMPLES}"
    assert BLUE_SKY in DECKS


@pytest.mark.parametrize("deck", DECKS, ids=lambda p: p.name)
def test_a_shipped_example_deck_parses(deck):
    assert parse_deck(deck).slides


@pytest.mark.parametrize("deck", DECKS, ids=lambda p: p.name)
def test_a_shipped_example_deck_builds(deck, tmp_path, monkeypatch):
    """What only a build refuses — a listing wider than its plate, a body taller than its
    rect — parses clean. A `document:` slide needs a browser; without one the deck skips."""
    from deckwright.compile import build_deck
    from deckwright.errors import MissingToolError

    # An empty theme dir, so a local `base.theme.yaml` cannot stand in for the built-in.
    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path / "themes"))
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    try:
        result = build_deck(deck, out=tmp_path / "out.pptx")
    except MissingToolError as e:
        pytest.skip(str(e))
    assert result.slides == len(parse_deck(deck).slides)


def _placed_pictures(deck: pathlib.Path) -> list[tuple[int, str, str]]:
    """Each picture file a deck places: its slide, its name and all that slide's words."""
    return [
        (slide.index, str(placement.body["src"]), str([p.body for p in slide.place]))
        for slide in parse_deck(deck).slides
        for placement in slide.place
        if placement.component == "image"
    ]


def test_an_example_keeps_a_record_of_every_picture_it_ships():
    import yaml

    folder = EXAMPLES / "blue-sky"
    records = yaml.safe_load((folder / "pictures.yaml").read_text())
    shipped = {path.name for path in folder.glob("*.jpg")}
    assert len(shipped) == 3
    assert set(records) == shipped == {src for _, src, _ in _placed_pictures(BLUE_SKY)}
    for name, record in records.items():
        assert record["page"].startswith("https://") and record["author"], name
        assert record["licence"].startswith(("CC0", "Public domain")), name


def test_each_picture_shown_is_credited_by_the_page_it_came_from():
    """Slides in a row that show one picture need one credit between them."""
    from itertools import groupby

    import yaml

    records = yaml.safe_load((BLUE_SKY.parent / "pictures.yaml").read_text())
    shown = [(src, list(same)) for src, same in groupby(_placed_pictures(BLUE_SKY), lambda p: p[1])]
    assert [src for src, _ in shown] == ["cover.jpg", "moon.jpg", "cover.jpg", "close.jpg"]
    for src, slides in shown:
        where = [index for index, _, _ in slides]
        assert any(records[src]["page"] in words for _, _, words in slides), (src, where)


TOUR = EXAMPLES / "feature-tour.deck.yaml"
COMPONENTS = EXAMPLES.parent / "src/deckwright/components"


def _tour_slide(title: str) -> dict:
    import yaml

    return next(d for d in yaml.safe_load_all(TOUR.read_text()) if d.get("title") == title)


def _tiles(title: str) -> dict[str, str]:
    return {i["label"]: i["value"] for i in _tour_slide(title)["place"][0]["stats"]["items"]}


def test_the_tour_states_its_own_build(tmp_path, monkeypatch):
    """Its "This deck, checked" slide calls four literals this build's own QA run, and its
    manifest card names fields; a slide added to the tour, a chart left without `alt:` or a
    manifest key renamed makes them false."""
    import json
    import re

    from deckwright.compile import build_deck
    from deckwright.errors import MissingToolError
    from deckwright.qa.model import Severity
    from deckwright.qa.runner import run_qa

    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path / "themes"))
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    try:
        result = build_deck(TOUR, out=tmp_path / "out.pptx")
    except MissingToolError as e:
        pytest.skip(str(e))
    manifest = json.loads(result.manifest.read_text())
    shapes = [sh for s in manifest["slides"] for sh in s["shapes"]]
    findings = run_qa(result.deck, render=False).findings
    assert {k: int(v) for k, v in _tiles("This deck, checked").items()} == {
        "slides compiled": result.slides,
        "shapes recorded": len(shapes),
        "carrying text": sum(1 for sh in shapes if sh.get("text")),
        "warnings or errors": sum(1 for f in findings if f.severity is not Severity.INFO),
    }
    card = _tour_slide("Every build leaves a record")["place"][0]["split"][0]["code"]
    named = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", " ".join(card["lines"])))
    recorded = {
        *manifest,
        *(k for s in manifest["slides"] for k in s),
        *(k for sh in shapes for k in sh),
    }
    assert named - recorded == set()


def test_the_tour_counts_the_library_as_it_stands(tmp_path, monkeypatch):
    """Its tiles count the built-in theme's roles and ramp and the components shipped, and one
    chart plots the chart kinds by family; a component or a kind added leaves a number short."""
    import ast
    import re
    from collections import Counter

    from deckwright.charts.native import _CHART_TYPES
    from deckwright.theme.load import load_theme

    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path / "themes"))
    theme = load_theme("base")
    sources = [p.read_text() for p in sorted(COMPONENTS.glob("[!_]*.py"))]
    shipped = sum(len(re.findall(r'@component\("[\w-]+"', text)) for text in sources)
    reporting = sum(
        any(
            isinstance(node, ast.Call)
            and getattr(node.func, "id", "") == "BodyResult"
            and (len(node.args) > 1 or any(k.arg == "height" for k in node.keywords))
            for node in ast.walk(ast.parse(text))
        )
        for text in sources
    )
    positioned = _tiles("Nothing here is hand-positioned")
    assert {k: int(positioned[k]) for k in positioned if k != "inches hand-computed"} == {
        "semantic colour roles": len(theme.palette.roles),
        "rungs on the type ramp": len(theme.ramp),
        "components in the vocabulary": shipped,
    }
    geometry = _tiles("Geometry the components can now ask for")
    assert int(geometry["components reporting their height"]) == reporting

    weighted = _tour_slide("How this catalogue is weighted")
    chart = weighted["place"][0]["chart"]
    stems = Counter(kind.split("-")[0] for kind in _CHART_TYPES)
    families = {
        row["category"]: sum(
            stems[s] for s in row["category"].removesuffix(" family").lower().split("/")
        )
        for row in chart["data"]
    }
    assert {row["category"]: row["value"] for row in chart["data"]} == families
    assert sum(families.values()) == len(_CHART_TYPES)
    assert [int(n) for n in re.findall(r"\d+", weighted["subtitle"])] == [len(_CHART_TYPES)]
    assert sorted(int(n) for n in re.findall(r"\d+", chart["alt"])) == sorted(
        [len(_CHART_TYPES), *families.values()]
    )


TREATMENTS = EXAMPLES / "title-treatments.deck.yaml"


@pytest.fixture
def treatments(tmp_path, monkeypatch, synthetic_template):
    """The shipped title-treatment deck, compiled: parsing catches a bad field, only a build
    catches a title drawn *under* its panel. The theme is a stand-in for the brand's own."""
    from pptx import Presentation

    from deckwright.compile import build_deck

    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "t.pptx").write_bytes(synthetic_template.read_bytes())
    (tmp_path / "base.yaml").write_text(
        "name: base\ntemplate: assets/t.pptx\n"
        "bind: {page: lt1, ink: dk1, inverse: dk1, line: lt2}\n"
    )
    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path))
    result = build_deck(TREATMENTS, out=tmp_path / "out.pptx")
    return result, Presentation(str(result.deck))


def test_the_title_treatment_deck_compiles_end_to_end(treatments):
    result, _ = treatments
    assert result.slides == len(parse_deck(TREATMENTS).slides)


def test_the_title_on_a_panel_is_drawn_over_the_panel(treatments):
    _, prs = treatments
    title_text = "Reversed out of a panel"
    slide = next(
        s
        for s in prs.slides
        if title_text in "\n".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame)
    )
    order = [sh.text_frame.text if sh.has_text_frame else "" for sh in slide.shapes]
    # The panel carries no text of its own, so it is the empty entry.
    assert order.index("") < order.index(title_text)


@pytest.mark.kept_spec
@pytest.mark.parametrize("deck", DECKS, ids=lambda p: p.name)
def test_a_shipped_example_reads_back_as_a_transcript(deck, tmp_path, monkeypatch):
    """The kept spec stands beside each build, and how it writes a cell reaches no row."""
    from deckwright.compile import build_deck
    from deckwright.errors import MissingToolError
    from deckwright.spec.extract import harvest, render_markdown

    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path / "themes"))
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    try:
        built = build_deck(deck, out=tmp_path / "out.pptx").deck
    except MissingToolError as e:
        pytest.skip(str(e))

    def rows() -> list[str]:
        lines = render_markdown(harvest(built), title="t").splitlines()
        return [line for line in lines if line.startswith("|")]

    in_place = rows()
    assert not [line for line in in_place if "{'" in line]
    if deck.name == "tables.deck.yaml":
        monkeypatch.setattr("deckwright.spec._manifest.kept_placements", lambda *a, **k: {})
        assert in_place == rows() != []
