"""Main-sequence shape builds — reveal as the slide is advanced.

Both emit a ``<p:bldLst>`` alongside the timing. Omitting the bldLst is what makes
PowerPoint open the file with "needs repair" and strip the timing.
"""

from __future__ import annotations

from collections.abc import Collection

from deckwright.errors import LayoutError

from deckwright.motion._tree import (
    _A,
    _EFFECTS,
    _P,
    attach,
    bld_p_list,
    text_bearing,
    timing_xml,
)

#: The entrance kinds a motion role may bind to.
ENTRANCES = tuple(sorted(_EFFECTS))


def _fade_entrance_xml(
    target_spids, *, start_id: int, stagger_ms: int = 0, grouped: set[int] | None = None
) -> str:
    """One ``clickEffect``/``withEffect`` fade-in node per spid, sharing one click.

    ``grouped`` names the spids that got a build-list entry, and only those may carry
    ``grpId`` — the attribute's only job is to name such an entry. ``None`` means all.
    """
    effects = ""
    cid = start_id
    for i, spid in enumerate(target_spids):
        grp = ' grpId="0"' if grouped is None or int(spid) in grouped else ""
        node = "clickEffect" if i == 0 else "withEffect"
        e, cset, canim = cid, cid + 1, cid + 2
        cid += 3
        effects += (
            f'<p:par><p:cTn id="{e}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold"{grp} nodeType="{node}">'
            f'<p:stCondLst><p:cond delay="{i * stagger_ms}"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{cset}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
            f"<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>"
            f'<p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{canim}" dur="500"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
            f"</p:childTnLst></p:cTn></p:par>"
        )
    return effects


def add_click_build(slide, target_spids, stagger_ms: int = 0) -> None:
    """Reveal all ``target_spids`` on one click, each with a fade entrance.

    ``stagger_ms`` cascades them in list order on that click; ``0`` keeps them
    simultaneous.
    """
    builds = bld_p_list(slide, target_spids)
    effects = _fade_entrance_xml(
        target_spids, start_id=5, stagger_ms=stagger_ms, grouped=text_bearing(slide, target_spids)
    )
    attach(slide, timing_xml(effects, builds))


def add_click_sequence(
    slide,
    groups,
    stagger_ms: int = 0,
    *,
    beat_ms: int | None = None,
    chain: Collection[int] = (),
) -> None:
    """Reveal ``groups`` one per click.

    Each group is a list whose items are ``spid`` (default fade), ``(spid, kind)`` with
    ``kind`` in :data:`ENTRANCES`, or ``(spid, kind, paragraph)`` to reveal one paragraph
    of a text box; items in a group reveal together.
    ``stagger_ms`` cascades a group's items in list order on its single click.
    ``chain`` names groups, by 0-based position, that start on their own ``beat_ms``
    (0 when unset) after the group before them finishes, instead of waiting for a click.
    ``beat_ms`` with no ``chain`` chains every group after the first onto one click.

    A chained group is written the way PowerPoint writes an *After Previous* effect: an
    inner step of the click it follows, starting when the steps before it end — not a
    click of its own with a delay on it.
    """
    P, A = _P, _A
    clickgroups, builds = click_groups_xml(
        slide, groups, stagger_ms, beat_ms=beat_ms, chain=chain, start_id=3
    )
    bld = f"<p:bldLst>{builds}</p:bldLst>" if builds else ""
    xml = (
        f'<p:timing xmlns:p="{P}" xmlns:a="{A}"><p:tnLst><p:par>'
        f'<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        f"{clickgroups}"
        f"</p:childTnLst></p:cTn>"
        f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        f"</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>"
        f"{bld}</p:timing>"
    )
    attach(slide, xml)


