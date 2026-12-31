"""`extract` reading the spec a build kept beside its deck, for what the file does not show."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import shutil
from pathlib import Path

import pytest
import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.compile.trial import Trial
from deckwright.spec import parse_deck
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.theme.load import load_theme
from deckwright.utils.a11y import describe
from deckwright.utils.provenance import find_manifest
from deckwright.utils.shapes import glow
from tests.recolour import paint, paint_words, recolour

pytestmark = [pytest.mark.kept_spec, pytest.mark.xdist_group("kept-spec-tour")]

TOUR = Path(__file__).resolve().parents[2] / "examples" / "feature-tour.deck.yaml"
# The tour's placements whose fields its file does not carry.
LOST = (
    "s3.p1.callouts",
    "s4.p1.stats",
    "s6.p1.swatches",
    "s7.p1.grid",
    "s7.p2.callouts",
    "s10.p1.code",
    "s10.p2.callouts",
    "s11.p1.code",
    "s11.p2.callouts",
    "s25.p1.callouts",
    "s26.p1.stats",
    "s27.p1.callouts",
    "s28.p1.stats",
)
# Its charts, whose every field the file carries.
CHARTS = tuple(f"s{n}.p1.chart" for n in range(13, 24))

STATED = """theme: base
title: Stated
out: out/Stated.pptx
---
title: A plate and a picture
place:
  - at: {cols: left-half, rows: {from: 0, to: 8}}
    card: {pair: accent-1, heading: Blue, body: On accent one, radius: 0.2, icon: mark.png}
  - at: {cols: right-half, rows: {from: 0, to: 8}}
    image:
      src: pale.png
      alt: A pale field
      crop: "16:9"
      focus: [0.5, 0.2]
      tone: [page, inverse]
      scrim: {opacity: 0.6}
      over: [Words on it]
"""


@pytest.fixture(scope="module")
def tour(tmp_path_factory):
    root = tmp_path_factory.mktemp("tour")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DECKWRIGHT_CACHE_DIR", str(root / "cache"))
        return build_deck(TOUR, out=root / "out" / "Tour.pptx")


@pytest.fixture
def own_tour(tour, tmp_path):
    """The tour's build directory copied, for a test that changes what lies beside the deck."""
    shutil.copytree(tour.deck.parent, tmp_path / "out")
    return tmp_path / "out" / tour.deck.name


def _drafted(deck) -> tuple[str, list[dict]]:
    text = draft_spec(harvest(deck), title="Draft", theme="base").text
    return text, [d for d in yaml.safe_load_all(text) if isinstance(d, dict)][1:]


def _from_the_file_alone(deck) -> None:
    """The draft the file alone gives: every lost placement drafted from its words, with what
    the manifest says still read."""
    text, _ = _drafted(deck)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("deckwright.spec._manifest.kept_placements", lambda *a, **k: {})
        assert text == _drafted(deck)[0]
    assert text.count("drafted as bullets") == 13
    config = next(yaml.safe_load_all(text))
    assert config["sections"] == ["Chrome", "Theme", "Spec", "QA"]


def _entry(slide: dict, component: str) -> dict:
    (entry,) = [e for e in slide.get("place", []) if component in e]
    return entry


def _shapes(deck, prefix: str) -> tuple[object, list]:
    prs = Presentation(str(deck))
    slide = int(prefix[1:].split(".")[0])
    return prs, [s for s in prs.slides[slide - 1].shapes if str(s.name).startswith(prefix)]


def test_the_tours_placements_come_back_with_the_fields_their_spec_gave_them(tour):
    text, slides = _drafted(tour.deck)
    spec = parse_deck(TOUR).slides
    for token in LOST:
        slide, _, component = token.split(".")
        index = int(slide[1:])
        (placed,) = [p for p in spec[index - 1].place if p.component == component]
        assert _entry(slides[index - 1], component)[component] == placed.body, token
    for token in CHARTS:
        index = int(token.split(".")[0][1:])
        (placed,) = [p for p in spec[index - 1].place if p.component == "chart"]
        assert _entry(slides[index - 1], "chart")["chart"]["alt"] == placed.body["alt"], token
    named = [
        token
        for line in text.splitlines()
        if line.startswith("# fields the file does not show come from the spec")
        for token in line.split(": ", 1)[1].split(", ")
    ]
    assert sorted(named) == sorted(LOST)
    assert "drafted as bullets" not in text
    assert "image" in slides[8]["place"][0]  # a document's source is a file beside the spec


def test_the_draft_rebuilds_into_the_tour_but_for_the_document_held_as_its_picture(tour, tmp_path):
    drafted = draft_spec(harvest(tour.deck), title="Draft", theme="base")
    for name, blob in drafted.media.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(blob)
    spec = tmp_path / "draft.deck.yaml"
    spec.write_text(drafted.text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    drift = read_back(build_deck(spec).deck, manifest=tour.manifest)
    assert {c.shape for c in drift.changes} == {"s9.p1.document#1", "s9.p1.image#1"}


def test_a_placement_with_a_word_changed_by_hand_is_drafted_from_the_file_alone(tour):
    prs, shapes = _shapes(tour.deck, "s4.p1.stats#")
    run = next(
        r for s in shapes if s.has_text_frame for p in s.text_frame.paragraphs for r in p.runs
    )
    run.text = f"{run.text} edited"
    edited = tour.deck.with_name("Word changed.pptx")
    prs.save(str(edited))

    text, slides = _drafted(edited)
    assert any("edited" in item for item in _entry(slides[3], "bullets")["bullets"]["items"])
    assert "# s4.p1.stats: drafted as bullets" in text
    assert "stats" in _entry(slides[25], "stats")


def test_a_placement_missing_a_shape_its_build_drew_is_drafted_from_the_file_alone(tour):
    prs, shapes = _shapes(tour.deck, "s3.p1.callouts#")
    gone = shapes[-1]._element
    gone.getparent().remove(gone)
    edited = tour.deck.with_name("Shape deleted.pptx")
    prs.save(str(edited))

    text, slides = _drafted(edited)
    assert "# s3.p1.callouts: drafted as bullets" in text
    assert "callouts" in _entry(slides[24], "callouts")


def test_a_placement_holding_a_shape_its_build_never_drew_is_drafted_from_the_file_alone(tour):
    """A wordless shape added under the placement's name: its words still match the build's."""
    from pptx.enum.shapes import MSO_SHAPE

    prs, _ = _shapes(tour.deck, "s4.p1.stats#")
    added = prs.slides[3].shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(1), Inches(1))
    added.name = "s4.p1.stats#9"
    edited = tour.deck.with_name("Shape added.pptx")
    prs.save(str(edited))

    text, _ = _drafted(edited)
    assert "# s4.p1.stats: drafted as bullets" in text


def test_a_deck_carrying_another_build_id_is_read_from_the_file_alone(own_tour):
    prs = Presentation(str(own_tour))
    prs.core_properties.identifier = "deckwright:0000000000000000"
    prs.save(str(own_tour))
    _from_the_file_alone(own_tour)


def test_a_spoiled_manifest_drafts_as_though_there_were_none(own_tour, spoil_manifest):
    manifest = own_tour.with_suffix(".manifest.json")
    spoil_manifest(manifest)
    spoiled, _ = _drafted(own_tour)
    manifest.unlink()
    assert spoiled == _drafted(own_tour)[0]


# The spoiled fields that send `from_manifest` to the file alone; it reads past the rest.
_EXTRACT_COMPUTES_WITH = {"canvas-a-string", "canvas-width-a-string", "placement-box-a-number"}


def test_a_manifest_field_of_the_wrong_type_does_not_stop_the_draft(own_tour, spoil_values):
    manifest = own_tour.with_suffix(".manifest.json")
    whole, _ = _drafted(own_tour)
    spoil_values(manifest)
    spoiled, _ = _drafted(own_tour)
    manifest.unlink()
    alone, _ = _drafted(own_tour)
    assert whole != alone
    assert spoiled == (alone if spoil_values.case in _EXTRACT_COMPUTES_WITH else whole)


@pytest.mark.parametrize("width", [0, float("nan"), float("inf")], ids=["zero", "nan", "inf"])
def test_a_manifest_with_no_canvas_width_drafts_as_though_there_were_none(own_tour, width):
    manifest = own_tour.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    data["canvas"]["w"] = width
    manifest.write_text(json.dumps(data))
    spoiled, _ = _drafted(own_tour)
    manifest.unlink()
    assert spoiled == _drafted(own_tour)[0]


def _drafted_with(deck, spoil):
    """The draft of ``deck`` with its manifest rewritten, and the manifest put back after."""
    manifest = deck.with_suffix(".manifest.json")
    kept = manifest.read_text()
    data = json.loads(kept)
    spoil(data)
    manifest.write_text(json.dumps(data))
    text, _ = _drafted(deck)
    manifest.write_text(kept)
    return text


@pytest.mark.parametrize(
    "spoil",
    [
        lambda data: data["canvas"].update(w=10**400),
        lambda data: data["slides"][3]["placements"][0]["box"].update(x=10**400),
    ],
    ids=["canvas", "placement"],
)
def test_a_manifest_number_no_float_holds_drafts_as_though_there_were_none(own_tour, spoil):
    spoiled = _drafted_with(own_tour, spoil)
    own_tour.with_suffix(".manifest.json").unlink()
    assert spoiled == _drafted(own_tour)[0]


def test_a_shapes_number_no_float_holds_drafts_as_a_shape_with_no_box(own_tour):
    def record(data):
        return data["slides"][3]["shapes"][0]

    huge = _drafted_with(own_tour, lambda data: record(data)["box"].update(x=10**400))
    assert huge == _drafted_with(own_tour, lambda data: record(data).pop("box"))


def test_a_manifest_saved_with_a_byte_order_mark_is_read(own_tour):
    manifest = own_tour.with_suffix(".manifest.json")
    text, _ = _drafted(own_tour)
    manifest.write_bytes(b"\xef\xbb\xbf" + manifest.read_bytes())
    assert _drafted(own_tour)[0] == text


def test_a_copy_is_matched_past_a_directory_named_as_a_manifest(own_tour):
    copy = own_tour.with_name("Sent.pptx")
    shutil.copy(own_tour, copy)
    (own_tour.parent / "A.manifest.json").mkdir()
    identifier = str(Presentation(str(copy)).core_properties.identifier)
    assert find_manifest(copy, identifier) == own_tour.with_suffix(".manifest.json")


def test_a_copy_is_matched_past_a_manifest_holding_a_list(own_tour):
    copy = own_tour.with_name("Sent.pptx")
    shutil.copy(own_tour, copy)
    (own_tour.parent / "A.manifest.json").write_text("[1]")
    identifier = str(Presentation(str(copy)).core_properties.identifier)
    assert find_manifest(copy, identifier) == own_tour.with_suffix(".manifest.json")


def test_a_deck_whose_kept_spec_is_gone_is_read_from_the_file_alone(own_tour):
    (own_tour.parent / ".build" / f"{own_tour.stem}.deck.yaml").unlink()
    _from_the_file_alone(own_tour)


def test_a_kept_spec_that_is_not_a_file_is_never_read(own_tour):
    """A pipe would hold `extract` until something wrote to it; this one is fed the spec."""
    import os
    import threading

    kept = own_tour.parent / ".build" / f"{own_tour.stem}.deck.yaml"
    raw = kept.read_bytes()
    kept.unlink()
    os.mkfifo(kept)

    def feed() -> None:
        with open(kept, "wb") as pipe:
            pipe.write(raw)

    threading.Thread(target=feed, daemon=True).start()
    _from_the_file_alone(own_tour)


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a directory it may not list")
def test_a_kept_spec_that_cannot_be_read_is_ignored(own_tour):
    build = own_tour.parent / ".build"
    build.chmod(0)
    try:
        _from_the_file_alone(own_tour)
    finally:
        build.chmod(0o755)


def test_a_kept_spec_larger_than_any_build_keeps_is_ignored(own_tour, monkeypatch):
    monkeypatch.setattr("deckwright.spec._snapshot._LARGEST", 10)
    _from_the_file_alone(own_tour)


def test_a_records_lines_are_not_read_for_its_words(own_tour):
    """`text` holds every record's words; `lines` only splits them."""
    before, _ = _drafted(own_tour)
    manifest = own_tour.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    (record,) = [r for r in data["slides"][3]["shapes"] if r["name"] == "s4.p1.stats#1"]
    record["lines"] = [1, 2]
    manifest.write_text(json.dumps(data))
    assert _drafted(own_tour)[0] == before


