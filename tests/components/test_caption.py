"""`caption:` under a chart or a table: what a successful build never reaches, and the wiring
the built output hides — which shape it is, what it reveals with, and the room it takes."""

from __future__ import annotations

import pytest

import deckwright.components  # noqa: F401
from deckwright.errors import LayoutError
from deckwright.layouts.components import get_component
from deckwright.theme.model import Rect

_DATA = [{"category": "Q1", "value": 12}, {"category": "Q2", "value": 34}]
_SOURCE = "Source: the 2025 survey"
_EMU = 914400


def _placed(ctx):
    ctx.manifest.origin = f"s1.p1.{ctx.component}"
    return ctx


def _chart(ctx_factory, **body):
    chart = {"kind": "column", "alt": "A chart", "data": _DATA, **body}
    return _placed(ctx_factory({"chart": chart}))


def _table(ctx_factory, **body):
    return _placed(ctx_factory({"table": {"header": ["A", "B"], "rows": [["1", "2"]], **body}}))


def _shape(ctx, name_end):
    return next(s for s in ctx.slide.shapes if s.name.endswith(name_end))


@pytest.mark.parametrize("given", [True, ["a", "b"], "  ", {"text": "x"}])
@pytest.mark.parametrize("make", [_chart, _table], ids=["chart", "table"])
def test_a_caption_that_is_not_words_is_refused(ctx_factory, make, given):
    ctx = make(ctx_factory, caption=given)
    with pytest.raises(LayoutError, match=r"'caption' is the line set under the figure, so it"):
        get_component(ctx.component)(ctx)


def test_a_caption_taking_more_than_half_a_charts_placement_is_refused(ctx_factory):
    ctx = _chart(ctx_factory, caption="A caption long enough to wrap onto many lines. " * 8)
    ctx.rect = Rect(1.0, 1.0, 4.0, 2.0)
    with pytest.raises(
        LayoutError, match=r"the caption needs \d\.\d\din of the placement's 2\.00in, more than"
    ):
        get_component("chart")(ctx)


def test_a_chart_gives_its_caption_the_foot_of_the_placement(ctx_factory):
    ctx = _chart(ctx_factory, caption=_SOURCE)
    rect = ctx.body_rect
    result = get_component("chart")(ctx)
    frame = next(s for s in ctx.slide.shapes if s.has_chart)
    caption = _shape(ctx, ".caption")
    assert frame.top / _EMU == pytest.approx(rect.top)
    assert caption.left == frame.left and caption.width == frame.width
    assert (caption.top + caption.height) / _EMU == pytest.approx(rect.top + rect.height, abs=1e-4)
    assert caption.top > frame.top + frame.height
    assert result.height == pytest.approx(rect.height, abs=1e-4)
    assert result.groups == [[(frame.shape_id, "datum"), (caption.shape_id, "text")]]


@pytest.mark.parametrize("make", [_chart, _table], ids=["chart", "table"])
def test_the_caption_is_recorded_by_name_at_the_caption_rung_in_muted_ink(ctx_factory, make):
    ctx = make(ctx_factory, caption=_SOURCE)
    get_component(ctx.component)(ctx)
    (record,) = [r for r in ctx.manifest.slides[0].shapes if r.name.endswith(".caption")]
    assert record.name == f"s1.p1.{ctx.component}.caption"
    assert (record.text, record.font_pt, record.fg) == (_SOURCE, 13.0, "573C65")
    assert _shape(ctx, ".caption").name == record.name


def test_a_table_caption_follows_its_last_row_and_reveals_with_it(ctx_factory):
    ctx = _table(ctx_factory, caption=_SOURCE)
    result = get_component("table")(ctx)
    frame = next(s for s in ctx.slide.shapes if s.has_table)
    caption = _shape(ctx, ".caption")
    table_foot = frame.top + sum(row.height for row in frame.table.rows)
    assert caption.top > table_foot
    assert (caption.top + caption.height - frame.top) / _EMU == pytest.approx(result.height)
    assert result.groups == [[(frame.shape_id, "text"), (caption.shape_id, "text")]]


def test_a_table_too_tall_counts_its_caption(ctx_factory):
    ctx = _table(ctx_factory, caption=_SOURCE)
    rows = sum(r.height for r in _built_rows(ctx_factory)) / _EMU
    ctx.rect = Rect(1.0, 1.0, 6.0, rows + 0.01)
    with pytest.raises(LayoutError, match=r"2 rows and the caption need \d\.\d\din of height"):
        get_component("table")(ctx)


def _built_rows(ctx_factory):
    ctx = _table(ctx_factory)
    get_component("table")(ctx)
    return next(s for s in ctx.slide.shapes if s.has_table).table.rows


def test_a_table_sets_its_rows_tight_to_leave_its_caption_room(ctx_factory):
    """Two spans that overlap a row are sized evenly until that overruns the room; the room
    is what the caption leaves, not the whole placement."""
    tall = "words enough to wrap " * 6
    rows = [[{"text": tall, "down": 2}, "a"], [{"text": tall, "down": 2}], ["b"]]
    roomy = _placed(ctx_factory({"table": {"rows": rows}}))
    roomy.rect = Rect(1.0, 1.0, 4.0, 7.0)
    room = get_component("table")(roomy).height

    ctx = _placed(ctx_factory({"table": {"rows": rows, "caption": _SOURCE}}))
    ctx.rect = Rect(1.0, 1.0, 4.0, 7.0)
    under = get_component("table")(ctx).height - room
    ctx = _placed(ctx_factory({"table": {"rows": rows, "caption": _SOURCE}}))
    ctx.rect = Rect(1.0, 1.0, 4.0, room + under - 0.01)
    assert get_component("table")(ctx).height < room + under - 0.01
