"""Tell each run that carries no Chinese, Japanese or Korean words which language it is in.

``lang:`` can be stated on the deck and on a slide, and a CJK tag and another mark different
runs, so each kind is resolved apart.
"""

from __future__ import annotations

from typing import Any

from pptx.oxml.ns import qn

from deckwright.utils._cjk import names_script, script_of


def nearest(slide: str | None, deck: str | None) -> tuple[str | None, str | None]:
    """The CJK tag and the other tag a slide's runs take: each its own where ``slide`` is of
    that kind, else the deck's where ``deck`` is."""
    stated = [tag for tag in (slide, deck) if tag]
    cjk = next((tag for tag in stated if script_of(tag)), None)
    other = next((tag for tag in stated if not script_of(tag)), None)
    return cjk, other


def mark_language(tree: Any, lang: str) -> None:
    """Write ``lang`` onto every run and field under ``tree`` that states no language and
    holds no Han, kana or hangul."""
    for run in list(tree.iter(qn("a:r"), qn("a:fld"))):
        if names_script(run.findtext(qn("a:t")) or ""):
            continue
        properties = run.find(qn("a:rPr"))
        if properties is None:
            properties = run.makeelement(qn("a:rPr"), {})
            run.insert(0, properties)
        if properties.get("lang") is None:
            properties.set("lang", lang)