def test_a_kept_spec_edited_since_the_build_is_ignored(own_tour):
    kept = own_tour.parent / ".build" / f"{own_tour.stem}.deck.yaml"
    kept.write_text(kept.read_text() + "# edited\n")
    _from_the_file_alone(own_tour)


@pytest.mark.parametrize("cut", [1, 0], ids=["cut-short", "missing"])
def test_a_spec_hash_not_the_builds_matches_no_kept_spec(own_tour, cut):
    manifest = own_tour.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    data["spec_hash"] = data["spec_hash"][:cut]
    manifest.write_text(json.dumps(data))
    _from_the_file_alone(own_tour)


def test_extract_writes_the_kept_specs_fields_wherever_the_draft_goes(tour, tmp_path):
    from typer.testing import CliRunner

    from deckwright.cli import app

    draft = tmp_path / "draft.deck.yaml"
    result = CliRunner().invoke(app, ["extract", str(tour.deck), "-o", str(draft)])
    assert result.exit_code == 0, result.output
    assert _entry(list(yaml.safe_load_all(draft.read_text()))[4], "stats")["stats"]["items"]


@pytest.mark.parametrize(
    "spec",
    [
        "theme: base\n---\nplace: 3\n",
        "theme: base\ntitle: [unclosed\n",
        "theme: base\ntitle: " + "[" * 5000 + "]" * 5000 + "\n",
    ],
    ids=["spec", "yaml", "nested-past-the-stack"],
)
def test_a_kept_spec_that_no_longer_parses_is_ignored(own_tour, spec):
    """An older deckwright's spec can stop parsing under a newer one; the draft still comes."""
    kept = own_tour.parent / ".build" / f"{own_tour.stem}.deck.yaml"
    kept.write_text(spec)
    manifest = own_tour.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    data["spec_hash"] = hashlib.sha256(kept.read_bytes()).hexdigest()[: len(data["spec_hash"])]
    manifest.write_text(json.dumps(data))
    _from_the_file_alone(own_tour)


@pytest.mark.parametrize(
    "spoil",
    [
        lambda slide: slide.update(shapes="oops"),
        lambda slide: slide["shapes"].__setitem__(0, "oops"),
        lambda slide: slide.update(shapes=5),
    ],
    ids=["shapes-not-a-list", "record-not-a-mapping", "shapes-not-iterable"],
)
def test_a_manifest_recording_its_shapes_malformed_is_read_from_the_file_alone(own_tour, spoil):
    manifest = own_tour.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    spoil(data["slides"][0])
    manifest.write_text(json.dumps(data))
    _from_the_file_alone(own_tour)


def test_a_kept_spec_naming_an_extension_is_never_parsed(tmp_path, monkeypatch):
    """Parsing would import and run the module, and a deck's folder can come from anyone."""
    (tmp_path / "ext.py").write_text("")
    spec = tmp_path / "extended.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Extended\nextends: ext.py\nout: out/Extended.pptx\n---\n"
        "title: Stats\nplace:\n  - at: {cols: left-half, rows: {from: 0, to: 8}}\n"
        "    stats: {items: [{value: '12', label: roles}]}\n"
    )
    built = build_deck(spec)
    loaded: list[Path] = []
    monkeypatch.setattr("deckwright.layouts.registry.load_extension", loaded.append)

    text, _ = _drafted(built.deck)
    assert loaded == []
    assert "# s1.p1.stats: drafted as bullets" in text


def _morph_pair(tmp_path, *, titled: bool):
    """Two slides whose card shares a morph name and its words, set differently by the spec."""
    title = "title: {}\n" if titled else ""
    spec = tmp_path / "pair.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Pair\nout: out/Pair.pptx\n---\n"
        + title.format("First")
        + "place:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
        "    id: one\n    morph: ant\n    anchor: middle\n"
        "    card: {heading: Ant, body: Same words, radius: 0.4}\n---\n"
        + title.format("Second")
        + "place:\n  - at: {cols: {from: 6, to: 12}, rows: {from: 4, to: 8}}\n"
        "    id: two\n    morph: ant\n    card: {heading: Ant, body: Same words}\n"
    )
    return build_deck(spec).deck


def _unboxed(slide: dict) -> list[dict]:
    return [{k: v for k, v in entry.items() if k != "at"} for entry in slide["place"]]


_PLAIN = [{"morph": "ant", "card": {"heading": "Ant", "body": "Same words"}}]
_ONE = [
    {
        "id": "one",
        "morph": "ant",
        "anchor": "middle",
        "card": {"heading": "Ant", "body": "Same words", "radius": 0.4},
    }
]
_TWO = [{"id": "two", "morph": "ant", "card": {"heading": "Ant", "body": "Same words"}}]

THREE = """theme: base
title: Three
out: out/Three.pptx
sections: [A, B, C]
---
section: A
title: First
place:
  - at: {cols: {from: 0, to: 6}, rows: {from: 0, to: 4}}
    card: {heading: One, body: First words, radius: 0.3}
---
section: B
chrome: side
title: Second
place:
  - at: {cols: {from: 0, to: 6}, rows: {from: 2, to: 6}}
    anchor: middle
    card: {heading: Two, body: Second words, radius: 0.4}
---
section: C
title: Third
place:
  - at: {cols: {from: 4, to: 12}, rows: {from: 4, to: 8}}
    card: {heading: Three, body: Third words, radius: 0.2}
"""


def _built(tmp_path, spec: str) -> Path:
    path = tmp_path / "deck.deck.yaml"
    path.write_text(spec)
    return build_deck(path).deck


def _keep(deck, order: list[int]) -> None:
    """Leave the deck holding its slides at these positions, from 1, in this order."""
    prs = Presentation(str(deck))
    ids = prs.slides._sldIdLst
    entries = list(ids)
    for entry in entries:
        ids.remove(entry)
    for position in order:
        ids.append(entries[position - 1])
    prs.save(str(deck))


def _duplicate(deck, position: int) -> None:
    """Append a copy of the slide at ``position``, as a duplicate made by hand would be."""
    import copy

    prs = Presentation(str(deck))
    source = prs.slides[position - 1]
    added = prs.slides.add_slide(source.slide_layout)
    tree = added.shapes._spTree
    for shape in list(added.shapes):
        tree.remove(shape._element)
    for shape in source.shapes:
        tree.append(copy.deepcopy(shape._element))
    prs.save(str(deck))


def test_an_untouched_titleless_morph_pair_takes_its_kept_spec(tmp_path):
    """Morph names carry no slide, so each slide is taken where it sits: the build's slide
    there named nothing for its number either."""
    _, slides = _drafted(_morph_pair(tmp_path, titled=False))
    assert [_unboxed(slide) for slide in slides] == [_ONE, _TWO]


def test_a_moved_slide_takes_its_own_fields_from_the_spec_though_its_ids_are_renumbered(
    tmp_path,
):
    """LibreOffice renumbers slide ids on a save, so only the shapes' names show the move."""
    deck = _morph_pair(tmp_path, titled=True)
    prs = Presentation(str(deck))
    ids = prs.slides._sldIdLst
    first = ids[0]
    ids.remove(first)
    ids.append(first)
    for number, entry in enumerate(ids, start=256):
        entry.set("id", str(number))
    prs.save(str(deck))

    _, slides = _drafted(deck)
    assert [_unboxed(slide) for slide in slides] == [_TWO, _ONE]


def test_after_a_slide_is_deleted_every_later_slide_drafts_as_before(tmp_path):
    deck = _built(tmp_path, THREE)
    _, before = _drafted(deck)
    _keep(deck, [2, 3])
    _, after = _drafted(deck)
    assert after == before[1:]
    assert [slide["section"] for slide in after] == ["B", "C"]
    assert (after[0]["place"][0]["anchor"], _entry(after[0], "card")["card"]["radius"]) == (
        "middle",
        0.4,
    )


def test_a_moved_slide_drafts_with_its_own_fields(tmp_path):
    deck = _built(tmp_path, THREE)
    _, before = _drafted(deck)
    _keep(deck, [3, 1, 2])
    _, after = _drafted(deck)
    assert after == [before[2], before[0], before[1]]
    assert _entry(after[0], "card")["card"]["radius"] == 0.2


def test_a_duplicated_slide_drafts_from_the_file_alone(tmp_path):
    deck = _built(tmp_path, THREE)
    _, before = _drafted(deck)
    _duplicate(deck, 2)
    _, after = _drafted(deck)
    assert after[:3] == before
    assert after[1]["section"] == "B"
    assert _entry(after[1], "card")["card"]["radius"] == 0.4
    assert "section" not in after[3]
    assert _entry(after[3], "card")["card"] == {"heading": "Two", "body": "Second words"}


def test_a_morph_slide_after_a_deleted_one_keeps_its_own_section_and_box(tmp_path):
    """Delete the first of a morph pair: the slide left keeps its own section and box."""
    spec = (
        "theme: base\ntitle: Pair\nout: out/Pair.pptx\nsections: [Problem, Solution]\n---\n"
        "section: Problem\ntitle: First\nplace:\n"
        "  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
        "    morph: ant\n    card: {heading: Ant, body: Same words}\n---\n"
        "section: Solution\ntitle: Second\nplace:\n"
        "  - at: {cols: {from: 6, to: 12}, rows: {from: 4, to: 8}}\n"
        "    morph: ant\n    card: {heading: Ant, body: Same words}\n"
    )
    deck = _built(tmp_path, spec)
    _, before = _drafted(deck)
    assert before[0]["place"][0]["at"] != before[1]["place"][0]["at"]
    _keep(deck, [2])
    _, (left,) = _drafted(deck)
    assert left["section"] == "Solution"
    assert left["place"][0]["at"] == before[1]["place"][0]["at"]


def test_a_titleless_morph_slide_moved_onto_a_titled_slides_place_takes_nothing(tmp_path):
    """Delete the titled first slide: the morph slide now sits where it stood, and the build's
    slide there was numbered, so nothing of that slide's is taken for it."""
    spec = (
        "theme: base\ntitle: Mixed\nout: out/Mixed.pptx\nsections: [A, B]\n---\n"
        "section: A\ntitle: First\nchrome: side\nplace:\n"
        "  - at: {cols: full}\n    card: {heading: One, body: Words}\n"
        "---\nplace:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
        "    id: mid\n    morph: ant\n    anchor: middle\n"
        "    card: {heading: Ant, body: Same words, radius: 0.4}\n"
        "---\nsection: B\ntitle: Third\nplace:\n"
        "  - at: {cols: full}\n    card: {heading: Three, body: Words}\n"
    )
    deck = _built(tmp_path, spec)
    _, before = _drafted(deck)
    assert _unboxed(before[1])[0]["id"] == "mid"
    _keep(deck, [2, 3])
    _, after = _drafted(deck)
    assert after[0] == {"place": after[0]["place"]}
    assert _unboxed(after[0]) == _PLAIN
    assert after[1] == before[2]


def test_an_untitled_equation_slide_keeps_its_section(tmp_path):
    """An equation sits inside `mc:AlternateContent`, where a slide's own shape list does not
    reach; the slide is still numbered by it."""
    deck = _built(
        tmp_path,
        "theme: base\ntitle: Eq\nout: out/Eq.pptx\nsections: [A, B]\n---\n"
        "section: A\ntitle: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n"
        "---\nsection: B\nplace:\n  - at: {cols: {from: 2, to: 10}, rows: {from: 2, to: 6}}\n"
        '    equation: {tex: "E = mc^2"}\n',
    )
    _, slides = _drafted(deck)
    assert [slide["section"] for slide in slides] == ["A", "B"]


def test_a_slide_whose_shapes_were_grouped_by_hand_keeps_its_section_and_preset(tmp_path):
    deck = _built(tmp_path, THREE)
    prs = Presentation(str(deck))
    for slide in prs.slides:
        slide.shapes.add_group_shape(list(slide.shapes))
    prs.save(str(deck))
    _, after = _drafted(deck)
    assert [slide["section"] for slide in after] == ["A", "B", "C"]
    assert after[1]["chrome"] == "side"


