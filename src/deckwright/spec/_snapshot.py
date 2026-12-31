"""The spec a build kept beside its deck, read for the fields the file does not carry.

A placement takes its component and fields from that spec only while the deck still holds
the shapes and words the build drew for it, in the same paragraphs if it is `prose`; an edited
`prose` keeps its `rung:` and where it was set, and an edited `image` what its `scrim:` asks for.
Whatever else the file states and `extract`
reads — the timing, alt text, a plate's colour — still comes from the file, and wins.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pw_foundation.exceptions import FlowException

from deckwright.components.card import names_file
from deckwright.paths import SCRATCH
from deckwright.spec._glyphback import is_ghost
from deckwright.spec._origin import counted, token_of
from deckwright.spec._scalars import SpecLoader, boolean
from deckwright.spec._tree import is_picture
from deckwright.spec.model import Placement
from deckwright.utils.a11y import described, is_file_name
from deckwright.utils.links import escaped, plain, unread
from deckwright.utils.provenance import BUILD_PREFIX

FROM_SPEC = "fields the file does not show come from the spec it was built from"

# The fields naming a file beside the spec, which a draft written anywhere else cannot reach.
_ON_DISK = {
    "card": ("icon",),
    "document": ("source",),
    "image": ("src",),
    "video": ("src", "poster"),
}
# What the file states even where it was not read back as this component: the colour of a
# plate or a glyph, which the draft resolves to a pair or role, a figure's alt text, and a
# picture's tone, which the copy in the file already has.
_STATED = {
    "card": ("pair", "alt", "decorative"),
    "panel": ("pair",),
    "icon": ("ink", "alt", "decorative"),
    "image": ("alt", "decorative", "tone"),
    "video": ("alt", "decorative", "play", "loop"),
    "chart": ("alt", "decorative"),
    "equation": ("alt", "decorative"),
}
# Fields holding words: once the file's words are the build's, the spec's way of writing them
# stands, a spanned header cell, a total row and a nested item included.
_WORDS = {
    "bullets": ("heading", "items"),
    "card": ("heading", "body"),
    "prose": ("paragraphs", "cite"),
    "table": ("header", "rows", "total"),
}
_CELL = re.compile(r"r(\d+)c(\d+)")
_HASHED = 16  # hex digits of a build's spec_hash, as compile.build._digest cuts it
_MARKS = {"icon", "ghost"}
_MARKED_FROM = (0, 20)  # the version whose build first set `*so*` in bold
_AS_WRITTEN = frozenset({"chart", "code", "document", "equation"})  # but for a line of words
_LINES_OF_WORDS = frozenset({"caption", "heading"})
_NOT_WORDS = frozenset({"alt", "icon", "poster", "src"})
_LARGEST = 16 * 1024 * 1024  # bytes; no spec a build kept comes near it


@dataclass(frozen=True)
class Kept:
    """A placement as the spec wrote it, and each shape's words as the build drew them, in
    ``lines`` a `prose`'s paragraph by paragraph."""

    component: str
    fields: dict[str, Any]
    texts: dict[str, str] = field(default_factory=dict)
    lines: dict[str, list[str]] = field(default_factory=dict)
    id: str | None = None
    align: str = "left"
    anchor: str = "top"
    bleed: bool = False


