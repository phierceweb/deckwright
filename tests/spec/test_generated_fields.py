"""Generated decks using `hide:`, `numbers:`, `caption:` and a theme's `chrome: number:`, each
value valid or not, run through every reader.

The contract: a deck is refused with deckwright's own error, or it builds and `extract`, `diff`
and `qa` read it. One that builds reads back as it was written: the slides hidden, the deck
numbered, each caption's words.
"""

from __future__ import annotations

import random
import re
from pathlib import Path

import pytest
import yaml
from PIL import Image
from pptx import Presentation

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.errors import LayoutError, SpecError, ThemeError
from deckwright.layouts.chrome import is_number
from deckwright.qa.runner import run_qa
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
import deckwright.theme

_CLEAN = (SpecError, LayoutError, ThemeError)
_SEEDS = range(40)
_DECKS = 30
_BASE = Path(deckwright.theme.__file__).parent / "builtin" / "base.yaml"
_YES = "@@yes@@"
_OFF = "@@off@@"
_WRONG = (
    None,
    0,
    1,
    2,
    -1,
    1.5,
    "",
    " ",
    "true",
    "false",
    "0",
    [],
    [1],
    {},
    {"a": 1},
    "[bad](javascript:alert(1))",
    _YES,
    _OFF,
)
# Each caption, and the words a reader sees of it.
_WORDS = {
    "Source: the 2025 survey": "Source: the 2025 survey",
    "Source: [filings](https://example.com/filings), restated": "Source: filings, restated",
    "Ünïcødé 漢字 and a long line " * 6: ("Ünïcødé 漢字 and a long line " * 6).strip(),
    "Two\nlines": "Two lines",
    "x" * 400: "x" * 400,
    42: "42",
    3.5: "3.5",
    "<b>bold</b> & more": "<b>bold</b> & more",
}
_KINDS = (
    "column",
    "bar",
    "line",
    "pie",
    "area-stacked",
    "radar",
    "doughnut",
    "xy-scatter",
    "bubble",
)
_UNREAD = ("xy-scatter", "bubble")
_ROWS = [{"category": f"Q{n}", "value": n * 7} for n in range(1, 5)]
_XY = [{"x": n, "y": n * 3} for n in range(1, 5)]
_BUBBLE = [{"x": n, "y": n * 3, "size": n} for n in range(1, 4)]
_HEIGHTS = (
    None,
    None,
    None,
    "top-half",
    "top-third",
    "top-two-thirds",
    {"from": 0, "to": 1},
    {"from": 0, "to": 2},
)


_TAKEN = (True, False, _YES, _OFF, None)


def _flag(rng: random.Random):
    """Mostly a value the field takes; one time in twenty, anything."""
    if rng.random() < 0.05:
        return rng.choice(_WRONG)
    return rng.choice(_TAKEN[:4])


def _caption(rng: random.Random):
    if rng.random() < 0.05:
        return rng.choice(_WRONG)
    return rng.choice(tuple(_WORDS))


def _chart(rng: random.Random) -> dict:
    kind = rng.choice(_KINDS)
    data = _BUBBLE if kind == "bubble" else _XY if kind == "xy-scatter" else _ROWS
    block: dict = {"kind": kind, "alt": "Rising", "data": [dict(r) for r in data]}
    if rng.random() < 0.8:
        block["caption"] = _caption(rng)
    return block


def _table(rng: random.Random) -> dict:
    rows = [[f"R{n}", f"{n}%"] for n in range(rng.randint(1, 9))] or [["A", "1"]]
    block: dict = {"header": ["Region", "Share"], "rows": rows}
    if rng.random() < 0.8:
        block["caption"] = _caption(rng)
    return block


def _placement(rng: random.Random, cols: str) -> dict:
    at: dict = {"cols": cols}
    if (rows := rng.choice(_HEIGHTS)) is not None:
        at["rows"] = rows
    roll = rng.random()
    if roll < 0.35:
        out = {"at": at, "chart": _chart(rng)}
    elif roll < 0.7:
        out = {"at": at, "table": _table(rng)}
    else:
        out = {"at": at, "card": {"heading": "Held"}, "morph": str(cols)}
    if rng.random() < 0.2:
        out["align"] = rng.choice(("left", "center", "right"))
    return out