_MORPH_RUN = (
    "theme: base\ntitle: Run\nout: out/Run.pptx\n---\n"
    "title: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n---\n"
    "place:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
    "    id: a\n    morph: ant\n    anchor: middle\n"
    "    card: {heading: Ant, body: Same words, radius: 0.4}\n---\n"
    "place:\n  - at: {cols: {from: 6, to: 12}, rows: {from: 4, to: 8}}\n"
    "    id: b\n    morph: ant\n    align: right\n"
    "    card: {heading: Ant, body: Same words}\n---\n"
    "title: Last\nplace:\n  - at: {cols: full}\n    card: {heading: Four}\n"
)


def _blank_first(deck) -> None:
    prs = Presentation(str(deck))
    prs.slides.add_slide(prs.slides[0].slide_layout)
    ids = prs.slides._sldIdLst
    added = ids[-1]
    ids.remove(added)
    ids.insert(0, added)
    prs.save(str(deck))


@pytest.mark.parametrize(
    ("edit", "morphs"),
    [
        (_blank_first, [2, 3]),
        (lambda deck: _keep(deck, [1, 3, 4]), [1]),
        (lambda deck: _keep(deck, [1, 3, 2, 4]), [1, 2]),
    ],
    ids=["blank-slide-inserted-first", "first-morph-slide-deleted", "morph-slides-swapped"],
)
def test_a_titleless_morph_slide_not_where_its_build_put_it_takes_nothing(tmp_path, edit, morphs):
    """Morph slides sit in runs, so the slide in a titleless one's place is often another
    titleless one: only its shapes, where the build drew them, show it is the same slide."""
    deck = _built(tmp_path, _MORPH_RUN)
    edit(deck)
    _, slides = _drafted(deck)
    assert [_unboxed(slides[index]) for index in morphs] == [_PLAIN] * len(morphs)


_EMPTY_LAST = (
    "theme: base\ntitle: E\nout: out/E.pptx\nsections: [A, B]\n---\n"
    "section: A\ntitle: One\n---\nsection: B\n"
)


def test_an_untouched_titleless_morph_table_keeps_its_section(tmp_path):
    """The manifest records a table's cells as parts of its one shape."""
    deck = _built(
        tmp_path,
        "theme: base\ntitle: T\nout: out/T.pptx\nsections: [A, B]\n---\n"
        "section: A\ntitle: One\n---\nsection: B\nplace:\n  - at: {cols: full}\n"
        "    morph: tab\n    table: {header: [A, B], rows: [[a, b], [c, d]]}\n",
    )
    _, slides = _drafted(deck)
    assert [slide["section"] for slide in slides] == ["A", "B"]


def test_an_untouched_empty_slide_keeps_its_section(tmp_path):
    _, slides = _drafted(_built(tmp_path, _EMPTY_LAST))
    assert [slide["section"] for slide in slides] == ["A", "B"]


def test_a_slide_drawn_by_hand_where_an_empty_one_stood_takes_nothing(tmp_path):
    from pptx.enum.shapes import MSO_SHAPE

    deck = _built(tmp_path, _EMPTY_LAST)
    prs = Presentation(str(deck))
    prs.slides[1].shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(1), Inches(2), Inches(1))
    prs.save(str(deck))
    _, slides = _drafted(deck)
    assert slides[0]["section"] == "A"
    assert "section" not in slides[1]


def test_a_slide_whose_records_cannot_be_read_takes_no_slide_by_place(tmp_path):
    deck = _built(tmp_path, _EMPTY_LAST)
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    data["slides"][1]["shapes"] = "x"
    manifest.write_text(json.dumps(data))
    _, slides = _drafted(deck)
    assert slides[0]["section"] == "A"
    assert "section" not in slides[1]


_TWINS = (
    "theme: base\ntitle: Twins\nout: out/Twins.pptx\nsections: [One, Ant, Bee, Two]\n---\n"
    "section: One\ntitle: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n---\n"
    "section: Ant\nplace:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
    "    morph: ant\n    card: {heading: Ant, body: Same words}\n---\n"
    "section: Bee\nplace:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
    "    morph: ant\n    card: {heading: Ant, body: Other words}\n---\n"
    "section: Two\ntitle: Last\nplace:\n  - at: {cols: full}\n    card: {heading: Four}\n"
)


@pytest.mark.parametrize(
    ("order", "unmatched"),
    [([1, 3, 4], [1]), ([1, 3, 2, 4], [1, 2])],
    ids=["first-twin-deleted", "twins-swapped"],
)
def test_titleless_twins_drawn_alike_are_told_apart_by_their_words(tmp_path, order, unmatched):
    """A morph that changes only the words leaves both slides' shapes in one place."""
    deck = _built(tmp_path, _TWINS)
    _keep(deck, order)
    _, slides = _drafted(deck)
    assert [("section" in slides[index]) for index in unmatched] == [False] * len(unmatched)
    assert (slides[0]["section"], slides[-1]["section"]) == ("One", "Two")


def test_a_blank_slide_inserted_before_titled_ones_takes_none_of_their_fields(tmp_path):
    deck = _built(tmp_path, THREE)
    _blank_first(deck)
    _, slides = _drafted(deck)
    assert "section" not in slides[0]
    assert [slide["section"] for slide in slides[1:]] == ["A", "B", "C"]


_SHARED = (
    "theme: base\ntitle: Shared\nout: out/Shared.pptx\n---\n"
    "title: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n---\n"
    "place:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
    "    id: first-ant\n    morph: ant\n    card: {heading: Ant, body: Same words}\n"
    "  - at: {cols: {from: 6, to: 12}, rows: {from: 4, to: 8}}\n"
    "    id: bee\n    morph: bee\n    card: {heading: Bee, body: Gone next}\n---\n"
    "place:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
    "    morph: ant\n    card: {heading: Ant, body: Same words}\n"
)


def test_a_slide_holding_some_of_its_places_morph_shapes_takes_nothing(tmp_path):
    """Swapped: the slide now second holds the ant the build drew there, but not the bee."""
    deck = _built(tmp_path, _SHARED)
    _keep(deck, [1, 3, 2])
    _, slides = _drafted(deck)
    assert _unboxed(slides[1]) == _PLAIN


_NEAR_TWINS = (
    "theme: base\ntitle: Near\nout: out/Near.pptx\n---\n"
    "title: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n---\n"
    "place:\n  - at: {box: {x: 2%, y: 0%, w: 30%, h: 40%}}\n"
    "    id: a\n    morph: ant\n    card: {heading: Ant, body: Same words}\n---\n"
    "place:\n  - at: {box: {x: 2.4%, y: 0%, w: 30%, h: 40%}}\n"
    "    id: b\n    morph: ant\n    card: {heading: Ant, body: Same words}\n"
)


def test_twins_a_twentieth_of_an_inch_apart_swapped_take_nothing(tmp_path):
    """Alike but for where they sit: only the boxes tell the swapped twins apart."""
    deck = _built(tmp_path, _NEAR_TWINS)
    _keep(deck, [1, 3, 2])
    _, slides = _drafted(deck)
    assert [_unboxed(slides[index]) for index in (1, 2)] == [_PLAIN, _PLAIN]


def test_a_morph_shape_nudged_a_few_thousandths_still_matches(tmp_path):
    deck = _built(tmp_path, _NEAR_TWINS)
    prs = Presentation(str(deck))
    for shape in prs.slides[1].shapes:
        shape.left += 4572  # 0.005 in
    prs.save(str(deck))
    _, slides = _drafted(deck)
    assert _unboxed(slides[1])[0]["id"] == "a"


def test_a_morph_card_holding_a_double_space_matches_where_it_sits(tmp_path):
    """The manifest records the words as drawn; both sides are compared on one line."""
    deck = _built(
        tmp_path,
        "theme: base\ntitle: Gap\nout: out/Gap.pptx\n---\n"
        "title: First\nplace:\n  - at: {cols: full}\n    card: {heading: One}\n---\n"
        "place:\n  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}\n"
        "    id: a\n    morph: ant\n    card: {heading: Ant, body: 'Same  words'}\n",
    )
    _, slides = _drafted(deck)
    assert _unboxed(slides[1])[0]["id"] == "a"


def test_ink_on_a_slide_does_not_stop_it_matching(tmp_path):
    from lxml import etree

    deck = _built(tmp_path, THREE)
    prs = Presentation(str(deck))
    ink = etree.fromstring(f'<p:contentPart {nsdecls("p", "r")} r:id="rId99"/>')
    prs.slides[1].shapes._spTree.append(ink)
    prs.save(str(deck))
    _, slides = _drafted(deck)
    assert [slide["section"] for slide in slides] == ["A", "B", "C"]


def test_a_slide_holding_a_shape_pasted_from_another_takes_nothing_from_the_spec(tmp_path):
    import copy

    deck = _morph_pair(tmp_path, titled=True)
    prs = Presentation(str(deck))
    (title,) = [s for s in prs.slides[1].shapes if s.name == "s2.chrome.title"]
    prs.slides[0].shapes._spTree.append(copy.deepcopy(title._element))
    prs.save(str(deck))

    _, slides = _drafted(deck)
    assert _unboxed(slides[0]) == _PLAIN
    assert _unboxed(slides[1])[0]["id"] == "two"


@pytest.mark.parametrize("unrule", ["deleted", "unfilled"])
def test_a_tables_look_changed_by_hand_survives_the_kept_spec(tmp_path, unrule):
    """Set back to the defaults by hand: the file's middle anchor and row rules, not the
    spec's bottom and grid, whether a border is deleted or left with no fill."""
    from pptx.enum.text import MSO_ANCHOR
    from pptx.oxml import parse_xml

    deck = _built(
        tmp_path,
        "theme: base\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n"
        "  - at: {cols: full}\n    table:\n      header: [A, B, C]\n"
        "      rows: [[a, b, c], [d, e, f]]\n      valign: bottom\n      rules: grid\n",
    )
    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    for row in frame.table.rows:
        for cell in row.cells:
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            for line in cell._tc.tcPr.findall(qn("a:lnR")):
                if unrule == "deleted":
                    cell._tc.tcPr.remove(line)
                    continue
                for child in list(line):
                    line.remove(child)
                line.append(parse_xml(f"<a:noFill {nsdecls('a')}/>"))
    prs.save(str(deck))

    _, (slide,) = _drafted(deck)
    table = _entry(slide, "table")["table"]
    assert table == {"header": ["A", "B", "C"], "rows": [["a", "b", "c"], ["d", "e", "f"]]}


_BANDED_SPEC = (
    "theme: base\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n"
    "  - at: {cols: full}\n    table:\n      header: [A, B, C]\n"
    "      rows: [[a, b, c], [d, e, f], [g, h, i], [j, k, l]]\n      banding: true\n"
)


def _refilled(deck, rows: list[int], rgb: str | None) -> None:
    """Fill every cell of the table's ``rows``, counted from 0 with the header, by hand."""
    from pptx.dml.color import RGBColor

    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    for index in rows:
        for cell in frame.table.rows[index].cells:
            if rgb is None:
                cell.fill.background()
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor.from_string(rgb)
    prs.save(str(deck))


def _tabled(tmp_path, fields: str, *, theme: str = "base") -> Path:
    return _built(
        tmp_path,
        f"theme: {theme}\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n"
        f"  - at: {{cols: full}}\n    table: {{{fields}}}\n",
    )


_AB = "header: [A, B], rows: [[a, b], [c, d]]"


@pytest.mark.parametrize(
    "fields",
    [
        f"{_AB}, head_pair: accent-1, body_pair: surface, color: accent-2, weight: 1.5",
        f"{_AB}, color: accent-2, weight: 1.5, rules: none",
        f"{_AB}, color: surface-ink, weight: 0.333",
        "rows: [[a, b]]",
        "rows: [[a, b]], rules: header, head_pair: accent-1, color: accent-2, weight: 3",
        "rows: [[a, b]], body_pair: surface, rules: grid",
        "header: [{text: A, pair: accent-1}, B], rows: [[a, b], [c, d]]",
        "rows: [[a, {text: b, pair: accent-1}, {text: c, pair: accent-1}]], body_pair: surface",
        "rows: [[{text: a, pair: accent-1}, b], [c, d]],"
        " total: [{text: e, pair: accent-2}, {text: f, pair: accent-2}]",
        "rows: [[{text: a, pair: accent-1}, {text: b, pair: accent-1}]]",
        "rows: [[{text: a, pair: page-muted}, b], [c, d]], body_pair: page",
        "header: [A, {text: B, pair: page-muted}], rows: [[a, b]], head_pair: page",
        "rows: [[a], [b], [{text: c, pair: accent-1}], [d], [{text: e, pair: accent-1}], [f],"
        " [{text: g, pair: accent-1}]]",
    ],
)
def test_a_table_beside_its_spec_keeps_the_colours_and_rules_the_spec_wrote(tmp_path, fields):
    """Among them a role sharing its colour with another, a weight finer than the file is read
    to, rules nothing draws, and cells in pairs of their own, which say nothing of their row's."""
    _, (slide,) = _drafted(_tabled(tmp_path, fields))
    assert _entry(slide, "table")["table"] == yaml.safe_load(f"{{{fields}}}")


