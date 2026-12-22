"""Generated decks of movies, hand edits, then what LibreOffice's save does to the names.

The truth is the same deck with its names intact. A deck nobody edited reads the same of the two,
but for the two shapes `docs/cli.md` names under `diff`. In an edited one a movie is given only the
name of a record of its own clip, on the build slide its slide answers to, and goes unnamed where
the title rule leaves that slide in doubt.
"""

from __future__ import annotations

import copy
import io
import json
import random
import re
from collections import Counter
from dataclasses import dataclass

import pytest
import yaml
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.spec.extract import harvest
from deckwright.spec.resaved import restore_movie_names, restore_title_names
from deckwright.utils.deck import delete_slide

_SEEDS = (*range(24), 123, 156)
_EDITS = 10
_RETYPED = 4
_NEW_TITLE = "Retyped"
_CLIPS = {f"{name}.mp4": f"clip {name}".encode() for name in "abc"}
_NUMBER = re.compile(r"s(\d+)\.")


def _box(x: int, y: int) -> dict:
    return {"box": {"x": f"{x}%", "y": f"{y}%", "w": "15%", "h": "15%"}}


def _movie(rng: random.Random, x: int, **extra) -> dict:
    video = {"src": rng.choice(tuple(_CLIPS)), "poster": "still.png", "alt": "A run"}
    return {"at": _box(x, 60), "video": video, **extra}


def _slide(rng: random.Random, n: int) -> dict:
    slide: dict = {}
    if rng.random() < 0.6:
        slide["title"] = "Same" if rng.random() < 0.2 else f"Title {n}"
    if rng.random() < 0.2:
        slide["kicker"] = f"Kicker {n}"
    place = [_movie(rng, 5 + 20 * i) for i in range(rng.choice([0, 1, 1, 2, 3]))]
    if rng.random() < 0.2:
        place.append(_movie(rng, 70, morph="mv"))
        slide["transition"] = "morph"
    if rng.random() < 0.4:
        place.append({"at": _box(80, 20), "panel": {}})
    if rng.random() < 0.2:
        place.append({"at": _box(5 + 25 * (n % 2), 30), "card": {"heading": "Held"}, "morph": "c"})
    rng.shuffle(place)
    if place and rng.random() < 0.3:
        slide["animate"] = "one_at_a_time"
    return {**slide, "place": place}


def _pics(slide) -> list:
    """The slide's movies, bottom of the stack up."""
    return [pic for pic in slide._element.iter(qn("p:pic")) if [*pic.iter(qn("a:videoFile"))]]


def _blob(slide, pic) -> bytes:
    link = next(pic.iter(qn("a:videoFile"))).get(qn("r:link"))
    return bytes(slide.part.related_part(link).blob)


def _copied(source, target, element):
    """``element`` as a paste onto ``target`` writes it, its files related from there."""
    made = copy.deepcopy(element)
    for node in made.iter():
        for key in (qn("r:link"), qn("r:embed"), qn("r:id")):
            if node.get(key):
                rel = source.part.rels[node.get(key)]
                node.set(key, target.part.relate_to(rel.target_part, rel.reltype))
    return made


def _duplicate(prs, slide, at: int) -> None:
    made = prs.slides.add_slide(slide.slide_layout)
    tree = made.shapes._spTree
    for shape in list(made.shapes):
        tree.remove(shape._element)
    for shape in slide.shapes:
        tree.append(_copied(slide, made, shape._element))
    order = prs.slides._sldIdLst
    order.insert(at + 1, order[-1])


_EDIT_KINDS = (
    *("delete movie", "paste movie", "paste movie behind", "restack", "group", "nudge"),
    *("paste shape", "delete shape", "duplicate", "delete", "move", "delete title"),
)


