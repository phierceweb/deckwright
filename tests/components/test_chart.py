"""Tests for the ``chart`` body component — the consumer half of ChartSpec plus
the native renderer."""

from __future__ import annotations

import dataclasses

import pytest
from pptx.oxml.ns import qn

import deckwright.components  # noqa: F401 — registers the built-ins
from deckwright.errors import LayoutError
from deckwright.layouts.components import (
    as_body_result,
    get_component,
    registered_components,
    shape_id,
)
from deckwright.theme.defaults import DEFAULT_PAIRS
from deckwright.theme.model import Rect
from deckwright.theme.palette import build_palette

_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"

_CHART = {
    "kind": "column",
    "data": [
        {"category": "Q1", "value": 12},
        {"category": "Q2", "value": 34},
        {"category": "Q3", "value": 58},
        {"category": "Q4", "value": 91, "highlight": True},
    ],
}


def _ctx(ctx_factory, *, animate=None, **overrides):
    chart = {**_CHART, **overrides}
    return ctx_factory({"chart": chart}, animate=animate)


def test_a_native_chart_is_recorded_so_its_text_is_checkable(ctx_factory):
    ctx = _ctx(ctx_factory)
    get_component("chart")(ctx)
    assert {s.rendered for s in ctx.manifest.slides[0].shapes} == {"native"}
    assert ctx.manifest.slides[0].shapes[0].shape_id == ctx.slide.shapes[0].shape_id


def _drawn(ctx):
    get_component("chart")(ctx)
    frame = ctx.manifest.slides[0].shapes[0]
    return frame.ground, frame.fills


_ONE = [{"category": q, "value": 10 + i} for i, q in enumerate("ABCD")]
_TWO = [{"category": q, "values": {"North": 10, "South": 20}} for q in "ABCD"]
_MARKED = [{**_ONE[0], "highlight": True}, *_ONE[1:]]
_GREEN, _AQUA, _TEAL = "27B94C", "18CEDA", "4DB6AC"


@pytest.mark.parametrize(
    ("kind", "data", "fills"),
    [
        ("column", _ONE, [("", _GREEN, "accent-1")]),
        ("line", _TWO, [("North", _GREEN, "accent-1"), ("South", _AQUA, "accent-2")]),
        ("column", _TWO, [("North", _GREEN, "accent-1"), ("South", _AQUA, "accent-2")]),
        ("column", _MARKED, [("", _GREEN, "accent-1"), ("", "573C65", "muted")]),
        (
            "pie",
            _ONE[:3],
            [("", _GREEN, "accent-1"), ("", _AQUA, "accent-2"), ("", _TEAL, "accent-3")],
        ),
    ],
    ids=["one-series", "a-line", "two-series", "highlighted", "a-pie"],
)
def test_a_chart_records_each_colour_it_draws_and_what_it_stands_on(ctx_factory, kind, data, fills):
    ground, drawn = _drawn(ctx_factory({"chart": {"kind": kind, "data": data}}))
    assert ground == "FFFFFF"
    assert [(f["series"], f["colour"], f["role"]) for f in drawn] == fills


_LINES = ("line", "line-markers", "line-stacked", "line-stacked-100", "line-markers-stacked")
_LINES += ("line-markers-stacked-100", "radar", "radar-filled", "radar-markers")
_POINTS = ("xy-scatter", "xy-scatter-lines", "xy-scatter-lines-no-markers", "xy-scatter-smooth")
_POINTS += ("xy-scatter-smooth-no-markers",)


@pytest.mark.parametrize("kind", _LINES)
def test_a_chart_of_lines_records_the_colour_of_each(ctx_factory, kind):
    _, drawn = _drawn(ctx_factory({"chart": {"kind": kind, "data": _TWO}}))
    assert [(f["series"], f["colour"]) for f in drawn] == [("North", _GREEN), ("South", _AQUA)]


@pytest.mark.parametrize("kind", _POINTS)
def test_a_chart_of_points_records_their_colour(ctx_factory, kind):
    data = [{"x": 1.2, "y": 4.5}, {"x": 2.4, "y": 8.1}]
    _, drawn = _drawn(ctx_factory({"chart": {"kind": kind, "data": data}}))
    assert [(f["series"], f["colour"]) for f in drawn] == [("", _GREEN)]


def test_a_colour_that_is_no_roles_own_is_recorded_without_one(ctx_factory):
    """Two series under a highlight: every other mark fades toward the ground in its own hue."""
    data = [{**_TWO[0], "highlight": True}, *_TWO[1:]]
    _, drawn = _drawn(ctx_factory({"chart": {"kind": "column", "data": data}}))
    assert [(f["series"], f.get("role")) for f in drawn] == [
        ("North", "accent-1"),
        ("North", None),
        ("South", "accent-2"),
        ("South", None),
    ]