def _slide(rng: random.Random, n: int, ids: list[str], morphs: list) -> dict:
    slide: dict = {"id": f"s{n}"}
    ids.append(f"s{n}")
    if rng.random() < 0.8:
        slide["title"] = f"Slide {n}"
    if rng.random() < 0.5:
        slide["hide"] = _flag(rng)
    if rng.random() < 0.3:
        slide["background"] = rng.choice(("inverse", "accent-1", {"image": "noise.png"}))
    if "title" in slide and rng.random() < 0.15:
        slide["chrome"] = rng.choice(("side", "statement"))
    if rng.random() < 0.3:
        slide["transition"] = "morph"
    if rng.random() < 0.2:
        slide["animate"] = rng.choice(("by_category", "by_series", "none"))
    cols = rng.choice((["full"], ["left-half", "right-half"], [{"from": 0, "to": 3}], []))
    slide["place"] = [_placement(rng, c) for c in cols]
    if morphs and rng.random() < 0.3:
        slide["carry"] = "previous"
        slide["place"] = [p for p in slide["place"] if "morph" not in p]
        slide["place"] = [p for p in slide["place"] if p["at"]["cols"] not in morphs]
    morphs[:] = [p["at"]["cols"] for p in slide["place"] if "morph" in p] or (
        morphs if slide.get("carry") else []
    )
    if len(ids) > 1 and slide["place"] and rng.random() < 0.2:
        slide["place"][0]["goto"] = rng.choice(ids[:-1])
    return slide


def _pick(rng: random.Random, good: tuple, bad: tuple):
    return rng.choice(bad) if rng.random() < 0.1 else rng.choice(good)


def _number(rng: random.Random):
    """A theme's ``chrome: number:``, each key one time in ten a value it refuses."""
    if rng.random() < 0.05:
        return rng.choice(_WRONG)
    cfg: dict = {}
    if rng.random() < 0.5:
        cfg["at"] = _pick(
            rng,
            (
                {"cols": "right-half"},
                {"cols": {"from": 10, "to": 12}},
                {"box": {"x": "90%", "y": "93%", "w": "8%", "h": f"{rng.randint(1, 7)}%"}},
                {"box": {"x": "2%", "y": "2%", "w": "5%", "h": "auto"}},
                {"cols": "left-half", "rows": "top-half"},
            ),
            (
                {"box": {"x": "2%", "y": "2%", "w": "5%"}},
                "bottom",
                {"nope": 1},
                {"rows": "top-half"},
            ),
        )
    for key, good, bad in (
        ("align", ("left", "center", "right"), ("middle", 1)),
        ("rung", ("caption", "body", "title"), ("nope", 3)),
        ("ink", ("ink", "muted", "line", "accent-1"), ("nope", 5)),
    ):
        if rng.random() < 0.4:
            cfg[key] = _pick(rng, good, bad)
    if rng.random() < 0.03:
        cfg["anchor"] = "top"
    return cfg


def _yaml(value) -> str:
    return (
        yaml.safe_dump(value, sort_keys=False)
        .replace(f"'{_YES}'", "yes")
        .replace(f"'{_OFF}'", "off")
    )


def _deck(rng: random.Random, folder: Path) -> tuple[Path, dict, list[dict]]:
    theme = yaml.safe_load(_BASE.read_text())
    theme["name"] = "generated"
    if rng.random() < 0.6:
        theme["chrome"] = {"number": _number(rng)}
    theme_path = folder / "generated.yaml"
    theme_path.write_text(_yaml(theme))
    head: dict = {"theme": str(theme_path), "out": "x.pptx"}
    if rng.random() < 0.7:
        head["numbers"] = _flag(rng)
    ids: list[str] = []
    morphs: list = []
    slides = [_slide(rng, n, ids, morphs) for n in range(1, rng.randint(2, 6))]
    spec = folder / "x.deck.yaml"
    spec.write_text("".join(f"---\n{_yaml(doc)}" for doc in (head, *slides)))
    return spec, head, slides