def _edit(rng: random.Random, prs) -> str:
    """One thing a person does to a deck; a name for it."""
    at = rng.randrange(len(prs.slides))
    slide, other = prs.slides[at], prs.slides[rng.randrange(len(prs.slides))]
    order, pics, title = prs.slides._sldIdLst, _pics(slide), slide.shapes.title
    rest = [s._element for s in slide.shapes if s._element not in pics and not s.is_placeholder]
    what = rng.choice(_EDIT_KINDS)
    if what == "delete movie" and pics:
        pic = rng.choice(pics)
        pic.getparent().remove(pic)
    elif what == "paste movie" and pics:
        other.shapes._spTree.append(_copied(slide, other, rng.choice(pics)))
    elif what == "paste movie behind" and pics:
        other.shapes._spTree.insert(2, _copied(slide, other, rng.choice(pics)))
    elif what == "restack" and pics:
        slide.shapes._spTree.append(rng.choice(pics))
    elif what == "group":
        loose = [s for s in slide.shapes if s._element in pics]
        if loose:
            slide.shapes.add_group_shape([rng.choice(loose)])
    elif what == "nudge" and pics:
        offset = next(rng.choice(pics).iter(qn("a:off")))
        offset.set("x", str(int(offset.get("x")) + 300000))
    elif what == "paste shape" and rest:
        other.shapes._spTree.append(_copied(slide, other, rng.choice(rest)))
    elif what == "delete shape" and rest:
        element = rng.choice(rest)
        element.getparent().remove(element)
    elif what == "duplicate":
        _duplicate(prs, slide, at)
    elif what == "delete" and len(prs.slides) > 2:
        delete_slide(prs, at)
    elif what == "move":
        order.insert(rng.randrange(len(order)), order[at])
    elif what == "delete title" and title is not None:
        title._element.getparent().remove(title._element)
    return what


@dataclass(frozen=True)
class _Shown:
    """A deck slide before the save: its movies as (name, clip), bottom of the stack up, the
    build slides its other shapes but the title are named for, the name of a title holding its
    words still, and where each morph shape but a movie is."""

    movies: tuple[tuple[str, bytes], ...]
    others: frozenset[int]
    title: str | None
    morphs: frozenset[tuple[str, int, int]]

    @property
    def morph_names(self) -> set[str]:
        return {name for name, *_ in self.morphs}

    @property
    def twinned(self) -> bool:
        """Whether a morph shape was pasted beside another of its name, so either may be read."""
        return len(self.morph_names) < len(self.morphs)


def _shown(slide) -> _Shown:
    pics, title = _pics(slide), slide.shapes.title
    skipped = [pic.nvPicPr.cNvPr for pic in pics]
    skipped += [title._element.nvSpPr.cNvPr] if title is not None else []
    names = [e.get("name", "") for e in slide._element.iter(qn("p:cNvPr")) if e not in skipped]
    return _Shown(
        tuple((pic.nvPicPr.cNvPr.get("name"), _blob(slide, pic)) for pic in pics),
        frozenset(int(m[1]) for m in map(_NUMBER.match, names) if m),
        title.name if title is not None and title.text_frame.text != _NEW_TITLE else None,
        frozenset(
            (shape.name, shape.left, shape.top)
            for shape in slide.shapes
            if shape.name.startswith("m.") and shape._element not in pics
        ),
    )


def _save_as_libreoffice(prs) -> None:
    for slide in prs.slides:
        for shape in slide.placeholders:
            if shape.placeholder_format.type in (1, 3):
                shape.name = "PlaceHolder 1"
        for pic in _pics(slide):
            pic.nvPicPr.cNvPr.set("name", "")


def _by_clips(shown: _Shown, built: dict) -> list[int]:
    """The build slides that drew every clip here."""
    clips = {clip for _, clip in shown.movies}
    return [n for n, slide in built.items() if clips <= {clip for _, clip in slide.movies}]


def _by_content(shown: _Shown, built: dict) -> int | None:
    """The one build slide that drew every clip here, or of several, the morph shapes here too."""
    homes = _by_clips(shown, built)
    if len(homes) > 1:
        homes = [
            n
            for n in homes
            if built[n].morphs <= shown.morphs and built[n].morph_names == shown.morph_names
        ]
    return homes[0] if len(homes) == 1 else None


