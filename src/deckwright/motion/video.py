"""What a movie needs in the slide's one timing tree: its ``p:video`` node, and where it starts
with its slide, the step that plays it and the click that pauses it."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import count
from typing import Iterator, Mapping, Sequence

from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

from deckwright.motion._tree import _A, _P, attach, main_sequence_xml

_AT_ONCE = '<p:stCondLst><p:cond delay="0"/></p:stCondLst>'


@dataclass(frozen=True)
class Playback:
    """How a movie plays: ``auto_ms`` is its clip's length where it starts with its slide, and
    None where it waits for a click; ``loop`` repeats it without end."""

    auto_ms: int | None = None
    loop: bool = False


def add_video_nodes(
    slide, spids: Sequence[int], plays: Mapping[int, Playback] | None = None
) -> None:
    """Give each movie in ``spids`` its timing node, beside whatever build the slide carries.

    Call it once the slide's builds are written: they refuse a slide that already has a
    timing tree. The nodes go before the first interactive sequence, where PowerPoint
    writes them. ``plays`` says which movies loop, and which start with the slide: those
    share the main sequence's first step, and each is paused by a click on itself.
    """
    if not spids:
        return
    play = {spid: (plays or {}).get(spid, Playback()) for spid in spids}
    starts = {spid: p.auto_ms for spid, p in play.items() if p.auto_ms is not None}
    timing = slide._element.find(qn("p:timing"))
    if timing is None:
        ids = count(2)
        main = _started(starts, ids) if starts else ""
        nodes = "".join(_node(next(ids), spid, play[spid]) for spid in spids)
        pauses = "".join(_pause(spid, ids) for spid in starts)
        attach(
            slide,
            f'<p:timing xmlns:p="{_P}" xmlns:a="{_A}"><p:tnLst><p:par>'
            f'<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            f"{main}{nodes}{pauses}</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>",
        )
        return
    root = timing.find("/".join(map(qn, ("p:tnLst", "p:par", "p:cTn", "p:childTnLst"))))
    at = next((i for i, child in enumerate(root) if _kind(child) == "interactiveSeq"), len(root))
    ids = count(1 + max(int(ctn.get("id")) for ctn in timing.iter(qn("p:cTn"))))
    root[at:at] = [parse_xml(_node(next(ids), spid, play[spid])) for spid in spids]
    if not starts:
        return
    sequence = next((child for child in root if _kind(child) == "mainSeq"), None)
    if sequence is None:
        root.insert(0, _parsed(_started(starts, ids)))
    else:
        main = sequence.find(qn("p:cTn"))
        steps = main.find(qn("p:childTnLst"))
        steps.insert(0, _parsed(_start_step(starts, ids, main=int(main.get("id")))))
    root.extend(_parsed(_pause(spid, ids)) for spid in starts)


def _kind(node) -> str | None:
    ctn = node.find(qn("p:cTn"))
    return None if ctn is None else ctn.get("nodeType")


def _parsed(xml: str):
    return parse_xml(f'<p:childTnLst xmlns:p="{_P}">{xml}</p:childTnLst>')[0]


def _node(cid: int, spid: int, play: Playback) -> str:
    repeat = ' repeatCount="indefinite"' if play.loop else ""
    return (
        f'<p:video xmlns:p="{_P}"><p:cMediaNode vol="80000">'
        f'<p:cTn id="{cid}"{repeat} fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/>'
        f'</p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f"</p:cMediaNode></p:video>"
    )


def _started(starts: Mapping[int, int], ids: Iterator[int]) -> str:
    """A main sequence holding nothing but the step that plays ``starts``."""
    main = next(ids)
    return main_sequence_xml(_start_step(starts, ids, main=main), cid=main)


def _start_step(starts: Mapping[int, int], ids: Iterator[int], *, main: int) -> str:
    """The step of the sequence numbered ``main`` that begins with it and plays each movie in
    ``starts`` for its length in ms."""
    begin, together = next(ids), next(ids)
    effects = ""
    for spid, length in starts.items():
        effects += (
            f'<p:par><p:cTn id="{next(ids)}" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" '
            f'nodeType="{"withEffect" if effects else "afterEffect"}">{_AT_ONCE}<p:childTnLst>'
            f'<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="{next(ids)}" dur="{length}" fill="hold"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>'
        )
    return (
        f'<p:par><p:cTn id="{begin}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
        f'<p:cond evt="onBegin" delay="0"><p:tn val="{main}"/></p:cond></p:stCondLst><p:childTnLst>'
        f'<p:par><p:cTn id="{together}" fill="hold">{_AT_ONCE}<p:childTnLst>{effects}</p:childTnLst></p:cTn></p:par>'
        f"</p:childTnLst></p:cTn></p:par>"
    )


def _pause(spid: int, ids: Iterator[int]) -> str:
    """The sequence a click on the movie runs: it pauses the movie, or starts it again."""
    listen = f'<p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cond>'
    return (
        f'<p:seq concurrent="1" nextAc="seek">'
        f'<p:cTn id="{next(ids)}" restart="whenNotActive" fill="hold" evtFilter="cancelBubble" nodeType="interactiveSeq">'
        f'<p:stCondLst>{listen}</p:stCondLst><p:endSync evt="end" delay="0"><p:rtn val="all"/></p:endSync>'
        f'<p:childTnLst><p:par><p:cTn id="{next(ids)}" fill="hold">{_AT_ONCE}<p:childTnLst>'
        f'<p:par><p:cTn id="{next(ids)}" fill="hold">{_AT_ONCE}<p:childTnLst>'
        f'<p:par><p:cTn id="{next(ids)}" presetID="2" presetClass="mediacall" presetSubtype="0" fill="hold" '
        f'nodeType="clickEffect">{_AT_ONCE}<p:childTnLst>'
        f'<p:cmd type="call" cmd="togglePause"><p:cBhvr><p:cTn id="{next(ids)}" dur="1" fill="hold"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>'
        f"</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>"
        f"<p:nextCondLst>{listen}</p:nextCondLst></p:seq>"
    )
