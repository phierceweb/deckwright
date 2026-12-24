"""Generated decks using `hide:`, `numbers:`, `caption:`, `video:` and a theme's
`chrome: number:`, each value valid or not, run through every reader.

The contract: a deck is refused with deckwright's own error, or it builds and `extract`, `diff`,
`qa`, `beats.md` and `content.md` read it. One that builds reads back as it was written: the
slides hidden, the deck numbered, each caption's words, each movie's files, alternative text and
playback, what each chart and card icon says of itself, each table's cells and colours, the
language of every run. It is read from the file alone and beside its kept spec, and the draft of
either builds what the deck holds. A table, a plate or an icon recoloured after its build reads
back in its new colours.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
import yaml
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.conform.clip import write_clip
from deckwright.errors import LayoutError, SpecError, ThemeError
from deckwright.layouts.chrome import is_number
from deckwright.qa.runner import run_qa
from deckwright.spec.draft import Draft, draft_spec
from deckwright.spec.extract import SlideContent, harvest, render_markdown
import deckwright.spec._manifest
import deckwright.theme
from tests.recolour import filled, paint, paint_words, recolour, theme_hexes

# `conftest.py` turns this off, so that a deck is read from its file alone.
_KEPT = deckwright.spec._manifest.kept_placements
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
    *[None] * 12,
    "top-half",
    "top-third",
    "top-two-thirds",
    {"from": 0, "to": 1},
    {"from": 0, "to": 2},
)

with TemporaryDirectory() as _folder:
    _SECOND = write_clip(Path(_folder) / "second.mp4").read_bytes()
# Only `second.mp4` states how long it runs, which `play: auto` needs.
_CLIPS = {"clip.mp4": b"a clip", "Q&A.MOV": b"another", "second.mp4": _SECOND}
# The files each field of a `video:` may name, and those it is refused for naming.
_FILES = {
    "src": (tuple(_CLIPS), ("empty.mp4", "folder.mp4", "noise.png", "missing.mov")),
    "poster": (("noise.png", "still.jpg"), ("clip.mp4", "words.png", "missing.png")),
}

_CHART_BEATS = ("the chart's axes and gridlines", "one of the chart's parts")

# Pairs and roles of the `base` theme, by what a cell or a rule in them shows.
_PAIRS = {
    "page": ("FFFFFF", "1A1D21"),
    "page-muted": ("FFFFFF", "5F6672"),
    "surface": ("F2F4F7", "1A1D21"),
    "inverse": ("12161B", "FFFFFF"),
    "accent-1": ("1F5FA8", "FFFFFF"),
}
_EVERY_PAIR = _PAIRS | {
    "accent-2": ("0F6E63", "FFFFFF"),
    "accent-3": ("A8431C", "FFFFFF"),
    "accent-4": ("6A3FA0", "FFFFFF"),
}
# What a hand paints a cell with: each pair's fill, one no pair has, and the theme's own colours.
_LIGHTER = "accent1, lighter 80%"
_FILLS = (*(p[0] for p in _EVERY_PAIR.values()), "ABCDEF", "bg1", "tx1", "accent1", _LIGHTER)
_WORDS_BY_HAND = (None, None, "1A1D21", "5F6672", "bg1", "ABCDEF")
_UNNAMED = re.compile(r"^# s\S+\.table: its (\w+) was filled (\w{6}); name a \w+_pair$", re.M)
_ROLES = {"line": "E3E6EA", "muted": "5F6672", "ink": "1A1D21", "surface-ink": "1A1D21"}
_WEIGHTS = (0.5, 1, 1.25, 2, 3)
_RULES = ("rows", "header", "grid", "none")
_SIDES = ("left", "center", "right")

_ODD = 0.015  # how often a field holds something it may not take
_TAKEN = (True, False, _YES, _OFF, None)
_LANGS = ("en-GB", "en-GB", "fr", "no", "zh-Hant", "zh-TW", "zh-Hans", "ja", "ko")
_EAST_ASIAN = ("zh-Hant", "zh-TW", "zh-Hans", "ja", "ko")
# Words, and the script that decides their language: a fullwidth form takes either kind of tag.
_SAID = {
    "Revenue up": "latin",
    "季度收入": "han",
    "Q3 売上": "han",
    "とうきょう の 売上": "kana",
    "매출 2025": "hangul",
    "１２％": "wide",
    "Up １２％": "wide",
    "2025": "latin",
}
_PARTS = ({"from": 0, "to": 3}, {"from": 4, "to": 7}, {"from": 8, "to": 11})
# A colour for the theme's `line` role, and what an unwritten rule is drawn in on each ground.
_LINES = {
    None: {None: "5F6672", "inverse": "E3E6EA", "accent-1": "E3E6EA", "image": "E3E6EA"},
    "767676": {None: "767676", "inverse": "767676", "accent-1": "FFFFFF", "image": "767676"},
}
_LINE_WEIGHTS = (None, None, 0.75, 1.5)


def _flag(rng: random.Random):
    """Mostly a value the field takes; now and then, anything."""
    if rng.random() < _ODD:
        return rng.choice(_WRONG)
    return rng.choice(_TAKEN[:4])


def _lang(rng: random.Random):
    return rng.choice(_WRONG) if rng.random() < _ODD else rng.choice(_LANGS)


def _caption(rng: random.Random):
    if rng.random() < _ODD:
        return rng.choice(_WRONG)
    words = tuple(_WORDS)
    return (
        rng.choice(words)
        if rng.random() < 0.3
        else rng.choice([w for w in words if len(str(w)) < 60])
    )


def _words(rng: random.Random) -> str:
    return rng.choice(tuple(_SAID)) if rng.random() < 0.5 else "Held"


def _says(rng: random.Random) -> dict:
    """What a figure says of itself: words, a decorative mark, or nothing."""
    alts = (
        "Rising",
        "  Rising  fast ",
        "Two\nlines",
        "Q&A <now>",
        "[Sales](https://a.example) up",
        42,
    )
    return rng.choice(({"alt": rng.choice(alts)}, {"decorative": True}, {}))


def _card(rng: random.Random) -> dict:
    icon = {"icon": "target", **_says(rng)} if rng.random() < 0.5 else {}
    ghost = {"ghost": "shield"} if rng.random() < 0.3 else {}
    return {"heading": _words(rng), **icon, **ghost}


def _cells(rng: random.Random, columns: int, *, whole: bool = False) -> list:
    """A row of ``columns`` columns, or a wider cell across all of them."""
    if whole and columns > 1 and rng.random() < 0.1:
        return [{"text": _words(rng), "across": columns}]
    row: list = [rng.choice((_words(rng), "7%", 12, "", None)) for _ in range(columns)]
    if columns > 1 and rng.random() < 0.2:
        given = {"pair": rng.choice(list(_PAIRS))} if rng.random() < 0.6 else {"emphasis": True}
        row[rng.randrange(columns)] = {"text": _words(rng), **given}
    if all(_cell(c) == "" for c in row):
        row[0] = "Held"
    return row


def _cell(value) -> str:
    """A cell's words as the file holds them."""
    value = value.get("text") if isinstance(value, dict) else value
    return "" if value is None else str(value)