def test_a_bare_header_beside_its_spec_leaves_the_bodys_colours_as_the_spec_wrote_them(tmp_path):
    fields = "header: , banding: true, body_pair: accent-1, rows: [[a, b], [c, d], [e, f], [g, h]]"
    text, (slide,) = _drafted(_tabled(tmp_path, fields))
    table = _entry(slide, "table")["table"]
    assert (table["body_pair"], "head_pair" in table) == ("accent-1", False)
    assert "name a" not in text


@pytest.mark.parametrize(("rgb", "pair"), [("FFFFFF", "page"), ("123456", None), (None, None)])
def test_a_table_recoloured_by_hand_is_drafted_in_its_new_pair_over_the_specs(tmp_path, rgb, pair):
    """``page`` and ``surface`` share an ink, so a new fill alone is the other pair."""
    deck = _tabled(tmp_path, f"{_AB}, head_pair: page, body_pair: surface")
    _refilled(deck, [1, 2], rgb)
    _, (slide,) = _drafted(deck)
    table = _entry(slide, "table")["table"]
    assert (table["head_pair"], table.get("body_pair")) == ("page", pair)


def _repainted(deck, rows: list[int], **paints) -> None:
    """Recolour the table's ``rows``, counted from 0 with the header, by hand."""
    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    recolour(frame.table, rows, **paints)
    prs.save(str(deck))


@pytest.mark.parametrize(
    ("kept", "paints", "pair", "said"),
    [
        ("surface", {"fill": "12161B"}, "inverse", None),
        ("surface", {"words": "A8431C"}, "surface", None),
        ("page-muted", {"words": "A8431C"}, "page-muted", None),
        ("page", {"words": "5F6672"}, "page-muted", None),
        ("surface", {"fill": "ABCDEF"}, None, "its body was filled ABCDEF; name a body_pair"),
    ],
    ids=["filled", "words", "words-of-no-pair", "words-of-another-pair", "no-pair"],
)
def test_a_new_fill_names_the_pair_and_new_words_only_choose_between_two(
    tmp_path, kept, paints, pair, said
):
    """``page`` and ``page-muted`` share a fill: words that are neither's leave the spec's."""
    deck = _tabled(tmp_path, f"{_AB}, body_pair: {kept}")
    _repainted(deck, [1, 2], **paints)
    text, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"].get("body_pair") == pair
    assert (f"\n# s1.p1.table: {said}\n" in text) if said else ("s1.p1.table: its" not in text)


@pytest.mark.parametrize(
    ("table", "rows", "read"),
    [
        ("header: [A, B], rows: [[a, {text: b, pair: accent-1}]]", [1], "body_pair"),
        ("header: [{text: A, pair: accent-1}, B], rows: [[a, b]]", [0], "head_pair"),
        (
            "header: [A, B], body_pair: surface,"
            " rows: [[a, b], [{text: c, pair: accent-1}, {text: d, pair: accent-1}]]",
            [1, 2],
            "body_pair",
        ),
        ("header: [A], rows: [[{text: a, emphasis: true}]]", [1], "body_pair"),
    ],
    ids=["body", "header", "cells-in-the-row-banding-paints", "a-cell-with-no-pair"],
)
def test_a_table_filled_in_a_marked_cells_colour_takes_that_pair(tmp_path, table, rows, read):
    deck = _tabled(tmp_path, table)
    _repainted(deck, rows, fill="1F5FA8")
    _, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"] == yaml.safe_load(f"{{{table}}}") | {read: "accent-1"}


def test_marked_cells_recoloured_by_hand_do_not_name_the_bodys_pair(tmp_path):
    table = "header: [A, B, C], rows: [[a, {text: b, pair: accent-1}, {text: c, pair: accent-1}]]"
    deck = _tabled(tmp_path, table)
    _repainted(deck, [1], columns=slice(1, None), fill="12161B")
    _, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"] == yaml.safe_load(f"{{{table}}}")


@pytest.mark.parametrize(
    ("rgb", "width", "said"),
    [("A8431C", 57150, ("accent-3", 2)), ("5F6672", 28575, (None, None))],
    ids=["another-role", "the-default"],
)
def test_a_tables_rules_redrawn_by_hand_are_drafted_over_the_specs(tmp_path, rgb, width, said):
    deck = _tabled(tmp_path, f"{_AB}, color: accent-2, weight: 1.5")
    presentation = Presentation(deck)
    lines = list(presentation.slides[0].element.iter(qn("a:lnB")))
    assert lines
    for line in lines:
        line.set("w", str(width))
        line.find(f".//{qn('a:srgbClr')}").set("val", rgb)
    presentation.save(deck)
    _, (slide,) = _drafted(deck)
    table = _entry(slide, "table")["table"]
    assert (table.get("color"), table.get("weight")) == said


def test_a_table_drafted_against_another_theme_keeps_the_specs_colours(tmp_path, theme_file):
    """Its ``surface`` is not that theme's, and its rules are in none of that theme's roles."""
    fields = f"{_AB}, body_pair: surface, weight: 1.5"
    _, (slide,) = _drafted(_tabled(tmp_path, fields, theme=str(theme_file)))
    assert _entry(slide, "table")["table"] == yaml.safe_load(f"{{{fields}}}")


def test_banding_taken_off_by_hand_comes_back_from_the_spec(tmp_path):
    """Which colour banding paints is the theme's, so the file's fills say nothing of it."""
    deck = _built(tmp_path, _BANDED_SPEC)
    _refilled(deck, [1, 2, 3, 4], None)
    _, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"]["banding"] is True


@pytest.mark.parametrize("kept", [True, False], ids=["kept-spec", "file-alone"])
def test_a_column_realigned_by_hand_beside_a_wordless_one_keeps_its_alignment(
    tmp_path, monkeypatch, kept
):
    """The wordless column takes the spec's entry, or the placement's without a spec."""
    from pptx.enum.text import PP_ALIGN

    if not kept:
        monkeypatch.setattr("deckwright.spec._manifest.kept_placements", lambda *a, **k: {})
    deck = _built(
        tmp_path,
        "theme: base\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n"
        '  - at: {cols: full}\n    table:\n      header: [A, "", C]\n'
        '      rows: [[a, "", c], [d, "", f]]\n      align: [left, right, right]\n',
    )
    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    for row in frame.table.rows:
        row.cells[2].text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    prs.save(str(deck))
    _, (slide,) = _drafted(deck)
    middle = "right" if kept else "left"
    assert _entry(slide, "table")["table"]["align"] == ["left", middle, "center"]


def test_a_body_row_merged_across_by_hand_still_drafts(tmp_path):
    deck = _built(tmp_path, _BANDED_SPEC)
    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    frame.table.cell(1, 0).merge(frame.table.cell(2, 2))
    prs.save(str(deck))
    _, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"]["header"] == ["A", "B", "C"]


@pytest.mark.parametrize("edit", ["margins-cleared", "type-resized"])
def test_a_tables_density_comes_back_from_the_spec_whatever_its_cells_hold(tmp_path, edit):
    """The file holds each cell's margins, which say nothing of density without the type size
    the build padded for, so the spec's stands."""
    from pptx.util import Pt

    deck = _built(
        tmp_path,
        "theme: base\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n"
        "  - at: {cols: full}\n    table:\n      header: [A, B]\n"
        "      rows: [[a, b], [c, d]]\n      density: 0.6\n",
    )
    prs = Presentation(str(deck))
    (frame,) = [s for s in prs.slides[0].shapes if s.has_table]
    for row in frame.table.rows:
        for cell in row.cells:
            if edit == "margins-cleared":
                cell.margin_left = cell.margin_right = cell.margin_top = cell.margin_bottom = 0
            for run in cell.text_frame.paragraphs[0].runs:
                run.font.size = Pt(28) if edit == "type-resized" else run.font.size
    prs.save(str(deck))

    _, (slide,) = _drafted(deck)
    assert _entry(slide, "table")["table"]["density"] == 0.6


def test_what_the_file_states_wins_over_what_the_spec_kept(tmp_path, monkeypatch):
    """The spec gives back the crop, its focus, the scrim and the radius; the file's own word on the
    picture's alt text, its tone and the plate's colour stands, and a file the spec names is
    left out."""
    from PIL import Image

    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    Image.new("RGB", (800, 450), (250, 250, 245)).save(tmp_path / "pale.png")
    Image.new("RGB", (64, 64), (20, 20, 20)).save(tmp_path / "mark.png")
    spec = tmp_path / "stated.deck.yaml"
    spec.write_text(STATED)
    built = build_deck(spec)

    prs, shapes = _shapes(built.deck, "s1.p2.image#")
    describe(next(s for s in shapes if s.shape_type == 13), decorative=True)  # a picture
    plate = next(s for s in prs.slides[0].shapes if s.name == "s1.p1.card#1")
    plate.fill.gradient()
    edited = built.deck.with_name("Stated by hand.pptx")
    prs.save(str(edited))

    text, (slide,) = _drafted(edited)
    card, image = _entry(slide, "card")["card"], _entry(slide, "image")["image"]
    assert card == {"heading": "Blue", "body": "On accent one", "radius": 0.2}
    assert "its icon is a file beside that spec, so it is left out" in text
    assert image == {
        "src": "draft.media/slide1-p2.png",
        "decorative": True,
        "crop": "16:9",
        "focus": [0.5, 0.2],
        "scrim": {"opacity": 0.6},
        "over": ["Words on it"],
    }
    media = draft_spec(harvest(edited), title="Draft", theme="base").media
    held = Image.open(io.BytesIO(media["draft.media/slide1-p2.png"])).convert("RGB")
    assert held.getpixel((400, 225)) == (23, 27, 32), "the copy, toned once"


def _brand(tmp_path, monkeypatch):
    """A glyph from a folder `extract` cannot see, alone and on a card."""
    folder = tmp_path / "brand-icons"
    folder.mkdir()
    (folder / "brandmark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<path d="M2 2 L22 2 L12 22 Z"/></svg>'
    )
    monkeypatch.setenv("DECKWRIGHT_ICON_DIR", str(folder))
    spec = tmp_path / "brand.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Brand\nout: out/Brand.pptx\n---\ntitle: A mark\nplace:\n"
        "  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 8}}\n"
        "    icon: {name: brandmark, alt: Our mark}\n"
        "  - at: {cols: {from: 6, to: 12}, rows: {from: 0, to: 8}}\n"
        "    card: {heading: Ours, body: The mark on a card, icon: brandmark}\n"
    )
    built = build_deck(spec)
    monkeypatch.delenv("DECKWRIGHT_ICON_DIR")
    return built


def _marked(built, *, decorative: bool, descr: str | None = None) -> dict:
    """The slide drafted after the glyph is marked by hand."""
    prs, (mark,) = _shapes(built.deck, "s1.p1.icon#")
    describe(mark, decorative=decorative)
    if descr is not None:
        mark._element.find(".//" + qn("p:cNvPr")).set("descr", descr)
    edited = built.deck.with_name("Marked by hand.pptx")
    prs.save(str(edited))
    _, (slide,) = _drafted(edited)
    return slide


def test_a_glyph_the_file_cannot_name_comes_back_by_the_spec_with_the_files_alt_text(
    tmp_path, monkeypatch
):
    """Read without its folder the drawing is nameless; the spec names it, and the mark the
    author set by hand on the shape is the one drafted, not the spec's alt text."""
    slide = _marked(_brand(tmp_path, monkeypatch), decorative=True)
    assert _entry(slide, "icon")["icon"] == {"name": "brandmark", "decorative": True}
    assert _entry(slide, "card")["card"]["icon"] == "brandmark"


