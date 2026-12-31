"""`fill-ground` and `chart-ground`: a shape, or a chart's marks, all but vanishing into what is
behind it."""

from __future__ import annotations

import pytest

import deckwright.components  # noqa: F401 — registers the built-ins
from deckwright.layouts.components import get_component
from deckwright.qa.fills import check_chart_ground, check_fill_ground
from deckwright.qa.model import Severity
from deckwright.theme.model import Rect
from tests.qa.test_geometry_bounds import _manifest, _shape, _theme


def _filled(fill, ground):
    shape = _shape([1.0, 1.0, 2.0, 1.0])
    shape.update(fill=fill, ground=ground)
    return shape


@pytest.mark.parametrize(("fill", "ground"), [("242E3D", "242E3D"), ("44546A", "3282BE")])
def test_a_fill_within_three_to_one_of_its_ground_is_a_warning(fill, ground):
    findings = check_fill_ground(_manifest(_filled(fill, ground)), _theme())
    assert [(f.check, f.severity) for f in findings] == [("fill-ground", Severity.WARN)]
    assert fill in findings[0].detail and ground in findings[0].detail


def test_a_fill_that_stands_off_its_ground_is_clean():
    assert check_fill_ground(_manifest(_filled("000000", "824BB0")), _theme()) == []


def test_a_record_with_no_fill_is_not_judged():
    assert check_fill_ground(_manifest(_shape([1.0, 1.0, 2.0, 1.0])), _theme()) == []


def test_an_inverse_panel_records_its_fill_and_the_ground_it_was_laid_on(ctx_factory):
    ctx = ctx_factory({"panel": {"pair": "inverse"}})
    ctx.painted.append((Rect(0.0, 0.0, 13.333, 7.5), "2D0937"))
    get_component("panel")(ctx)
    [panel] = ctx.manifest.slides[0].shapes
    assert (panel.fill, panel.ground) == ("2D0937", "2D0937")


def test_a_surface_panel_is_a_recess_and_records_no_fill_to_judge(ctx_factory):
    get_component("panel")(ctx := ctx_factory({"panel": {"pair": "surface"}}))
    [panel] = ctx.manifest.slides[0].shapes
    assert panel.fill is None


def test_a_saturated_accent_on_a_pale_page_stands_off_by_colour_though_not_by_luminance():
    """Yellow on white is 1.47:1, and plainly visible: luminance alone cannot say it vanishes."""
    assert check_fill_ground(_manifest(_filled("FFD000", "FFFFFF")), _theme()) == []


def _charted(*fills, ground="3282BE"):
    shape = _shape([1.0, 1.0, 6.0, 4.0])
    shape.update(ground=ground, fills=[dict(f) for f in fills])
    return shape


_LOST = {"series": "North", "colour": "44546A", "role": "accent-1"}
_SEEN = {"series": "South", "colour": "FFFFFF", "role": "accent-2"}


@pytest.mark.parametrize("fills", [(_LOST, _SEEN), (_SEEN, _LOST)], ids=["first", "last"])
def test_a_series_close_to_the_colour_of_its_ground_is_named_with_the_role_to_rebind(fills):
    [found] = check_chart_ground(_manifest(_charted(*fills)), _theme())
    assert (found.check, found.severity, found.slide) == ("chart-ground", Severity.WARN, 1)
    assert found.shape == "Box"
    assert (
        "series 'North' draws marks in 'accent-1', 44546A, on 3282BE: 1.86:1 and 29 ΔE apart"
        in found.detail
    )
    assert "bind 'accent-1'" in found.detail


def test_a_yellow_series_on_white_stands_off_by_colour_though_not_by_luminance():
    yellow = {"series": "North", "colour": "FFD000", "role": "accent-1"}
    assert check_chart_ground(_manifest(_charted(yellow, ground="FFFFFF")), _theme()) == []


def test_a_colour_with_no_role_is_reported_without_one_to_rebind():
    mixed = {"series": "", "colour": "3282BE"}
    [found] = check_chart_ground(_manifest(_charted(mixed)), _theme())
    assert "the chart's one series draws marks in 3282BE, on 3282BE" in found.detail
    assert "bind" not in found.detail


def test_a_colour_the_highlight_faded_is_not_judged_and_the_one_beside_it_is():
    fills = ({**_LOST, "faded": True}, {**_LOST, "series": "South"})
    [found] = check_chart_ground(_manifest(_charted(*fills)), _theme())
    assert "series 'South' draws marks in" in found.detail


def test_a_chart_from_a_build_that_recorded_no_colours_is_not_judged():
    frame = _shape([1.0, 1.0, 6.0, 4.0])
    assert check_chart_ground(_manifest(frame), _theme()) == []


def test_qa_reports_a_built_chart_drawn_in_the_colour_of_its_slide(tmp_path):
    from deckwright.compile import build_deck
    from deckwright.qa import run_qa

    spec = tmp_path / "d.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: D\nout: out/D.pptx\n---\ntitle: Up\nbackground: accent-1\nplace:\n"
        "- at: {cols: full}\n  chart: {kind: column, alt: Up, data: ["
        "{category: A, value: 1}, {category: B, value: 2}, {category: C, value: 3}, "
        "{category: D, value: 4}]}\n"
    )
    found = run_qa(build_deck(spec).deck, render=False, outdir=tmp_path).findings
    assert [f.slide for f in found if f.check == "chart-ground"] == [1]


@pytest.mark.parametrize("ground", ["page", "inverse"])
def test_qa_says_nothing_of_two_series_a_highlight_faded(tmp_path, ground):
    from deckwright.compile import build_deck
    from deckwright.qa import run_qa

    spec = tmp_path / "d.deck.yaml"
    spec.write_text(
        f"theme: base\ntitle: D\nout: out/D.pptx\n---\ntitle: Up\nbackground: {ground}\nplace:\n"
        "- at: {cols: full}\n  chart: {kind: column, alt: Up, data: ["
        "{category: A, values: {Partner: 3, Direct: 4}}, "
        "{category: B, values: {Partner: 5, Direct: 2}, highlight: true}, "
        "{category: C, values: {Partner: 2, Direct: 6}}]}\n"
    )
    found = run_qa(build_deck(spec).deck, render=False, outdir=tmp_path).findings
    assert [f.detail for f in found if f.check == "chart-ground"] == []