def _slide_said(shown: _Shown, built: dict) -> int | None:
    """The build slide a slide's other shapes agree on; its title's, where they are named for
    several or for none; and with no title either, the one its movies and morph shapes say."""
    if len(shown.others) == 1:
        return next(iter(shown.others))
    if shown.title is not None:
        match = _NUMBER.match(shown.title)
        return int(match[1]) if match else None
    return None if shown.others else _by_content(shown, built)


def alike(shown: _Shown, docs: list[dict]) -> bool:
    """Whether only its title says which slide this is, and the build titled several so."""
    match = _NUMBER.match(shown.title or "")
    if match is None or len(shown.others) == 1:
        return False
    title = docs[int(match[1]) - 1].get("title")
    return sum(doc.get("title") == title for doc in docs) > 1


def _numbers_elsewhere(slides: list[_Shown], at: int) -> frozenset[int]:
    """The build slides that the shapes on every deck slide but one are named for."""
    return frozenset().union(*(s.others for n, s in enumerate(slides) if n != at))


def _wrongs(
    shown: _Shown, given: list[str], built: dict, docs: list[dict], elsewhere: frozenset[int]
) -> list[str]:
    """What is wrong with the names a slide's movies were given; ``elsewhere`` holds the build
    slides the deck's other slides have shapes of."""
    out = []
    held = Counter(clip for _, clip in shown.movies)
    named = [name for name in given if name]
    if len(set(named)) < len(named):
        out.append("one name given twice")
    for (_, clip), name in zip(shown.movies, given, strict=True):
        if not name:
            continue
        homes = [
            n
            for n, slide in built.items()
            if (name, clip) in slide.movies
            and sum(c == clip for _, c in slide.movies) == held[clip]
        ]
        if not homes:
            out.append(f"{name}: no build slide draws as many of this clip and one by that name")
        elif shown.others and not shown.others & set(homes):
            out.append(f"{name}: the slide's other shapes are named for {sorted(shown.others)}")
    if alike(shown, docs):
        return out
    sure = _slide_said(shown, built)
    if sure is None and any(given):
        out.append("nothing says which build slide this is")
    for clip in held if sure is not None else ():
        true = sorted(name for name, c in built[sure].movies if c == clip)
        got = sorted(name for (_, c), name in zip(shown.movies, given, strict=True) if c == clip)
        settled = sure in shown.others or (not shown.others and _by_content(shown, built) == sure)
        doubted = shown.twinned or not settled and bool(shown.others or sure in elsewhere)
        if len(true) == held[clip] and got != true and (any(given) or not doubted):
            out.append(f"{true} read as {got}")
    return out


def _undecided(docs: list[dict]) -> bool:
    """Whether the build has a slide `docs/cli.md` says may be misread after a plain save: movies,
    or movies and morph shapes, where another slide holds the clips too and has the same title,
    or for a slide with none, the same morph shapes."""
    clips = [{p["video"]["src"] for p in doc["place"] if "video" in p} for doc in docs]
    cards = [[p["at"] for p in doc["place"] if "card" in p] for doc in docs]
    for n, (doc, held) in enumerate(zip(docs, clips, strict=True)):
        only = held and all("video" in p or "morph" in p for p in doc["place"])
        if not only or "kicker" in doc and "title" not in doc:
            continue
        for m, other in enumerate(docs):
            title = doc.get("title")
            alike = other.get("title") == title if title else cards[m] == cards[n]
            if m != n and held <= clips[m] and alike:
                return True
    return False


def _content(prs) -> list[bytes]:
    return [etree.tostring(slide.shapes._spTree) for slide in prs.slides]


def _retype(rng: random.Random, prs) -> str:
    titled = [slide for slide in prs.slides if slide.shapes.title is not None]
    if titled:
        rng.choice(titled).shapes.title.text_frame.text = _NEW_TITLE
    return "retype"


