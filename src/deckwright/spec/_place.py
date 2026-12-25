"""Validate a slide's ``place:`` list — one placement, its ``at:``, and how it sets text."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from deckwright.errors import SpecError
from deckwright.spec._scalars import boolean
from deckwright.spec.model import Placement
from deckwright.utils.shapes import ALIGNS, ANCHORS
from deckwright.utils.spans import Share, parse_box, parse_span
from deckwright.utils.keys import refuse_unknown

PLACEMENT_FIELDS = ("at", "id", "bleed", "align", "anchor", "reveals", "goto", "animate", "morph")
AT_FIELDS = ("cols", "rows", "box", "below", "column")


def _named(value: Any, key: str, *, where: str) -> str | None:
    """An author-written name that ends up as a shape name in the package.

    Control characters must be rejected here: lxml raises a bare ``ValueError`` for them
    deep inside the write. Metacharacters are fine — python-pptx escapes them.
    """
    if value is None:
        return None
    text = str(value)
    bad = next((c for c in text if c < " " or c == "\x7f"), None)
    if bad is not None:
        raise SpecError(
            f"{where}: {key} {text!r} contains the control character {bad!r}, which "
            f"cannot go into a shape name — use printable characters"
        )
    return text


def known_components() -> tuple[str, ...]:
    """Registered component names. Imported late: the registry reads this package's model."""
    import deckwright.components  # noqa: F401 — importing registers the built-ins
    from deckwright.layouts.components import registered_components

    return registered_components()