@pytest.mark.parametrize(
    ("decorative", "descr", "expected"),
    [
        (False, "brandmark.svg", {}),
        (True, "A note", {"decorative": True}),
        (False, "Our *own* mark", {"alt": r"Our \*own\* mark"}),
    ],
    ids=["a-file-name-is-no-alt-text", "decorative-wins-over-a-description", "asterisks-escaped"],
)
def test_a_glyphs_description_comes_back_only_as_alt_text(
    tmp_path, monkeypatch, decorative, descr, expected
):
    slide = _marked(_brand(tmp_path, monkeypatch), decorative=decorative, descr=descr)
    assert _entry(slide, "icon")["icon"] == {"name": "brandmark", **expected}


NAMED = """theme: base
title: Named
out: out/Named.pptx
---
title: Morph placements a spec names by id
place:
  - at: {cols: {from: 0, to: 4}, rows: {from: 0, to: 4}}
    id: ant
    morph: ant
    card: {heading: ant, body: h = 27}
  - at: {cols: {from: 0, to: 4}, rows: {from: 7, to: 11}}
    id: cat
    morph: cat
    card: {heading: cat, body: h = 43}
  - at: {cols: {from: 0, to: 4}, rows: {from: 4, to: 7}}
    connector: {from: ant, to: cat, arrow: end}
  - at: {cols: {from: 6, to: 12}, rows: {from: 0, to: 4}}
    id: go
    morph: shared
    card: {heading: Go, body: Click}
  - at: {cols: {from: 6, to: 12}, rows: {from: 6, to: 10}}
    id: gone
    reveals: go
    card: {heading: Gone, body: Shown}
  - at: {cols: {from: 6, to: 12}, rows: {from: 10, to: 12}}
    anchor: middle
    align: center
    prose: {paragraphs: [Centred in its box]}
"""


def test_what_a_placement_is_named_and_set_by_comes_back_from_the_spec(tmp_path):
    """A morph placement's shapes carry its morph name, not its id, so the id a connector or a
    reveal names it by is the spec's, as are `align:` and `anchor:`; the draft rebuilds into
    the deck it was read from."""
    spec = tmp_path / "named.deck.yaml"
    spec.write_text(NAMED)
    built = build_deck(spec)

    text, (slide,) = _drafted(built.deck)
    ant, cat, line, go, gone, centred = slide["place"]
    assert (ant["id"], cat["id"], go["id"]) == ("ant", "cat", "go")
    assert line == {"connector": {"from": "ant", "to": "cat", "arrow": "end"}}
    assert gone["reveals"] == "go"
    assert (centred["align"], centred["anchor"]) == ("center", "middle")
    (noted,) = [row for row in text.splitlines() if "from the spec" in row]
    assert noted.split(": ", 1)[1].split(", ") == [
        "m.ant.card",
        "m.cat.card",
        "s1.p3.connector",
        "m.shared.card",
        "s1.p6.prose",
    ]

    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    assert read_back(build_deck(again).deck, manifest=built.manifest).changes == ()


ARROWS = """theme: base
title: Arrows
out: out/Arrows.pptx
---
title: Three cards and the lines between them
place:
  - at: {cols: {from: 0, to: 3}, rows: {from: 0, to: 4}}
    id: plan
    card: {heading: Plan, body: First}
  - id: first-line
    connector: {from: plan, to: review, arrow: end}
  - at: {cols: {from: 5, to: 8}, rows: {from: 0, to: 4}}
    id: review
    card: {heading: Review, body: Second}
  - at: {cols: {from: 0, to: 3}, rows: {from: 6, to: 10}}
    card: {heading: Note, body: Shown by the line}
    reveals: first-line
  - at: {cols: {from: 9, to: 12}, rows: {from: 0, to: 4}}
    id: ship
    morph: ship
    card: {heading: Ship, body: Third}
  - connector: {from: plan, to: ship}
  - connector: {from: first-line, to: ship}
  - connector: {from: review, to: [0.5, 0.9]}
  - connector: {from: [0.1, 0.8], to: [0.4, 0.8]}
"""


def _arrows(tmp_path, change, written=ARROWS):
    """The slide drafted once ``change`` was made to the deck's shapes, and the draft's text; the
    draft builds."""
    spec = tmp_path / "arrows.deck.yaml"
    spec.write_text(written)
    built = build_deck(spec)
    prs = Presentation(str(built.deck))
    change({str(s.name): s for s in prs.slides[0].shapes})
    prs.save(str(built.deck))
    text, (slide,) = _drafted(built.deck)
    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    return slide, text, build_deck(again)


def _runs(slide):
    return [
        (e["connector"]["from"], e["connector"]["to"]) for e in slide["place"] if "connector" in e
    ]


def _delete_review(shapes):
    for name, shape in shapes.items():
        if name.startswith("s1.review."):
            shape._element.getparent().remove(shape._element)


def test_an_arrow_whose_end_was_deleted_is_left_out_and_named(tmp_path):
    """So is an arrow drawn from that one, and what that one revealed is on the slide from the
    start; a line between two points has no end to lose."""
    slide, text, again = _arrows(tmp_path, _delete_review)
    assert _runs(slide) == [("plan", "ship"), ([0.1, 0.8], [0.4, 0.8])]
    missing = "was not read back as a placement; not drafted"
    assert [row for row in text.splitlines() if missing in row] == [
        f"# s1.first-line.connector: its end 'review' {missing}",
        f"# s1.p8.connector: its end 'review' {missing}",
        f"# s1.p7.connector: its end 'first-line' {missing}",
    ]
    assert "first-line.connector" not in next(r for r in text.splitlines() if "from the spec" in r)
    (note,) = [e for e in slide["place"] if "card" in e and e["card"]["heading"] == "Note"]
    assert "reveals" not in note
    assert "# s1.p4.card: its reveal by first-line is left out" in text

    shapes = {str(s.name).partition("#")[0] for s in Presentation(str(again.deck)).slides[0].shapes}
    assert {"s1.p4.card", "s1.p6.connector", "s1.p9.connector"} <= shapes


def test_a_morph_name_is_no_end_for_an_arrow(tmp_path):
    written = ARROWS.replace("    reveals: first-line\n", "    morph: review\n")
    slide, _, _ = _arrows(tmp_path, _delete_review, written)
    assert _runs(slide) == [("plan", "ship"), ([0.1, 0.8], [0.4, 0.8])]


def test_an_arrow_to_a_card_copied_by_hand_is_left_out_and_named(tmp_path):
    def copy_it(shapes):
        for name, shape in shapes.items():
            if name.startswith("s1.plan."):
                shape._element.addnext(copy.deepcopy(shape._element))

    slide, text, _ = _arrows(tmp_path, copy_it)
    assert _runs(slide) == [("review", [0.5, 0.9]), ([0.1, 0.8], [0.4, 0.8])]
    assert text.count("its end 'plan' was not read back") == 2


def test_a_retyped_card_that_morphs_keeps_the_id_its_arrows_end_on(tmp_path):
    def retype(shapes):
        (words,) = [
            s
            for n, s in shapes.items()
            if n.startswith("m.ship.") and s.has_text_frame and s.text_frame.text
        ]
        words.text_frame.paragraphs[0].runs[0].text = "Shipped"

    slide, text, _ = _arrows(tmp_path, retype)
    assert ("plan", "ship") in _runs(slide)
    assert len(_runs(slide)) == 5
    assert "not drafted" not in text


def test_an_arrow_to_an_id_that_looks_automatic_is_kept(tmp_path):
    """An `id: p1` on the first placement is what the build would have called it."""
    spec = tmp_path / "arrows.deck.yaml"
    spec.write_text(ARROWS.replace("id: plan", "id: p1").replace("from: plan", "from: p1"))
    _, (slide,) = _drafted(build_deck(spec).deck)
    assert slide["place"][0]["id"] == "p1"
    assert _runs(slide)[:2] == [("p1", "review"), ("p1", "ship")]


SAID = """theme: base
title: Said
out: out/Said.pptx
---
title: Two lines
place:
  - at: {cols: full, rows: {from: 0, to: 4}}
    align: center
    anchor: middle
    prose: {rung: display, paragraphs: [Ship it on Friday], cite: The night team}
  - at: {cols: full, rows: {from: 6, to: 10}}
    align: center
    prose: {paragraphs: [Set at body size]}
"""


def _said(tmp_path, change, name="s1.p1.prose", written=SAID):
    """The two entries drafted from ``written``'s deck once ``change`` was made to one line's
    paragraphs, the draft's text, and its deck."""
    spec = tmp_path / "said.deck.yaml"
    spec.write_text(written)
    deck = build_deck(spec).deck
    prs = Presentation(str(deck))
    (shape,) = [s for s in prs.slides[0].shapes if s.name == f"{name}#1"]
    change(shape.text_frame.paragraphs)
    prs.save(str(deck))
    text, (slide,) = _drafted(deck)
    return slide["place"], text, deck


def _type(words):
    return lambda paragraphs: setattr(paragraphs[0].runs[0], "text", words)


def test_a_line_edited_by_hand_keeps_the_rung_its_spec_set_it_at(tmp_path):
    """The file states a size, which is no rung's name; without it the line comes back at body
    size on a capped measure."""
    (line, plain), text, deck = _said(tmp_path, _type("Ship it on Monday"))
    assert line["prose"] == {
        "paragraphs": ["Ship it on Monday"],
        "cite": "The night team",
        "rung": "display",
    }
    assert (line["align"], line["anchor"]) == ("center", "middle")
    assert plain["prose"] == {"paragraphs": ["Set at body size"]}
    (noted,) = [row for row in text.splitlines() if "from the spec" in row]
    assert noted.split(": ", 1)[1] == "s1.p1.prose, s1.p2.prose"

    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    (_, (was,)), (_, (now,)) = (
        _shapes(built, "s1.p1.prose") for built in (deck, build_deck(again).deck)
    )
    sizes = [[p.runs[0].font.size.pt for p in s.text_frame.paragraphs] for s in (was, now)]
    assert sizes[0] == sizes[1]
    assert (was.left, was.top, was.width, was.height) == (now.left, now.top, now.width, now.height)


def test_what_somebody_took_out_of_a_line_at_a_rung_is_not_put_back(tmp_path):
    (line, _), _, _ = _said(
        tmp_path, lambda paragraphs: paragraphs[-1]._p.getparent().remove(paragraphs[-1]._p)
    )
    assert line["prose"] == {"paragraphs": ["Ship it on Friday"], "rung": "display"}


def test_an_edited_line_that_morphs_keeps_the_id_other_things_name_it_by(tmp_path):
    written = SAID.replace("    anchor: middle\n", "    id: claim\n    morph: shared\n")
    (line, _), _, _ = _said(tmp_path, _type("Ship it on Monday"), "m.shared.prose", written)
    assert (line["id"], line["morph"]) == ("claim", "shared")
    assert line["prose"]["rung"] == "display"


def test_an_emptied_line_at_a_rung_is_drafted_as_the_file_has_it(tmp_path):
    def empty(paragraphs):
        for paragraph in paragraphs:
            paragraph.runs[0].text = ""

    (plain,), _, _ = _said(tmp_path, empty)
    assert plain["prose"] == {"paragraphs": ["Set at body size"]}


def test_an_edited_line_with_no_rung_stays_where_its_spec_set_it(tmp_path):
    (_, plain), text, _ = _said(tmp_path, _type("Set by hand"), name="s1.p2.prose")
    assert plain["prose"] == {"paragraphs": ["Set by hand"]}
    assert (plain["align"], plain.keys()) == ("center", {"at", "align", "prose"})
    (noted,) = [row for row in text.splitlines() if "from the spec" in row]
    assert noted.split(": ", 1)[1] == "s1.p1.prose, s1.p2.prose"


def test_an_edited_line_its_spec_let_bleed_still_does(tmp_path):
    written = SAID.replace("    prose: {paragraphs", "    bleed: true\n    prose: {paragraphs")
    spec = tmp_path / "said.deck.yaml"
    spec.write_text(written)
    deck = build_deck(spec).deck
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    for placed in data["slides"][0]["placements"]:
        placed.pop("bleed", None)
    manifest.write_text(json.dumps(data))
    prs, (line,) = _shapes(deck, "s1.p2.prose")
    line.text_frame.paragraphs[0].runs[0].text = "Set by hand"
    prs.save(str(deck))
    assert _drafted(deck)[1][0]["place"][1]["bleed"] is True


def _split(at):
    """Press return in front of the word ``at``, as PowerPoint writes it."""

    def change(paragraphs):
        run = paragraphs[0].runs[0]
        head, tail = run.text.split(f" {at}")
        after = copy.deepcopy(paragraphs[0]._p)
        run.text = head
        paragraphs[0]._p.addnext(after)
        next(after.iter(qn("a:t"))).text = f"{at}{tail}"

    return change