def _faded(drawn):
    return [(f["series"], f["colour"]) for f in drawn if f.get("faded")]


@pytest.mark.parametrize(
    ("kind", "marked", "faded"),
    [
        ("column", 0, [("North", "93DCA6"), ("South", "8CE6EC")]),
        ("bar-stacked", 3, [("North", "93DCA6"), ("South", "8CE6EC")]),
        ("column", None, []),
    ],
    ids=["the-first-row", "the-last-row", "no-highlight"],
)
def test_the_colours_a_highlight_faded_are_recorded_as_faded(ctx_factory, kind, marked, faded):
    data = [{**row, **({"highlight": True} if i == marked else {})} for i, row in enumerate(_TWO)]
    _, drawn = _drawn(ctx_factory({"chart": {"kind": kind, "data": data}}))
    assert _faded(drawn) == faded
    assert {f["colour"] for f in drawn if "faded" not in f} == {_GREEN, _AQUA}


def test_the_grey_a_highlight_leaves_one_series_in_is_recorded_as_faded(ctx_factory):
    _, drawn = _drawn(ctx_factory({"chart": {"kind": "column", "data": _MARKED}}))
    assert _faded(drawn) == [("", "573C65")]


def test_a_colour_the_marked_bar_shares_with_the_faded_ones_is_not_recorded_as_faded(
    ctx_factory, theme
):
    palette = build_palette({**theme.palette.roles, "muted": _GREEN}, pairs=DEFAULT_PAIRS)
    grey = dataclasses.replace(theme, palette=palette)
    data = [*_ONE[:2], {**_ONE[2], "highlight": True}, _ONE[3]]
    ctx = ctx_factory({"chart": {"kind": "column", "data": data}}, theme_override=grey)
    assert _drawn(ctx)[1] == [{"series": "", "colour": _GREEN, "role": "accent-1"}]


def test_two_accents_of_one_colour_are_each_named_for_their_own_series(ctx_factory, theme):
    palette = build_palette({**theme.palette.roles, "accent-2": _GREEN}, pairs=DEFAULT_PAIRS)
    twins = dataclasses.replace(theme, palette=palette)
    ctx = ctx_factory({"chart": {"kind": "column", "data": _TWO}}, theme_override=twins)
    assert [f["role"] for f in _drawn(ctx)[1]] == ["accent-1", "accent-2"]


def test_a_chart_on_a_panel_records_the_panel_as_its_ground(ctx_factory):
    ctx = ctx_factory({"chart": {"kind": "column", "data": _ONE}})
    ctx.painted.append((Rect(0.0, 0.0, 13.333, 7.5), "2D0937"))
    assert _drawn(ctx)[0] == "2D0937"


def test_the_native_path_places_a_chart_not_a_picture(ctx_factory):
    ctx = _ctx(ctx_factory)
    get_component("chart")(ctx)
    assert ctx.slide.shapes[0].has_chart


def test_it_reports_the_frames_height_not_its_width(ctx_factory):
    """``height > 0`` is satisfied by the frame's width just as well, and the body rect is
    always wider than tall — so the wrong dimension passes the whole suite."""
    ctx = _ctx(ctx_factory)
    result = as_body_result(get_component("chart")(ctx))
    frame = ctx.slide.shapes[0]
    assert frame.width != frame.height  # otherwise the assertion below cannot discriminate
    assert result.height == pytest.approx(frame.height / 914400)


def test_chart_is_registered():
    assert "chart" in registered_components()


def test_an_empty_chart_names_the_slide(ctx_factory):
    ctx = ctx_factory({"chart": {}})
    with pytest.raises(LayoutError, match=r"slide 1.*'kind' must be one of"):
        get_component("chart")(ctx)


def test_one_reveal_group_holds_the_native_chart(ctx_factory):
    ctx = _ctx(ctx_factory)
    result = as_body_result(get_component("chart")(ctx))
    ids = {s.shape_id for s in ctx.slide.shapes}
    assert len(result.groups) == 1 and shape_id(result.groups[0][0]) in ids


def test_the_native_chart_stays_inside_the_body_rect(ctx_factory):
    ctx = _ctx(ctx_factory)
    get_component("chart")(ctx)
    rect = ctx.body_rect
    frame = ctx.slide.shapes[0]
    assert frame.left / 914400 == pytest.approx(rect.left)
    assert frame.width / 914400 == pytest.approx(rect.width)


# Chart build animation — animate: by_category / by_series on a native chart.


