"""`docs/start.md` is read in place of the long pages, so what it says fits, lists and
prints is held to the code."""

from __future__ import annotations

import json
import pathlib
import re

import pytest
from PIL import Image

from deckwright.charts.native import _CHART_TYPES
from deckwright.compile import build_deck
from deckwright.errors import LayoutError
from deckwright.spec._place import PLACEMENT_FIELDS
from deckwright.theme.load import load_theme
from deckwright.utils.spans import COL_SPANS, ROW_SPANS
from tests.test_docs import _shipped

PAGE = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "start.md").read_text()
SNIPPETS = dict(re.findall(r"^\| `(\w+)` \|.*\| `(\w+: \{.*\})` \|$", PAGE, re.M))
FITS = {
    row[0]: [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", row[1])]
    for row in re.findall(r"^\| (.+?) \| (.+?) \|$", PAGE.split("## How much fits")[1], re.M)
}
_WORDS = (
    "The night train leaves at nine and reaches the coast before the shops open so nobody loses "
    "a working day to the trip and the fare is lower than a flight with a hotel at the far end "
)


def _text(count: int) -> str:
    """``count`` characters of ordinary English."""
    said = (_WORDS * (count // len(_WORDS) + 1))[:count]
    return f"{said[:-1]}s" if said.endswith(" ") else said


def _build(tmp_path, place, **slide) -> dict:
    """The first slide's recorded boxes, by name."""
    spec = tmp_path / "s.deck.yaml"
    spec.write_text(f"theme: base\n---\n{json.dumps({'title': 'T', **slide, 'place': place})}\n")
    built = build_deck(spec, out=tmp_path / "s.pptx")
    shapes = json.loads(built.manifest.read_text())["slides"][0]["shapes"]
    return {s["name"]: s["box"] for s in shapes}


def test_it_is_short():
    assert len(PAGE.encode()) <= 10_000


def test_it_names_every_component_and_every_place():
    assert set(_shipped()) - set(SNIPPETS) == set()
    places = PAGE.split("## Places")[1].split("\n## ")[0]
    assert [n for n in (*COL_SPANS, *ROW_SPANS) if f"`{n}`" not in places] == []


def _named(text: str) -> list[str]:
    return re.findall(r"`([\w-]+):?[^`]*`", text)


def test_what_it_lists_is_what_there_is():
    base = load_theme("base")
    places = dict(re.findall(r"^\| `(cols|rows):`[^|]*\| (.+) \|$", PAGE, re.M))
    assert _named(places["cols"]) == list(COL_SPANS)
    assert _named(places["rows"]) == list(ROW_SPANS)
    beside = re.search(r"Beside them it can take (.+?)\. ", PAGE, re.S).group(1)
    assert {*_named(beside), "at"} == set(PLACEMENT_FIELDS)
    rungs = re.search(r"`rung:` a size, from (.+?)\.\n", PAGE, re.S).group(1)
    assert set(_named(rungs)) == set(base.ramp)
    accents = [n for n in base.palette.pairs if n.startswith("accent-")]
    assert f"# page, surface, inverse, {accents[0]} to {accents[-1]}\n" in PAGE
    assert f"is {base.grid.columns} columns by {base.grid.rows} rows" in PAGE
    assert f"One of {len(_CHART_TYPES)} editable charts" in PAGE


@pytest.mark.parametrize("name", SNIPPETS)
def test_the_least_a_component_takes_builds(name, tmp_path):
    (tmp_path / "notes.md").write_text("# Notes\n\nA line.\n")
    (tmp_path / "demo.mp4").write_bytes(b"\0" * 64)
    for picture in ("harbour.jpg", "demo.png"):
        Image.new("RGB", (160, 90), "navy").save(tmp_path / picture)
    ends = (
        "- {at: {cols: left-third, rows: top-third}, id: a, card: {heading: A}}\n"
        "- {at: {cols: right-third, rows: top-third}, id: b, card: {heading: B}}\n"
    )
    at = f"{ends}- " if name == "connector" else "- at: {cols: full}\n  "
    spec = tmp_path / "s.deck.yaml"
    spec.write_text(f"theme: base\n---\ntitle: T\nplace:\n{at}{SNIPPETS[name]}\n")
    assert build_deck(spec, out=tmp_path / "s.pptx").slides == 1


_FULL = {"cols": "full"}
_THIRD = {"cols": "left-third", "rows": "top-half"}
_HALF = {"cols": "left-half", "rows": "top-half"}
_REFUSED = {
    "`bullets`": [lambda n: (_FULL, "bullets", {"items": ["A short line"] * n})],
    "`callouts`": [
        lambda n: (_FULL, "callouts", {"items": [{"head": "A name", "body": _text(60)}] * n}),
        lambda n: (_FULL, "callouts", {"items": [{"head": "A name", "body": _text(190)}] * n}),
    ],
    "`table`": [
        lambda n: (_FULL, "table", {"header": ["Route", "Fare"], "rows": [["Paris", "89"]] * n})
    ],
    "`code`": [
        lambda n: (_FULL, "code", {"lines": ["x" * 95] * n}),
        lambda n: (_FULL, "code", {"lines": ["x" * n] * 16}),
    ],
    "`card`, a third wide and half the band tall": [
        lambda n: (_THIRD, "card", {"heading": "A name", "body": _text(n)})
    ],
    "`card`, half wide and half the band tall": [
        lambda n: (_HALF, "card", {"heading": "A name", "body": _text(n)})
    ],
    "`prose`, the whole band": [lambda n: (_FULL, "prose", {"paragraphs": [_text(n)]})],
}
_FLOW = "`flow`, across"
_LINES = {
    "A title, full width": None,
    "`chrome: statement`": None,
    "`prose` at `display`, full width": "display",
    "`prose` at `hero`, full width": "hero",
}


def test_every_figure_on_the_page_is_tried():
    assert set(FITS) - {"", "---"} == {*_REFUSED, *_LINES, _FLOW}


def _more(count: int) -> int:
    return -(-count * 5 // 4)


@pytest.mark.parametrize("row", _REFUSED)
def test_what_fits_builds_and_a_quarter_more_is_refused(row, tmp_path):
    cases = _REFUSED[row]
    figures = [n for n in FITS[row] if n > 2]
    assert len(figures) == len(cases)
    for count, make in zip(figures, cases, strict=True):
        at, component, body = make(count)
        _build(tmp_path, [{"at": at, component: body}])
        at, component, body = make(_more(count))
        with pytest.raises(LayoutError, match=component):
            _build(tmp_path, [{"at": at, component: body}])


def test_a_flow_takes_the_words_it_says(tmp_path):
    figures = FITS[_FLOW]
    for steps, letters in zip(figures[:4], figures[4:], strict=True):

        def flow(word: str, count: int = steps) -> list:
            heads = [{"head": word}, *[{"head": "Go"}] * (count - 1)]
            return [{"at": _FULL, "flow": {"items": heads}}]

        _build(
            tmp_path,
            flow({12: "Confirmation", 8: "Customer", 6: "Review", 4: "Plan"}[letters]),
        )
        with pytest.raises(LayoutError, match="flow"):
            _build(tmp_path, flow("Recommendations"[: _more(letters)]))


def _depth(row: str, count: int, tmp_path) -> float:
    """How deep a line of ``count`` characters is set."""
    if rung := _LINES[row]:
        prose = {"paragraphs": [_text(count)], "rung": rung}
        return _build(tmp_path, [{"at": _FULL, "prose": prose}])["s1.p1.prose#1"]["h"]
    if row == "A title, full width":
        return _build(tmp_path, [], title=_text(count))["s1.chrome.title"]["h"]
    # The statement's own frame is a fixed depth, so its line is set in one as wide.
    wide = _build(tmp_path, [], chrome="statement")["s1.chrome.title"]["w"] / 13.333
    box = {"x": "0%", "y": "0%", "w": f"{wide:.2%}", "h": "auto"}
    chrome = {"title": {"at": {"box": box}, "rung": "display"}}
    return _build(tmp_path, [], title=_text(count), chrome=chrome)["s1.chrome.title"]["h"]


@pytest.mark.parametrize("row", _LINES)
def test_a_line_holds_what_it_says_and_a_quarter_more_wraps(row, tmp_path):
    (count,) = FITS[row]
    one = _depth(row, 5, tmp_path)
    assert _depth(row, count, tmp_path) == one
    assert _depth(row, _more(count), tmp_path) > one * 1.5