@pytest.mark.parametrize(
    ("name", "at", "said"),
    [
        (
            "s1.p1.prose",
            "on",
            {
                "paragraphs": ["Ship it", "on Friday"],
                "cite": "The night team",
                "rung": "display",
            },
        ),
        ("s1.p2.prose", "body", {"paragraphs": ["Set at", "body size"]}),
    ],
    ids=["at-a-rung", "with-no-rung"],
)
def test_a_paragraph_split_by_hand_comes_back_split(tmp_path, name, at, said):
    """A split changes no word, so the words alone cannot show it."""
    drafted, _, _ = _said(tmp_path, _split(at), name)
    line = drafted[0 if name == "s1.p1.prose" else 1]
    assert line["prose"] == said
    assert line["align"] == "center"
    assert line.get("anchor") == ("middle" if "rung" in said else None)


def test_two_paragraphs_joined_by_hand_come_back_as_one(tmp_path):
    def join(paragraphs):
        first, second = paragraphs[:2]
        first.runs[0].text += f" {second.runs[0].text}"
        second._p.getparent().remove(second._p)

    written = SAID.replace("[Ship it on Friday]", "[Ship it, on Friday]")
    written = written.replace("to: 4}", "to: 5}")
    (line, _), _, _ = _said(tmp_path, join, written=written)
    assert line["prose"]["paragraphs"] == ["Ship it on Friday"]


@pytest.mark.parametrize("lines", [None, [], [1, 2], "Ship it on Friday"])
def test_a_line_whose_record_states_no_paragraphs_is_judged_by_its_words(tmp_path, lines):
    _, unedited, deck = _said(tmp_path, lambda paragraphs: None)
    manifest = deck.with_suffix(".manifest.json")
    data = json.loads(manifest.read_text())
    (record,) = [r for r in data["slides"][0]["shapes"] if r["name"] == "s1.p1.prose#1"]
    assert record["lines"] == ["Ship it on Friday", "— The night team"]
    record["lines"] = lines
    manifest.write_text(json.dumps(data))
    assert _drafted(deck)[0] == unedited


TABLED = """theme: base
title: Tabled
out: out/Tabled.pptx
---
title: A table with a spanned header and a total
place:
  - at: {cols: {from: 0, to: 10}, rows: top-two-thirds}
    table:
      header: [Workstream, {text: Effort, across: 2, align: center}, Owner]
      rows:
        - [Spec and schema, '12', '8', Compiler]
        - [Placement engine, '21', '14', Layout]
      total: [{text: Total, emphasis: true}, '33', '22', '']
"""


def test_a_tables_words_come_back_as_the_spec_wrote_them_until_a_cell_is_edited(tmp_path):
    """The file reads a spanned cell as two and a total as a row; while every cell holds what
    the build wrote, the spec's header, rows and total stand, and the draft rebuilds as built."""
    spec = tmp_path / "tabled.deck.yaml"
    spec.write_text(TABLED)
    built = build_deck(spec)

    text, (slide,) = _drafted(built.deck)
    (placed,) = parse_deck(spec).slides[0].place
    table = _entry(slide, "table")["table"]
    assert {k: table[k] for k in ("header", "rows", "total")} == {
        k: placed.body[k] for k in ("header", "rows", "total")
    }
    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    assert read_back(build_deck(again).deck, manifest=built.manifest).changes == ()

    prs, (frame,) = _shapes(built.deck, "s1.p1.table#")
    frame.table.cell(1, 1).text_frame.paragraphs[0].runs[0].text = "13"
    edited = built.deck.with_name("Cell edited.pptx")
    prs.save(str(edited))
    _, (slide,) = _drafted(edited)
    assert "total" not in _entry(slide, "table")["table"]


BLED = """theme: base
title: Bled
out: out/Bled.pptx
---
title: A panel under its words
place:
  - at: {box: {x: 60%, y: 0%, w: 40%, h: 100%}}
    bleed: true
    panel: {pair: inverse}
  - at: {box: {x: 64%, y: 30%, w: 30%, h: 30%}}
    prose: {paragraphs: [On the panel]}
"""


def test_a_bleed_the_manifest_does_not_record_comes_back_from_the_spec(tmp_path):
    """A panel drafted without its bleed overlaps the words laid on it, which the build
    refuses."""
    spec = tmp_path / "bled.deck.yaml"
    spec.write_text(BLED)
    built = build_deck(spec)
    text, (slide,) = _drafted(built.deck)
    assert _entry(slide, "panel")["bleed"] is True  # the manifest's, so nothing is named
    assert "from the spec it was built from" not in text

    data = json.loads(Path(built.manifest).read_text())
    for slide in data["slides"]:
        for placement in slide["placements"]:
            placement.pop("bleed", None)
    Path(built.manifest).write_text(json.dumps(data))

    text, (slide,) = _drafted(built.deck)
    assert _entry(slide, "panel")["bleed"] is True
    assert "from the spec it was built from: s1.p1.panel" in text
    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    assert build_deck(again).deck.is_file()


def test_an_arrow_comes_back_with_a_position_only_where_it_bleeds(tmp_path):
    spec = tmp_path / "arrows.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Arrows\nout: out/Arrows.pptx\n---\ntitle: Three arrows\nplace:\n"
        "  - connector: {from: [0.1, 0.4], to: [0.9, 0.4]}\n"
        "  - at: {cols: full, rows: {from: 6, to: 8}}\n"
        "    connector: {from: [0.1, 0.6], to: [0.9, 0.6]}\n"
        "  - bleed: true\n    connector: {from: [0.5, 0.7], to: [1.2, 0.7]}\n"
    )
    text, (slide,) = _drafted(build_deck(spec).deck)
    free, typed, bled = slide["place"]
    assert "at" not in free and "at" not in typed
    assert (bled["bleed"], set(bled["at"])) == (True, {"box"})
    again = tmp_path / "draft.deck.yaml"
    again.write_text(text.replace("out: out/draft/Draft v1.pptx", "out: out/Draft.pptx"))
    assert build_deck(again).deck.is_file()


DESCRIBED = """theme: base
title: Described
out: out/Described.pptx
---
title: Two charts
place:
  - at: {cols: left-half}
    chart:
      kind: column
      alt: Written
      y_max: 10
      data: [{category: Q1, value: 1}, {category: Q2, value: 2}]
  - at: {cols: right-half}
    chart: {kind: xy-scatter, alt: Written, data: [{x: 12, y: 38}, {x: 18, y: 52}]}
"""


@pytest.mark.parametrize(
    ("given", "said"),
    [
        ({"alt": "Edited"}, {"alt": "Edited"}),
        ({}, {}),
        ({"decorative": True}, {"decorative": True}),
    ],
    ids=["edited", "deleted", "made-decorative"],
)
def test_a_charts_alt_text_changed_by_hand_is_drafted_as_it_now_stands(tmp_path, given, said):
    """The spec still gives what the file does not show: one chart's axis, the other's
    points."""
    spec = tmp_path / "described.deck.yaml"
    spec.write_text(DESCRIBED)
    built = build_deck(spec)
    prs = Presentation(str(built.deck))
    for frame in [s for s in prs.slides[0].shapes if s.has_chart]:
        describe(frame, **given)
    edited = built.deck.with_name("Described by hand.pptx")
    prs.save(str(edited))

    _, (slide,) = _drafted(edited)
    bars, points = (entry["chart"] for entry in slide["place"])
    assert bars == {
        "kind": "column",
        "y_max": 10,
        "data": [{"category": "Q1", "value": 1}, {"category": "Q2", "value": 2}],
        **said,
    }
    assert points == {
        "kind": "xy-scatter",
        "data": [{"x": 12, "y": 38}, {"x": 18, "y": 52}],
        **said,
    }


def test_a_charts_decorative_mark_taken_off_by_hand_is_drafted_as_gone(tmp_path):
    spec = tmp_path / "described.deck.yaml"
    spec.write_text(DESCRIBED.replace("alt: Written", "decorative: true"))
    built = build_deck(spec)
    prs = Presentation(str(built.deck))
    for frame in [s for s in prs.slides[0].shapes if s.has_chart]:
        named = frame._element.nvGraphicFramePr.cNvPr
        named.remove(named.find(qn("a:extLst")))
    edited = built.deck.with_name("Described by hand.pptx")
    prs.save(str(edited))

    _, (slide,) = _drafted(edited)
    assert [{"alt", "decorative"} & entry["chart"].keys() for entry in slide["place"]] == [
        set()
    ] * 2


_BLUE = "card: {pair: accent-1, heading: Rope, body: Forty metres}"
_MARK = "icon: {name: shield, ink: accent-1}"


@pytest.mark.parametrize(
    ("body", "fill", "words", "read", "said"),
    [
        (_BLUE, "12161B", None, {"pair": "inverse"}, None),
        (_BLUE, None, "A8431C", {"pair": "accent-1"}, None),
        (_BLUE, "ABCDEF", None, {}, "its plate was filled ABCDEF; name a pair"),
        ("panel: {pair: accent-1}", "bg1", None, {"pair": "page"}, None),
        ("panel: {pair: accent-1}", "tx1", None, {}, "its plate was filled 000000; name a pair"),
        (_MARK, "0F6E63", None, {"ink": "accent-2"}, None),
        (_MARK, "bg1", None, {"ink": "page"}, None),
        (_MARK, "ABCDEF", None, {}, "it was filled ABCDEF; name an ink"),
    ],
    ids=[
        "card",
        "card-words-only",
        "card-no-pair",
        "panel-theme-colour",
        "panel-no-pair",
        "icon",
        "icon-theme-colour",
        "icon-no-role",
    ],
)
def test_a_plate_or_an_icon_filled_by_hand_is_named_over_its_spec(
    tmp_path, body, fill, words, read, said
):
    spec = f"theme: base\ntitle: T\nout: out/T.pptx\n---\ntitle: T\nplace:\n  - {body}\n"
    deck = _built(tmp_path, spec + "    at: {cols: full, rows: top-half}\n")
    prs, shapes = _shapes(deck, "s1.p1.")
    if fill is not None:
        paint(shapes[0]._element.spPr, fill)
    for shape in shapes if words is not None else ():
        paint_words(shape._element, words)
    prs.save(str(deck))
    text, (slide,) = _drafted(deck)
    ((component, wrote),) = yaml.safe_load(body).items()
    kept = {k: v for k, v in wrote.items() if k not in ("pair", "ink")}
    assert _entry(slide, component)[component] == kept | read
    remark = f"\n# s1.p1.{component}: {said}\n"
    assert remark in text if said else "; name a" not in text


_LETTERED = """theme: base
title: Lettered
out: out/Lettered.pptx
---
title: Words on a picture
background: page
place:
  - at: {cols: left-half}
    image: {src: pale.png, alt: A pale field, SCRIM over: [Words on it]}
"""