def _build(ctx):
    """Draw the chart and write the slide's build, as compose does once all are drawn."""
    from deckwright.layouts.motion import apply_reveal

    result = as_body_result(get_component("chart")(ctx))
    apply_reveal(ctx, [g for g in result.groups if g])
    return result


def test_a_by_category_animate_emits_a_chart_build_on_the_real_frame(ctx_factory):
    ctx = _ctx(ctx_factory, animate="by_category")
    _build(ctx)
    frame = ctx.slide.shapes[0]

    timing = ctx.slide._element.find(qn("p:timing"))
    assert timing is not None
    bld_graphic = timing.find(f"{{{_P}}}bldLst/{{{_P}}}bldGraphic")
    assert bld_graphic is not None
    assert bld_graphic.get("spid") == str(frame.shape_id)
    bld_chart = bld_graphic.find(f"{{{_P}}}bldSub/{{{_A}}}bldChart")
    assert bld_chart.get("bld") == "category"


def test_a_by_series_animate_maps_to_the_series_bld_value(ctx_factory):
    ctx = _ctx(ctx_factory, animate="by_series")
    _build(ctx)
    timing = ctx.slide._element.find(qn("p:timing"))
    bld_chart = timing.find(f"{{{_P}}}bldLst/{{{_P}}}bldGraphic/{{{_P}}}bldSub/{{{_A}}}bldChart")
    assert bld_chart.get("bld") == "series"


def test_a_by_category_animate_reports_no_generic_reveal_groups(ctx_factory):
    """The chart build is already emitted directly — a second, generic click
    build over the same shape would either duplicate or conflict with it."""
    ctx = _ctx(ctx_factory, animate="by_category")
    result = as_body_result(get_component("chart")(ctx))
    assert result.groups == []


def test_a_plain_one_at_a_time_animate_on_a_native_chart_is_unaffected(ctx_factory):
    """Only by_category/by_series are chart-build animations; one_at_a_time still
    falls through to the generic single-shape click build."""
    ctx = _ctx(ctx_factory, animate="one_at_a_time")
    result = as_body_result(get_component("chart")(ctx))
    frame = ctx.slide.shapes[0]
    assert result.groups == [[(frame.shape_id, "datum")]]
    assert ctx.slide._element.find(qn("p:timing")) is None  # chart.py itself emits none