def _grid(table: dict) -> list[list[str]]:
    """Every cell of a table as the file holds it, the ones a wider or taller cell covers empty."""
    rows = [*([table["header"]] if table.get("header") else []), *table["rows"]]
    rows += [table["total"]] if "total" in table else []
    width = max(sum(c.get("across", 1) if isinstance(c, dict) else 1 for c in r) for r in rows)
    out: list[list[str]] = [[""] * width for _ in rows]
    covered: set[tuple[int, int]] = set()
    for r, row in enumerate(rows):
        at = 0
        for cell in row:
            while (r, at) in covered:
                at += 1
            out[r][at] = _cell(cell)
            reach = cell if isinstance(cell, dict) else {}
            covered |= {
                (r + down, at + across)
                for down in range(reach.get("down", 1))
                for across in range(reach.get("across", 1))
            }
    return out


def _chart(rng: random.Random) -> dict:
    kind = rng.choice(_KINDS)
    data = _BUBBLE if kind == "bubble" else _XY if kind == "xy-scatter" else _ROWS
    block: dict = {"kind": kind, "data": [dict(r) for r in data]}
    block |= _says(rng)
    if rng.random() < 0.8:
        block["caption"] = _caption(rng)
    return block


def _table(rng: random.Random) -> dict:
    columns = rng.choice((1, 2, 2, 2, 3))
    rows = [_cells(rng, columns, whole=True) for _ in range(rng.choice((1, 1, 2, 3, 4)))]
    if columns > 1 and len(rows) > 1 and rng.random() < 0.15:
        at = rng.randrange(len(rows) - 1)
        rows[at] = [{"text": "Both", "down": 2}, *["x"] * (columns - 1)]
        rows[at + 1] = ["y"] * (columns - 1)
    block: dict = {"header": _cells(rng, columns), "rows": rows}
    if rng.random() < 0.3:
        block["header"] = None
        if rng.random() < 0.8:
            del block["header"]
    if "emphasis" in str(rows[0]) and not block.get("header"):
        rows[0] = ["Held"] * columns  # a first row set in bold is a header to anyone who reads it
    if rng.random() < 0.2:
        block["total"] = ["All", *["9"] * (columns - 1)]
    for key, taken in (("density", (0.8, 1.2)), ("valign", ("top", "middle"))):
        if rng.random() < 0.2:
            block[key] = rng.choice(taken)
    if rng.random() < 0.2:
        block["align"] = rng.choices(_SIDES, k=columns)
    for key, taken in (
        ("head_pair", tuple(_PAIRS)),
        ("body_pair", tuple(_PAIRS)),
        ("color", tuple(_ROLES)),
        ("weight", _WEIGHTS),
        ("rules", _RULES),
        ("banding", (True, False)),
    ):
        if rng.random() < 0.3:
            block[key] = rng.choice(_WRONG if rng.random() < _ODD else taken)
    if rng.random() < 0.8:
        block["caption"] = _caption(rng)
    return block


def _video(rng: random.Random) -> dict:
    block: dict = {}
    for key, (good, bad) in _FILES.items():
        block[key] = rng.choice((*bad * 6, *_WRONG) if rng.random() < _ODD else good)
    said = rng.random()
    if said < 0.5:
        block["alt"] = _caption(rng)
    if 0.45 < said < 0.8:
        block["decorative"] = _flag(rng)
    if rng.random() < 0.5:
        block["play"] = rng.choice(_WRONG if rng.random() < _ODD else ("auto", "auto", "click"))
    if block.get("play") == "auto" and rng.random() < 0.9:
        block["src"] = "second.mp4"
    if rng.random() < 0.5:
        block["loop"] = _flag(rng)
    return block


def _placement(rng: random.Random, cols: str) -> dict:
    at: dict = {"cols": cols}
    if (rows := rng.choice(_HEIGHTS)) is not None:
        at["rows"] = rows
    roll = rng.random()
    if roll < 0.3:
        out = {"at": at, "chart": _chart(rng)}
    elif roll < 0.55:
        out = {"at": at, "table": _table(rng)}
    elif roll < 0.8:
        out = {"at": at, "video": _video(rng)}
    else:
        out = {"at": at, "card": _card(rng), "morph": str(cols)}
    if rng.random() < (0.2 if {"card", "table"} & out.keys() else 0.02):
        out["align"] = rng.choice(_SIDES)
    return out