def kept_placements(
    manifest: Path, data: dict[str, Any], identifier: str, matched: dict[int, int]
) -> dict[int, dict[str, Kept]]:
    """Each deck slide's placements by the origin their shapes are named for, read from the
    spec the build kept beside ``manifest``; ``matched`` maps a slide's position in the deck
    to the build slide it answers to, and a slide it leaves out takes nothing.

    Empty unless ``identifier`` is that build's id, and the kept spec is a file that still
    hashes to the manifest's ``spec_hash``, names no ``extends:`` module and parses.
    """
    from deckwright.spec.parse import parse_deck_text

    if identifier != f"{BUILD_PREFIX}{data.get('build_id')}":
        return {}
    kept = manifest.parent / SCRATCH / f"{manifest.name.removesuffix('.manifest.json')}.deck.yaml"
    recorded = str(data.get("spec_hash") or "")
    try:
        if not kept.is_file() or kept.stat().st_size > _LARGEST:  # a pipe would hold the read
            return {}
        raw = kept.read_bytes()
    except OSError:
        return {}
    if hashlib.sha256(raw).hexdigest()[:_HASHED] != recorded:
        return {}
    try:
        text = raw.decode("utf-8")
        if _extends(text):
            return {}
        spec = parse_deck_text(text, source=kept)
    except (FlowException, UnicodeDecodeError, yaml.YAMLError, RecursionError):
        return {}
    try:
        records = {int(s["index"]): s.get("shapes") or [] for s in data.get("slides") or []}
        drawn = {index: _words(shapes) for index, shapes in records.items()}
        lines = {index: _lines(shapes) for index, shapes in records.items()}
    except (AttributeError, TypeError):
        return {}
    by_index = {slide.index: slide for slide in spec.slides}
    old = _before_marks(data.get("deckwright"))
    if old is None:
        marked = any(shape.get("typed") for shapes in records.values() for shape in shapes)
        old = not marked and any(
            _shows_as_typed(placement, _of(said, token_of(index, position, placement)))
            for index, said in drawn.items()
            if index in by_index
            for position, placement in enumerate(by_index[index].place, start=1)
        )
    out: dict[int, dict[str, Kept]] = {}
    for where, index in matched.items():
        if index not in by_index:
            continue
        slide = by_index[index]
        for position, placement in enumerate(slide.place, start=1):
            token = token_of(slide.index, position, placement)
            prose = placement.component == "prose"
            out.setdefault(where, {})[token] = Kept(
                placement.component,
                _as_drawn(placement.body, placement.component) if old else dict(placement.body),
                _of(drawn.get(slide.index, {}), token),
                _of(lines.get(slide.index, {}), token) if prose else {},
                placement.id,
                placement.align,
                placement.anchor,
                placement.bleed,
            )
    return out


def _extends(text: str) -> bool:
    """Whether a spec names an ``extends:`` module, which parsing it would import and run."""
    config = next(yaml.load_all(text, Loader=SpecLoader), None)
    return isinstance(config, dict) and bool(config.get("extends"))


@dataclass(frozen=True)
class Supplied:
    """A placement's body and note, and the fields of its own the file does not carry."""

    body: dict[str, Any] | None
    note: str | None
    id: str | None = None
    align: str = "left"
    anchor: str = "top"
    bleed: bool = False
    reworded: bool = False  # a `prose` whose paragraphs are the file's, not the build's


def supply(
    kept: Kept | None,
    body: dict[str, Any] | None,
    shapes: list[Any],
    *,
    note: str | None,
    morph: bool,
    bled: bool,
) -> Supplied:
    """What ``kept`` gives a placement the file read as ``body`` with ``note``: only the id a
    morph's shapes do not carry, unless its ``shapes`` are still the build's, holding the
    build's words, or it is `prose`."""
    if kept is None:
        return Supplied(body, note)
    named = kept.id if morph else None
    unchanged = _unchanged(shapes, kept.texts) and _unsplit(shapes, kept.lines)
    merged = _merged(kept, body, shapes) if unchanged else _reworded(kept, body)
    if merged is None:
        sheeted = note is not None and not _faded(kept.fields.get("scrim"))
        if (lettered := _lettered(kept, body, sheeted=sheeted)) is not None:
            return Supplied(lettered, FROM_SPEC if sheeted or note is None else note, named)
        return Supplied(body, note, named)
    if merged[0] != body:
        note = merged[1]
    elif note is None and (
        named or (kept.align, kept.anchor) != ("left", "top") or (kept.bleed and not bled)
    ):
        note = FROM_SPEC
    return Supplied(merged[0], note, named, kept.align, kept.anchor, kept.bleed, not unchanged)


def _before_marks(version: Any) -> bool | None:
    """Whether the deckwright of ``version`` drew the asterisks of ``*so*`` as they were typed,
    or None where it names no release."""
    found = re.match(r"(\d+)\.(\d+)\.", version) if isinstance(version, str) else None
    if found is None or (release := (int(found[1]), int(found[2]))) == (0, 0):
        return None
    return release < _MARKED_FROM


