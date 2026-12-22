"""A deckwright slide's motion, read back off the timing its build wrote."""

from __future__ import annotations

import re

from pptx.oxml.ns import qn

from deckwright.motion.read import sequences
from deckwright.motion.transition import read_kind
from deckwright.spec._origin import origin_of


_CHROME = re.compile(r"^s\d+\.chrome(\.|$)")


def read_reveals(slide, *, keys: set[str]) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Each revealed placement's trigger, where a spec can say so, and a note, by placement,
    on each reveal it cannot: a part of a placement, a second trigger, a trigger outside
    ``keys`` (the placements drafted), a ring."""
    timing = slide._element.find(qn("p:timing"))
    if timing is None:
        return {}, []
    interactive, _ = sequences(timing)
    owner: dict[int, str] = {}
    for element in slide._element.iter(qn("p:cNvPr")):
        found = origin_of(str(element.get("name", "")))
        if found is not None and str(element.get("id")).isdigit():
            owner[int(str(element.get("id")))] = found.placement
    hidden: dict[str, dict[str, set[int]]] = {}  # target -> trigger -> the shapes it reveals
    for trigger, targets in interactive:
        source = owner.get(trigger) if trigger is not None else None
        if source is None:
            continue
        for spid in targets:
            if (target := owner.get(spid)) is not None and target != source:
                hidden.setdefault(target, {}).setdefault(source, set()).add(spid)
    wanted: dict[str, str] = {}
    notes: list[tuple[str, str]] = []
    for target, by in hidden.items():
        whole = {spid for spid, key in owner.items() if key == target}
        for source, revealed in by.items():
            if source not in keys:
                why = f"its reveal by {source} is left out, since {source} is not drafted"
            elif revealed != whole:
                why = f"part of it is revealed by {source}, and a spec reveals whole placements"
            elif target in wanted:
                why = f"it is also revealed by {source}, and a spec takes one trigger"
            elif _waits_on(wanted, source, target):
                why = f"its reveal by {source} is left out, since it would close a ring of reveals"
            else:
                wanted[target] = source
                continue
            notes.append((target, why))
    return wanted, notes


def _waits_on(wanted: dict[str, str], start: str, goal: str) -> bool:
    """Whether ``start`` is hidden until ``goal``, directly or down a chain of reveals."""
    while start in wanted:
        start = wanted[start]
        if start == goal:
            return True
    return False


def read_animate(slide) -> str | None:
    """The slide's ``animate:``, read off the main sequence its build wrote. A chrome line's
    own beat (``build: last``) is the line's, not the slide's."""
    timing = slide._element.find(qn("p:timing"))
    if timing is None:
        return None
    chart = next(timing.iter(qn("a:bldChart")), None)
    if chart is not None:
        return "by_series" if str(chart.get("bld", "")).startswith("series") else "by_category"
    main = _main(timing)
    if main is None:
        return None
    chrome = {int(s.shape_id) for s in slide.shapes if _CHROME.match(s.name or "")}
    beats = sum(
        1
        for c in main.iter(qn("p:cTn"))
        if c.get("nodeType") in ("clickEffect", "afterEffect") and not _targets(c) <= chrome
    )
    if beats > 1:
        return "one_at_a_time"
    return "together" if beats == 1 else None


def built_spids(slide) -> set[int]:
    """Every shape id the slide's main sequence reveals."""
    timing = slide._element.find(qn("p:timing"))
    main = _main(timing) if timing is not None else None
    return _targets(main) if main is not None else set()


def _main(timing):
    return next((c for c in timing.iter(qn("p:cTn")) if c.get("nodeType") == "mainSeq"), None)


def _targets(node) -> set[int]:
    """The shapes ``node`` builds, which one it only plays is not."""
    return {int(t.get("spid")) for t in node.iter(qn("p:spTgt")) if not _plays(t)}


def _plays(target) -> bool:
    return any(c.get("presetClass") == "mediacall" for c in target.iterancestors(qn("p:cTn")))


def media_calls(element) -> set[int]:
    """The shape ids the slide holding ``element`` starts, pauses or stops from its timing."""
    return {
        int(t.get("spid")) for t in element.getroottree().getroot().iter(qn("p:spTgt")) if _plays(t)
    }


def read_transition(slide) -> str | None:
    """``morph`` when the slide arrives on one; the one transition a spec states per slide."""
    return "morph" if read_kind(slide._element) == "morph" else None