def _slide(rng: random.Random, n: int, ids: list[str], morphs: list) -> dict:
    slide: dict = {"id": f"s{n}"}
    ids.append(f"s{n}")
    if rng.random() < 0.8:
        slide["title"] = f"Slide {n}"
        if rng.random() < 0.3:
            slide["title"] = f"{_words(rng)} {n}"
        if rng.random() < 0.3:
            slide["kicker"] = _words(rng)
    if rng.random() < 0.2:
        slide["notes"] = _words(rng)
    if rng.random() < 0.5:
        slide["hide"] = _flag(rng)
    if rng.random() < 0.3:
        slide["lang"] = _lang(rng)
    if rng.random() < 0.3:
        slide["background"] = rng.choice(("inverse", "accent-1", {"image": "noise.png"}))
    if "title" in slide and rng.random() < 0.15:
        slide["chrome"] = rng.choice(("side", "statement"))
    if rng.random() < 0.3:
        slide["transition"] = "morph"
    halves = ["left-half", "right-half"]
    cols = rng.choice((["full"], halves, halves, [{"from": 0, "to": 3}], list(_PARTS), []))
    slide["place"] = [_placement(rng, c) for c in cols]
    if rng.random() < 0.4:
        slide["animate"] = rng.choice(
            ("by_category", "by_series", "none", *["one_at_a_time"] * 3, *["together"] * 3)
        )
        charted = any("chart" in p for p in slide["place"])
        if slide["animate"].startswith("by_") and not charted and rng.random() < 0.9:
            slide["animate"] = "one_at_a_time"
    if morphs and rng.random() < 0.3:
        slide["carry"] = "previous"
        slide["place"] = [p for p in slide["place"] if "morph" not in p]
        slide["place"] = [p for p in slide["place"] if p["at"]["cols"] not in morphs]
    morphs[:] = [p["at"]["cols"] for p in slide["place"] if "morph" in p] or (
        morphs if slide.get("carry") else []
    )
    # A movie's click is its own, so most of the time another placement takes these two.
    others = [p for p in slide["place"] if "video" not in p or rng.random() < 0.1]
    if len(slide["place"]) > 1 and others and "animate" not in slide and rng.random() < 0.5:
        others[0]["id"] = "q"
        rest = [p for p in slide["place"] if p is not others[0]]
        rest.sort(key=lambda p: _auto(p) and rng.random() < 0.9)
        rest[0]["reveals"] = "q"
        # `diff` counts a figure's caption as a trigger of its own.
        _figure(others[0]).pop("caption", None)
    elif len(ids) > 1 and others and rng.random() < 0.2:
        others[0]["goto"] = rng.choice(ids[:-1])
    for p in slide["place"]:
        if slide.get("animate", "none") != "none" and _auto(p) and rng.random() < 0.9:
            p["animate"] = "none"
    return slide


def _auto(placement: dict) -> bool:
    return placement.get("video", {}).get("play") == "auto"


def _figure(placement: dict) -> dict:
    """The placement's chart or table, the figures a caption goes under."""
    return placement.get("chart") or placement.get("table") or {}


_COUNTS: Counter[str] = Counter()


def _pick(rng: random.Random, good: tuple, bad: tuple):
    return rng.choice(bad) if rng.random() < 0.1 else rng.choice(good)


def _number(rng: random.Random):
    """A theme's ``chrome: number:``, each key one time in ten a value it refuses."""
    if rng.random() < _ODD:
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
    if (line := rng.choice(tuple(_LINES))) is not None:
        theme["bind"] = {"line": line}
    if (points := rng.choice(_LINE_WEIGHTS)) is not None:
        theme["type"]["line_weight_pt"] = points
    theme_path = folder / "generated.yaml"
    theme_path.write_text(_yaml(theme))
    head: dict = {"theme": str(theme_path), "out": "x.pptx", "line": line}
    if rng.random() < 0.7:
        head["numbers"] = _flag(rng)
    if rng.random() < 0.5:
        head["lang"] = _lang(rng)
    ids: list[str] = []
    morphs: list = []
    slides = [_slide(rng, n, ids, morphs) for n in range(1, rng.randint(2, 6))]
    spec = folder / "x.deck.yaml"
    said = {k: v for k, v in head.items() if k != "line"}
    spec.write_text("".join(f"---\n{_yaml(doc)}" for doc in (said, *slides)))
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


def _movies(slide: dict) -> list[tuple[bytes, str, bool, bool, str | None, bool]]:
    """What a reader should find of each movie a slide's document places: its clip, its poster's
    file, whether it starts with its slide, whether it loops, the words said for it, and whether
    it is marked decorative."""
    return [
        (
            _CLIPS[video["src"]],
            video["poster"],
            _auto(p),
            _truthy(video.get("loop")),
            _shown(video["alt"]) if "alt" in video else None,
            _truthy(video.get("decorative")),
        )
        for p in slide["place"]
        if (video := p.get("video"))
    ]


def _charts_said(doc: dict, *, kept: bool, cards: bool) -> list[dict]:
    """What each chart and card icon a document places says of itself, on one line, but for a
    chart whose points only the kept spec gives back."""
    figures = [
        figure
        for p in doc.get("place") or []
        if (figure := p.get("chart") or (p.get("card") if cards else None))
        and (kept or figure.get("kind") not in _UNREAD)
    ]
    return [
        {k: _line(figure[k]) for k in ("alt", "decorative") if k in figure} for figure in figures
    ]


def _line(value):
    """Words on one line, a link in them as its words; anything else as it is."""
    if isinstance(value, bool):
        return value
    return " ".join(re.sub(r"\[(.*?)\]\(.*?\)", r"\1", str(value)).split())


def _tag(value) -> str | None:
    """A `lang:` as the build reads it."""
    said = {_YES: "yes", _OFF: "off"}.get(value, value) if isinstance(value, str) else value
    return None if said is None else str(said)