def cases(tmp_path, seeds, edits: int, retyped: int = 0):
    """Each deck: what was done to it, the documents built, each slide as it was shown, the names
    its movies were given back, the build's movies, and the deck intact and saved. The first of
    each seed is the deck as built, and the last ``retyped`` have a title typed over too."""
    for name, blob in _CLIPS.items():
        (tmp_path / name).write_bytes(blob)
    Image.new("RGB", (32, 18), (9, 9, 9)).save(tmp_path / "still.png")
    for seed in seeds:
        rng = random.Random(seed)
        docs = [_slide(rng, n) for n in range(1, 6)]
        spec = tmp_path / "x.deck.yaml"
        spec.write_text(yaml.safe_dump_all([{"theme": "base"}, *docs]))
        deck = build_deck(str(spec), out=str(tmp_path / "x.pptx")).deck
        records = json.loads(deck.with_suffix(".manifest.json").read_text())["slides"]
        blank = deck.read_bytes()
        slides = [_shown(slide) for slide in Presentation(str(deck)).slides]
        built = dict(enumerate(slides, start=1))
        for turn in range(edits + retyped + 1):
            deck.write_bytes(blank)
            prs = Presentation(str(deck))
            done = []
            for _ in range(rng.randint(1, 3) if turn else 0):
                before = _content(prs)
                what = _edit(rng, prs)
                done.append(what if _content(prs) != before else "nothing")
                prs.save(str(deck))
                prs = Presentation(str(deck))
                len(prs.slides)  # renumbers the slide parts a deletion left, before any save
            if turn > edits:
                done.append(_retype(rng, prs))
            prs.save(str(deck))
            intact = deck.read_bytes()
            shown = [_shown(slide) for slide in prs.slides]
            _save_as_libreoffice(prs)
            prs.save(str(deck))
            restore_title_names(prs, records)
            restore_movie_names(prs, records)
            given = [[p.nvPicPr.cNvPr.get("name") for p in _pics(s)] for s in prs.slides]
            yield (seed, *done), docs, shown, given, built, (deck, intact, deck.read_bytes())


def _said(deck) -> tuple:
    return [(c.kind, c.slide, c.shape) for c in read_back(deck).changes], harvest(deck)


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_saved_movie_is_given_only_a_name_its_clip_and_its_slide_bear_out(tmp_path, seed):
    decks = cases(tmp_path, [seed], _EDITS, _RETYPED)
    for case, docs, shown, given, built, (deck, intact, saved) in decks:
        for n, (slide, names) in enumerate(zip(shown, given, strict=True)):
            wrongs = _wrongs(slide, names, built, docs, _numbers_elsewhere(shown, n))
            assert wrongs == [], (case, f"slide {n + 1}", slide, names)
        if len(case) == 1 and not _undecided(docs):
            deck.write_bytes(intact)
            as_built = _said(deck)
            deck.write_bytes(saved)
            assert _said(deck) == as_built, case


def test_the_generated_decks_reach_what_the_test_over_them_is_for(tmp_path):
    reached: Counter = Counter()
    decks = cases(tmp_path, range(8), _EDITS, _RETYPED)
    for (_, *done), docs, shown, _, built, (_, intact, _) in decks:
        reached.update(done or ["plain, compared"] * (not _undecided(docs)))
        slides = Presentation(io.BytesIO(intact)).slides
        for slide, drawn in zip(shown, slides, strict=True):
            homes = _by_clips(slide, built) if slide.movies else []
            reached["movies"] += bool(slide.movies)
            if not homes or slide.others or _by_content(slide, built) is None:
                continue
            title = drawn.shapes.title
            reached["retyped"] += title is not None and title.text_frame.text == _NEW_TITLE
            reached["morphs"] += len(homes) > 1
            alike = [n for n in homes if built[n].morph_names == slide.morph_names]
            reached["places"] += len(homes) > 1 and len(alike) > 1
    floors = {"movies": 300, "retyped": 4, "morphs": 20, "places": 5, "plain, compared": 2}
    floors |= dict.fromkeys(_EDIT_KINDS, 2)
    assert {kind: reached[kind] for kind in floors if reached[kind] < floors[kind]} == {}, reached
