"""Generated hand edits, then LibreOffice's renaming of every title.

The truth is the same edited deck with its names intact. A deck nobody edited reads the same of
the two; in an edited one a title may go unnamed, and is given no other slide's name that its own
slide speaks against.
"""

from __future__ import annotations

import copy
import json
import random
import re
import shutil
from dataclasses import dataclass

import pytest
import yaml
from pptx import Presentation
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.spec.extract import harvest
from deckwright.spec.resaved import restore_title_names
from deckwright.utils.deck import delete_slide

_SEEDS = (1, 2, 3, 5)
_EDITS = 60
_PANEL = {"panel": {}}
_WORDS = ["Retyped", "Growth", *(f"Title {n}" for n in range(1, 7))]
_OWN = {"title": {"at": {"box": {"x": "10%", "y": "6%", "w": "60%", "h": "20%"}}}}


def _box(x: int, y: int = 60) -> dict:
    return {"box": {"x": f"{x}%", "y": f"{y}%", "w": "20%", "h": "20%"}}


def _slide(rng: random.Random, n: int) -> dict:
    kind = rng.choice(["numbered", "numbered", "chrome", "chrome", "morph", "mixed", "untitled"])
    title = "Growth" if rng.random() < 0.3 else f"Title {n}"
    slide: dict = {"title": title}
    if kind == "untitled":
        slide = {}
    if kind == "untitled" or rng.random() < 0.6:
        slide["kicker"] = f"Kicker {n}"
    if slide.get("kicker") and "title" in slide and rng.random() < 0.6:
        slide["subtitle"] = f"Subtitle {n}"
    if "title" in slide and rng.random() < 0.3:
        slide["chrome"] = _OWN
    if rng.random() < 0.4:
        slide["notes"] = f"Notes {n}"
    slide["section"] = f"S{n}"
    if kind in ("numbered", "mixed", "untitled"):
        slide["place"] = [
            {"at": _box(10), **_PANEL},
            {"at": _box(60), "card": {"heading": f"C{n}"}},
        ]
    if kind in ("morph", "mixed"):
        slide["transition"] = "morph"
        words = {"heading": f"M{rng.randint(1, 2)}"}
        at = _box(35, 35) if rng.random() < 0.6 else _box(5 * n, 35)
        slide.setdefault("place", []).append({"at": at, "morph": "m1", "card": words})
    return slide


def _type_a_title(slide, lines: list[str]) -> None:
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1))
    box.text_frame.text = "\n".join(lines)
    for size, paragraph in zip((40, 20), box.text_frame.paragraphs, strict=False):
        paragraph.runs[0].font.size = Pt(size)
    for inset in ("lIns", "rIns"):  # as some templates' titles have it, but never all four
        box._element.txBody.bodyPr.set(inset, "0")
    box._element.nvSpPr.nvPr.insert(0, parse_xml(f'<p:ph {nsdecls("p")} type="title"/>'))


def _duplicate(prs, slide) -> None:
    made = prs.slides.add_slide(slide.slide_layout)
    tree = made.shapes._spTree
    for shape in list(made.shapes):
        tree.remove(shape._element)
    for shape in slide.shapes:
        tree.append(copy.deepcopy(shape._element))
    for child in slide._element:
        if child.tag not in (qn("p:cSld"), qn("p:clrMapOvr")):
            made._element.append(copy.deepcopy(child))
    if slide.has_notes_slide:
        made.notes_slide.notes_text_frame.text = slide.notes_slide.notes_text_frame.text


def _edit(rng: random.Random, prs) -> str:
    """One thing a person does to a deck; a name for it."""
    order = prs.slides._sldIdLst
    at = rng.randrange(len(prs.slides))
    slide, other = prs.slides[at], prs.slides[rng.randrange(len(prs.slides))]
    title = slide.shapes.title
    drawn = [s for s in slide.shapes if s.name.startswith(("s", "m")) and ".chrome" not in s.name]
    what = rng.choice(
        ["retype", "retype", "refit", "empty", "delete title", "delete shape", "paste"]
        + ["duplicate", "delete", "move", "add", "reword shape", "nudge shape", "reword notes"]
        + ["paste behind", "paste behind", "give title"]
    )
    if what in ("retype", "empty") and title is not None:
        runs = [r for p in title.text_frame.paragraphs for r in p.runs]
        if runs:
            for run in runs if what == "empty" else [rng.choice(runs)]:
                run.text = "" if what == "empty" else rng.choice(_WORDS)
    elif what == "refit" and title is not None:
        body = title._element.txBody.bodyPr
        if rng.random() < 0.5:
            body.set("lIns", "91440")
        else:
            for fit in list(body):
                body.remove(fit)
            body.append(parse_xml(f"<a:normAutofit {nsdecls('a')}/>"))
    elif what == "delete title" and title is not None:
        title._element.getparent().remove(title._element)
    elif what == "delete shape" and drawn:
        element = rng.choice(drawn)._element
        element.getparent().remove(element)
    elif what == "paste" and drawn:
        other.shapes._spTree.append(copy.deepcopy(rng.choice(drawn)._element))
    elif what == "paste behind" and drawn:
        other.shapes._spTree.insert(2, copy.deepcopy(rng.choice(drawn)._element))
    elif what == "give title" and title is None:
        _type_a_title(slide, [rng.choice(_WORDS), "And mine"][: rng.randint(1, 2)])
    elif what == "duplicate":
        _duplicate(prs, slide)
        order.insert(at + 1, order[-1])
    elif what == "delete" and len(prs.slides) > 2:
        delete_slide(prs, at)
    elif what == "move":
        order.insert(rng.randrange(len(order)), order[at])
    elif what == "add":
        _type_a_title(
            prs.slides.add_slide(slide.slide_layout),
            [rng.choice(_WORDS), "And mine"][: rng.randint(1, 2)],
        )
        order.insert(at, order[-1])
    elif what == "reword shape" and drawn and drawn[-1].has_text_frame:
        runs = [r for p in drawn[-1].text_frame.paragraphs for r in p.runs]
        if runs:
            runs[0].text = "Reworded"
    elif what == "nudge shape" and drawn:
        drawn[-1].left += Inches(0.5)
    elif what == "reword notes" and slide.has_notes_slide:
        slide.notes_slide.notes_text_frame.text = "Reworded"
    return what