def _nearest(head: dict, doc: dict) -> tuple[str | None, str | None]:
    """The Chinese, Japanese or Korean tag a slide's runs take, and the other one."""
    stated = [tag for d in (doc, head) if (tag := _tag(d.get("lang")))]
    asian = [tag for tag in stated if tag in _EAST_ASIAN]
    others = [tag for tag in stated if tag not in _EAST_ASIAN]
    return asian[0] if asian else None, others[0] if others else None


def _script(text: str) -> str:
    """The script that decides a run's language, by the words the generator put in it."""
    held = [s for words, s in _SAID.items() if s != "latin" and words in text]
    return held[0] if held else "han" if "漢" in text else "latin"


def _runs(tree) -> list[tuple[str, str | None]]:
    """Each run's script and the tag it states."""
    return [
        (_script(run.findtext(qn("a:t"))), None if p is None else p.get("lang"))
        for run in tree.iter(qn("a:r"), qn("a:fld"))
        for p in [run.find(qn("a:rPr"))]
    ]


def _due(script: str, asian: str | None, other: str | None) -> str | None:
    """The tag a run takes: kana and hangul name their own language, whatever is stated."""
    if script == "kana":
        return asian if asian == "ja" else "ja-JP"
    if script == "hangul":
        return asian if asian == "ko" else "ko-KR"
    return {"han": asian, "wide": asian or other, "latin": other}[script]


def _languages(prs, slides, head: dict, docs: list[dict], where: str) -> None:
    """Every run states the nearest language of its kind, and is read as stating it."""
    for slide, read, doc in zip(prs.slides, slides, docs, strict=True):
        asian, other = _nearest(head, doc)
        runs = _runs(slide.shapes._spTree)
        for script, tag in runs:
            assert tag == _due(script, asian, other), (script, where)
        marked = {tag for script, tag in runs if script not in ("latin", "wide")}
        marked |= {tag for script, tag in runs if script == "wide" and tag in (None, asian)}
        if len(marked) == 1:
            assert read.lang == [*marked][0], where
        if any(script == "latin" for script, _ in runs):
            assert read.language == other, where
        if doc.get("notes"):
            for script, tag in _runs(slide.notes_slide.notes_text_frame._txBody):
                assert tag == (other if script in ("latin", "wide") else None), where


def _languages_kept(prs, again, drafted: list[dict], where: str) -> None:
    """The draft's build tags every run as the deck does, but on a slide with two tags to state,
    which has one `lang:` for them, or with fullwidth words that state none under a deck's."""
    deck_tag = drafted[0].get("lang")
    for slide, rebuilt, doc in zip(prs.slides, again.slides, drafted[1:], strict=True):
        if doc.get("title") == "(empty slide)":
            continue
        runs = _runs(slide.shapes._spTree)
        asian = {tag for script, tag in runs if script != "latin" and (tag != deck_tag or not tag)}
        others = {tag for script, tag in runs if script == "latin"}
        needed = {t for t in asian if t} | {t for t in others if t != deck_tag}
        if any(script == "wide" and tag == deck_tag for script, tag in runs):
            needed |= {deck_tag}
        if len(needed) > 1 or len(asian) > 1 or (deck_tag and ("wide", None) in runs):
            _COUNTS["language set aside"] += 1
            continue
        _COUNTS["language compared"] += 1
        # The caption of a chart whose points are not read back is in a comment alone.
        assert set(_runs(rebuilt.shapes._spTree)) <= set(runs), (deck_tag, doc.get("lang"), where)


def _beats(slide: dict) -> list[list[dict]]:
    """The placements each beat of a slide shows, but for a chart's own build."""
    animate = slide.get("animate", "none")
    placed = [p for p in slide["place"] if p.get("animate") != "none"]
    if animate == "together":
        return [placed] if placed else []
    if animate == "none":
        return [[p] for p in placed if "reveals" in p]
    return [[p] for p in placed if animate == "one_at_a_time" or "chart" not in p]


def _heard(placement: dict) -> str:
    """The line a beat showing one placement should read as, by its kind where it has no words."""
    table, card = placement.get("table"), placement.get("card")
    rows = _grid(table) if table else []
    said = [" ".join(cell.split()) for row in rows for cell in row if cell]
    said += [card["heading"]] if card else []
    if (caption := _figure(placement).get("caption")) is not None:
        said.append(_shown(caption))
    if not said:
        return f"*({'video' if 'video' in placement else 'chart'})*"
    line = " · ".join(said)
    return line if len(line) <= 88 else line[:87].rstrip() + "…"


def _sections(view: Path) -> dict[int, tuple[bool, str]]:
    """Each slide a derived view names: whether it is marked hidden, and what is said under it."""
    parts = re.split(r"(?m)^## Slide (\d+)(.*)$", view.read_text())
    return {
        int(n): (head.endswith(" *(hidden)*"), said)
        for n, head, said in zip(parts[1::3], parts[2::3], parts[3::3], strict=True)
    }


def _beat_lines(said: str) -> list[str]:
    """A slide's beats but for a chart's own, each on one line, a figure that says nothing by its
    kind."""
    items = re.split(r"(?m)^(?:\d+\. |- click \*\*.*\*\* → )", said)[1:]
    lines = [" ".join(item.split("\n\n")[0].split()) for item in items]
    lines = [re.sub(r"\(1 shape\(s\), no words: s\d+\.\w+\.(\w+)#1\)", r"(\1)", s) for s in lines]
    return [s for s in lines if s not in _CHART_BEATS]