def test_a_category_build_staggers_one_part_per_category(ctx_factory):
    """A zero part count collapses the stagger to one click while the XML stays valid."""
    from lxml import etree

    def targets(n):
        ctx = _ctx(
            ctx_factory,
            animate="by_category",
            data=[{"category": f"Q{i}", "value": i} for i in range(1, n + 1)],
        )
        _build(ctx)
        return etree.tostring(ctx.slide.element).decode().count("categoryIdx=")

    three, five = targets(3), targets(5)
    assert five > three, "the build does not follow the category count"
    assert five - three == (5 - 3) * (three // 4)


# --- a build the chart cannot perform -----------------------------------------

_RADAR_ROWS = [
    {"category": "Speed", "value": 8},
    {"category": "Fidelity", "value": 6},
    {"category": "Reuse", "value": 7},
]


def test_a_radar_cannot_build_by_category(ctx_factory):
    """Its categories are vertices of one outline, so the build is a click per
    category with nothing to show — observed in Keynote: six clicks, no change."""
    ctx = ctx_factory(
        {"chart": {"kind": "radar-filled", "data": _RADAR_ROWS}}, animate="by_category"
    )
    with pytest.raises(LayoutError, match="cannot build by category"):
        get_component("chart")(ctx)


def test_the_refusal_names_a_kind_that_does_build(ctx_factory):
    ctx = ctx_factory({"chart": {"kind": "radar", "data": _RADAR_ROWS}}, animate="by_category")
    with pytest.raises(LayoutError, match="column"):
        get_component("chart")(ctx)


def test_a_column_chart_still_builds_by_category(ctx_factory):
    """The exclusion is per kind, not a retreat from category builds."""
    ctx = ctx_factory({"chart": {"kind": "column", "data": _RADAR_ROWS}}, animate="by_category")
    _build(ctx)
    assert ctx.manifest.to_dict()["slides"][0]["animations"]


def test_a_radar_may_still_animate_together(ctx_factory):
    ctx = ctx_factory({"chart": {"kind": "radar-filled", "data": _RADAR_ROWS}}, animate="together")
    get_component("chart")(ctx)


# --- room for the labels, stated in the file ----------------------------------


def _plot_x(ctx):
    import re

    frame = next(s for s in ctx.slide.shapes if s.has_chart)
    m = re.search(r'<c:manualLayout>.*?<c:x val="([\d.]+)"/>', frame.chart._chartSpace.xml, re.S)
    return float(m.group(1)) if m else None


_LONG = [
    {"category": "Unknown field on a slide", "value": 34},
    {"category": "Placement outside the band", "value": 27},
]
_SHORT = [{"category": "Q1", "value": 34}, {"category": "Q2", "value": 27}]


def test_a_bar_chart_reserves_a_column_for_its_category_labels(ctx_factory):
    """Nothing else states the reservation, so each renderer decides for itself:
    LibreOffice shrinks the plot, Keynote runs the labels off the slide."""
    ctx = ctx_factory({"chart": {"kind": "bar", "data": _LONG}})
    get_component("chart")(ctx)
    assert _plot_x(ctx) is not None


def test_the_reservation_grows_with_the_longest_label(ctx_factory):
    long_ctx = ctx_factory({"chart": {"kind": "bar", "data": _LONG}})
    get_component("chart")(long_ctx)
    short_ctx = ctx_factory({"chart": {"kind": "bar", "data": _SHORT}})
    get_component("chart")(short_ctx)
    assert _plot_x(long_ctx) > _plot_x(short_ctx)


def test_the_reservation_never_swallows_the_plot(ctx_factory):
    """A category name longer than the frame must not leave the bars no room."""
    ctx = ctx_factory({"chart": {"kind": "bar", "data": [{"category": "x" * 400, "value": 3}]}})
    get_component("chart")(ctx)
    assert _plot_x(ctx) <= 0.56


def test_a_column_chart_reserves_nothing(ctx_factory):
    """Its labels sit under the plot, in width they already have."""
    ctx = ctx_factory({"chart": {"kind": "column", "data": _LONG}})
    get_component("chart")(ctx)
    assert _plot_x(ctx) is None


def test_a_chart_build_enters_with_the_themes_datum_entrance(ctx_factory, theme):
    """`datum: wiperight` reaches the chart's own build, not only the reveal groups."""
    import dataclasses

    motion = dataclasses.replace(theme.motion, roles={**theme.motion.roles, "datum": "wiperight"})
    styled = dataclasses.replace(theme, motion=motion)
    ctx = ctx_factory({"chart": dict(_CHART)}, animate="by_category", theme_override=styled)
    _build(ctx)
    timing = ctx.slide._element.find(qn("p:timing"))
    parts = {
        (c.get("presetID"), c.get("presetSubtype"))
        for c in timing.iter(qn("p:cTn"))
        if c.get("presetClass") == "entr"
    }
    assert ("22", "2") in parts
    assert ("22", "1") not in parts


def _themed(ctx_factory, theme, body, *accents):
    """A chart under a palette whose accents make the right label ink obvious."""
    import dataclasses

    from deckwright.theme.palette import build_palette

    roles = {**theme.palette.roles, **{f"accent-{i}": h for i, h in enumerate(accents, start=1)}}
    palette = dataclasses.replace(
        build_palette(roles, pairs={"page": ("ink", "page")}),
        accents=tuple(f"accent-{i}" for i in range(1, len(accents) + 1)),
    )
    ctx = ctx_factory({"chart": body}, theme_override=dataclasses.replace(theme, palette=palette))
    ctx.manifest.origin = "s1.p1.chart"
    return ctx


def _records(ctx, part):
    return [s for s in ctx.manifest.slides[0].shapes if f".chart.{part}" in s.name]


_AREA = {"kind": "area", "data": [{"category": "Q1", "value": 3}, {"category": "Q2", "value": 9}]}


def test_labels_on_a_fill_are_recorded_with_the_ink_and_the_fill_they_sit_on(ctx_factory, theme):
    """Unrecorded, QA's contrast and min-font checks could not see a single chart character."""
    ctx = _themed(ctx_factory, theme, _AREA, "1F5FA8", "0F6E63", "A8431C")
    get_component("chart")(ctx)
    [labels] = _records(ctx, "labels")
    assert (labels.fg, labels.bg) == ("FFFFFF", "1F5FA8")
    assert labels.font_pt == ctx.style("kicker").size
    assert labels.text is None


def test_labels_beside_a_bar_are_recorded_on_the_slides_own_paper(ctx_factory, theme):
    ctx = _themed(ctx_factory, theme, dict(_CHART), "1F5FA8", "0F6E63", "A8431C")
    get_component("chart")(ctx)
    [labels] = _records(ctx, "labels")
    assert (labels.fg, labels.bg) == ("2D0937", "FFFFFF")


def test_a_wedge_inked_apart_from_its_series_is_recorded_on_its_own_fill(ctx_factory, theme):
    pie = {
        "kind": "pie",
        "data": [{"category": c, "value": v} for c, v in (("A", 5), ("B", 3), ("C", 2))],
    }
    ctx = _themed(ctx_factory, theme, pie, "1F5FA8", "F7D774", "A8431C")
    get_component("chart")(ctx)
    pairs = sorted((r.fg, r.bg) for r in _records(ctx, "labels"))
    assert ("2D0937", "F7D774") in pairs
    assert ("FFFFFF", "1F5FA8") in pairs


def test_axis_text_is_recorded_in_the_muted_ink_at_caption_size(ctx_factory):
    ctx = _ctx(ctx_factory)
    ctx.manifest.origin = "s1.p1.chart"
    get_component("chart")(ctx)
    [axis] = _records(ctx, "axis")
    assert (axis.fg, axis.bg) == ("573C65", "FFFFFF")
    assert axis.font_pt == ctx.style("caption").size
    assert axis.text is None


def test_a_legend_is_recorded_with_the_series_it_names(ctx_factory):
    two = {
        "kind": "column",
        "data": [
            {"category": "Q1", "values": {"Ours": 1, "Theirs": 2}},
            {"category": "Q2", "values": {"Ours": 3, "Theirs": 4}},
        ],
    }
    ctx = ctx_factory({"chart": two})
    ctx.manifest.origin = "s1.p1.chart"
    get_component("chart")(ctx)
    [legend] = _records(ctx, "legend")
    assert (legend.fg, legend.bg) == ("2D0937", "FFFFFF")


def test_recording_chart_text_leaves_the_frame_its_own_name(ctx_factory):
    ctx = _ctx(ctx_factory)
    ctx.manifest.origin = "s1.p1.chart"
    get_component("chart")(ctx)
    assert ctx.slide.shapes[0].name == "s1.p1.chart#1"


def test_labels_on_a_gradient_are_recorded_on_the_stop_they_read_worst_on(ctx_factory, theme):
    import dataclasses

    ctx = _themed(ctx_factory, theme, _AREA, "1F5FA8", "0F6E63", "A8431C")
    ctx.theme = dataclasses.replace(
        ctx.theme, chart=dataclasses.replace(ctx.theme.chart, gradient=True)
    )
    get_component("chart")(ctx)
    [labels] = _records(ctx, "labels")
    assert (labels.fg, labels.bg) == ("FFFFFF", "5E8CC0")


def test_chart_text_leaves_nothing_for_the_overflow_check_to_look_for(ctx_factory):
    """A renderer scatters labels around the plot, so no joined string of them is on the page."""
    from deckwright.qa.textflow import check_overflow

    ctx = _ctx(ctx_factory)
    ctx.manifest.origin = "s1.p1.chart"
    get_component("chart")(ctx)
    manifest = {
        "slides": [
            {
                "index": 1,
                "shapes": [vars(s) | {"box": vars(s.box)} for s in ctx.manifest.slides[0].shapes],
            }
        ]
    }
    assert check_overflow(manifest, ["an unrelated page"]) == []


def test_a_chart_over_a_dark_panel_writes_and_records_ink_that_reads_on_it(ctx_factory):
    """In the page's ink, labels, axis text and the legend would be 1.07:1 on the panel."""
    from deckwright.theme.model import Rect

    two = {
        "kind": "column",
        "data": [
            {"category": "Q1", "values": {"Ours": 1, "Theirs": 2}},
            {"category": "Q2", "values": {"Ours": 3, "Theirs": 4}},
        ],
    }
    ctx = ctx_factory({"chart": two})
    ctx.painted.append((Rect(0.0, 0.0, 13.333, 7.5), "12161B"))
    ctx.manifest.origin = "s1.p1.chart"
    get_component("chart")(ctx)
    space = ctx.slide.shapes[0].chart._chartSpace

    def written(tag):
        rpr = next(space.find(f".//{qn(tag)}").iter(qn("a:defRPr")))
        return rpr.find(f"{qn('a:solidFill')}/{qn('a:srgbClr')}").get("val")

    assert [written(t) for t in ("c:valAx", "c:legend", "c:dLbls")] == ["FFFFFF"] * 3
    recorded = {(r.name.split(".chart.")[1], r.fg, r.bg) for r in _records(ctx, "")}
    assert recorded >= {("axis", "FFFFFF", "12161B"), ("legend", "FFFFFF", "12161B")}
    assert {(fg, bg) for name, fg, bg in recorded if name.startswith("labels")} == {
        ("FFFFFF", "12161B")
    }