def _relettered(tmp_path, *, scrim: str = "", edit: bool = True, alone: bool = False, gone=False):
    """The deck, its line retyped by hand, its sheet taken out, or its build left behind; and the
    ink the line has in it."""
    from PIL import Image

    Image.new("RGB", (800, 450), (250, 250, 245)).save(tmp_path / "pale.png")
    spec = tmp_path / "lettered.deck.yaml"
    spec.write_text(_LETTERED.replace("SCRIM ", scrim and f"scrim: {scrim}, "))
    prs, shapes = _shapes(build_deck(spec).deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    run = words.text_frame.paragraphs[0].runs[0]
    if edit:
        run.text = "Retyped"
    if gone:
        sheet = next(s for s in shapes if s.shape_type != 13 and s is not words)
        sheet._element.getparent().remove(sheet._element)
    home = tmp_path / ("elsewhere" if alone else "out")
    home.mkdir(exist_ok=True)
    deck = home / "Edited.pptx"
    prs.save(str(deck))
    return deck, str(run.font.color.rgb)


def _tried(deck) -> tuple[str, dict, dict[str, bytes]]:
    """As the command drafts it, with a build to ask."""
    trial = Trial(load_theme("base"))
    slides = harvest(deck, theme=load_theme("base"))
    drafted = draft_spec(slides, title="Draft", theme="base", tried=trial, letters=trial.letters)
    slide = list(yaml.safe_load_all(drafted.text))[1]
    return drafted.text, _entry(slide, "image")["image"], drafted.media


def _ink(text: str, media: dict[str, bytes]) -> list[str]:
    return Trial(load_theme("base")).letters(text, media)


def _look(deck) -> tuple[str, bool, str | None]:
    """The ink of the line on the picture, whether it glows, and its sheet's colour."""
    _, shapes = _shapes(deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    sheets = [s for s in shapes if s.shape_type != 13 and s is not words]
    glows = next(words._element.iter(qn("a:glow")), None) is not None
    ink = str(words.text_frame.paragraphs[0].runs[0].font.color.rgb)
    return ink, glows, str(sheets[0].fill.fore_color.rgb) if sheets else None


def _rebuilt(tmp_path, text: str, media: dict[str, bytes]):
    home = tmp_path / "rebuilt"
    for name, blob in media.items():
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_bytes(blob)
    (home / "draft.deck.yaml").write_text(text)
    return build_deck(home / "draft.deck.yaml").deck


@pytest.mark.parametrize("edit", [True, False], ids=["retyped", "untouched"])
@pytest.mark.parametrize(
    "scrim",
    ["{pair: page}", "{pair: inverse, opacity: 0.6}", "{opacity: 0.6}", "false"]
    + ["{glow: true}", "{glow: true, pair: inverse}"],
)
def test_words_on_a_picture_keep_what_their_spec_asks_for(tmp_path, scrim, edit):
    deck, _ = _relettered(tmp_path, scrim=scrim, edit=edit)
    text, image, media = _tried(deck)
    assert image["scrim"] == yaml.safe_load(scrim)
    assert image["over"] == ["Retyped" if edit else "Words on it"]
    assert "its scrim is" not in text
    assert _look(_rebuilt(tmp_path, text, media)) == _look(deck)


def test_a_gradient_over_a_retyped_line_is_left_out_and_its_pair_kept(tmp_path):
    scrim = "{pair: inverse, gradient: top}"
    text, image, media = _tried(_relettered(tmp_path, scrim=scrim)[0])
    assert image["scrim"] == {"pair": "inverse"}
    assert "# s1.p1.image: its scrim is not read back" in text
    assert _ink(text, media) == ["FFFFFF"]


@pytest.mark.parametrize("scrim", ["", "{}", "true"])
def test_a_retyped_line_on_the_default_sheet_is_drafted_with_no_scrim(tmp_path, scrim):
    deck, _ = _relettered(tmp_path, scrim=scrim)
    text, image, media = _tried(deck)
    assert "scrim" not in image
    assert _look(_rebuilt(tmp_path, text, media)) == _look(deck)


@pytest.mark.parametrize(
    ("scrim", "drafted", "look"),
    [
        ("", None, ("FFFFFF", False, "12161B")),
        ("{pair: page, opacity: 0.4}", {"pair": "page"}, ("1A1D21", False, "FFFFFF")),
        ("{glow: true}", {"glow": True}, ("1A1D21", False, None)),
        ("{glow: true, pair: inverse}", {"glow": True, "pair": "inverse"}, ("FFFFFF", True, None)),
        ("{pair: page}", {"pair": "page"}, ("1A1D21", False, None)),
    ],
    ids=["sheet", "light-sheet", "carried", "glow", "carried-sheetless"],
)
def test_the_look_of_a_line_on_a_picture_comes_back_from_the_file_alone(
    tmp_path, scrim, drafted, look
):
    deck, _ = _relettered(tmp_path, scrim=scrim, alone=True)
    assert _look(deck) == look
    text, image, media = _tried(deck)
    assert image.get("scrim") == drafted
    if look[2] != "FFFFFF":  # a light sheet solved afresh is none on a pale picture
        assert _look(_rebuilt(tmp_path, text, media)) == look
    assert _ink(text, media) == [look[0]]


_STACKED = """theme: base
title: Stacked
out: out/Stacked.pptx
---
place:
  - at: {box: {x: 10%, y: 15%, w: 80%, h: 50%}}
    anchor: bottom
    image: {src: SRC.png, alt: A field, LOOK over: [{text: Low water, rung: display}, {text: Small, rung: lead}]}
"""


def _set_as(deck) -> tuple:
    """The face, weight, size, spacing and gap of each line, whether it glows, and if a sheet lies
    under them."""
    _, shapes = _shapes(deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    lines = [
        (font.name, font.bold, font.size.pt, p.line_spacing, p.space_after)
        for p in words.text_frame.paragraphs
        for font in [p.runs[0].font]
    ]
    return lines, "a:glow" in words._element.xml, len(shapes) > 2


@pytest.mark.parametrize("how", ["alone", "retyped", "untouched"])
@pytest.mark.parametrize(
    ("src", "look", "alone", "beside"),
    [
        ("white", "", {}, {}),
        ("black", "", {}, {}),
        ("white", "mask: circle, ", {}, {}),
        ("white", "scrim: {gradient: bottom}, ", {}, {}),
        ("black", "scrim: {gradient: bottom}, ", {}, {}),
        ("white", "lettering: display, ", *({"lettering": "display"},) * 2),
        (
            *("black", "lettering: display, "),
            {"lettering": "display", "scrim": {"glow": True}},
            {"lettering": "display"},
        ),
        ("halves", "scrim: {glow: true}, ", *({"scrim": {"glow": True}},) * 2),
        (
            *("black", "scrim: {glow: true}, "),
            {"lettering": "display", "scrim": {"glow": True}},
            {"scrim": {"glow": True}},
        ),
    ],
    ids=lambda value: str(value).strip(", ") or "default",
)
def test_lines_on_a_picture_come_back_in_the_lettering_they_had(
    tmp_path, src, look, alone, beside, how
):
    """A mask and a fade are not read back, and the lines are still set as they were."""
    from PIL import Image

    halves = Image.new("RGB", (640, 360), "white")
    halves.paste("black", (0, 0, 120, 360))
    pictures = {"white": Image.new("RGB", (640, 360), "white"), "halves": halves}
    pictures.get(src, Image.new("RGB", (640, 360), "black")).save(tmp_path / f"{src}.png")
    spec = tmp_path / "stacked.deck.yaml"
    spec.write_text(_STACKED.replace("SRC", src).replace("LOOK ", look))
    deck = build_deck(spec).deck
    was = _set_as(deck)
    if how == "alone":
        (tmp_path / "elsewhere").mkdir()
        deck = deck.rename(tmp_path / "elsewhere" / deck.name)
    if how == "retyped":
        prs, shapes = _shapes(deck, "s1.p1.image#")
        words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
        words.text_frame.paragraphs[1].runs[0].text = "Smaller"
        prs.save(str(deck))
    text, image, media = _tried(deck)
    if how != "untouched":
        asked = {k: v for k, v in image.items() if k in ("lettering", "scrim", "mask")}
        assert asked == (alone if how == "alone" else beside)
    lines, glows, sheeted = _set_as(_rebuilt(tmp_path, text, media))
    assert (lines, glows) == was[:2]
    assert sheeted == was[2]


@pytest.mark.parametrize("how", ["alone", "beside", "retyped"])
@pytest.mark.parametrize(
    ("look", "kept"),
    [
        ("", False),
        ("lettering: plain, ", False),
        ("scrim: {glow: false}, ", False),
        ("lettering: display, ", True),
        ("scrim: {glow: true}, ", True),
    ],
)
def test_a_break_typed_by_hand_in_a_line_on_a_picture_is_kept_where_it_has_a_row(
    tmp_path, look, kept, how
):
    """Plain lines give a break no room, so there it is a space, as between any two words."""
    from PIL import Image

    halves = Image.new("RGB", (640, 360), "white")
    halves.paste("black", (0, 0, 120, 360))
    halves.save(tmp_path / "halves.png")
    spec = tmp_path / "stacked.deck.yaml"
    spec.write_text(_STACKED.replace("SRC", "halves").replace("LOOK ", look))
    deck = build_deck(spec).deck
    prs, shapes = _shapes(deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    first, second = words.text_frame.paragraphs[:2]
    first.runs[0].text = "Low"
    first.add_line_break()
    first._p.append(copy.deepcopy(first.runs[0]._r))
    first.runs[1].text = "water"
    if how == "retyped":
        second.runs[0].text = "Smaller"
    prs.save(str(deck))
    if how == "alone":
        (tmp_path / "elsewhere").mkdir()
        deck = deck.rename(tmp_path / "elsewhere" / deck.name)
    line = _tried(deck)[1]["over"][0]
    assert line["text"] == ("Low\nwater" if kept else "Low water")


@pytest.mark.parametrize("edited", [False, True], ids=["as-built", "a-break-typed"])
@pytest.mark.parametrize(
    ("look", "asked"),
    [("scrim: {glow: true}, ", {"glow": True}), ("scrim: false, ", None), ("", None)],
)
def test_a_glow_the_picture_did_not_need_is_asked_for_again(tmp_path, look, asked, edited):
    """Nothing drawn tells one from plain lines, so a build of the draft could lay a sheet."""
    from PIL import Image

    Image.new("RGB", (640, 360), "black").save(tmp_path / "night.png")
    spec = tmp_path / "night.deck.yaml"
    text = _STACKED.replace("SRC", "night").replace("LOOK ", look)
    was = "{text: Low water, rung: display}, {text: Small, rung: lead}"
    assert was in text
    spec.write_text(text.replace(was, "{text: Low water, rung: lead}"))
    deck = build_deck(spec).deck
    prs, shapes = _shapes(deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    assert "a:glow" not in words._element.xml
    assert ("glowUnneeded" in words._element.xml) is (asked is not None)
    if edited:
        words.text_frame.paragraphs[0].runs[0].text = "Low"
        words.text_frame.paragraphs[0].add_line_break()
        words.text_frame.paragraphs[0].add_run().text = "water"
    (tmp_path / "elsewhere").mkdir()
    alone = tmp_path / "elsewhere" / deck.name
    prs.save(str(alone))
    image = _tried(alone)[1]
    assert ("glow" in str(image.get("scrim"))) is (asked is not None)
    assert "lettering" not in image
    line = image["over"][0]
    assert line["text"] == ("Low water" if not edited else "Low\nwater" if asked else "Low water")


@pytest.mark.parametrize("version", ["0.19.0", "0.20.0"])
def test_a_link_over_a_break_an_older_build_drew_as_typed_is_drafted_as_typed(tmp_path, version):
    line = "See [the\ntables](https://example.com)"
    spec = tmp_path / "x.deck.yaml"
    slide = {"place": [{"at": {"cols": "full"}, "bullets": {"items": [line]}}]}
    spec.write_text(yaml.safe_dump_all([{"theme": "base", "out": "x.pptx"}, slide]))
    built = build_deck(spec, out=str(tmp_path / "x.pptx"))
    data = json.loads(built.manifest.read_text())
    data["deckwright"] = version
    built.manifest.write_text(json.dumps(data))
    drafted = draft_spec(harvest(built.deck), title="D", theme="base")
    items = list(yaml.safe_load_all(drafted.text))[1]["place"][0]["bullets"]["items"]
    assert items == [line if version == "0.20.0" else line.replace("[", "\\[")]


@pytest.mark.parametrize(
    ("look", "lines", "by_hand", "kept"),
    [
        ("", "{text: Low water, rung: display}, {text: Small, rung: lead}", True, False),
        ("", "Low water", True, False),
        ("scrim: {glow: true}, ", "Low water", False, True),
        (
            "scrim: {glow: true}, ",
            "{text: Low water at the foot of the wall, rung: lead}",
            False,
            True,
        ),
        ("scrim: {glow: true}, ", "{text: Small, rung: lead}, Low water", False, True),
        ("scrim: {glow: true}, ", "{text: Low water, rung: display}", True, True),
    ],
)
def test_a_glow_is_drafted_where_the_build_drew_it(tmp_path, look, lines, by_hand, kept):
    """One added by hand to plain lines would set them in display lettering."""
    from PIL import Image

    halves = Image.new("RGB", (640, 360), "white")
    halves.paste("black", (0, 0, 120, 360))
    halves.save(tmp_path / "halves.png")
    spec = tmp_path / "glowing.deck.yaml"
    was = "{text: Low water, rung: display}, {text: Small, rung: lead}"
    text = _STACKED.replace("SRC", "halves").replace("LOOK ", look)
    spec.write_text(text.replace(was, lines))
    deck = build_deck(spec).deck
    prs, shapes = _shapes(deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    if by_hand:
        for gone in list(words._element.iter(qn("a:effectLst"))):
            gone.getparent().remove(gone)
        for p in words.text_frame.paragraphs:
            glow(p, "FFFFFF", radius_pt=5, opacity=0.4)
    (tmp_path / "elsewhere").mkdir()
    alone = tmp_path / "elsewhere" / deck.name
    prs.save(str(alone))
    assert "a:glow" in words._element.xml
    image = _tried(alone)[1]
    assert ("glow" in image.get("scrim", ())) is kept
    assert "lettering" not in image


@pytest.mark.parametrize("edit", ["the smallest line deleted", "made bigger"])
def test_a_glow_the_build_drew_is_known_after_its_lines_were_edited(tmp_path, edit):
    from PIL import Image

    halves = Image.new("RGB", (640, 360), "white")
    halves.paste("black", (0, 0, 120, 360))
    halves.save(tmp_path / "halves.png")
    spec = tmp_path / "glowing.deck.yaml"
    text = _STACKED.replace("SRC", "halves").replace("LOOK ", "scrim: {glow: true}, ")
    was = "{text: Low water, rung: display}, {text: Small, rung: lead}"
    lines = "{text: Low water at the foot of the wall, rung: lead}, {text: Small, rung: caption}"
    assert was in text
    spec.write_text(text.replace(was, lines))
    prs, shapes = _shapes(build_deck(spec).deck, "s1.p1.image#")
    words = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    last = words.text_frame.paragraphs[-1]
    if edit == "made bigger":
        last.runs[0].font.size = Pt(20)
    else:
        last._p.getparent().remove(last._p)
    (tmp_path / "elsewhere").mkdir()
    alone = tmp_path / "elsewhere" / "glowing.pptx"
    prs.save(str(alone))
    assert "a:glow" in words._element.xml
    assert _tried(alone)[1]["scrim"]["glow"] is True


@pytest.mark.parametrize("whole", [True, False], ids=["whole", "a-word"])
def test_a_line_recoloured_by_hand_names_no_pair(tmp_path, whole):
    """In a colour neither pair has, so none would keep it."""
    deck, _ = _relettered(tmp_path, scrim="{pair: inverse}", alone=True)
    prs, shapes = _shapes(deck, "s1.p1.image#")
    line = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    p = line.text_frame.paragraphs[0]
    if not whole:
        p._p.append(copy.deepcopy(p.runs[0]._r))
    p.runs[0].font.color.rgb = RGBColor(0xC0, 0x10, 0x10)
    prs.save(str(deck))
    assert "scrim" not in _tried(deck)[1]


def test_a_picture_whose_lines_were_all_deleted_gets_no_sheet(tmp_path):
    deck, _ = _relettered(tmp_path, scrim="{glow: true, pair: inverse}")
    prs, shapes = _shapes(deck, "s1.p1.image#")
    line = next(s for s in shapes if s.has_text_frame and s.text_frame.text)
    line._element.getparent().remove(line._element)
    prs.save(str(deck))
    assert "scrim" not in _tried(deck)[1]


def test_a_sheet_deleted_by_hand_keeps_its_pair(tmp_path):
    deck, ink = _relettered(tmp_path, scrim="{pair: inverse, opacity: 0.6}", edit=False, gone=True)
    text, image, media = _tried(deck)
    assert image["scrim"] == {"pair": "inverse"}
    assert _ink(text, media) == [ink]


def _recoloured(tmp_path, field: str):
    """Letters set by hand, beside the build, in the ink of the other of the theme's two pairs."""
    from PIL import Image

    Image.new("RGB", (640, 360), "white").save(tmp_path / "pale.png")
    spec = tmp_path / "said.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Said\nout: out/Said.pptx\n---\ntitle: Said\nplace:\n"
        "  - at: {cols: full}\n    anchor: bottom\n    align: center\n"
        f"    image: {{src: pale.png, alt: A pale sky, {field}, over: [Tide]}}\n"
    )
    deck = build_deck(spec).deck
    prs, shapes = _shapes(deck, "s1.p1.image#")
    (run,) = [
        r for s in shapes if s.has_text_frame for p in s.text_frame.paragraphs for r in p.runs
    ]
    drew, other = str(run.font.color.rgb), {"1A1D21": "FFFFFF", "FFFFFF": "1A1D21"}
    run.font.color.rgb = RGBColor.from_string(other[drew])
    prs.save(str(deck))
    return deck, drew, other[drew]


@pytest.mark.parametrize("said", ["crop: 1:1", "mask: circle", "tone: [ink, page]"])
def test_a_colour_a_build_would_change_is_kept_whatever_else_the_spec_says(tmp_path, said):
    deck, _, ink = _recoloured(tmp_path, said)
    text, image, media = _tried(deck)
    assert image["scrim"] == {"pair": "page"} and _ink(text, media) == [ink] == ["1A1D21"]


@pytest.mark.parametrize(
    ("scrim", "kept"),
    [
        ("true", {"pair": "page"}),
        ("yes", {"pair": "page"}),
        ("{}", {"pair": "page"}),
        ("{opacity: auto}", {"opacity": "auto", "pair": "page"}),
        ("{gradient: none}", {"gradient": "none", "pair": "page"}),
        ("{glow: true}", {"glow": True, "pair": "inverse"}),
        ("false", None),
        ("no", None),
        ("{pair: page}", None),
        ("{opacity: 0.4}", None),
        ("{opacity: auto, gradient: bottom}", None),
    ],
)
def test_a_colour_is_kept_where_the_scrim_leaves_it_to_the_build(tmp_path, scrim, kept):
    deck, drew, ink = _recoloured(tmp_path, f"scrim: {scrim}")
    text, image, media = _tried(deck)
    assert _ink(text, media) == [ink if kept else drew]
    if kept:
        assert image["scrim"] == kept


def test_a_slide_the_build_refuses_is_drafted_with_its_letters_as_read(tmp_path):
    deck, _ = _relettered(tmp_path, scrim="{glow: true, pair: inverse}", alone=True)
    refusing = draft_spec(harvest(deck), title="Draft", theme="base", letters=lambda *_: [])
    slide = list(yaml.safe_load_all(refusing.text))[1]
    assert _entry(slide, "image")["image"]["scrim"] == {"glow": True}


@pytest.mark.parametrize("beside", [True, False], ids=["beside-its-build", "the-file-alone"])
def test_a_chart_label_between_asterisks_is_drawn_as_written_and_comes_back(tmp_path, beside):
    spec = tmp_path / "labels.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Labels\nout: out/Labels.pptx\n---\ntitle: Labels\nplace:\n"
        "  - at: {cols: full}\n    chart:\n      kind: column\n"
        "      data: [{category: '*Q1*', values: {'*North*': 1, South: 3}}, {category: Q2, values: {'*North*': 2, South: 3}}]\n"
    )

    def shown(deck):
        (chart,) = [s.chart for s in Presentation(str(deck)).slides[0].shapes if s.has_chart]
        return list(chart.plots[0].categories), [s.name for s in chart.plots[0].series]

    deck = build_deck(spec).deck
    assert shown(deck) == (["*Q1*", "Q2"], ["*North*", "South"])
    if not beside:
        deck = Path(shutil.copy(deck, tmp_path / "Alone.pptx"))
    again = tmp_path / "again.deck.yaml"
    again.write_text(draft_spec(harvest(deck), title="Again", theme="base").text)
    assert shown(build_deck(again, out=tmp_path / "again.pptx").deck) == shown(deck)


_STARRED = """theme: base
title: Starred
out: out/Starred.pptx
---
title: Words an older build drew as typed
place:
  - at: {cols: left-half, rows: {from: 0, to: 5}}
    card: {heading: Say *this* now, body: Or *that*}
  - at: {cols: right-half, rows: {from: 0, to: 5}}
    table: {header: [Name, Says], rows: [[A, "*yes* or no"], [B, "4 * 5"], [C, '\\*so\\*'], [D, "*so*"]]}
  - at: {cols: left-half, rows: {from: 6, to: 11}}
    code: {heading: In *C*, text: "a = *b* + c"}
  - at: {cols: right-half, rows: {from: 6, to: 11}}
    chart:
      kind: column
      data: [{category: "*Q1*", value: 1}, {category: '\\*Q2', value: 2}]
"""


@pytest.mark.parametrize(
    ("version", "drew"),
    [
        ("0.19.0", "as typed"),
        ("0.9.2", "as typed"),
        ("0.20.0", "bold"),
        ("1.0.0", "bold"),
        ("0.0.0.dev0", "bold"),
        ("a branch", "bold"),
        (20, "bold"),
    ],
)
def test_asterisks_an_older_build_drew_are_escaped_and_a_later_ones_are_not(
    tmp_path, version, drew
):
    spec = tmp_path / "starred.deck.yaml"
    spec.write_text(_STARRED)
    built = build_deck(spec)
    data = json.loads(built.manifest.read_text())
    data["deckwright"] = version
    built.manifest.write_text(json.dumps(data))
    text = draft_spec(harvest(built.deck), title="Draft", theme="base").text
    slide = list(yaml.safe_load_all(text))[1]
    card, table = _entry(slide, "card")["card"], _entry(slide, "table")["table"]
    code, chart = _entry(slide, "code")["code"], _entry(slide, "chart")["chart"]
    this, that = ("\\*this\\*", "\\*that\\*") if drew == "as typed" else ("*this*", "*that*")
    assert (card["heading"], card["body"]) == (f"Say {this} now", f"Or {that}")
    yes = "\\*yes\\*" if drew == "as typed" else "*yes*"
    so = "\\\\*so\\\\*" if drew == "as typed" else "\\*so\\*"  # one backslash was words
    read = "\\*so\\*" if drew == "as typed" else "*so*"
    assert table["rows"] == [["A", f"{yes} or no"], ["B", "4 * 5"], ["C", so], ["D", read]]
    assert code["heading"] == ("In \\*C\\*" if drew == "as typed" else "In *C*")
    assert code["text"] == "a = *b* + c" and chart["data"][0]["category"] == "*Q1*"
    assert chart["data"][1]["category"] == "\\*Q2"


@pytest.mark.parametrize("version", [None, "a branch", "0.0.0.dev0", "0.19", 19])
@pytest.mark.parametrize("words", ["Say *this* now", "\\*so\\*"])
def test_asterisks_drawn_as_typed_are_escaped_where_the_manifest_names_no_release(
    tmp_path, version, words
):
    shown = words.replace("\\*", "\\\\*") if "\\" in words else "Say \\*this\\* now"
    head = "theme: base\ntitle: Odd\nout: out/Odd.pptx\n---\ntitle: Words\nplace:\n"
    at = "  - at: {cols: left-half, rows: {from: 0, to: 5}}\n"
    spec = tmp_path / "odd.deck.yaml"
    spec.write_text(f"{head}{at}    card: {{heading: '{shown}', body: Plain}}\n")
    built = build_deck(spec)
    typed = f"{head}{at}    card: {{heading: '{words}', body: Plain}}\n"
    (kept,) = (built.deck.parent / ".build").glob("*.deck.yaml")
    kept.write_text(typed)  # what a build that read no asterisks leaves beside this same file
    data = json.loads(built.manifest.read_text())
    data["spec_hash"] = hashlib.sha256(typed.encode()).hexdigest()[:16]
    del data["deckwright"]
    if version is not None:
        data["deckwright"] = version
    built.manifest.write_text(json.dumps(data))
    text = draft_spec(harvest(built.deck), title="Draft", theme="base").text
    card = _entry(list(yaml.safe_load_all(text))[1], "card")["card"]
    assert (card["heading"], card["body"]) == (shown, "Plain")


def test_an_escaped_asterisk_is_not_escaped_twice_where_the_manifest_names_no_release(tmp_path):
    spec = tmp_path / "odd.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: Odd\nout: out/Odd.pptx\n---\ntitle: Words\nplace:\n"
        "  - at: {cols: left-half, rows: {from: 0, to: 5}}\n"
        "    card: {heading: 'Say \\*this\\* now', body: Plain}\n"
    )
    built = build_deck(spec)
    data = json.loads(built.manifest.read_text())
    data["deckwright"] = "a branch"
    built.manifest.write_text(json.dumps(data))
    text = draft_spec(harvest(built.deck), title="Draft", theme="base").text
    assert _entry(list(yaml.safe_load_all(text))[1], "card")["card"]["heading"] == (
        "Say \\*this\\* now"
    )