def _views_say(deck: Path, docs: list[dict], hidden: set[int], captions: dict, where: str) -> None:
    """`content.md` and `beats.md` name each slide hidden, each caption's words and each movie."""
    content = _sections(deck.with_suffix(".content.md"))
    assert {n for n, (marked, _) in content.items() if marked} == hidden, where
    beats = _sections(deck.with_suffix(".beats.md"))
    assert {n for n, (marked, _) in beats.items() if marked} == hidden & beats.keys(), where
    for n, doc in enumerate(docs, start=1):
        blocks = [" ".join(block.split()) for block in content[n][1].split("\n\n")]
        assert blocks.count("*(video)*") == len(_movies(doc)), where
        said = [b[1:-1] for b in blocks if re.fullmatch(r"\*[^(*].*\*", b)]
        assert sorted(said) == sorted(captions[n]), where
        steps, lines = _beats(doc), _beat_lines(beats[n][1]) if n in beats else []
        assert len(lines) == len(steps), where
        for step, line in zip(steps, lines, strict=True):
            if len(step) == 1:
                assert line == _heard(step[0]), (line, where)
            for p in step:
                caption = _figure(p).get("caption")
                assert caption is None or _shown(caption) in line or line.endswith("…"), where


def _movies_read_back(draft: Draft, docs: list[dict], prs, folder: Path, where: str) -> None:
    """A draft names each movie with its own clip, poster, words and playback, and each has one
    timing node."""
    media = draft.media
    assert "playback is not kept" not in draft.text, where
    for slide, doc, drafted in zip(prs.slides, docs, _documents(draft.text)[1:], strict=True):
        read = [
            (
                media[v["src"]],
                media[v["poster"]],
                v.get("play") == "auto",
                v.get("loop") is True,
                v.get("alt"),
                "decorative" in v,
            )
            for p in drafted.get("place") or []
            if (v := p.get("video"))
        ]
        wrote = [
            (clip, (folder / still).read_bytes(), *said) for clip, still, *said in _movies(doc)
        ]
        assert sorted(read, key=repr) == sorted(wrote, key=repr), where
        played = [n.find(f".//{qn('p:spTgt')}") for n in slide._element.iter(qn("p:cMediaNode"))]
        drawn = [s.shape_id for s in slide.shapes if str(s.name).endswith(".video#1")]
        assert [int(target.get("spid")) for target in played] == drawn, where
        assert len(slide._element.findall(qn("p:timing"))) <= 1, where


def _drawn(table: dict, ground, line: str | None) -> tuple:
    """What the build paints a table's header and body and rules them in, on a slide of
    ``ground`` under a theme whose `line` role is ``line``."""
    header, rules = table.get("header"), table.get("rules") or "rows"
    grid = _grid(table)
    ruled = {
        "rows": len(grid) > 1,
        "header": bool(header),
        "grid": len(grid) > 1 or len((header or table["rows"][0])) > 1,
        "none": False,
    }[rules]
    roles = _ROLES | ({"line": line} if line else {})
    unruled = _LINES[line]["image" if isinstance(ground, dict) else ground]
    weight = table.get("weight")
    return (
        _PAIRS[table.get("head_pair", "surface")] if header else None,
        _PAIRS.get(table.get("body_pair")),
        (roles[table["color"]] if table.get("color") else unruled) if ruled else None,
        (1.0 if weight is None else float(weight)) if ruled else None,
    )


_FOUR = ("head_pair", "body_pair", "color", "weight")


def _ruled_over_its_total(table: dict) -> bool:
    """A total under `rules: header` and no header: its one rule is read as `rules: rows`."""
    return "total" in table and table.get("rules") == "header" and not table.get("header")


def _paired_mostly(table: dict) -> bool:
    """Whether half the header's cells, or of the body's that banding leaves alone, have a pair
    of their own: the file does not say which half is the table's."""
    body = [*table["rows"], *([table["total"]] if "total" in table else [])][::2]
    for cells in (table.get("header") or [], [cell for row in body for cell in row]):
        worded = [c for c in cells if _cell(c)]
        for among in filter(None, (cells, worded)):
            if 2 * sum(isinstance(c, dict) and "pair" in c for c in among) >= len(among):
                return True
    return False


def _tables_read_back(draft: Draft, head: dict, docs: list[dict], where: str, *, kept: bool):
    """Drafted against the theme that built it, a table holds the file's cells and draws what it
    drew. Beside its kept spec it says what that says; alone it names no colour or weight the
    build would pick by itself."""
    for doc, drafted in zip(docs, _documents(draft.text)[1:], strict=True):
        wrote = [p["table"] for p in doc["place"] if "table" in p]
        read = [p["table"] for p in drafted.get("place") or [] if "table" in p]
        assert len(read) == len(wrote), where
        for table, spec in zip(read, wrote, strict=True):
            if kept:
                for key in (*_FOUR, "rows", "header", "total", "density"):
                    assert table.get(key) == spec.get(key), (key, table, spec, where)
                continue
            assert _grid(table) == _grid(spec), where
            assert bool(table.get("header")) == bool(spec.get("header")), where
            if _paired_mostly(spec) or _ruled_over_its_total(spec):
                _COUNTS["colours set aside"] += 1
                continue
            _COUNTS["colours compared"] += 1
            on = doc.get("background"), head["line"]
            assert _drawn(table, *on) == _drawn(spec, *on), (table, spec, where)
            assert table.get("weight") != 1 and table.get("head_pair") != "surface", where


def _painted(table) -> list[tuple]:
    """Each cell's words, fill, ink and rules, read from the file's XML."""
    out = []
    for cell in table._tbl.iter(qn("a:tc")):
        properties = cell.find(qn("a:tcPr"))
        run = cell.find(f".//{qn('a:rPr')}")
        lines = [
            (qn_, line.get("w"), line.find(f".//{qn('a:srgbClr')}").get("val"))
            for qn_ in ("a:lnR", "a:lnT", "a:lnB")
            if (line := properties.find(qn(qn_))) is not None
        ]
        text = "".join(cell.itertext(qn("a:t")))
        out.append((text, filled(properties), None if run is None else filled(run), lines))
    return out


