"""A named line colour is refused where no stretch of the line shows, and only there.

Everything painted is the line's own colour or white, so whether a stretch shows is known from
where it lies. Within a hair of an edge either answer is right, and neither is checked.
"""

from __future__ import annotations

import itertools
import math
import random

import pytest
from PIL import Image

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.errors import LayoutError
from deckwright.imagery.backdrop import Backdrop
from deckwright.imagery.fit import ImageFit
from deckwright.layouts.components import get_component
from deckwright.theme.model import Rect

EMU = 914400
HIDDEN, SEEN = "2D0937", "FFFFFF"  # the fixture's inverse ink, and its page


def _ctx(ctx_factory, body, painted, **boxes):
    """An inverse slide with ``painted`` on it: a rect and its colour, or its left and right."""
    ctx = ctx_factory({"connector": {"color": "inverse", **body}}, background="inverse")
    ctx.placements.update(boxes)
    for rect, *colours in painted:
        if len(colours) == 1:
            ctx.painted.append((rect, colours[0]))
        else:
            ctx.painted.append((rect, Backdrop(_halves(*colours), ImageFit(rect), HIDDEN)))
    return ctx


def _drawn(ctx) -> bool:
    try:
        get_component("connector")(ctx)
    except LayoutError as e:
        assert "cannot be seen" in str(e)
        return False
    return True


@pytest.fixture(autouse=True)
def _pictures(tmp_path_factory):
    _halves.made = tmp_path_factory.mktemp("halves")


def _halves(left, right):
    path = _halves.made / f"{left}-{right}.png"
    if not path.exists():
        picture = Image.new("RGB", (200, 100), f"#{left}")
        picture.paste(Image.new("RGB", (100, 100), f"#{right}"), (100, 0))
        picture.save(path)
    return path


LEFT, RIGHT = Rect(1.0, 2.0, 2.0, 1.0), Rect(8.0, 4.0, 2.0, 1.0)
ACROSS = Rect(8.0, 2.0, 2.0, 1.0)


@pytest.mark.parametrize("kind", ["straight", "elbow", "curved"])
@pytest.mark.parametrize("there", [ACROSS, RIGHT], ids=["level", "lower"])
def test_a_line_between_two_light_cards_shows_on_neither(ctx_factory, kind, there):
    """It stops at their edges, so all of it lies on the slide."""
    ctx = _ctx(
        ctx_factory,
        {"from": "a", "to": "b", "kind": kind},
        [(LEFT, SEEN), (there, SEEN)],
        a=LEFT,
        b=there,
    )
    assert not _drawn(ctx)


@pytest.mark.parametrize("kind", ["straight", "elbow", "curved"])
def test_a_light_panel_beside_a_line_does_not_show_it(ctx_factory, kind):
    """The panel fills a corner of the box the line spans, and the line passes it by."""
    body = {"from": [0.1, 0.2], "to": [0.9, 0.9], "kind": kind}
    assert not _drawn(_ctx(ctx_factory, body, [(Rect(8.5, 1.6, 3.0, 1.0), SEEN)]))


@pytest.mark.parametrize(("x", "shown"), [(4.5, True), (2.5, False)], ids=["curve", "chord"])
def test_a_curved_line_is_read_along_its_curve(ctx_factory, x, shown):
    """4.75in across, the curve is 2.1in down and the straight line between its ends 2.9in."""
    body = {"from": [0.1, 0.2], "to": [0.9, 0.8], "kind": "curved"}
    panel = Rect(x, 1.9, 0.5, 0.5) if shown else Rect(x, 2.0, 1.0, 0.5)
    assert _drawn(_ctx(ctx_factory, body, [(panel, SEEN)])) is shown


@pytest.mark.parametrize(
    "halves", [(HIDDEN, SEEN), (SEEN, HIDDEN)], ids=["dark-left", "dark-right"]
)
def test_a_line_over_a_picture_is_kept_where_part_of_the_picture_shows_it(ctx_factory, halves):
    body = {"from": [0.2, 0.5], "to": [0.8, 0.5]}
    assert _drawn(_ctx(ctx_factory, body, [(Rect(1.0, 1.0, 11.0, 6.0), *halves)]))


def test_a_rule_that_runs_up_to_a_light_panel_does_not_show_on_it(ctx_factory):
    ctx = ctx_factory({"rule": {"color": "inverse"}}, background="inverse")
    rect = ctx.body_rect
    ctx.painted.append((Rect(rect.right, 0.0, 1.0, 7.5), SEEN))
    with pytest.raises(LayoutError, match="against everything it crosses"):
        get_component("rule")(ctx)


GREEN = "27B94C"  # as light as the fixture's teal accent-3, and plainly not its colour


@pytest.mark.parametrize(
    ("beneath", "shown"),
    [
        ([GREEN], True),
        (["A2A07F"], True),  # 35.2 apart in colour
        (["8AB16E"], False),  # 34.9
        (["2DC7C7", GREEN], True),  # nearest in colour to the one furthest from it in lightness
        (["2DC7C7", "4DB6AC"], False),
        (["5EC7BD", "4DB6AC"], True),  # the same hue, 1.21:1 lighter
        (["5DC6BC", "4DB6AC"], False),  # 1.19:1
    ],
    ids=[
        "another-hue",
        "just-apart",
        "just-not",
        "on-one-of-two",
        "on-neither",
        "just-lighter",
        "just-not-lighter",
    ],
)
def test_a_line_shows_by_its_lightness_or_by_its_colour(ctx_factory, beneath, shown):
    """The first five grounds are under 1.2:1 against the line, the last two close in colour."""
    body = {"from": [0.2, 0.5], "to": [0.8, 0.5], "color": "accent-3"}
    wide = 13.333 / len(beneath)
    painted = [(Rect(n * wide, 0.0, wide, 7.5), colour) for n, colour in enumerate(beneath)]
    assert _drawn(_ctx(ctx_factory, body, painted)) is shown


