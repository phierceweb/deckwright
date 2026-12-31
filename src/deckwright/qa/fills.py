"""Whether a shape, or a chart's marks, can be told apart from the ground they are drawn on."""

from __future__ import annotations

from typing import Any

from deckwright.compile.record import box_of
from deckwright.qa.model import Finding, Severity
from deckwright.qa.walk import all_shapes, slides
from deckwright.theme.model import Theme
from deckwright.utils.color import contrast_ratio, delta_e, stands_off


def check_fill_ground(manifest: dict[str, Any], theme: Theme) -> list[Finding]:
    """Flag a fill that neither luminance nor colour separates from what it was laid on.

    Only a fill meant to stand off records one: a `surface` is a recess by design.
    """
    findings: list[Finding] = []
    for slide in slides(manifest):
        for shape in all_shapes(slide):
            fill, ground = shape.get("fill"), shape.get("ground")
            if not fill or not ground:
                continue
            if stands_off(fill, ground):
                continue
            ratio, distance = contrast_ratio(fill, ground), delta_e(fill, ground)
            findings.append(
                Finding(
                    slide=slide["index"],
                    check="fill-ground",
                    severity=Severity.WARN,
                    detail=(
                        f"{fill} laid on {ground} is {ratio:.2f}:1 and {distance:.0f} ΔE apart — "
                        f"no lighter or darker, and too close in colour, so the plate all but "
                        f"vanishes; bind the pair's colour to one that stands off the page"
                    ),
                    box=box_of(shape),
                    shape=shape.get("name"),
                )
            )
    return findings


def check_chart_ground(manifest: dict[str, Any], theme: Theme) -> list[Finding]:
    """Flag each colour a chart draws a series in that cannot be told from what it stands on.

    One that only faded marks are drawn in is left out: ``highlight:`` faded them on purpose.
    """
    findings: list[Finding] = []
    for slide in slides(manifest):
        for shape in all_shapes(slide):
            ground = shape.get("ground")
            if not ground:
                continue
            for drawn in shape.get("fills") or []:
                fill, role = drawn["colour"], drawn.get("role")
                if drawn.get("faded") or stands_off(fill, ground):
                    continue
                ratio, distance = contrast_ratio(fill, ground), delta_e(fill, ground)
                name = (
                    f"series {drawn['series']!r}" if drawn["series"] else "the chart's one series"
                )
                fix = (
                    f"bind {role!r} to a colour that stands off it in the theme, or "
                    if role
                    else ""
                )
                findings.append(
                    Finding(
                        slide=slide["index"],
                        check="chart-ground",
                        severity=Severity.WARN,
                        detail=(
                            f"{name} draws marks in {f'{role!r}, ' if role else ''}{fill}, on {ground}: "
                            f"{ratio:.2f}:1 and {distance:.0f} ΔE apart, so they all but "
                            f"vanish; {fix}put the chart on another ground"
                        ),
                        box=box_of(shape),
                        shape=shape.get("name"),
                    )
                )
    return findings