def _plain(table: dict) -> bool:
    cells = [c for row in [table.get("header") or [], *table["rows"]] for c in row]
    return not {"total", "banding", "density"} & table.keys() and not any(
        isinstance(c, dict) for c in cells
    )


def _movies_in(slide) -> list[tuple]:
    """How each movie on a slide plays, by the calls the timing holds and the node's repeat."""
    timing = slide._element.find(qn("p:timing"))
    calls: dict[str, list[str]] = {}
    for call in () if timing is None else timing.iter(qn("p:cmd")):
        target = call.find(f".//{qn('p:spTgt')}").get("spid")
        calls.setdefault(target, []).append(str(call.get("cmd")))
    return [
        (node.find(qn("p:cTn")).get("repeatCount"), sorted(calls.get(target, [])))
        for node in slide._element.iter(qn("p:cMediaNode"))
        for target in [node.find(f".//{qn('p:spTgt')}").get("spid")]
    ]


def _roomier(error: LayoutError, docs: list[dict]) -> bool:
    """Whether a draft was refused for a table that needs more room than the one it was read
    from: neither `density:` nor a spanning cell is read from the file alone."""
    tables = [p["table"] for d in docs for p in d["place"] if "table" in p]
    _COUNTS["too tall alone, set aside"] += 1
    return "of height but" in str(error) and any(
        re.search("'(density|across|down)'", str(table)) for table in tables
    )


def _built_again(
    draft: Draft, prs, docs: list[dict], folder: Path, where: str, *, kept: bool
) -> None:
    """The draft builds, and the deck it builds has the same languages, movies and tables."""
    for name, blob in {**draft.media, "again.deck.yaml": draft.text.encode()}.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(blob)
    try:
        again = Presentation(str(build_deck(folder / "again.deck.yaml").deck))
    except LayoutError as e:
        assert not kept and _roomier(e, docs), (e, where)
        return
    _languages_kept(prs, again, _documents(draft.text), where)
    for slide, rebuilt, doc in zip(prs.slides, again.slides, docs, strict=True):
        assert _movies_in(rebuilt) == _movies_in(slide), where
        specs = [p["table"] for p in doc["place"] if "table" in p]
        for spec, *pair in zip(specs, *map(_tables_of, (slide, rebuilt)), strict=True):
            if (kept or _plain(spec)) and not _ruled_over_its_total(spec):
                was, now = map(_painted, pair)
                assert now == was, (
                    spec,
                    [p for p in zip(was, now, strict=True) if p[0] != p[1]],
                    where,
                )


def _tables_of(slide) -> list:
    return [s.table for s in slide.shapes if s.has_table]


def _transcript(slides: list[SlideContent], docs: list[dict], where: str) -> None:
    """The transcript prints every table's cells as the file holds them."""
    text = render_markdown(slides, title="x")
    assert "{'" not in text, where
    lines = [line for line in text.splitlines() if line.startswith("|")]
    for doc in docs:
        for p in doc["place"]:
            if "table" in p:
                first, *rest = ["| " + " | ".join(row) + " |" for row in _grid(p["table"])]
                at = [n for n, line in enumerate(lines) if line == first]
                assert any(lines[n + 2 : n + 2 + len(rest)] == rest for n in at), (first, where)


def _tables_in(prs) -> list[list]:
    return [_tables_of(slide) for slide in prs.slides]


def _tables_recoloured(rng: random.Random, deck: Path, theme: str, docs: list[dict], where: str):
    """The header, the body or both of each table are repainted by hand. A fill some pair has
    comes back in that pair, by its ink where the words were painted in one's; any other is named
    in a comment. The draft builds, and paints what was painted."""
    grounds = {ground for ground, _ in _EVERY_PAIR.values()}
    painted = []
    prs = Presentation(str(deck))
    for n, (slide, tables) in enumerate(zip(prs.slides, _tables_in(prs), strict=True)):
        hexes = {**theme_hexes(slide), _LIGHTER: "DCE6F2"}
        wrote = [p["table"] for p in docs[n]["place"] if "table" in p]
        for at, (table, spec) in enumerate(zip(tables, wrote, strict=True)):
            header = bool(spec.get("header"))
            rows = {"header": range(header), "body": range(header, len(table.rows))}
            for part in rng.choice((("header",), ("body",), ("header", "body"))):
                if rows[part]:
                    fill, words = rng.choice(_FILLS), rng.choice(_WORDS_BY_HAND)
                    change = {"lumMod": 20000, "lumOff": 80000} if fill == _LIGHTER else {}
                    colour = ("accent1", change) if change else fill
                    recolour(table, rows[part], fill=colour, words=words)
                    painted.append((n, at, part, hexes.get(fill, fill), hexes.get(words, words)))
    if not painted:
        return
    prs.save(str(deck))

    draft = draft_spec(harvest(deck), title="x", theme=theme, out="again.pptx")
    for n, text in enumerate(draft.text.split("\n---\n")[1:]):
        unnamed = [(p[2], p[3]) for p in painted if p[0] == n and p[3] not in grounds]
        assert sorted(_UNNAMED.findall(text)) == sorted(unnamed), where

    folder = deck.parent / "again"
    for name, blob in {**draft.media, "again.deck.yaml": draft.text.encode()}.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(blob)
    try:
        rebuilt = _tables_in(Presentation(str(build_deck(folder / "again.deck.yaml").deck)))
    except LayoutError as e:
        assert _roomier(e, docs), (e, where)
        return
    drafted = [
        [p["table"] for p in doc.get("place") or [] if "table" in p]
        for doc in _documents(draft.text)[1:]
    ]
    for n, at, part, fill, ink in painted:
        table, key = drafted[n][at], "head_pair" if part == "header" else "body_pair"
        if fill not in grounds:
            assert key not in table, where
            continue
        pair = _EVERY_PAIR[table.get(key, "surface")]
        assert pair == (fill, ink) or (fill, ink) not in _EVERY_PAIR.values(), where
        header, rows = bool(table.get("header")), list(rebuilt[n][at].rows)
        cells = [c for row in (rows[:1] if part == "header" else rows[header:]) for c in row.cells]
        assert {filled(cell._tc.tcPr) for cell in cells} == {fill}, where