def place(value: Any, *, where: str) -> tuple[Placement, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise SpecError(f"{where}: 'place' must be a list, got {type(value).__name__}")
    placements: list[Placement] = []
    seen: set[str] = set()
    for n, entry in enumerate(value, start=1):
        spot = f"{where}: placement {n}"
        made = (
            _split(entry, where=spot)
            if isinstance(entry, dict) and "split" in entry
            else [_placement(entry, where=spot)]
        )
        for placement in made:
            if placement.id is not None:
                if placement.id in seen:
                    raise SpecError(f"{spot}: duplicate id {placement.id!r}")
                seen.add(placement.id)
            placements.append(placement)
    return tuple(placements)


def _split(entry: dict[str, Any], *, where: str) -> list[Placement]:
    """A band divided among its children, left to right: one placement in, several out."""
    refuse_unknown(
        entry,
        ("at", "split"),
        error=SpecError,
        where=where,
        lead="a placement with 'split' takes only 'at' and 'split'; unknown field",
        suggest=True,
    )
    children = entry["split"]
    if not isinstance(children, list) or not children:
        raise SpecError(
            f"{where}: 'split' is a non-empty list of placements to divide the band "
            f"among, got {children!r}"
        )
    raw = entry.get("at") or {}
    if isinstance(raw, dict) and "box" in raw:
        raise SpecError(
            f"{where}: 'split' divides a column band, so its 'at' takes "
            f"'cols' and 'rows', not 'box'"
        )
    if isinstance(raw, dict) and "below" in raw:
        raise SpecError(
            f"{where}: a 'split' has no depth of its own to hang; hang each of these below "
            f"{raw['below']!r} with an 'at' of its own"
        )
    # The band is the whole width unless narrowed: a split usually says only how deep.
    band = _at({"cols": "full", **raw} if isinstance(raw, dict) else raw, where=where)
    spans = [_share_span(c, where=f"{where}: split {i}") for i, c in enumerate(children, start=1)]
    total = sum(spans)
    out: list[Placement] = []
    taken = 0
    for i, (child, span) in enumerate(zip(children, spans, strict=True), start=1):
        spot = f"{where}: split {i}"
        body = {k: v for k, v in child.items() if k != "span"}
        if "at" in body:
            raise SpecError(f"{spot}: a split child has no 'at' — the band gives it its rectangle")
        at: dict[str, Any] = {"cols": Share(band=band["cols"], index=taken, span=span, total=total)}
        if "rows" in band:
            at["rows"] = band["rows"]
        out.append(replace(_placement({**body, "at": {"cols": "full"}}, where=spot), at=at))
        taken += span
    return out


def _share_span(child: Any, *, where: str) -> int:
    if not isinstance(child, dict):
        raise SpecError(f"{where}: expected a mapping, got {type(child).__name__}")
    span = child.get("span", 1)
    if not isinstance(span, int) or isinstance(span, bool) or span < 1:
        raise SpecError(f"{where}: 'span' is a whole number of shares, got {span!r}")
    return span


def _placement(entry: Any, *, where: str) -> Placement:
    if not isinstance(entry, dict):
        raise SpecError(f"{where}: expected a mapping, got {type(entry).__name__}")
    known = known_components()
    allowed = (*PLACEMENT_FIELDS, *known)
    refuse_unknown(entry, allowed, error=SpecError, where=where, suggest=True)
    keys = [k for k in entry if k not in PLACEMENT_FIELDS]
    if not keys:
        raise SpecError(
            f"{where}: no component — a placement needs exactly one component key; "
            f"known components: {', '.join(known)}"
        )
    if len(keys) > 1:
        raise SpecError(
            f"{where}: more than one component — found "
            f"{' and '.join(repr(k) for k in sorted(keys))}; give each its own placement"
        )

    name = keys[0]
    body = entry[name] if entry[name] is not None else {}
    if not isinstance(body, dict):
        raise SpecError(f"{where}: component {name!r} must be a mapping, got {type(body).__name__}")
    bleed = boolean(entry.get("bleed", False))
    if not isinstance(bleed, bool):
        raise SpecError(f"{where}: 'bleed' must be true or false, got {bleed!r}")
    if "at" not in entry and not bleed and name != "connector":
        raise SpecError(
            f"{where}: missing required field 'at' — a placement says where it goes, "
            f"unless it declares 'bleed: true' and is drawn off the canvas"
        )
    at = _at(entry["at"], where=where) if "at" in entry else {}
    if "below" in at and name == "connector":
        raise SpecError(
            f"{where}: a connector is drawn between the placements it joins; leave 'at' out"
        )
    if "below" in at and bleed:
        raise SpecError(
            f"{where}: a placement that bleeds is put where it says; give it a 'box:' in "
            f"place of 'below'"
        )
    return Placement(
        at=at,
        component=name,
        body=body,
        id=_named(entry.get("id"), "'id'", where=where),
        reveals=_named(entry.get("reveals"), "'reveals'", where=where),
        goto=_named(entry.get("goto"), "'goto'", where=where),
        morph=_named(entry.get("morph"), "'morph'", where=where),
        still=_still(entry, where=where),
        bleed=bleed,
        align=_choice(entry.get("align"), "align", ALIGNS, default="left", where=where),
        anchor=_choice(entry.get("anchor"), "anchor", ANCHORS, default="top", where=where),
        where=where,
    )


def _still(entry: dict[str, Any], *, where: str) -> bool:
    """``animate: none`` on a placement: the one value a placement's own ``animate`` takes."""
    if "animate" not in entry:
        return False
    if str(entry["animate"]) != "none":
        raise SpecError(
            f"{where}: a placement's 'animate' takes only none, which keeps it on screen "
            f"while the rest of the slide builds; got {entry['animate']!r} — how the rest "
            f"arrives is the slide's own animate:"
        )
    return True


def _choice(value: Any, key: str, options: tuple[str, ...], *, default: str, where: str) -> str:
    if value is None:
        return default
    if str(value) not in options:
        raise SpecError(f"{where}: {key!r} must be one of {', '.join(options)}, got {value!r}")
    return str(value)


def _at(value: Any, *, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SpecError(f"{where}: 'at' must be a mapping, got {type(value).__name__}")
    refuse_unknown(value, AT_FIELDS, error=SpecError, where=f"{where}: 'at'", suggest=True)
    if "below" in value:
        return _hung(value, where=where)
    if "column" in value:
        raise SpecError(
            f"{where}: 'column' is one of a table's, and nothing here says which table; add "
            f"'below' with the table's id:, or give 'cols' in its place"
        )
    if "box" in value:
        if "cols" in value or "rows" in value:
            raise SpecError(f"{where}: 'at.box' cannot be combined with 'cols' or 'rows'")
        return {"box": _box(value["box"], where=where)}
    if "cols" not in value:
        raise SpecError(f"{where}: 'at' needs 'cols', 'box' or 'below'")
    at: dict[str, Any] = {"cols": _span(value["cols"], "cols", where=where)}
    if "rows" in value:
        at["rows"] = _span(value["rows"], "rows", where=where)
    return at


def _hung(value: dict[str, Any], *, where: str) -> dict[str, Any]:
    """An ``at:`` that puts a placement below another, as wide as it, as one of its columns or
    as the grid's."""
    target = value["below"]
    if target is None or isinstance(target, (dict, list)):
        raise SpecError(f"{where}: 'below' is the id: of one other placement, got {target!r}")
    if "rows" in value or "box" in value:
        raise SpecError(
            f"{where}: 'below' sets the top; bound the placement above it with 'rows:' instead"
        )
    at: dict[str, Any] = {"below": str(target)}
    if "column" in value:
        if "cols" in value:
            raise SpecError(
                f"{where}: 'column' and 'cols' both set the width; keep 'column' to sit under "
                f"that column, or 'cols' to span the grid"
            )
        words = value["column"]
        if words is None or isinstance(words, (dict, list)):
            raise SpecError(
                f"{where}: 'column' is the words of one cell in the table's first row, got "
                f"{words!r}"
            )
        at["column"] = str(words)
    if "cols" in value:
        at["cols"] = _span(value["cols"], "cols", where=where)
    return at


def _span(value: Any, key: str, *, where: str) -> str | tuple[int, int]:
    return parse_span(value, key, where=f"{where}: 'at'", error=SpecError)


def _box(value: Any, *, where: str) -> tuple[float, float, float, float]:
    return parse_box(value, where=f"{where}: 'at'", error=SpecError)