def test_a_tables_rules_show_on_paper_of_another_hue(ctx_factory):
    fields = {"header": ["A", "B"], "rows": [["1", "2"]], "color": "accent-3"}
    ctx = ctx_factory({"table": fields}, background="accent-1")
    get_component("table")(ctx)
    assert "4DB6AC" in ctx.slide.shapes[0]._element.xml


@pytest.mark.parametrize(("role", "shown"), [("page", False), ("inverse", True)])
def test_a_tables_rules_are_read_against_the_slides_paper(ctx_factory, role, shown):
    ctx = ctx_factory({"table": {"header": ["A", "B"], "rows": [["1", "2"]], "color": role}})
    if shown:
        get_component("table")(ctx)
        return
    with pytest.raises(LayoutError, match="against this slide's paper"):
        get_component("table")(ctx)


@pytest.mark.parametrize(
    "panel",
    [Rect(2.5, 1.2, 1.0, 0.6), Rect(6.2, 3.5, 1.0, 1.0), Rect(9.5, 6.4, 1.0, 0.6)],
    ids=["first", "middle", "last"],
)
def test_an_elbow_shows_where_any_one_of_its_legs_does(ctx_factory, panel):
    """Level at 1.5in, down the middle at 6.67in, level again at 6.75in."""
    body = {"from": [0.1, 0.2], "to": [0.9, 0.9], "kind": "elbow"}
    assert _drawn(_ctx(ctx_factory, body, [(panel, SEEN)]))


def _path(shape, kind):
    """Points along the line as it is drawn, a hundredth of an inch apart or closer."""
    if kind == "elbow":
        pts = [p for p in shape._element.spPr.custGeom.pathLst[0].iter() if p.get("x")]
        corners = [
            ((shape.left + int(p.get("x"))) / EMU, (shape.top + int(p.get("y"))) / EMU) for p in pts
        ]
    else:
        (x0, y0), (x1, y1) = (
            (shape.begin_x / EMU, shape.begin_y / EMU),
            (shape.end_x / EMU, shape.end_y / EMU),
        )
        corners = [(x0, y0), (x1, y1)]
        if kind == "curved":
            # The preset: level at both ends, upright halfway.
            def at(t):
                u, rise = (2 * t, 0.0) if t < 0.5 else (2 - 2 * t, 1.0)
                across = 0.75 * u * (1 - u) ** 2 + 1.5 * u * u * (1 - u) + 0.5 * u**3
                down = 0.75 * u * u * (1 - u) + 0.5 * u**3
                if rise:
                    across, down = 1 - across, 1 - down
                return x0 + (x1 - x0) * across, y0 + (y1 - y0) * down

            corners = [at(n / 400) for n in range(401)]
    points = []
    for (ax, ay), (bx, by) in itertools.pairwise(corners):
        steps = max(1, math.ceil(math.hypot(bx - ax, by - ay) / 0.01))
        points += [
            (ax + (bx - ax) * (n + 0.5) / steps, ay + (by - ay) * (n + 0.5) / steps)
            for n in range(steps)
        ]
    return points


def _colour_at(painted, x, y):
    for rect, *colours in reversed(painted):
        if rect.left <= x < rect.right and rect.top <= y < rect.bottom:
            return colours[0] if x < rect.left + rect.width / 2 else colours[-1]
    return HIDDEN


def test_over_random_slides_a_line_is_kept_when_it_shows_and_refused_when_it_does_not(ctx_factory):
    rng = random.Random(14)
    tally = {True: 0, False: 0}
    for case in range(600):
        painted = []
        for _ in range(rng.randint(1, 4)):
            rect = Rect(
                rng.uniform(0, 10), rng.uniform(0, 5.5), rng.uniform(0.6, 4), rng.uniform(0.6, 3)
            )
            painted.append(
                (rect, *rng.choices([HIDDEN, SEEN], weights=[2, 3], k=rng.choice([1, 1, 2])))
            )
        boxes = {f"p{n}": rect for n, (rect, *_) in enumerate(painted)}
        ends = [
            rng.choice([*boxes, [rng.random(), rng.random()], [rng.random(), rng.random()]])
            for _ in "ab"
        ]
        if ends[0] == ends[1]:
            continue
        kind = rng.choice(["straight", "elbow", "curved"])
        ctx = _ctx(ctx_factory, {"from": ends[0], "to": ends[1], "kind": kind}, painted, **boxes)
        drawn = _drawn(ctx)
        points = _path(ctx.slide.shapes[0], kind)
        shows = sum(_colour_at(painted, x, y) == SEEN for x, y in points)
        near = any(
            _colour_at(painted, x + dx, y + dy) == SEEN
            for x, y in points[5:-5]
            for dx, dy in ((0.03, 0), (-0.03, 0), (0, 0.03), (0, -0.03))
        )
        what = f"case {case}: {kind} {ends} over {painted}"
        if shows >= 20:
            assert drawn, f"refused, though it shows: {what}"
        elif not shows and not near:
            assert not drawn, f"drawn, though none of it shows: {what}"
        else:
            continue
        tally[drawn] += 1
    assert min(tally.values()) > 100, tally