def _documents(text: str) -> list[dict]:
    return [doc for doc in yaml.safe_load_all(text) if doc]


def cases(tmp_path: Path, seed: int, decks: int):
    rng = random.Random(seed)
    Image.new("RGB", (64, 36), (40, 90, 160)).save(tmp_path / "noise.png")
    Image.new("RGB", (48, 36), (160, 90, 40)).save(tmp_path / "still.jpg")
    for name, blob in {**_CLIPS, "empty.mp4": b"", "words.png": b"not a picture"}.items():
        (tmp_path / name).write_bytes(blob)
    (tmp_path / "folder.mp4").mkdir()
    for turn in range(decks):
        yield turn, *_deck(rng, tmp_path)


def _checked(deck: Path, theme: str, docs: list[dict], where: str) -> None:
    """`diff` finds nothing, and `qa` names each figure that says nothing of itself."""
    assert read_back(deck).changes == (), where
    found = run_qa(deck, theme_path=theme, render=False).findings
    unsaid = []
    for n, d in enumerate(docs, start=1):
        unsaid += [n for *_, alt, mute in _movies(d) if not (alt or mute)]
        charts = [p["chart"] for p in d["place"] if "chart" in p]
        unsaid += [n for chart in charts if not chart.keys() & {"alt", "decorative"}]
    assert sorted(f.slide for f in found if f.check == "alt-text") == unsaid, where


def _captions_written(docs: list[dict], *, kept: bool) -> tuple[list[list[str]], list[list[str]]]:
    """Each slide's captions as a draft writes them, and those it only names in a comment:
    a chart whose points are not read back is not drafted, and its words are."""
    written: list[list[str]] = [[] for _ in docs]
    loose: list[list[str]] = [[] for _ in docs]
    for n, d in enumerate(docs):
        for body in map(_figure, d["place"]):
            if (c := body.get("caption")) is not None:
                words = " ".join(str({_YES: "yes", _OFF: "off"}.get(c, c)).split())
                (loose if body.get("kind") in _UNREAD and not kept else written)[n].append(words)
    return written, loose


def _reads_back(
    deck: Path, prs, head: dict, docs: list[dict], hidden: set[int], where: str, *, kept: bool
) -> None:
    """`extract` drafts and transcribes the deck as it was written, and the draft builds it."""
    slides = harvest(deck)
    assert {s.index for s in slides if s.hidden} == hidden, where
    _languages(prs, slides, head, docs, where)
    _transcript(slides, docs, where)
    draft = draft_spec(slides, title="x")
    _movies_read_back(draft, docs, prs, deck.parent, where)
    if kept:
        _tables_read_back(draft, head, docs, where, kept=True)
    own = draft_spec(slides, title="x", theme=head["theme"], out="again.pptx")
    _tables_read_back(own, head, docs, where, kept=kept)
    _built_again(own, prs, docs, deck.parent / "again", where, kept=kept)
    drafted = _documents(draft.text)
    chunks = [" ".join(c.replace("'", "").split()) for c in draft.text.split("\n---\n")]
    assert bool(drafted[0].get("numbers")) is _truthy(head.get("numbers")), where
    written, loose = _captions_written(docs, kept=kept)
    for n, doc in enumerate(drafted[1:]):
        given = [
            " ".join((str(c) if not isinstance(c, bool) else "yes" if c else "off").split())
            for body in map(_figure, doc.get("place") or [])
            if (c := body.get("caption")) is not None
        ]
        assert sorted(given) == sorted(written[n]), (given, written[n], where)
        cards = docs[n].get("carry") is None  # a carried card is drafted on this slide too
        said = _charts_said(docs[n], kept=kept, cards=cards)
        assert _charts_said(doc, kept=True, cards=cards) == said, (said, where)
        assert all(words in chunks[n + 1] for words in loose[n]), where


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_generated_deck_is_refused_cleanly_or_reads_back_as_written(tmp_path, monkeypatch, seed):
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
            for key in re.findall(r"\(component 'video'\): '(src|poster)'", str(e)):
                named = [v[key] for d in docs for p in d["place"] if (v := p.get("video"))]
                assert not all(v in _FILES[key][0] for v in named), f"seed {seed}, deck {turn}: {e}"
            if "'play: auto'" in str(e):
                assert any(
                    p["video"]["src"] != "second.mp4"
                    or ("animate" not in p and d.get("animate", "none") != "none")
                    or "reveals" in p
                    for d in docs
                    for p in d["place"]
                    if _auto(p)
                ), f"seed {seed}, deck {turn}: {e}"
            continue
        built += 1
        where = f"seed {seed}, deck {turn}:\n{spec.read_text()}"
        hidden, numbered, captions = _expected(head, docs)
        prs = Presentation(str(deck))
        _checked(deck, head["theme"], docs, where)
        _views_say(deck, docs, hidden, captions, where)
        frames = [any(is_number(sh.name) for sh in slide.shapes) for slide in prs.slides]
        assert frames == [numbered] * len(prs.slides), where
        _reads_back(deck, prs, head, docs, hidden, f"alone, {where}", kept=False)
        with monkeypatch.context() as beside:
            beside.setattr("deckwright.spec._manifest.kept_placements", _KEPT)
            _reads_back(deck, prs, head, docs, hidden, f"beside its spec, {where}", kept=True)
        for slide in prs.slides:
            index = prs.slides.index(slide) + 1
            words = [
                " ".join(sh.text_frame.text.split())
                for sh in slide.shapes
                if str(sh.name).endswith(".caption") and sh.has_text_frame
            ]
            assert sorted(words) == sorted(captions[index]), where
        by_hand = random.Random(f"{seed} {turn}")
        _tables_recoloured(by_hand, deck, head["theme"], docs, where)
    assert built and refused, (built, refused)
    for what in ("language", "colours"):
        assert _COUNTS[f"{what} compared"] >= _COUNTS[f"{what} set aside"], _COUNTS