def click_groups_xml(
    slide,
    groups,
    stagger_ms: int = 0,
    *,
    beat_ms: int | None = None,
    chain: Collection[int] = (),
    start_id: int,
) -> tuple[str, str]:
    """``groups`` as main-sequence click wrappers numbered from ``start_id``, and the
    ``<p:bldP>`` entries their text-bearing shapes need. ``beat_ms`` and ``chain`` as
    :func:`add_click_sequence` takes them."""
    EFFECTS = _EFFECTS
    chained = set(chain) if chain else set(range(1, len(groups))) if beat_ms is not None else set()
    if 0 in chained or any(not 0 <= g < len(groups) for g in chained):
        raise LayoutError(
            f"chain {sorted(chained)} names a group that cannot follow another: the first "
            f"group has nothing before it, and there are {len(groups)} groups"
        )
    beat = beat_ms or 0
    items = [_item(item) for group in groups for item in group]
    all_spids = list(dict.fromkeys(spid for spid, _, _ in items))
    by_paragraph = {spid for spid, _, para in items if para is not None}
    built = text_bearing(slide, all_spids)
    builds = bld_p_list(slide, [s for s in all_spids if s not in by_paragraph]) + "".join(
        f'<p:bldP spid="{s}" grpId="0" build="p"/>'
        for s in all_spids
        if s in by_paragraph and s in built
    )
    # Numbered in document order — click, then its steps, then their effects — as PowerPoint does.
    ids = iter(range(start_id, 1_000_000))
    clicks: list[tuple[int, list[str]]] = []  # per click, its id and its inner steps
    step_start = 0  # when the current inner step starts, from its click
    step_end = 0  # when everything so far on this click has finished
    for gi, group in enumerate(groups):
        auto = gi in chained
        if not auto:
            clicks.append((next(ids), []))
            step_start, step_end = 0, 0
        else:
            step_start = step_end
        step_id = next(ids)
        lead = beat if auto else 0
        effects = ""
        finish = step_start
        for i, item in enumerate(group):
            spid, kind, para = _item(item)
            target = (
                f'<p:spTgt spid="{spid}"/>'
                if para is None
                else f'<p:spTgt spid="{spid}"><p:txEl><p:pRg st="{para}" end="{para}"/></p:txEl></p:spTgt>'
            )
            pid, psub, filt, dur = EFFECTS[kind]
            grp = ' grpId="0"' if int(spid) in built else ""
            first = "afterEffect" if auto else "clickEffect"
            node = first if i == 0 else "withEffect"
            delay = lead + i * stagger_ms
            finish = max(finish, step_start + delay + dur)
            e, cset, canim = next(ids), next(ids), next(ids)
            effects += (
                f'<p:par><p:cTn id="{e}" presetID="{pid}" presetClass="entr" presetSubtype="{psub}" fill="hold"{grp} nodeType="{node}">'
                f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
                f'<p:set><p:cBhvr><p:cTn id="{cset}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f"<p:tgtEl>{target}</p:tgtEl>"
                f"<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>"
                f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animEffect transition="in" filter="{filt}"><p:cBhvr><p:cTn id="{canim}" dur="{dur}"/>'
                f"<p:tgtEl>{target}</p:tgtEl></p:cBhvr></p:animEffect>"
                f"</p:childTnLst></p:cTn></p:par>"
            )
        step_end = max(step_end, finish)
        clicks[-1][1].append(
            f'<p:par><p:cTn id="{step_id}" fill="hold"><p:stCondLst><p:cond delay="{step_start}"/></p:stCondLst>'
            f"<p:childTnLst>{effects}</p:childTnLst></p:cTn></p:par>"
        )
    clickgroups = "".join(
        f'<p:par><p:cTn id="{click_id}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
        f"<p:childTnLst>{''.join(steps)}</p:childTnLst></p:cTn></p:par>"
        for click_id, steps in clicks
    )
    return clickgroups, builds


def _item(item) -> tuple[int, str, int | None]:
    """``(spid, kind, paragraph)`` from an id, an ``(id, kind)`` or ``(id, kind, paragraph)``."""
    if not isinstance(item, (tuple, list)):
        return int(item), "fade", None
    return int(item[0]), item[1], item[2] if len(item) > 2 else None
