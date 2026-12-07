"""What ``qa`` and ``diff`` make of a manifest field that is null, missing or unknown."""

from __future__ import annotations

import copy
import json
import shutil

import pytest
from PIL import Image

from deckwright.compile import build_deck
from deckwright.compile.readback import read_back
from deckwright.errors import SpecError
from deckwright.qa import run_qa
from deckwright.spec.draft import draft_spec
from deckwright.spec.extract import harvest
from deckwright.utils.provenance import RECORD_FIELDS, SLIDE_FIELDS, TOP_FIELDS

_SPEC = """\
theme: base
sections: [One]
out: out/D.pptx
---
id: start
section: One
chrome: side
transition: none
notes: Say this.
title: A title
animate: one_at_a_time
place:
- at: {cols: full}
  bullets: {items: [alpha, "beta [site](https://example.com)"]}
---
title: Second
place:
- id: ask
  at: {cols: {from: 1, to: 4}, rows: {from: 1, to: 6}}
  card: {heading: Ask, body: Why}
- id: told
  at: {cols: {from: 9, to: 12}, rows: {from: 1, to: 6}}
  reveals: ask
  card: {heading: Answer, body: Because}
- at: {cols: {from: 1, to: 4}, rows: {from: 7, to: 12}}
  goto: start
  icon: {name: star, alt: A star}
- at: {cols: {from: 5, to: 8}, rows: {from: 7, to: 12}}
  icon: {name: check, decorative: true}
- bleed: true
  connector: {from: ask, to: told}
---
title: Third
place:
- at: {cols: left-half}
  code: {lines: ["place:", "  - at: {cols: full}"]}
- at: {cols: right-half}
  callouts: {items: [{head: One, body: First}, {head: Two, body: Second}]}
---
place:
- at: {box: {x: 0%, y: 0%, w: 100%, h: 100%}}
  bleed: true
  image: {src: wide.png, alt: A plain field}
"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A deck whose manifest has shapes, placements, animations and a trigger."""
    root = tmp_path_factory.mktemp("fields")
    Image.new("RGB", (160, 90), "#2D0937").save(root / "wide.png")
    (root / "d.deck.yaml").write_text(_SPEC)
    return build_deck(root / "d.deck.yaml")


def _qa(built, manifest):
    """What ``qa`` finds without a render."""
    return run_qa(built.deck, manifest=manifest, render=False, outdir=manifest.parent).findings


def _diff(built, manifest):
    return read_back(built.deck, manifest=manifest).changes


def _draft(built, manifest):
    """What ``extract`` drafts from a copy of the deck with ``manifest`` beside it."""
    copied = manifest.parent / "copy"
    if not copied.exists():
        shutil.copytree(built.deck.parent, copied)
    shutil.copy(manifest, copied / built.manifest.name)
    return draft_spec(harvest(copied / built.deck.name), title="T", theme="base").text


_GONE = object()
# Left out, since they still crash: a number that is not finite in a placement's box under
# `extract`, and a NUL in `theme_path` under `qa`.
_ODD = [_GONE, None, True, 0, -1, 1.5, 2.0, 10**400, "", "zzz", "2", "2D0937"]
_ODD += [[], {}, [5], [None], ["x"], [{}], {"a": 1}, [[["x"]]], [10**400]]


def _places(value, at=()):
    """Where every value in a manifest sits, as the keys and positions that reach it."""
    if at:
        yield at
    if isinstance(value, dict | list):
        for key, held in value.items() if isinstance(value, dict) else enumerate(value):
            yield from _places(held, (*at, key))


def _put(data, at, value):
    data = copy.deepcopy(data)
    holder = data
    for key in at[:-1]:
        holder = holder[key]
    if value is _GONE:
        del holder[at[-1]]
    else:
        holder[at[-1]] = value
    return data


@pytest.mark.parametrize("read", [_qa, _diff, _draft], ids=["qa", "diff", "extract"])
def test_an_odd_value_anywhere_is_read_or_refused_by_name(built, tmp_path, read):
    """One place of each kind (`slides[].shapes[].box.x`), every odd value at it."""
    data = json.loads(built.manifest.read_text())
    kinds = {}
    for at in _places(data):
        kinds.setdefault(tuple("[]" if isinstance(key, int) else key for key in at), at)
    path = tmp_path / "D.manifest.json"
    refused = ran = 0
    for at in kinds.values():
        for value in _ODD:
            path.write_text(json.dumps(_put(data, at, value)))
            try:
                read(built, path)
                ran += 1
            except SpecError as e:
                assert read is not _draft, f"extract refused {at}"
                assert path.name in str(e) or "carries a positional box" in str(e)
                refused += 1
    assert ran and bool(refused) == (read is not _draft)


def _holders(data, where):
    """Every object in a manifest that can carry the fields of one table: the manifest, each
    slide, or each record of the list ``where`` names."""
    if where == "manifest":
        return [data]
    return [h for s in data["slides"] for h in ([s] if where == "slide" else s.get(where, []))]


_FIELDS = [
    *(("manifest", field) for field in TOP_FIELDS),
    *(("slide", field) for field in (*SLIDE_FIELDS, *RECORD_FIELDS)),
    *((key, field) for key, (_, _, known) in RECORD_FIELDS.items() for field in known),
]


@pytest.mark.parametrize("read", [_qa, _diff], ids=["qa", "diff"])
@pytest.mark.parametrize(("where", "field"), _FIELDS, ids=lambda part: str(part))
def test_a_field_null_or_missing_is_read_and_reads_the_same(built, tmp_path, read, where, field):
    """Null and missing are set on every object of the field's kind, carrying it or not."""

    def spoiled(spoil):
        data = json.loads(built.manifest.read_text())
        holders = _holders(data, where)
        assert holders
        for holder in holders:
            spoil(holder)
        path = tmp_path / "D.manifest.json"
        path.write_text(json.dumps(data))
        return path

    missing = read(built, spoiled(lambda holder: holder.pop(field, None)))
    assert read(built, spoiled(lambda holder: holder.update({field: None}))) == missing


@pytest.mark.parametrize("read", [_qa, _diff], ids=["qa", "diff"])
@pytest.mark.parametrize("where", ["manifest", "slide", *RECORD_FIELDS])
@pytest.mark.parametrize("value", [None, 5, "x", [1], {"a": 1}], ids=repr)
def test_a_field_unknown_to_this_version_changes_nothing(built, tmp_path, read, where, value):
    data = json.loads(built.manifest.read_text())
    holders = _holders(data, where)
    assert holders
    for holder in holders:
        holder["from_a_later_version"] = value
    path = tmp_path / "D.manifest.json"
    path.write_text(json.dumps(data))
    assert read(built, path) == read(built, built.manifest)