def _rename(prs) -> None:
    for slide in prs.slides:
        marks = [s for s in slide.placeholders if s.placeholder_format.type in (1, 3)]
        for k, shape in enumerate(marks, start=1):
            shape.name = f"PlaceHolder {k}"


@dataclass(frozen=True)
class _Titled:
    """A deck slide with a title: its title's name and words, and the build slides its other
    shapes are named for."""

    name: str
    words: str
    others: frozenset[str]


def _titled(prs) -> list[_Titled]:
    out = []
    for slide in prs.slides:
        title = slide.shapes.title
        if title is not None:
            rest = [s.name for s in slide.shapes if s._element is not title._element]
            others = frozenset(m[0] for name in rest if (m := re.match(r"s\d+\.", name)))
            words = " ".join(title.text_frame.text.split())
            out.append(_Titled(str(title.name), words, others))
    return out


def _of(name: str) -> str | None:
    """The build slide a title is named for, as its shapes' names begin."""
    match = re.match(r"s\d+\.", name)
    return match[0] if match else None


def _misnamed(true: _Titled, given: str, built: dict[str, str], shown: frozenset[str]) -> bool:
    """Whether a title was given a name its slide speaks against.

    ``built`` holds each build title's words by slide, ``shown`` the slides some shape in the
    deck is named for."""
    own, now = _of(true.name), _of(given)
    if now is None:
        return False
    if true.others:  # its shapes agree on that slide, or its words pick that one of them
        return now not in true.others or (len(true.others) > 1 and true.words != built.get(now))
    return now != own and (true.words != built.get(now) or now in shown)


def _unnamed(true: _Titled, given: str, built: dict[str, str]) -> bool:
    """Whether a title went without its build name though its slide is plainly that slide: every
    other shape is named for it, or there is none and only its title was built with the words."""
    own = _of(true.name)
    if own is None or given == true.name:
        return False
    alone = [n for n, words in built.items() if words == true.words] == [own]
    return true.others == {own} or (not true.others and alone)


def _said(deck, alone) -> tuple:
    shutil.copy(deck, alone)
    changes = [(c.kind, c.slide, c.shape) for c in read_back(deck).changes]
    return changes, harvest(deck), harvest(alone)


def cases(tmp_path, theme, seeds, edits):
    """Each edited deck: its seed and edits, its titles as they were, the names they were given
    back, the build titles' words, and the deck with its names intact and renamed. The first of
    each seed is the deck as built."""
    for seed in seeds:
        rng = random.Random(seed)
        spec = tmp_path / "x.deck.yaml"
        slides = [_slide(rng, n) for n in range(1, 7)]
        head = {"theme": str(theme), "sections": [f"S{n}" for n in range(1, 7)]}
        spec.write_text(yaml.safe_dump_all([head, *slides]))
        deck = build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck
        records = json.loads(deck.with_suffix(".manifest.json").read_text())["slides"]
        blank = deck.read_bytes()
        built = {str(_of(t.name)): t.words for t in _titled(Presentation(str(deck)))}
        for turn in range(edits + 1):
            deck.write_bytes(blank)
            prs = Presentation(str(deck))
            done = []
            for _ in range(rng.randint(1, 2) if turn else 0):
                done.append(_edit(rng, prs))
                prs.save(str(deck))
                prs = Presentation(str(deck))
                len(prs.slides)  # renumbers the slide parts a deletion left, before any save
            prs.save(str(deck))
            intact = deck.read_bytes()
            true = _titled(prs)
            _rename(prs)
            prs.save(str(deck))
            restore_title_names(prs, records)
            given = [t.name for t in _titled(prs)]
            yield (seed, *done), true, given, built, (deck, intact, deck.read_bytes())


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_renamed_title_is_given_no_name_its_slide_speaks_against(tmp_path, theme_file, seed):
    (tmp_path / "alone").mkdir()
    alone = tmp_path / "alone" / "y.pptx"
    for case, true, given, built, (deck, intact, renamed) in cases(
        tmp_path, theme_file, [seed], _EDITS
    ):
        shown = frozenset().union(*(t.others for t in true))
        for title, name in zip(true, given, strict=True):
            assert not _misnamed(title, name, built, shown), (case, title, name)
            assert not _unnamed(title, name, built), (case, title, name)
        if len(case) == 1:
            deck.write_bytes(intact)
            as_built = _said(deck, alone)
            deck.write_bytes(renamed)
            assert _said(deck, alone) == as_built, case
