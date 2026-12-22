"""The ``p:video`` node a movie needs, written into the slide's one timing tree."""

from __future__ import annotations

from typing import Sequence

from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

from deckwright.motion._tree import _A, _P, attach


def add_video_nodes(slide, spids: Sequence[int]) -> None:
    """Give each movie in ``spids`` its timing node, beside whatever build the slide carries.

    Call it once the slide's builds are written: they refuse a slide that already has a
    timing tree. The nodes go before the first interactive sequence, where PowerPoint
    writes them.
    """
    if not spids:
        return
    timing = slide._element.find(qn("p:timing"))
    if timing is None:
        nodes = "".join(_node(cid, spid) for cid, spid in enumerate(spids, start=2))
        attach(
            slide,
            f'<p:timing xmlns:p="{_P}" xmlns:a="{_A}"><p:tnLst><p:par>'
            f'<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            f"{nodes}</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>",
        )
        return
    root = timing.find("/".join(map(qn, ("p:tnLst", "p:par", "p:cTn", "p:childTnLst"))))
    at = next((i for i, child in enumerate(root) if _interactive(child)), len(root))
    first = 1 + max(int(ctn.get("id")) for ctn in timing.iter(qn("p:cTn")))
    root[at:at] = [parse_xml(_node(first + i, spid)) for i, spid in enumerate(spids)]


def _interactive(node) -> bool:
    ctn = node.find(qn("p:cTn"))
    return ctn is not None and ctn.get("nodeType") == "interactiveSeq"


def _node(cid: int, spid: int) -> str:
    return (
        f'<p:video xmlns:p="{_P}"><p:cMediaNode vol="80000">'
        f'<p:cTn id="{cid}" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/>'
        f'</p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f"</p:cMediaNode></p:video>"
    )
