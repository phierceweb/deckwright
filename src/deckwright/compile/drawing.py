"""A theme's presentation with no slides on it, and one slide of a spec drawn onto it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import deckwright.components  # noqa: F401 — import registers the built-in body components
from deckwright.compile.background import flatten_master_background
from deckwright.compile.eastasian import mark_east_asian
from deckwright.compile.language import mark_language, nearest
from deckwright.compile.manifest import ManifestRecorder
from deckwright.layouts.compose import render_slide
from deckwright.layouts.number import write_number
from deckwright.layouts.registry import SlideCtx
from deckwright.layouts.resolve import pick_compose_layout
from deckwright.spec.model import DeckSpec, SlideSpec
from deckwright.theme import Theme, blank_presentation
from deckwright.utils.deck import delete_slide, open_presentation
from deckwright.utils.shapes import notes as set_notes


@dataclass(frozen=True)
class Canvas:
    """The presentation a deck's slides are added to, and the layout they are added on."""

    prs: Any
    layout: Any


def open_canvas(theme: Theme) -> Canvas:
    """``theme``'s template without its sample slides, or a blank canvas if it names none."""
    if theme.template is None:
        prs = blank_presentation(slide_w=theme.scale.slide_w, slide_h=theme.scale.slide_h)
    else:
        prs = open_presentation(theme.template)
    _drop_template_slides(prs, theme)
    flatten_master_background(prs, _rgb(theme.palette.pair("page").bg))
    return Canvas(prs, pick_compose_layout(prs, prefer=theme.compose_layout))


def _drop_template_slides(prs, theme: Theme) -> None:
    """Remove the template's own sample slides, newest index first."""
    if not theme.drop_template_slides:
        return
    for index in reversed(range(len(prs.slides._sldIdLst))):
        delete_slide(prs, index)


def draw_slide(
    slide_spec: SlideSpec, *, spec: DeckSpec, on: Canvas, theme: Theme, manifest: ManifestRecorder
) -> SlideCtx:
    """``slide_spec``, one of ``spec``'s, as a new last slide of ``on``.

    Raises:
        LayoutError: a placement cannot draw what it was given. The rest of the slide is not
            drawn: its reveals and chrome act on what its placements drew.
    """
    slide = on.prs.slides.add_slide(on.layout)
    for empty in list(slide.placeholders):  # cloned off the layout; the build fills none
        empty._element.getparent().remove(empty._element)
    if slide_spec.hidden:
        slide._element.set("show", "0")
    manifest.begin_slide(
        slide_spec.index,
        background=slide_spec.background.pair,
        section=slide_spec.section,
        notes=slide_spec.notes,
        chrome=slide_spec.chrome_preset,
        hidden=slide_spec.hidden,
    )
    ctx = SlideCtx(
        slide=slide,
        theme=theme,
        spec=slide_spec,
        manifest=manifest,
        sections=spec.sections,
        base=spec.source.resolve().parent,
    )
    render_slide(ctx)
    if spec.numbers:
        write_number(ctx)
    cjk, other = nearest(slide_spec.lang, spec.lang)
    mark_east_asian(
        slide, ea=theme.ea, lang=cjk, where=f"{spec.source.name}: slide {slide_spec.index}"
    )
    if other:
        mark_language(slide.shapes._spTree, other)
    if slide_spec.notes:
        set_notes(slide, slide_spec.notes)
        if other:
            mark_language(slide.notes_slide.notes_text_frame._txBody, other)
    return ctx


def _rgb(hex_value: str) -> tuple[int, int, int]:
    value = hex_value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