_INKS = {
    "page": "FFFFFF",
    "surface": "F2F4F7",
    "line": "E3E6EA",
    "muted": "5F6672",
    "ink": "1A1D21",
    "inverse": "12161B",
    "accent-1": "1F5FA8",
    "accent-2": "0F6E63",
    "accent-3": "A8431C",
    "accent-4": "6A3FA0",
}
_NAMELESS = re.compile(r"^# s(\d+)\.p(\d+)\.\w+: .*was filled (\w{6}); name an? (pair|ink)$", re.M)


def _plate_or_icon(rng: random.Random) -> dict:
    if rng.random() < 0.4:
        icon: dict = {"name": rng.choice(("check", "shield"))}
        if rng.random() < 0.7:
            icon["ink"] = rng.choice(list(_INKS))
        if rng.random() < 0.4:
            icon["opacity"] = 0.2
        return {"icon": icon}
    pair = {"pair": rng.choice(list(_EVERY_PAIR))} if rng.random() < 0.7 else {}
    if rng.random() < 0.4:
        return {"panel": pair}
    card = {"heading": "Rope", "body": "Forty metres.", "icon": "check", "ghost": "shield"}
    return {"card": pair | {k: v for k, v in card.items() if k == "heading" or rng.random() < 0.5}}


@pytest.mark.kept_spec
@pytest.mark.parametrize("seed", range(12))
def test_a_generated_plate_or_icon_filled_by_hand_is_drafted_in_its_new_colour(tmp_path, seed):
    """Beside its spec and without it. A fill with a name comes back under a name of that colour,
    a pair by its ink where the words are in one's; any other is said in a comment, and one
    nobody changed never is. The draft builds, and paints what was painted."""
    rng = random.Random(seed)
    halves = ("left-half", "right-half")
    docs = [
        {"title": "T", **({"background": ground} if ground else {})}
        | {"place": [{"at": {"cols": cols}, **_plate_or_icon(rng)} for cols in halves]}
        for ground in rng.choices((None, None, "inverse", "accent-1"), k=20)
    ]
    spec = tmp_path / "marks.deck.yaml"
    head = {"theme": "base", "title": "T", "out": "out/marks.pptx"}
    spec.write_text(yaml.safe_dump_all([head, *docs], sort_keys=False))
    deck = build_deck(spec).deck

    prs = Presentation(str(deck))
    painted = {}
    for n, (slide, doc) in enumerate(zip(prs.slides, docs, strict=True), start=1):
        hexes = {**theme_hexes(slide), _LIGHTER: "DCE6F2"}
        for at, placed in enumerate(doc["place"], start=1):
            component = next(c for c in ("card", "panel", "icon") if c in placed)
            shapes = [s for s in slide.shapes if s.name.startswith(f"s{n}.p{at}.")]
            pair = _EVERY_PAIR[placed[component].get("pair", "surface")]
            fill, ink = filled(shapes[0]._element.spPr), pair[1] if component == "card" else None
            if rng.random() < 0.8:
                name = rng.choice((*_FILLS, *_INKS.values()))
                change = {"lumMod": 20000, "lumOff": 80000} if name == _LIGHTER else {}
                change |= {"alpha": 40000} if rng.random() < 0.3 else {}
                colour = ("accent1" if name == _LIGHTER else name, change)
                paint(shapes[0]._element.spPr, colour)
                fill = hexes.get(name, name)
            words = rng.choice(_WORDS_BY_HAND)
            if words is not None and component == "card":
                faint = {"alpha": 60000} if rng.random() < 0.3 else {}
                for shape in shapes:
                    paint_words(shape._element, (words, faint))
                ink = hexes.get(words, words)
            painted[n, at] = (component, fill, ink)
    prs.save(str(deck))
    alone = tmp_path / "alone" / deck.name
    alone.parent.mkdir()
    alone.write_bytes(deck.read_bytes())
    beside = deck.with_name("marks.manifest.json")
    alone.with_name(beside.name).write_bytes(beside.read_bytes())

    grounds = {ground for ground, _ in _EVERY_PAIR.values()}
    named = {"card": grounds, "panel": grounds, "icon": set(_INKS.values())}
    unnamed = {
        (str(n), str(at), fill, "ink" if component == "icon" else "pair")
        for (n, at), (component, fill, _) in painted.items()
        if fill not in named[component]
    }
    assert unnamed and len(unnamed) < len(painted)
    for source in (deck, alone):
        where = f"seed {seed}, {source.parent.name}:\n{spec.read_text()}"
        draft = draft_spec(harvest(source), title="x", theme="base", out="again.pptx")
        assert set(_NAMELESS.findall(draft.text)) == unnamed, where
        again = source.parent / "again.deck.yaml"
        again.write_text(draft.text)
        rebuilt = Presentation(str(build_deck(again).deck)).slides
        drafted = _documents(draft.text)[1:]
        for (n, at), (component, fill, ink) in painted.items():
            body = drafted[n - 1]["place"][at - 1][component]
            if fill not in named[component]:
                assert not {"pair", "ink"} & body.keys(), where
                continue
            first = next(s for s in rebuilt[n - 1].shapes if s.name.startswith(f"s{n}.p{at}."))
            assert filled(first._element.spPr) == fill, where
            if (fill, ink) in _EVERY_PAIR.values():
                assert _EVERY_PAIR[body.get("pair", "surface")] == (fill, ink), where