def _shown(caption) -> str:
    """The words a reader sees of a caption the build took."""
    if isinstance(caption, str) and caption in _WORDS:
        return str(_WORDS[caption])
    return (
        {_YES: "yes", _OFF: "off"}.get(caption, str(caption))
        if isinstance(caption, str)
        else str(_WORDS.get(caption, caption))
    )


def _truthy(value) -> bool:
    return value is True or value == _YES


def _expected(head: dict, slides: list[dict]) -> tuple[set[int], bool, dict[int, list[str]]]:
    """What the generator wrote: the slides hidden, whether the deck is numbered, and each
    slide's caption words."""
    hidden = {n for n, s in enumerate(slides, start=1) if _truthy(s.get("hide"))}
    captions = {
        n: [
            _shown(body["caption"])
            for p in s.get("place") or []
            for body in (p.get("chart"), p.get("table"))
            if isinstance(body, dict) and body.get("caption") is not None
        ]
        for n, s in enumerate(slides, start=1)
    }
    return hidden, _truthy(head.get("numbers")), captions


def cases(tmp_path: Path, seed: int, decks: int):
    rng = random.Random(seed)
    Image.new("RGB", (64, 36), (40, 90, 160)).save(tmp_path / "noise.png")
    for turn in range(decks):
        yield turn, *_deck(rng, tmp_path)


def _read_every_way(deck: Path, theme: str) -> list:
    slides = harvest(deck)
    draft_spec(slides, title="x")
    read_back(deck)
    run_qa(deck, theme_path=theme, render=False)
    return slides


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_generated_deck_is_refused_cleanly_or_reads_back_as_written(tmp_path, seed):
    built = refused = 0
    for turn, spec, head, docs in cases(tmp_path, seed, _DECKS):
        try:
            deck = build_deck(str(spec)).deck
        except _CLEAN as e:
            refused += 1
            field = re.search(r"'(hide|numbers)' must be true or false", str(e))
            if field:
                values = (
                    [head.get("numbers")]
                    if field[1] == "numbers"
                    else [d.get("hide") for d in docs]
                )
                assert not all(any(v is t for t in _TAKEN) for v in values), (
                    f"seed {seed}, deck {turn}: {e}"
                )
            continue
        built += 1
        where = f"seed {seed}, deck {turn}:\n{spec.read_text()}"
        slides = _read_every_way(deck, head["theme"])
        hidden, numbered, captions = _expected(head, docs)
        written: dict[int, list[str]] = {n: [] for n in range(1, len(docs) + 1)}
        loose: dict[int, list[str]] = {n: [] for n in range(1, len(docs) + 1)}
        for n, d in enumerate(docs, start=1):
            for p in d.get("place") or []:
                for body in (p.get("chart"), p.get("table")):
                    if isinstance(body, dict) and (c := body.get("caption")) is not None:
                        words = " ".join(str({_YES: "yes", _OFF: "off"}.get(c, c)).split())
                        # extract reads no points back, so the chart is not drafted; its words are.
                        (loose if body.get("kind") in _UNREAD else written)[n].append(words)
        assert {s.index for s in slides if s.hidden} == hidden, where
        prs = Presentation(str(deck))
        frames = [any(is_number(sh.name) for sh in slide.shapes) for slide in prs.slides]
        assert frames == [numbered] * len(prs.slides), where
        text = draft_spec(slides, title="x").text
        drafted = [d for d in yaml.safe_load_all(text) if d]
        chunks = [" ".join(c.replace("'", "").split()) for c in text.split("\n---\n")]
        assert bool(drafted[0].get("numbers")) is numbered, where
        for index, doc in enumerate(drafted[1:], start=1):
            given = [
                " ".join(str(body["caption"]).split())
                for p in doc.get("place") or []
                for body in (p.get("chart"), p.get("table"))
                if isinstance(body, dict) and "caption" in body
            ]
            assert sorted(given) == sorted(written[index]), where
            assert all(words in chunks[index] for words in loose[index]), where
        for slide in prs.slides:
            index = prs.slides.index(slide) + 1
            words = [
                " ".join(sh.text_frame.text.split())
                for sh in slide.shapes
                if str(sh.name).endswith(".caption") and sh.has_text_frame
            ]
            assert sorted(words) == sorted(captions[index]), where
    assert built and refused, (built, refused)
