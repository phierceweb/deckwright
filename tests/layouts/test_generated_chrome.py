"""Generated slides: chrome lines, backdrops and placements at random, whose reading order and
title are known by construction.

A title over a placement is judged on its core, the patch by the frame's anchor and alignment
where its first letters must land. A placement near the frame but clear of the core decides
nothing, and either order passes.
"""

from __future__ import annotations

import random

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.qa.titles import check_slide_titles
from deckwright.spec.extract import harvest

_SEEDS = (1, 2, 3, 4, 5, 1000)
_SLIDES = 120
_FIELDS = ("kicker", "title", "subtitle")
_EMU = 914400
_TOUCH = 0.03  # inches: past the slack within which two boxes share only an edge
_CLEAR = 0.015  # inches: short of that slack, so a miss is one
_LINE = 0.1  # inches: what a straight line, which has no depth, is judged as
_BODIES = (
    {"panel": {"pair": "accent-1"}},
    {"panel": {"pair": "inverse"}},
    {"ellipse": {"pair": "accent-2"}},
    {"image": {"src": "noise.png", "decorative": True}},
    {"grid": {}},
    {"grid": {"show": "rows"}},
    {"swatches": {"roles": ["page", "line", "accent-1"]}},
    {"card": {"heading": "Held", "body": "words"}},
    {"bullets": {"items": ["One", "Two"]}},
    {"prose": {"paragraphs": ["A line of words."]}},
    {"equation": {"tex": "x^2"}},
    "level",
    "upright",
)


def _box(rng: random.Random, *, w: tuple[int, int], h: tuple[int, int]) -> dict:
    wide, deep = rng.randint(*w), rng.randint(*h)
    left, top = rng.randint(0, 100 - wide), rng.randint(0, 99 - deep)
    return {"box": {"x": f"{left}%", "y": f"{top}%", "w": f"{wide}%", "h": f"{deep}%"}}


def _body(rng: random.Random) -> dict:
    """A component, or a straight line from one point to another, wherever its box is."""
    body = rng.choice(_BODIES)
    if isinstance(body, dict):
        return body
    along, near, far = rng.uniform(0.05, 0.9), rng.uniform(0, 0.4), rng.uniform(0.5, 1)
    ends = [[near, along], [far, along]] if body == "level" else [[along, near], [along, far]]
    return {"connector": {"from": ends[0], "to": ends[1], "weight": rng.choice([1, 8])}}


def _line_style(rng: random.Random) -> dict:
    style: dict = {}
    roll = rng.random()
    if roll < 0.5:
        style["at"] = _box(rng, w=(40, 80), h=(25, 45))
        if rng.random() < 0.5:
            style["anchor"] = rng.choice(["top", "middle", "bottom"])
    elif roll < 0.65:
        style["at"] = {"cols": rng.choice(["left-half", "right-half"])}
    if rng.random() < 0.5:
        style["align"] = rng.choice(["left", "center", "right"])
    return style


def _slide(rng: random.Random, number: int) -> dict:
    slide: dict = {}
    for name, share in zip(_FIELDS, (0.5, 0.85, 0.5), strict=True):
        if rng.random() < share:
            slide[name] = f"{name.title()} {number}" + " and more words" * rng.choice([0, 0, 2])
    roll = rng.random()
    if roll < 0.1 and slide:
        slide["chrome"] = "statement"
    elif roll < 0.7:
        styles = {name: _line_style(rng) for name in _FIELDS if name in slide}
        slide["chrome"] = {name: style for name, style in styles.items() if style}
    if not slide.get("chrome"):
        slide.pop("chrome", None)
    slide["background"] = rng.choice(["page", "page", "inverse", {"image": "noise.png"}])
    slide["place"] = [
        {"at": _box(rng, w=(20, 70), h=(25, 60)), "bleed": True, **_body(rng)}
        for _ in range(rng.choice([0, 1, 1, 2]))
    ]
    return slide


@pytest.fixture(scope="module", params=_SEEDS, ids=lambda seed: f"seed-{seed}")
def generated(request, tmp_path_factory):
    home = tmp_path_factory.mktemp("generated")
    Image.effect_noise((320, 180), 120).convert("RGB").save(home / "noise.png")
    rng = random.Random(request.param)
    slides = [_slide(rng, n) for n in range(1, _SLIDES + 1)]
    head = {"theme": "base", "title": "G", "out": "out/G.pptx"}
    (home / "g.deck.yaml").write_text(yaml.safe_dump_all([head, *slides], allow_unicode=True))
    return slides, build_deck(home / "g.deck.yaml").deck