def _shows_as_typed(placement: Placement, texts: dict[str, str]) -> bool:
    """Whether the build's record of a placement's words has asterisks a later build reads."""
    said = _flat(" ".join(texts.values()))
    written = _strings(placement.body)
    unmarked = _strings(_as_drawn(placement.body, placement.component))
    return any(
        now != then and _flat(plain(then)) in said
        for now, then in zip(written, unmarked, strict=True)
    )


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [said for v in value for said in _strings(v)]
    return [value] if isinstance(value, str) else []


def _as_drawn(value: Any, component: str, key: str = "") -> Any:
    """A placement's ``value`` as copy that shows it as a build that read no asterisks did."""
    if isinstance(value, dict):
        return {k: _as_drawn(v, component, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_as_drawn(v, component, key) for v in value]
    if not isinstance(value, str) or key in _NOT_WORDS:
        return value
    return value if component in _AS_WRITTEN and key not in _LINES_OF_WORDS else unread(value)


def _unchanged(shapes: list[Any], texts: dict[str, str]) -> bool:
    """Whether ``shapes`` are the ones the build drew for a placement, holding its words."""
    names = {str(shape.name) for shape in shapes}
    drawn = {name for name in texts if counted(name)[1]}
    if not drawn <= names or not names <= texts.keys():
        return False
    for shape in shapes:
        name = str(shape.name)
        if shape.has_table:
            if _cells(shape) != _recorded_cells(texts, counted(name)[0]):
                return False
            continue
        if not shape.has_text_frame:
            continue
        was = texts.get(name, "")
        if _flat(shape.text_frame.text) != _flat(was):
            return False
    return True


def _unsplit(shapes: list[Any], lines: dict[str, list[str]]) -> bool:
    """Whether each of ``shapes`` that ``lines`` names still has the build's paragraphs, one for
    one. A line break typed in one may have become a paragraph's end: LibreOffice saves it so."""
    for shape in shapes:
        if (was := lines.get(str(shape.name))) is None or not shape.has_text_frame:
            continue
        broken = [part for line in was for part in line.split("\n")]
        now = _paragraphs(p.text for p in shape.text_frame.paragraphs)
        if now not in (_paragraphs(was), _paragraphs(broken)):
            return False
    return True


def _reworded(kept: Kept, body: dict[str, Any] | None) -> tuple[dict[str, Any], str] | None:
    """An edited `prose` with its spec's `rung:`, which the size in the file does not name."""
    if body is None or "prose" not in body:
        return None
    rung = {"rung": kept.fields["rung"]} if "rung" in kept.fields else {}
    return {"prose": {**body["prose"], **rung}}, FROM_SPEC


def _faded(scrim: Any) -> bool:
    """Whether a `scrim:` has a gradient, which a build refuses where new lines leave its fade."""
    return isinstance(scrim, dict) and "gradient" in scrim


def _lettered(kept: Kept, body: dict[str, Any] | None, *, sheeted: bool) -> dict[str, Any] | None:
    """A picture whose lines were edited, with its spec's `lettering: display` and what its
    `scrim:` asks for, which the file does not say: all of it where it is ``sheeted``, its flat
    sheet still there, or it lays none, and its pair where its sheet was taken out or fades."""
    scrim = boolean(kept.fields.get("scrim"))
    if body is None or not body.get("image", {}).get("over"):
        return None
    if isinstance(scrim, dict) and not sheeted and not boolean(scrim.get("glow")):
        scrim = {"pair": scrim["pair"]} if "pair" in scrim else None
    asked: dict[str, Any] = {}
    if scrim is False or (scrim and isinstance(scrim, dict)):
        asked["scrim"] = scrim
    if kept.fields.get("lettering") == "display":
        asked["lettering"] = "display"
    return {"image": {**body["image"], **asked}} if asked else None


def _merged(
    kept: Kept, body: dict[str, Any] | None, shapes: list[Any]
) -> tuple[dict[str, Any], str] | None:
    """``kept``'s component and fields under every field the file states besides its words,
    and the note that says so: ``body``'s fields when the file was read as the same
    component, and ``_STATED``.

    None when the spec names a file that ``body`` does not supply and the component cannot
    go without it.
    """
    stated = dict(body[kept.component]) if body and kept.component in body else {}
    for key in _WORDS.get(kept.component, ()):
        stated.pop(key, None)
    fields = dict(kept.fields)
    note = FROM_SPEC
    for key in _STATED.get(kept.component, ()):
        fields.pop(key, None)
    if "alt" in _STATED.get(kept.component, ()):
        ghosts = kept.component in ("card", "icon")
        fields.update(_description([s for s in shapes if not (ghosts and is_ghost(s))]))
    for on_disk in _ON_DISK.get(kept.component, ()):
        if on_disk not in fields or on_disk in stated or not names_file(str(fields[on_disk])):
            continue
        if kept.component != "card":
            return None
        # A card's alt text describes its icon, so it goes with it.
        for key in (on_disk, "alt", "decorative"):
            fields.pop(key, None)
        note += f"; its {on_disk} is a file beside that spec, so it is left out"
    read, spec = stated.get("align"), fields.get("align")
    if isinstance(read, list) and isinstance(spec, list) and len(read) == len(spec):
        # A table column holding no words reads as None: the spec says how it was set.
        stated["align"] = [
            given if entry is None else entry for entry, given in zip(read, spec, strict=True)
        ]
    # A file that names every mark it draws says which of them are ghosts.
    if kept.component == "icon" and stated:
        fields.pop("opacity", None)
    if kept.component == "card" and len(_MARKS & stated.keys()) == len(_MARKS & fields.keys()):
        fields = {k: v for k, v in fields.items() if k in stated or k not in _MARKS}
    if kept.component == "image" and not any(is_picture(s) for s in shapes):
        # LibreOffice saves a masked picture as a shape filled with the file already cut.
        for cut in ("crop", "focus"):
            fields.pop(cut, None)
    fields.update(stated)
    return {kept.component: fields}, note


def _description(shapes: list[Any]) -> dict[str, Any]:
    """The alt text or decorative mark on the placement's figure, as fields."""
    for shape in shapes:
        alt, decorative = described(shape)
        if decorative:
            return {"decorative": True}
        if alt and not is_file_name(alt):
            return {"alt": escaped(alt)}
    return {}


def _words(records: list[dict[str, Any]]) -> dict[str, str]:
    """Each shape record's name and the words it holds."""
    return {str(r.get("name", "")): str(r.get("text") or "") for r in records}


def _lines(records: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Each shape record's name and its paragraphs, a record that states none left out."""
    out = {}
    for record in records:
        lines = record.get("lines")
        if isinstance(lines, list) and lines and all(isinstance(line, str) for line in lines):
            out[str(record.get("name", ""))] = lines
    return out


def _of[T](drawn: dict[str, T], token: str) -> dict[str, T]:
    """The records the placement's shapes answer for."""
    return {n: said for n, said in drawn.items() if n.startswith((f"{token}#", f"{token}."))}


def _cells(frame) -> dict[tuple[int, int], str]:
    """A table's non-empty cells by row and column, counted from 1 as the build names them."""
    return {
        (r, c): _flat(cell.text)
        for r, row in enumerate(frame.table.rows, start=1)
        for c, cell in enumerate(row.cells, start=1)
        if _flat(cell.text)
    }


def _recorded_cells(texts: dict[str, str], head: str) -> dict[tuple[int, int], str]:
    """The cells the build recorded under ``head``, as :func:`_cells` reads a table."""
    out = {}
    for name, text in texts.items():
        found = _CELL.fullmatch(name.removeprefix(f"{head}.")) if name.startswith(head) else None
        if found and _flat(text):
            out[(int(found[1]), int(found[2]))] = _flat(text)
    return out


def _paragraphs(texts: Iterable[str]) -> list[str]:
    return [flat for text in texts if (flat := _flat(text))]


def _flat(text: str) -> str:
    return " ".join(text.split())
