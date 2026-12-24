"""Read a slide's timing tree back: what each sequence reveals, how many clicks it spends, and how
each movie plays."""

from __future__ import annotations

_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_CTN, _CMD = f"{{{_P}}}cTn", f"{{{_P}}}cmd"
_CONDS = f"{{{_P}}}stCondLst/{{{_P}}}cond"


def entrance_targets(node) -> set[int]:
    """Shape ids an entrance effect under ``node`` makes visible."""
    out: set[int] = set()
    for ctn in node.iter(f"{{{_P}}}cTn"):
        if ctn.get("presetClass") != "entr":
            continue
        for target in ctn.iter(f"{{{_P}}}spTgt"):
            if (spid := str(target.get("spid", ""))).isdigit():
                out.add(int(spid))
    return out


def sequences(root) -> tuple[list[tuple[int | None, set[int]]], set[int]]:
    """Each interactive ``(trigger, targets)``, and what the main sequence reveals. The click
    that only pauses the movie it lands on is a control of the movie, and is left out."""
    interactive: list[tuple[int | None, set[int]]] = []
    main: set[int] = set()
    for seq in root.iter(f"{{{_P}}}seq"):
        ctn = seq.find(_CTN)
        if ctn is None:
            continue
        if ctn.get("nodeType") == "mainSeq":
            main |= entrance_targets(ctn)
            continue
        if ctn.get("nodeType") != "interactiveSeq" or _only_pauses(ctn):
            continue
        body = ctn.find(f"{{{_P}}}childTnLst")
        interactive.append((_trigger(ctn), entrance_targets(body) if body is not None else set()))
    return interactive, main


def media_calls(root) -> dict[int, set[str]]:
    """How the slide's timing plays each movie, by shape id: ``start`` from its beginning as the
    slide arrives, ``pause`` by a click on the movie that does nothing else, or ``other``."""
    out: dict[int, set[str]] = {}
    for effect in root.iter(_CTN):
        if effect.get("presetClass") != "mediacall":
            continue
        how = "start" if _starts_with_the_slide(effect) else "other"
        listens = (c for c in effect.iterancestors(_CTN) if c.get("nodeType") == "interactiveSeq")
        if (sequence := next(listens, None)) is not None and _only_pauses(sequence):
            how = "pause"
        for target in effect.iter(f"{{{_P}}}spTgt"):
            if (spid := str(target.get("spid", ""))).isdigit():
                out.setdefault(int(spid), set()).add(how)
    return out


def self_starting(root) -> set[int]:
    """The movies that play as the slide arrives, by shape id, less those an effect brings in."""
    started = {spid for spid, how in media_calls(root).items() if "start" in how}
    return started - entrance_targets(root)


def looping(root) -> set[int]:
    """The movies whose own timing node repeats without end, by shape id."""
    return {
        int(target.get("spid"))
        for node in root.iter(f"{{{_P}}}cMediaNode")
        for target in node.iter(f"{{{_P}}}spTgt")
        if (ctn := node.find(_CTN)) is not None
        and ctn.get("repeatCount") == "indefinite"
        and str(target.get("spid", "")).isdigit()
    }


def _trigger(sequence) -> int | None:
    """The shape whose click runs an interactive ``sequence``."""
    target = sequence.find(f"{{{_P}}}stCondLst//{{{_P}}}spTgt")
    spid = "" if target is None else str(target.get("spid", ""))
    return int(spid) if spid.isdigit() else None


def _only_pauses(sequence) -> bool:
    """Whether every effect of an interactive ``sequence`` pauses the movie whose click runs it."""
    effects = [c for c in sequence.iter(_CTN) if c.get("presetClass")]
    calls = [(c, t) for e in effects for c in e.iter(_CMD) for t in c.iter(f"{{{_P}}}spTgt")]
    movie = str(_trigger(sequence))
    return len(calls) == len(effects) > 0 and all(
        call.get("cmd") == "togglePause" and target.get("spid") == movie for call, target in calls
    )


def _starts_with_the_slide(effect) -> bool:
    """Whether a media ``effect`` plays from the beginning in a step of the main sequence that
    begins with it."""
    around = list(effect.iterancestors(_CTN))  # its step, the click that holds it, the sequence
    if len(around) < 3 or around[2].get("nodeType") != "mainSeq":
        return False
    if not any(cond.get("evt") == "onBegin" for cond in around[1].iterfind(_CONDS)):
        return False
    first = [node.find(_CONDS) for node in (effect, around[0])]
    calls = {call.get("cmd") for call in effect.iter(_CMD)}
    return calls == {"playFrom(0.0)"} and all(
        cond is not None and cond.get("delay") == "0" for cond in first
    )


def clicks(root) -> int:
    """Clicks the main sequence spends: each click's first effect is a ``clickEffect``."""
    for seq in root.iter(f"{{{_P}}}seq"):
        ctn = seq.find(f"{{{_P}}}cTn")
        if ctn is not None and ctn.get("nodeType") == "mainSeq":
            return sum(
                1 for node in ctn.iter(f"{{{_P}}}cTn") if node.get("nodeType") == "clickEffect"
            )
    return 0