def _drawn(slide) -> list[tuple[str, tuple[float, ...] | None, object]]:
    """Every shape in the order the file holds it, an equation's fallback included."""
    rows = []
    for element in list(slide.shapes._spTree)[2:]:
        named = next(e for e in element.iter() if e.tag == qn("p:cNvPr"))
        spot = next((e for e in element.iter() if e.tag in (qn("a:xfrm"), qn("p:xfrm"))), None)
        box = None
        if spot is not None:
            off, ext = spot.find(qn("a:off")), spot.find(qn("a:ext"))
            edges = (off.get("x"), off.get("y"), ext.get("cx"), ext.get("cy"))
            left, top, wide, deep = (int(v) / _EMU for v in edges)
            across, down = max(0, _LINE - wide) / 2, max(0, _LINE - deep) / 2
            box = (left - across, top - down, wide + 2 * across, deep + 2 * down)
        rows.append((named.get("name"), box, element))
    return rows


def _core(box, element) -> tuple[float, ...]:
    """Where the frame's first letters must be, whatever the rest of the line does."""
    left, top, wide, deep = box
    em = int(next(element.iter(qn("a:r"))).find(qn("a:rPr")).get("sz")) / 7200
    align = next(element.iter(qn("a:p"))).find(qn("a:pPr")).get("algn")
    anchor = element.find(f".//{qn('a:bodyPr')}").get("anchor")
    x = {"l": left, "ctr": left + wide / 2 - em / 4, "r": left + wide - em / 2}[align]
    y = {"t": top + em / 4, "ctr": top + deep / 2 - em / 4, "b": top + deep - em * 0.9}[anchor]
    return x, y, em / 2, em / 2


def _touch(a, b, by: float = _TOUCH) -> bool:
    across = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    down = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return across > by and down > by


def _asked(spec: dict) -> list[tuple[float, ...]]:
    canvas = (13.333, 7.5, 13.333, 7.5)
    edges = [placement["at"]["box"].values() for placement in spec["place"]]
    return [tuple(int(v[:-1]) / 100 * c for v, c in zip(e, canvas, strict=True)) for e in edges]


def _parts(slide, number: int):
    """The slide's shapes split into backdrop, chrome and body, each with its place in order."""
    rows = [(at, *row) for at, row in enumerate(_drawn(slide))]
    backdrop = [r for r in rows if r[1].startswith(f"s{number}.bg")]
    chrome = [r for r in rows if r[1].startswith(f"s{number}.chrome")]
    body = [r for r in rows if r not in backdrop and r not in chrome]
    return backdrop, chrome, body


def test_no_placement_is_drawn_over_the_words_of_a_chrome_line(generated):
    _, deck = generated
    judged = 0
    for number, slide in enumerate(Presentation(str(deck)).slides, start=1):
        _, chrome, body = _parts(slide, number)
        for at, name, box, element in chrome:
            if name.endswith(".plate"):
                continue
            core = _core(box, element)
            under = [(z, what) for z, what, where, _ in body if where and _touch(where, core)]
            judged += len(under)
            assert [what for z, what in under if z > at] == [], f"slide {number}: over {name}"
    assert judged > 10


def test_chrome_clear_of_every_placement_is_read_first(generated):
    """Clear of the box each placement asked for as well as of what it drew."""
    slides, deck = generated
    judged = 0
    for number, slide in enumerate(Presentation(str(deck)).slides, start=1):
        _, chrome, body = _parts(slide, number)
        if not chrome or not body:
            continue
        boxes = [box for _, _, box, _ in body] + _asked(slides[number - 1])
        if None in boxes or any(_touch(a[2], b, _CLEAR) for a in chrome for b in boxes):
            continue
        judged += 1
        assert max(r[0] for r in chrome) < min(r[0] for r in body), f"slide {number}"
    assert judged > 2


def test_chrome_stays_over_the_backdrop_whole_and_in_order(generated):
    _, deck = generated
    for number, slide in enumerate(Presentation(str(deck)).slides, start=1):
        backdrop, chrome, _ = _parts(slide, number)
        places = [r[0] for r in chrome]
        assert places == list(range(min(places, default=0), min(places, default=0) + len(places)))
        assert all(r[0] < place for r in backdrop for place in places)
        frames = [r[1] for r in chrome if not r[1].endswith(".plate")]
        assert [r[1] for r in chrome][-len(frames) or None :] == frames  # plates under the words


def test_each_title_is_the_slides_one_placeholder_and_reads_back_as_written(generated):
    slides, deck = generated
    prs = Presentation(str(deck))
    untitled = {f.slide for f in check_slide_titles(deck) if f.severity.value == "warn"}
    read = harvest(deck)
    for number, (spec, slide) in enumerate(zip(slides, prs.slides, strict=True), start=1):
        marks = [s for s in slide.shapes if s.is_placeholder]
        assert len(marks) == ("title" in spec), f"slide {number}"
        assert (number in untitled) == ("title" not in spec), f"slide {number}"
        if "title" not in spec:
            continue  # a kicker stacked on a subtitle is set like a kicker on a title
        assert spec["title"] in marks[0].text_frame.text
        back = read[number - 1]
        assert [getattr(back, name) or "" for name in _FIELDS] == [
            spec.get(name, "") for name in _FIELDS
        ], f"slide {number}"
